"""Quebra os documentos limpos (data/processed/*.md) em chunks para o vector DB.

Estratégia:
  - um chunk nunca cruza seções: o section_path (caminho de títulos) vale para
    todo o texto do chunk
  - seções grandes são partidas entre parágrafos, até MAX_TOKENS, repetindo o
    último parágrafo no chunk seguinte (OVERLAP) para não perder contexto
  - tabela que continua na página seguinte sem cabeçalho herda a legenda e o
    cabeçalho da parte anterior (ver inherit_headers)
  - nas tabelas de agrotóxicos, praga e ingrediente ativo vazios (célula
    mesclada no PDF) são preenchidos com o valor de cima (ver forward_fill)
  - tabelas viram chunks próprios, junto com a legenda ("Tabela 3. ..."); se não
    couberem, são partidas repetindo o cabeçalho em cada pedaço
  - blocos que precisam do vizinho ficam grudados: frase que anuncia uma lista
    ("...os seguintes requisitos:") nunca fecha um chunk, e chunks pequenos
    (< MIN_CHUNK_TOKENS, ex.: nota de rodapé de tabela) se juntam ao anterior da
    mesma seção
  - page é a página do primeiro bloco do chunk (marcadores <!-- page: N -->)
  - embed_input = documento > seção + texto: é o que vai para o embedding, para
    que "Pragas > ..." carregue de qual documento/cultura se trata

Limitações conhecidas:
  - tabela que perdeu o cabeçalho e não passa nas condições de inherit_headers
    (ex.: com texto entre as partes) fica sem nomes de coluna; nesse caso só
    evitamos repetir a primeira linha de dados como se fosse cabeçalho
  - alguns títulos falsos (pôster que virou texto, frase entre aspas como título)

Saída: data/chunks/chunks.jsonl, um chunk por linha.

Uso (a partir de backend/):
  uv run python scripts/create_chunks.py
"""

from __future__ import annotations

import itertools
import json
import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

import tiktoken
import yaml

DATA = Path(__file__).resolve().parents[2] / "data"
PROCESSED = DATA / "processed"
OUT = DATA / "chunks" / "chunks.jsonl"

# text-embedding-3-small usa o tokenizador cl100k_base
ENC = tiktoken.get_encoding("cl100k_base")

MAX_TOKENS = 500
OVERLAP_MAX_TOKENS = 120  # parágrafo repetido no chunk seguinte, se for curto
MIN_TOKENS = 15  # chunk isolado abaixo disso é resto de layout, não conteúdo
MIN_CHUNK_TOKENS = 80  # abaixo disso o chunk se junta ao vizinho da mesma seção
MERGE_MAX_TOKENS = 650  # teto ao juntar chunks pequenos (pode passar um pouco de MAX)

HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$")
PAGE_RE = re.compile(r"^<!-- page: (\d+) -->$")
CAPTION_RE = re.compile(r"^(Tabela|Quadro)\s*\d+", re.IGNORECASE)
# célula com dose/medida ("350 ml/100 kg sem.", "30 kg/ha"): típico de linha de dados
MEASURE_RE = re.compile(
    r"(?<![A-Za-z\d])\d+(?:[.,]\d+)?\s?(?:ml|mL|l|L|kg|g|mg)\s?(?:/|\b(?!\)))"
)
YEAR_RE = re.compile(r"(?:19|20)\d{2}(?:/\d{2,4})?")
SENTENCE_RE = re.compile(r"(?<=[.!?;])\s+(?=[A-ZÀ-Ý(\"“0-9])")


def count_tokens(text: str) -> int:
    return len(ENC.encode(text))


@dataclass
class Block:
    text: str
    page: int
    is_table: bool
    continues: bool = False  # tabela que continua a anterior (inherit_headers)


@dataclass
class Section:
    path: list[str]
    blocks: list[Block] = field(default_factory=list)


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    crop: str
    section_path: str
    page: int
    text: str
    token_count: int
    embed_input: str


