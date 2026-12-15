from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.geo import wkb_to_geojson
from app.core.security import create_access_token
from app.models.field import Field
from app.models.user import User

FARMS_URL = "/api/v1/farms"
MAX_INT = 2**31 - 1
FARM = {"name": "Fazenda Boa Vista", "municipality": "Sorriso", "state": "MT"}
FARM_NOT_FOUND = {"detail": "Fazenda não encontrada"}
FIELD_NOT_FOUND = {"detail": "Talhao nao encontrado"}

# Quadrado de ~1 km em Sorriso (MT), em [lon, lat].
SQUARE = {
    "type": "Polygon",
    "coordinates": [
        [[-55.72, -12.55], [-55.71, -12.55], [-55.71, -12.54], [-55.72, -12.54], [-55.72, -12.55]]
    ],
}
TRIANGLE = {
    "type": "Polygon",
    "coordinates": [[[-55.70, -12.50], [-55.69, -12.50], [-55.695, -12.49], [-55.70, -12.50]]],
}
# Quadrado com um furo no meio (ex.: uma reserva dentro do talhão).
SQUARE_WITH_HOLE = {
    "type": "Polygon",
    "coordinates": [
        SQUARE["coordinates"][0],
        [
            [-55.718, -12.548],
            [-55.712, -12.548],
            [-55.712, -12.542],
            [-55.718, -12.542],
            [-55.718, -12.548],
        ],
    ],
}
FIELD = {"name": "Talhão 1", "geometry": SQUARE}

# Áreas geodésicas (elipsoide WGS84) dos polígonos acima, em hectares.
# Conferência à mão: 0,01° em -12,5° de latitude dá ~1086,8 m x 1106,3 m = ~120,23 ha;
# o furo ocupa 0,6 x 0,6 do quadrado e o triângulo é metade de um quadrado igual.
SQUARE_HA = 120.228
SQUARE_WITH_HOLE_HA = 76.946
TRIANGLE_HA = 60.124


def auth(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


def fields_url(farm_id: int) -> str:
    return f"{FARMS_URL}/{farm_id}/fields"


def field_url(farm_id: int, field_id: int) -> str:
    return f"{fields_url(farm_id)}/{field_id}"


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
) -> dict[str, Any]:
    response = await client.post(fields_url(farm_id), json={**FIELD, **overrides}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


async def count_fields(session: AsyncSession) -> int:
    # O rollback descarta o que não teve commit: só contamos o que foi de fato gravado.
    await session.rollback()
    return await session.scalar(select(func.count()).select_from(Field)) or 0


async def get_stored(session: AsyncSession, field_id: int) -> dict[str, Any]:
    await session.rollback()
    field = await session.scalar(select(Field).where(Field.id == field_id))
    assert field is not None
    return {
        "farm_id": field.farm_id,
        "name": field.name,
        "geometry": as_json(wkb_to_geojson(field.geom)),
        "srid": field.geom.srid,
    }


def as_json(geometry: dict[str, Any]) -> dict[str, Any]:
    """Converte as tuplas do shapely em listas, como chegam no JSON."""
    rings = [[list(point) for point in ring] for ring in geometry["coordinates"]]
    return {"type": geometry["type"], "coordinates": rings}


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


# --- Autenticação ---


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", fields_url(1)),
        ("GET", fields_url(1)),
        ("GET", field_url(1, 1)),
        ("PATCH", field_url(1, 1)),
        ("DELETE", field_url(1, 1)),
    ],
)
async def test_routes_without_token_return_401(client: AsyncClient, method: str, path: str):
    response = await client.request(method, path)

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


async def test_malformed_token_returns_401(client: AsyncClient, farm_id: int):
    response = await client.get(
        fields_url(farm_id), headers={"Authorization": "Bearer nao-e-um-jwt"}
    )

    assert response.status_code == 401


# --- POST /farms/{farm_id}/fields ---


