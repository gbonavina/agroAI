from calendar import monthrange
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

import httpx

from app.core.water_balance import thornthwaite_pet, water_deficit

BASE_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
TIMEZONE = "America/Sao_Paulo"

DAILY_VARS = [
    "weather_code",
    "precipitation_sum",
    "precipitation_probability_max",
    "temperature_2m_min",
    "temperature_2m_max",
    "wind_speed_10m_max",
    "et0_fao_evapotranspiration",
]
CURRENT_VARS = [
    "temperature_2m",
    "relative_humidity_2m",
    "wind_speed_10m",
    "precipitation",
    "soil_moisture_0_to_1cm",
    "soil_moisture_1_to_3cm",
    "soil_moisture_3_to_9cm",
    "soil_temperature_0cm",
    "soil_temperature_6cm",
]
ARCHIVE_VARS = ["precipitation_sum", "temperature_2m_mean", "et0_fao_evapotranspiration"]

PROFILE_YEARS = 5
# com mais dias sem dado do que isso, o total do ano sairia baixo demais
MAX_MISSING_DAYS = 15


@dataclass
class DailyForecast:
    day: date
    weather_code: int
    rain_mm: float
    rain_probability: int
    temp_min: float
    temp_max: float
    wind_max_kmh: float
    et0_mm: float | None = None


@dataclass
class CurrentConditions:
    """None onde a API não tem o dado."""

    time: datetime
    temp: float | None
    humidity: float | None
    wind_kmh: float | None
    rain_mm: float | None  # soma dos últimos 15 minutos
    soil_moisture_0_1cm: float | None  # m³ de água por m³ de solo
    soil_moisture_1_3cm: float | None
    soil_moisture_3_9cm: float | None
    soil_temp_0cm: float | None
    soil_temp_6cm: float | None
    elevation_m: float | None


@dataclass
class ClimateProfile:
    annual_rain_mm: dict[int, float | None]  # None: ano com dados demais faltando
    mean_annual_rain_mm: float
    mean_temp: float | None
    monthly_rain_mm: list[float]  # média de cada mês, de janeiro a dezembro
    monthly_et0_mm: list[float] | None
    monthly_deficit_mm: list[float] | None  # Thornthwaite-Mather, não usa a ET0
    elevation_m: float | None


def last_complete_year() -> int:
    return datetime.now(ZoneInfo(TIMEZONE)).year - 1


async def _get(url: str, lat: float, lon: float, timeout: float, **params: Any) -> dict[str, Any]:
    params = {"latitude": lat, "longitude": lon, "timezone": TIMEZONE, **params}
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.get(url, params=params)
        resp.raise_for_status()
    return resp.json()


async def get_daily_forecast(lat: float, lon: float, days: int = 7) -> list[DailyForecast]:
    data = await _get(
        BASE_URL, lat, lon, timeout=5, daily=",".join(DAILY_VARS), forecast_days=days
    )
    d = data["daily"]
    forecast = [
        DailyForecast(
            day=date.fromisoformat(d["time"][i]),
            weather_code=d["weather_code"][i] or 0,
            rain_mm=d["precipitation_sum"][i] or 0.0,
            rain_probability=d["precipitation_probability_max"][i] or 0,
            temp_min=d["temperature_2m_min"][i],
            temp_max=d["temperature_2m_max"][i],
            wind_max_kmh=d["wind_speed_10m_max"][i],
            et0_mm=d["et0_fao_evapotranspiration"][i],
        )
        for i in range(len(d["time"]))
        # um dia sem temperatura ou vento não serve para decidir nada
        if None
        not in (
            d["temperature_2m_min"][i],
            d["temperature_2m_max"][i],
            d["wind_speed_10m_max"][i],
        )
    ]
    if not forecast:
        raise ValueError("a Open-Meteo não devolveu nenhum dia com dados")
    return forecast


