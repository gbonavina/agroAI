from pydantic import BaseModel, Field
from app.models.enum import Crop


class SearchRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    crop: Crop | None = None
    k: int = Field(default=5, ge=1, le=20)


class SearchHit(BaseModel):
    chunk_id: str
    document_title: str
    series: str
    year: int
    page: int
    section_path: str
    text: str
    distance: float
    pdf_url: str