import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from openai import OpenAIError

from app.services.exceptions import (
    ConversationNotFound,
    FarmNotFound,
    FieldNotFound,
    InvalidSeasonDates,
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

    @app.exception_handler(InvalidSeasonDates)
    async def invalid_season_dates(request: Request, exc: InvalidSeasonDates):
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(OpenAIError)
    async def ai_provider_error(request: Request, exc: OpenAIError):
        logger.error("Falha na OpenAI em %s", request.url.path, exc_info=exc)
        return JSONResponse(
            status_code=503, content={"detail": "Servico de IA indisponivel, tente novamente"}
        )
