from datetime import datetime, timezone

from app.repositories.user_repository import UserRepository
from app.repositories.refresh_token_repository import RefreshTokenRepository
from app.core.security import hash_password, hash_token, verify_password, create_access_token, create_refresh_token, decode_token
from app.schemas.user import UserCreate
from app.schemas.auth import TokenPair

from app.services.exceptions import EmailAlreadyExists, InactiveUser, InvalidCredentials, InvalidToken

from app.models.user import User

def normalize_email(email: str) -> str:
    return email.strip().lower()


class AuthService:
    def __init__(self, users: UserRepository, tokens: RefreshTokenRepository):
        self.users = users
        self.tokens = tokens

    async def _issue_tokens(self, user_id: int) -> TokenPair:
        access_token = create_access_token(user_id)
        refresh_token = create_refresh_token(user_id)

        payload = decode_token(refresh_token, "refresh")
        expires_at = datetime.fromtimestamp(payload['exp'], timezone.utc)

        await self.tokens.create(user_id=user_id, token_hash=hash_token(refresh_token), expires_at=expires_at)

        return TokenPair(access_token=access_token, refresh_token=refresh_token)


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
            return await self._issue_tokens(user_id=user.id)

    async def refresh(self, refresh_token: str) -> TokenPair:
        # 1. decodifique o token (tipo "refresh")
        # 2. busque o registro no banco pelo hash do token
        # 3. se não existir OU já estiver revogado, lance InvalidToken
        # 4. busque o usuário; se não existir ou estiver inativo, lance InvalidToken
        # 5. revogue o token antigo
        # 6. emita um par novo com o _issue_tokens
        
        payload = decode_token(refresh_token, "refresh")
        stored_refresh_token = await self.tokens.get_by_hash(hash_token(refresh_token))

        if stored_refresh_token is None or stored_refresh_token.revoked_at is not None:
            raise InvalidToken()
        
        user_id = int(payload['sub'])
        user = await self.users.get_by_id(user_id)
        if not user or not user.is_active:
            raise InvalidToken()

        await self.tokens.revoke(stored_refresh_token)

        return await self._issue_tokens(user_id)        

    async def logout(self, refresh_token: str) -> None:
        # 1. decodifique o token (tipo "refresh")
        # 2. busque o registro pelo hash
        # 3. se existir e ainda não estiver revogado, revogue
        decoded = decode_token(refresh_token, "refresh")

        register = await self.tokens.get_by_hash(hash_token(refresh_token))

        if register is not None and not register.revoked_at:
            await self.tokens.revoke(register)




