# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Side-by-side reference/render comparison sheets for the GO Transit assets (renders/go-comparisons/).

Reference photographs are not stored in the repository. Pass --photos DIR holding <NNN>.jpg (the number of
the photo id in references/go-transit/photos.json, e.g. commons-go-009 -> 009.jpg), or use --download to fetch
the 1280 px thumbnails from upload.wikimedia.org into DIR (throttled; Wikimedia answers HTTP 429 when asked
too fast). Each sheet embeds a CC BY-SA 4.0 photograph and is therefore itself CC BY-SA 4.0 with the
attribution printed on the sheet.

Usage: python scripts/render_go_comparisons.py [--set mp40] --photos DIR [--download]
"""
import argparse
import hashlib
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parents[1]
#: set -> [(photo number, render png relative to renders/)], output dir
SETS = {
    "mp40": ([("009", "go-mp40ph-3c/cmp_a"), ("006", "go-mp40ph-3c/cmp_b"), ("010", "go-mp40ph-3c/cmp_c")],
             "renders/go-comparisons"),
    "bilevel": ([("bl1", "go-bilevel-coach/cmp_a")], "renders/go-comparisons"),
    "bilevel_cab": ([("bl3", "go-bilevel-cab-car/cmp_a")], "renders/go-comparisons"),
}


def font(sz):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf"):
        if Path(p).exists():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def thumb_url(file_title: str, width: int = 1280) -> str:
    name = file_title.removeprefix("File:").replace(" ", "_")
    h = hashlib.md5(name.encode()).hexdigest()
    q = urllib.parse.quote(name)
    return f"https://upload.wikimedia.org/wikipedia/commons/thumb/{h[0]}/{h[:2]}/{q}/{width}px-{q}"


def download(url: str, dest: Path, tries: int = 8):
    req = urllib.request.Request(url, headers={"User-Agent": "RailwayAssets/0.1 (https://github.com/Tophacks/railwayassets; open-source asset project)"})
    for k in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                dest.write_bytes(r.read())
            time.sleep(4)
            return
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            time.sleep(20 + 15 * k)
    raise SystemExit(f"could not download {url}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--photos", required=True)
    ap.add_argument("--set", default="mp40", choices=list(SETS))
    ap.add_argument("--download", action="store_true")
    a = ap.parse_args()
    pairs, out_dir = SETS[a.set]
    refs = {p["id"].split("-")[-1]: p for p in json.loads((REPO / "references/go-transit/photos.json").read_text())["photos"]}
    out = REPO / out_dir
    out.mkdir(parents=True, exist_ok=True)
    pdir = Path(a.photos)
    pdir.mkdir(parents=True, exist_ok=True)
    for n, shot in pairs:
        ref = refs[n]
        src = pdir / f"{n}.jpg"
        if not src.exists():
            if not a.download:
                raise SystemExit(f"missing {src}; rerun with --download or place the photo there")
            download(thumb_url(ref["file"]), src)
        if not (REPO / "renders" / f"{shot}.png").exists():
            print("skip (render missing):", shot)
            continue
        img = Image.open(src).convert("RGB")
        if a.set == "bilevel_cab":                      # distant photograph: crop to the cab car
            img = img.crop((560, 540, 1400, 840))
        ren = Image.open(REPO / "renders" / f"{shot}.png").convert("RGB")
        w = 1000
        img = img.resize((w, int(w * img.height / img.width)))
        ren = ren.resize((w, int(w * ren.height / ren.width)))
        h = max(img.height, ren.height)
        sheet = Image.new("RGB", (2 * w + 30, h + 110), (245, 245, 245))
        sheet.paste(img, (10, 50)); sheet.paste(ren, (w + 20, 50))
        d = ImageDraw.Draw(sheet)
        d.text((10, 12), f"Reference photograph ({ref['view']})", fill=(20, 20, 20), font=font(22))
        d.text((w + 20, 12), "RailwayAssets render (generator v0.1, unbranded) - AWAITING VISUAL REVIEW", fill=(20, 20, 20), font=font(22))
        d.text((10, h + 60), f"Photo: {ref['author']}, {ref['licence']}, via Wikimedia Commons - {ref['page']}", fill=(60, 60, 60), font=font(15))
        d.text((10, h + 82), "Operator branding in the photograph is not reproduced in the model. This sheet is licensed "
               f"{ref['licence']} (derivative of the photograph).", fill=(60, 60, 60), font=font(15))
        name = f"compare_{a.set}_{shot.split('/')[-1][4:]}.png"
        sheet.save(out / name)
        print("wrote", out / name)


if __name__ == "__main__":
    main()
