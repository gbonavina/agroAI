from datetime import timedelta
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation
from app.models.enum import MessageRole, MessageStatus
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

    async def rename(self, conversation: Conversation, title: str) -> None:
        # updated_at não muda: renomear não leva a conversa para o topo da lista
        conversation.title = title
        await self.session.commit()

    async def delete(self, conversation: Conversation) -> None:
        # as mensagens vão junto, pelo ON DELETE CASCADE
        await self.session.delete(conversation)
        await self.session.commit()

    async def list_recent_messages(self, conversation_id: int, limit: int) -> list[Message]:
        """As últimas mensagens com texto, da mais antiga para a mais nova."""
        stmt = (
            select(Message)
            .where(
                Message.conversation_id == conversation_id,
                Message.status != MessageStatus.GENERATING,
                Message.content != "",
            )
            .order_by(Message.id.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())[::-1]

    async def add_exchange(
        self,
        conversation: Conversation,
        question: str,
        answer: str,
        sources: list[dict[str, Any]],
        status: MessageStatus,
    ) -> Message:
        """Grava pergunta e resposta juntas, criando a conversa se ela for nova.

        Devolve a mensagem da resposta.
        """
        # now() seria o início da transação, antes da resposta do modelo
        conversation.updated_at = func.clock_timestamp()
        self.session.add(conversation)
        await self.session.flush()

        # o flush entre as duas garante a ordem dos ids
        self.session.add(
            Message(
                conversation_id=conversation.id,
                role=MessageRole.USER,
                status=MessageStatus.COMPLETE,
                content=question,
                sources=[],
            )
        )
        await self.session.flush()

        answer_message = Message(
            conversation_id=conversation.id,
            role=MessageRole.ASSISTANT,
            status=status,
            content=answer,
            sources=sources,
        )
        self.session.add(answer_message)
        await self.session.commit()
        return answer_message

    async def finish_answer(self, message_id: int, content: str, status: MessageStatus) -> None:
        await self.session.execute(
            update(Message).where(Message.id == message_id).values(content=content, status=status)
        )
        await self.session.commit()

    async def list_generating_ids(self, conversation_id: int) -> list[int]:
        stmt = select(Message.id).where(
            Message.conversation_id == conversation_id,
            Message.status == MessageStatus.GENERATING,
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def stop_if_generating(self, message_id: int) -> None:
        await self.session.execute(
            update(Message)
            .where(Message.id == message_id, Message.status == MessageStatus.GENERATING)
            .values(status=MessageStatus.STOPPED)
        )
        await self.session.commit()

    async def fail_abandoned_answers(self, conversation_id: int, older_than: timedelta) -> None:
        """Marca como falha o que ficou "generating" porque o servidor parou no meio."""
        await self.session.execute(
            update(Message)
            .where(
                Message.conversation_id == conversation_id,
                Message.status == MessageStatus.GENERATING,
                Message.created_at < func.now() - older_than,
            )
            .values(status=MessageStatus.FAILED)
        )
        await self.session.commit()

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
