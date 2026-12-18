from pydantic import BaseModel, Field

from app.models.enum import Crop
from app.schemas.rag import SearchHit


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    crop: Crop | None = None

class AskResponse(BaseModel):
    answer: str
    sources: list[SearchHit]