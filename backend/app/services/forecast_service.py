import json
import logging
from dataclasses import dataclass
from typing import Literal

import httpx
from pydantic import TypeAdapter
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.integrations.ibge import get_municipality_center, normalize
from app.integrations.open_meteo import DailyForecast, get_daily_forecast
from app.models.farm import Farm
from app.repositories.farm_repository import FarmRepository
from app.repositories.field_repository import FieldRepository
from app.services.exceptions import FarmLocationUnknown, FarmNotFound, ForecastUnavailable

logger = logging.getLogger(__name__)

FORECAST_TTL_SECONDS = 60 * 60
# o centro de um município não muda
CENTER_TTL_SECONDS = 60 * 60 * 24 * 30

_days = TypeAdapter(list[DailyForecast])


@dataclass
class FarmForecast:
    location: Literal["fields", "municipality"]
    days: list[DailyForecast]


class ForecastService:
    def __init__(self, farms: FarmRepository, fields: FieldRepository, redis: Redis):
        self.farms = farms
        self.fields = fields
        self.redis = redis

    async def for_farm(self, farm_id: int, owner_id: int) -> FarmForecast:
        farm = await self.farms.get(farm_id, owner_id)
        if farm is None:
            raise FarmNotFound()

        center = await self.fields.get_farm_center(farm.id)
        try:
            if center is not None:
                return FarmForecast("fields", await self._forecast(*center))
            return FarmForecast("municipality", await self._forecast(*await self._municipality(farm)))
        except (httpx.HTTPError, ValueError, LookupError, TypeError) as error:
            # fora do ar, lenta ou com uma resposta em formato inesperado
            logger.warning("Falha ao buscar a previsão da fazenda %s", farm.id, exc_info=error)
            raise ForecastUnavailable() from error

    async def _forecast(self, lat: float, lon: float) -> list[DailyForecast]:
        # 2 casas são ~1 km, mais fino que a grade da previsão
        key = f"forecast:{lat:.2f}:{lon:.2f}"
        if cached := await self._read(key):
            return _days.validate_json(cached)
        days = await get_daily_forecast(lat, lon)
        await self._write(key, _days.dump_json(days), FORECAST_TTL_SECONDS)
        return days

    async def _municipality(self, farm: Farm) -> tuple[float, float]:
        key = f"municipality-center:{farm.state}:{normalize(farm.municipality)}"
        if cached := await self._read(key):
            lat, lon = json.loads(cached)
            return lat, lon
        center = await get_municipality_center(farm.state, farm.municipality)
        if center is None:
            raise FarmLocationUnknown()
        await self._write(key, json.dumps(center), CENTER_TTL_SECONDS)
        return center

    # sem o Redis a previsão fica mais lenta, mas continua funcionando
    async def _read(self, key: str) -> bytes | None:
        try:
            return await self.redis.get(key)
        except RedisError as error:
            logger.warning("Cache da previsão indisponível", exc_info=error)
            return None

    async def _write(self, key: str, value: str | bytes, ttl: int) -> None:
        try:
            await self.redis.set(key, value, ex=ttl)
        except RedisError as error:
            logger.warning("Cache da previsão indisponível", exc_info=error)