async def test_create_returns_and_stores_field(
    client: AsyncClient, db_session: AsyncSession, headers: dict[str, str], farm_id: int
):
    response = await client.post(fields_url(farm_id), json=FIELD, headers=headers)

    assert response.status_code == 201
    body = response.json()
    assert body.keys() == {
        "id", "farm_id", "name", "geometry", "created_at", "updated_at", "area_ha"
    }
    assert (body["farm_id"], body["name"], body["geometry"]) == (farm_id, "Talhão 1", SQUARE)
    assert datetime.fromisoformat(body["created_at"]).tzinfo is not None
    assert await get_stored(db_session, body["id"]) == {
        "farm_id": farm_id,
        "name": "Talhão 1",
        "geometry": SQUARE,
        "srid": 4326,
    }


async def test_create_accepts_polygon_with_hole(
    client: AsyncClient, headers: dict[str, str], farm_id: int
):
    field = await create_field(client, headers, farm_id, geometry=SQUARE_WITH_HOLE)

    assert field["geometry"] == SQUARE_WITH_HOLE


async def test_create_accepts_integer_coordinates(
    client: AsyncClient, headers: dict[str, str], farm_id: int
):
    geometry = {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]}

    field = await create_field(client, headers, farm_id, geometry=geometry)

    assert field["geometry"]["coordinates"] == geometry["coordinates"]


@pytest.mark.parametrize(
    ("lon", "lat"), [(-180, -90), (180, 90)], ids=["minimos", "maximos"]
)
async def test_create_accepts_coordinates_at_limits(
    client: AsyncClient, headers: dict[str, str], farm_id: int, lon: float, lat: float
):
    # Triângulo com um vértice no limite e os outros dois perto da origem.
    ring = [[lon, lat], [0.0, 0.0], [lon / 2, 0.0], [lon, lat]]

    await create_field(client, headers, farm_id, geometry={"type": "Polygon", "coordinates": [ring]})


async def test_create_ignores_farm_id_from_body(
    client: AsyncClient, db_session: AsyncSession, headers: dict[str, str], farm_id: int
):
    other_farm = await create_farm(client, headers, name="Outra Fazenda")

    response = await client.post(
        fields_url(farm_id), json={**FIELD, "farm_id": other_farm}, headers=headers
    )

    assert response.status_code == 201
    field = response.json()
    assert field["farm_id"] == farm_id
    assert (await get_stored(db_session, field["id"]))["farm_id"] == farm_id


@pytest.mark.parametrize("length", [1, 120])
async def test_create_accepts_name_at_length_limits(
    client: AsyncClient, headers: dict[str, str], farm_id: int, length: int
):
    await create_field(client, headers, farm_id, name="a" * length)


async def test_create_strips_surrounding_spaces(
    client: AsyncClient, headers: dict[str, str], farm_id: int
):
    field = await create_field(client, headers, farm_id, name="  Talhão Norte ")

    assert field["name"] == "Talhão Norte"


@pytest.mark.parametrize("missing", ["name", "geometry"])
async def test_create_without_required_field_returns_422(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    farm_id: int,
    missing: str,
):
    payload = {key: value for key, value in FIELD.items() if key != missing}

    response = await client.post(fields_url(farm_id), json=payload, headers=headers)

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["body", missing]]
    assert await count_fields(db_session) == 0


INVALID_NAMES = [
    pytest.param("", id="nome-vazio"),
    pytest.param("   ", id="nome-so-espacos"),
    pytest.param("a" * 121, id="nome-longo"),
]


@pytest.mark.parametrize("name", INVALID_NAMES)
async def test_create_with_invalid_name_returns_422(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    farm_id: int,
    name: str,
):
    response = await client.post(fields_url(farm_id), json={**FIELD, "name": name}, headers=headers)

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["body", "name"]]
    assert await count_fields(db_session) == 0


def polygon(*rings: list[list[float]]) -> dict[str, Any]:
    return {"type": "Polygon", "coordinates": list(rings)}


