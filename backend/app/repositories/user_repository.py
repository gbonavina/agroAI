from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.services.exceptions import EmailAlreadyExists

class UserRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_email(self, email: str) -> User | None:
        stmt = select(User).where(User.email == email)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id(self, user_id: int) -> User | None:
        return await self.session.get(User, user_id)

    async def create(self, email: str, hashed_password: str) -> User:
        new_user = User(email=email, hashed_password=hashed_password)
        
        self.session.add(new_user)

        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            # Outro cadastro com o mesmo e-mail foi gravado depois da verificação do service.
            if "ix_users_email" in str(exc.orig):
                raise EmailAlreadyExists() from exc
            raise
        await self.session.refresh(new_user)

        return new_user