"""Cliente da Open-Meteo e ferramentas de clima do agente, com o HTTP simulado."""

from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import Any

import httpx
import pytest
from httpx import AsyncClient
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.agent.tools import make_tools
from app.integrations import open_meteo
from app.models.user import User
from tests.test_fields import auth, create_farm, create_field, create_user

WEATHER_TOOLS = ["get_weather_forecast", "get_current_conditions", "get_climate_profile"]

DAILY = {
    "time": ["2026-12-20", "2026-12-21"],
    "weather_code": [61, 0],
    "precipitation_sum": [6.1, 0.0],
    "precipitation_probability_max": [90, 5],
    "temperature_2m_min": [21.0, 20.0],
    "temperature_2m_max": [33.0, 34.0],
    "wind_speed_10m_max": [13.0, 9.0],
    "et0_fao_evapotranspiration": [3.84, 5.0],
}
CURRENT = {
    "time": "2026-12-19T17:45",
    "interval": 900,
    "temperature_2m": 27.3,
    "relative_humidity_2m": 81,
    "wind_speed_10m": 4.1,
    "precipitation": 0.2,
    "soil_moisture_0_to_1cm": 0.235,
    "soil_moisture_1_to_3cm": 0.24,
    "soil_moisture_3_to_9cm": 0.25,
    "soil_temperature_0cm": 29.3,
    "soil_temperature_6cm": 30.2,
}


class FakeApi:
    """Responde no lugar da Open-Meteo e guarda as requisições."""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.timeouts: list[float | None] = []
        self.daily: dict[str, list[Any]] = {k: list(v) for k, v in DAILY.items()}
        self.current: dict[str, Any] = dict(CURRENT)
        self.rain: Callable[[date], float | None] = lambda day: 4.0
        self.temp: Callable[[date], float | None] = lambda day: 24.0
        self.et0: Callable[[date], float | None] = lambda day: 5.0
        self.failure: Callable[[httpx.Request], httpx.Response] | None = None

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.failure:
            return self.failure(request)
        params = request.url.params
        if request.url.host == "archive-api.open-meteo.com":
            start, end = (date.fromisoformat(params[k]) for k in ("start_date", "end_date"))
            days = [start + timedelta(n) for n in range((end - start).days + 1)]
            series = {
                "precipitation_sum": self.rain,
                "temperature_2m_mean": self.temp,
                "et0_fao_evapotranspiration": self.et0,
            }
            daily: dict[str, list[Any]] = {"time": [str(d) for d in days]}
            daily |= {name: [*map(series[name], days)] for name in params["daily"].split(",")}
            return httpx.Response(200, json={"elevation": 358.0, "daily": daily})
        if "current" in params:
            return httpx.Response(200, json={"elevation": 358.0, "current": self.current})
        return httpx.Response(200, json={"elevation": 358.0, "daily": self.daily})


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch) -> FakeApi:
    fake = FakeApi()
    real = httpx.AsyncClient

    def client(*, timeout: float | None = None) -> httpx.AsyncClient:
        fake.timeouts.append(timeout)
        return real(transport=httpx.MockTransport(fake), timeout=timeout)

    monkeypatch.setattr(open_meteo.httpx, "AsyncClient", client)
    return fake


