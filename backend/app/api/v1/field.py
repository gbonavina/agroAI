from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query

from app.api.deps import get_current_user, get_field_service
from app.api.v1.farm import MAX_INT, FarmId
from app.models.user import User
from app.schemas.field import FieldCreate, FieldPage, FieldRead,FieldUpdate
from app.services.field_service import FieldService

FieldId = Annotated[int, Path(le=MAX_INT)]

router = APIRouter(prefix="/farms/{farm_id}/fields", tags=["fields"])

@router.post("", response_model=FieldRead, status_code=201)
async def create_field(
    farm_id: FarmId,
    data: FieldCreate,
    current_user: User = Depends(get_current_user),
    service: FieldService = Depends(get_field_service)
):
    return await service.create(farm_id, current_user.id, data)

@router.get("", response_model=FieldPage, status_code=200)
async def list_fields(
    farm_id: FarmId,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=MAX_INT),
    current_user: User = Depends(get_current_user),
    service: FieldService = Depends(get_field_service)
):
    fields, total = await service.list(farm_id=farm_id, owner_id=current_user.id, limit=limit, offset=offset)
    return FieldPage(items=fields, total=total, limit=limit, offset=offset)

@router.get("/{field_id}", response_model=FieldRead, status_code=200)
async def get_one_field(
    field_id: FieldId,
    farm_id: FarmId,
    current_user: User = Depends(get_current_user),
    service: FieldService = Depends(get_field_service)
):
    return await service.get(field_id=field_id, farm_id=farm_id, owner_id=current_user.id)

@router.patch("/{field_id}", response_model=FieldRead, status_code=200)
async def patch_field(
    field_id: FieldId,
    farm_id: FarmId,
    data: FieldUpdate,
    current_user: User = Depends(get_current_user),
    service: FieldService = Depends(get_field_service)
):
    return await service.update(field_id=field_id, farm_id=farm_id, owner_id=current_user.id, data=data)

@router.delete("/{field_id}", status_code=204)
async def delete_field(
    field_id: FieldId,
    farm_id: FarmId,
    current_user: User = Depends(get_current_user),
    service: FieldService = Depends(get_field_service)
):
    await service.delete(field_id=field_id, farm_id=farm_id, owner_id=current_user.id)