from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token
from app.models.season import Season
from app.models.user import User

FARMS_URL = "/api/v1/farms"
MAX_INT = 2**31 - 1
FARM = {"name": "Fazenda Boa Vista", "municipality": "Sorriso", "state": "MT"}
FARM_NOT_FOUND = {"detail": "Fazenda não encontrada"}
FIELD_NOT_FOUND = {"detail": "Talhao nao encontrado"}
SEASON_NOT_FOUND = {"detail": "Safra nao encontrada"}

SQUARE = {
    "type": "Polygon",
    "coordinates": [
        [[-55.72, -12.55], [-55.71, -12.55], [-55.71, -12.54], [-55.72, -12.54], [-55.72, -12.55]]
    ],
}
FIELD = {"name": "Talhão 1", "geometry": SQUARE}

SEASON = {
    "crop": "soja",
    "planting_date": "2025-10-01",
    "expected_harvest_date": "2026-02-15",
    "harvest_date": None,
}

PLANTING_AFTER_EXPECTED = "A previsao de colheita deve ser depois do plantio"
HARVEST_BEFORE_PLANTING = "A data da colheita deve ser depois do plantio"
HARVEST_IN_FUTURE = "Nao é possível registrar uma colheita no futuro"


def auth(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


def seasons_url(farm_id: int, field_id: int) -> str:
    return f"{FARMS_URL}/{farm_id}/fields/{field_id}/seasons"


def season_url(farm_id: int, field_id: int, season_id: int) -> str:
    return f"{seasons_url(farm_id, field_id)}/{season_id}"


def tomorrow() -> str:
    return (date.today() + timedelta(days=1)).isoformat()


async def create_user(session: AsyncSession, email: str) -> User:
    user = User(email=email, hashed_password="nao-usado", is_active=True)
    session.add(user)
    await session.commit()
    return user


async def create_farm(client: AsyncClient, headers: dict[str, str], **overrides: str) -> int:
    response = await client.post(FARMS_URL, json={**FARM, **overrides}, headers=headers)
    assert response.status_code == 201
    return response.json()["id"]


async def create_field(
    client: AsyncClient, headers: dict[str, str], farm_id: int, **overrides: Any
) -> int:
    response = await client.post(
        f"{FARMS_URL}/{farm_id}/fields", json={**FIELD, **overrides}, headers=headers
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def create_season(
    client: AsyncClient, headers: dict[str, str], farm_id: int, field_id: int, **overrides: Any
) -> dict[str, Any]:
    response = await client.post(
        seasons_url(farm_id, field_id), json={**SEASON, **overrides}, headers=headers
    )
    assert response.status_code == 201, response.text
    return response.json()


async def count_seasons(session: AsyncSession) -> int:
    # O rollback descarta o que não teve commit: só contamos o que foi de fato gravado.
    await session.rollback()
    return await session.scalar(select(func.count()).select_from(Season)) or 0


async def get_stored(session: AsyncSession, season_id: int) -> dict[str, Any]:
    await session.rollback()
    season = await session.scalar(select(Season).where(Season.id == season_id))
    assert season is not None
    return {
        "field_id": season.field_id,
        "crop": season.crop.value,
        "planting_date": season.planting_date.isoformat(),
        "expected_harvest_date": season.expected_harvest_date.isoformat(),
        "harvest_date": season.harvest_date.isoformat() if season.harvest_date else None,
    }


def stored(field_id: int, **changes: Any) -> dict[str, Any]:
    return {**SEASON, "field_id": field_id, **changes}


@pytest.fixture
async def owner(db_session: AsyncSession) -> User:
    return await create_user(db_session, "produtor@example.com")


@pytest.fixture
def headers(owner: User) -> dict[str, str]:
    return auth(owner)


@pytest.fixture
async def other_headers(db_session: AsyncSession) -> dict[str, str]:
    return auth(await create_user(db_session, "vizinho@example.com"))


@pytest.fixture
async def farm_id(client: AsyncClient, headers: dict[str, str]) -> int:
    return await create_farm(client, headers)


@pytest.fixture
async def field_id(client: AsyncClient, headers: dict[str, str], farm_id: int) -> int:
    return await create_field(client, headers, farm_id)


# --- Autenticação ---


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", seasons_url(1, 1)),
        ("GET", seasons_url(1, 1)),
        ("GET", season_url(1, 1, 1)),
        ("PATCH", season_url(1, 1, 1)),
        ("DELETE", season_url(1, 1, 1)),
    ],
)
async def test_routes_without_token_return_401(client: AsyncClient, method: str, path: str):
    response = await client.request(method, path)

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


