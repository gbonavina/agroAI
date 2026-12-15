from sqlalchemy import Select, select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.field import Field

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