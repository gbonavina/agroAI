"""Treina uma ResNet18 multi-label para doenças em folhas de café (BRACOL).

São 4 saídas independentes (cercospora, miner, phoma, rust). Se nenhuma passa do
limiar, a folha é considerada saudável. Lê o split de ml/splits.csv
(gerado por ml/make_split.py).

Uso (a partir de backend/):
    uv run --group ml python ../ml/train.py              # treina e avalia no valid
    uv run --group ml python ../ml/train.py --eval-test  # avalia no test, com matriz de confusão
"""

import argparse
import csv
import random
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import albumentations as A
import cv2
import numpy as np
import torch
from albumentations.pytorch import ToTensorV2
from PIL import Image
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)
from torch import nn
from torch.utils.data import DataLoader, Dataset
from torchvision.models import ResNet18_Weights, resnet18

REPO = Path(__file__).resolve().parents[1]
ROOT = REPO / "data/BRACOL_REVIEWED_ANNOTATIONS/BRACOL_REVIEWED"
SPLITS_CSV = REPO / "ml/splits.csv"
CHECKPOINT = REPO / "ml/checkpoints/resnet18.pt"

CLASSES = ["cercospora", "miner", "phoma", "rust"]
WIDTH = 512  # largura padrão; a altura é sempre a metade, como nas fotos
MEAN, STD = [0.485, 0.456, 0.406], [0.229, 0.224, 0.225]  # ImageNet
SEED = 42


