import asyncio
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api.deps import get_session_factory
from app.core.config import settings
from app.core.database import get_db
from app.core.redis import get_redis
from app.main import app
from app.models import Base

# Banco 15 do Redis do docker-compose, separado do que o app usa em desenvolvimento.
TEST_REDIS_URL = "redis://localhost:6379/15"

DEV_URL = make_url(settings.test_database_url or settings.database_url)
TEST_URL = DEV_URL.set(database=f"{DEV_URL.database}_test")

# Os testes apagam e recriam tabelas: nunca em um servidor remoto, como o Neon de produção.
if DEV_URL.host not in ("localhost", "127.0.0.1", "::1", "db"):
    raise RuntimeError("Defina TEST_DATABASE_URL com um Postgres local para rodar os testes")


async def _prepare_database() -> None:
    """Cria o banco de teste, se preciso, e recria as tabelas nele."""
    admin = create_async_engine(DEV_URL, isolation_level="AUTOCOMMIT", poolclass=NullPool)
    async with admin.connect() as conn:
        exists = await conn.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": TEST_URL.database}
        )
        if not exists:
            await conn.execute(text(f'CREATE DATABASE "{TEST_URL.database}"'))

    engine = create_async_engine(TEST_URL, poolclass=NullPool)
    async with engine.begin() as conn:
        # O tipo geometry dos talhões vem do PostGIS, que precisa existir no banco de teste.
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
        # O embedding dos chunks usa o tipo vector, do pgvector.
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)


@pytest.fixture(scope="session")
def database_url() -> URL:
    asyncio.run(_prepare_database())
    return TEST_URL


@pytest_asyncio.fixture
async def db_session(database_url: URL) -> AsyncIterator[AsyncSession]:
    """Sessão cujos commits são desfeitos ao fim de cada teste."""
    engine = create_async_engine(database_url, poolclass=NullPool)
    async with engine.connect() as conn:
        transaction = await conn.begin()
        session_factory = async_sessionmaker(
            conn, expire_on_commit=False, join_transaction_mode="create_savepoint"
        )
        async with session_factory() as session:
            yield session
        await transaction.rollback()


@pytest_asyncio.fixture
async def redis() -> AsyncIterator[Redis]:
    """Redis sem o que outros testes deixaram."""
    async with Redis.from_url(TEST_REDIS_URL) as connection:
        patterns = ("question-limit:*", "forecast:*", "municipality-center:*", "climate-profile:*")
        keys = [key for p in patterns async for key in connection.scan_iter(p)]
        if keys:
            await connection.delete(*keys)
        yield connection


@pytest_asyncio.fixture
async def client(db_session: AsyncSession, redis: Redis) -> AsyncIterator[AsyncClient]:
    async def override_get_db() -> AsyncIterator[AsyncSession]:
        yield db_session

    # a geração da resposta abre a própria sessão: aqui, na mesma conexão do teste
    session_factory = async_sessionmaker(
        db_session.bind, expire_on_commit=False, join_transaction_mode="create_savepoint"
    )

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_redis] = lambda: redis
    app.dependency_overrides[get_session_factory] = lambda: session_factory
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            yield ac
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_redis, None)
        app.dependency_overrides.pop(get_session_factory, None)