# --- POST /farms/{farm_id}/fields/{field_id}/seasons ---


async def test_create_returns_and_stores_season(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    farm_id: int,
    field_id: int,
):
    response = await client.post(seasons_url(farm_id, field_id), json=SEASON, headers=headers)

    assert response.status_code == 201
    body = response.json()
    assert body.keys() == {
        "id", "field_id", "crop", "planting_date", "expected_harvest_date",
        "harvest_date", "created_at", "updated_at",
    }
    assert {key: body[key] for key in SEASON} == SEASON
    assert body["field_id"] == field_id
    assert datetime.fromisoformat(body["created_at"]).tzinfo is not None
    assert await get_stored(db_session, body["id"]) == stored(field_id)


@pytest.mark.parametrize("crop", ["soja", "milho", "cafe", "cana", "laranja"])
async def test_create_accepts_every_crop(
    client: AsyncClient, headers: dict[str, str], farm_id: int, field_id: int, crop: str
):
    season = await create_season(client, headers, farm_id, field_id, crop=crop)

    assert season["crop"] == crop


async def test_create_without_harvest_date_defaults_to_null(
    client: AsyncClient, headers: dict[str, str], farm_id: int, field_id: int
):
    payload = {key: value for key, value in SEASON.items() if key != "harvest_date"}

    response = await client.post(seasons_url(farm_id, field_id), json=payload, headers=headers)

    assert response.status_code == 201
    assert response.json()["harvest_date"] is None


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"expected_harvest_date": "2025-10-01"}, id="previsao-no-dia-do-plantio"),
        pytest.param({"harvest_date": "2025-10-01"}, id="colheita-no-dia-do-plantio"),
        pytest.param({"harvest_date": "2026-01-20"}, id="colheita-antes-da-previsao"),
        pytest.param({"harvest_date": date.today().isoformat()}, id="colheita-hoje"),
    ],
)
async def test_create_accepts_dates_at_limits(
    client: AsyncClient,
    headers: dict[str, str],
    farm_id: int,
    field_id: int,
    changes: dict[str, str],
):
    season = await create_season(client, headers, farm_id, field_id, **changes)

    assert {key: season[key] for key in changes} == changes


async def test_create_ignores_field_id_from_body(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    farm_id: int,
    field_id: int,
):
    other_field = await create_field(client, headers, farm_id, name="Talhão 2")

    response = await client.post(
        seasons_url(farm_id, field_id), json={**SEASON, "field_id": other_field}, headers=headers
    )

    assert response.status_code == 201
    season = response.json()
    assert season["field_id"] == field_id
    assert (await get_stored(db_session, season["id"]))["field_id"] == field_id


@pytest.mark.parametrize("missing", ["crop", "planting_date", "expected_harvest_date"])
async def test_create_without_required_field_returns_422(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    farm_id: int,
    field_id: int,
    missing: str,
):
    payload = {key: value for key, value in SEASON.items() if key != missing}

    response = await client.post(seasons_url(farm_id, field_id), json=payload, headers=headers)

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["body", missing]]
    assert await count_seasons(db_session) == 0


