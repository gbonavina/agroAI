from datetime import UTC, datetime, timedelta

import jwt
import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import security
from app.core.config import settings
from app.core.security import create_refresh_token, hash_token
from app.models.refresh_token import RefreshToken

REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"
REFRESH_URL = "/api/v1/auth/refresh"
LOGOUT_URL = "/api/v1/auth/logout"
EMAIL = "produtor@example.com"
PASSWORD = "senha-segura-123"


async def login(client: AsyncClient) -> dict[str, str]:
    response = await client.post(LOGIN_URL, data={"username": EMAIL, "password": PASSWORD})
    assert response.status_code == 200
    return response.json()


async def get_revoked_at(session: AsyncSession, token: str) -> datetime | None:
    # O rollback descarta o que não teve commit: só enxergamos o que foi de fato gravado.
    await session.rollback()
    result = await session.execute(
        select(RefreshToken.revoked_at).where(RefreshToken.token_hash == hash_token(token))
    )
    return result.scalar_one()


def encode_token(key: str = settings.secret_key, **overrides: object) -> str:
    payload = {
        "sub": "1",
        "exp": datetime.now(UTC) + timedelta(days=1),
        "type": "refresh",
        **overrides,
    }
    return jwt.encode(payload, key, algorithm=settings.jwt_algorithm)


@pytest.fixture
async def user_id(client: AsyncClient) -> int:
    response = await client.post(REGISTER_URL, json={"email": EMAIL, "password": PASSWORD})
    assert response.status_code == 201
    return response.json()["id"]


@pytest.fixture
async def tokens(client: AsyncClient, user_id: int) -> dict[str, str]:
    return await login(client)


async def test_logout_returns_204_and_revokes_token(
    client: AsyncClient, db_session: AsyncSession, tokens: dict[str, str]
):
    assert await get_revoked_at(db_session, tokens["refresh_token"]) is None

    response = await client.post(LOGOUT_URL, json={"refresh_token": tokens["refresh_token"]})

    assert response.status_code == 204
    assert response.content == b""
    assert await get_revoked_at(db_session, tokens["refresh_token"]) is not None


async def test_refresh_is_rejected_after_logout(client: AsyncClient, tokens: dict[str, str]):
    body = {"refresh_token": tokens["refresh_token"]}
    assert (await client.post(LOGOUT_URL, json=body)).status_code == 204

    response = await client.post(REFRESH_URL, json=body)

    assert response.status_code == 401


async def test_logout_twice_keeps_original_revocation_date(
    client: AsyncClient, db_session: AsyncSession, tokens: dict[str, str]
):
    body = {"refresh_token": tokens["refresh_token"]}
    assert (await client.post(LOGOUT_URL, json=body)).status_code == 204
    revoked_at = await get_revoked_at(db_session, tokens["refresh_token"])

    response = await client.post(LOGOUT_URL, json=body)

    assert response.status_code == 204
    assert await get_revoked_at(db_session, tokens["refresh_token"]) == revoked_at


async def test_logout_keeps_other_sessions_active(
    client: AsyncClient,
    db_session: AsyncSession,
    tokens: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
):
    # Validades diferentes garantem tokens diferentes mesmo com logins no mesmo segundo.
    monkeypatch.setattr(settings, "refresh_token_expire_days", 5)
    other = await login(client)
    monkeypatch.setattr(settings, "refresh_token_expire_days", 3)

    response = await client.post(LOGOUT_URL, json={"refresh_token": tokens["refresh_token"]})

    assert response.status_code == 204
    assert await get_revoked_at(db_session, other["refresh_token"]) is None
    refreshed = await client.post(REFRESH_URL, json={"refresh_token": other["refresh_token"]})
    assert refreshed.status_code == 200


async def test_logout_with_unregistered_token_returns_204(
    client: AsyncClient, db_session: AsyncSession, user_id: int
):
    response = await client.post(
        LOGOUT_URL, json={"refresh_token": create_refresh_token(user_id)}
    )

    assert response.status_code == 204
    assert await db_session.scalar(select(func.count()).select_from(RefreshToken)) == 0


async def test_logout_with_access_token_returns_401(
    client: AsyncClient, db_session: AsyncSession, tokens: dict[str, str]
):
    response = await client.post(LOGOUT_URL, json={"refresh_token": tokens["access_token"]})

    assert response.status_code == 401
    assert response.json() == {"detail": "Refresh token invalido"}
    assert await get_revoked_at(db_session, tokens["refresh_token"]) is None


@pytest.mark.parametrize(
    "token",
    [
        pytest.param("nao-e-um-jwt", id="malformado"),
        pytest.param("", id="vazio"),
        pytest.param(encode_token(key="outra-chave-" * 4), id="assinatura-errada"),
    ],
)
async def test_logout_with_invalid_token_returns_401(client: AsyncClient, token: str):
    response = await client.post(LOGOUT_URL, json={"refresh_token": token})

    assert response.status_code == 401
    assert response.json() == {"detail": "Refresh token invalido"}


async def test_logout_with_expired_token_returns_401(client: AsyncClient):
    expired = encode_token(exp=datetime.now(UTC) - timedelta(minutes=1))

    response = await client.post(LOGOUT_URL, json={"refresh_token": expired})

    assert response.status_code == 401


async def test_logout_without_token_returns_422(client: AsyncClient):
    response = await client.post(LOGOUT_URL, json={})

    assert response.status_code == 422
    assert [e["loc"] for e in response.json()["detail"]] == [["body", "refresh_token"]]


async def test_login_after_logout_in_same_second_issues_usable_token(
    client: AsyncClient, user_id: int, monkeypatch: pytest.MonkeyPatch
):
    # Congela o relógio: o "exp" do JWT só tem precisão de segundos.
    now = datetime.now(UTC)

    class FrozenDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return now

    monkeypatch.setattr(security, "datetime", FrozenDatetime)
    first = await login(client)
    body = {"refresh_token": first["refresh_token"]}
    assert (await client.post(LOGOUT_URL, json=body)).status_code == 204

    second = await login(client)

    assert second["refresh_token"] != first["refresh_token"]
