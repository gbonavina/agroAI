"""Carrega data/chunks/chunks.jsonl na tabela documents_chunks (sem embeddings).

  - upsert pelo chunk_id: rodar de novo atualiza em vez de duplicar
  - se o embed_input de um chunk mudou (ex.: chunking refeito), o embedding
    antigo é zerado (NULL) para ser gerado de novo; se não mudou, é mantido
  - chunks que estão no banco mas sumiram do arquivo (de documentos presentes
    no arquivo) são apagados, para não sobrar chunk órfão após re-chunking

O embedding fica NULL: a etapa de embeddings lê os chunks com
`embedding IS NULL`, gera o vetor a partir do embed_input e grava em embedding.

Pré-requisito: documents já carregada (scripts.load_documents), por causa da FK.

Uso (a partir de backend/):
  uv run python -m scripts.load_chunks
"""

from __future__ import annotations

import asyncio
import json
from itertools import batched
from pathlib import Path

from sqlalchemy import case, delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine

from app.core.config import settings
from app.models import Document, DocumentChunk
from app.models.enum import Crop

CHUNKS = Path(__file__).resolve().parents[2] / "data" / "chunks" / "chunks.jsonl"
COLUNAS = [
    "chunk_id",
    "doc_id",
    "crop",
    "section_path",
    "page",
    "text",
    "token_count",
    "embed_input",
]
LOTE = 500  # linhas por INSERT (o asyncpg aceita até 32767 parâmetros)


def ler_chunks(caminho: Path) -> list[dict]:
    linhas = []
    with caminho.open() as f:
        for n, raw in enumerate(f, start=1):
            chunk = json.loads(raw)
            faltando = [c for c in COLUNAS if chunk.get(c) in (None, "")]
            if faltando:
                raise ValueError(f"linha {n}: campos faltando {faltando}")
            linha = {c: chunk[c] for c in COLUNAS}
            linha["crop"] = Crop(chunk["crop"])
            linhas.append(linha)
    ids = [linha["chunk_id"] for linha in linhas]
    if len(ids) != len(set(ids)):
        raise ValueError("chunk_id repetido em chunks.jsonl")
    return linhas


async def checar_documentos(conn: AsyncConnection, linhas: list[dict]) -> None:
    no_banco = set(await conn.scalars(select(Document.id)))
    faltando = sorted({linha["doc_id"] for linha in linhas} - no_banco)
    if faltando:
        raise SystemExit(
            f"documentos ausentes na tabela documents: {faltando}\n"
            "rode antes: uv run python -m scripts.load_documents"
        )


async def upsert(conn: AsyncConnection, linhas: list[dict]) -> None:
    for lote in batched(linhas, LOTE):
        stmt = insert(DocumentChunk).values(list(lote))
        novo = stmt.excluded
        stmt = stmt.on_conflict_do_update(
            index_elements=[DocumentChunk.chunk_id],
            set_={
                **{c: novo[c] for c in COLUNAS if c != "chunk_id"},
                # texto de entrada mudou -> vetor antigo não serve mais
                "embedding": case(
                    (
                        DocumentChunk.embed_input.is_distinct_from(novo.embed_input),
                        None,
                    ),
                    else_=DocumentChunk.embedding,
                ),
                "updated_at": func.now(),
            },
        )
        await conn.execute(stmt)


async def apagar_orfaos(conn: AsyncConnection, linhas: list[dict]) -> int:
    docs = {linha["doc_id"] for linha in linhas}
    ids = [linha["chunk_id"] for linha in linhas]
    result = await conn.execute(
        delete(DocumentChunk).where(
            DocumentChunk.doc_id.in_(docs), DocumentChunk.chunk_id.not_in(ids)
        )
    )
    return result.rowcount


async def carregar(linhas: list[dict]) -> None:
    engine = create_async_engine(settings.database_url)
    async with engine.begin() as conn:  # tudo numa transação
        await checar_documentos(conn, linhas)
        await upsert(conn, linhas)
        orfaos = await apagar_orfaos(conn, linhas)
        total, sem_embedding = (
            await conn.execute(
                select(
                    func.count(),
                    func.count().filter(DocumentChunk.embedding.is_(None)),
                ).select_from(DocumentChunk)
            )
        ).one()
    await engine.dispose()
    print(
        f"{len(linhas)} chunks carregados (upsert), {orfaos} órfãos apagados | "
        f"documents_chunks: {total} chunks, {sem_embedding} sem embedding"
    )


def main() -> None:
    asyncio.run(carregar(ler_chunks(CHUNKS)))


if __name__ == "__main__":
    main()