INVALID_GEOMETRIES = [
    pytest.param(None, id="nula"),
    pytest.param({"type": "Point", "coordinates": [-55.72, -12.55]}, id="ponto"),
    pytest.param({**SQUARE, "type": "MultiPolygon"}, id="multipoligono"),
    pytest.param({"coordinates": SQUARE["coordinates"]}, id="sem-type"),
    pytest.param({"type": "Polygon"}, id="sem-coordinates"),
    pytest.param(polygon(), id="sem-aneis"),
    pytest.param(polygon([[0, 0], [1, 0], [0, 0]]), id="anel-com-3-pontos"),
    pytest.param(polygon([[0, 0], [1, 0], [1, 1], [0, 1]]), id="anel-aberto"),
    pytest.param(polygon([[0, 0], [2, 2], [2, 0], [0, 2], [0, 0]]), id="auto-intersecao"),
    pytest.param(polygon([[0, 0], [1, 0], [2, 0], [0, 0]]), id="area-zero"),
    pytest.param(polygon([[0, 0], [181, 0], [181, 1], [0, 0]]), id="longitude-fora"),
    pytest.param(polygon([[0, 0], [1, 0], [1, -91], [0, 0]]), id="latitude-fora"),
    pytest.param(polygon([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 0, 0]]), id="ponto-3d"),
    pytest.param(polygon([["a", 0], [1, 0], [1, 1], ["a", 0]]), id="coordenada-texto"),
]


@pytest.mark.parametrize("geometry", INVALID_GEOMETRIES)
async def test_create_with_invalid_geometry_returns_422(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    farm_id: int,
    geometry: dict[str, Any] | None,
):
    response = await client.post(
        fields_url(farm_id), json={**FIELD, "geometry": geometry}, headers=headers
    )

    assert response.status_code == 422
    assert all(error["loc"][:2] == ["body", "geometry"] for error in response.json()["detail"])
    assert await count_fields(db_session) == 0


@pytest.mark.parametrize(
    ("geometry", "expected_ha"),
    [
        pytest.param(SQUARE, SQUARE_HA, id="quadrado"),
        pytest.param(SQUARE_WITH_HOLE, SQUARE_WITH_HOLE_HA, id="quadrado-com-furo"),
        pytest.param(TRIANGLE, TRIANGLE_HA, id="triangulo"),
    ],
)
async def test_create_returns_area_in_hectares(
    client: AsyncClient,
    headers: dict[str, str],
    farm_id: int,
    geometry: dict[str, Any],
    expected_ha: float,
):
    field = await create_field(client, headers, farm_id, geometry=geometry)

    assert field["area_ha"] == pytest.approx(expected_ha, abs=0.01)


async def test_create_ignores_area_from_body(
    client: AsyncClient, headers: dict[str, str], farm_id: int
):
    field = await create_field(client, headers, farm_id, area_ha=9999)

    assert field["area_ha"] == pytest.approx(SQUARE_HA, abs=0.01)


# --- GET /farms/{farm_id}/fields ---


async def test_list_without_fields_returns_empty_page(
    client: AsyncClient, headers: dict[str, str], farm_id: int
):
    response = await client.get(fields_url(farm_id), headers=headers)

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "limit": 20, "offset": 0}


async def test_list_returns_only_fields_of_the_farm(
    client: AsyncClient, headers: dict[str, str], farm_id: int
):
    field = await create_field(client, headers, farm_id)
    other_farm = await create_farm(client, headers, name="Outra Fazenda")
    await create_field(client, headers, other_farm, name="Talhão da outra")

    response = await client.get(fields_url(farm_id), headers=headers)

    assert response.status_code == 200
    assert response.json()["items"] == [field]
    assert response.json()["total"] == 1


async def test_list_paginates_in_creation_order(
    client: AsyncClient, headers: dict[str, str], farm_id: int
):
    ids = [
        (await create_field(client, headers, farm_id, name=f"Talhão {i}"))["id"] for i in range(5)
    ]

    for offset, expected in [(0, ids[:2]), (2, ids[2:4]), (4, ids[4:]), (5, [])]:
        response = await client.get(
            fields_url(farm_id), params={"limit": 2, "offset": offset}, headers=headers
        )

        assert response.status_code == 200
        body = response.json()
        assert [field["id"] for field in body["items"]] == expected
        assert (body["total"], body["limit"], body["offset"]) == (5, 2, offset)


