from collections.abc import Sequence
from datetime import date
from typing import NamedTuple

from sqlalchemy import Select, and_, select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.field import Field
from app.models.farm import Farm
from app.models.enum import Crop
from app.models.season import Season

class FieldLocation(NamedTuple):
    name: str
    lat: float
    lon: float

class FieldSummary(NamedTuple):
    id: int
    name: str
    farm_name: str
    municipality: str
    state: str
    area_ha: float
    crop: Crop | None 

class FieldRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, field_id: int, farm_id: int) -> Field | None: 
        stmt = Select(Field).where(Field.id == field_id, Field.farm_id == farm_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
    
    async def create(self, farm_id: int, name: str, geom) -> Field: 
        new_field = Field(farm_id=farm_id, name=name, geom=geom)

        self.session.add(new_field)
        await self.session.commit()
        await self.session.refresh(new_field)

        return new_field
    
    async def list(self, farm_id: int, limit: int, offset: int) -> list[Field]: 
        stmt = Select(Field).where(Field.farm_id==farm_id).order_by(Field.id).limit(limit).offset(offset)
        result = await self.session.execute(stmt)

        return list(result.scalars().all())
    
    async def count(self, farm_id: int) -> int: 
        stmt = Select(func.count(Field.id)).where(Field.farm_id == farm_id)
        result = await self.session.execute(stmt)

        return result.scalar_one()
    
    async def update(self, field: Field, values: dict) -> Field: 
        for f, v in values.items():
            setattr(field, f, v)

        await self.session.commit()
        await self.session.refresh(field)

        return field
    
    async def delete(self, field: Field) -> None: 
        await self.session.delete(field)
        await self.session.commit()

    async def get_location(self, field_id: int, owner_id: int) -> FieldLocation | None:
        """Centroide do talhão, só se ele pertencer ao usuário (via fazenda)."""
        centroid = func.ST_Centroid(Field.geom)
        stmt = (
            select(Field.name, func.ST_Y(centroid), func.ST_X(centroid))  # Y = lat, X = lon
            .join(Farm, Field.farm_id == Farm.id)
            .where(Field.id == field_id, Farm.owner_id == owner_id)
        )
        row = (await self.session.execute(stmt)).first()
        return FieldLocation(*row) if row else None

    async def get_farm_center(self, farm_id: int) -> tuple[float, float] | None:
        """Latitude e longitude do centro dos talhões, ou None se a fazenda não tiver nenhum."""
        center = func.ST_Centroid(func.ST_Collect(Field.geom))
        stmt = select(func.ST_Y(center), func.ST_X(center)).where(Field.farm_id == farm_id)
        lat, lon = (await self.session.execute(stmt)).one()
        return None if lat is None else (lat, lon)

    async def list_for_owner(self, owner_id: int) -> Sequence[FieldSummary]:
        """Todos os talhões do usuário, com a fazenda e a cultura da safra em andamento."""
        today = date.today()
        stmt = (
            select(
                Field.id,
                Field.name,
                Farm.name,
                Farm.municipality,
                Farm.state,
                Field.area_ha,
                Season.crop,
            )
            .join(Farm, Field.farm_id == Farm.id)
            .outerjoin(
                Season,
                and_(
                    Season.field_id == Field.id,
                    Season.planting_date <= today,
                    Season.harvest_date.is_(None),
                ),
            )
            .where(Farm.owner_id == owner_id)
            .order_by(Field.id, Season.planting_date.desc())
            .distinct(Field.id)
        )
        rows = (await self.session.execute(stmt)).all()
        return [FieldSummary(*row) for row in rows]