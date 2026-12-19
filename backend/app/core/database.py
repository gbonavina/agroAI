from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from app.core.config import settings

# O Neon fecha as conexões quando hiberna; o pre_ping troca as que caíram antes de usar.
engine = create_async_engine(settings.database_url, echo=True, pool_pre_ping=True)

SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def get_db():
    async with SessionLocal() as session:
        yield session