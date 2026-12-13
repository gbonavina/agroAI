from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.user_repository import UserRepository
from app.services.auth_services import AuthService
from app.core.database import get_db
from app.schemas.user import UserCreate, UserRead
from app.services.exceptions import EmailAlreadyExists, InactiveUser, InvalidCredentials, InvalidToken
from app.schemas.auth import RefreshRequest, TokenPair
from app.repositories.refresh_token_repository import RefreshTokenRepository

router = APIRouter(prefix="/auth", tags=["auth"])


def get_auth_service(db: AsyncSession = Depends(get_db)) -> AuthService:
    return AuthService(UserRepository(db), RefreshTokenRepository(db))

@router.post("/register", response_model=UserRead, status_code=201)
async def register(data: UserCreate, service: AuthService = Depends(get_auth_service)):
    try:
        return await service.register(data)
    except EmailAlreadyExists:
        raise HTTPException(status_code=409, detail="E-mail já cadastrado")

@router.post("/login", response_model=TokenPair)
async def login(
    form: OAuth2PasswordRequestForm = Depends(),
    service: AuthService = Depends(get_auth_service),
):
    try:
        return await service.login(email=form.username, password=form.password)
    except InvalidCredentials:
        raise HTTPException(status_code=401, detail="Credenciais erradas", headers={"WWW-Authenticate": "Bearer"})
    except InactiveUser:
        raise HTTPException(status_code=403, detail="Usuário inativo")

@router.post("/refresh", response_model=TokenPair)
async def refresh(data: RefreshRequest, service: AuthService = Depends(get_auth_service)):
    try:
        return await service.refresh(data.refresh_token)
    except InvalidToken:
        raise HTTPException(status_code=401, headers={"WWW-Authenticate": "Bearer"})

@router.post("/logout", status_code=204)
async def logout(data: RefreshRequest, service: AuthService = Depends(get_auth_service)):
    try:
        return await service.logout(data.refresh_token)
    except InvalidToken:
        raise HTTPException(status_code=401, detail="Refresh token invalido")