INVALID_VALUES = [
    pytest.param("crop", "arroz", id="cultura-desconhecida"),
    pytest.param("crop", "SOJA", id="cultura-maiuscula"),
    pytest.param("crop", None, id="cultura-nula"),
    pytest.param("planting_date", "01/10/2025", id="data-formato-br"),
    pytest.param("planting_date", "2025-02-30", id="data-inexistente"),
    pytest.param("expected_harvest_date", "amanha", id="data-texto"),
    pytest.param("harvest_date", "2025-13-01", id="mes-invalido"),
]


@pytest.mark.parametrize(("key", "value"), INVALID_VALUES)
async def test_create_with_invalid_value_returns_422(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    farm_id: int,
    field_id: int,
    key: str,
    value: Any,
):
    response = await client.post(
        seasons_url(farm_id, field_id), json={**SEASON, key: value}, headers=headers
    )

    assert response.status_code == 422
    assert [error["loc"][:2] for error in response.json()["detail"]] == [["body", key]]
    assert await count_seasons(db_session) == 0


INVALID_DATES = [
    pytest.param(
        {"expected_harvest_date": "2025-09-30"}, PLANTING_AFTER_EXPECTED, id="previsao-antes-do-plantio"
    ),
    pytest.param(
        {"harvest_date": "2025-09-30"}, HARVEST_BEFORE_PLANTING, id="colheita-antes-do-plantio"
    ),
    pytest.param({"harvest_date": tomorrow()}, HARVEST_IN_FUTURE, id="colheita-no-futuro"),
]


@pytest.mark.parametrize(("changes", "message"), INVALID_DATES)
async def test_create_with_inconsistent_dates_returns_422(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    farm_id: int,
    field_id: int,
    changes: dict[str, str | None],
    message: str,
):
    response = await client.post(
        seasons_url(farm_id, field_id), json={**SEASON, **changes}, headers=headers
    )

    assert response.status_code == 422
    [error] = response.json()["detail"]
    assert error["loc"] == ["body"]
    assert message in error["msg"]
    assert await count_seasons(db_session) == 0


# --- GET /farms/{farm_id}/fields/{field_id}/seasons ---


async def test_list_without_seasons_returns_empty_page(
    client: AsyncClient, headers: dict[str, str], farm_id: int, field_id: int
):
    response = await client.get(seasons_url(farm_id, field_id), headers=headers)

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "limit": 20, "offset": 0}


async def test_list_returns_only_seasons_of_the_field(
    client: AsyncClient, headers: dict[str, str], farm_id: int, field_id: int
):
    season = await create_season(client, headers, farm_id, field_id)
    other_field = await create_field(client, headers, farm_id, name="Talhão 2")
    await create_season(client, headers, farm_id, other_field)

    response = await client.get(seasons_url(farm_id, field_id), headers=headers)

    assert response.status_code == 200
    assert response.json()["items"] == [season]
    assert response.json()["total"] == 1


async def test_list_orders_by_most_recent_planting(
    client: AsyncClient, headers: dict[str, str], farm_id: int, field_id: int
):
    plantings = ["2023-10-01", "2025-10-01", "2024-10-01"]
    for planting in plantings:
        await create_season(
            client, headers, farm_id, field_id,
            planting_date=planting, expected_harvest_date=planting,
        )

    response = await client.get(seasons_url(farm_id, field_id), headers=headers)

    assert response.status_code == 200
    assert [season["planting_date"] for season in response.json()["items"]] == sorted(
        plantings, reverse=True
    )


async def test_list_breaks_planting_ties_by_newest_id(
    client: AsyncClient, headers: dict[str, str], farm_id: int, field_id: int
):
    ids = [(await create_season(client, headers, farm_id, field_id))["id"] for _ in range(3)]

    response = await client.get(seasons_url(farm_id, field_id), headers=headers)

    assert [season["id"] for season in response.json()["items"]] == ids[::-1]