def load_image(path: Path, width: int) -> np.ndarray:
    size = (width, width // 2)
    with Image.open(path) as im:
        im.draft("RGB", size)  # decodifica o JPEG já reduzido: bem mais rápido
        im = im.convert("RGB").resize(size, Image.Resampling.BILINEAR)
        return np.array(im)  # altura x largura x RGB, uint8


def build_transform(augment: bool) -> A.Compose:
    """Augmentation só no train; valid e test recebem apenas a normalização.

    Ficaram de fora de propósito:
    - recortes e CoarseDropout: podem apagar a única lesão da folha e o label viraria errado
    - mudanças de matiz: a cor da lesão ajuda a distinguir as doenças
    """
    steps = []
    if augment:
        steps = [
            A.HorizontalFlip(p=0.5),
            A.VerticalFlip(p=0.5),
            A.Affine(
                rotate=(-15, 15),
                translate_percent=(-0.05, 0.05),
                scale=(0.9, 1.1),
                border_mode=cv2.BORDER_CONSTANT,
                fill=200,  # cinza claro, parecido com o fundo das fotos
                p=0.8,
            ),
            A.RandomBrightnessContrast(
                brightness_limit=0.25, contrast_limit=0.2, p=0.7
            ),
            A.HueSaturationValue(
                hue_shift_limit=0, sat_shift_limit=20, val_shift_limit=0, p=0.3
            ),
            A.OneOf(
                [
                    A.GaussianBlur(blur_limit=(3, 3)),
                    A.GaussNoise(std_range=(0.01, 0.04)),
                ],
                p=0.2,
            ),
        ]
    return A.Compose([*steps, A.Normalize(MEAN, STD), ToTensorV2()])


class LeafDataset(Dataset):
    """Guarda as imagens já reduzidas na RAM (~0,4 MB cada em 512x256, ~1,6 MB em 1024x512)."""

    def __init__(
        self, split: str, width: int, augment: bool = False, limit: int | None = None
    ):
        with SPLITS_CSV.open() as f:
            rows = [r for r in csv.DictReader(f) if r["split"] == split]
        if limit:
            rows = random.Random(SEED).sample(rows, min(limit, len(rows)))
        self.labels = torch.tensor([[float(r[c]) for c in CLASSES] for r in rows])
        with ThreadPoolExecutor() as pool:
            self.images = list(
                pool.map(lambda r: load_image(ROOT / r["image"], width), rows)
            )

        self.transform = build_transform(augment)

    def __len__(self) -> int:
        return len(self.images)

    def __getitem__(self, i: int) -> tuple[torch.Tensor, torch.Tensor]:
        return self.transform(image=self.images[i])["image"], self.labels[i]


def seed_worker(_: int) -> None:
    """Seed própria por worker: sem isso todos repetem as mesmas transformações.

    O albumentations usa um gerador aleatório próprio, copiado igual para cada worker.
    """
    torch.utils.data.get_worker_info().dataset.transform.set_random_seed(
        torch.initial_seed() % 2**32
    )


def build_model(pretrained: bool = True) -> nn.Module:
    model = resnet18(weights=ResNet18_Weights.DEFAULT if pretrained else None)
    model.fc = nn.Sequential(
        nn.Dropout(0.3), nn.Linear(model.fc.in_features, len(CLASSES))
    )
    return model


@torch.inference_mode()
def predict(
    model: nn.Module, loader: DataLoader, device: str
) -> tuple[np.ndarray, np.ndarray]:
    """Retorna (labels reais, probabilidades), ambos [n_imagens, n_classes]."""
    model.eval()
    labels, probs = [], []
    for x, y in loader:
        with torch.autocast(device, dtype=torch.float16, enabled=device == "cuda"):
            logits = model(x.to(device))
        probs.append(logits.float().sigmoid().cpu())
        labels.append(y)
    return torch.cat(labels).numpy(), torch.cat(probs).numpy()


def best_thresholds(y: np.ndarray, p: np.ndarray) -> list[float]:
    """Limiar de cada classe que maximiza o F1 dela."""
    grid = np.arange(0.05, 0.96, 0.05)
    return [
        round(
            float(
                max(
                    grid, key=lambda t: f1_score(y[:, c], p[:, c] >= t, zero_division=0)
                )
            ),
            2,
        )
        for c in range(len(CLASSES))
    ]


def report(y: np.ndarray, p: np.ndarray, thresholds: list[float]) -> None:
    pred = p >= np.array(thresholds)
    prec, rec, f1, n = precision_recall_fscore_support(
        y, pred, average=None, zero_division=0
    )
    print(f"{'':12}{'limiar':>8}{'precisão':>10}{'recall':>8}{'F1':>7}{'imagens':>9}")
    for c, name in enumerate(CLASSES):
        print(
            f"{name:12}{thresholds[c]:8.2f}{prec[c]:10.2f}{rec[c]:8.2f}{f1[c]:7.2f}{n[c]:9}"
        )
    print(f"{'F1 macro':12}{'':26}{f1.mean():7.2f}")

    # Saudável não é uma saída do modelo: é a ausência de todas as doenças
    healthy = precision_recall_fscore_support(
        ~y.any(axis=1), ~pred.any(axis=1), average="binary", zero_division=0
    )
    print(
        f"{'saudavel':12}{'':8}{healthy[0]:10.2f}{healthy[1]:8.2f}{healthy[2]:7.2f}{(~y.any(axis=1)).sum():9}"
    )


def plot_confusion(
    y: np.ndarray, p: np.ndarray, thresholds: list[float], title: str, out: Path
) -> None:
    """Salva as matrizes de confusão em PNG.

    Em cima, uma matriz sim/não por doença, com todas as folhas. Embaixo, qual classe
    foi confundida com qual, só com folhas saudáveis ou de uma doença: com várias
    doenças na mesma folha não existe uma única resposta certa.
    """
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    y = y.astype(bool)
    above = p >= np.array(thresholds)
    healthy = len(CLASSES)
    names = [*CLASSES, "saudavel"]

    def draw(ax, matrix, xlabels, ylabels):
        share = matrix / matrix.sum(axis=1, keepdims=True).clip(min=1)
        ax.imshow(share, cmap="Blues", vmin=0, vmax=1)
        for (i, j), n in np.ndenumerate(matrix):
            color = "white" if share[i, j] > 0.5 else "black"
            ax.text(
                j, i, f"{n}\n{share[i, j]:.0%}", ha="center", va="center", color=color
            )
        ax.set_xticks(range(len(xlabels)), xlabels)
        ax.set_yticks(range(len(ylabels)), ylabels)
        ax.set_xlabel("previsto")
        ax.set_ylabel("real")

    fig = plt.figure(figsize=(13, 10), layout="constrained")
    top, bottom = fig.subfigures(2, 1, height_ratios=[1, 2])
    for c, ax in enumerate(top.subplots(1, len(CLASSES))):
        draw(
            ax,
            confusion_matrix(y[:, c], above[:, c], labels=[False, True]),
            ["não", "sim"],
            ["não", "sim"],
        )
        ax.set_title(CLASSES[c])

    single = y.sum(axis=1) <= 1
    true = np.where(y.any(axis=1), y.argmax(axis=1), healthy)[single]
    # Entre as doenças que passaram do limiar, fica a de maior probabilidade
    pred = np.where(above.any(axis=1), np.where(above, p, -1).argmax(axis=1), healthy)[
        single
    ]
    matrix = confusion_matrix(true, pred, labels=range(len(names)))
    ax = bottom.subplots()
    draw(ax, matrix, names, names)
    ax.set_title(
        f"Qual foi confundida com qual ({single.sum()} folhas saudáveis ou com uma só doença)"
    )
    fig.suptitle(title)
    fig.savefig(out, dpi=120)
    plt.close(fig)

    print(
        f"\nReal (linhas) x previsto (colunas), {single.sum()} folhas saudáveis ou com uma só doença:"
    )
    print(f"{'':12}" + "".join(f"{n:>12}" for n in names))
    for name, row in zip(names, matrix, strict=True):
        print(f"{name:12}" + "".join(f"{n:12}" for n in row))
    print(f"\nMatrizes salvas em {out}")


def train(args: argparse.Namespace, device: str) -> None:
    print("Carregando imagens...")
    train_ds = LeafDataset("train", args.width, augment=True, limit=args.limit)
    valid_ds = LeafDataset("valid", args.width, limit=args.limit)
    train_dl = DataLoader(
        train_ds,
        args.batch_size,
        shuffle=True,
        drop_last=True,
        num_workers=args.workers,
        worker_init_fn=seed_worker,
        persistent_workers=args.workers > 0,
    )
    valid_dl = DataLoader(valid_ds, args.batch_size)

    positives = train_ds.labels.sum(0).clamp(min=1)
    pos_weight = (len(train_ds) - positives) / positives
    print(
        f"{len(train_ds)} train, {len(valid_ds)} valid, pos_weight {[round(w, 1) for w in pos_weight.tolist()]}"
    )

    model = build_model().to(device)
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=pos_weight.to(device))
    head = list(model.fc.parameters())
    backbone = [p for name, p in model.named_parameters() if not name.startswith("fc.")]
    # A cabeça começa do zero e aprende mais rápido; o backbone só recebe um ajuste fino
    max_lrs = [args.lr / 10, args.lr]
    optimizer = torch.optim.AdamW(
        [{"params": backbone}, {"params": head}], lr=args.lr, weight_decay=1e-2
    )
    scheduler = torch.optim.lr_scheduler.OneCycleLR(
        optimizer, max_lr=max_lrs, epochs=args.epochs, steps_per_epoch=len(train_dl)
    )

    # Precisão mista: gasta menos memória da GPU, importante em resoluções maiores
    use_amp = device == "cuda"
    scaler = torch.amp.GradScaler(device, enabled=use_amp)

    args.checkpoint.parent.mkdir(parents=True, exist_ok=True)
    best_map, best_epoch = -1.0, 0
    for epoch in range(1, args.epochs + 1):
        start, total = time.time(), 0.0
        model.train()
        for x, y in train_dl:
            with torch.autocast(device, dtype=torch.float16, enabled=use_amp):
                loss = loss_fn(model(x.to(device)), y.to(device))
            optimizer.zero_grad()
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
            scheduler.step()
            total += loss.item()

        # mAP não depende do limiar, então é mais estável que F1 para escolher a época
        y, p = predict(model, valid_dl, device)
        ap = [
            average_precision_score(y[:, c], p[:, c]) if y[:, c].any() else 0.0
            for c in range(len(CLASSES))
        ]
        mean_ap = float(np.mean(ap))
        best = mean_ap > best_map
        if best:
            best_map, best_epoch = mean_ap, epoch
            torch.save(
                {
                    "state_dict": model.state_dict(),
                    "classes": CLASSES,
                    "thresholds": best_thresholds(y, p),
                    "size": (args.width // 2, args.width),  # altura, largura
                    "mean": MEAN,
                    "std": STD,
                    "epoch": epoch,
                },
                args.checkpoint,
            )
        per_class = " ".join(
            f"{name}={v:.2f}" for name, v in zip(CLASSES, ap, strict=True)
        )
        print(
            f"época {epoch:2}/{args.epochs}  loss {total / len(train_dl):.3f}  valid mAP {mean_ap:.3f}"
            f"  ({per_class})  {time.time() - start:.0f}s{'  *' if best else ''}",
            flush=True,
        )
        if args.patience and epoch - best_epoch >= args.patience:
            print(f"Sem melhora há {args.patience} épocas, parando.")
            break

    print(f"\nMelhor época: {best_epoch}, salva em {args.checkpoint}")
    evaluate(args, "valid", device)


def evaluate(args: argparse.Namespace, split: str, device: str) -> None:
    checkpoint = torch.load(args.checkpoint, map_location=device)
    model = build_model(pretrained=False).to(device)
    model.load_state_dict(checkpoint["state_dict"])
    y, p = predict(
        model,
        DataLoader(
            LeafDataset(split, checkpoint["size"][1], limit=args.limit), args.batch_size
        ),
        device,
    )
    print(f"\nResultado no {split}:")
    report(y, p, checkpoint["thresholds"])
    if split == "test":
        out = args.checkpoint.with_name(f"{args.checkpoint.stem}_confusao_test.png")
        plot_confusion(
            y, p, checkpoint["thresholds"], f"{args.checkpoint.stem} no test", out
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument(
        "--lr", type=float, default=1e-3, help="lr da cabeça; o backbone usa lr/10"
    )
    parser.add_argument(
        "--patience",
        type=int,
        help="para após N épocas sem melhora (padrão: roda todas)",
    )
    parser.add_argument(
        "--width",
        type=int,
        default=WIDTH,
        help="largura da imagem; a altura é a metade",
    )
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument(
        "--limit", type=int, help="usa só N imagens por split, para testar o código"
    )
    parser.add_argument("--checkpoint", type=Path, default=CHECKPOINT)
    parser.add_argument(
        "--eval-test", action="store_true", help="só avalia o modelo salvo no test"
    )
    args = parser.parse_args()

    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"

    if args.eval_test:
        evaluate(args, "test", device)
    else:
        train(args, device)


if __name__ == "__main__":
    main()