# --------------------------------------------------------------------------- #
# Leitura: markdown -> seções
# --------------------------------------------------------------------------- #
def read_document(path: Path) -> tuple[dict, str]:
    _, front, body = path.read_text().split("---\n", 2)
    return yaml.safe_load(front), body


def parse_sections(body: str) -> list[Section]:
    sections: list[Section] = []
    stack: list[tuple[int, str]] = []
    current = Section(path=[])
    page = 1

    for raw in body.split("\n\n"):
        raw = raw.strip()
        if not raw:
            continue
        if m := PAGE_RE.match(raw):
            page = int(m.group(1))
            continue
        if m := HEADING_RE.match(raw):
            if current.blocks:
                sections.append(current)
            level = len(m.group(1))
            stack = [(lv, t) for lv, t in stack if lv < level] + [(level, m.group(2))]
            current = Section(path=[t for _, t in stack])
            continue
        current.blocks.append(Block(raw, page, is_table=raw.startswith("|")))
    if current.blocks:
        sections.append(current)
    return sections


# --------------------------------------------------------------------------- #
# Montagem dos chunks de uma seção
# --------------------------------------------------------------------------- #
def attach_captions(blocks: list[Block]) -> list[Block]:
    """Junta a legenda "Tabela N." à tabela vizinha (antes ou depois dela)."""
    out: list[Block] = []
    i = 0
    while i < len(blocks):
        b = blocks[i]
        nxt = blocks[i + 1] if i + 1 < len(blocks) else None
        if not b.is_table and CAPTION_RE.match(b.text) and nxt and nxt.is_table:
            out.append(Block(f"{b.text}\n\n{nxt.text}", b.page, is_table=True))
            i += 2
            continue
        if (
            b.is_table
            and nxt
            and not nxt.is_table
            and CAPTION_RE.match(nxt.text)
            and not (
                out and out[-1].is_table is False and CAPTION_RE.match(out[-1].text)
            )
        ):
            out.append(Block(f"{nxt.text}\n\n{b.text}", b.page, is_table=True))
            i += 2
            continue
        out.append(b)
        i += 1
    return out


def _cells(row: str) -> list[str]:
    return [c.strip() for c in row.strip().strip("|").split("|")]


def header_looks_like_data(header: str, body: list[str]) -> bool:
    """O pymupdf4llm às vezes perde o cabeçalho na quebra de página e promove a
    primeira linha de dados a cabeçalho. Cabeçalho de verdade quase nunca tem
    dose/medida, nem repete o primeiro valor das linhas de baixo."""
    cells = [c for c in _cells(header) if c]
    if not cells:
        return False
    if any(MEASURE_RE.search(c) for c in cells):
        return True
    # anos ("2006/07") são comuns em cabeçalho; não contam como número de dado
    numeric = sum(
        bool(re.fullmatch(r"[\d.,\-–≤≥<>%/ ]+", c)) and not YEAR_RE.fullmatch(c)
        for c in cells
    )
    if numeric / len(cells) >= 0.5:
        return True
    # primeira célula se repete embaixo (dados agrupados por praga) e há valor
    # em minúscula ("clotianidina"): cabeçalho usa rótulos ("Ingrediente ativo").
    # Isso separa de cabeçalho em duas linhas ou repetido após quebra de página.
    first = _cells(header)[0]
    repeats = any(_cells(r)[0] == first and _cells(r) != _cells(header) for r in body)
    return bool(first) and repeats and any(c[0].islower() for c in cells)


SEPARATOR_RE = re.compile(r"^\|?(\s*:?-{3,}:?\s*\|)+\s*$")


def _split_caption(text: str) -> tuple[str, list[str]]:
    """Separa a legenda (linhas antes da tabela) das linhas da tabela."""
    lines = text.splitlines()
    first = next(i for i, ln in enumerate(lines) if ln.startswith("|"))
    caption = "\n".join(ln for ln in lines[:first] if ln.strip())
    return caption, lines[first:]


def _has_real_header(lines: list[str]) -> bool:
    return (
        len(lines) > 1
        and bool(SEPARATOR_RE.match(lines[1]))
        and not header_looks_like_data(lines[0], lines[2:])
    )


