from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.models.enum import Crop


@dataclass
class SearchResult:
    chunk: DocumentChunk
    document: Document
    distance: float


class ChunkRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def search(
        self,
        query_vector: list[float],
        k: int = 5,
        crop: Crop | None = None,
    ) -> list[SearchResult]:
        """Top-k chunks mais próximos do vetor (distância de cosseno), com o documento de origem."""
        dist = DocumentChunk.embedding.cosine_distance(query_vector)

        stmt = (
            select(DocumentChunk, Document, dist.label("distance"))
            .join(Document, DocumentChunk.doc_id == Document.id)
            .where(DocumentChunk.embedding.is_not(None))
        )
        if crop is not None:
            stmt = stmt.where(DocumentChunk.crop == crop)
        stmt = stmt.order_by(dist).limit(k)

        rows = await self.session.execute(stmt)
        return [
            SearchResult(chunk=chunk, document=doc, distance=distance)
            for chunk, doc, distance in rows
        ]