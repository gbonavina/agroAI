from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, Enum, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.enum import Crop

EMBEDDING_MODEL = "text-embedding-3-small"
EMBEDDING_DIM = 1536


class DocumentChunk(Base):
    """Trecho de um documento, com o embedding usado na busca do RAG.

    Gerado por scripts/create_chunks.py; o chunk_id é estável ("cafe-ct8-2024-0009"),
    então recarregar o acervo é um upsert.
    """

    __tablename__ = "documents_chunks"
    __table_args__ = (
        # busca por similaridade de cosseno (operador <=>)
        Index(
            "ix_chunks_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    chunk_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    doc_id: Mapped[str] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    # repetido do documento para filtrar a busca por cultura sem join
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

    section_path: Mapped[str] = mapped_column(Text)
    page: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)  # mostrado e citado na resposta
    token_count: Mapped[int] = mapped_column(Integer)
    embed_input: Mapped[str] = mapped_column(Text)  # documento > seção + texto

    embedding_model: Mapped[str] = mapped_column(
        String(64), server_default=EMBEDDING_MODEL
    )
    # nulo até o embedding ser gerado: dá para carregar os chunks e preencher depois
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
