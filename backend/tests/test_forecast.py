from collections.abc import AsyncIterator
from datetime import date

import httpx
import pytest
from httpx import AsyncClient
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.redis import get_redis
from app.integrations import ibge
from app.integrations.open_meteo import DailyForecast
from app.main import app
from app.services import forecast_service
from tests.test_fields import TRIANGLE, auth, create_farm, create_field, create_user

DAY = DailyForecast(date(2026, 12, 20), 61, 6.1, 90, 21, 33, 13)
MUNICIPALITY = (-12.7373, -55.6814)


class FakeApis:
    def __init__(self) -> None:
        self.forecasts: list[tuple[float, float]] = []
        self.municipalities: list[tuple[str, str]] = []
        self.center: tuple[float, float] | None = MUNICIPALITY
        self.error: Exception | None = None

    async def forecast(self, lat: float, lon: float) -> list[DailyForecast]:
        self.forecasts.append((lat, lon))
        if self.error:
            raise self.error
        return [DAY]

    async def municipality(self, state: str, name: str) -> tuple[float, float] | None:
        self.municipalities.append((state, name))
        return self.center


@pytest.fixture
def apis(monkeypatch: pytest.MonkeyPatch) -> FakeApis:
    fake = FakeApis()
    monkeypatch.setattr(forecast_service, "get_daily_forecast", fake.forecast)
    monkeypatch.setattr(forecast_service, "get_municipality_center", fake.municipality)
    return fake


@pytest.fixture
async def headers(db_session: AsyncSession) -> dict[str, str]:
    return auth(await create_user(db_session, "produtor@example.com"))


def url(farm_id: int) -> str:
    return f"/api/v1/farms/{farm_id}/forecast"


async def test_uses_the_center_of_all_fields(
    client: AsyncClient, headers: dict[str, str], apis: FakeApis
) -> None:
    farm_id = await create_farm(client, headers)
    await create_field(client, headers, farm_id)
    await create_field(client, headers, farm_id, name="Talhão 2", geometry=TRIANGLE)

    response = await client.get(url(farm_id), headers=headers)

    assert response.status_code == 200
    assert response.json() == {
        "location": "fields",
        "days": [
            {
                "day": "2026-12-20",
                "weather_code": 61,
                "rain_mm": 6.1,
                "rain_probability": 90,
                "temp_min": 21,
                "temp_max": 33,
                "wind_max_kmh": 13,
            }
        ],
    }
    [(lat, lon)] = apis.forecasts
    assert -12.545 < lat < -12.49 and -55.715 < lon < -55.69
    assert apis.municipalities == []


async def test_without_fields_uses_the_municipality(
    client: AsyncClient, headers: dict[str, str], apis: FakeApis
) -> None:
    farm_id = await create_farm(client, headers)

    body = (await client.get(url(farm_id), headers=headers)).json()

    assert body["location"] == "municipality"
    assert apis.municipalities == [("MT", "Sorriso")]
    assert apis.forecasts == [MUNICIPALITY]


async def test_caches_for_one_hour(
    client: AsyncClient, headers: dict[str, str], apis: FakeApis, redis: Redis
) -> None:
    farm_id = await create_farm(client, headers)

    first = await client.get(url(farm_id), headers=headers)
    second = await client.get(url(farm_id), headers=headers)

    assert first.json() == second.json()
    assert len(apis.forecasts) == len(apis.municipalities) == 1
    [key] = [k async for k in redis.scan_iter("forecast:*")]
    assert 3590 <= await redis.ttl(key) <= 3600


@pytest.mark.parametrize("error", [httpx.ConnectTimeout("lenta"), KeyError("daily")])
async def test_external_failure_returns_503_and_is_not_cached(
    client: AsyncClient, headers: dict[str, str], apis: FakeApis, error: Exception
) -> None:
    farm_id = await create_farm(client, headers)

    apis.error = error
    response = await client.get(url(farm_id), headers=headers)
    assert response.status_code == 503
    assert "previsão" in response.json()["detail"]

    apis.error = None
    assert (await client.get(url(farm_id), headers=headers)).status_code == 200


async def test_unknown_municipality_returns_404(
    client: AsyncClient, headers: dict[str, str], apis: FakeApis
) -> None:
    apis.center = None
    farm_id = await create_farm(client, headers, municipality="Lugar Nenhum")

    response = await client.get(url(farm_id), headers=headers)

    assert response.status_code == 404
    assert "município" in response.json()["detail"]


@pytest.fixture
async def broken_redis(client: AsyncClient) -> AsyncIterator[None]:
    async with Redis.from_url("redis://localhost:1", socket_connect_timeout=1) as connection:
        app.dependency_overrides[get_redis] = lambda: connection
        yield


async def test_works_without_redis(
    client: AsyncClient, headers: dict[str, str], apis: FakeApis, broken_redis: None
) -> None:
    farm_id = await create_farm(client, headers)

    assert (await client.get(url(farm_id), headers=headers)).status_code == 200


async def test_only_the_owner_sees_the_forecast(
    client: AsyncClient, db_session: AsyncSession, headers: dict[str, str], apis: FakeApis
) -> None:
    farm_id = await create_farm(client, headers)
    other = auth(await create_user(db_session, "outro@example.com"))

    assert (await client.get(url(farm_id), headers=other)).status_code == 404
    assert (await client.get(url(farm_id))).status_code == 401
    assert apis.forecasts == []


@pytest.mark.parametrize("name, expected", [("sao jose ", (-1.5, -2.5)), ("Outra", None)])
async def test_finds_municipality_ignoring_accents(
    monkeypatch: pytest.MonkeyPatch, name: str, expected: tuple[float, float] | None
) -> None:
    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/estados/SP/municipios"):
            return httpx.Response(200, json=[{"id": 1, "nome": "Santos"}, {"id": 7, "nome": "São José"}])
        assert request.url.path.endswith("/municipios/7/metadados")
        return httpx.Response(200, json=[{"centroide": {"latitude": -1.5, "longitude": -2.5}}])

    real = httpx.AsyncClient
    monkeypatch.setattr(
        ibge.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(respond), **kw)
    )

    assert await ibge.get_municipality_center("SP", name) == expected
