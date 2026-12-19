from functools import lru_cache

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from langchain_core.language_models import BaseChatModel
from openai import AsyncOpenAI
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.database import SessionLocal, get_db
from app.core.redis import get_redis
from app.core.security import decode_token
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.services.exceptions import InvalidToken
from app.repositories.refresh_token_repository import RefreshTokenRepository
from app.services.auth_services import AuthService
from app.repositories.farm_repository import FarmRepository
from app.services.farm_service import FarmService
from app.services.forecast_service import ForecastService

from app.repositories.field_repository import FieldRepository
from app.services.field_service import FieldService

from app.repositories.season_repository import SeasonRepository
from app.services.season_service import SeasonService
from app.ai.embedding import OpenAIEmbeddingProvider
from app.ai.provider_protocol import EmbeddingProvider
from app.core.config import settings
from app.repositories.chunk import ChunkRepository
from app.repositories.conversation_repository import ConversationRepository
from app.services.answer_generation import AnswerGeneration
from app.services.conversation_service import ConversationService
from app.services.question_limiter import QuestionLimiter
from app.services.rag_service import RagService
from app.services.assistant_service import AssistantService
from app.ai.agent.graph import make_llm
from app.ai.scope import LLMScopeFilter, ScopeFilter

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

def get_auth_service(db: AsyncSession = Depends(get_db)) -> AuthService:
    return AuthService(UserRepository(db), RefreshTokenRepository(db))

async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    # 1. decodifique o token esperando o tipo "access"
    # 2. pegue o id no "sub"
    # 3. busque o usuário pelo id
    # 4. se não existir ou estiver inativo, é 401
    # 5. devolva o usuário
    try:
        payload = decode_token(token, "access")
    except InvalidToken:
        raise HTTPException(status_code=401, detail="Token invalido", headers={"WWW-Authenticate": "Bearer"})

    user_id = int(payload["sub"])
    user = await UserRepository(db).get_by_id(user_id)

    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Nao autenticado", headers={"WWW-Authenticate": "Bearer"})

    return user

def get_farm_service(db: AsyncSession = Depends(get_db)) -> FarmService:
    return FarmService(FarmRepository(db))

def get_field_service(db: AsyncSession = Depends(get_db)) -> FieldService:
    return FieldService(FieldRepository(db), FarmRepository(db))

def get_season_service(db: AsyncSession = Depends(get_db)) -> SeasonService:
    return SeasonService(SeasonRepository(db), FieldRepository(db), FarmRepository(db))


def get_forecast_service(
    db: AsyncSession = Depends(get_db), redis: Redis = Depends(get_redis)
) -> ForecastService:
    return ForecastService(FarmRepository(db), FieldRepository(db), redis)


@lru_cache
def get_openai_client() -> AsyncOpenAI:
    return AsyncOpenAI(api_key=settings.openai_api_key)


def get_embedding_provider(
    client: AsyncOpenAI = Depends(get_openai_client),
) -> EmbeddingProvider:
    return OpenAIEmbeddingProvider(client)


@lru_cache
def get_chat_model() -> BaseChatModel:
    return make_llm()


def get_scope_filter(llm: BaseChatModel = Depends(get_chat_model)) -> ScopeFilter:
    return LLMScopeFilter(llm)


def get_rag_service(
    db: AsyncSession = Depends(get_db),
    embedder: EmbeddingProvider = Depends(get_embedding_provider),
) -> RagService:
    return RagService(embedder, ChunkRepository(db), settings.rag_max_distance)


def get_assistant_service(
    db: AsyncSession = Depends(get_db),
    llm: BaseChatModel = Depends(get_chat_model),
    scope: ScopeFilter = Depends(get_scope_filter),
    rag: RagService = Depends(get_rag_service),
    redis: Redis = Depends(get_redis),
) -> AssistantService:
    return AssistantService(llm, scope, rag, db, redis)


def get_question_limiter(redis: Redis = Depends(get_redis)) -> QuestionLimiter:
    return QuestionLimiter(
        redis, settings.question_limit, settings.question_limit_window_seconds
    )


def get_conversation_service(db: AsyncSession = Depends(get_db)) -> ConversationService:
    return ConversationService(ConversationRepository(db))


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    return SessionLocal


def get_answer_generation(
    sessions: async_sessionmaker[AsyncSession] = Depends(get_session_factory),
) -> AnswerGeneration:
    return AnswerGeneration(sessions)