def inherit_headers(blocks: list[Block]) -> list[Block]:
    """Tabela partida pela quebra de página: o pymupdf4llm extrai cada página
    como uma tabela, e só a primeira tem cabeçalho. Sem ele, o pedaço não diz o
    que é cada coluna nem de que tabela se trata, e some na busca (ex.: linhas
    de Dichelops na tabela de inseticidas do milho caíam para a 18ª posição).

    Uma tabela herda legenda e cabeçalho da anterior só se as três condições
    valerem:
      1. começa na página seguinte à da anterior, sem texto entre as duas
      2. a primeira linha dela parece dado, não cabeçalho
      3. tem o mesmo número de colunas, ou o mesmo descontando as colunas que
         são vazias no cabeçalho (a dose às vezes ocupa 1 célula, às vezes 2);
         nesse caso o cabeçalho herdado perde as colunas vazias
    Funciona em cadeia: a continuação da continuação herda o mesmo cabeçalho.
    """
    out: list[Block] = []
    ref: dict | None = None  # legenda, cabeçalho e página da última tabela
    for block in blocks:
        if not block.is_table:
            ref = None  # texto entre as tabelas: não é continuação
            out.append(block)
            continue
        caption, lines = _split_caption(block.text)
        if _has_real_header(lines):
            ref = {"caption": caption, "header": _cells(lines[0]), "page": block.page}
            out.append(block)
            continue
        if ref is None or block.page != ref["page"] + 1:
            ref = None
            out.append(block)
            continue
        header = ref["header"]
        ncols = len(_cells(lines[0]))
        if ncols != len(header):
            sem_vazias = [c for c in header if c]
            if ncols != len(sem_vazias):
                ref = None
                out.append(block)
                continue
            header = sem_vazias
        rows = [ln for ln in lines if not SEPARATOR_RE.match(ln)]
        head = "| " + " | ".join(header) + " |\n|" + "---|" * len(header)
        legenda = f"{ref['caption']} (continuação)" if ref["caption"] else ""
        text = "\n\n".join(filter(None, [legenda, head + "\n" + "\n".join(rows)]))
        out.append(Block(text, block.page, is_table=True, continues=True))
        ref["page"] = block.page  # a próxima página pode continuar esta
    return out


# colunas que agrupam linhas (célula mesclada no PDF vira célula vazia)
FILL_COLUMNS = {
    0: re.compile(r"praga|doen[çc]a|alvo|cultura", re.IGNORECASE),
    1: re.compile(r"ingrediente", re.IGNORECASE),
}


def forward_fill(blocks: list[Block]) -> list[Block]:
    """Preenchimento para baixo (como o ffill do pandas) nas tabelas de
    agrotóxicos: a célula da praga e a do ingrediente ativo são mescladas no
    PDF e chegam vazias a partir da 2ª linha do grupo. Se a tabela é partida no
    meio do grupo, a linha fica sem a praga, para quem lê e para o embedding.

    Só vale quando o cabeçalho (próprio ou herdado) tem praga/doença/alvo na 1ª
    coluna: em outras tabelas, 1ª coluna vazia costuma ser linha de unidades ou
    subcabeçalho, e preencher estragaria a tabela. O estado passa para a
    continuação na página seguinte. Praga nova não herda o ingrediente da
    anterior.
    """
    out: list[Block] = []
    last: dict[int, str] = {}
    for block in blocks:
        if not block.is_table:
            out.append(block)
            continue
        caption, lines = _split_caption(block.text)
        header = _cells(lines[0])
        cols = [
            i
            for i, rx in FILL_COLUMNS.items()
            if i < len(header) and rx.search(header[i])
        ]
        if not _has_real_header(lines) or 0 not in cols:
            last = {}
            out.append(block)
            continue
        memory = dict(last) if block.continues else {}
        rows = []
        for row in lines[2:]:
            cells = _cells(row)
            if SEPARATOR_RE.match(row) or not any(cells):
                rows.append(row)
                continue
            if cells[0]:  # praga nova: não herda o ingrediente da anterior
                memory = {0: cells[0]}
            for i in cols:
                if i < len(cells):
                    if cells[i]:
                        memory[i] = cells[i]
                    elif memory.get(i):
                        cells[i] = memory[i]
            rows.append("| " + " | ".join(cells) + " |")
        table = "\n".join([lines[0], lines[1], *rows])
        out.append(
            Block(
                "\n\n".join(filter(None, [caption, table])),
                block.page,
                is_table=True,
                continues=block.continues,
            )
        )
        last = memory
    return out


