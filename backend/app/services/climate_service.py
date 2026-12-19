from pydantic import TypeAdapter
from redis.asyncio import Redis

from app.core.cache import read_cache, write_cache
from app.integrations.open_meteo import ClimateProfile, get_climate_profile, last_complete_year

PROFILE_TTL_SECONDS = 60 * 60 * 24 * 7

_profile = TypeAdapter(ClimateProfile)


async def get_cached_climate_profile(redis: Redis, lat: float, lon: float) -> ClimateProfile:
    last_year = last_complete_year()
    # com o ano na chave, a virada do ano não devolve o período antigo
    # v3: mude a versão quando os campos do perfil mudarem, senão o cache antigo não é lido
    key = f"climate-profile:v3:{last_year}:{lat:.2f}:{lon:.2f}"
    if cached := await read_cache(redis, key):
        return _profile.validate_json(cached)
    profile = await get_climate_profile(lat, lon, last_year)
    await write_cache(redis, key, _profile.dump_json(profile), PROFILE_TTL_SECONDS)
    return profile
