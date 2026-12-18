"""Extrai e limpa os PDFs da Embrapa para alimentar o vector DB.

Etapas:
  1. extrair: PDF -> markdown por página (pymupdf4llm), cacheado em data/interim/<id>.json
  1b. (opcional) tabelas do Docling para páginas com tabela, cacheadas em
      data/interim/<id>.tabelas.json por scripts/extrair_tabelas_docling.py; quando
      existem, substituem as tabelas do pymupdf4llm (modo híbrido)
  2. limpar:  remove boilerplate editorial, referências, ruído de markup e junta
              parágrafos quebrados entre páginas/figuras -> data/processed/<id>.md

Uso (a partir de backend/):
  uv run python scripts/preparar_documentos.py            # tudo
  uv run python scripts/preparar_documentos.py soja-ct202-2024   # só alguns ids
  uv run python scripts/preparar_documentos.py --reextrair       # ignora o cache
"""

from __future__ import annotations

import argparse
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

# Documentos cujo texto vem do Docling (extrair_tabelas_docling.py --texto) em vez
# do pymupdf4llm. A ordem de leitura do Docling acerta colunas e caixas onde o
# pymupdf4llm embaralha seções (ex.: texto das cochonilhas sob "Ácaro-vermelho"),
# mas em outros documentos espalha caixas de afiliação ou perde texto. A escolha é
# por documento, medida com scripts/avaliar_extracao.py (rodar de novo ao incluir
# PDFs novos).
DOCS_TEXTO_DOCLING = {
    "cafe-cot8-2026",
    "cafe-ct48-2021",
    "cafe-ct8-2024",
    "cafe-ct9-2024",
    "cafe-sp1-2022",
    "cana-cot181-2012",
    "cana-cot229-2019",
    "cana-cot264-2021",
    "cana-ct54-2022",
    "cana-sp23-2016",
    "laranja-ct123-2017",
    "laranja-doc471-2018",
    "milho-ct181-2012",
    "soja-doc458-2023",
}

DATA = Path(__file__).resolve().parents[2] / "data"
RAW = DATA / "raw"
INTERIM = DATA / "interim"
PROCESSED = DATA / "processed"


# --------------------------------------------------------------------------- #
# 1. Extração
# --------------------------------------------------------------------------- #
def extrair(pdf: Path, destino: Path) -> list[dict]:
    import pymupdf4llm

    chunks = pymupdf4llm.to_markdown(
        str(pdf),
        page_chunks=True,
        header=False,  # remove cabeçalho corrente (título/série + nº da página)
        footer=False,
        use_ocr=False,  # os PDFs já têm camada de texto
        show_progress=False,
    )
    paginas = [
        {"page": c["metadata"]["page_number"], "text": c["text"]} for c in chunks
    ]
    destino.write_text(json.dumps(paginas, ensure_ascii=False))
    return paginas


