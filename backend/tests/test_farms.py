from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import create_access_token, create_refresh_token
from app.models.farm import Farm
from app.models.user import User

URL = "/api/v1/farms"
FARM = {"name": "Fazenda Boa Vista", "municipality": "Sorriso", "state": "MT"}
MAX_INT = 2**31 - 1
NOT_FOUND = {"detail": "Fazenda nao encontrada"}


def auth(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


async def create_user(session: AsyncSession, email: str, is_active: bool = True) -> User:
    user = User(email=email, hashed_password="nao-usado", is_active=is_active)
    session.add(user)
    await session.commit()
    return user


async def create_farm(
    client: AsyncClient, headers: dict[str, str], **overrides: str
) -> dict[str, Any]:
    response = await client.post(URL, json={**FARM, **overrides}, headers=headers)
    assert response.status_code == 201
    return response.json()


async def count_farms(session: AsyncSession) -> int:
    # O rollback descarta o que não teve commit: só contamos o que foi de fato gravado.
    await session.rollback()
    return await session.scalar(select(func.count()).select_from(Farm)) or 0


async def get_stored(session: AsyncSession, farm_id: int) -> dict[str, Any]:
    await session.rollback()
    result = await session.execute(
        select(Farm.owner_id, Farm.name, Farm.municipality, Farm.state).where(Farm.id == farm_id)
    )
    return dict(result.mappings().one())


@pytest.fixture
async def owner_id(db_session: AsyncSession) -> int:
    return (await create_user(db_session, "produtor@example.com")).id


@pytest.fixture
def headers(owner_id: int) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(owner_id)}"}


@pytest.fixture
async def other_headers(db_session: AsyncSession) -> dict[str, str]:
    return auth(await create_user(db_session, "vizinho@example.com"))


# --- Autenticação ---


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", URL),
        ("GET", URL),
        ("GET", f"{URL}/1"),
        ("PATCH", f"{URL}/1"),
        ("DELETE", f"{URL}/1"),
    ],
)
async def test_routes_without_token_return_401(client: AsyncClient, method: str, path: str):
    response = await client.request(method, path)

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


async def test_malformed_token_returns_401(client: AsyncClient):
    response = await client.get(URL, headers={"Authorization": "Bearer nao-e-um-jwt"})

    assert response.status_code == 401


async def test_refresh_token_is_not_accepted_as_access_token(client: AsyncClient, owner_id: int):
    token = create_refresh_token(owner_id)

    response = await client.get(URL, headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


async def test_expired_token_returns_401(
    client: AsyncClient, owner_id: int, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(settings, "access_token_expire_minutes", -1)
    token = create_access_token(owner_id)

    response = await client.get(URL, headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


async def test_inactive_user_returns_401(client: AsyncClient, db_session: AsyncSession):
    user = await create_user(db_session, "inativo@example.com", is_active=False)

    response = await client.get(URL, headers=auth(user))

    assert response.status_code == 401


# --- POST /farms ---


async def test_create_returns_and_stores_farm(
    client: AsyncClient, db_session: AsyncSession, owner_id: int, headers: dict[str, str]
):
    response = await client.post(URL, json=FARM, headers=headers)

    assert response.status_code == 201
    body = response.json()
    assert body.keys() == {"id", "name", "municipality", "state", "created_at", "updated_at"}
    assert {key: body[key] for key in FARM} == FARM
    assert datetime.fromisoformat(body["created_at"]).tzinfo is not None
    assert await get_stored(db_session, body["id"]) == {**FARM, "owner_id": owner_id}


async def test_create_ignores_owner_id_from_body(
    client: AsyncClient,
    db_session: AsyncSession,
    owner_id: int,
    headers: dict[str, str],
):
    other = await create_user(db_session, "vizinho@example.com")

    response = await client.post(URL, json={**FARM, "owner_id": other.id}, headers=headers)

    assert response.status_code == 201
    assert (await get_stored(db_session, response.json()["id"]))["owner_id"] == owner_id


@pytest.mark.parametrize("field", ["name", "municipality"])
@pytest.mark.parametrize("length", [1, 120])
async def test_create_accepts_text_at_length_limits(
    client: AsyncClient, headers: dict[str, str], field: str, length: int
):
    response = await client.post(URL, json={**FARM, field: "a" * length}, headers=headers)

    assert response.status_code == 201


@pytest.mark.parametrize("field", ["name", "municipality", "state"])
async def test_create_without_required_field_returns_422(
    client: AsyncClient, db_session: AsyncSession, headers: dict[str, str], field: str
):
    payload = {key: value for key, value in FARM.items() if key != field}

    response = await client.post(URL, json=payload, headers=headers)

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["body", field]]
    assert await count_farms(db_session) == 0


INVALID_VALUES = [
    pytest.param("name", "", id="nome-vazio"),
    pytest.param("name", "   ", id="nome-so-espacos"),
    pytest.param("name", "a" * 121, id="nome-longo"),
    pytest.param("municipality", "", id="municipio-vazio"),
    pytest.param("municipality", "   ", id="municipio-so-espacos"),
    pytest.param("municipality", "a" * 121, id="municipio-longo"),
    pytest.param("state", "XX", id="uf-inexistente"),
    pytest.param("state", "mt", id="uf-minuscula"),
]


@pytest.mark.parametrize(("field", "value"), INVALID_VALUES)
async def test_create_with_invalid_value_returns_422(
    client: AsyncClient, db_session: AsyncSession, headers: dict[str, str], field: str, value: str
):
    response = await client.post(URL, json={**FARM, field: value}, headers=headers)

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["body", field]]
    assert await count_farms(db_session) == 0


async def test_create_strips_surrounding_spaces(client: AsyncClient, headers: dict[str, str]):
    farm = await create_farm(client, headers, name="  Boa Vista ", municipality=" Sorriso  ")

    assert (farm["name"], farm["municipality"]) == ("Boa Vista", "Sorriso")


# --- GET /farms ---


async def test_list_without_farms_returns_empty_page(client: AsyncClient, headers: dict[str, str]):
    response = await client.get(URL, headers=headers)

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "limit": 20, "offset": 0}


