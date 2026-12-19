from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict


class DailyForecastRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    day: date
    weather_code: int  # código WMO
    rain_mm: float
    rain_probability: int
    temp_min: float
    temp_max: float
    wind_max_kmh: float


class FarmForecastRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    # de onde é a previsão: do centro dos talhões ou, sem eles, do município
    location: Literal["fields", "municipality"]
    days: list[DailyForecastRead]