async def test_list_paginates(
    client: AsyncClient, headers: dict[str, str], farm_id: int, field_id: int
):
    ids = [(await create_season(client, headers, farm_id, field_id))["id"] for _ in range(5)]
    expected_order = ids[::-1]

    for offset, expected in [
        (0, expected_order[:2]),
        (2, expected_order[2:4]),
        (4, expected_order[4:]),
        (5, []),
    ]:
        response = await client.get(
            seasons_url(farm_id, field_id),
            params={"limit": 2, "offset": offset},
            headers=headers,
        )

        assert response.status_code == 200
        body = response.json()
        assert [season["id"] for season in body["items"]] == expected
        assert (body["total"], body["limit"], body["offset"]) == (5, 2, offset)


@pytest.mark.parametrize(
    ("param", "value"),
    [("limit", 0), ("limit", 101), ("limit", "abc"), ("offset", -1), ("offset", MAX_INT + 1)],
)
async def test_list_with_invalid_pagination_returns_422(
    client: AsyncClient,
    headers: dict[str, str],
    farm_id: int,
    field_id: int,
    param: str,
    value: int | str,
):
    response = await client.get(
        seasons_url(farm_id, field_id), params={param: value}, headers=headers
    )

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["query", param]]


# --- GET /farms/{farm_id}/fields/{field_id}/seasons/{season_id} ---


async def test_get_returns_season(
    client: AsyncClient, headers: dict[str, str], farm_id: int, field_id: int
):
    season = await create_season(client, headers, farm_id, field_id, harvest_date="2026-02-10")

    response = await client.get(season_url(farm_id, field_id, season["id"]), headers=headers)

    assert response.status_code == 200
    assert response.json() == season


async def test_get_with_non_integer_id_returns_422(
    client: AsyncClient, headers: dict[str, str], farm_id: int, field_id: int
):
    response = await client.get(f"{seasons_url(farm_id, field_id)}/abc", headers=headers)

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["path", "season_id"]]


# --- PATCH /farms/{farm_id}/fields/{field_id}/seasons/{season_id} ---


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"crop": "milho"}, id="cultura"),
        pytest.param({"planting_date": "2025-09-15"}, id="plantio"),
        pytest.param({"expected_harvest_date": "2026-03-01"}, id="previsao"),
        pytest.param({"harvest_date": "2026-02-10"}, id="colheita"),
        pytest.param(
            {
                "crop": "cafe",
                "planting_date": "2025-01-10",
                "expected_harvest_date": "2025-07-01",
                "harvest_date": "2025-06-20",
            },
            id="todos",
        ),
    ],
)
async def test_patch_changes_only_sent_fields(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    farm_id: int,
    field_id: int,
    changes: dict[str, str],
):
    season = await create_season(client, headers, farm_id, field_id)

    response = await client.patch(
        season_url(farm_id, field_id, season["id"]), json=changes, headers=headers
    )

    assert response.status_code == 200
    expected = {**SEASON, **changes}
    assert {key: response.json()[key] for key in SEASON} == expected
    assert await get_stored(db_session, season["id"]) == stored(field_id, **changes)


async def test_patch_with_null_harvest_date_clears_it(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    farm_id: int,
    field_id: int,
):
    season = await create_season(client, headers, farm_id, field_id, harvest_date="2026-02-10")

    response = await client.patch(
        season_url(farm_id, field_id, season["id"]), json={"harvest_date": None}, headers=headers
    )

    assert response.status_code == 200
    assert response.json()["harvest_date"] is None
    assert (await get_stored(db_session, season["id"]))["harvest_date"] is None


@pytest.mark.parametrize(
    "payload",
    [
        pytest.param({}, id="vazio"),
        pytest.param(
            {"crop": None, "planting_date": None, "expected_harvest_date": None},
            id="obrigatorios-nulos",
        ),
    ],
)
async def test_patch_without_values_keeps_season(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    farm_id: int,
    field_id: int,
    payload: dict[str, None],
):
    season = await create_season(client, headers, farm_id, field_id, harvest_date="2026-02-10")

    response = await client.patch(
        season_url(farm_id, field_id, season["id"]), json=payload, headers=headers
    )

    assert response.status_code == 200
    assert {key: response.json()[key] for key in SEASON} == {key: season[key] for key in SEASON}
    assert await get_stored(db_session, season["id"]) == stored(
        field_id, harvest_date="2026-02-10"
    )