async def test_list_returns_only_own_farms(
    client: AsyncClient, headers: dict[str, str], other_headers: dict[str, str]
):
    farm = await create_farm(client, headers)
    await create_farm(client, other_headers, name="Fazenda do Vizinho")

    response = await client.get(URL, headers=headers)

    assert response.status_code == 200
    assert response.json()["items"] == [farm]
    assert response.json()["total"] == 1


async def test_list_paginates_in_creation_order(client: AsyncClient, headers: dict[str, str]):
    ids = [(await create_farm(client, headers, name=f"Fazenda {i}"))["id"] for i in range(5)]

    for offset, expected in [(0, ids[:2]), (2, ids[2:4]), (4, ids[4:]), (5, [])]:
        response = await client.get(URL, params={"limit": 2, "offset": offset}, headers=headers)

        assert response.status_code == 200
        body = response.json()
        assert [farm["id"] for farm in body["items"]] == expected
        assert (body["total"], body["limit"], body["offset"]) == (5, 2, offset)


@pytest.mark.parametrize("limit", [1, 100])
async def test_list_accepts_limit_at_bounds(
    client: AsyncClient, headers: dict[str, str], limit: int
):
    response = await client.get(URL, params={"limit": limit}, headers=headers)

    assert response.status_code == 200


@pytest.mark.parametrize(
    ("param", "value"),
    [("limit", 0), ("limit", 101), ("limit", "abc"), ("offset", -1), ("offset", MAX_INT + 1)],
)
async def test_list_with_invalid_pagination_returns_422(
    client: AsyncClient, headers: dict[str, str], param: str, value: int | str
):
    response = await client.get(URL, params={param: value}, headers=headers)

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["query", param]]


async def test_list_accepts_max_offset(client: AsyncClient, headers: dict[str, str]):
    response = await client.get(URL, params={"offset": MAX_INT}, headers=headers)

    assert response.status_code == 200
    assert response.json()["items"] == []


# --- GET /farms/{farm_id} ---


async def test_get_returns_farm(client: AsyncClient, headers: dict[str, str]):
    farm = await create_farm(client, headers)

    response = await client.get(f"{URL}/{farm['id']}", headers=headers)

    assert response.status_code == 200
    assert response.json() == farm


async def test_get_with_non_integer_id_returns_422(client: AsyncClient, headers: dict[str, str]):
    response = await client.get(f"{URL}/abc", headers=headers)

    assert response.status_code == 422


