"""Gera ml/splits.csv: split train/valid/test estratificado por doença (multi-label).

Junta as imagens dos três splits originais do BRACOL e redistribui. Folha sem
nenhuma anotação é saudável (todas as doenças = 0).

Uso: python ml/make_split.py
"""

import csv
import random
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ROOT = REPO / "data/BRACOL_REVIEWED_ANNOTATIONS/BRACOL_REVIEWED"
OUT = REPO / "ml/splits.csv"

CLASSES = ["cercospora", "miner", "phoma", "rust"]  # ordem do data.yaml
RATIOS = {"train": 0.70, "valid": 0.15, "test": 0.15}
SEED = 42


def load_labels() -> dict[str, frozenset[str]]:
    """Caminho da imagem (relativo a ROOT) -> doenças presentes nela."""
    samples = {}
    for img in sorted(ROOT.glob("*/images/*.jpg")):
        txt = img.parent.parent / "labels" / f"{img.stem}.txt"
        lines = [line for line in txt.read_text().splitlines() if line.strip()]
        samples[img.relative_to(ROOT).as_posix()] = frozenset(
            CLASSES[int(line.split()[0])] for line in lines
        )
    return samples


def stratify(samples: dict[str, frozenset[str]]) -> dict[str, str]:
    """Estratificação iterativa (Sechidis et al., 2011).

    Distribui primeiro o grupo mais raro, mandando cada imagem para o split que
    mais precisa dele. Os grupos são cada doença e cada combinação exata de
    doenças; sem as combinações, as folhas com várias doenças se concentram no
    train e o tamanho dos splits sai da proporção.
    """
    rng = random.Random(SEED)
    tags = {
        img: labels | {"combo:" + "+".join(sorted(labels))}
        for img, labels in samples.items()
    }
    remaining = list(tags)
    rng.shuffle(remaining)

    totals = Counter(tag for labels in tags.values() for tag in labels)
    need = {
        s: {tag: n * ratio for tag, n in totals.items()} for s, ratio in RATIOS.items()
    }
    room = {s: len(tags) * ratio for s, ratio in RATIOS.items()}

    assigned = {}
    while remaining:
        counts = Counter(tag for img in remaining for tag in tags[img])
        rarest = min(counts, key=lambda tag: (counts[tag], tag))
        batch = [img for img in remaining if rarest in tags[img]]
        for img in batch:
            split = max(RATIOS, key=lambda s: (need[s][rarest], room[s], rng.random()))
            assigned[img] = split
            room[split] -= 1
            for tag in tags[img]:
                need[split][tag] -= 1
        remaining = [img for img in remaining if img not in assigned]
    return assigned


def main() -> None:
    samples = load_labels()
    if not samples:
        raise SystemExit(f"Nenhuma imagem encontrada em {ROOT}")
    assigned = stratify(samples)

    with OUT.open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["image", *CLASSES, "split"])
        for img, labels in samples.items():
            writer.writerow([img, *(int(c in labels) for c in CLASSES), assigned[img]])

    print(f"{'':12}" + "".join(f"{s:>14}" for s in RATIOS) + f"{'total':>8}")
    for name in [*CLASSES, "saudavel", "TOTAL"]:
        hits = Counter(
            assigned[img]
            for img, labels in samples.items()
            if name == "TOTAL" or name in labels or (name == "saudavel" and not labels)
        )
        total = hits.total()
        print(
            f"{name:12}"
            + "".join(f"{hits[s]:6} ({hits[s] / total:5.1%})" for s in RATIOS)
            + f"{total:8}"
        )
    print(f"\nSalvo em {OUT.relative_to(REPO)}")


if __name__ == "__main__":
    main()
