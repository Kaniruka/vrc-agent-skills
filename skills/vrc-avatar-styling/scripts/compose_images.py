#!/usr/bin/env python3
"""Image composition utility for Grounded Try-On comparisons and BOOTH Lookboards.

Subcommands:
  stitch      Horizontally stitch 2+ images to equal height with a 4px #EBEBEB divider.
  lookboard   Render a labeled multi-item Lookboard PNG from a JSON spec or Label=Path pairs.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

try:
    from PIL import Image, ImageDraw
except ImportError:
    print("Pillow is required: pip install pillow", file=sys.stderr)
    raise SystemExit(1)


def _open_rgb_white_bg(path: Path) -> Image.Image:
    """Open an image and composite transparency onto a solid white background."""
    with Image.open(path) as im:
        if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
            rgba = im.convert("RGBA")
            bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
            return Image.alpha_composite(bg, rgba).convert("RGB")
        return im.convert("RGB")


def _parse_hex_color(raw: str) -> tuple[int, int, int]:
    cleaned = raw.strip().lstrip("#")
    if len(cleaned) != 6:
        raise ValueError(f"Expected 6-digit hex color, got: {raw}")
    return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))


def _ascii_safe(text: str, max_len: int = 36) -> str:
    return text.encode("ascii", "replace").decode("ascii").strip()[:max_len]


def cmd_stitch(args: argparse.Namespace) -> dict[str, Any]:
    paths = [Path(p).expanduser().resolve() for p in args.images]
    if len(paths) < 2:
        raise ValueError("stitch requires at least 2 input images.")
    for p in paths:
        if not p.is_file():
            raise FileNotFoundError(f"Image not found: {p}")

    opened = [_open_rgb_white_bg(p) for p in paths]
    target_h = args.target_height or max(im.height for im in opened)
    resized: list[Image.Image] = []
    for im in opened:
        if im.height != target_h:
            new_w = max(1, int(round(im.width * (target_h / im.height))))
            im = im.resize((new_w, target_h), Image.Resampling.LANCZOS)
        resized.append(im)

    divider_px = max(0, int(args.divider_px))
    divider_rgb = _parse_hex_color(args.divider_color)
    total_w = sum(im.width for im in resized) + divider_px * (len(resized) - 1)
    canvas = Image.new("RGB", (total_w, target_h), divider_rgb)
    draw = ImageDraw.Draw(canvas)

    labels = [s.strip() for s in args.labels.split(",")] if args.labels else []
    cursor_x = 0
    for idx, im in enumerate(resized):
        canvas.paste(im, (cursor_x, 0))
        if idx < len(labels) and labels[idx]:
            lbl = _ascii_safe(labels[idx], 40)
            bw = max(60, len(lbl) * 7 + 16)
            draw.rectangle([cursor_x + 10, 10, cursor_x + 10 + bw, 32], fill=(20, 24, 33))
            draw.text((cursor_x + 18, 15), lbl, fill=(255, 255, 255))
        cursor_x += im.width + divider_px

    out_path = Path(args.out).expanduser().resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="PNG")
    return {
        "ok": True,
        "path": str(out_path),
        "uri": out_path.as_uri(),
        "width": canvas.width,
        "height": canvas.height,
        "panels": len(resized),
    }


def _load_lookboard_entries(args: argparse.Namespace) -> list[dict[str, str]]:
    entries: list[dict[str, str]] = []
    if args.items_json:
        spec_path = Path(args.items_json).expanduser().resolve()
        raw = json.loads(spec_path.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            raise ValueError("--items-json must contain a JSON array of {image, label, subtitle?}.")
        for row in raw:
            if isinstance(row, dict) and row.get("image"):
                entries.append({
                    "image": str(row["image"]),
                    "label": str(row.get("label") or Path(str(row["image"])).stem),
                    "subtitle": str(row.get("subtitle") or ""),
                })
    for tok in args.items or []:
        if "=" in tok:
            lbl, img_str = tok.split("=", 1)
            entries.append({"image": img_str.strip(), "label": lbl.strip(), "subtitle": ""})
        else:
            p = Path(tok.strip())
            entries.append({"image": str(p), "label": p.stem, "subtitle": ""})
    if not entries:
        raise ValueError("lookboard requires --items-json and/or --items.")
    return entries


def render_image_grid(
    cards: list[dict[str, Any]],
    out_path: Path,
    *,
    title: str,
    cols: int = 4,
    thumb_size: int = 260,
    pad: int = 14,
    show_index_badge: bool = True,
) -> dict[str, Any]:
    """Render a labeled PNG grid from pre-opened PIL images (`image` key) or file paths."""
    if not cards:
        return {"ok": False, "error": "no_images_to_render", "count": 0}

    cols = max(1, min(int(cols), len(cards)))
    rows = (len(cards) + cols - 1) // cols
    thumb = max(64, int(thumb_size))
    header_h = 38
    has_sub = any(bool(c.get("subtitle")) for c in cards)
    label_h = 46 if has_sub else 28

    w = cols * (thumb + pad) + pad
    h = header_h + rows * (thumb + label_h + pad) + pad
    sheet = Image.new("RGB", (w, h), (246, 248, 251))
    draw = ImageDraw.Draw(sheet)

    draw.text((pad, 12), _ascii_safe(title, 72), fill=(22, 26, 34))

    for idx, card in enumerate(cards, start=1):
        r, c = divmod(idx - 1, cols)
        x = pad + c * (thumb + pad)
        y = header_h + r * (thumb + label_h + pad)
        draw.rectangle(
            [x - 2, y - 2, x + thumb + 2, y + thumb + label_h],
            fill=(255, 255, 255),
            outline=(224, 228, 235),
        )
        im_obj = card.get("pil_image")
        if im_obj is None and card.get("image"):
            img_path = Path(str(card["image"])).expanduser().resolve()
            if img_path.is_file():
                im_obj = _open_rgb_white_bg(img_path)

        if im_obj is not None:
            im_copy = im_obj.copy()
            im_copy.thumbnail((thumb, thumb), Image.Resampling.LANCZOS)
            sheet.paste(im_copy, (x + (thumb - im_copy.width) // 2, y + (thumb - im_copy.height) // 2))
        else:
            draw.text((x + 10, y + thumb // 2 - 6), "IMAGE UNAVAILABLE", fill=(180, 50, 50))

        if show_index_badge:
            badge = str(card.get("badge") or f"#{idx}")
            bw = max(34, len(badge) * 7 + 14)
            draw.rectangle([x, y, x + bw, y + 22], fill=(20, 24, 33))
            draw.text((x + 7, y + 5), _ascii_safe(badge, 12), fill=(255, 255, 255))

        draw.text((x + 6, y + thumb + 6), _ascii_safe(str(card.get("label") or ""), 32), fill=(20, 24, 33))
        if card.get("subtitle"):
            draw.text((x + 6, y + thumb + 24), _ascii_safe(str(card["subtitle"]), 34), fill=(75, 85, 105))

    resolved = out_path.expanduser().resolve()
    resolved.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(resolved, format="PNG")
    return {
        "ok": True,
        "path": str(resolved),
        "uri": resolved.as_uri(),
        "width": sheet.width,
        "height": sheet.height,
        "count": len(cards),
    }


def cmd_lookboard(args: argparse.Namespace) -> dict[str, Any]:
    entries = _load_lookboard_entries(args)
    return render_image_grid(
        entries,
        Path(args.out),
        title=args.title or f"BOOTH Lookboard ({len(entries)} items)",
        cols=args.cols,
        thumb_size=args.thumb_size,
    )


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Stitch try-on comparisons or build BOOTH component Lookboards.")
    sub = p.add_subparsers(dest="command", required=True)

    sp_s = sub.add_parser("stitch", help="Horizontally stitch 2+ images with a 4px #EBEBEB divider.")
    sp_s.add_argument("images", nargs="+", help="Two or more input image paths.")
    sp_s.add_argument("--out", required=True, help="Output PNG path.")
    sp_s.add_argument("--labels", help="Optional comma-separated top-left panel labels.")
    sp_s.add_argument("--divider-px", type=int, default=4, help="Divider width in pixels (default 4).")
    sp_s.add_argument("--divider-color", default="#EBEBEB", help="Divider hex color (default #EBEBEB).")
    sp_s.add_argument("--target-height", type=int, help="Optional target panel height in pixels.")
    sp_s.set_defaults(func=cmd_stitch)

    sp_l = sub.add_parser("lookboard", help="Render a labeled Lookboard PNG from local images.")
    sp_l.add_argument("--items-json", help="JSON array of {image, label, subtitle?} objects.")
    sp_l.add_argument("--items", nargs="+", help="Inline 'Label=path/to/img.png' pairs.")
    sp_l.add_argument("--out", required=True, help="Output PNG path.")
    sp_l.add_argument("--title", help="Optional ASCII header title.")
    sp_l.add_argument("--cols", type=int, default=4, help="Grid columns (default 4).")
    sp_l.add_argument("--thumb-size", type=int, default=260, help="Thumbnail cell size in px (default 260).")
    sp_l.set_defaults(func=cmd_lookboard)

    return p


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = build_parser()
    args = parser.parse_args()
    try:
        result = args.func(args)
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
