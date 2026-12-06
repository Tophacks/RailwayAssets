# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Side-by-side reference/render comparison sheets (renders/charger/comparisons/).

Reference photos are fetched from Wikimedia Commons at build time (not stored in the repo).
Each sheet embeds a CC BY-SA 4.0 photograph and is therefore itself CC BY-SA 4.0 with the
attribution printed on the sheet.
Usage: python scripts/make_comparisons.py [--photos DIR]   (DIR holds <n>.jpg downloads)
"""
import argparse
import json
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parents[1]
PAIRS = [("36", "cmp_036"), ("52", "cmp_052"), ("50", "cmp_050")]


def font(sz):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf"):
        if Path(p).exists():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--photos", default=None)
    a = ap.parse_args()
    refs = {p["id"].split("-")[1]: p for p in json.loads((REPO / "references/scv-42/photos.json").read_text())["photos"]}
    out = REPO / "renders/charger/comparisons"
    out.mkdir(parents=True, exist_ok=True)
    for n, shot in PAIRS:
        ref = refs[n]
        if a.photos and (Path(a.photos) / f"{int(n):03d}.jpg").exists():
            img = Image.open(Path(a.photos) / f"{int(n):03d}.jpg")
        else:
            raise SystemExit("download the photos first (see references/scv-42/photos.json)")
        ren = Image.open(REPO / f"renders/charger/{shot}.png").convert("RGB")
        img = img.convert("RGB")
        w = 1000
        img = img.resize((w, int(w * img.height / img.width)))
        ren = ren.resize((w, int(w * ren.height / ren.width)))
        h = max(img.height, ren.height)
        sheet = Image.new("RGB", (2 * w + 30, h + 110), (245, 245, 245))
        sheet.paste(img, (10, 50)); sheet.paste(ren, (w + 20, 50))
        d = ImageDraw.Draw(sheet)
        d.text((10, 12), f"Reference photograph ({ref['view']})", fill=(20, 20, 20), font=font(22))
        d.text((w + 20, 12), "RailwayAssets render (generator v0.1, unbranded) — AWAITING VISUAL REVIEW", fill=(20, 20, 20), font=font(22))
        d.text((10, h + 60), f"Photo: {ref['author']}, {ref['licence']}, via Wikimedia Commons — {ref['page']}", fill=(60, 60, 60), font=font(15))
        d.text((10, h + 82), "Operator branding in the photograph is not reproduced in the model. This sheet is licensed "
               f"{ref['licence']} (derivative of the photograph).", fill=(60, 60, 60), font=font(15))
        sheet.save(out / f"compare_{shot[4:]}.png")
        print("wrote", out / f"compare_{shot[4:]}.png")


if __name__ == "__main__":
    main()
