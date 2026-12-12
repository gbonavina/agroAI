from app.repositories.user_repository import UserRepository
from app.core.security import hash_password, verify_password, create_access_token, create_refresh_token, decode_token
from app.schemas.user import UserCreate
from app.schemas.auth import TokenPair

from app.services.exceptions import EmailAlreadyExists, InactiveUser, InvalidCredentials, InvalidToken

from app.models.user import User

def normalize_email(email: str) -> str:
    return email.strip().lower()


class AuthService:
    def __init__(self, users: UserRepository):
        self.users = users

    async def register(self, data: UserCreate) -> User:
        email = normalize_email(data.email)
        existing = await self.users.get_by_email(email)

        if existing:
            raise EmailAlreadyExists()
        else:
            return await self.users.create(email=email, hashed_password=hash_password(data.password))

    async def login(self, email: str, password: str) -> TokenPair:
        user = await self.users.get_by_email(normalize_email(email))

        if not user or not verify_password(password=password, hashed=user.hashed_password):
            raise InvalidCredentials()

        elif not user.is_active:
            raise InactiveUser()
        
        else:
            access_token = create_access_token(user.id)
            refresh_token = create_refresh_token(user.id)

            return TokenPair(access_token=access_token, refresh_token=refresh_token)

    async def refresh(self, refresh_token: str) -> TokenPair:
        # 1. decodifique o token esperando o tipo "refresh"
        #    (se for inválido, o decode_token já lança InvalidToken)
        # 2. pegue o id do usuário no "sub" e converta para int
        # 3. busque o usuário pelo id
        # 4. se ele não existir ou estiver inativo, lance InvalidToken
        # 5. gere um novo access token e devolva um TokenPair
        
        payload = decode_token(refresh_token, "refresh")

        user_id = int(payload['sub'])
        user = await self.users.get_by_id(user_id)
        if not user or not user.is_active:
            raise InvalidToken()

        return TokenPair(access_token=create_access_token(user_id), refresh_token=refresh_token)




