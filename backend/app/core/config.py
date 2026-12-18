from pydantic_settings import SettingsConfigDict, BaseSettings

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")

    database_url: str
    secret_key: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    openai_api_key: str
    llm_model: str = "gpt-6-luna"
    llm_reasoning_effort: str = "low"
    rag_top_k: int = 5
    rag_max_distance: float = 0.7

settings = Settings()