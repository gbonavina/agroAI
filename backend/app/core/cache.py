import logging

from redis.asyncio import Redis
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)


# Sem o Redis a resposta fica mais lenta, mas continua funcionando.
async def read_cache(redis: Redis, key: str) -> bytes | None:
    try:
        return await redis.get(key)
    except RedisError as error:
        logger.warning("Cache indisponível ao ler %s", key, exc_info=error)
        return None


async def write_cache(redis: Redis, key: str, value: str | bytes, ttl_seconds: int) -> None:
    try:
        await redis.set(key, value, ex=ttl_seconds)
    except RedisError as error:
        logger.warning("Cache indisponível ao gravar %s", key, exc_info=error)
