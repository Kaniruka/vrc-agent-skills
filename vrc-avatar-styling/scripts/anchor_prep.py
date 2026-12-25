#!/usr/bin/env python3
"""On-demand 3D Avatar Anchor downloader & single-figure cropper.

Reads the lightweight `assets/anchors/anchor_index.json` (schema v2) and prepares
clean, single-figure, square white-padded 3D anchor images in local cache:
  <cache_dir>/<slug>/front_full.png   (single front-facing full-body 3D anchor)
  <cache_dir>/<slug>/front_face.png   (front close-up face 3D anchor)

Usage:
  python scripts/anchor_prep.py --slug manuka
  python scripts/anchor_prep.py --list
  python scripts/anchor_prep.py --booth-id 1234567 --slug custom_avatar
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from booth_http import USER_AGENT, classify_http_error

try:
    from PIL import Image
except ImportError:
    print("Pillow is required: pip install pillow", file=sys.stderr)
    raise SystemExit(1)

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent
DEFAULT_INDEX = SKILL_ROOT / "assets" / "anchors" / "anchor_index.json"
DEFAULT_CACHE = SKILL_ROOT / ".cache" / "anchors"


def fetch_booth_item_images(booth_id: str) -> list[str]:
    url = f"https://booth.pm/ja/items/{booth_id}.json"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8", "replace"))
    urls: list[str] = []
    for img in data.get("images") or []:
        u = img.get("original") or img.get("resized")
        if u:
            urls.append(u)
    return urls


def download_image(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=25) as resp:
        dest.write_bytes(resp.read())
    return dest


def crop_and_pad_square(
    src_path: Path,
    out_path: Path,
    crop_box: list[float] | None = None,
    min_size: int = 512,
    pad_square: bool = True,
) -> tuple[int, int]:
    with Image.open(src_path) as im:
        im = im.convert("RGB")
        w, h = im.size
        if crop_box and len(crop_box) == 4:
            x1 = max(0, min(w - 1, int(round(crop_box[0] * w))))
            y1 = max(0, min(h - 1, int(round(crop_box[1] * h))))
            x2 = max(x1 + 1, min(w, int(round(crop_box[2] * w))))
            y2 = max(y1 + 1, min(h, int(round(crop_box[3] * h))))
            im = im.crop((x1, y1, x2, y2))

        if pad_square:
            side = max(im.width, im.height)
            canvas = Image.new("RGB", (side, side), (255, 255, 255))
            canvas.paste(im, ((side - im.width) // 2, (side - im.height) // 2))
            im = canvas

        # Gently upscale tiny face crops with Lanczos so image editors receive crisp input
        if max(im.width, im.height) < min_size:
            scale = min_size / max(im.width, im.height)
            im = im.resize(
                (int(round(im.width * scale)), int(round(im.height * scale))),
                Image.Resampling.LANCZOS,
            )

        out_path.parent.mkdir(parents=True, exist_ok=True)
        im.save(out_path, format="PNG")
        return im.size


def resolve_slug(anchors: dict[str, Any], query: str) -> tuple[str | None, dict[str, Any] | None]:
    q = query.strip().lower()
    if q in anchors:
        return q, anchors[q]
    for slug, entry in anchors.items():
        if str(entry.get("booth_id") or "") == q:
            return slug, entry
        for alias in entry.get("aliases") or []:
            if alias.lower() == q:
                return slug, entry
    return None, None


def prepare_avatar(
    slug: str,
    entry: dict[str, Any],
    cache_root: Path,
    force: bool = False,
) -> dict[str, Any]:
    booth_id = str(entry["booth_id"])
    av_dir = cache_root / slug
    raw_dir = av_dir / "raw"
    out_full = av_dir / "front_full.png"
    out_face = av_dir / "front_face.png"

    if not force and out_full.is_file() and out_face.is_file():
        return {
            "ok": True,
            "slug": slug,
            "booth_id": booth_id,
            "cached": True,
            "front_full": str(out_full),
            "front_face": str(out_face),
            "face_tier": entry.get("face_tier"),
            "face_has_text": entry.get("face_has_text", False),
            "notes": entry.get("notes", ""),
        }

    img_urls = fetch_booth_item_images(booth_id)
    if not img_urls:
        return {"ok": False, "slug": slug, "booth_id": booth_id, "error": "no_booth_images_found"}

    def ensure_raw(idx: int) -> Path:
        safe_idx = max(0, min(len(img_urls) - 1, idx))
        raw_path = raw_dir / f"{booth_id}_{safe_idx}.jpg"
        if force or not raw_path.is_file():
            download_image(img_urls[safe_idx], raw_path)
        return raw_path

    fb_idx = int(entry.get("full_body_image_index", 0))
    fb_raw = ensure_raw(fb_idx)
    fb_size = crop_and_pad_square(
        fb_raw,
        out_full,
        crop_box=entry.get("full_body_crop_box"),
        min_size=768,
        pad_square=True,
    )

    face_idx = entry.get("face_image_index")
    face_crop_from_idx = entry.get("face_crop_from_index")
    face_crop_box = entry.get("face_crop_box")

    if face_idx is not None:
        fc_raw = ensure_raw(int(face_idx))
        fc_size = crop_and_pad_square(fc_raw, out_face, crop_box=None, min_size=512, pad_square=True)
    elif face_crop_from_idx is not None and face_crop_box:
        fc_raw = ensure_raw(int(face_crop_from_idx))
        fc_size = crop_and_pad_square(fc_raw, out_face, crop_box=face_crop_box, min_size=512, pad_square=True)
    else:
        # Fallback: crop upper third of front_full
        fc_size = crop_and_pad_square(out_full, out_face, crop_box=[0.2, 0.0, 0.8, 0.42], min_size=512, pad_square=True)

    return {
        "ok": True,
        "slug": slug,
        "booth_id": booth_id,
        "cached": False,
        "front_full": str(out_full),
        "front_full_size": list(fb_size),
        "front_face": str(out_face),
        "front_face_size": list(fc_size),
        "face_tier": entry.get("face_tier"),
        "face_has_text": entry.get("face_has_text", False),
        "notes": entry.get("notes", ""),
    }


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    p = argparse.ArgumentParser(description="Prepare on-demand single-figure 3D Avatar Anchors into local cache.")
    p.add_argument("--slug", help="Avatar slug, alias, or BOOTH ID from anchor_index.json.")
    p.add_argument("--booth-id", help="Optional ad-hoc BOOTH ID for avatars not yet in anchor_index.json.")
    p.add_argument("--full-idx", type=int, default=1, help="Image index for ad-hoc --booth-id full body (default 1).")
    p.add_argument("--face-idx", type=int, default=0, help="Image index for ad-hoc --booth-id face (default 0).")
    p.add_argument("--index", default=str(DEFAULT_INDEX), help="Path to anchor_index.json.")
    p.add_argument("--cache-dir", default=str(DEFAULT_CACHE), help="Local cache directory for prepared anchors.")
    p.add_argument("--force", action="store_true", help="Re-download and re-crop even if cached.")
    p.add_argument("--list", action="store_true", help="List all indexed avatars.")
    args = p.parse_args()

    index_path = Path(args.index).expanduser().resolve()
    data = json.loads(index_path.read_text(encoding="utf-8"))
    anchors = data.get("anchors") or {}

    if args.list:
        out = [
            {
                "slug": s,
                "booth_id": e.get("booth_id"),
                "face_tier": e.get("face_tier"),
                "face_has_text": e.get("face_has_text", False),
            }
            for s, e in anchors.items()
        ]
        print(json.dumps({"count": len(out), "avatars": out}, ensure_ascii=False, indent=2))
        return 0

    cache_root = Path(args.cache_dir).expanduser().resolve()
    try:
        if args.slug:
            slug, entry = resolve_slug(anchors, args.slug)
            if entry is None:
                if not args.booth_id:
                    print(json.dumps({
                        "ok": False,
                        "error": "unknown_slug",
                        "message": f"'{args.slug}' not found in anchor_index.json. Pass --booth-id <id> to fetch on demand.",
                    }, ensure_ascii=False, indent=2))
                    return 1
                slug = args.slug.strip().lower()
                entry = {
                    "booth_id": str(args.booth_id),
                    "full_body_image_index": args.full_idx,
                    "full_body_crop_box": None,
                    "face_image_index": args.face_idx,
                    "face_tier": "ad_hoc",
                    "face_has_text": True,
                    "notes": "Ad-hoc on-demand anchor; visually inspect before Anchored Dressing.",
                }
            res = prepare_avatar(slug, entry, cache_root, force=args.force)
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0 if res.get("ok") else 1

        if args.booth_id:
            slug = f"booth_{args.booth_id}"
            entry = {
                "booth_id": str(args.booth_id),
                "full_body_image_index": args.full_idx,
                "full_body_crop_box": None,
                "face_image_index": args.face_idx,
                "face_tier": "ad_hoc",
                "face_has_text": True,
            }
            res = prepare_avatar(slug, entry, cache_root, force=args.force)
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0 if res.get("ok") else 1
    except urllib.error.HTTPError as exc:
        print(json.dumps(classify_http_error(exc), ensure_ascii=False, indent=2))
        return 1

    p.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
