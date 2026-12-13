from datetime import datetime

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import verify_password
from app.models.user import User
from app.repositories.refresh_token_repository import RefreshTokenRepository
from app.repositories.user_repository import UserRepository
from app.services.auth_services import AuthService

URL = "/api/v1/auth/register"
EMAIL = "produtor@example.com"
PASSWORD = "senha-segura-123"


async def count_users(session: AsyncSession) -> int:
    return await session.scalar(select(func.count()).select_from(User)) or 0


async def test_register_returns_created_user(client: AsyncClient):
    response = await client.post(URL, json={"email": EMAIL, "password": PASSWORD})

    assert response.status_code == 201
    body = response.json()
    # Comparar as chaves garante que nem a senha nem o hash vazam na resposta.
    assert body.keys() == {"id", "email", "is_active", "created_at"}
    assert isinstance(body["id"], int)
    assert body["email"] == EMAIL
    assert body["is_active"] is True
    assert datetime.fromisoformat(body["created_at"]).tzinfo is not None


async def test_register_stores_user_with_hashed_password(
    client: AsyncClient, db_session: AsyncSession
):
    response = await client.post(URL, json={"email": EMAIL, "password": PASSWORD})
    assert response.status_code == 201

    user = await db_session.scalar(select(User).where(User.email == EMAIL))

    assert user is not None
    assert user.id == response.json()["id"]
    assert user.hashed_password != PASSWORD
    assert verify_password(PASSWORD, user.hashed_password)
    assert not verify_password("outra-senha-123", user.hashed_password)


async def test_register_duplicate_email_returns_409(
    client: AsyncClient, db_session: AsyncSession
):
    first = await client.post(URL, json={"email": EMAIL, "password": PASSWORD})
    assert first.status_code == 201

    second = await client.post(URL, json={"email": EMAIL, "password": "outra-senha-123"})

    assert second.status_code == 409
    assert second.json() == {"detail": "E-mail já cadastrado"}
    assert await count_users(db_session) == 1
    user = await db_session.scalar(select(User).where(User.email == EMAIL))
    assert user is not None
    assert verify_password(PASSWORD, user.hashed_password)


async def test_register_email_is_case_insensitive(client: AsyncClient, db_session: AsyncSession):
    first = await client.post(URL, json={"email": "Produtor@Example.com", "password": PASSWORD})
    assert first.status_code == 201
    assert first.json()["email"] == EMAIL

    second = await client.post(URL, json={"email": EMAIL, "password": PASSWORD})

    assert second.status_code == 409
    assert await count_users(db_session) == 1


async def test_login_service_email_is_case_insensitive(
    client: AsyncClient, db_session: AsyncSession
):
    response = await client.post(URL, json={"email": EMAIL, "password": PASSWORD})
    assert response.status_code == 201

    service = AuthService(UserRepository(db_session), RefreshTokenRepository(db_session))
    tokens = await service.login("PRODUTOR@example.com", PASSWORD)

    assert tokens.access_token


async def test_register_concurrent_duplicate_returns_409(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
):
    first = await client.post(URL, json={"email": EMAIL, "password": PASSWORD})
    assert first.status_code == 201

    # Simula a corrida: a verificação não enxerga o usuário que o outro cadastro gravou.
    async def user_not_visible_yet(self: UserRepository, email: str) -> None:
        return None

    monkeypatch.setattr(UserRepository, "get_by_email", user_not_visible_yet)
    second = await client.post(URL, json={"email": EMAIL, "password": PASSWORD})

    assert second.status_code == 409
    assert second.json() == {"detail": "E-mail já cadastrado"}
    assert await count_users(db_session) == 1


async def test_register_accepts_different_emails(client: AsyncClient, db_session: AsyncSession):
    for email in (EMAIL, "agronomo@example.com"):
        response = await client.post(URL, json={"email": email, "password": PASSWORD})
        assert response.status_code == 201

    assert await count_users(db_session) == 2


async def test_register_ignores_privileged_fields(client: AsyncClient):
    response = await client.post(
        URL, json={"email": EMAIL, "password": PASSWORD, "is_active": False}
    )

    assert response.status_code == 201
    assert response.json()["is_active"] is True


@pytest.mark.parametrize("length", [8, 128])
async def test_register_accepts_password_at_length_limits(client: AsyncClient, length: int):
    response = await client.post(URL, json={"email": EMAIL, "password": "a" * length})

    assert response.status_code == 201


@pytest.mark.parametrize(
    ("payload", "invalid_field"),
    [
        pytest.param({"email": "invalido", "password": PASSWORD}, "email", id="email-invalido"),
        pytest.param({"email": "", "password": PASSWORD}, "email", id="email-vazio"),
        pytest.param({"password": PASSWORD}, "email", id="sem-email"),
        pytest.param({"email": EMAIL}, "password", id="sem-senha"),
        pytest.param({"email": EMAIL, "password": "a" * 7}, "password", id="senha-curta"),
        pytest.param({"email": EMAIL, "password": "a" * 129}, "password", id="senha-longa"),
    ],
)
async def test_register_invalid_payload_returns_422(
    client: AsyncClient, db_session: AsyncSession, payload: dict[str, str], invalid_field: str
):
    response = await client.post(URL, json=payload)

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["body", invalid_field]]
    assert await count_users(db_session) == 0