async def test_patch_cannot_move_season_to_another_field(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    farm_id: int,
    field_id: int,
):
    other_field = await create_field(client, headers, farm_id, name="Talhão 2")
    season = await create_season(client, headers, farm_id, field_id)

    response = await client.patch(
        season_url(farm_id, field_id, season["id"]),
        json={"field_id": other_field},
        headers=headers,
    )

    assert response.status_code == 200
    assert (await get_stored(db_session, season["id"]))["field_id"] == field_id


async def test_patch_refreshes_updated_at(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    farm_id: int,
    field_id: int,
):
    season = await create_season(client, headers, farm_id, field_id)
    # O now() do Postgres não avança dentro da transação do teste, então envelhecemos a linha.
    old = datetime.now(UTC) - timedelta(days=1)
    await db_session.execute(
        update(Season).where(Season.id == season["id"]).values(created_at=old, updated_at=old)
    )
    await db_session.commit()

    response = await client.patch(
        season_url(farm_id, field_id, season["id"]), json={"crop": "milho"}, headers=headers
    )

    assert response.status_code == 200
    assert datetime.fromisoformat(response.json()["updated_at"]) > old
    assert datetime.fromisoformat(response.json()["created_at"]) == old


@pytest.mark.parametrize(("key", "value"), [p for p in INVALID_VALUES if p.id != "cultura-nula"])
async def test_patch_with_invalid_value_returns_422(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    farm_id: int,
    field_id: int,
    key: str,
    value: Any,
):
    season = await create_season(client, headers, farm_id, field_id)

    response = await client.patch(
        season_url(farm_id, field_id, season["id"]), json={key: value}, headers=headers
    )

    assert response.status_code == 422
    assert [error["loc"][:2] for error in response.json()["detail"]] == [["body", key]]
    assert await get_stored(db_session, season["id"]) == stored(field_id)


# O PATCH é parcial: as datas enviadas são conferidas contra as que já estão gravadas.
PATCH_INVALID_DATES = [
    pytest.param(
        {"planting_date": "2026-03-01"}, PLANTING_AFTER_EXPECTED, id="plantio-depois-da-previsao"
    ),
    pytest.param(
        {"expected_harvest_date": "2025-09-30"},
        PLANTING_AFTER_EXPECTED,
        id="previsao-antes-do-plantio",
    ),
    pytest.param(
        {"harvest_date": "2025-09-30"}, HARVEST_BEFORE_PLANTING, id="colheita-antes-do-plantio"
    ),
    pytest.param({"harvest_date": tomorrow()}, HARVEST_IN_FUTURE, id="colheita-no-futuro"),
]


@pytest.mark.parametrize(("changes", "message"), PATCH_INVALID_DATES)
async def test_patch_with_inconsistent_dates_returns_422_and_keeps_season(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    farm_id: int,
    field_id: int,
    changes: dict[str, str | None],
    message: str,
):
    season = await create_season(client, headers, farm_id, field_id)

    response = await client.patch(
        season_url(farm_id, field_id, season["id"]), json=changes, headers=headers
    )

    assert response.status_code == 422
    assert response.json() == {"detail": message}
    assert await get_stored(db_session, season["id"]) == stored(field_id)


async def test_patch_planting_after_stored_harvest_returns_422(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    farm_id: int,
    field_id: int,
):
    season = await create_season(client, headers, farm_id, field_id, harvest_date="2025-12-01")

    response = await client.patch(
        season_url(farm_id, field_id, season["id"]),
        json={"planting_date": "2026-01-01"},
        headers=headers,
    )

    assert response.status_code == 422
    assert response.json() == {"detail": HARVEST_BEFORE_PLANTING}
    assert await get_stored(db_session, season["id"]) == stored(
        field_id, harvest_date="2025-12-01"
    )