# --------------------------------------------------------------------------- #
# 2. Limpeza
# --------------------------------------------------------------------------- #
SUPERSCRIPT = str.maketrans("0123456789+-−", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁻")
SUBSCRIPT = str.maketrans("0123456789+-", "₀₁₂₃₄₅₆₇₈₉₊₋")

RE_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
RE_HEADING_ML = re.compile(r"^(#{1,6})\s+(.*)$", re.MULTILINE)
RE_REFERENCIAS = re.compile(
    r"^(refer[êe]ncias?( bibliogr[áa]ficas?)?|literatura (citada|consultada)|"
    r"bibliografia( consultada)?|obras consultadas)\s*$",
    re.IGNORECASE,
)
# Seções inteiras que não agregam ao RAG
RE_SECAO_DESCARTAR = re.compile(
    r"^(autores|todos os autores|autoria|sum[áa]rio|[íi]ndice|agradecimentos?|"
    r"editores? t[ée]cnicos?|comit[êe] .*publica[çc][õo]es.*|expediente)\s*$",
    re.IGNORECASE,
)
# Parágrafos de expediente / ficha catalográfica / capa
RE_BOILERPLATE = re.compile(
    r"(ISSN \d{4}-\d{3}[\dX]|ISBN|Dados Internacionais de Catalog|CDD \d|"
    r"Todos os direitos reservados|reprodução não autorizada|Lei n[ºo°] ?9\.610|"
    r"Comit[êe] (Local )?de Publica|Exemplares desta publica|Revisão de texto|"
    r"Normaliza[çc][ãa]o bibliogr|Projeto gr[áa]fico|Edi[çc][ãa]o executiva|"
    r"Editora[çc][ãa]o eletr|Diagrama[çc][ãa]o|Foto da capa|Foto de capa|"
    r"Publica[çc][ãa]o digital|1ª edi[çc][ãa]o|impress[ãa]o \(\d{4}\)|"
    r"fale-conosco/sac|Caixa Postal \d+|CEP \d{5}|Fone: ?\(\d{2}\)|"
    r"Minist[ée]rio da Agricultura,? Pecu[áa]ria|^Empresa Brasileira de Pesquisa|"
    r"CRB-\d|Membros:|Presidente:|Secret[áa]ri[oa](-executiv[oa])?:)",
    re.IGNORECASE,
)
RE_CREDITO_FOTO = re.compile(
    r"^(fotos?|ilustra[çc][ãa]o|imagem|fonte|arte):\s.{0,150}$", re.IGNORECASE
)
RE_SO_NUMERO = re.compile(r"^[\W_]*\d{1,4}[\W_]*$")
RE_NOTA_URL = re.compile(r"^(https?://|www\.)\S+(\s\S+)?$|^[\w-]+(-[\w-]+){4,}$")
# crédito de foto colado no fim do parágrafo: "...protetor. Fotos: Laércio Zambolim"
RE_CREDITO_INLINE = re.compile(
    r"\s*\b(Fotos?|Ilustra[çc][ãa]o|Imagens?):\s+"
    r"(?:[A-ZÀ-Ý][\wÀ-ÿ'-]*\.?|d[aeo]s?|e)(?:\s+(?:[A-ZÀ-Ý][\wÀ-ÿ'-]*\.?|d[aeo]s?|e|,)){0,8}\.?\s*$"
)
# fórmulas e unidades que o Docling achata: "P 2 O 5", "Ca 2+", "ha -1"
ELEMENTOS = r"(?:Ca|Mg|Al|Fe|Mn|Zn|Cu|Na|Si|Mo|Cl|H|B|C|N|O|P|S|K)"
RE_FORMULA = re.compile(rf"\b(?:{ELEMENTOS}\s?\d{{0,2}}\s?){{2,}}(?![a-z])")
RE_ION = re.compile(rf"\b({ELEMENTOS})\s(\d)\s?([+-])(?=[\s,.;)]|$)")
RE_UNIDADE_NEG = re.compile(r"\b(ha|dm|kg|g|L|m|t|cm|mm|ano|planta)\s-\s?(\d)\b")
RE_UNIDADE_POT = re.compile(r"\b(dm|cm|m)\s([23])\b(?!\s?[,\d])")
RE_LIGADURA = re.compile(r"(ffi|ffl|fi|fl|ff) (?=[a-zà-ÿ])")
RE_TOKEN = re.compile(r"[A-Za-zÀ-ÿ]+(?:-[A-Za-zÀ-ÿ]+)*")
RE_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
RE_TERMINA_FRASE = re.compile(r"[.!?:;)\]”\"»]$")
RE_BIO_AUTOR = re.compile(
    r"\b(doutor|doutora|mestre|mestrando|mestranda|doutorando|doutoranda|"
    r"M\.\s?Sc|D\.\s?Sc|Ph\.\s?D|Dra?\.)(?!\w).{0,200}\b(pesquisador|pesquisadora|analista|"
    r"professor|professora|bolsista|extensionista|consultor|consultora)\b",
    re.IGNORECASE,
)
RE_BIO_PROFISSAO = re.compile(
    r"^(Engenheir|Bi[óo]log|Qu[íi]mic|Ge[óo]graf|Zootecnista|Agr[ôo]nom|Economista|"
    r"M[ée]dic|Tecn[óo]log|Graduand|Meteorologista|Gestor|Licenciad|Administrador|"
    r"Estat[íi]stic|F[íi]sic|Matem[áa]tic|Analista|Pesquisador|Professor)\w*[\w\s-]*,",
)
CONECTORES = {"de", "da", "do", "dos", "das", "e", "y", "van", "von", "del"}


def _so_nomes(t: str) -> bool:
    """'Harley Nonato de Oliveira1 Daniele Fabiana Glaeser2' (linha de autores)."""
    if len(t) > 350 or RE_TERMINA_FRASE.search(t):
        return False
    tokens = re.findall(r"[^\s,;]+", t)
    return len(tokens) >= 4 and all(
        tk in CONECTORES or re.match(r"^[A-ZÀ-Ý][\wÀ-ÿ.'-]*\d?$", tk) for tk in tokens
    )


# capa: "Circular Técnica", "202", "Londrina, PR / Maio, 2024"
RE_CAPA = re.compile(
    r"^((circular|comunicado) t[ée]cnic[oa]|documentos|boletim de pesquisa.*|"
    r"sistemas? de produ[çc][ãa]o|\d{1,4}|[\w\s]+, [A-Z]{2}\s*/?\s*\w+,? \d{4})(\s+\d{1,4})?$",
    re.IGNORECASE,
)


def _limpar_inline(t: str) -> str:
    t = unicodedata.normalize("NFC", t)
    t = re.sub(r"<br\s*/?>", " ", t)
    # ligaduras fi/fl/ff viram um glifo no PDF e o extrator deixa um espaço depois:
    # "benefi ciamento", "Agrofi t", "coff eella"
    t = RE_LIGADURA.sub(r"\1", t)
    t = re.sub(r"^\\\d{1,2}", "", t)  # "\3Fatores..." (marcador de nota escapado)
    t = t.replace("­", "").replace("ﬁ", "fi").replace("ﬂ", "fl")
    # comentários html (ex.: "<!-- Start of picture text -->...") e imagens
    t = re.sub(r"<!--.*?-->", " ", t, flags=re.DOTALL)
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", t)
    # marcadores de nota/afiliação: <sup>(1)</sup>, <sup>1</sup> colado em palavra
    t = re.sub(r"<sup>\s*\(\d{1,2}\)\s*</sup>", "", t)
    t = re.sub(r"(?<=[A-Za-zÀ-ÿ\.,;)])<sup>\s*\d{1,2}\s*</sup>", "", t)
    t = re.sub(r"\(\d\)(?=[A-ZÁÉÍÓÚ][a-zà-ÿ])", "", t)  # "(2)Engenheiro"
    # sobrescrito/subscrito -> unicode quando possível (ha⁻¹, m², CO₂)
    t = re.sub(
        r"<sup>\s*([0-9+\-−]+)\s*</sup>",
        lambda m: m.group(1).translate(SUPERSCRIPT),
        t,
    )
    t = re.sub(
        r"<sub>\s*([0-9+\-]+)\s*</sub>", lambda m: m.group(1).translate(SUBSCRIPT), t
    )
    t = re.sub(r"</?(sup|sub|u|span|b|i|em|strong)(\s[^>]*)?>", "", t)
    t = re.sub(r"~~", "", t)
    t = re.sub(r"\(\s*\)", "", t)  # parênteses que sobraram vazios
    # ênfase markdown: **x**, __x__, _x_, *x*
    t = re.sub(r"\*\*(.+?)\*\*", r"\1", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", t)
    t = re.sub(r"(?<!\w)__(.+?)__(?!\w)", r"\1", t)
    t = re.sub(r"(?<![\w/])_(?!\s)(.+?)(?<!\s)_(?![\w/])", r"\1", t)
    t = t.replace("**", "")
    t = re.sub(r"(?<![\w/])_(?=\s|$)|(?<=\s)_(?![\w])", "", t)
    t = RE_FORMULA.sub(
        lambda m: (
            re.sub(r"\s+", "", m.group(0)) + (" " if m.group(0).endswith(" ") else "")
            if re.search(r"\d", m.group(0))
            else m.group(0)
        ),
        t,
    )
    t = RE_ION.sub(r"\1\2\3", t)
    t = RE_UNIDADE_NEG.sub(
        lambda m: m.group(1) + ("-" + m.group(2)).translate(SUPERSCRIPT), t
    )
    t = RE_UNIDADE_POT.sub(lambda m: m.group(1) + m.group(2).translate(SUPERSCRIPT), t)
    t = t.replace("cmol c", "cmolc")
    for _ in range(3):  # pode haver mais de um crédito em sequência
        t = RE_CREDITO_INLINE.sub("", t)
    # espaços antes de pontuação gerados pelo extrator: "glycines , os"
    t = re.sub(r"[ \t]+([,.;:!?)\]])", r"\1", t)
    t = re.sub(r"([(\[])[ \t]+", r"\1", t)
    t = re.sub(r"[ \t]{2,}", " ", t)
    return t.strip()


# cabeçalho de página impressa do navegador (milho-sp1 é um site salvo em PDF)
RE_CABECALHO_NAVEGADOR = re.compile(
    r"^(\d{2}/\d{2}/\d{4} \d{2}:\d{2}|Cultivo do Milh?o?)(\s+-\s+|$)"
)
FORMULAS = {"P 2 O 5": "P2O5", "K 2 O": "K2O", "cmol c": "cmolc", "CaCO 3": "CaCO3"}


def _limpar_celula(c: str) -> str:
    c = _limpar_inline(c)
    for _ in range(2):
        c = RE_CABECALHO_NAVEGADOR.sub("", c)
    for errado, certo in FORMULAS.items():
        c = c.replace(errado, certo)
    # unidades achatadas pelo Docling: "ha -1" -> "ha⁻¹", "dm 3" -> "dm³"
    c = re.sub(
        r"\b(ha|dm|kg|g|L|m|t|ano|planta|cm|mm)\s+-\s?(\d)\b",
        lambda m: m.group(1) + ("-" + m.group(2)).translate(SUPERSCRIPT),
        c,
    )
    return re.sub(
        r"\b(dm|cm|m)\s+([23])\b",
        lambda m: m.group(1) + m.group(2).translate(SUPERSCRIPT),
        c,
    )


def _limpar_tabela(linhas: list[str]) -> list[str]:
    out = []
    for ln in linhas:
        if re.fullmatch(r"\|?(\s*:?-{3,}:?\s*\|)+\s*", ln.strip()):
            out.append(re.sub(r"-{3,}", "---", re.sub(r"\s+", "", ln)))
            continue
        celulas = [_limpar_celula(c) for c in ln.strip().strip("|").split("|")]
        if not any(celulas):
            continue
        out.append("| " + " | ".join(celulas) + " |")
    return out


def _blocos(texto: str) -> list[dict]:
    """Quebra o markdown de uma página em blocos (heading, tabela, parágrafo)."""
    blocos: list[dict] = []
    tabela: list[str] = []
    for bruto in re.split(r"\n\s*\n", texto):
        # notas de rodapé vêm como "> 1 texto": tira o marcador e deixa os filtros decidirem
        linhas = [
            re.sub(r"^\s*>\s*(\\?\(?\d{1,2}\)?\.?(?=\s|[A-Za-zÀ-ÿh]))?\s*", "", ln)
            if ln.lstrip().startswith(">")
            else ln
            for ln in bruto.splitlines()
            if ln.strip()
        ]
        if not linhas:
            continue
        if all(ln.lstrip().startswith("|") for ln in linhas):
            tabela.extend(linhas)
            continue
        if tabela:
            blocos.append({"tipo": "tabela", "linhas": _limpar_tabela(tabela)})
            tabela = []
        for ln in (
            linhas if any(RE_HEADING.match(ln) for ln in linhas) else [" ".join(linhas)]
        ):
            m = RE_HEADING.match(ln.strip())
            if m and not re.match(
                r"^\W*(Tabela|Figura|Quadro|Gr[áa]fico)\s*\d", m.group(2)
            ):
                txt = _limpar_inline(m.group(2))
                if txt:
                    blocos.append(
                        {"tipo": "heading", "nivel": len(m.group(1)), "texto": txt}
                    )
            else:
                txt = _limpar_inline(ln)
                if txt:
                    blocos.append({"tipo": "par", "texto": txt})
    if tabela:
        blocos.append({"tipo": "tabela", "linhas": _limpar_tabela(tabela)})
    return blocos


def _e_legenda(b: dict) -> bool:
    return b["tipo"] == "par" and bool(
        re.match(r"^(Figura|Fig\.|Tabela|Quadro|Gr[áa]fico|Foto)\s*\d", b["texto"])
        or RE_CREDITO_FOTO.match(b["texto"])
    )


def _descartavel(b: dict) -> bool:
    if b["tipo"] == "heading":
        return bool(
            RE_CAPA.match(b["texto"]) or RE_CABECALHO_NAVEGADOR.fullmatch(b["texto"])
        )
    if b["tipo"] != "par":
        return False
    t = b["texto"]
    return bool(
        RE_SO_NUMERO.match(t)
        or RE_NOTA_URL.match(t)
        or RE_CREDITO_FOTO.match(t)
        or RE_BOILERPLATE.search(t)
        or RE_CAPA.match(t)
        or t.startswith("Autores deste tópico")
        or (RE_EMAIL.search(t) and len(t) < 600)
        or (
            len(
                re.findall(
                    r"engenheir[oa]|bi[óo]log[oa]|qu[íi]mic[oa]|eng\.", t, re.IGNORECASE
                )
            )
            >= 2
            and "et al" not in t
            and len(t) < 3000
        )
        or (RE_BIO_PROFISSAO.match(t) and len(t) < 500)
        or _so_nomes(t)
        or (RE_BIO_AUTOR.search(t) and "et al" not in t and len(t) < 1500)
        or len(re.sub(r"\W", "", t)) < 3
    )


def _juntar_heading_quebrado(blocos: list[dict]) -> list[dict]:
    """'#### Nematoide de cistos' + '#### (Heterodera glycines)' -> um heading só."""
    out: list[dict] = []
    for b in blocos:
        ant = out[-1] if out else None
        if (
            b["tipo"] == "heading"
            and ant
            and ant["tipo"] == "heading"
            and ant["nivel"] == b["nivel"]
            and (
                b["texto"][:1] in "(-–"
                or b["texto"][:1].islower()
                or ant["texto"][-1:] in "-–,"
            )
        ):
            ant["texto"] = f"{ant['texto']} {b['texto']}"
            continue
        out.append(b)
    return out


def _pagina_editorial(i: int, texto: str) -> bool:
    """Capa, folha de rosto, ficha catalográfica, expediente."""
    hits = len(RE_BOILERPLATE.findall(texto))
    if hits >= 3:
        return True
    corpo = re.sub(
        r"[#*_|>\-\s]+", " ", re.sub(r"<!--.*?-->", "", texto, flags=re.DOTALL)
    )
    return i < 4 and len(corpo.strip()) < 600


def _conteudo(tabelas: list[dict]) -> int:
    return sum(len(re.sub(r"[|\s-]", "", "".join(t["linhas"]))) for t in tabelas)


def _n_colunas(tabela: dict) -> int:
    return max(len(ln.split("|")) - 2 for ln in tabela["linhas"])


def _tabela_docling(md: str) -> dict | None:
    # o Docling exporta a legenda junto; o pymupdf já trouxe ela como parágrafo
    linhas = [ln for ln in md.splitlines() if ln.lstrip().startswith("|")]
    linhas = _limpar_tabela(linhas)
    return {"tipo": "tabela", "linhas": linhas} if len(linhas) > 2 else None


def _trocar_tabelas(blocos: list[dict], docling: list[str]) -> list[dict]:
    """Substitui as tabelas do pymupdf4llm pelas do Docling na mesma página.

    Mesma quantidade: troca uma a uma, em ordem. Quantidades diferentes: todas as
    do Docling entram no lugar da primeira tabela do pymupdf e as outras saem.
    Página sem tabela no pymupdf fica como está (o Docling às vezes vê tabela em
    infográfico, e o texto já está lá).
    """
    novas = [t for t in (_tabela_docling(md) for md in docling) if t]
    pos = [i for i, b in enumerate(blocos) if b["tipo"] == "tabela"]
    if not novas or not pos:
        return blocos
    # salvaguardas: o Docling às vezes perde células, ou estoura o limite de
    # decodificação e devolve a tabela inteira numa célula só
    if any(_n_colunas(t) <= 1 for t in novas) or _conteudo(novas) < 0.7 * _conteudo(
        [blocos[i] for i in pos]
    ):
        return blocos
    if len(novas) == len(pos):
        for i, t in zip(pos, novas, strict=True):
            blocos[i] = t
        return blocos
    out = []
    for i, b in enumerate(blocos):
        if i == pos[0]:
            out.extend(novas)
        elif b["tipo"] != "tabela":
            out.append(b)
    return out


def limpar(
    paginas: list[dict], tabelas_docling: dict[str, list[str]] | None = None
) -> str:
    tabelas_docling = tabelas_docling or {}
    # achata, guardando a página de cada bloco
    blocos: list[dict] = []
    for i, p in enumerate(paginas):
        if _pagina_editorial(i, p["text"]):
            continue
        blocos_pagina = _blocos(p["text"])
        if str(p["page"]) in tabelas_docling:
            blocos_pagina = _trocar_tabelas(
                blocos_pagina, tabelas_docling[str(p["page"])]
            )
        for b in blocos_pagina:
            b["page"] = p["page"]
            blocos.append(b)

    # descarta seções inteiras (referências, autores, sumário...)
    filtrados: list[dict] = []
    pulando_nivel: int | None = None
    for b in blocos:
        if b["tipo"] == "heading":
            if RE_REFERENCIAS.match(b["texto"]) or RE_SECAO_DESCARTAR.match(b["texto"]):
                pulando_nivel = b["nivel"]
                continue
            if pulando_nivel is not None and b["nivel"] <= max(pulando_nivel, 3):
                pulando_nivel = None
            elif pulando_nivel is not None:
                continue
        if pulando_nivel is not None:
            continue
        if _descartavel(b):
            continue
        filtrados.append(b)

    # referências sem heading (lista "SOBRENOME, A. B. Título. ...") também saem
    filtrados = [
        b
        for b in filtrados
        if not (
            b["tipo"] == "par"
            and re.match(
                r"^[A-ZÀ-Ý'\-]{2,}(\s[A-ZÀ-Ý'\-]{2,})*,\s([A-ZÀ-Ý]\.\s?){1,4}",
                b["texto"],
            )
            and re.search(r"\b(19|20)\d{2}\b", b["texto"])
        )
    ]
    filtrados = _juntar_heading_quebrado(filtrados)

    # junta parágrafos quebrados por virada de página ou figura no meio
    final: list[dict] = []
    legendas_pendentes: list[dict] = []
    for b in filtrados:
        # legendas, e tabelas que caem no meio de uma frase, vão para depois do
        # parágrafo, para que as duas metades da frase possam se juntar
        tabela_no_meio = (
            b["tipo"] == "tabela"
            and final
            and final[-1]["tipo"] == "par"
            and not RE_TERMINA_FRASE.search(final[-1]["texto"])
        )
        if _e_legenda(b) or tabela_no_meio:
            legendas_pendentes.append(b)
            continue
        ant = final[-1] if final else None
        # legenda sem "Figura N" no meio de uma frase: "...se torna" / legenda / "ainda maior..."
        if (
            b["tipo"] == "par"
            and len(final) >= 2
            and ant["tipo"] == "par"
            and len(ant["texto"]) < 250
            and final[-2]["tipo"] == "par"
            and not RE_TERMINA_FRASE.search(final[-2]["texto"])
            and re.match(r"^[a-zà-ÿ]", b["texto"])
        ):
            legendas_pendentes.append(final.pop())
            ant = final[-1]
        if (
            b["tipo"] == "par"
            and ant
            and ant["tipo"] == "par"
            and not RE_TERMINA_FRASE.search(ant["texto"])
            and re.match(r"^[a-zà-ÿ0-9(,;]", b["texto"])
        ):
            ant["texto"] = f"{ant['texto']} {b['texto']}"
        else:
            final.extend(legendas_pendentes)
            legendas_pendentes = []
            final.append(b)
    final.extend(legendas_pendentes)

    # remove headings órfãos (heading seguido de heading de nível igual/maior, ou no fim)
    saida: list[dict] = []
    for i, b in enumerate(final):
        if b["tipo"] == "heading":
            prox = final[i + 1] if i + 1 < len(final) else None
            if prox is None or (
                prox["tipo"] == "heading" and prox["nivel"] <= b["nivel"]
            ):
                continue
        saida.append(b)

    # serializa com marcadores de página (úteis pra citar a fonte no RAG)
    partes: list[str] = []
    pagina_atual = None
    for b in saida:
        if b["page"] != pagina_atual:
            pagina_atual = b["page"]
            partes.append(f"<!-- page: {pagina_atual} -->")
        if b["tipo"] == "heading":
            partes.append(f"{'#' * min(b['nivel'], 6)} {b['texto']}")
        elif b["tipo"] == "tabela":
            if len(b["linhas"]) > 1:
                partes.append("\n".join(b["linhas"]))
        else:
            partes.append(b["texto"])
    return "\n\n".join(partes).strip() + "\n"


def _niveis_dos_titulos(paginas_pymupdf: list[dict]) -> dict[str, int]:
    niveis: dict[str, int] = {}
    for p in paginas_pymupdf:
        for ln in p["text"].splitlines():
            m = RE_HEADING.match(ln.strip())
            if m:
                niveis.setdefault(_limpar_inline(m.group(2)).lower(), len(m.group(1)))
    return niveis


def _paginas_docling(
    paginas_docling: list[dict], paginas_pymupdf: list[dict]
) -> list[dict]:
    """Texto na ordem do Docling, com os níveis de título do pymupdf.

    O Docling põe todo título em "##"; o pymupdf erra a ordem mas acerta a
    hierarquia (#### grupo > ##### praga > ###### subseção). Título que o pymupdf
    não viu (em geral rótulo de quadro, como "Biológico") vai para o nível mais
    fundo, para não virar irmão das seções de verdade.
    """
    niveis = _niveis_dos_titulos(paginas_pymupdf)
    pymupdf_por_pagina = {p["page"]: p["text"] for p in paginas_pymupdf}
    mais_fundo = max(niveis.values(), default=6)

    def nivel(m: re.Match) -> str:
        n = niveis.get(_limpar_inline(m.group(2)).lower(), mais_fundo)
        return f"{'#' * n} {m.group(2)}"

    return [
        {
            "page": p["page"],
            "text": _preencher_formulas(
                RE_HEADING_ML.sub(nivel, p["text"]),
                pymupdf_por_pagina.get(p["page"], ""),
            ),
        }
        for p in paginas_docling
    ]


def _preencher_formulas(texto_docling: str, texto_pymupdf: str) -> str:
    """O Docling troca equações por <!-- formula-not-decoded -->; o pymupdf tem o
    texto delas. Preenche os marcadores, em ordem, com as linhas de equação da
    mesma página no pymupdf ("NG (kg/ha)=50×teor de argila(%)")."""
    marcador = "<!-- formula-not-decoded -->"
    if marcador not in texto_docling:
        return texto_docling
    sem_espaco = re.sub(r"\s+", "", texto_docling)
    equacoes = []
    for ln in texto_pymupdf.splitlines():
        t = _limpar_inline(re.sub(r"^#+\s*", "", ln))
        if (
            re.search(r"[=×]", t)
            and len(t) < 250
            and not t.startswith("|")
            and re.sub(r"\s+", "", t) not in sem_espaco
        ):
            equacoes.append(t)
    for eq in equacoes:
        if marcador not in texto_docling:
            break
        texto_docling = texto_docling.replace(marcador, eq, 1)
    return texto_docling


def _vocabulario_hifens(textos: list[str]) -> dict[str, str]:
    """Para cada palavra sem hífen, a forma hifenizada que o acervo usa (se usar).

    O extrator junta palavras partidas no fim da linha e, quando o hífen era de
    verdade, ele some: "bicho-|mineiro" -> "bichomineiro". Como o termo costuma
    aparecer intacto em outro ponto do acervo, usamos essa forma como referência.
    """
    cont = Counter(t.lower() for s in textos for t in RE_TOKEN.findall(s))
    hifenizada: dict[str, str] = {}
    for t, n in cont.items():
        if "-" in t:
            chave = t.replace("-", "")
            if chave not in hifenizada or n > cont[hifenizada[chave]]:
                hifenizada[chave] = t
    correcoes = {}
    for t in cont:
        chave = t.replace("-", "")
        h = hifenizada.get(chave)
        if (
            h
            and h != t
            and len(chave) >= 6
            and h.count("-") > t.count("-")
            and cont[h] > cont[t]  # a forma com hífen tem que ser a dominante
        ):
            correcoes[t] = h
    return correcoes


def _restaurar_hifens(texto: str, correcoes: dict[str, str]) -> tuple[str, int]:
    n = 0

    def troca(m: re.Match) -> str:
        nonlocal n
        t = m.group(0)
        h = correcoes.get(t.lower())
        if not h:
            return t
        n += 1
        return h[0].upper() + h[1:] if t[0].isupper() else h

    return RE_TOKEN.sub(troca, texto), n


def _frontmatter(meta: dict) -> str:
    campos = ["id", "crop", "title", "series", "year", "unit", "item_url", "pdf_url"]
    linhas = [
        f"{k}: {json.dumps(meta[k], ensure_ascii=False)}" for k in campos if k in meta
    ]
    return "---\n" + "\n".join(linhas) + "\n---\n\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*", help="ids de fontes_embrapa.json (padrão: todos)")
    ap.add_argument(
        "--reextrair", action="store_true", help="ignora o cache de data/interim"
    )
    args = ap.parse_args()

    INTERIM.mkdir(exist_ok=True)
    PROCESSED.mkdir(exist_ok=True)
    fontes = json.loads((DATA / "fontes_embrapa.json").read_text())
    if args.ids:
        fontes = [f for f in fontes if f["id"] in args.ids]

    gerados: dict[str, tuple[dict, str]] = {}
    for meta in fontes:
        pdf = RAW / meta["filename"]
        if not pdf.exists():
            print(f"FALTANDO  {meta['filename']}")
            continue
        cache = INTERIM / f"{meta['id']}.json"
        if cache.exists() and not args.reextrair:
            paginas = json.loads(cache.read_text())
        else:
            paginas = extrair(pdf, cache)
        cache_tabelas = INTERIM / f"{meta['id']}.tabelas.json"
        tabelas = (
            json.loads(cache_tabelas.read_text()) if cache_tabelas.exists() else None
        )
        cache_docling = INTERIM / f"{meta['id']}.docling.json"
        if meta["id"] in DOCS_TEXTO_DOCLING and cache_docling.exists():
            paginas = _paginas_docling(json.loads(cache_docling.read_text()), paginas)
            tabelas = None  # as tabelas já vêm do Docling no próprio texto
        md = limpar(paginas, tabelas)
        gerados[meta["id"]] = (meta, md)
        bruto = sum(len(p["text"]) for p in paginas)
        if meta["id"] in DOCS_TEXTO_DOCLING and cache_docling.exists():
            modo = "docling"
        else:
            modo = "híbrido" if tabelas is not None else "pymupdf"
        print(
            f"{meta['id']:22} {len(paginas):4} pág  {bruto:8} -> {len(md):8} chars "
            f"({len(md) / max(bruto, 1):.0%})  [{modo}]",
            flush=True,
        )

    # hífens: o vocabulário vem do acervo inteiro (docs não reprocessados agora
    # entram pela versão já gravada em data/processed)
    textos = [md for _, md in gerados.values()] + [
        f.read_text().split("---\n", 2)[-1]
        for f in PROCESSED.glob("*.md")
        if f.stem not in gerados
    ]
    correcoes = _vocabulario_hifens(textos)
    total = 0
    for doc_id, (meta, md) in gerados.items():
        md, n = _restaurar_hifens(md, correcoes)
        total += n
        (PROCESSED / f"{doc_id}.md").write_text(_frontmatter(meta) + md)
    print(f"hífens restaurados: {total} ocorrências ({len(correcoes)} formas)")


if __name__ == "__main__":
    main()
