from app.repositories.user_repository import UserRepository
from app.core.security import hash_password, verify_password, create_access_token, create_refresh_token
from app.schemas.user import UserCreate
from app.schemas.auth import TokenPair

from app.services.exceptions import EmailAlreadyExists, InactiveUser, InvalidCredentials

from app.models.user import User

def normalize_email(email: str) -> str:
    return email.strip().lower()


class AuthService:
    def __init__(self, users: UserRepository):
        self.users = users

    async def register(self, data: UserCreate) -> User:
        # 1. se o e-mail já existe, lance EmailAlreadyExists
        # 2. gere o hash da senha
        # 3. crie o usuário pelo repository e retorne
        email = normalize_email(data.email)
        existing = await self.users.get_by_email(email)

        if existing:
            raise EmailAlreadyExists()
        else:
            return await self.users.create(email=email, hashed_password=hash_password(data.password))

    async def login(self, email: str, password: str) -> TokenPair:
        # 1. busque o usuário pelo e-mail
        # 2. se não existir OU a senha não conferir, lance InvalidCredentials
        # 3. gere os dois tokens e retorne um TokenPair
        user = await self.users.get_by_email(normalize_email(email))

        if not user or not verify_password(password=password, hashed=user.hashed_password):
            raise InvalidCredentials()

        elif not user.is_active:
            raise InactiveUser()
        
        else:
            access_token = create_access_token(user.id)
            refresh_token = create_refresh_token(user.id)

            return TokenPair(access_token=access_token, refresh_token=refresh_token)