async def test_list_returns_area_of_each_field(
    client: AsyncClient, headers: dict[str, str], farm_id: int
):
    await create_field(client, headers, farm_id, geometry=SQUARE)
    await create_field(client, headers, farm_id, name="Talhão 2", geometry=TRIANGLE)

    response = await client.get(fields_url(farm_id), headers=headers)

    assert response.status_code == 200
    assert [field["area_ha"] for field in response.json()["items"]] == [
        pytest.approx(SQUARE_HA, abs=0.01),
        pytest.approx(TRIANGLE_HA, abs=0.01),
    ]


@pytest.mark.parametrize("limit", [1, 100])
async def test_list_accepts_limit_at_bounds(
    client: AsyncClient, headers: dict[str, str], farm_id: int, limit: int
):
    response = await client.get(fields_url(farm_id), params={"limit": limit}, headers=headers)

    assert response.status_code == 200


@pytest.mark.parametrize(
    ("param", "value"),
    [("limit", 0), ("limit", 101), ("limit", "abc"), ("offset", -1), ("offset", MAX_INT + 1)],
)
async def test_list_with_invalid_pagination_returns_422(
    client: AsyncClient, headers: dict[str, str], farm_id: int, param: str, value: int | str
):
    response = await client.get(fields_url(farm_id), params={param: value}, headers=headers)

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["query", param]]


# --- GET /farms/{farm_id}/fields/{field_id} ---


async def test_get_returns_field(client: AsyncClient, headers: dict[str, str], farm_id: int):
    field = await create_field(client, headers, farm_id, geometry=SQUARE_WITH_HOLE)

    response = await client.get(field_url(farm_id, field["id"]), headers=headers)

    assert response.status_code == 200
    assert response.json() == field


async def test_get_with_non_integer_id_returns_422(
    client: AsyncClient, headers: dict[str, str], farm_id: int
):
    response = await client.get(f"{fields_url(farm_id)}/abc", headers=headers)

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["path", "field_id"]]


# --- PATCH /farms/{farm_id}/fields/{field_id} ---


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"name": "Talhão Novo"}, id="nome"),
        pytest.param({"geometry": TRIANGLE}, id="geometria"),
        pytest.param({"name": "Talhão Novo", "geometry": SQUARE_WITH_HOLE}, id="todos"),
    ],
)
async def test_patch_changes_only_sent_fields(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    farm_id: int,
    changes: dict[str, Any],
):
    field = await create_field(client, headers, farm_id)

    response = await client.patch(field_url(farm_id, field["id"]), json=changes, headers=headers)

    assert response.status_code == 200
    expected = {**FIELD, **changes}
    body = response.json()
    assert (body["name"], body["geometry"]) == (expected["name"], expected["geometry"])
    assert await get_stored(db_session, field["id"]) == {
        **expected,
        "farm_id": farm_id,
        "srid": 4326,
    }


async def test_patch_geometry_recalculates_area(
    client: AsyncClient, headers: dict[str, str], farm_id: int
):
    field = await create_field(client, headers, farm_id)

    response = await client.patch(
        field_url(farm_id, field["id"]), json={"geometry": TRIANGLE}, headers=headers
    )

    assert response.status_code == 200
    assert response.json()["area_ha"] == pytest.approx(TRIANGLE_HA, abs=0.01)
    get = await client.get(field_url(farm_id, field["id"]), headers=headers)
    assert get.json()["area_ha"] == pytest.approx(TRIANGLE_HA, abs=0.01)


async def test_patch_name_keeps_area(client: AsyncClient, headers: dict[str, str], farm_id: int):
    field = await create_field(client, headers, farm_id)

    response = await client.patch(
        field_url(farm_id, field["id"]), json={"name": "Talhão Novo"}, headers=headers
    )

    assert response.status_code == 200
    assert response.json()["area_ha"] == field["area_ha"]


async def test_patch_ignores_area_from_body(
    client: AsyncClient, headers: dict[str, str], farm_id: int
):
    field = await create_field(client, headers, farm_id)

    response = await client.patch(
        field_url(farm_id, field["id"]), json={"area_ha": 1}, headers=headers
    )

    assert response.status_code == 200
    assert response.json()["area_ha"] == field["area_ha"]


