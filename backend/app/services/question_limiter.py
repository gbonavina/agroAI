from redis.asyncio import Redis

from app.services.exceptions import QuestionLimitReached


class QuestionLimiter:
    """Limita as perguntas de cada usuário, porque cada uma gasta créditos da OpenAI.

    O período começa na primeira pergunta e, quando acaba, a contagem volta a zero.
    """

    def __init__(self, redis: Redis, limit: int, window_seconds: int):
        self.redis = redis
        self.limit = limit
        self.window_seconds = window_seconds

    async def check(self, user_id: int) -> None:
        """Conta mais uma pergunta; levanta QuestionLimitReached se passar do limite."""
        key = f"question-limit:{user_id}"
        # em uma transação, a chave nunca fica sem prazo e perguntas simultâneas são todas contadas
        async with self.redis.pipeline(transaction=True) as pipe:
            pipe.set(key, 0, ex=self.window_seconds, nx=True)
            pipe.incr(key)
            pipe.ttl(key)
            _, count, ttl = await pipe.execute()
        if count > self.limit:
            raise QuestionLimitReached(retry_after=max(ttl, 1))