def timed_out(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectTimeout("lenta", request=request)


FAILURES = [
    pytest.param(lambda _: httpx.Response(500), id="erro 500"),
    pytest.param(timed_out, id="timeout"),
    pytest.param(lambda _: httpx.Response(200, text="<html>"), id="não é JSON"),
    pytest.param(lambda _: httpx.Response(200, json={}), id="JSON sem os dados"),
]


# --- cliente ---


async def test_daily_forecast_includes_et0(api: FakeApi) -> None:
    days = await open_meteo.get_daily_forecast(-12.5, -55.7)

    assert days[0] == open_meteo.DailyForecast(date(2026, 12, 20), 61, 6.1, 90, 21, 33, 13, 3.84)
    assert "et0_fao_evapotranspiration" in api.requests[0].url.params["daily"]


async def test_daily_forecast_with_nulls(api: FakeApi) -> None:
    api.daily["et0_fao_evapotranspiration"][0] = None
    api.daily["temperature_2m_max"][1] = None

    [day] = await open_meteo.get_daily_forecast(-12.5, -55.7)

    assert (day.day, day.et0_mm) == (date(2026, 12, 20), None)


async def test_current_conditions(api: FakeApi) -> None:
    assert await open_meteo.get_current_conditions(-12.5, -55.7) == open_meteo.CurrentConditions(
        datetime(2026, 12, 19, 17, 45), 27.3, 81, 4.1, 0.2, 0.235, 0.24, 0.25, 29.3, 30.2, 358.0
    )


async def test_current_conditions_with_nulls(api: FakeApi) -> None:
    api.current.update(soil_moisture_0_to_1cm=None, temperature_2m=None)

    current = await open_meteo.get_current_conditions(-12.5, -55.7)

    assert current.soil_moisture_0_1cm is None and current.temp is None
    assert current.humidity == 81


async def test_climate_profile_sums_each_year(api: FakeApi) -> None:
    api.rain = lambda day: 4.0 if day.year < 2025 else 2.0

    profile = await open_meteo.get_climate_profile(-12.5, -55.7, last_year=2025)

    assert profile.annual_rain_mm == {2021: 1460, 2022: 1460, 2023: 1460, 2024: 1464, 2025: 730}
    assert profile.mean_annual_rain_mm == 1314.8
    assert profile.elevation_m == 358.0


async def test_climate_profile_with_nulls(api: FakeApi) -> None:
    """Poucos dias sem dado são ignorados; um ano quase vazio não entra na média."""

    def rain(day: date) -> float | None:
        return None if day.year == 2025 or (day.year == 2021 and day.timetuple().tm_yday <= 5) else 4

    api.rain = rain

    profile = await open_meteo.get_climate_profile(-12.5, -55.7, last_year=2025)

    assert profile.annual_rain_mm[2021] == 360 * 4
    assert profile.annual_rain_mm[2025] is None
    assert profile.mean_annual_rain_mm == (1440 + 1460 + 1460 + 1464) / 4


async def test_climate_profile_temperature_and_months(api: FakeApi) -> None:
    api.temp = lambda day: 20.0 if day.month <= 6 else 26.0
    api.rain = lambda day: 1.0 if day.month in (6, 7) else 10.0

    profile = await open_meteo.get_climate_profile(-12.5, -55.7, last_year=2025)

    assert profile.mean_temp == 23.0
    assert profile.monthly_rain_mm[4:8] == [310, 30, 31, 310]
    assert profile.monthly_et0_mm is not None
    assert profile.monthly_et0_mm[1] == 141  # fevereiro tem 28,2 dias em média
    assert profile.monthly_deficit_mm is not None
    assert [mm > 0 for mm in profile.monthly_deficit_mm] == [m in (6, 7) for m in range(1, 13)]


async def test_missing_days_do_not_lower_the_month(api: FakeApi) -> None:
    api.rain = lambda day: None if day.month == 1 and day.day <= 10 else 4.0

    profile = await open_meteo.get_climate_profile(-12.5, -55.7, last_year=2025)

    assert profile.monthly_rain_mm[0] == 124


async def test_climate_profile_without_temperature_and_et0(api: FakeApi) -> None:
    api.temp = api.et0 = lambda day: None

    profile = await open_meteo.get_climate_profile(-12.5, -55.7, last_year=2025)

    assert profile.mean_temp is None and profile.monthly_deficit_mm is None
    assert profile.mean_annual_rain_mm == 1460.8


async def test_http_error_is_raised_by_the_client(api: FakeApi) -> None:
    api.failure = lambda _: httpx.Response(500)

    for call in (
        open_meteo.get_daily_forecast(-12.5, -55.7),
        open_meteo.get_current_conditions(-12.5, -55.7),
        open_meteo.get_climate_profile(-12.5, -55.7, 2025),
    ):
        with pytest.raises(httpx.HTTPStatusError):
            await call


# --- ferramentas ---


async def test_list_my_fields_shows_the_region(
    client: AsyncClient, db_session: AsyncSession, redis: Redis, user: User
) -> None:
    farm_id = await create_farm(client, auth(user), municipality="Janaúba", state="MG")
    field = await create_field(client, auth(user), farm_id)
    tools = {t.name: t for t in make_tools(user, db_session, redis)}

    text = await tools["list_my_fields"].ainvoke({})

    assert f"id={field['id']} " in text
    assert "Janaúba/MG" in text


@pytest.fixture
async def user(db_session: AsyncSession) -> User:
    return await create_user(db_session, "produtor@example.com")


async def add_field(client: AsyncClient, owner: User) -> int:
    farm_id = await create_farm(client, auth(owner))
    return (await create_field(client, auth(owner), farm_id))["id"]


async def call(name: str, user: User, session: AsyncSession, redis: Redis, field_id: int) -> str:
    tools = {t.name: t for t in make_tools(user, session, redis)}
    return await tools[name].ainvoke({"field_id": field_id})


@pytest.mark.parametrize(
    "name, expected",
    [
        ("get_weather_forecast", ["chuva 6.1 mm (prob. 90%)", "ET0 3.8 mm"]),
        (
            "get_current_conditions",
            ["27 °C", "81 %", "4 km/h", "ESTIMATIVA do modelo", "0–1 cm 0.23", "358 m"],
        ),
        (
            "get_climate_profile",
            [
                "1460 mm",
                "Média anual: 1461 mm",
                "Temperatura média anual: 24.0 °C",
                "jan: chuva 124, ET0 155, déficit 0",
                "Thornthwaite-Mather, supondo que o solo armazena 100 mm",
                "358 m",
            ],
        ),
    ],
)
async def test_tool_formats_the_data(
    client: AsyncClient,
    db_session: AsyncSession,
    redis: Redis,
    user: User,
    api: FakeApi,
    monkeypatch: pytest.MonkeyPatch,
    name: str,
    expected: list[str],
) -> None:
    monkeypatch.setattr("app.services.climate_service.last_complete_year", lambda: 2025)
    field_id = await add_field(client, user)

    text = await call(name, user, db_session, redis, field_id)

    assert [part for part in expected if part not in text] == []
    assert len(text) < 1200
    assert None not in api.timeouts


async def test_tools_say_when_a_value_is_missing(
    client: AsyncClient, db_session: AsyncSession, redis: Redis, user: User, api: FakeApi
) -> None:
    api.current = {**CURRENT, "soil_moisture_0_to_1cm": None}
    field_id = await add_field(client, user)

    text = await call("get_current_conditions", user, db_session, redis, field_id)

    assert "0–1 cm sem dado" in text


async def test_climate_profile_tool_without_temperature(
    client: AsyncClient, db_session: AsyncSession, redis: Redis, user: User, api: FakeApi
) -> None:
    api.temp = lambda day: None
    field_id = await add_field(client, user)

    text = await call("get_climate_profile", user, db_session, redis, field_id)

    assert "jan: chuva 124, ET0 155, déficit sem dado" in text
    assert "a chuva): sem dado" in text


@pytest.mark.parametrize("name", WEATHER_TOOLS)
async def test_field_of_another_user_looks_nonexistent(
    client: AsyncClient,
    db_session: AsyncSession,
    redis: Redis,
    user: User,
    api: FakeApi,
    name: str,
) -> None:
    field_id = await add_field(client, await create_user(db_session, "outro@example.com"))
    missing = 999_999

    other = await call(name, user, db_session, redis, field_id)
    nonexistent = await call(name, user, db_session, redis, missing)

    assert "não encontrado" in other
    assert other.replace(str(field_id), "X") == nonexistent.replace(str(missing), "X")
    assert api.requests == []


@pytest.mark.parametrize("name", WEATHER_TOOLS)
async def test_user_is_not_a_tool_argument(
    db_session: AsyncSession, redis: Redis, user: User, name: str
) -> None:
    [tool] = [t for t in make_tools(user, db_session, redis) if t.name == name]
    assert list(tool.args) == ["field_id"]


@pytest.mark.parametrize("failure", FAILURES)
@pytest.mark.parametrize("name", WEATHER_TOOLS)
async def test_api_failure_becomes_text(
    client: AsyncClient,
    db_session: AsyncSession,
    redis: Redis,
    user: User,
    api: FakeApi,
    name: str,
    failure: Callable[[httpx.Request], httpx.Response],
) -> None:
    api.failure = failure
    field_id = await add_field(client, user)

    assert "indisponível" in await call(name, user, db_session, redis, field_id)


async def test_climate_profile_is_cached_for_7_days(
    client: AsyncClient, db_session: AsyncSession, redis: Redis, user: User, api: FakeApi
) -> None:
    # dois talhões no mesmo lugar dividem o cache
    fields = [await add_field(client, user) for _ in range(2)]

    first, second = [
        await call("get_climate_profile", user, db_session, redis, f) for f in fields
    ]

    assert first == second
    assert len(api.requests) == 1
    [key] = [k async for k in redis.scan_iter("climate-profile:*")]
    week = 7 * 24 * 3600
    assert week - 10 <= await redis.ttl(key) <= week


async def test_climate_profile_works_without_redis(
    client: AsyncClient, db_session: AsyncSession, user: User, api: FakeApi
) -> None:
    field_id = await add_field(client, user)

    async with Redis.from_url("redis://localhost:1", socket_connect_timeout=1) as broken:
        text = await call("get_climate_profile", user, db_session, broken, field_id)

    assert "Média anual" in text
