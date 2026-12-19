import logging
import math

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from openai import OpenAIError
from redis.exceptions import RedisError

from app.services.exceptions import (
    ConversationNotFound,
    FarmLocationUnknown,
    FarmNotFound,
    FieldNotFound,
    ForecastUnavailable,
    InvalidSeasonDates,
    QuestionLimitReached,
    SeasonNotFound,
)

logger = logging.getLogger(__name__)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(FarmNotFound)
    async def farm_not_found(request: Request, exc: FarmNotFound):
        return JSONResponse(status_code=404, content={"detail": "Fazenda não encontrada"})

    @app.exception_handler(FieldNotFound)
    async def field_not_found(request: Request, exc: FieldNotFound):
        return JSONResponse(status_code=404, content={"detail": "Talhao nao encontrado"})

    @app.exception_handler(SeasonNotFound)
    async def season_not_found(request: Request, exc: SeasonNotFound):
        return JSONResponse(status_code=404, content={"detail": "Safra nao encontrada"})

    @app.exception_handler(ConversationNotFound)
    async def conversation_not_found(request: Request, exc: ConversationNotFound):
        return JSONResponse(status_code=404, content={"detail": "Conversa nao encontrada"})

    @app.exception_handler(ForecastUnavailable)
    async def forecast_unavailable(request: Request, exc: ForecastUnavailable):
        return JSONResponse(
            status_code=503,
            content={"detail": "A previsão do tempo está indisponível no momento."},
        )

    @app.exception_handler(FarmLocationUnknown)
    async def farm_location_unknown(request: Request, exc: FarmLocationUnknown):
        return JSONResponse(
            status_code=404,
            content={
                "detail": "Não encontramos o município da fazenda. Corrija o nome ou desenhe um "
                "talhão para ver a previsão."
            },
        )

    @app.exception_handler(InvalidSeasonDates)
    async def invalid_season_dates(request: Request, exc: InvalidSeasonDates):
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(QuestionLimitReached)
    async def question_limit_reached(request: Request, exc: QuestionLimitReached):
        minutes = math.ceil(exc.retry_after / 60)
        wait = "1 minuto" if minutes == 1 else f"{minutes} minutos"
        return JSONResponse(
            status_code=429,
            content={"detail": f"Você atingiu o limite de perguntas. Tente de novo em {wait}."},
            headers={"Retry-After": str(exc.retry_after)},
        )

    @app.exception_handler(RedisError)
    async def redis_error(request: Request, exc: RedisError):
        # sem o Redis não dá para contar as perguntas: melhor recusar do que gastar sem limite
        logger.error("Falha no Redis em %s", request.url.path, exc_info=exc)
        return JSONResponse(
            status_code=503, content={"detail": "Servico de IA indisponivel, tente novamente"}
        )

    @app.exception_handler(OpenAIError)
    async def ai_provider_error(request: Request, exc: OpenAIError):
        logger.error("Falha na OpenAI em %s", request.url.path, exc_info=exc)
        return JSONResponse(
            status_code=503, content={"detail": "Servico de IA indisponivel, tente novamente"}
        )
