from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query

from app.api.deps import get_conversation_service, get_current_user
from app.models.user import User
from app.schemas.conversation import (
    ConversationDetail,
    ConversationPage,
    ConversationRead,
    MessageRead,
)
from app.services.conversation_service import ConversationService

# Maior valor de um INTEGER no Postgres: acima disso a consulta falha.
MAX_INT = 2**31 - 1

router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.get("", response_model=ConversationPage)
async def list_conversations(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=MAX_INT),
    current_user: User = Depends(get_current_user),
    service: ConversationService = Depends(get_conversation_service),
):
    """Conversas do usuário, da mais recente para a mais antiga."""
    items, total = await service.list(current_user.id, limit, offset)
    return ConversationPage(items=items, total=total, limit=limit, offset=offset)


@router.get("/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(
    conversation_id: Annotated[int, Path(le=MAX_INT)],
    current_user: User = Depends(get_current_user),
    service: ConversationService = Depends(get_conversation_service),
):
    """Conversa com as mensagens na ordem em que foram trocadas."""
    conversation, messages = await service.get_with_messages(conversation_id, current_user.id)
    return ConversationDetail(
        **ConversationRead.model_validate(conversation).model_dump(),
        messages=[MessageRead.model_validate(m) for m in messages],
    )
