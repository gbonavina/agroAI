import asyncio
import time

from openai import AsyncOpenAI
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.ai.embedding import OpenAIEmbeddingProvider
from app.ai.llm import OpenAILLMProvider
from app.ai.prompts import SYSTEM_PROMPT, build_user_message
from app.core.config import settings
from app.models.enum import Crop
from app.repositories.chunk import ChunkRepository
from app.services.rag_service import RagService

PERGUNTA = (
    "Qual inseticida usar no tratamento de sementes de milho "
    "contra o percevejo Dichelops melacanthus?"
)


async def main() -> None:
    # engine próprio, sem echo, para o terminal não encher de SQL
    engine = create_async_engine(settings.database_url)
    Session = async_sessionmaker(engine)
    client = AsyncOpenAI(api_key=settings.openai_api_key)

    async with Session() as session:
        rag = RagService(OpenAIEmbeddingProvider(client), ChunkRepository(session))
        results = await rag.search(PERGUNTA, crop=Crop("milho"))

    for r in results:
        print(f"  fonte: {r.chunk.chunk_id} (p. {r.chunk.page})")

    user_msg = build_user_message(PERGUNTA, results)

    for effort in ["none", "medium"]:
        llm = OpenAILLMProvider(client, settings.llm_model, effort)

        inicio = time.perf_counter()
        resposta = await llm.generate(SYSTEM_PROMPT, user_msg)
        segundos = time.perf_counter() - inicio

        print(f"\n{'=' * 70}\nreasoning_effort={effort} | {segundos:.1f}s\n{'=' * 70}")
        print(resposta)

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())