async def test_patch_moving_all_dates_together_is_accepted(
    client: AsyncClient, headers: dict[str, str], farm_id: int, field_id: int
):
    # Cada data sozinha quebraria a regra; juntas, o estado final é válido.
    season = await create_season(client, headers, farm_id, field_id)
    changes = {"planting_date": "2026-03-01", "expected_harvest_date": "2026-07-01"}

    response = await client.patch(
        season_url(farm_id, field_id, season["id"]), json=changes, headers=headers
    )

    assert response.status_code == 200
    assert {key: response.json()[key] for key in changes} == changes


# --- DELETE /farms/{farm_id}/fields/{field_id}/seasons/{season_id} ---


async def test_delete_removes_only_target_season(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    farm_id: int,
    field_id: int,
):
    season = await create_season(client, headers, farm_id, field_id)
    kept = await create_season(client, headers, farm_id, field_id, crop="milho")

    response = await client.delete(season_url(farm_id, field_id, season["id"]), headers=headers)

    assert response.status_code == 204
    assert response.content == b""
    assert await count_seasons(db_session) == 1
    get_deleted = await client.get(season_url(farm_id, field_id, season["id"]), headers=headers)
    assert get_deleted.status_code == 404
    get_kept = await client.get(season_url(farm_id, field_id, kept["id"]), headers=headers)
    assert get_kept.status_code == 200


async def test_delete_twice_returns_404(
    client: AsyncClient, headers: dict[str, str], farm_id: int, field_id: int
):
    season = await create_season(client, headers, farm_id, field_id)
    url = season_url(farm_id, field_id, season["id"])
    assert (await client.delete(url, headers=headers)).status_code == 204

    response = await client.delete(url, headers=headers)

    assert response.status_code == 404
    assert response.json() == SEASON_NOT_FOUND


async def test_deleting_field_deletes_its_seasons(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    farm_id: int,
    field_id: int,
):
    other_field = await create_field(client, headers, farm_id, name="Talhão 2")
    await create_season(client, headers, farm_id, field_id)
    await create_season(client, headers, farm_id, field_id, crop="milho")
    kept = await create_season(client, headers, farm_id, other_field)

    response = await client.delete(f"{FARMS_URL}/{farm_id}/fields/{field_id}", headers=headers)

    assert response.status_code == 204
    assert await count_seasons(db_session) == 1
    assert (await get_stored(db_session, kept["id"]))["field_id"] == other_field


async def test_deleting_farm_deletes_seasons_of_its_fields(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    farm_id: int,
    field_id: int,
):
    await create_season(client, headers, farm_id, field_id)

    response = await client.delete(f"{FARMS_URL}/{farm_id}", headers=headers)

    assert response.status_code == 204
    assert await count_seasons(db_session) == 0


# --- Safra, talhão ou fazenda inexistente, de outro talhão ou de outro usuário ---

ITEM_REQUESTS = [
    pytest.param("GET", None, id="get"),
    pytest.param("PATCH", {"crop": "milho"}, id="patch"),
    pytest.param("DELETE", None, id="delete"),
]

ALL_REQUESTS = [pytest.param("POST", SEASON, id="post"), pytest.param("LIST", None, id="list")]


def request_args(method: str, farm_id: int, field_id: int, season_id: int) -> tuple[str, str]:
    """POST e LIST usam a coleção; os demais, o item."""
    if method == "POST":
        return "POST", seasons_url(farm_id, field_id)
    if method == "LIST":
        return "GET", seasons_url(farm_id, field_id)
    return method, season_url(farm_id, field_id, season_id)


@pytest.mark.parametrize(("method", "payload"), ITEM_REQUESTS)
async def test_missing_season_returns_404(
    client: AsyncClient,
    headers: dict[str, str],
    farm_id: int,
    field_id: int,
    method: str,
    payload: dict[str, str] | None,
):
    response = await client.request(
        method, season_url(farm_id, field_id, MAX_INT), json=payload, headers=headers
    )

    assert response.status_code == 404
    assert response.json() == SEASON_NOT_FOUND


