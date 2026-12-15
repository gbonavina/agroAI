from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.season import Season


class SeasonRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, season_id: int, field_id: int) -> Season | None:
        stmt = select(Season).where(Season.id == season_id, Season.field_id == field_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create(self, field_id: int, values: dict) -> Season:
        new_season = Season(field_id=field_id, **values)

        self.session.add(new_season)
        await self.session.commit()
        await self.session.refresh(new_season)

        return new_season

    async def list(self, field_id: int, limit: int, offset: int) -> list[Season]:
        stmt = (
            select(Season)
            .where(Season.field_id == field_id)
            .order_by(Season.planting_date.desc(), Season.id.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)

        return list(result.scalars().all())

    async def count(self, field_id: int) -> int:
        stmt = select(func.count(Season.id)).where(Season.field_id == field_id)
        result = await self.session.execute(stmt)

        return result.scalar_one()

    async def update(self, season: Season, values: dict) -> Season:
        for f, v in values.items():
            setattr(season, f, v)

        await self.session.commit()
        await self.session.refresh(season)

        return season

    async def delete(self, season: Season) -> None:
        await self.session.delete(season)
        await self.session.commit()
