from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query

from app.api.deps import get_current_user, get_season_service
from app.api.v1.farm import MAX_INT, FarmId
from app.api.v1.field import FieldId
from app.models.user import User
from app.schemas.season import SeasonCreate, SeasonPage, SeasonRead, SeasonUpdate
from app.services.season_service import SeasonService

SeasonId = Annotated[int, Path(le=MAX_INT)]

router = APIRouter(prefix="/farms/{farm_id}/fields/{field_id}/seasons", tags=["seasons"])

@router.post("", response_model=SeasonRead, status_code=201)
async def create_season(
    farm_id: FarmId,
    field_id: FieldId,
    data: SeasonCreate,
    current_user: User = Depends(get_current_user),
    service: SeasonService = Depends(get_season_service)
):
    return await service.create(field_id=field_id, farm_id=farm_id, owner_id=current_user.id, data=data)

@router.get("", response_model=SeasonPage, status_code=200)
async def list_seasons(
    farm_id: FarmId,
    field_id: FieldId,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=MAX_INT),
    current_user: User = Depends(get_current_user),
    service: SeasonService = Depends(get_season_service)
):
    seasons, total = await service.list(field_id=field_id, farm_id=farm_id, owner_id=current_user.id, limit=limit, offset=offset)
    return SeasonPage(items=seasons, total=total, limit=limit, offset=offset)

@router.get("/{season_id}", response_model=SeasonRead, status_code=200)
async def get_one_season(
    season_id: SeasonId,
    farm_id: FarmId,
    field_id: FieldId,
    current_user: User = Depends(get_current_user),
    service: SeasonService = Depends(get_season_service)
):
    return await service.get(season_id=season_id, field_id=field_id, farm_id=farm_id, owner_id=current_user.id)

@router.patch("/{season_id}", response_model=SeasonRead, status_code=200)
async def patch_season(
    season_id: SeasonId,
    farm_id: FarmId,
    field_id: FieldId,
    data: SeasonUpdate,
    current_user: User = Depends(get_current_user),
    service: SeasonService = Depends(get_season_service)
):
    return await service.update(season_id=season_id, field_id=field_id, farm_id=farm_id, owner_id=current_user.id, data=data)

@router.delete("/{season_id}", status_code=204)
async def delete_season(
    season_id: SeasonId,
    farm_id: FarmId,
    field_id: FieldId,
    current_user: User = Depends(get_current_user),
    service: SeasonService = Depends(get_season_service)
):
    await service.delete(season_id=season_id, field_id=field_id, farm_id=farm_id, owner_id=current_user.id)
