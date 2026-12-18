from pydantic import BaseModel, ConfigDict, Field

from app.models.enum import Crop
from app.schemas.rag import SearchHit


class AskRequest(BaseModel):
    # sem o exemplo, o Swagger preenche um conversation_id que não existe e a rota dá 404
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [{"question": "Como controlar a broca-do-café?", "crop": "cafe"}]
        }
    )

    question: str = Field(min_length=3, max_length=500)
    crop: Crop | None = None
    # sem o id, a pergunta começa uma conversa nova
    conversation_id: int | None = Field(default=None, ge=1, le=2**31 - 1)

class AskResponse(BaseModel):
    conversation_id: int
    answer: str
    sources: list[SearchHit]