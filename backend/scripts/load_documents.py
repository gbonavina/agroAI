"""Carrega data/fontes_embrapa.json na tabela documents.

Upsert pelo id: rodar de novo atualiza os metadados em vez de duplicar, então
é seguro repetir depois de editar o JSON ou incluir publicações novas.

pages vem da contagem real do PDF em data/raw/ (o número do catálogo do Infoteca
às vezes não conta capa/contracapa e não bate com as páginas citadas nos chunks);
o valor do JSON só é usado se o PDF não estiver lá.

Uso (a partir de backend/):
  uv run python -m scripts.load_documents
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pymupdf
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import settings
from app.models import Document
from app.models.enum import Crop

DATA = Path(__file__).resolve().parents[2] / "data"
FONTES = DATA / "fontes_embrapa.json"
RAW = DATA / "raw"
COLUNAS = ["id", "title", "series", "year", "unit", "pages", "item_url", "pdf_url"]


def ler_fontes(caminho: Path) -> list[dict]:
    linhas = []
    for fonte in json.loads(caminho.read_text()):
        faltando = [c for c in COLUNAS if c != "pages" and not fonte.get(c)]
        if faltando:
            raise ValueError(f"{fonte.get('id', '?')}: campos faltando {faltando}")
        linha = {c: fonte.get(c) for c in COLUNAS}
        pdf = RAW / fonte["filename"]
        if pdf.exists():
            with pymupdf.open(pdf) as doc:
                linha["pages"] = doc.page_count
        linha["crop"] = Crop(fonte["crop"])  # falha cedo se a cultura não existir
        linhas.append(linha)
    ids = [linha["id"] for linha in linhas]
    if len(ids) != len(set(ids)):
        raise ValueError("ids repetidos em fontes_embrapa.json")
    return linhas


async def carregar(linhas: list[dict]) -> int:
    engine = create_async_engine(settings.database_url)
    stmt = insert(Document).values(linhas)
    stmt = stmt.on_conflict_do_update(
        index_elements=[Document.id],
        set_={
            **{c: stmt.excluded[c] for c in COLUNAS + ["crop"] if c != "id"},
            "updated_at": func.now(),
        },
    )
    async with engine.begin() as conn:
        await conn.execute(stmt)
        total = await conn.scalar(select(func.count()).select_from(Document))
    await engine.dispose()
    return total


def main() -> None:
    linhas = ler_fontes(FONTES)
    total = asyncio.run(carregar(linhas))
    print(f"{len(linhas)} documentos carregados (upsert); tabela documents tem {total}")


if __name__ == "__main__":
    main()
