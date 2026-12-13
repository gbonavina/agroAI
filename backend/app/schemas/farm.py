from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.common import UF

# Remove os espaços das pontas antes de validar o tamanho: "   " conta como vazio.
FarmText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]

class FarmCreate(BaseModel):
    name: FarmText
    municipality: FarmText
    state: UF

class FarmRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    municipality: str
    state: UF
    created_at: datetime
    updated_at: datetime

class FarmUpdate(BaseModel):
    name: FarmText | None = Field(default=None)
    municipality: FarmText | None = Field(default=None)
    state: UF | None = Field(default=None)

class FarmPage(BaseModel):
    items: list[FarmRead]
    total: int
    limit: int
    offset: int