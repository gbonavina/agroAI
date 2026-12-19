from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query

from app.api.deps import get_current_user, get_farm_service, get_forecast_service
from app.models.user import User
from app.schemas.farm import FarmCreate, FarmPage, FarmRead, FarmUpdate
from app.schemas.forecast import FarmForecastRead
from app.services.exceptions import FarmNotFound
from app.services.farm_service import FarmService
from app.services.forecast_service import ForecastService

# Maior valor de um INTEGER no Postgres: acima disso a consulta falha.
MAX_INT = 2**31 - 1

FarmId = Annotated[int, Path(le=MAX_INT)]

router = APIRouter(prefix="/farms", tags=["farms"])

@router.post("", response_model=FarmRead, status_code=201)
async def create_farm(
    data: FarmCreate,
    current_user: User = Depends(get_current_user),
    service: FarmService = Depends(get_farm_service),
):
    return await service.create(current_user.id, data)

@router.get("", response_model=FarmPage, status_code=200)
async def list_farms(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=MAX_INT),
    current_user: User = Depends(get_current_user),
    service: FarmService = Depends(get_farm_service),
):
    farms, total = await service.list(current_user.id, limit, offset)
    return FarmPage(items=farms, total=total, limit=limit, offset=offset)

@router.get("/{farm_id}", response_model=FarmRead, status_code=200)
async def get_one_farm(
    farm_id: FarmId, 
    current_user: User = Depends(get_current_user),
    service: FarmService = Depends(get_farm_service)
):
    try:
        farm = await service.get(farm_id=farm_id, owner_id=current_user.id)
    except FarmNotFound:
        raise HTTPException(status_code=404, detail="Fazenda nao encontrada")

    return farm

@router.patch("/{farm_id}", response_model=FarmRead, status_code=200)
async def patch_farm(
    farm_id: FarmId,
    data: FarmUpdate,
    current_user: User = Depends(get_current_user),
    service: FarmService = Depends(get_farm_service)
):
    try:
        updated_farm = await service.update(farm_id, current_user.id, data)
    except FarmNotFound:
        raise HTTPException(status_code=404, detail="Fazenda nao encontrada")

    return updated_farm

@router.delete("/{farm_id}", status_code=204)
async def delete_farm(
    farm_id: FarmId,
    current_user: User = Depends(get_current_user),
    service: FarmService = Depends(get_farm_service)
):
    try:
        await service.delete(farm_id, current_user.id)
    except FarmNotFound:
        raise HTTPException(status_code=404, detail="Fazenda nao encontrada")


@router.get("/{farm_id}/forecast", response_model=FarmForecastRead)
async def get_farm_forecast(
    farm_id: FarmId,
    current_user: User = Depends(get_current_user),
    service: ForecastService = Depends(get_forecast_service),
):
    """Previsão de 7 dias. Responde 503 se a Open-Meteo estiver fora do ar."""
    return await service.for_farm(farm_id, current_user.id)
