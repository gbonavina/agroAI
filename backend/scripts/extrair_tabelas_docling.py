"""Reextrai com Docling só as páginas que têm tabela (modo híbrido).

O pymupdf4llm é rápido e bom em texto corrido, mas quebra cabeçalhos de tabela
("Resis | tência a nemat | oides"). O Docling (TableFormer) acerta bem mais, porém
leva ~20 s/página em CPU. Então rodamos ele só onde o pymupdf4llm achou tabela.

Depende de data/interim/<id>.json (gerado por preparar_documentos.py) e grava
data/interim/<id>.tabelas.json = {"<página>": ["| tabela md |", ...]}.

Docling puxa PyTorch, por isso fica fora do pyproject. Rode a partir de backend/:
  uv run --no-project --python 3.12 --with docling --with pymupdf \
      python scripts/extrair_tabelas_docling.py [ids...]
Depois rode preparar_documentos.py de novo: ele usa as tabelas do Docling se existirem.

Modo --texto (documentos com layout de revista, ver DOCS_TEXTO_DOCLING em
preparar_documentos.py): extrai o documento inteiro com o Docling, cuja ordem de
leitura acerta colunas e caixas onde o pymupdf4llm embaralha seções. Grava
data/interim/<id>.docling.json no mesmo formato do cache do pymupdf.
  uv run --no-project --python 3.12 --with docling --with pymupdf \
      python scripts/extrair_tabelas_docling.py --texto cafe-ct8-2024 cafe-ct9-2024
"""

from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path

import pymupdf
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions, TableFormerMode
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling_core.types.doc import TableItem

DATA = Path(__file__).resolve().parents[2] / "data"
RAW = DATA / "raw"
INTERIM = DATA / "interim"


def paginas_com_tabela(cache: Path) -> list[int]:
    paginas = json.loads(cache.read_text())
    return [
        p["page"]
        for p in paginas
        if any(ln.lstrip().startswith("|") for ln in p["text"].splitlines())
    ]


def conversor() -> DocumentConverter:
    opts = PdfPipelineOptions(do_ocr=False, do_table_structure=True)
    opts.table_structure_options.mode = TableFormerMode.ACCURATE
    return DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)}
    )


def extrair(
    conv: DocumentConverter, pdf: Path, paginas: list[int]
) -> dict[str, list[str]]:
    with tempfile.TemporaryDirectory() as tmp:
        subset = Path(tmp) / "subset.pdf"
        origem = pymupdf.open(pdf)
        novo = pymupdf.open()
        for p in paginas:
            novo.insert_pdf(origem, from_page=p - 1, to_page=p - 1)
        novo.save(subset)
        doc = conv.convert(subset).document

    tabelas: dict[str, list[str]] = {}
    for item, _ in doc.iterate_items():
        if not isinstance(item, TableItem) or not item.prov:
            continue
        pagina_original = paginas[item.prov[0].page_no - 1]
        md = item.export_to_markdown(doc=doc).strip()
        if md:
            tabelas.setdefault(str(pagina_original), []).append(md)
    return tabelas


def extrair_texto(conv: DocumentConverter, pdf: Path, destino: Path) -> int:
    doc = conv.convert(pdf).document
    paginas = [
        {"page": p, "text": doc.export_to_markdown(page_no=p)}
        for p in range(1, doc.num_pages() + 1)
    ]
    destino.write_text(json.dumps(paginas, ensure_ascii=False))
    return len(paginas)


def main() -> None:
    fontes = json.loads((DATA / "fontes_embrapa.json").read_text())
    args = sys.argv[1:]
    modo_texto = "--texto" in args
    ids = [a for a in args if not a.startswith("--")]
    if ids:
        fontes = [f for f in fontes if f["id"] in ids]

    conv = conversor()
    if modo_texto:
        for meta in fontes:
            t = time.time()
            n = extrair_texto(
                conv, RAW / meta["filename"], INTERIM / f"{meta['id']}.docling.json"
            )
            print(
                f"{meta['id']:22} {n:4} pág (texto completo) em {time.time() - t:6.0f}s",
                flush=True,
            )
        return

    for meta in fontes:
        cache = INTERIM / f"{meta['id']}.json"
        destino = INTERIM / f"{meta['id']}.tabelas.json"
        if not cache.exists():
            print(
                f"SEM CACHE  {meta['id']} (rode preparar_documentos.py antes)",
                flush=True,
            )
            continue
        if destino.exists():
            print(f"{meta['id']:22} já extraído, pulando", flush=True)
            continue
        paginas = paginas_com_tabela(cache)
        if not paginas:
            destino.write_text("{}")
            print(f"{meta['id']:22} sem tabelas", flush=True)
            continue
        t = time.time()
        tabelas = extrair(conv, RAW / meta["filename"], paginas)
        destino.write_text(json.dumps(tabelas, ensure_ascii=False))
        n = sum(len(v) for v in tabelas.values())
        print(
            f"{meta['id']:22} {len(paginas):4} pág c/ tabela -> {n:3} tabelas "
            f"em {time.time() - t:6.0f}s",
            flush=True,
        )


if __name__ == "__main__":
    main()
