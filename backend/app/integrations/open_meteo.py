from dataclasses import dataclass
from datetime import date

import httpx

BASE_URL = "https://api.open-meteo.com/v1/forecast"
DAILY_VARS = [
    "weather_code",
    "precipitation_sum",
    "precipitation_probability_max",
    "temperature_2m_min",
    "temperature_2m_max",
    "wind_speed_10m_max",
]


@dataclass
class DailyForecast:
    day: date
    weather_code: int
    rain_mm: float
    rain_probability: int
    temp_min: float
    temp_max: float
    wind_max_kmh: float


async def get_daily_forecast(lat: float, lon: float, days: int = 7) -> list[DailyForecast]:
    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": ",".join(DAILY_VARS),
        "timezone": "America/Sao_Paulo",
        "forecast_days": days,
    }
    async with httpx.AsyncClient(timeout=5) as client:
        resp = await client.get(BASE_URL, params=params)
        resp.raise_for_status()

    d = resp.json()["daily"]
    return [
        DailyForecast(
            day=date.fromisoformat(d["time"][i]),
            weather_code=d["weather_code"][i] or 0,
            rain_mm=d["precipitation_sum"][i] or 0.0,
            rain_probability=d["precipitation_probability_max"][i] or 0,
            temp_min=d["temperature_2m_min"][i],
            temp_max=d["temperature_2m_max"][i],
            wind_max_kmh=d["wind_speed_10m_max"][i],
        )
        for i in range(len(d["time"]))
    ]