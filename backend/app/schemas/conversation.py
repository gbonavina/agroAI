from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.enum import MessageRole, MessageStatus
from app.schemas.rag import SearchHit


class ConversationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    created_at: datetime
    updated_at: datetime


class MessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: MessageRole
    status: MessageStatus
    content: str
    sources: list[SearchHit]
    created_at: datetime


class ConversationDetail(ConversationRead):
    messages: list[MessageRead]


class ConversationPage(BaseModel):
    items: list[ConversationRead]
    total: int
    limit: int
    offset: int
