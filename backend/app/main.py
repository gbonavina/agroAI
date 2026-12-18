from fastapi import FastAPI
from app.api.v1.auth import router as auth_router
from app.api.v1.farm import router as farm_router
from app.api.v1.users import router as users_router
from app.api.v1.field import router as field_router
from app.api.v1.season import router as season_router
from app.api.v1.rag import router as rag_router
from app.api.v1.conversation import router as conversation_router

from app.api.errors import register_exception_handlers

app = FastAPI(title="AgroIA API", version="0.1.0")

register_exception_handlers(app)

app.include_router(users_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(farm_router, prefix="/api/v1")
app.include_router(field_router, prefix="/api/v1")
app.include_router(season_router, prefix="/api/v1")
app.include_router(rag_router, prefix="/api/v1")
app.include_router(conversation_router, prefix="/api/v1")
