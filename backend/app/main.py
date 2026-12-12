from fastapi import FastAPI
from app.api.v1.auth import router as auth_router

app = FastAPI(title="AgroIA API", version="0.1.0")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}

app.include_router(auth_router, prefix="/api/v1")