# --- PATCH /farms/{farm_id} ---


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"name": "Fazenda Nova"}, id="nome"),
        pytest.param({"municipality": "Sinop"}, id="municipio"),
        pytest.param({"state": "GO"}, id="uf"),
        pytest.param({"name": "Nova", "municipality": "Rio Verde", "state": "GO"}, id="todos"),
    ],
)
async def test_patch_changes_only_sent_fields(
    client: AsyncClient,
    db_session: AsyncSession,
    owner_id: int,
    headers: dict[str, str],
    changes: dict[str, str],
):
    farm = await create_farm(client, headers)

    response = await client.patch(f"{URL}/{farm['id']}", json=changes, headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert {key: body[key] for key in FARM} == {**FARM, **changes}
    assert await get_stored(db_session, farm["id"]) == {**FARM, **changes, "owner_id": owner_id}


@pytest.mark.parametrize(
    "payload",
    [
        pytest.param({}, id="vazio"),
        pytest.param({"name": None, "municipality": None, "state": None}, id="nulos"),
    ],
)
async def test_patch_without_values_keeps_farm(
    client: AsyncClient, headers: dict[str, str], payload: dict[str, None]
):
    farm = await create_farm(client, headers)

    response = await client.patch(f"{URL}/{farm['id']}", json=payload, headers=headers)

    assert response.status_code == 200
    assert response.json() == farm


async def test_patch_refreshes_updated_at(
    client: AsyncClient, db_session: AsyncSession, headers: dict[str, str]
):
    farm = await create_farm(client, headers)
    # O now() do Postgres não avança dentro da transação do teste, então envelhecemos a linha.
    old = datetime.now(UTC) - timedelta(days=1)
    await db_session.execute(
        update(Farm).where(Farm.id == farm["id"]).values(created_at=old, updated_at=old)
    )
    await db_session.commit()

    response = await client.patch(
        f"{URL}/{farm['id']}", json={"name": "Fazenda Nova"}, headers=headers
    )

    assert response.status_code == 200
    assert datetime.fromisoformat(response.json()["updated_at"]) > old
    assert datetime.fromisoformat(response.json()["created_at"]) == old


@pytest.mark.parametrize(("field", "value"), INVALID_VALUES)
async def test_patch_with_invalid_value_returns_422(
    client: AsyncClient,
    db_session: AsyncSession,
    owner_id: int,
    headers: dict[str, str],
    field: str,
    value: str,
):
    farm = await create_farm(client, headers)

    response = await client.patch(f"{URL}/{farm['id']}", json={field: value}, headers=headers)

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["body", field]]
    assert await get_stored(db_session, farm["id"]) == {**FARM, "owner_id": owner_id}


# --- DELETE /farms/{farm_id} ---


async def test_delete_removes_only_target_farm(
    client: AsyncClient, db_session: AsyncSession, headers: dict[str, str]
):
    farm = await create_farm(client, headers)
    kept = await create_farm(client, headers, name="Outra Fazenda")

    response = await client.delete(f"{URL}/{farm['id']}", headers=headers)

    assert response.status_code == 204
    assert response.content == b""
    assert await count_farms(db_session) == 1
    assert (await client.get(f"{URL}/{farm['id']}", headers=headers)).status_code == 404
    assert (await client.get(f"{URL}/{kept['id']}", headers=headers)).status_code == 200


async def test_delete_twice_returns_404(client: AsyncClient, headers: dict[str, str]):
    farm = await create_farm(client, headers)
    assert (await client.delete(f"{URL}/{farm['id']}", headers=headers)).status_code == 204

    response = await client.delete(f"{URL}/{farm['id']}", headers=headers)

    assert response.status_code == 404


# --- Fazenda inexistente ou de outro usuário ---

ITEM_REQUESTS = [
    pytest.param("GET", None, id="get"),
    pytest.param("PATCH", {"name": "Invadida"}, id="patch"),
    pytest.param("DELETE", None, id="delete"),
]


@pytest.mark.parametrize(("method", "payload"), ITEM_REQUESTS)
async def test_missing_farm_returns_404(
    client: AsyncClient, headers: dict[str, str], method: str, payload: dict[str, str] | None
):
    response = await client.request(method, f"{URL}/{MAX_INT}", json=payload, headers=headers)

    assert response.status_code == 404
    assert response.json() == NOT_FOUND


@pytest.mark.parametrize(("method", "payload"), ITEM_REQUESTS)
async def test_farm_id_above_integer_range_returns_422(
    client: AsyncClient, headers: dict[str, str], method: str, payload: dict[str, str] | None
):
    response = await client.request(method, f"{URL}/{MAX_INT + 1}", json=payload, headers=headers)

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["path", "farm_id"]]


@pytest.mark.parametrize(("method", "payload"), ITEM_REQUESTS)
async def test_farm_of_another_user_returns_404_and_is_untouched(
    client: AsyncClient,
    db_session: AsyncSession,
    owner_id: int,
    headers: dict[str, str],
    other_headers: dict[str, str],
    method: str,
    payload: dict[str, str] | None,
):
    farm = await create_farm(client, headers)

    response = await client.request(
        method, f"{URL}/{farm['id']}", json=payload, headers=other_headers
    )

    # 404, e não 403, para não revelar que a fazenda existe.
    assert response.status_code == 404
    assert response.json() == NOT_FOUND
    assert await get_stored(db_session, farm["id"]) == {**FARM, "owner_id": owner_id}