@pytest.mark.parametrize(
    "payload",
    [
        pytest.param({}, id="vazio"),
        pytest.param({"name": None, "geometry": None}, id="nulos"),
    ],
)
async def test_patch_without_values_keeps_field(
    client: AsyncClient, headers: dict[str, str], farm_id: int, payload: dict[str, None]
):
    field = await create_field(client, headers, farm_id)

    response = await client.patch(field_url(farm_id, field["id"]), json=payload, headers=headers)

    assert response.status_code == 200
    assert response.json() == field


async def test_patch_cannot_move_field_to_another_farm(
    client: AsyncClient, db_session: AsyncSession, headers: dict[str, str], farm_id: int
):
    other_farm = await create_farm(client, headers, name="Outra Fazenda")
    field = await create_field(client, headers, farm_id)

    response = await client.patch(
        field_url(farm_id, field["id"]), json={"farm_id": other_farm}, headers=headers
    )

    assert response.status_code == 200
    assert (await get_stored(db_session, field["id"]))["farm_id"] == farm_id


async def test_patch_refreshes_updated_at(
    client: AsyncClient, db_session: AsyncSession, headers: dict[str, str], farm_id: int
):
    field = await create_field(client, headers, farm_id)
    # O now() do Postgres não avança dentro da transação do teste, então envelhecemos a linha.
    old = datetime.now(UTC) - timedelta(days=1)
    await db_session.execute(
        update(Field).where(Field.id == field["id"]).values(created_at=old, updated_at=old)
    )
    await db_session.commit()

    response = await client.patch(
        field_url(farm_id, field["id"]), json={"name": "Talhão Novo"}, headers=headers
    )

    assert response.status_code == 200
    assert datetime.fromisoformat(response.json()["updated_at"]) > old
    assert datetime.fromisoformat(response.json()["created_at"]) == old


@pytest.mark.parametrize("name", INVALID_NAMES)
async def test_patch_with_invalid_name_returns_422(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    farm_id: int,
    name: str,
):
    field = await create_field(client, headers, farm_id)

    response = await client.patch(
        field_url(farm_id, field["id"]), json={"name": name}, headers=headers
    )

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["body", "name"]]
    assert (await get_stored(db_session, field["id"]))["name"] == FIELD["name"]


@pytest.mark.parametrize(
    "geometry", [p for p in INVALID_GEOMETRIES if p.id != "nula"]
)
async def test_patch_with_invalid_geometry_returns_422(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    farm_id: int,
    geometry: dict[str, Any],
):
    field = await create_field(client, headers, farm_id)

    response = await client.patch(
        field_url(farm_id, field["id"]), json={"geometry": geometry}, headers=headers
    )

    assert response.status_code == 422
    assert all(error["loc"][:2] == ["body", "geometry"] for error in response.json()["detail"])
    assert (await get_stored(db_session, field["id"]))["geometry"] == SQUARE


# --- DELETE /farms/{farm_id}/fields/{field_id} ---


async def test_delete_removes_only_target_field(
    client: AsyncClient, db_session: AsyncSession, headers: dict[str, str], farm_id: int
):
    field = await create_field(client, headers, farm_id)
    kept = await create_field(client, headers, farm_id, name="Talhão 2")

    response = await client.delete(field_url(farm_id, field["id"]), headers=headers)

    assert response.status_code == 204
    assert response.content == b""
    assert await count_fields(db_session) == 1
    assert (await client.get(field_url(farm_id, field["id"]), headers=headers)).status_code == 404
    assert (await client.get(field_url(farm_id, kept["id"]), headers=headers)).status_code == 200


async def test_delete_twice_returns_404(
    client: AsyncClient, headers: dict[str, str], farm_id: int
):
    field = await create_field(client, headers, farm_id)
    assert (await client.delete(field_url(farm_id, field["id"]), headers=headers)).status_code == 204

    response = await client.delete(field_url(farm_id, field["id"]), headers=headers)

    assert response.status_code == 404
    assert response.json() == FIELD_NOT_FOUND


