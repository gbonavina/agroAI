import asyncio
from collections.abc import AsyncIterator, Iterator

import pytest
from httpx import AsyncClient
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    get_chat_model,
    get_embedding_provider,
    get_question_limiter,
    get_scope_filter,
)
from app.core.redis import get_redis
from app.core.security import create_access_token
from app.main import app
from app.models.document_chunk import EMBEDDING_DIM
from app.models.user import User
from app.services.exceptions import QuestionLimitReached
from app.services.question_limiter import QuestionLimiter
from tests.test_rag import FakeLLM, FakeScopeFilter

BODY = {"question": "Como controlar a broca-do-café?"}
ROUTES = ["/api/v1/rag/ask", "/api/v1/rag/ask/stream", "/api/v1/rag/search"]
LIMIT = 2


class CountingEmbedder:
    def __init__(self) -> None:
        self.calls = 0

    async def embed(self, texts: list[str]) -> list[list[float]]:
        self.calls += 1
        return [[1.0] + [0.0] * (EMBEDDING_DIM - 1) for _ in texts]


@pytest.fixture
def embedder() -> Iterator[CountingEmbedder]:
    fake = CountingEmbedder()
    app.dependency_overrides[get_embedding_provider] = lambda: fake
    app.dependency_overrides[get_chat_model] = lambda: FakeLLM()
    app.dependency_overrides[get_scope_filter] = lambda: FakeScopeFilter()
    yield fake
    app.dependency_overrides.pop(get_embedding_provider, None)
    app.dependency_overrides.pop(get_chat_model, None)
    app.dependency_overrides.pop(get_scope_filter, None)


@pytest.fixture
def low_limit(redis: Redis) -> Iterator[None]:
    app.dependency_overrides[get_question_limiter] = lambda: QuestionLimiter(redis, LIMIT, 3600)
    yield
    app.dependency_overrides.pop(get_question_limiter, None)


async def headers_for(session: AsyncSession, email: str) -> dict[str, str]:
    user = User(email=email, hashed_password="nao-usado", is_active=True)
    session.add(user)
    await session.commit()
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


@pytest.mark.parametrize("route", ROUTES)
async def test_over_the_limit_returns_429_without_calling_openai(
    client: AsyncClient,
    db_session: AsyncSession,
    embedder: CountingEmbedder,
    low_limit: None,
    route: str,
) -> None:
    headers = await headers_for(db_session, "a@example.com")
    for _ in range(LIMIT):
        assert (await client.post(route, json=BODY, headers=headers)).status_code == 200

    response = await client.post(route, json=BODY, headers=headers)

    assert response.status_code == 429
    assert "60 minutos" in response.json()["detail"]
    assert 3590 <= int(response.headers["Retry-After"]) <= 3600
    assert embedder.calls == LIMIT


async def test_routes_share_the_limit_but_users_do_not(
    client: AsyncClient, db_session: AsyncSession, embedder: CountingEmbedder, low_limit: None
) -> None:
    first = await headers_for(db_session, "a@example.com")
    second = await headers_for(db_session, "b@example.com")

    statuses = [(await client.post(r, json=BODY, headers=first)).status_code for r in ROUTES]

    assert statuses == [200, 200, 429]
    assert (await client.post(ROUTES[0], json=BODY, headers=second)).status_code == 200


async def test_rejected_questions_do_not_count(
    client: AsyncClient, db_session: AsyncSession, embedder: CountingEmbedder, low_limit: None
) -> None:
    headers = await headers_for(db_session, "a@example.com")
    for _ in range(LIMIT):
        short = await client.post(ROUTES[0], json={"question": "oi"}, headers=headers)
        unknown = await client.post(
            ROUTES[0], json={**BODY, "conversation_id": 2**31 - 1}, headers=headers
        )
        assert (short.status_code, unknown.status_code) == (422, 404)

    assert (await client.post(ROUTES[0], json=BODY, headers=headers)).status_code == 200


async def test_simultaneous_questions_do_not_pass_the_limit(redis: Redis) -> None:
    limiter = QuestionLimiter(redis, limit=5, window_seconds=60)

    results = await asyncio.gather(*(limiter.check(1) for _ in range(20)), return_exceptions=True)

    assert results.count(None) == 5
    assert sum(isinstance(r, QuestionLimitReached) for r in results) == 15


async def test_can_ask_again_after_the_window(redis: Redis) -> None:
    limiter = QuestionLimiter(redis, limit=1, window_seconds=1)
    await limiter.check(1)
    with pytest.raises(QuestionLimitReached):
        await limiter.check(1)

    await asyncio.sleep(1.1)

    await limiter.check(1)


@pytest.fixture
async def broken_redis(client: AsyncClient) -> AsyncIterator[None]:
    # depende do client para trocar o Redis depois dele; a porta 1 recusa a conexão
    async with Redis.from_url("redis://localhost:1", socket_connect_timeout=1) as connection:
        app.dependency_overrides[get_redis] = lambda: connection
        yield


@pytest.mark.parametrize("route", ROUTES)
async def test_without_redis_refuses_instead_of_spending(
    client: AsyncClient,
    db_session: AsyncSession,
    embedder: CountingEmbedder,
    broken_redis: None,
    route: str,
) -> None:
    headers = await headers_for(db_session, "a@example.com")

    response = await client.post(route, json=BODY, headers=headers)

    assert response.status_code == 503
    assert embedder.calls == 0
