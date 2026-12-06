# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Side-by-side reference/render comparison sheets (renders/<set>/comparisons/).

Reference photos are fetched from Wikimedia Commons at build time (not stored in the repo).
Each sheet embeds a CC BY-SA 4.0 photograph and is therefore itself CC BY-SA 4.0 with the
attribution printed on the sheet.
Usage: python scripts/make_comparisons.py [--set charger|venture] [--photos DIR]   (DIR holds <n>.jpg downloads)
"""
import argparse
import json
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parents[1]
#: set -> (photos.json, [(photo number, render png relative to renders/)], output dir, status label)
SETS = {
    "charger": ("references/scv-42/photos.json",
                [("36", "charger/cmp_036"), ("52", "charger/cmp_052"), ("50", "charger/cmp_050")],
                "renders/charger/comparisons", "AWAITING VISUAL REVIEW"),
    "venture": ("references/venture/photos.json",
                [("8", "venture-coach/cmp_008"), ("76", "venture-cab-car/cmp_076")],
                "renders/venture-comparisons", "AWAITING VISUAL REVIEW"),
}


def font(sz):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf"):
        if Path(p).exists():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--photos", default=None)
    ap.add_argument("--set", default="charger", choices=list(SETS))
    a = ap.parse_args()
    ref_file, pairs, out_dir, status = SETS[a.set]
    refs = {p["id"].split("-")[1]: p for p in json.loads((REPO / ref_file).read_text())["photos"]}
    out = REPO / out_dir
    out.mkdir(parents=True, exist_ok=True)
    for n, shot in pairs:
        ref = refs[n]
        if a.photos and (Path(a.photos) / f"{int(n):03d}.jpg").exists():
            img = Image.open(Path(a.photos) / f"{int(n):03d}.jpg")
        else:
            raise SystemExit("download the photos first (see references/scv-42/photos.json)")
        if not (REPO / "renders" / f"{shot}.png").exists():
            print("skip (render missing):", shot)
            continue
        ren = Image.open(REPO / "renders" / f"{shot}.png").convert("RGB")
        img = img.convert("RGB")
        w = 1000
        img = img.resize((w, int(w * img.height / img.width)))
        ren = ren.resize((w, int(w * ren.height / ren.width)))
        h = max(img.height, ren.height)
        sheet = Image.new("RGB", (2 * w + 30, h + 110), (245, 245, 245))
        sheet.paste(img, (10, 50)); sheet.paste(ren, (w + 20, 50))
        d = ImageDraw.Draw(sheet)
        d.text((10, 12), f"Reference photograph ({ref['view']})", fill=(20, 20, 20), font=font(22))
        d.text((w + 20, 12), f"RailwayAssets render (generator v0.1, unbranded) — {status}", fill=(20, 20, 20), font=font(22))
        d.text((10, h + 60), f"Photo: {ref['author']}, {ref['licence']}, via Wikimedia Commons — {ref['page']}", fill=(60, 60, 60), font=font(15))
        d.text((10, h + 82), "Operator branding in the photograph is not reproduced in the model. This sheet is licensed "
               f"{ref['licence']} (derivative of the photograph).", fill=(60, 60, 60), font=font(15))
        name = f"compare_{shot.split('/')[-1][4:]}.png"
        sheet.save(out / name)
        print("wrote", out / name)


if __name__ == "__main__":
    main()
