from datetime import timedelta
from typing import Any

from app.models.conversation import TITLE_MAX_LENGTH, Conversation
from app.models.enum import MessageStatus
from app.models.message import Message
from app.repositories.conversation_repository import ConversationRepository
from app.services.answer_generation import GENERATION_TIMEOUT_SECONDS
from app.services.exceptions import ConversationNotFound

# Folga sobre o limite da geração: depois disso, ninguém mais vai terminar a resposta.
ABANDONED_AFTER = timedelta(seconds=GENERATION_TIMEOUT_SECONDS + 60)


# O que o agente lembra da conversa: as 5 últimas perguntas, com as respostas.
HISTORY_MESSAGES = 10


class ConversationService:
    def __init__(self, conversations: ConversationRepository):
        self.conversations = conversations

    async def get(self, conversation_id: int, user_id: int) -> Conversation:
        conversation = await self.conversations.get(conversation_id, user_id)
        if conversation is None:
            raise ConversationNotFound()
        return conversation

    async def get_with_messages(
        self, conversation_id: int, user_id: int
    ) -> tuple[Conversation, list[Message]]:
        conversation = await self.get(conversation_id, user_id)
        await self.conversations.fail_abandoned_answers(conversation.id, ABANDONED_AFTER)
        return conversation, await self.conversations.list_messages(conversation.id)

    async def list_generating_ids(self, conversation_id: int, user_id: int) -> list[int]:
        conversation = await self.get(conversation_id, user_id)
        return await self.conversations.list_generating_ids(conversation.id)

    async def get_or_start(
        self, conversation_id: int | None, user_id: int, question: str
    ) -> Conversation:
        """Conversa existente do usuário, ou uma nova, que só é gravada com a primeira pergunta."""
        if conversation_id is not None:
            return await self.get(conversation_id, user_id)
        title = " ".join(question.split())[:TITLE_MAX_LENGTH]
        return Conversation(user_id=user_id, title=title)

    async def rename(self, conversation_id: int, user_id: int, title: str) -> Conversation:
        conversation = await self.get(conversation_id, user_id)
        await self.conversations.rename(conversation, title)
        return conversation

    async def delete(self, conversation_id: int, user_id: int) -> None:
        await self.conversations.delete(await self.get(conversation_id, user_id))

    async def history(self, conversation: Conversation) -> list[Message]:
        if conversation.id is None:  # conversa nova, ainda não gravada
            return []
        return await self.conversations.list_recent_messages(conversation.id, HISTORY_MESSAGES)

    async def save_exchange(
        self,
        conversation: Conversation,
        question: str,
        answer: str,
        sources: list[dict[str, Any]],
    ) -> Message:
        return await self.conversations.add_exchange(
            conversation, question, answer, sources, MessageStatus.COMPLETE
        )

    async def start_exchange(
        self, conversation: Conversation, question: str, sources: list[dict[str, Any]]
    ) -> Message:
        """Grava a pergunta e reserva a resposta, que o AnswerGeneration vai preencher."""
        return await self.conversations.add_exchange(
            conversation, question, "", sources, MessageStatus.GENERATING
        )

    async def list(self, user_id: int, limit: int, offset: int) -> tuple[list[Conversation], int]:
        items = await self.conversations.list(user_id, limit, offset)
        return items, await self.conversations.count(user_id)
