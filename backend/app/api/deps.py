from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import decode_token
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.services.exceptions import InvalidToken
from app.repositories.refresh_token_repository import RefreshTokenRepository
from app.services.auth_services import AuthService
from app.repositories.farm_repository import FarmRepository
from app.services.farm_service import FarmService

from app.repositories.field_repository import FieldRepository
from app.services.field_service import FieldService

from app.repositories.season_repository import SeasonRepository
from app.services.season_service import SeasonService

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

def get_auth_service(db: AsyncSession = Depends(get_db)) -> AuthService:
    return AuthService(UserRepository(db), RefreshTokenRepository(db))

async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    # 1. decodifique o token esperando o tipo "access"
    # 2. pegue o id no "sub"
    # 3. busque o usuário pelo id
    # 4. se não existir ou estiver inativo, é 401
    # 5. devolva o usuário
    try:
        payload = decode_token(token, "access")
    except InvalidToken:
        raise HTTPException(status_code=401, detail="Token invalido", headers={"WWW-Authenticate": "Bearer"})

    user_id = int(payload["sub"])
    user = await UserRepository(db).get_by_id(user_id)

    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Nao autenticado", headers={"WWW-Authenticate": "Bearer"})

    return user

def get_farm_service(db: AsyncSession = Depends(get_db)) -> FarmService:
    return FarmService(FarmRepository(db))

def get_field_service(db: AsyncSession = Depends(get_db)) -> FieldService:
    return FieldService(FieldRepository(db), FarmRepository(db))

def get_season_service(db: AsyncSession = Depends(get_db)) -> SeasonService:
    return SeasonService(SeasonRepository(db), FieldRepository(db), FarmRepository(db))
