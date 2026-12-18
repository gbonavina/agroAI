from collections.abc import AsyncIterator
from dataclasses import dataclass

from app.ai.provider_protocol import EmbeddingProvider
from app.models.enum import Crop
from app.repositories.chunk import ChunkRepository, SearchResult
from app.ai.llm_provider import LLMProvider
from app.ai.prompts import SYSTEM_PROMPT, build_user_message

NOT_FOUND_ANSWER = "Não encontrei nas publicações da Embrapa informações sobre esse assunto..."


@dataclass
class Answer:
    text: str
    sources: list[SearchResult]


@dataclass
class AnswerStream:
    chunks: AsyncIterator[str]
    sources: list[SearchResult]


async def _single_chunk(text: str) -> AsyncIterator[str]:
    yield text


class RagService:
    def __init__(self, embedder: EmbeddingProvider, llm: LLMProvider, chunks: ChunkRepository, max_distance: float):
        self.embedder = embedder
        self.llm = llm
        self.chunks = chunks
        self.max_distance = max_distance

    async def search(self, question: str, k: int, crop: Crop | None = None) -> list[SearchResult]:
        [vector] = await self.embedder.embed([question])
        return await self.chunks.search(vector, k=k, crop=crop)

    async def ask(self, question: str, k: int, crop: Crop | None = None) -> Answer:
        sources = await self._relevant_sources(question, k=k, crop=crop)
        if not sources:
            return Answer(text=NOT_FOUND_ANSWER, sources=[])

        text = await self.llm.generate(SYSTEM_PROMPT, build_user_message(question, sources))
        return Answer(text=text, sources=sources)

    async def ask_stream(self, question: str, k: int, crop: Crop | None = None) -> AnswerStream:
        sources = await self._relevant_sources(question, k=k, crop=crop)
        if not sources:
            return AnswerStream(chunks=_single_chunk(NOT_FOUND_ANSWER), sources=[])

        chunks = await self.llm.generate_stream(
            SYSTEM_PROMPT, build_user_message(question, sources)
        )
        return AnswerStream(chunks=chunks, sources=sources)

    async def _relevant_sources(
        self, question: str, k: int, crop: Crop | None
    ) -> list[SearchResult]:
        """Fontes para a resposta, ou lista vazia se nem a mais próxima for relevante."""
        results = await self.search(question, k=k, crop=crop)
        if not results or results[0].distance > self.max_distance:
            return []
        return results
