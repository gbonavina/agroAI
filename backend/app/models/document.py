from datetime import datetime

from sqlalchemy import DateTime, Enum, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.enum import Crop


class Document(Base):
    """Publicação técnica da Embrapa que alimenta o RAG (uma linha por PDF)."""

    __tablename__ = "documents"

    # slug legível, o mesmo usado nos arquivos e chunks (ex.: "cafe-ct8-2024")
    id: Mapped[str] = mapped_column(String(64), primary_key=True)

    crop: Mapped[Crop] = mapped_column(
        Enum(
            Crop,
            native_enum=False,
            length=20,
            values_callable=lambda e: [m.value for m in e],
            create_constraint=True,
            name="crop",
        ),
        index=True,
    )
    title: Mapped[str] = mapped_column(String(300))
    series: Mapped[str] = mapped_column(String(200))  # "Circular Técnica 8"
    year: Mapped[int] = mapped_column(Integer)
    unit: Mapped[str] = mapped_column(String(100))  # "Embrapa Café"
    pages: Mapped[int | None] = mapped_column(Integer)
    item_url: Mapped[str] = mapped_column(Text)  # página do item no Infoteca
    pdf_url: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
