from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.services.exceptions import FarmNotFound, FieldNotFound


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(FarmNotFound)
    async def farm_not_found(request: Request, exc: FarmNotFound):
        return JSONResponse(status_code=404, content={"detail": "Fazenda não encontrada"})

    @app.exception_handler(FieldNotFound)
    async def field_not_found(request: Request, exc: FieldNotFound):
        return JSONResponse(status_code=404, content={"detail": "Talhao nao encontrado"})

    