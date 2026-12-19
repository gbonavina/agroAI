from app.ai.provider_protocol import EmbeddingProvider
from app.models.enum import Crop
from app.repositories.chunk import ChunkRepository, SearchResult


class RagService:
    def __init__(self, embedder: EmbeddingProvider, chunks: ChunkRepository, max_distance: float):
        self.embedder = embedder
        self.chunks = chunks
        self.max_distance = max_distance

    async def search(self, question: str, k: int, crop: Crop | None = None) -> list[SearchResult]:
        [vector] = await self.embedder.embed([question])
        return await self.chunks.search(vector, k=k, crop=crop)

    async def relevant_sources(
        self, question: str, k: int, crop: Crop | None
    ) -> list[SearchResult]:
        """Fontes para a resposta, ou lista vazia se nem a mais próxima for relevante."""
        results = await self.search(question, k=k, crop=crop)
        if not results or results[0].distance > self.max_distance:
            return []
        return results