async def test_deleting_farm_deletes_its_fields(
    client: AsyncClient, db_session: AsyncSession, headers: dict[str, str], farm_id: int
):
    other_farm = await create_farm(client, headers, name="Outra Fazenda")
    await create_field(client, headers, farm_id)
    await create_field(client, headers, farm_id, name="Talhão 2")
    kept = await create_field(client, headers, other_farm)

    response = await client.delete(f"{FARMS_URL}/{farm_id}", headers=headers)

    assert response.status_code == 204
    assert await count_fields(db_session) == 1
    assert (await get_stored(db_session, kept["id"]))["farm_id"] == other_farm


# --- Talhão ou fazenda inexistente, de outra fazenda ou de outro usuário ---

ITEM_REQUESTS = [
    pytest.param("GET", None, id="get"),
    pytest.param("PATCH", {"name": "Invadido"}, id="patch"),
    pytest.param("DELETE", None, id="delete"),
]

ALL_REQUESTS = [pytest.param("POST", FIELD, id="post"), pytest.param("LIST", None, id="list")]


def request_args(method: str, farm_id: int, field_id: int) -> tuple[str, str]:
    """POST e LIST usam a coleção; os demais, o item."""
    if method == "POST":
        return "POST", fields_url(farm_id)
    if method == "LIST":
        return "GET", fields_url(farm_id)
    return method, field_url(farm_id, field_id)


@pytest.mark.parametrize(("method", "payload"), ITEM_REQUESTS)
async def test_missing_field_returns_404(
    client: AsyncClient,
    headers: dict[str, str],
    farm_id: int,
    method: str,
    payload: dict[str, str] | None,
):
    response = await client.request(
        method, field_url(farm_id, MAX_INT), json=payload, headers=headers
    )

    assert response.status_code == 404
    assert response.json() == FIELD_NOT_FOUND


@pytest.mark.parametrize(("method", "payload"), ALL_REQUESTS + ITEM_REQUESTS)
async def test_missing_farm_returns_404(
    client: AsyncClient, headers: dict[str, str], method: str, payload: dict[str, Any] | None
):
    verb, url = request_args(method, MAX_INT, 1)

    response = await client.request(verb, url, json=payload, headers=headers)

    assert response.status_code == 404
    assert response.json() == FARM_NOT_FOUND


@pytest.mark.parametrize(("method", "payload"), ITEM_REQUESTS)
async def test_field_from_another_farm_of_same_owner_returns_404(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    farm_id: int,
    method: str,
    payload: dict[str, str] | None,
):
    other_farm = await create_farm(client, headers, name="Outra Fazenda")
    field = await create_field(client, headers, other_farm)

    response = await client.request(
        method, field_url(farm_id, field["id"]), json=payload, headers=headers
    )

    assert response.status_code == 404
    assert response.json() == FIELD_NOT_FOUND
    assert (await get_stored(db_session, field["id"]))["name"] == FIELD["name"]


@pytest.mark.parametrize(("method", "payload"), ALL_REQUESTS + ITEM_REQUESTS)
async def test_farm_of_another_user_returns_404_and_is_untouched(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    other_headers: dict[str, str],
    farm_id: int,
    method: str,
    payload: dict[str, Any] | None,
):
    field = await create_field(client, headers, farm_id)
    verb, url = request_args(method, farm_id, field["id"])

    response = await client.request(verb, url, json=payload, headers=other_headers)

    # 404, e não 403, para não revelar que a fazenda existe.
    assert response.status_code == 404
    assert response.json() == FARM_NOT_FOUND
    assert await count_fields(db_session) == 1
    assert (await get_stored(db_session, field["id"]))["name"] == FIELD["name"]


@pytest.mark.parametrize("path_param", ["farm_id", "field_id"])
@pytest.mark.parametrize(("method", "payload"), ITEM_REQUESTS)
async def test_id_above_integer_range_returns_422(
    client: AsyncClient,
    headers: dict[str, str],
    farm_id: int,
    path_param: str,
    method: str,
    payload: dict[str, str] | None,
):
    ids = {"farm_id": farm_id, "field_id": 1, path_param: MAX_INT + 1}

    response = await client.request(
        method, field_url(ids["farm_id"], ids["field_id"]), json=payload, headers=headers
    )

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["path", path_param]]
