from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.user_repository import UserRepository
from app.services.auth_services import AuthService
from app.core.database import get_db
from app.schemas.user import UserCreate, UserRead
from app.services.exceptions import EmailAlreadyExists

router = APIRouter(prefix="/auth", tags=["auth"])


def get_auth_service(db: AsyncSession = Depends(get_db)) -> AuthService:
    return AuthService(UserRepository(db))


@router.post("/register", response_model=UserRead, status_code=201)
async def register(data: UserCreate, service: AuthService = Depends(get_auth_service)):
    try:
        return await service.register(data)
    except EmailAlreadyExists:
        raise HTTPException(status_code=409, detail="E-mail já cadastrado")