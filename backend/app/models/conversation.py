from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

TITLE_MAX_LENGTH = 120


class Conversation(Base):
    __tablename__ = "conversations"
    # a listagem filtra pelo usuário e ordena da mais recente
    __table_args__ = (Index("ix_conversations_user_id_updated_at", "user_id", "updated_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(TITLE_MAX_LENGTH))  # começo da primeira pergunta
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # momento da última mensagem
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
