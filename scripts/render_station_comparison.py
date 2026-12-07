# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Side-by-side reference photo / render sheet for a station (renders/stations/<id>/comparisons/).

The photo is fetched from Wikimedia Commons at run time into a cache directory outside the repository
(never committed). The sheet embeds a downsized copy, so it is itself CC BY-SA 4.0 with the attribution printed on it.
Usage: .venv/bin/python scripts/render_station_comparison.py [--cache DIR]
"""
import argparse
import json
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parents[1]
STATION = "gta.brampton"
#: photo id -> (render shot, thumbnail URL on upload.wikimedia.org, caption of what to compare)
SHEETS = {
    "brampton-2025-09-29": ("03_east_view",
        "https://upload.wikimedia.org/wikipedia/commons/thumb/6/61/Brampton_ON_Via-Rail-and-GO-Transit-Station-Brampton_2025-09-29.jpg/1280px-Brampton_ON_Via-Rail-and-GO-Transit-Station-Brampton_2025-09-29.jpg"),
}


def font(sz):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf"):
        if Path(p).exists():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default="/tmp/station_photo_cache")
    a = ap.parse_args()
    cache = Path(a.cache); cache.mkdir(parents=True, exist_ok=True)
    photos = {p["id"]: p for p in json.loads((REPO / "references/stations/photos.json").read_text())["photos"]}
    out = REPO / "renders" / "stations" / STATION / "comparisons"; out.mkdir(parents=True, exist_ok=True)
    for pid, (shot, url) in SHEETS.items():
        f = cache / f"{pid}.jpg"
        if not f.exists():
            req = urllib.request.Request(url, headers={"User-Agent": "railway-asset-research/0.1 (research)"})
            f.write_bytes(urllib.request.urlopen(req, timeout=60).read())
        ph = Image.open(f).convert("RGB")
        rd = Image.open(REPO / "renders" / "stations" / STATION / f"{shot}.png").convert("RGB")
        H = 640
        ph = ph.resize((int(ph.width * H / ph.height), H)); rd = rd.resize((int(rd.width * H / rd.height), H))
        p = photos[pid]
        W = ph.width + rd.width + 30
        sheet = Image.new("RGB", (W, H + 110), (24, 24, 26))
        sheet.paste(ph, (10, 40)); sheet.paste(rd, (ph.width + 20, 40))
        d = ImageDraw.Draw(sheet)
        d.text((10, 10), "Reference photograph", fill=(230, 230, 230), font=font(18))
        d.text((ph.width + 20, 10), "Procedural model (AWAITING VISUAL REVIEW)", fill=(230, 230, 230), font=font(18))
        d.text((10, H + 50), f"Photo: {p['file']}, {p['author']}, {p['licence']}, {p['page']}", fill=(200, 200, 200), font=font(13))
        d.text((10, H + 72), "This sheet embeds a CC BY-SA 4.0 photograph and is therefore CC BY-SA 4.0. Viewpoints are approximate; see REVIEW.md for the known differences.",
               fill=(200, 200, 200), font=font(13))
        sheet.save(out / f"compare_{pid}.png")
        print("wrote", out / f"compare_{pid}.png")


if __name__ == "__main__":
    main()