def split_table(block: Block) -> list[str]:
    """Tabela grande: parte por linhas, repetindo legenda + cabeçalho."""
    if count_tokens(block.text) <= MAX_TOKENS:
        return [block.text]
    caption, _, table = (
        block.text.rpartition("\n\n") if "\n\n" in block.text else ("", "", block.text)
    )
    lines = table.splitlines()
    if lines and set(lines[0]) <= set("|-: "):  # tabela sem cabeçalho nenhum
        lines = lines[1:]
    header = lines[:2] if len(lines) > 1 and set(lines[1]) <= set("|-: ") else lines[:1]
    if header_looks_like_data(header[0], lines[len(header) :]):
        # não repete a linha de dados em todo pedaço; só a legenda vai junto
        lines = [header[0]] + lines[len(header) :]
        header = []
    prefix = "\n\n".join(filter(None, [caption, "\n".join(header)]))
    budget = MAX_TOKENS - count_tokens(prefix)
    parts, rows, used = [], [], 0
    for row in lines[len(header) :]:
        n = count_tokens(row)
        if rows and used + n > budget:
            parts.append(rows)
            rows, used = [], 0
        rows.append(row)
        used += n
    if rows:
        parts.append(rows)
    return [f"{prefix}\n" + "\n".join(r) if prefix else "\n".join(r) for r in parts]


def split_paragraph(text: str) -> list[str]:
    """Parágrafo maior que MAX_TOKENS: parte por frases."""
    pieces, current = [], ""
    for sentence in SENTENCE_RE.split(text):
        candidate = f"{current} {sentence}".strip()
        if current and count_tokens(candidate) > MAX_TOKENS:
            pieces.append(current)
            current = sentence
        else:
            current = candidate
    if current:
        pieces.append(current)
    return pieces


def chunk_section(section: Section) -> list[tuple[str, int]]:
    """Devolve [(texto, página)] de uma seção."""
    out: list[tuple[str, int]] = []
    buffer: list[Block] = []

    def flush() -> None:
        if buffer:
            out.append(("\n\n".join(b.text for b in buffer), buffer[0].page))

    def announces(b: Block) -> bool:  # "...são os seguintes requisitos:"
        return not b.is_table and b.text.rstrip().endswith(":")

    for block in forward_fill(inherit_headers(attach_captions(section.blocks))):
        if block.is_table:
            # "...conforme a tabela abaixo:" vai junto com a tabela
            intro = buffer.pop() if buffer and announces(buffer[-1]) else None
            flush()
            buffer = []
            if intro:
                block = Block(f"{intro.text}\n\n{block.text}", intro.page, True)
            out.extend((t, block.page) for t in split_table(block))
            continue
        pieces = (
            split_paragraph(block.text)
            if count_tokens(block.text) > MAX_TOKENS
            else [block.text]
        )
        for piece in pieces:
            p = Block(piece, block.page, is_table=False)
            size = sum(count_tokens(b.text) for b in buffer) + count_tokens(piece)
            if buffer and size > MAX_TOKENS:
                # frase que anuncia lista não fecha chunk: vai para o próximo
                carry = (
                    buffer.pop() if len(buffer) > 1 and announces(buffer[-1]) else None
                )
                flush()
                last = buffer[-1]
                # repete o último parágrafo se for curto e ainda couber junto
                keep = (
                    carry is None
                    and count_tokens(last.text) <= OVERLAP_MAX_TOKENS
                    and count_tokens(last.text) + count_tokens(piece) <= MAX_TOKENS
                )
                buffer = [carry] if carry else [last] if keep else []
            buffer.append(p)
    flush()
    return merge_small(out)


