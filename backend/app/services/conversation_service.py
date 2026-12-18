from typing import Any

from app.models.conversation import TITLE_MAX_LENGTH, Conversation
from app.models.message import Message
from app.repositories.conversation_repository import ConversationRepository
from app.services.exceptions import ConversationNotFound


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
        return conversation, await self.conversations.list_messages(conversation.id)

    async def get_or_start(
        self, conversation_id: int | None, user_id: int, question: str
    ) -> Conversation:
        """Conversa existente do usuário, ou uma nova, que só é gravada no save_exchange."""
        if conversation_id is not None:
            return await self.get(conversation_id, user_id)
        title = " ".join(question.split())[:TITLE_MAX_LENGTH]
        return Conversation(user_id=user_id, title=title)

    async def save_exchange(
        self,
        conversation: Conversation,
        question: str,
        answer: str,
        sources: list[dict[str, Any]],
    ) -> Conversation:
        return await self.conversations.add_exchange(conversation, question, answer, sources)

    async def list(self, user_id: int, limit: int, offset: int) -> tuple[list[Conversation], int]:
        items = await self.conversations.list(user_id, limit, offset)
        return items, await self.conversations.count(user_id)
