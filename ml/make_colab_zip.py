"""Gera data/colab_bracol/ com as fotos reduzidas em zips pequenos, para subir ao Colab.

São várias partes porque a extensão do Colab derruba o VS Code com arquivos grandes.
As fotos saem em 1024x512, e o train.py reduz se for treinar com menos que isso.

Uso (a partir de backend/): uv run --group ml python ../ml/make_colab_zip.py
"""

import csv
import io
import zipfile
from concurrent.futures import ThreadPoolExecutor

from PIL import Image
from train import CLASSES, REPO, ROOT, SPLITS_CSV, load_image

OUT = REPO / "data/colab_bracol"
PARTS = 20
WIDTH = 1024


def encode(name: str) -> tuple[str, bytes]:
    buffer = io.BytesIO()
    image = Image.fromarray(load_image(ROOT / name, WIDTH))
    image.save(buffer, "JPEG", quality=92)
    return name, buffer.getvalue()


def main() -> None:
    with SPLITS_CSV.open() as f:
        names = [row["image"] for row in csv.DictReader(f)]
    with ThreadPoolExecutor() as pool:
        photos = list(pool.map(encode, names))

    # Os zips guardam os caminhos a partir de data/, como no repo
    prefix = ROOT.relative_to(REPO / "data")
    OUT.mkdir(exist_ok=True)
    for part in range(PARTS):
        path = OUT / f"bracol_{part + 1}.zip"
        with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as z:
            for name, data in photos[part::PARTS]:
                z.writestr((prefix / name).as_posix(), data)
        print(f"{path.relative_to(REPO)}: {path.stat().st_size / 1e6:.1f} MB")
    with (OUT / "boxes.csv").open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["image", "class", "x", "y", "w", "h"])
        for name in names:
            photo = ROOT / name
            txt = photo.parent.parent / "labels" / f"{photo.stem}.txt"
            for line in txt.read_text().splitlines():
                if line.strip():
                    c, *box = line.split()
                    writer.writerow([name, CLASSES[int(c)], *box[:4]])
    print(f"{len(photos)} fotos")


if __name__ == "__main__":
    main()
