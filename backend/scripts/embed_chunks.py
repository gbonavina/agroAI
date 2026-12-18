"""Gera os embeddings dos chunks sem vetor e grava em documents_chunks.

Preenche só os chunks com embedding NULL (novos, ou cujo embed_input mudou no
load_chunks), um lote por vez, com commit por lote: se cair no meio, é só rodar
de novo que continua de onde parou, sem refazer o que já foi gravado.

Pré-requisito: scripts.load_chunks já rodado.

Uso (a partir de backend/):
  uv run python -m scripts.embed_chunks             # todos os pendentes
  uv run python -m scripts.embed_chunks --lotes 1   # só um lote, para testar
"""

import argparse
import asyncio

from openai import AsyncOpenAI
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import settings
from app.models import DocumentChunk
from app.ai.embedding import OpenAIEmbeddingProvider
from app.models.document_chunk import EMBEDDING_DIM, EMBEDDING_MODEL

LOTE = 100

embedding_provider = OpenAIEmbeddingProvider(
    AsyncOpenAI(api_key=settings.openai_api_key, max_retries=5), model=EMBEDDING_MODEL
)

async def main(max_lotes: int | None) -> None:
    # o cliente já repete sozinho, com espera, erros 429 (rate limit) e 5xx
    client = AsyncOpenAI(api_key=settings.openai_api_key, max_retries=5)
    engine = create_async_engine(settings.database_url)
    Session = async_sessionmaker(engine)
    gravados = lotes = 0
    try:
        while max_lotes is None or lotes < max_lotes:
            # 1. pega um lote de chunks sem embedding
            async with Session() as session:
                lote = (
                    await session.execute(
                        select(DocumentChunk.chunk_id, DocumentChunk.embed_input)
                        .where(DocumentChunk.embedding.is_(None))
                        .order_by(DocumentChunk.chunk_id)
                        .limit(LOTE)
                    )
                ).all()
            if not lote:
                break

            # 2. chama a API fora de transação aberta
            vetores = await embedding_provider.embed([c.embed_input for c in lote])

            # 3. grava o lote (um commit por lote: se cair, o que foi salvo fica)
            async with Session.begin() as session:
                await session.execute(
                    update(DocumentChunk),
                    [
                        {
                            "chunk_id": c.chunk_id,
                            "embedding": v,
                            "embedding_model": EMBEDDING_MODEL,
                        }
                        for c, v in zip(lote, vetores, strict=True)
                    ],
                )
            gravados += len(lote)
            lotes += 1
            print(f"lote {lotes}: {len(lote)} embeddings gravados", flush=True)

        async with Session() as session:
            pendentes = await session.scalar(
                select(func.count()).where(DocumentChunk.embedding.is_(None))
            )
        print(f"{gravados} embeddings gerados nesta execução, {pendentes} pendentes")
    finally:
        await client.close()
        await engine.dispose()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--lotes", type=int, help=f"para após N lotes de {LOTE} (útil para testar)"
    )
    asyncio.run(main(ap.parse_args().lotes))
