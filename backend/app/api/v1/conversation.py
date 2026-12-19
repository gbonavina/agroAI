from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query

from app.api.deps import get_answer_generation, get_conversation_service, get_current_user
from app.models.user import User
from app.schemas.conversation import (
    ConversationDetail,
    ConversationPage,
    ConversationRead,
    ConversationUpdate,
    MessageRead,
)
from app.services.answer_generation import AnswerGeneration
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


@router.patch("/{conversation_id}", response_model=ConversationRead)
async def rename_conversation(
    conversation_id: Annotated[int, Path(le=MAX_INT)],
    data: ConversationUpdate,
    current_user: User = Depends(get_current_user),
    service: ConversationService = Depends(get_conversation_service),
):
    return await service.rename(conversation_id, current_user.id, data.title)


@router.delete("/{conversation_id}", status_code=204)
async def delete_conversation(
    conversation_id: Annotated[int, Path(le=MAX_INT)],
    current_user: User = Depends(get_current_user),
    service: ConversationService = Depends(get_conversation_service),
    generation: AnswerGeneration = Depends(get_answer_generation),
):
    """Exclui a conversa e as mensagens. Se houver uma resposta sendo gerada, para antes."""
    for message_id in await service.list_generating_ids(conversation_id, current_user.id):
        await generation.stop(message_id)
    await service.delete(conversation_id, current_user.id)


@router.post("/{conversation_id}/stop", status_code=204)
async def stop_answer(
    conversation_id: Annotated[int, Path(le=MAX_INT)],
    current_user: User = Depends(get_current_user),
    service: ConversationService = Depends(get_conversation_service),
    generation: AnswerGeneration = Depends(get_answer_generation),
):
    """Para a resposta que está sendo gerada; o texto parcial fica no histórico.

    Também devolve 204 se não houver nada gerando: a resposta pode ter acabado no
    instante do clique.
    """
    for message_id in await service.list_generating_ids(conversation_id, current_user.id):
        await generation.stop(message_id)
