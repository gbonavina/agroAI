from app.models.field import Field
from app.repositories.farm_repository import FarmRepository
from app.repositories.field_repository import FieldRepository
from app.schemas.field import FieldCreate, FieldUpdate
from app.services.exceptions import FarmNotFound, FieldNotFound

from app.core.geo import geojson_to_wkb

class FieldService:
    def __init__(self, fields: FieldRepository, farms: FarmRepository):
        self.fields = fields
        self.farms = farms

    async def _check_farm(self, farm_id: int, owner_id: int) -> None:
        # busque a fazenda com o filtro de dono; se não existir, lance FarmNotFound
        owner_farm = await self.farms.get(farm_id=farm_id, owner_id=owner_id)
        if not owner_farm:
            raise FarmNotFound()


    async def create(self, farm_id: int, owner_id: int, data: FieldCreate) -> Field:
        await self._check_farm(farm_id, owner_id)
        geom = geojson_to_wkb(data.geometry.model_dump())
        return await self.fields.create(farm_id=farm_id, name=data.name, geom=geom)

    async def list(self, farm_id: int, owner_id: int, limit: int, offset: int) -> tuple[list[Field], int]:
        await self._check_farm(farm_id, owner_id)

        total_fields = await self.fields.count(farm_id=farm_id)
        fields = await self.fields.list(farm_id=farm_id, limit=limit, offset=offset)

        return (fields, total_fields)

    async def get(self, field_id: int, farm_id: int, owner_id: int) -> Field: 
        await self._check_farm(farm_id, owner_id)
        field = await self.fields.get(field_id=field_id, farm_id=farm_id)
        if not field:
            raise FieldNotFound()

        return field

    async def update(self, field_id: int, farm_id: int, owner_id: int, data: FieldUpdate) -> Field:
        field = await self.get(field_id=field_id, farm_id=farm_id, owner_id=owner_id)

        values = data.model_dump(exclude_unset=True, exclude_none=True)
        if "geometry" in values:
            values["geom"] = geojson_to_wkb(values.pop("geometry"))

        return await self.fields.update(field=field, values=values)

    async def delete(self, field_id: int, farm_id: int, owner_id: int) -> None:
        field = await self.get(field_id=field_id, farm_id=farm_id, owner_id=owner_id)
        await self.fields.delete(field=field)

