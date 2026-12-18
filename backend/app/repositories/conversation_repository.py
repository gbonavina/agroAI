from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation
from app.models.enum import MessageRole
from app.models.message import Message


class ConversationRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, conversation_id: int, user_id: int) -> Conversation | None:
        stmt = select(Conversation).where(
            Conversation.id == conversation_id, Conversation.user_id == user_id
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def count(self, user_id: int) -> int:
        stmt = select(func.count(Conversation.id)).where(Conversation.user_id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one()

    async def list_messages(self, conversation_id: int) -> list[Message]:
        stmt = (
            select(Message).where(Message.conversation_id == conversation_id).order_by(Message.id)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def add_exchange(
        self,
        conversation: Conversation,
        question: str,
        answer: str,
        sources: list[dict[str, Any]],
    ) -> Conversation:
        """Grava pergunta e resposta juntas, criando a conversa se ela for nova."""
        # now() seria o início da transação, antes da resposta do modelo
        conversation.updated_at = func.clock_timestamp()
        self.session.add(conversation)
        await self.session.flush()

        # um flush por mensagem garante a ordem dos ids
        for role, content, message_sources in (
            (MessageRole.USER, question, []),
            (MessageRole.ASSISTANT, answer, sources),
        ):
            self.session.add(
                Message(
                    conversation_id=conversation.id,
                    role=role,
                    content=content,
                    sources=message_sources,
                )
            )
            await self.session.flush()

        await self.session.commit()
        await self.session.refresh(conversation)
        return conversation

    async def list(self, user_id: int, limit: int, offset: int) -> list[Conversation]:
        stmt = (
            select(Conversation)
            .where(Conversation.user_id == user_id)
            .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
