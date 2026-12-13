from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.farm import Farm


class FarmRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, farm_id: int, owner_id: int) -> Farm | None:
        stmt = select(Farm).where(Farm.id == farm_id, Farm.owner_id == owner_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create(self, owner_id: int, name: str, municipality: str, state: str) -> Farm:
        new_farm = Farm(owner_id=owner_id, name=name, municipality=municipality, state=state)

        self.session.add(new_farm)
        await self.session.commit()
        await self.session.refresh(new_farm)

        return new_farm

    async def list(self, owner_id: int, limit: int, offset: int) -> list[Farm]:
        stmt = (
            select(Farm)
            .where(Farm.owner_id == owner_id)
            .order_by(Farm.id)
            .limit(limit)
            .offset(offset)
            )

        result = await self.session.execute(stmt)
        return list(result.scalars().all())
        
    async def count(self, owner_id: int) -> int:
        stmt = (
            select(func.count(Farm.id))
            .where(Farm.owner_id == owner_id)
        )
        result = await self.session.execute(stmt)

        return result.scalar_one()

    async def update(self, farm: Farm, values: dict) -> Farm:
        for field, value in values.items():
            setattr(farm, field, value)
        await self.session.commit()
        await self.session.refresh(farm)

        return farm

    async def delete(self, farm: Farm) -> None:
        await self.session.delete(farm)
        await self.session.commit()