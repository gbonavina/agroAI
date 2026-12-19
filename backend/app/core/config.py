from pydantic import field_validator
from pydantic_settings import SettingsConfigDict, BaseSettings
from sqlalchemy.engine import make_url

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")

    # no Neon, passa pelo pool de conexões (PgBouncer)
    database_url: str
    # conexão direta, que as migrations precisam; sem ela, usam a database_url
    database_url_unpooled: str | None = None
    # banco dos testes, que apagam e recriam as tabelas
    test_database_url: str | None = None
    secret_key: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    openai_api_key: str
    llm_model: str = "gpt-6-luna"
    llm_reasoning_effort: str = "low"
    rag_top_k: int = 5
    rag_max_distance: float = 0.7
    # o padrão é o Redis do docker-compose
    redis_url: str = "redis://localhost:6379/0"
    question_limit: int = 20
    question_limit_window_seconds: int = 3600

    @field_validator("database_url", "database_url_unpooled", "test_database_url")
    @classmethod
    def use_asyncpg(cls, value: str | None) -> str | None:
        """Aceita a URL como o Neon fornece, que é escrita para o libpq e não para o asyncpg."""
        if value is None:
            return None
        url = make_url(value)
        if url.drivername in ("postgres", "postgresql"):
            url = url.set(drivername="postgresql+asyncpg")
        query = dict(url.query)
        query.pop("channel_binding", None)  # o asyncpg não tem essa opção
        if sslmode := query.pop("sslmode", None):
            query["ssl"] = sslmode
        return url.set(query=query).render_as_string(hide_password=False)


settings = Settings()