from fastapi import FastAPI
from app.api.v1.auth import router as auth_router
from app.api.v1.farm import router as farm_router
from app.api.v1.users import router as users_router

app = FastAPI(title="AgroIA API", version="0.1.0")

app.include_router(users_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(farm_router, prefix="/api/v1")