@pytest.mark.parametrize(("method", "payload"), ALL_REQUESTS + ITEM_REQUESTS)
async def test_missing_field_returns_404(
    client: AsyncClient,
    headers: dict[str, str],
    farm_id: int,
    method: str,
    payload: dict[str, Any] | None,
):
    verb, url = request_args(method, farm_id, MAX_INT, 1)

    response = await client.request(verb, url, json=payload, headers=headers)

    assert response.status_code == 404
    assert response.json() == FIELD_NOT_FOUND


@pytest.mark.parametrize(("method", "payload"), ALL_REQUESTS + ITEM_REQUESTS)
async def test_missing_farm_returns_404(
    client: AsyncClient, headers: dict[str, str], method: str, payload: dict[str, Any] | None
):
    verb, url = request_args(method, MAX_INT, 1, 1)

    response = await client.request(verb, url, json=payload, headers=headers)

    assert response.status_code == 404
    assert response.json() == FARM_NOT_FOUND


@pytest.mark.parametrize(("method", "payload"), ITEM_REQUESTS)
async def test_season_from_another_field_returns_404(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    farm_id: int,
    field_id: int,
    method: str,
    payload: dict[str, str] | None,
):
    other_field = await create_field(client, headers, farm_id, name="Talhão 2")
    season = await create_season(client, headers, farm_id, other_field)

    response = await client.request(
        method, season_url(farm_id, field_id, season["id"]), json=payload, headers=headers
    )

    assert response.status_code == 404
    assert response.json() == SEASON_NOT_FOUND
    assert await get_stored(db_session, season["id"]) == stored(other_field)


@pytest.mark.parametrize(("method", "payload"), ALL_REQUESTS + ITEM_REQUESTS)
async def test_field_from_another_farm_of_same_owner_returns_404(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    farm_id: int,
    method: str,
    payload: dict[str, Any] | None,
):
    other_farm = await create_farm(client, headers, name="Outra Fazenda")
    other_field = await create_field(client, headers, other_farm)
    season = await create_season(client, headers, other_farm, other_field)
    verb, url = request_args(method, farm_id, other_field, season["id"])

    response = await client.request(verb, url, json=payload, headers=headers)

    assert response.status_code == 404
    assert response.json() == FIELD_NOT_FOUND
    assert await count_seasons(db_session) == 1
    assert await get_stored(db_session, season["id"]) == stored(other_field)


@pytest.mark.parametrize(("method", "payload"), ALL_REQUESTS + ITEM_REQUESTS)
async def test_farm_of_another_user_returns_404_and_is_untouched(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    other_headers: dict[str, str],
    farm_id: int,
    field_id: int,
    method: str,
    payload: dict[str, Any] | None,
):
    season = await create_season(client, headers, farm_id, field_id)
    verb, url = request_args(method, farm_id, field_id, season["id"])

    response = await client.request(verb, url, json=payload, headers=other_headers)

    # 404, e não 403, para não revelar que a fazenda existe.
    assert response.status_code == 404
    assert response.json() == FARM_NOT_FOUND
    assert await count_seasons(db_session) == 1
    assert await get_stored(db_session, season["id"]) == stored(field_id)


@pytest.mark.parametrize("path_param", ["farm_id", "field_id", "season_id"])
@pytest.mark.parametrize(("method", "payload"), ITEM_REQUESTS)
async def test_id_above_integer_range_returns_422(
    client: AsyncClient,
    headers: dict[str, str],
    farm_id: int,
    field_id: int,
    path_param: str,
    method: str,
    payload: dict[str, str] | None,
):
    ids = {"farm_id": farm_id, "field_id": field_id, "season_id": 1, path_param: MAX_INT + 1}

    response = await client.request(
        method,
        season_url(ids["farm_id"], ids["field_id"], ids["season_id"]),
        json=payload,
        headers=headers,
    )

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["path", path_param]]
