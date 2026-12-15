from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.services.exceptions import FarmNotFound, FieldNotFound, SeasonNotFound, InvalidSeasonDates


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

    @app.exception_handler(InvalidSeasonDates)
    async def invalid_season_dates(request: Request, exc: InvalidSeasonDates):
        return JSONResponse(status_code=422, content={"detail": str(exc)})
