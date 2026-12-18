"""Compara, por documento, as duas extrações e recomenda qual usar.

  pymupdf: texto do pymupdf4llm + tabelas do Docling (modo híbrido)
  docling: texto inteiro do Docling (ordem de leitura melhor em layout de revista)

Métricas (todas calculadas sobre o markdown já limpo):
  quebras  frases quebradas por 100 parágrafos: parágrafo que termina sem
           pontuação, ou que começa com minúscula sem nada para continuar
  repet    subtítulo repetido sob o mesmo pai ("Panorama futuro" 2x na mesma praga)
  afin     seção (nível 5, ex.: uma praga) cujo texto cita mais outra irmã do que
           a si mesma: sinal de texto de uma praga sob o título de outra
  tab      tabelas com cabeçalho picado ("Resis | tência a nemat | oides")
  palavras volume de texto: perder >5% ou ganhar >10% indica conteúdo perdido ou
           ruído novo (ex.: caixa de afiliação espalhada pelo texto)

Regra: usa o Docling se o volume ficar entre 95% e 110% e a pontuação
(quebras + 5·(repet+afin) + 2·tab) cair pelo menos 1 ponto.

Uso (a partir de backend/), depois de extrair_tabelas_docling.py --texto:
  uv run python scripts/avaliar_extracao.py [ids...]
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter

import preparar_documentos as P

FIM = re.compile(r"[.!?:;)\]”\"»]$")


def _blocos(md: str) -> list[str]:
    corpo = md.split("---\n", 2)[-1]
    return [b for b in corpo.split("\n\n") if b.strip() and not b.startswith("<!--")]


def quebras(md: str) -> float:
    blocos = _blocos(md)
    pars = ruins = 0
    for i, b in enumerate(blocos):
        if b.startswith(("#", "|")):
            continue
        pars += 1
        lista = b.startswith(("-", "•", "–")) or re.match(r"^[a-z]\)", b)
        if len(b) > 60 and not FIM.search(b) and not lista:
            ruins += 1
        ant = blocos[i - 1] if i else ""
        if (
            re.match(r"^[a-zà-ÿ]{3,}", b)
            and not lista
            and (ant.startswith(("#", "|")) or FIM.search(ant))
        ):
            ruins += 1
    return round(ruins / max(pars, 1) * 100, 1)


def _caminhos(md: str):
    """Gera (caminho de títulos, texto) para cada trecho entre títulos."""
    pilha: list[tuple[int, str]] = []
    corpo: list[str] = []
    for b in _blocos(md):
        m = re.match(r"^(#+) (.*)", b)
        if m:
            if corpo:
                yield list(pilha), " ".join(corpo)
                corpo = []
            n = len(m.group(1))
            pilha = [(lv, t) for lv, t in pilha if lv < n] + [(n, m.group(2))]
        else:
            corpo.append(b)
    if corpo:
        yield list(pilha), " ".join(corpo)


def repetidos(md: str) -> int:
    vistos: Counter = Counter()
    pilha: list[tuple[int, str]] = []
    for b in _blocos(md):
        m = re.match(r"^(#+) (.*)", b)
        if not m:
            continue
        n = len(m.group(1))
        pilha = [(lv, t) for lv, t in pilha if lv < n]
        vistos[(tuple(pilha), m.group(2).lower())] += 1
        pilha.append((n, m.group(2)))
    return sum(v - 1 for v in vistos.values() if v > 1)


def _raiz(nome: str) -> str:
    w = re.split(r"[\s-]", nome.lower())[0]
    return w.removesuffix("s")


def afinidade(md: str, nivel: int = 5) -> int:
    trechos = list(_caminhos(md))
    nomes = {t for p, _ in trechos for lv, t in p if lv == nivel}
    erradas = 0
    for p, txt in trechos:
        dono = [t for lv, t in p if lv == nivel]
        if not dono or len(txt) < 200:
            continue
        low = txt.lower()
        proprio = low.count(_raiz(dono[0]))
        outros = [
            low.count(_raiz(n))
            for n in nomes
            if _raiz(n) != _raiz(dono[0]) and len(_raiz(n)) > 3
        ]
        if outros and max(outros) > proprio and max(outros) >= 2:
            erradas += 1
    return erradas


def tabelas_ruins(md: str) -> int:
    ruins = 0
    for b in _blocos(md):
        if not b.startswith("|"):
            continue
        cel = [c.strip() for r in b.split("\n") for c in r.strip("|").split("|")]
        ruins += sum(1 for c in cel if re.fullmatch(r"[a-zà-ÿ]{1,4}", c)) > 2
    return ruins


def metricas(md: str) -> dict:
    return {
        "quebras": quebras(md),
        "repet": repetidos(md),
        "afin": afinidade(md),
        "tab": tabelas_ruins(md),
        "palavras": len(re.findall(r"\w+", md)),
    }


def pontos(m: dict) -> float:
    return m["quebras"] + 5 * (m["repet"] + m["afin"]) + 2 * m["tab"]


def main() -> None:
    fontes = json.loads((P.DATA / "fontes_embrapa.json").read_text())
    ids = sys.argv[1:]
    usar_docling = []
    for meta in fontes:
        i = meta["id"]
        cache_dl = P.INTERIM / f"{i}.docling.json"
        if (ids and i not in ids) or not cache_dl.exists():
            continue
        pag = json.loads((P.INTERIM / f"{i}.json").read_text())
        cache_tab = P.INTERIM / f"{i}.tabelas.json"
        tab = json.loads(cache_tab.read_text()) if cache_tab.exists() else None
        py = metricas(P.limpar(pag, tab))
        dl = metricas(
            P.limpar(P._paginas_docling(json.loads(cache_dl.read_text()), pag))
        )
        volume = dl["palavras"] / max(py["palavras"], 1)
        escolha = (
            "docling"
            if 0.95 <= volume <= 1.10 and pontos(dl) <= pontos(py) - 1
            else "pymupdf"
        )
        if escolha == "docling":
            usar_docling.append(i)
        print(
            f"{i:22} pymupdf {pontos(py):5.1f} | docling {pontos(dl):5.1f} "
            f"| volume {volume:4.0%} -> {escolha:7}  "
            f"(py {py['quebras']}/{py['repet']}/{py['afin']}/{py['tab']}  "
            f"dl {dl['quebras']}/{dl['repet']}/{dl['afin']}/{dl['tab']})"
        )
    print("\nDOCS_TEXTO_DOCLING =", json.dumps(sorted(usar_docling), indent=4))


if __name__ == "__main__":
    main()
