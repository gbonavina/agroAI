from app.models.farm import Farm
from app.repositories.farm_repository import FarmRepository
from app.schemas.farm import FarmCreate, FarmUpdate
from app.services.exceptions import FarmNotFound


class FarmService:
    def __init__(self, farms: FarmRepository):
        self.farms = farms

    async def create(self, owner_id: int, data: FarmCreate) -> Farm:
        return await self.farms.create(owner_id=owner_id, **data.model_dump())

    async def list(self, owner_id: int, limit: int, offset: int) -> tuple[list[Farm], int]:
        owners_farms = await self.farms.list(owner_id=owner_id, limit=limit, offset=offset)
        total_farms = await self.farms.count(owner_id=owner_id)

        return (owners_farms, total_farms)

    async def get(self, farm_id: int, owner_id: int) -> Farm:       
        farm = await self.farms.get(farm_id=farm_id, owner_id=owner_id)
        if farm is None:
            raise FarmNotFound()
          
        return farm    

    async def update(self, farm_id: int, owner_id: int, data: FarmUpdate) -> Farm:
        farm = await self.get(farm_id=farm_id, owner_id=owner_id)
        values = data.model_dump(exclude_unset=True, exclude_none=True)

        return await self.farms.update(farm, values)

    async def delete(self, farm_id: int, owner_id: int) -> None:
        farm = await self.get(farm_id=farm_id, owner_id=owner_id)
        await self.farms.delete(farm)