def merge_small(pieces: list[tuple[str, int]]) -> list[tuple[str, int]]:
    """Chunk pequeno (nota de tabela, legenda solta, frase "...os seguintes:")
    junta com o anterior da mesma seção, mesmo passando um pouco do limite; se for
    o primeiro da seção, junta com o seguinte."""
    out: list[tuple[str, int]] = []
    for text, page in pieces:
        if (
            out
            and (
                count_tokens(text) < MIN_CHUNK_TOKENS
                or count_tokens(out[-1][0]) < MIN_CHUNK_TOKENS
                or out[-1][0].rstrip().endswith(":")
            )
            and count_tokens(out[-1][0]) + count_tokens(text) <= MERGE_MAX_TOKENS
        ):
            prev_text, prev_page = out.pop()
            out.append((f"{prev_text}\n\n{text}", prev_page))
        else:
            out.append((text, page))
    return out


def carry_intro(sections: list[Section]) -> None:
    """ "...são necessários os seguintes requisitos:" seguido de subseções (cada
    requisito virou título): a frase vai para o início da primeira subseção, para
    não ficar separada da lista. Se a seção seguinte não é filha (ex.: a equação
    anunciada era imagem e se perdeu), a frase fica onde está."""
    for cur, nxt in itertools.pairwise(sections):
        if not cur.blocks or cur.blocks[-1].is_table:
            continue
        last = cur.blocks[-1]
        is_child = (
            len(nxt.path) > len(cur.path) and nxt.path[: len(cur.path)] == cur.path
        )
        if last.text.rstrip().endswith(":") and is_child:
            nxt.blocks.insert(0, cur.blocks.pop())


def chunk_document(path: Path) -> list[Chunk]:
    meta, body = read_document(path)
    doc_label = f"{meta['series']} - {meta['title']}"
    chunks: list[Chunk] = []
    sections = parse_sections(body)
    carry_intro(sections)
    for section in sections:
        # texto antes do primeiro título (ex.: introdução sem cabeçalho)
        section_path = " > ".join(section.path) or meta["title"]
        # o caminho às vezes já começa pelo título do documento: não repetir
        path_for_embed = [t for t in section.path]
        if (
            path_for_embed
            and path_for_embed[0].lower()[:40] == meta["title"].lower()[:40]
        ):
            path_for_embed = path_for_embed[1:]
        context = " > ".join([doc_label, *path_for_embed])
        for text, page in chunk_section(section):
            tokens = count_tokens(text)
            if tokens < MIN_TOKENS:
                continue
            chunks.append(
                Chunk(
                    chunk_id=f"{meta['id']}-{len(chunks):04d}",
                    doc_id=meta["id"],
                    crop=meta["crop"],
                    section_path=section_path,
                    page=page,
                    text=text,
                    token_count=tokens,
                    embed_input=f"{context}\n\n{text}",
                )
            )
    return chunks


def main() -> None:
    OUT.parent.mkdir(exist_ok=True)
    all_chunks: list[Chunk] = []
    for path in sorted(PROCESSED.glob("*.md")):
        chunks = chunk_document(path)
        all_chunks.extend(chunks)
        print(f"{path.stem:22} {len(chunks):5} chunks")

    with OUT.open("w") as f:
        for c in all_chunks:
            f.write(json.dumps(asdict(c), ensure_ascii=False) + "\n")

    tokens = sorted(c.token_count for c in all_chunks)
    faixas = Counter(
        "<100"
        if t < 100
        else "100-299"
        if t < 300
        else "300-500"
        if t <= 500
        else ">500"
        for t in tokens
    )
    print(
        f"\n{len(all_chunks)} chunks, {sum(tokens)} tokens | mediana {tokens[len(tokens) // 2]}"
        f" | faixas {dict(faixas)} -> {OUT}"
    )


if __name__ == "__main__":
    main()