async def get_current_conditions(lat: float, lon: float) -> CurrentConditions:
    data = await _get(BASE_URL, lat, lon, timeout=5, current=",".join(CURRENT_VARS))
    c = data["current"]
    return CurrentConditions(
        time=datetime.fromisoformat(c["time"]),
        temp=c["temperature_2m"],
        humidity=c["relative_humidity_2m"],
        wind_kmh=c["wind_speed_10m"],
        rain_mm=c["precipitation"],
        soil_moisture_0_1cm=c["soil_moisture_0_to_1cm"],
        soil_moisture_1_3cm=c["soil_moisture_1_to_3cm"],
        soil_moisture_3_9cm=c["soil_moisture_3_to_9cm"],
        soil_temp_0cm=c["soil_temperature_0cm"],
        soil_temp_6cm=c["soil_temperature_6cm"],
        elevation_m=data.get("elevation"),
    )


def _usable_days(
    daily: dict[str, Any], variable: str, years: range
) -> dict[int, list[tuple[date, float]]]:
    """Dias com dado de cada ano, sem os anos em que faltam dias demais."""
    by_year: dict[int, list[tuple[date, float]]] = {year: [] for year in years}
    for text, value in zip(daily["time"], daily[variable], strict=True):
        if value is not None:
            day = date.fromisoformat(text)
            by_year[day.year].append((day, value))
    return {
        year: days
        for year, days in by_year.items()
        if (date(year + 1, 1, 1) - date(year, 1, 1)).days - len(days) <= MAX_MISSING_DAYS
    }


def _monthly_means(by_year: dict[int, list[tuple[date, float]]]) -> list[float]:
    """Média diária de cada mês, de janeiro a dezembro."""
    means = []
    for month in range(1, 13):
        values = [v for days in by_year.values() for day, v in days if day.month == month]
        means.append(sum(values) / len(values))
    return means


def _monthly_totals(by_year: dict[int, list[tuple[date, float]]]) -> list[float]:
    """Total médio de cada mês, de janeiro a dezembro."""
    totals = []
    for month, mean in enumerate(_monthly_means(by_year), start=1):
        # média diária x dias do mês: um dia sem dado não conta como zero
        length = sum(monthrange(year, month)[1] for year in by_year) / len(by_year)
        totals.append(round(mean * length, 1))
    return totals


async def get_climate_profile(lat: float, lon: float, last_year: int) -> ClimateProfile:
    """Clima dos 5 anos que terminam em last_year, pela Historical Weather API."""
    years = range(last_year - PROFILE_YEARS + 1, last_year + 1)
    # são ~1800 dias: demora mais que a previsão
    data = await _get(
        ARCHIVE_URL,
        lat,
        lon,
        timeout=15,
        daily=",".join(ARCHIVE_VARS),
        start_date=f"{years[0]}-01-01",
        end_date=f"{last_year}-12-31",
    )
    rain, temp, et0 = (_usable_days(data["daily"], variable, years) for variable in ARCHIVE_VARS)
    if not rain:
        raise ValueError("a Open-Meteo não devolveu nenhum ano completo de chuva")

    annual = {year: round(sum(v for _, v in days), 1) for year, days in rain.items()}
    temps = [v for days in temp.values() for _, v in days]
    monthly_rain = _monthly_totals(rain)
    deficit = None
    if temp:
        pet = thornthwaite_pet(_monthly_means(temp), lat)
        deficit = [round(mm, 1) for mm in water_deficit(monthly_rain, pet)]
    return ClimateProfile(
        annual_rain_mm={year: annual.get(year) for year in years},
        mean_annual_rain_mm=round(sum(annual.values()) / len(annual), 1),
        mean_temp=round(sum(temps) / len(temps), 1) if temps else None,
        monthly_rain_mm=monthly_rain,
        monthly_et0_mm=_monthly_totals(et0) if et0 else None,
        monthly_deficit_mm=deficit,
        elevation_m=data.get("elevation"),
    )
