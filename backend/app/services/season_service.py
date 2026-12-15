from app.core.season import validate_season_dates
from app.models.season import Season
from app.repositories.farm_repository import FarmRepository
from app.repositories.field_repository import FieldRepository
from app.repositories.season_repository import SeasonRepository
from app.schemas.season import SeasonCreate, SeasonUpdate
from app.services.exceptions import FarmNotFound, FieldNotFound, InvalidSeasonDates, SeasonNotFound

# campos que podem ser "limpos" (setados pra null) no update
NULLABLE_FIELDS = {"harvest_date"}


class SeasonService:
    def __init__(self, seasons: SeasonRepository, fields: FieldRepository, farms: FarmRepository):
        self.seasons = seasons
        self.fields = fields
        self.farms = farms

    async def _check_field(self, field_id: int, farm_id: int, owner_id: int) -> None:
        # garante que a fazenda é do usuário e que o talhão pertence à fazenda
        farm = await self.farms.get(farm_id=farm_id, owner_id=owner_id)
        if not farm:
            raise FarmNotFound()

        field = await self.fields.get(field_id=field_id, farm_id=farm_id)
        if not field:
            raise FieldNotFound()

    async def create(self, field_id: int, farm_id: int, owner_id: int, data: SeasonCreate) -> Season:
        await self._check_field(field_id, farm_id, owner_id)
        return await self.seasons.create(field_id=field_id, values=data.model_dump())

    async def list(self, field_id: int, farm_id: int, owner_id: int, limit: int, offset: int) -> tuple[list[Season], int]:
        await self._check_field(field_id, farm_id, owner_id)

        total = await self.seasons.count(field_id=field_id)
        seasons = await self.seasons.list(field_id=field_id, limit=limit, offset=offset)

        return (seasons, total)

    async def get(self, season_id: int, field_id: int, farm_id: int, owner_id: int) -> Season:
        await self._check_field(field_id, farm_id, owner_id)

        season = await self.seasons.get(season_id=season_id, field_id=field_id)
        if not season:
            raise SeasonNotFound()

        return season

    async def update(self, season_id: int, field_id: int, farm_id: int, owner_id: int, data: SeasonUpdate) -> Season:
        season = await self.get(season_id=season_id, field_id=field_id, farm_id=farm_id, owner_id=owner_id)

        # exclude_unset: só o que o cliente mandou; None só vale pra campos anuláveis
        values = {
            k: v for k, v in data.model_dump(exclude_unset=True).items()
            if v is not None or k in NULLABLE_FIELDS
        }

        # valida as datas com o estado final (atual + mudanças), já que o PATCH pode ser parcial
        try:
            validate_season_dates(
                harvest_date=values.get("harvest_date", season.harvest_date),
                expected_harvest_date=values.get("expected_harvest_date", season.expected_harvest_date),
                planting_date=values.get("planting_date", season.planting_date),
            )
        except ValueError as e:
            raise InvalidSeasonDates(str(e)) from e

        return await self.seasons.update(season=season, values=values)

    async def delete(self, season_id: int, field_id: int, farm_id: int, owner_id: int) -> None:
        season = await self.get(season_id=season_id, field_id=field_id, farm_id=farm_id, owner_id=owner_id)
        await self.seasons.delete(season=season)
