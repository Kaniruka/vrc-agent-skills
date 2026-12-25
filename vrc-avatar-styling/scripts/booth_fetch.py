#!/usr/bin/env python3
"""Lightweight BOOTH asset fetcher, hybrid ranker, and 2-hop graph expander for VRChat styling.

Supports:
- Official /ja/items/{id}.json verification (including wish_lists_count, published_at, quality score)
- Stage 1 `discover`: time-windowed (7d/30d/180d/365d/all/hybrid), dual-track avatar recall,
  quota-driven pagination (max 5 pages), BOOTH Lens MCP JSON fusion, dynamic 40/40/20 bucketing,
  Anti-Trash Floor (niche >= 150 hearts; rising >= 5.0/day or >= 80 hearts),
  50/15/20/15 re-ranking, and seen_items soft rotation
- Stage 2 `expand`: controlled 2-hop graph crawl (Related Items + related shops with hub penalty
  and shop-level topic guard)
- `shop`: targeted single-shop keyword/category scan
- Legacy commands: `item`, `download`, `search` (now with --page/--max-pages), `related`, `home`, `parse-json`
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import html
import http.cookiejar
import io
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from booth_http import USER_AGENT, classify_http_error

ITEM_ID_RE = re.compile(r"/items/(\d+)")
SHOP_SUBDOMAIN_RE = re.compile(r"https?://([a-zA-Z0-9-]+)\.booth\.pm(?:/|$)", re.I)
RESERVED_SUBDOMAINS = {
    "www", "booth", "manage", "accounts", "asset", "assets", "blog",
    "help", "support", "api", "cdn", "s2", "s3", "s4", "s5", "s6", "s7", "s8", "booth-static",
}
DEFAULT_VERIFY_WORKERS = 6

ALLOWED_IMAGE_HOSTS = ("booth.pximg.net",)
MAX_DOWNLOAD_ITEMS = 24
MAX_IMAGES_PER_ITEM = 20
MAX_IMAGE_BYTES = 15 * 1024 * 1024  # 15 MB per image
MAX_HARD_PAGES = 5
NARROW_QUERY_THRESHOLD = 30
SEEN_SOFT_ROTATION_FACTOR = 0.78
NICHE_MIN_HEARTS = 150
RISING_MIN_VELOCITY = 5.0
RISING_MIN_HEARTS = 80
EVERGREEN_MIN_HEARTS = 1500

WINDOW_DAYS = {
    "7d": 7,
    "30d": 30,
    "180d": 180,
    "365d": 365,
    "all": None,
}

CONTENT_TYPE_EXT = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
}

COMMON_AVATARS = [
    "Manuka", "マヌカ",
    "Shinano", "しなの",
    "Milltina", "ミルティナ",
    "Selestia", "セレスティア",
    "Chocolat", "ショコラ",
    "Rurune", "ルルネ",
    "Airi", "愛莉",
    "Chiffon", "シフォン",
    "Moe", "萌",
    "Kikyo", "桔梗",
    "Sio", "しお",
    "Milfy", "ミルフィ",
    "Lime", "ライム",
    "Kipfel", "キプフェル",
    "Lumina", "ルミナ",
    "Eku", "エク",
    "Mamehinata", "まめひなた",
    "Mizuki", "瑞希",
    "Mayo", "まよ",
    "Maya", "舞夜",
    "Kumaly", "クマリ",
    "Karin", "カリン",
    "Plum", "プラム",
    "Salt", "ソルト",
    "Ichigo", "イチゴ",
    "Lapwing",
    "Marycia", "マリシア",
    "Mafuyu", "真冬",
    "Ramune", "ラムネ",
    "Kaguya", "輝夜",
    "Misaki", "海咲",
    "Nemesis", "ネメシス",
    "Nagi", "凪",
    "Cian", "シアン",
    "Rinasciita", "リナシータ",
    "Soraha", "ソラハ",
    "Shuan", "しゅあん",
    "Usasaki", "うささき",
    "Zome", "ゾメ",
]

# High-compatibility female anime humanoid bases commonly converted via MochiFitter
# Expanded dynamically below from AVATAR_JP_MAP to cover all 39 catalog bases fairly.
MOCHIFITTER_HOT_AVATARS: set[str] = set()

CATEGORY_ALIASES = {
    "3d衣装": "3D衣装",
    "衣装": "3D衣装",
    "服装": "3D衣装",
    "outfit": "3D衣装",
    "outfits": "3D衣装",
    "3d髪型": "3D髪型",
    "髪型": "3D髪型",
    "发型": "3D髪型",
    "hair": "3D髪型",
    "3d靴": "3D靴",
    "靴": "3D靴",
    "鞋": "3D靴",
    "鞋靴": "3D靴",
    "shoes": "3D靴",
    "3d装飾品": "3D装飾品",
    "装飾品": "3D装飾品",
    "配饰": "3D装飾品",
    "accessory": "3D装飾品",
    "accessories": "3D装飾品",
    "3dテクスチャ": "3Dテクスチャ",
    "テクスチャ": "3Dテクスチャ",
    "贴图": "3Dテクスチャ",
    "眼瞳": "3Dテクスチャ",
    "妆容": "3Dテクスチャ",
    "texture": "3Dテクスチャ",
    "3dキャラクター": "3Dキャラクター",
    "キャラクター": "3Dキャラクター",
    "素体": "3Dキャラクター",
    "avatar": "3Dキャラクター",
}

DEFAULT_EXCLUDE_WORDS = ("VRoid", "立ち絵", "TRPG")

AVATAR_JP_MAP = {
    "manuka": "マヌカ", "shinano": "しなの", "milltina": "ミルティナ",
    "selestia": "セレスティア", "chocolat": "ショコラ", "rurune": "ルルネ",
    "airi": "愛莉", "chiffon": "シフォン", "moe": "萌", "kikyo": "桔梗",
    "sio": "しお", "milfy": "ミルフィ", "lime": "ライム", "kipfel": "キプフェル",
    "lumina": "ルミナ", "eku": "エク", "mamehinata": "まめひなた",
    "mizuki": "瑞希", "mayo": "まよ", "maya": "舞夜",
    "kumaly": "クマリ", "karin": "カリン", "plum": "プラム", "salt": "ソルト",
    "ichigo": "イチゴ", "lapwing": "Lapwing", "marycia": "マリシア",
    "mafuyu": "真冬", "ramune": "ラムネ", "kaguya": "輝夜", "misaki": "海咲",
    "nemesis": "ネメシス", "nagi": "凪", "cian": "シアン",
    "rinasciita": "リナシータ", "soraha": "ソラハ", "shuan": "しゅあん",
    "usasaki": "うささき", "zome": "ゾメ",
}

for _av_slug, _av_jp in AVATAR_JP_MAP.items():
    MOCHIFITTER_HOT_AVATARS.add(_av_slug.lower())
    MOCHIFITTER_HOT_AVATARS.add(_av_jp.lower())

NEGATION_COMPAT_RE = re.compile(
    r"(追加対応予定|対応予定|今後対応|非対応|未対応|対応していません|対応しておりません|対応外|未実装)"
)
UNIVERSAL_TEXTURE_RE = re.compile(
    r"(汎用|全アバター|各種アバター|共通|どのアバター|アイテクスチャ|瞳テクスチャ)", re.I
)

SHADER_PATTERNS = [
    ("lilToon", re.compile(r"liltoon", re.I)),
    ("Poiyomi", re.compile(r"poiyomi", re.I)),
    ("UTS", re.compile(r"(?<![A-Za-z])UTS(?![A-Za-z])|UnityChanToon|Unity-Chan Toon", re.I)),
    ("Arktoon", re.compile(r"arktoon", re.I)),
    ("Silent Cel Shading", re.compile(r"scss|silent cel", re.I)),
]

RECOLOR_PATTERNS = [
    ("PSD", re.compile(r"(?<![A-Za-z])PSD(?![A-Za-z])|\.psd", re.I)),
    ("CLIP", re.compile(r"(?<![A-Za-z])CLIP(?![A-Za-z])|\.clip", re.I)),
    ("Mask", re.compile(r"マスク|mask", re.I)),
    ("MatCap", re.compile(r"matcap|マットキャップ", re.I)),
    ("Color Variations", re.compile(r"カラーバリエーション|カラバリ|色変え|改変用", re.I)),
]

GIMMICK_PATTERNS = [
    ("Modular Avatar", re.compile(r"modular\s*avatar|(?<![A-Za-z])MA対応|(?<![A-Za-z])MA導入", re.I)),
    ("EXMenu", re.compile(r"EXメニュー|EXMenu|Expression\s*Menu", re.I)),
    ("PhysBone", re.compile(r"PhysBone|(?<![A-Za-z])PB(?![A-Za-z])", re.I)),
    ("Gimmick", re.compile(r"ギミック|gimmick", re.I)),
    ("Animation", re.compile(r"アニメーション|animation|着脱|脱着|開閉", re.I)),
]

JUNK_TEXT_RE = re.compile(
    r"プロンプト集|AIイラスト|立ち絵|TRPG|VRoid\s*Studio|VRoid専用|ドール服|オビツ|ねんどろいど",
    re.I,
)


def extract_item_id(raw: str) -> str:
    """Extract numeric BOOTH item ID from a URL or raw ID string."""
    raw = str(raw).strip()
    if raw.isdigit():
        return raw
    match = ITEM_ID_RE.search(raw)
    if match:
        return match.group(1)
    raise ValueError(f"Could not extract numeric BOOTH item ID from: {raw}")


def extract_shop_subdomain(url: str | None) -> str | None:
    """Extract shop subdomain from https://<sub >.booth.pm/..."""
    if not url:
        return None
    m = SHOP_SUBDOMAIN_RE.search(url)
    if not m:
        return None
    sub = m.group(1).lower()
    return None if sub in RESERVED_SUBDOMAINS else sub


def parse_iso_datetime(raw: str | None) -> dt.datetime | None:
    """Parse BOOTH published_at ISO timestamp to UTC-aware datetime."""
    if not raw or not isinstance(raw, str):
        return None
    s = raw.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        parsed = dt.datetime.fromisoformat(s)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return parsed.astimezone(dt.timezone.utc)
    except ValueError:
        return None


def _load_env_var(name: str) -> str | None:
    val = os.environ.get(name)
    if val:
        return val
    script_root = Path(__file__).resolve().parent.parent
    for env_path in (Path.cwd() / ".env", script_root / ".env", script_root.parent / ".env"):
        if not env_path.is_file():
            continue
        try:
            for raw_line in env_path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                if k.strip() == name:
                    cleaned = v.strip().strip('"').strip("'")
                    if cleaned:
                        return cleaned
        except OSError:
            continue
    return None


def load_cookie_header(cookie_arg: str | None) -> str | None:
    """Load Cookie header string from a file (Netscape or raw), raw string, .env, or env."""
    source = cookie_arg or _load_env_var("BOOTH_COOKIE")
    if not source:
        return None
    path = Path(source)
    if path.is_file():
        text = path.read_text(encoding="utf-8", errors="ignore").strip()
        if "# Netscape HTTP Cookie File" in text or "\t" in text:
            cj = http.cookiejar.MozillaCookieJar()
            try:
                cj.load(str(path), ignore_discard=True, ignore_expires=True)
                pairs = [f"{c.name}={c.value}" for c in cj if "booth.pm" in c.domain]
                return "; ".join(pairs) if pairs else None
            except Exception:
                pairs = []
                for line in text.splitlines():
                    if not line or line.startswith("#"):
                        continue
                    parts = line.split("\t")
                    if len(parts) >= 7 and "booth.pm" in parts[0]:
                        pairs.append(f"{parts[5]}={parts[6]}")
                return "; ".join(pairs) if pairs else None
        return text
    return source.strip()


def load_curated_index(index_path: str | None) -> dict[str, Any]:
    """Load local vrc_curated_index.json if provided and readable."""
    default = {
        "blacklist_items": set(),
        "blacklist_shops": set(),
        "seen_items": {},
        "shops": {},
    }
    if not index_path:
        return default
    path = Path(index_path)
    if not path.is_file():
        return default
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default

    bl_items = {str(x) for x in (raw.get("blacklist_items") or [])}
    for it in raw.get("items") or []:
        if isinstance(it, dict) and it.get("status") in ("rejected", "blacklist") and it.get("booth_id"):
            bl_items.add(str(it["booth_id"]))

    bl_shops = set()
    for s in raw.get("blacklist_shops") or []:
        if isinstance(s, str):
            sub = extract_shop_subdomain(s) or s.strip().lower()
            if sub:
                bl_shops.add(sub)

    seen_items = raw.get("seen_items") if isinstance(raw.get("seen_items"), dict) else {}
    shops = raw.get("shops") if isinstance(raw.get("shops"), dict) else {}
    return {
        "blacklist_items": bl_items,
        "blacklist_shops": bl_shops,
        "seen_items": seen_items,
        "shops": shops,
    }


def http_get(url: str, cookie_header: str | None = None, timeout: int = 20) -> str:
    """Perform a lightweight GET request with standard headers and optional cookies."""
    headers = {
        "User-Agent": USER_AGENT,
        "Accept-Language": "ja,zh-TW;q=0.9,en;q=0.8",
        "Accept": "application/json, text/html;q=0.9, */*;q=0.8",
    }
    if cookie_header:
        headers["Cookie"] = cookie_header
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def is_allowed_image_url(url: str) -> bool:
    """Verify URL uses HTTPS and belongs to an allowed BOOTH image host."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https":
        return False
    host = (parsed.hostname or "").lower()
    return host in ALLOWED_IMAGE_HOSTS


def infer_image_extension(content_type: str, url: str) -> str:
    """Choose a safe file extension from Content-Type or URL path."""
    mime = content_type.split(";", 1)[0].strip().lower()
    if mime in CONTENT_TYPE_EXT:
        return CONTENT_TYPE_EXT[mime]
    suffix = Path(urllib.parse.urlparse(url).path).suffix.lower()
    if suffix in (".jpg", ".jpeg", ".png", ".webp", ".gif"):
        return ".jpg" if suffix == ".jpeg" else suffix
    return ".jpg"


def download_image_bytes(
    url: str,
    timeout: int = 20,
    max_bytes: int = MAX_IMAGE_BYTES,
) -> tuple[bytes, str]:
    """Download an image from an allowed BOOTH CDN host with content-type and size checks."""
    if not is_allowed_image_url(url):
        raise ValueError(f"Disallowed image URL host or scheme: {url}")

    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "image/*,*/*;q=0.8",
        "Referer": "https://booth.pm/",
    }
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        content_type = resp.headers.get("Content-Type", "")
        if not content_type.lower().startswith("image/"):
            raise ValueError(f"Unexpected Content-Type '{content_type}' for {url}")

        content_length = resp.headers.get("Content-Length")
        if content_length and content_length.isdigit() and int(content_length) > max_bytes:
            raise ValueError(f"Image exceeds size limit ({content_length} > {max_bytes} bytes)")

        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise ValueError(f"Image exceeded size limit during download (> {max_bytes} bytes)")
            chunks.append(chunk)

        return b"".join(chunks), content_type


def parse_shortlist_ids(raw_ids: str, max_items: int = MAX_DOWNLOAD_ITEMS) -> list[str]:
    """Parse comma-separated IDs, deduplicating while preserving order."""
    tokens = [t.strip() for t in raw_ids.split(",") if t.strip()]
    if not tokens:
        raise ValueError("No item IDs provided.")
    seen: set[str] = set()
    ids: list[str] = []
    for tok in tokens:
        item_id = extract_item_id(tok)
        if item_id not in seen:
            seen.add(item_id)
            ids.append(item_id)
    if len(ids) > max_items:
        raise ValueError(
            f"ID list is capped at {max_items} items per call (received {len(ids)})."
        )
    return ids


def parse_price_int(value: Any) -> int | None:
    """Convert BOOTH price values (int or formatted string) to integer JPY."""
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        digits = re.sub(r"[^\d]", "", value)
        return int(digits) if digits else None
    return None


def strip_negated_compat_sections(description: str) -> str:
    """Remove lines/sections mentioning planned or unsupported avatars (e.g. '追加対応予定↓ マヌカ')."""
    kept: list[str] = []
    in_negated_block = False
    for raw_line in description.splitlines():
        line = raw_line.strip()
        if not line:
            in_negated_block = False
            continue
        if NEGATION_COMPAT_RE.search(line):
            # If the line ends with a block pointer like ↓/：/: or has no other text, skip following list lines too
            if any(marker in line for marker in ("↓", "：", ":", "予定", "非対応", "未対応")):
                in_negated_block = True
            continue
        # Stop skipping once a new positive heading appears
        if in_negated_block and any(h in line for h in ("対応アバター", "導入", "利用規約", "内容", "Shader", "■", "◆", "【")):
            in_negated_block = False
        if not in_negated_block:
            kept.append(raw_line)
    return "\n".join(kept)


def extract_avatar_hints(
    description: str,
    tags: list[str],
    variations: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Extract supported avatar mentions from variations[] first, then positive description lines + tags."""
    var_names = [str(v.get("name") or "") for v in (variations or []) if isinstance(v, dict)]
    positive_desc = strip_negated_compat_sections(description)
    combined = "\n".join(var_names) + "\n" + positive_desc + "\n" + " ".join(tags)

    found_in_variations = []
    var_text = "\n".join(var_names)
    for name in COMMON_AVATARS:
        if re.search(re.escape(name), var_text, re.I):
            found_in_variations.append(name)

    found_known = []
    for name in COMMON_AVATARS:
        if re.search(re.escape(name), combined, re.I):
            found_known.append(name)

    compat_lines = []
    for line in positive_desc.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if any(k in stripped for k in ("対応", "アバター", "Avatar", "素体", "着用", "想定")):
            compat_lines.append(stripped[:180])
            if len(compat_lines) >= 8:
                break

    return {
        "known_avatars_matched": sorted(set(found_known)),
        "variation_avatars_matched": sorted(set(found_in_variations)),
        "compatibility_lines": compat_lines,
    }


def extract_pattern_hits(text: str, patterns: list[tuple[str, re.Pattern[str]]]) -> list[str]:
    return [label for label, pat in patterns if pat.search(text)]


def compute_quality_and_compat(
    record: dict[str, Any],
    target_avatar: str | None = None,
) -> tuple[float, bool, dict[str, Any]]:
    """Compute lightweight engineering quality score (0..1), junk flag, and avatar compat tier."""
    shader_hints = record.get("shader_hints") or []
    recolor_hints = record.get("recolor_file_hints") or []
    gimmick_hints = record.get("gimmick_hints") or []
    supported = record.get("supported_avatars") or {}
    known = supported.get("known_avatars_matched") or []
    compat_lines = supported.get("compatibility_lines") or []
    tags = record.get("tags") or []
    name = record.get("name") or ""
    desc = record.get("description_excerpt") or ""

    q_score = 0.0
    if "lilToon" in shader_hints:
        q_score += 0.30
    elif shader_hints:
        q_score += 0.15
    if "Modular Avatar" in gimmick_hints:
        q_score += 0.25
    if any(k in recolor_hints for k in ("PSD", "CLIP", "Mask")):
        q_score += 0.25
    elif recolor_hints:
        q_score += 0.10
    if known or compat_lines:
        q_score += 0.20
        # Missing-metadata neutrality: top/established shops often write minimal descriptions
        # without repeating boilerplate keywords (lilToon/MA/PSD); avoid crushing them to 0.20.
        hearts = record.get("wish_lists_count") or 0
        if not shader_hints and not recolor_hints and "Modular Avatar" not in gimmick_hints:
            if hearts >= 1000:
                q_score = max(q_score, 0.50)
            elif hearts >= 300:
                q_score = max(q_score, 0.40)
    q_score = round(min(1.0, q_score), 3)

    # Hard junk filter: 2D / AI prompt packs / VRoid-only / zero 3D-avatar signals
    combined = f"{name}\n{desc}\n" + " ".join(tags)
    has_vrc_signal = bool(
        known
        or compat_lines
        or re.search(r"VRChat|VRC|3D衣装|3D髪型|3Dモデル|アバター|lilToon|Modular\s*Avatar", combined, re.I)
    )
    is_junk = bool(JUNK_TEXT_RE.search(combined)) and not known
    if not has_vrc_signal:
        is_junk = True

    # Avatar compatibility scoring (category-aware & variation-verified)
    category = record.get("category") or ""
    is_texture_cat = category == "3Dテクスチャ"
    variations = record.get("variations") or []
    pos_desc = strip_negated_compat_sections(desc)
    positive_combined = f"{name}\n{pos_desc}\n" + " ".join(tags)
    known_lower = {k.lower() for k in known}
    var_known_lower = {k.lower() for k in (supported.get("variation_avatars_matched") or [])}

    if target_avatar:
        t_low = target_avatar.strip().lower()
        t_jp = AVATAR_JP_MAP.get(t_low, "").lower()
        target_tokens = {tok for tok in (t_low, t_jp) if tok}
        in_variations = bool(var_known_lower & target_tokens) or any(
            any(tok in str(v.get("name") or "").lower() for tok in target_tokens)
            for v in variations
        )
        in_positive_text = bool(known_lower & target_tokens) or any(
            tok in positive_combined.lower() for tok in target_tokens
        )
        if in_variations:
            compat = {"tier": "native", "score": 1.0, "matched_via": "variation"}
        elif in_positive_text:
            compat = {"tier": "native", "score": 1.0, "matched_via": "description_or_tags"}
        elif is_texture_cat:
            # 2D textures (eyes/skin/makeup) cannot be converted by MochiFitter!
            if UNIVERSAL_TEXTURE_RE.search(positive_combined) and not known:
                compat = {"tier": "universal_texture", "score": 0.75, "matched_via": "universal_eye_or_texture"}
            elif UNIVERSAL_TEXTURE_RE.search(name):
                compat = {"tier": "universal_texture", "score": 0.65, "matched_via": "generic_texture"}
            else:
                compat = {"tier": "uv_mismatch", "score": 0.2, "matched_via": "other_avatar_uv"}
        elif known_lower & MOCHIFITTER_HOT_AVATARS:
            compat = {"tier": "mochifitter_hot", "score": 0.7, "matched_via": "mochifitter"}
        elif known or compat_lines:
            compat = {"tier": "other", "score": 0.3, "matched_via": "other_avatar"}
        else:
            compat = {"tier": "unknown", "score": 0.1, "matched_via": "none"}
    else:
        if is_texture_cat:
            compat = {"tier": "universal_texture", "score": 0.8, "matched_via": "texture"}
        elif known_lower & MOCHIFITTER_HOT_AVATARS:
            compat = {"tier": "mochifitter_hot", "score": 0.85, "matched_via": "mochifitter"}
        elif known or compat_lines:
            compat = {"tier": "other", "score": 0.6, "matched_via": "other_avatar"}
        else:
            compat = {"tier": "unknown", "score": 0.3, "matched_via": "none"}

    return q_score, is_junk, compat


def clean_item_json(
    data: dict[str, Any],
    target_avatar: str | None = None,
    *,
    full_description: bool = False,
) -> dict[str, Any]:
    """Normalize BOOTH /ja/items/{id}.json into a compact, agent-friendly record."""
    item_id = str(data.get("id", ""))
    description = data.get("description") or ""
    tags = [t.get("name", "") for t in data.get("tags", []) if isinstance(t, dict) and t.get("name")]

    variations = []
    prices = []
    for v in data.get("variations", []) or []:
        p = parse_price_int(v.get("price"))
        if p is not None:
            prices.append(p)
        variations.append({
            "name": v.get("name"),
            "price_jpy": p,
            "type": v.get("type"),
            "is_empty_stock": v.get("is_empty_stock"),
        })

    base_price = parse_price_int(data.get("price"))
    if base_price is not None and not prices:
        prices.append(base_price)

    images = []
    for img in (data.get("images") or [])[:5]:
        if isinstance(img, dict):
            url = img.get("original") or img.get("resized")
            if url:
                images.append(url)

    shop = data.get("shop") or {}
    shop_url = shop.get("url")
    category = data.get("category") or {}
    combined_text = f"{data.get('name', '')}\n{description}\n" + " ".join(tags)

    hearts_raw = data.get("wish_lists_count")
    wish_lists_count = int(hearts_raw) if isinstance(hearts_raw, (int, float)) else None

    published_at = data.get("published_at")
    pub_dt = parse_iso_datetime(published_at)
    age_days: float | None = None
    wishlists_per_day: float | None = None
    if pub_dt is not None:
        now_utc = dt.datetime.now(dt.timezone.utc)
        age_days = round(max(0.5, (now_utc - pub_dt).total_seconds() / 86400.0), 1)
        if wish_lists_count is not None:
            wishlists_per_day = round(wish_lists_count / age_days, 2)

    price_min = min(prices) if prices else None
    price_max = max(prices) if prices else None

    target_var_name: str | None = None
    target_var_price: int | None = None
    if target_avatar and variations:
        t_low = target_avatar.strip().lower()
        t_jp = AVATAR_JP_MAP.get(t_low, "").lower()
        t_tokens = {tok for tok in (t_low, t_jp) if tok}
        matched_vars = [
            v for v in variations
            if any(tok in str(v.get("name") or "").lower() for tok in t_tokens)
            and not v.get("is_empty_stock")
        ]
        if matched_vars:
            # Prefer single-avatar variation over full-pack if both mention the avatar, or lowest matching price
            matched_vars.sort(key=lambda v: (v["price_jpy"] is None, v["price_jpy"] or 0))
            target_var_name = matched_vars[0].get("name")
            target_var_price = matched_vars[0].get("price_jpy")

    shop_sub = (shop.get("subdomain") or "").strip().lower() or extract_shop_subdomain(shop_url)

    record = {
        "id": item_id,
        "url": data.get("url") or f"https://booth.pm/ja/items/{item_id}",
        "name": data.get("name"),
        "shop_name": shop.get("name"),
        "shop_url": shop_url,
        "shop_subdomain": shop_sub,
        "category": category.get("name"),
        "price_min_jpy": price_min,
        "price_max_jpy": price_max,
        "target_avatar_variation": target_var_name,
        "target_avatar_price_jpy": target_var_price if target_var_price is not None else price_min,
        "is_free": (price_min == 0) if price_min is not None else False,
        "is_end_of_sale": bool(data.get("is_end_of_sale", False)),
        "is_sold_out": bool(data.get("is_sold_out", False)),
        "is_adult": bool(data.get("is_adult", False)),
        "wish_lists_count": wish_lists_count,
        "published_at": published_at,
        "age_days": age_days,
        "wishlists_per_day": wishlists_per_day,
        "variations": variations,
        "tags": tags,
        "supported_avatars": extract_avatar_hints(description, tags, variations=variations),
        "shader_hints": extract_pattern_hits(combined_text, SHADER_PATTERNS),
        "recolor_file_hints": extract_pattern_hits(combined_text, RECOLOR_PATTERNS),
        "gimmick_hints": extract_pattern_hits(combined_text, GIMMICK_PATTERNS),
        "thumbnails": images,
        "description_excerpt": description[:1200].strip(),
        "description_length": len(description),
        "description_truncated": len(description) > 1200,
    }
    if full_description:
        record["description"] = description.strip()

    q_score, is_junk, compat = compute_quality_and_compat(record, target_avatar=target_avatar)
    record["quality_score"] = q_score
    record["is_junk"] = is_junk
    record["avatar_compat"] = compat
    return record


def parse_item_cards_from_html(
    page_html: str,
    limit: int = 60,
    exclude_ids: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Extract lightweight item cards from BOOTH search/related/shop/home HTML."""
    exclude_ids = exclude_ids or set()
    seen: set[str] = set()
    items: list[dict[str, Any]] = []

    card_re = re.compile(
        r'data-product-id=["\'](\d+)["\'][^>]*data-product-name=["\']([^"\']*)["\']'
        r'(?:[^>]*data-product-price=["\']([^"\']*)["\'])?',
        re.I,
    )
    for m in card_re.finditer(page_html):
        item_id = m.group(1)
        if item_id in seen or item_id in exclude_ids:
            continue
        seen.add(item_id)
        window_chunk = page_html[m.start(): m.end() + 900]
        shop_sub = extract_shop_subdomain(window_chunk)
        items.append({
            "id": item_id,
            "url": f"https://booth.pm/ja/items/{item_id}",
            "name": html.unescape(m.group(2)).strip(),
            "price_jpy": parse_price_int(m.group(3)),
            "shop_subdomain": shop_sub,
        })
        if len(items) >= limit:
            return items

    link_re = re.compile(
        r'href=["\'](https?://[^"\']*booth\.pm/(?:[a-z]{2}/)?items/(\d+)|/(?:[a-z]{2}/)?items/(\d+))["\']',
        re.I,
    )
    for m in link_re.finditer(page_html):
        item_id = m.group(2) or m.group(3)
        if not item_id or item_id in seen or item_id in exclude_ids:
            continue
        seen.add(item_id)
        items.append({
            "id": item_id,
            "url": f"https://booth.pm/ja/items/{item_id}",
            "name": None,
            "price_jpy": None,
            "shop_subdomain": extract_shop_subdomain(m.group(1)),
        })
        if len(items) >= limit:
            break

    return items


def parse_related_shops_from_html(
    page_html: str,
    exclude_subdomains: set[str] | None = None,
    limit: int = 12,
) -> list[dict[str, str]]:
    """Extract related shop URLs (e.g. 'Users who follow this shop also follow...') from HTML."""
    exclude = {s.lower() for s in (exclude_subdomains or set())} | RESERVED_SUBDOMAINS
    seen: set[str] = set()
    shops: list[dict[str, str]] = []
    for m in SHOP_SUBDOMAIN_RE.finditer(page_html):
        sub = m.group(1).lower()
        if sub in exclude or sub in seen:
            continue
        seen.add(sub)
        shops.append({
            "subdomain": sub,
            "shop_url": f"https://{sub}.booth.pm/",
        })
        if len(shops) >= limit:
            break
    return shops


def fetch_html_with_playwright(url: str, cookie_header: str | None) -> str:
    """Optional headless Playwright fallback for JS-rendered BOOTH carousels."""
    try:
        from playwright.sync_api import sync_playwright  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "Playwright is not installed. Run without --playwright or install playwright."
        ) from exc

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(user_agent=USER_AGENT, locale="ja-JP")
        if cookie_header:
            cookies = []
            for part in cookie_header.split(";"):
                if "=" not in part:
                    continue
                k, v = part.strip().split("=", 1)
                cookies.append({"name": k, "value": v, "domain": ".booth.pm", "path": "/"})
            if cookies:
                context.add_cookies(cookies)
        page = context.new_page()
        page.goto(url, wait_until="networkidle", timeout=30000)
        content = page.content()
        browser.close()
        return content


def fetch_page(url: str, cookie_header: str | None, use_playwright: bool = False) -> str:
    return (
        fetch_html_with_playwright(url, cookie_header)
        if use_playwright
        else http_get(url, cookie_header=cookie_header)
    )


def fetch_item_meta(
    item_id: str,
    cookie_header: str | None = None,
    target_avatar: str | None = None,
    *,
    full_description: bool = False,
) -> dict[str, Any]:
    url = f"https://booth.pm/ja/items/{item_id}.json"
    payload = json.loads(http_get(url, cookie_header=cookie_header))
    return clean_item_json(payload, target_avatar=target_avatar, full_description=full_description)


def fetch_items_concurrent(
    item_ids: list[str],
    cookie_header: str | None = None,
    target_avatar: str | None = None,
    max_workers: int = DEFAULT_VERIFY_WORKERS,
    *,
    full_description: bool = False,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Fetch and clean multiple BOOTH item JSONs concurrently while preserving input order."""
    if not item_ids:
        return [], []
    results_map: dict[str, dict[str, Any]] = {}
    errors: list[dict[str, Any]] = []

    def _worker(cid: str) -> tuple[str, dict[str, Any] | None, dict[str, Any] | None]:
        try:
            return (
                cid,
                fetch_item_meta(
                    cid,
                    cookie_header=cookie_header,
                    target_avatar=target_avatar,
                    full_description=full_description,
                ),
                None,
            )
        except urllib.error.HTTPError as exc:
            diag = classify_http_error(exc)
            diag["id"] = cid
            return cid, None, diag
        except Exception as exc:
            return cid, None, {"id": cid, "error": str(exc)}

    workers = max(1, min(max_workers, len(item_ids)))
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        for cid, meta, err in ex.map(_worker, item_ids):
            if meta is not None:
                results_map[cid] = meta
            else:
                errors.append(err or {"id": cid, "error": "unknown error"})

    ordered = [results_map[cid] for cid in item_ids if cid in results_map]
    return ordered, errors


def resolve_category(raw: str | None) -> str | None:
    if not raw:
        return None
    key = raw.strip().lower()
    return CATEGORY_ALIASES.get(key, raw.strip())


def resolve_avatar_binding(raw: str | None) -> str | None:
    if not raw:
        return None
    cleaned = raw.strip()
    if not cleaned:
        return None
    jp = AVATAR_JP_MAP.get(cleaned.lower(), cleaned)
    if jp.endswith(("対応", "専用", "用")):
        return jp
    return f"{jp}対応"


def build_search_url(
    query: str,
    *,
    category: str | None = None,
    avatar: str | None = None,
    exclude: list[str] | None = None,
    no_default_exclude: bool = False,
    tags: list[str] | None = None,
    sort: str | None = "popular",
    adult: bool = False,
    page: int = 1,
) -> tuple[str, str]:
    """Build a precision BOOTH search/browse URL with 3D category routing, except_words[], and page."""
    parts: list[str] = []
    avatar_term = resolve_avatar_binding(avatar)
    if avatar_term:
        parts.append(avatar_term)
    if query.strip():
        parts.append(query.strip())
    effective_query = " ".join(parts).strip()

    resolved_cat = resolve_category(category)
    params: list[tuple[str, str]] = []
    if resolved_cat:
        base_url = f"https://booth.pm/ja/browse/{urllib.parse.quote(resolved_cat)}"
        if effective_query:
            params.append(("q", effective_query))
    else:
        if not effective_query:
            raise ValueError("Search query cannot be empty when --category is not specified.")
        base_url = f"https://booth.pm/ja/search/{urllib.parse.quote(effective_query)}"

    for t in tags or []:
        if t.strip():
            params.append(("tags[]", t.strip()))

    excl_list: list[str] = []
    if not no_default_exclude:
        excl_list.extend(DEFAULT_EXCLUDE_WORDS)
    for w in exclude or []:
        if w.strip() and w.strip() not in excl_list:
            excl_list.append(w.strip())
    for w in excl_list:
        params.append(("except_words[]", w))

    if sort:
        params.append(("sort", sort))
    if adult:
        params.append(("adult", "include"))
    if page > 1:
        params.append(("page", str(page)))

    qs = f"?{urllib.parse.urlencode(params)}" if params else ""
    return f"{base_url}{qs}", effective_query


def load_lens_candidates(lens_json_path: str | None) -> list[dict[str, Any]]:
    """Load BOOTH Lens MCP search results from a local JSON file."""
    if not lens_json_path:
        return []
    path = Path(lens_json_path)
    if not path.is_file():
        raise ValueError(f"--lens-json file not found: {lens_json_path}")
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        rows = raw.get("items") or raw.get("results") or []
    elif isinstance(raw, list):
        rows = raw
    else:
        rows = []

    out: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        raw_id = row.get("item_id") or row.get("id") or row.get("url")
        if not raw_id:
            continue
        try:
            item_id = extract_item_id(str(raw_id))
        except ValueError:
            continue
        sim = row.get("similarity")
        if sim is None:
            sim = row.get("similarity_score") or row.get("score")
        out.append({
            "id": item_id,
            "similarity": float(sim) if isinstance(sim, (int, float)) else None,
            "hearts": row.get("hearts"),
            "name": row.get("name"),
        })
    return out


def compute_bucket_scores_and_partition(
    verified_items: list[dict[str, Any]],
    candidate_signals: dict[str, dict[str, Any]],
    seen_items: dict[str, Any],
    top_total: int = 12,
    window_mode: str = "hybrid",
    niche_min_hearts: int = NICHE_MIN_HEARTS,
    rising_min_velocity: float = RISING_MIN_VELOCITY,
    rising_min_hearts: int = RISING_MIN_HEARTS,
) -> dict[str, Any]:
    """Partition verified items into 40/40/20 buckets with Anti-Trash Floor and 50/15/20/15 weights."""
    paid_items = [it for it in verified_items if not it.get("is_free")]
    free_items = [it for it in verified_items if it.get("is_free")]

    if not paid_items:
        return {
            "buckets": {"mainstream": [], "niche_gems": [], "rising_or_cross_avatar": []},
            "free_items": free_items[:6],
            "recommended_seeds": [],
        }

    rrf_values = [candidate_signals.get(it["id"], {}).get("rrf", 0.0) for it in paid_items]
    max_rrf = max(rrf_values) if rrf_values and max(rrf_values) > 0 else 1.0

    hearts_list = sorted([it["wish_lists_count"] for it in paid_items if isinstance(it.get("wish_lists_count"), int)])
    if hearts_list:
        q80_idx = min(len(hearts_list) - 1, int(len(hearts_list) * 0.80))
        q80_hearts = hearts_list[q80_idx]
        max_hearts = max(1, hearts_list[-1])
    else:
        q80_hearts = 1000
        max_hearts = 1000

    velocities = [it["wishlists_per_day"] for it in paid_items if isinstance(it.get("wishlists_per_day"), (int, float))]
    max_vel = max(velocities) if velocities and max(velocities) > 0 else 1.0

    enriched: list[dict[str, Any]] = []
    for it in paid_items:
        sig = candidate_signals.get(it["id"], {})
        lens_sim = sig.get("lens_similarity")
        rrf_norm = sig.get("rrf", 0.0) / max_rrf
        s_rel = float(lens_sim) if isinstance(lens_sim, (int, float)) else min(1.0, 0.35 + 0.65 * rrf_norm)
        s_qual = float(it.get("quality_score", 0.0))
        s_compat = float((it.get("avatar_compat") or {}).get("score", 0.3))

        hearts = it.get("wish_lists_count") or 0
        hearts_log_norm = math.log1p(hearts) / math.log1p(max_hearts) if max_hearts > 0 else 0.0
        vel = it.get("wishlists_per_day") or 0.0
        vel_norm = math.log1p(vel) / math.log1p(max_vel) if max_vel > 0 else 0.0

        seen_penalty = SEEN_SOFT_ROTATION_FACTOR if it["id"] in seen_items else 1.0
        hub_penalty = float(sig.get("hub_penalty", 1.0))

        # Rebalanced 50 / 15 / 20 / 15 weights:
        # Visual/Semantic Relevance 50%, Engineering Hygiene 15%, Avatar Compat 20%, Reputation/Velocity 15%
        score_main = (0.50 * s_rel + 0.15 * s_qual + 0.20 * s_compat + 0.15 * hearts_log_norm) * seen_penalty
        # Niche reputation anchor favors proven mid-tier gems (within [150, max(q80, 1500)]) over low-heart noise
        niche_rep = 0.60 * hearts_log_norm + 0.40 * max(0.0, 1.0 - abs(hearts_log_norm - 0.55))
        score_niche = (0.50 * s_rel + 0.15 * s_qual + 0.20 * s_compat + 0.15 * niche_rep) * seen_penalty * hub_penalty
        rising_rep = max(vel_norm, 0.50 * hearts_log_norm)
        score_rising = (0.50 * s_rel + 0.15 * s_qual + 0.20 * s_compat + 0.15 * rising_rep) * seen_penalty

        item_copy = dict(it)
        item_copy["sources"] = sorted(sig.get("sources", set()))
        item_copy["lens_similarity"] = lens_sim
        item_copy["seen_before"] = it["id"] in seen_items
        item_copy["_scores"] = {
            "rel": round(s_rel, 3),
            "qual": round(s_qual, 3),
            "compat": round(s_compat, 3),
            "mainstream": round(score_main, 4),
            "niche": round(score_niche, 4),
            "rising": round(score_rising, 4),
        }
        enriched.append(item_copy)

    q_main = max(1, round(top_total * 0.40))
    q_niche = max(1, round(top_total * 0.40))
    q_rising = max(1, top_total - q_main - q_niche)

    used_ids: set[str] = set()

    # 1) Mainstream bucket: top 20% hearts quantile & Anti-Trash Floor (>= niche_min_hearts) & quality >= 0.20
    # Prevent sub-14-day rising items from hijacking mainstream #1 during fallback.
    main_floor = max(q80_hearts, niche_min_hearts)
    main_pool = [
        it for it in enriched
        if (it.get("wish_lists_count") or 0) >= main_floor
        and it.get("quality_score", 0.0) >= 0.20
        and (it.get("age_days") is None or it["age_days"] >= 14.0 or (it.get("wish_lists_count") or 0) >= 1500)
    ]
    main_pool.sort(key=lambda x: x["_scores"]["mainstream"], reverse=True)
    if len(main_pool) < q_main:
        main_ids = {x["id"] for x in main_pool}
        fallback_pool = [
            it for it in enriched
            if it["id"] not in main_ids
            and (it.get("wish_lists_count") or 0) >= niche_min_hearts
            and (it.get("age_days") is None or it["age_days"] >= 14.0 or (it.get("wish_lists_count") or 0) >= 1000)
        ]
        fallback_pool.sort(
            key=lambda x: (x.get("wish_lists_count") or 0, x["_scores"]["mainstream"]),
            reverse=True,
        )
        main_pool.extend(fallback_pool)
    mainstream = []
    for it in main_pool:
        if it["id"] not in used_ids:
            it["bucket"] = "mainstream"
            it["final_score"] = it["_scores"]["mainstream"]
            mainstream.append(it)
            used_ids.add(it["id"])
        if len(mainstream) >= q_main:
            break

    # 2) Rising / Cross-Avatar Surprise bucket: (age <= 30d OR mochifitter_hot) + hard velocity/hearts floor
    rising_pool = [
        it for it in enriched
        if it["id"] not in used_ids
        and (
            (it.get("age_days") is not None and it["age_days"] <= 30.0)
            or (it.get("avatar_compat") or {}).get("tier") == "mochifitter_hot"
        )
        and (
            ((it.get("wishlists_per_day") or 0.0) >= rising_min_velocity and (it.get("wish_lists_count") or 0) >= 40)
            or (it.get("wish_lists_count") or 0) >= rising_min_hearts
        )
    ]
    rising_pool.sort(key=lambda x: x["_scores"]["rising"], reverse=True)
    rising = []
    for it in rising_pool:
        if it["id"] not in used_ids:
            it["bucket"] = "rising_or_cross_avatar"
            it["final_score"] = it["_scores"]["rising"]
            rising.append(it)
            used_ids.add(it["id"])
        if len(rising) >= q_rising:
            break

    # 3) Niche Gems bucket: strict Anti-Trash Floor (>= niche_min_hearts) + mid-tier band + quality >= 0.45
    # Keep evergreen (>365d exempted) items in mainstream so niche_gems stays fresh
    niche_pool = [
        it for it in enriched
        if it["id"] not in used_ids
        and not it.get("is_evergreen")
        and (it.get("wish_lists_count") or 0) >= niche_min_hearts
        and (it.get("wish_lists_count") or 0) <= max(q80_hearts, 1500)
        and it.get("quality_score", 0.0) >= 0.45
    ]
    if len(niche_pool) < q_niche:
        # Relax upper bound / quality slightly if sparse, but NEVER drop below niche_min_hearts
        niche_pool = [
            it for it in enriched
            if it["id"] not in used_ids
            and not it.get("is_evergreen")
            and (it.get("wish_lists_count") or 0) >= niche_min_hearts
            and it.get("quality_score", 0.0) >= 0.30
        ]
    niche_pool.sort(key=lambda x: x["_scores"]["niche"], reverse=True)
    niche_gems = []
    for it in niche_pool:
        if it["id"] not in used_ids:
            it["bucket"] = "niche_gems"
            it["final_score"] = it["_scores"]["niche"]
            niche_gems.append(it)
            used_ids.add(it["id"])
        if len(niche_gems) >= q_niche:
            break

    dropped_below_floor = sum(
        1 for it in enriched
        if it["id"] not in used_ids and (it.get("wish_lists_count") or 0) < niche_min_hearts
    )

    seeds = [
        {"id": it["id"], "name": it["name"], "shop_subdomain": it.get("shop_subdomain"), "hearts": it.get("wish_lists_count")}
        for it in (niche_gems[:3] + rising[:2])[:5]
    ]

    return {
        "window_mode": window_mode,
        "hearts_q80_threshold": q80_hearts,
        "anti_trash_floor": {
            "niche_min_hearts": niche_min_hearts,
            "rising_min_velocity": rising_min_velocity,
            "rising_min_hearts": rising_min_hearts,
            "dropped_below_floor": dropped_below_floor,
        },
        "buckets": {
            "mainstream": mainstream,
            "niche_gems": niche_gems,
            "rising_or_cross_avatar": rising,
        },
        "free_items": free_items[:6],
        "recommended_seeds": seeds,
    }


def render_gallery_sheet(
    items: list[dict[str, Any]],
    out_path: Path,
    *,
    cols: int = 4,
    thumb_size: int = 240,
) -> dict[str, Any]:
    """Render all product images of one or more BOOTH items into a numbered PNG gallery sheet."""
    from PIL import Image, ImageDraw

    entries: list[tuple[str, int, str]] = []
    for item in items:
        iid = str(item.get("id") or "?")
        for idx, url in enumerate(item.get("thumbnails") or []):
            if url:
                entries.append((iid, idx, url))

    if not entries:
        return {"ok": False, "error": "no_gallery_images", "count": 0}

    def _dl(entry: tuple[str, int, str]) -> Image.Image | None:
        try:
            raw_b, _ = download_image_bytes(entry[2], timeout=15)
            return Image.open(io.BytesIO(raw_b)).convert("RGB")
        except Exception:
            return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        imgs = list(ex.map(_dl, entries))

    cols = max(1, min(cols, len(entries)))
    rows = (len(entries) + cols - 1) // cols
    pad = 12
    header_h = 34
    label_h = 26
    w = cols * (thumb_size + pad) + pad
    h = header_h + rows * (thumb_size + label_h + pad) + pad
    sheet = Image.new("RGB", (w, h), (246, 248, 251))
    draw = ImageDraw.Draw(sheet)

    item_ids_str = ",".join(str(it.get("id") or "?") for it in items[:4])
    draw.text((pad, 10), f"BOOTH Gallery Sheet [{item_ids_str}] ({len(entries)} images)", fill=(22, 26, 34))

    for pos, ((iid, img_idx, _url), im) in enumerate(zip(entries, imgs)):
        r, c = divmod(pos, cols)
        x = pad + c * (thumb_size + pad)
        y = header_h + r * (thumb_size + label_h + pad)
        draw.rectangle([x - 2, y - 2, x + thumb_size + 2, y + thumb_size + label_h], fill=(255, 255, 255), outline=(224, 228, 235))
        if im is not None:
            im_copy = im.copy()
            im_copy.thumbnail((thumb_size, thumb_size), Image.Resampling.LANCZOS)
            sheet.paste(im_copy, (x + (thumb_size - im_copy.width) // 2, y + (thumb_size - im_copy.height) // 2))
        else:
            draw.text((x + 10, y + thumb_size // 2 - 6), "IMAGE UNAVAILABLE", fill=(180, 50, 50))
        draw.text((x + 6, y + thumb_size + 6), f"{iid}_{img_idx} (idx #{img_idx})", fill=(20, 24, 33))

    resolved = out_path.expanduser().resolve()
    resolved.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(resolved, format="PNG")
    return {
        "ok": True,
        "path": str(resolved),
        "uri": resolved.as_uri(),
        "count": len(entries),
        "indices": [{"item_id": iid, "index": idx} for iid, idx, _ in entries],
    }


def cmd_item(args: argparse.Namespace) -> dict[str, Any]:
    cookie_header = load_cookie_header(args.cookies)
    seen: set[str] = set()
    ids: list[str] = []
    errors = []
    for raw in args.targets:
        try:
            item_id = extract_item_id(raw)
        except ValueError as exc:
            errors.append({"input": raw, "error": str(exc)})
            continue
        if item_id not in seen:
            seen.add(item_id)
            ids.append(item_id)
    results, fetch_errs = fetch_items_concurrent(
        ids,
        cookie_header=cookie_header,
        target_avatar=args.avatar,
        full_description=bool(getattr(args, "full_description", False)),
    )
    errors.extend(fetch_errs)
    out: dict[str, Any] = {"items": results, "errors": errors}
    gallery_out = getattr(args, "gallery_sheet", None)
    if gallery_out and results:
        out["gallery_sheet"] = render_gallery_sheet(results, Path(gallery_out))
    return out


def cmd_download(args: argparse.Namespace) -> dict[str, Any]:
    """Download shortlisted BOOTH item images on demand into a local directory."""
    cookie_header = load_cookie_header(args.cookies)
    item_ids = parse_shortlist_ids(args.ids, max_items=MAX_DOWNLOAD_ITEMS)

    selected_indices: list[int] | None = None
    raw_indices = getattr(args, "indices", None)
    if raw_indices:
        selected_indices = []
        for tok in str(raw_indices).split(","):
            tok = tok.strip()
            if not tok:
                continue
            idx_val = int(tok)
            if idx_val < 0:
                raise ValueError("--indices must contain non-negative integers.")
            if idx_val not in selected_indices:
                selected_indices.append(idx_val)

    max_per_item = args.max_per_item
    if max_per_item < 1 or max_per_item > MAX_IMAGES_PER_ITEM:
        raise ValueError(f"--max-per-item must be between 1 and {MAX_IMAGES_PER_ITEM}.")

    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest_items: list[dict[str, Any]] = []
    for item_id in item_ids:
        entry: dict[str, Any] = {
            "item_id": item_id,
            "title": None,
            "files": [],
            "errors": [],
        }
        meta_url = f"https://booth.pm/ja/items/{item_id}.json"
        try:
            payload = json.loads(http_get(meta_url, cookie_header=cookie_header))
        except urllib.error.HTTPError as exc:
            entry["errors"].append(classify_http_error(exc))
            manifest_items.append(entry)
            continue
        except Exception as exc:
            entry["errors"].append(f"metadata error: {exc}")
            manifest_items.append(entry)
            continue

        entry["title"] = payload.get("name")
        all_urls: list[str] = []
        for img in payload.get("images") or []:
            if isinstance(img, dict):
                url = img.get("original") or img.get("resized")
                if url:
                    all_urls.append(url)

        if not all_urls:
            entry["errors"].append("no product images found in BOOTH metadata")
            manifest_items.append(entry)
            continue

        if selected_indices is not None:
            targets_with_idx = [(idx, all_urls[idx]) for idx in selected_indices if idx < len(all_urls)]
            missing = [idx for idx in selected_indices if idx >= len(all_urls)]
            if missing:
                entry["errors"].append(f"requested indices out of range (total {len(all_urls)}): {missing}")
        else:
            targets_with_idx = list(enumerate(all_urls[:max_per_item]))

        for idx, img_url in targets_with_idx:
            try:
                raw_bytes, content_type = download_image_bytes(img_url)
                ext = infer_image_extension(content_type, img_url)
                dest = out_dir / f"{item_id}_{idx}{ext}"
                dest.write_bytes(raw_bytes)
                entry["files"].append({
                    "index": idx,
                    "path": str(dest),
                    "uri": dest.as_uri(),
                    "size": len(raw_bytes),
                })
            except urllib.error.HTTPError as exc:
                entry["errors"].append(f"image[{idx}] HTTP {exc.code}: {exc.reason}")
            except Exception as exc:
                entry["errors"].append(f"image[{idx}] error: {exc}")

        manifest_items.append(entry)

    return {"items": manifest_items}


def cmd_search(args: argparse.Namespace) -> dict[str, Any]:
    cookie_header = load_cookie_header(args.cookies)
    extra_excl = [w.strip() for w in (args.exclude or "").split(",") if w.strip()]
    max_pages = max(1, min(args.max_pages, MAX_HARD_PAGES))
    start_page = max(1, args.page)

    all_items: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    urls_fetched: list[str] = []
    effective_query = ""

    for offset in range(max_pages):
        page_num = start_page + offset
        url, effective_query = build_search_url(
            args.query,
            category=args.category,
            avatar=args.avatar,
            exclude=extra_excl,
            no_default_exclude=args.no_default_exclude,
            tags=args.tag,
            sort=args.sort,
            adult=args.adult,
            page=page_num,
        )
        urls_fetched.append(url)
        page_html = fetch_page(url, cookie_header, use_playwright=args.playwright)
        cards = parse_item_cards_from_html(page_html, limit=60, exclude_ids=seen_ids)
        for c in cards:
            c["page"] = page_num
            seen_ids.add(c["id"])
            all_items.append(c)
            if len(all_items) >= args.limit:
                break
        if len(all_items) >= args.limit or len(cards) < NARROW_QUERY_THRESHOLD:
            break
        time.sleep(0.2)

    return {
        "query": effective_query,
        "category": resolve_category(args.category),
        "urls": urls_fetched,
        "pages_fetched": len(urls_fetched),
        "count": len(all_items),
        "items": all_items,
    }


def _add_candidate(
    pool: dict[str, dict[str, Any]],
    item_id: str,
    source: str,
    rank: int,
    lens_similarity: float | None = None,
    hub_penalty: float = 1.0,
) -> None:
    entry = pool.setdefault(item_id, {"sources": set(), "rrf": 0.0, "lens_similarity": None, "hub_penalty": 1.0})
    entry["sources"].add(source)
    entry["rrf"] += 1.0 / (60.0 + rank)
    if lens_similarity is not None:
        if entry["lens_similarity"] is None or lens_similarity > entry["lens_similarity"]:
            entry["lens_similarity"] = lens_similarity
    entry["hub_penalty"] = min(entry["hub_penalty"], hub_penalty)


def cmd_discover(args: argparse.Namespace) -> dict[str, Any]:
    """Stage 1: Time-windowed, dual-track, hybrid BOOTH + Lens recall, verification, and 40/40/20 bucketing."""
    cookie_header = load_cookie_header(args.cookies)
    extra_excl = [w.strip() for w in (args.exclude or "").split(",") if w.strip()]
    max_pages = max(1, min(args.max_pages, MAX_HARD_PAGES))
    index_data = load_curated_index(args.index)

    pool: dict[str, dict[str, Any]] = {}
    trace: list[dict[str, Any]] = []

    lens_rows = load_lens_candidates(args.lens_json)
    for rank, row in enumerate(lens_rows, start=1):
        _add_candidate(pool, row["id"], "booth_lens", rank, lens_similarity=row.get("similarity"))
    if lens_rows:
        trace.append({"leg": "booth_lens", "count": len(lens_rows)})

    window = args.window
    short_days = WINDOW_DAYS.get(window) if window in ("7d", "30d") else (30 if window == "hybrid" else None)
    main_days = 365 if window == "hybrid" else WINDOW_DAYS.get(window)

    # Short-window sort=new boundary scan (7d / 30d / hybrid rising leg)
    if short_days is not None:
        new_pages_limit = max_pages if window in ("7d", "30d") else min(2, max_pages)
        new_seen: set[str] = set()
        for page_num in range(1, new_pages_limit + 1):
            url, _ = build_search_url(
                args.query,
                category=args.category,
                avatar=None,
                exclude=extra_excl,
                no_default_exclude=args.no_default_exclude,
                tags=args.tag,
                sort="new",
                adult=args.adult,
                page=page_num,
            )
            page_html = fetch_page(url, cookie_header, use_playwright=args.playwright)
            cards = parse_item_cards_from_html(page_html, limit=60, exclude_ids=new_seen)
            for idx, c in enumerate(cards, start=1):
                new_seen.add(c["id"])
                _add_candidate(pool, c["id"], f"booth_new_p{page_num}", (page_num - 1) * 60 + idx)
            trace.append({"leg": f"sort_new_p{page_num}", "count": len(cards)})
            if not cards or len(cards) < NARROW_QUERY_THRESHOLD:
                break
            try:
                tail_meta = fetch_item_meta(cards[-1]["id"], cookie_header=cookie_header, target_avatar=args.avatar)
                if tail_meta.get("age_days") is not None and tail_meta["age_days"] > short_days:
                    trace.append({"leg": f"sort_new_p{page_num}_early_stop", "tail_age_days": tail_meta["age_days"]})
                    break
            except Exception:
                pass
            time.sleep(0.2)

    # Long-window / Hybrid dual-track sort=popular stratified pagination
    if window in ("hybrid", "180d", "365d", "all"):
        tracks: list[tuple[str, str | None, list[int]]] = []
        if args.avatar:
            tracks.append(("track_a_native", args.avatar, [1, 2][:max_pages]))
            b_pages = [p for p in (1, 2, 4) if p <= max_pages]
            tracks.append(("track_b_unbound", None, b_pages))
        else:
            u_pages = [p for p in (1, 2, 4) if p <= max_pages]
            tracks.append(("track_unbound", None, u_pages))

        for track_name, av, page_list in tracks:
            track_seen: set[str] = set()
            for page_num in page_list:
                url, _ = build_search_url(
                    args.query,
                    category=args.category,
                    avatar=av,
                    exclude=extra_excl,
                    no_default_exclude=args.no_default_exclude,
                    tags=args.tag,
                    sort="popular",
                    adult=args.adult,
                    page=page_num,
                )
                page_html = fetch_page(url, cookie_header, use_playwright=args.playwright)
                cards = parse_item_cards_from_html(page_html, limit=60, exclude_ids=track_seen)
                for idx, c in enumerate(cards, start=1):
                    track_seen.add(c["id"])
                    _add_candidate(pool, c["id"], f"{track_name}_p{page_num}", (page_num - 1) * 60 + idx)
                trace.append({"leg": f"{track_name}_p{page_num}", "count": len(cards)})
                if len(cards) < NARROW_QUERY_THRESHOLD:
                    break
                time.sleep(0.2)

    bl_items = index_data["blacklist_items"]
    bl_shops = index_data["blacklist_shops"]
    valid_ids = [cid for cid in pool.keys() if cid not in bl_items]
    # Balance verification budget across popular/lens tracks vs sort=new so broad queries never starve popular legs
    pop_or_lens_ids = [
        cid for cid in valid_ids
        if pool[cid]["lens_similarity"] is not None
        or any(not s.startswith("booth_new_") for s in pool[cid]["sources"])
    ]
    new_only_ids = [cid for cid in valid_ids if cid not in set(pop_or_lens_ids)]
    pop_or_lens_ids.sort(
        key=lambda cid: (pool[cid]["lens_similarity"] or 0.0, pool[cid]["rrf"]),
        reverse=True,
    )
    new_only_ids.sort(key=lambda cid: pool[cid]["rrf"], reverse=True)

    verify_budget = max(args.top * 2, min(args.verify_limit, len(valid_ids)))
    new_quota = min(len(new_only_ids), max(4, round(verify_budget * 0.25))) if pop_or_lens_ids else len(new_only_ids)
    pop_quota = min(len(pop_or_lens_ids), verify_budget - new_quota)
    candidate_ids = pop_or_lens_ids[:pop_quota] + new_only_ids[:new_quota]
    if len(candidate_ids) < verify_budget:
        rem = [cid for cid in pop_or_lens_ids[pop_quota:] + new_only_ids[new_quota:]]
        candidate_ids.extend(rem[: verify_budget - len(candidate_ids)])
    raw_verified, errors = fetch_items_concurrent(
        candidate_ids[:verify_budget],
        cookie_header=cookie_header,
        target_avatar=args.avatar,
        max_workers=DEFAULT_VERIFY_WORKERS,
    )
    verified: list[dict[str, Any]] = []
    skipped_unavailable = 0

    for meta in raw_verified:
        if meta.get("is_junk"):
            continue
        if meta.get("is_end_of_sale") or meta.get("is_sold_out"):
            skipped_unavailable += 1
            continue
        if meta.get("is_adult") and not args.adult:
            continue
        if meta.get("shop_subdomain") and meta["shop_subdomain"] in bl_shops:
            continue

        age = meta.get("age_days")
        if window in ("7d", "30d") and short_days is not None:
            if age is not None and age > short_days:
                continue
        elif main_days is not None:
            if age is not None and age > main_days:
                hearts = meta.get("wish_lists_count") or 0
                tier = (meta.get("avatar_compat") or {}).get("tier")
                if window == "hybrid" and hearts >= EVERGREEN_MIN_HEARTS and (not args.avatar or tier == "native"):
                    meta["is_evergreen"] = True
                else:
                    continue

        verified.append(meta)

    ranked = compute_bucket_scores_and_partition(
        verified,
        pool,
        index_data["seen_items"],
        top_total=args.top,
        window_mode=window,
        niche_min_hearts=args.min_hearts,
        rising_min_velocity=args.min_velocity,
    )
    ranked["query"] = args.query
    ranked["category"] = resolve_category(args.category)
    ranked["avatar"] = args.avatar
    ranked["stats"] = {
        "raw_candidates": len(pool),
        "verified_checked": min(verify_budget, len(candidate_ids)),
        "passed_filters": len(verified),
        "skipped_unavailable": skipped_unavailable,
        "verify_errors": len(errors),
    }
    ranked["trace"] = trace
    return ranked


def cmd_expand(args: argparse.Namespace) -> dict[str, Any]:
    """Deprecated static 2-hop crawler (see ADR-0004); use VRCSeeker image-url + booth_fetch shop."""
    if not args.playwright:
        return {
            "ok": False,
            "deprecated": True,
            "message": (
                "Static HTML 2-hop cross-shop expansion was retired (ADR-0004) because BOOTH's "
                "cross-shop recommendations require client-side JS and static regex grabs avatar/shader links. "
                "Use `python scripts/vrcseeker_client.py image-url <booth_thumb_url>` for visual neighbor "
                "discovery, or `python scripts/booth_fetch.py shop <subdomain> <query>` for same-shop browsing. "
                "Pass --playwright only if you explicitly installed Playwright."
            ),
        }
    cookie_header = load_cookie_header(args.cookies)
    seed_ids = parse_shortlist_ids(args.seeds, max_items=5)
    index_data = load_curated_index(args.index)
    bl_items = index_data["blacklist_items"] | set(seed_ids)
    bl_shops = index_data["blacklist_shops"]
    window_days = WINDOW_DAYS.get(args.window)

    pool: dict[str, dict[str, Any]] = {}
    seed_shops: set[str] = set()
    candidate_shops: dict[str, dict[str, Any]] = {}
    shop_edges: list[dict[str, str]] = []

    for sid in seed_ids:
        seed_sub: str | None = None
        try:
            s_meta = fetch_item_meta(sid, cookie_header=cookie_header, target_avatar=args.avatar)
            seed_sub = s_meta.get("shop_subdomain")
            if seed_sub:
                seed_shops.add(seed_sub)
        except Exception:
            pass

        item_url = f"https://booth.pm/ja/items/{sid}"
        try:
            page_html = fetch_page(item_url, cookie_header, use_playwright=args.playwright)
        except Exception:
            continue

        rel_items = parse_item_cards_from_html(page_html, limit=16, exclude_ids=bl_items)
        for rank, c in enumerate(rel_items, start=1):
            _add_candidate(pool, c["id"], f"hop1_related_of_{sid}", rank)

        rel_shops = parse_related_shops_from_html(
            page_html,
            exclude_subdomains=seed_shops | bl_shops,
            limit=8,
        )
        for rs in rel_shops:
            sub = rs["subdomain"]
            if sub not in candidate_shops:
                candidate_shops[sub] = {"subdomain": sub, "shop_url": rs["shop_url"], "hits": 0}
            candidate_shops[sub]["hits"] += 1
            if seed_sub:
                shop_edges.append({"from_shop": seed_sub, "to_shop": sub})
        time.sleep(0.2)

    sorted_shops = sorted(candidate_shops.values(), key=lambda x: x["hits"], reverse=True)[: args.max_shops]
    scanned_shops: list[dict[str, Any]] = []

    for sh in sorted_shops:
        sub = sh["subdomain"]
        q_param = f"?q={urllib.parse.quote(args.query.strip())}" if args.query.strip() else ""
        shop_search_url = f"https://{sub}.booth.pm/items{q_param}"
        try:
            sh_html = fetch_page(shop_search_url, cookie_header, use_playwright=args.playwright)
        except Exception:
            continue
        sh_cards = parse_item_cards_from_html(sh_html, limit=args.per_shop_limit, exclude_ids=bl_items)
        for rank, c in enumerate(sh_cards, start=1):
            _add_candidate(pool, c["id"], f"hop2_shop_{sub}", rank)
        scanned_shops.append({
            "subdomain": sub,
            "shop_url": sh["shop_url"],
            "matched_cards": len(sh_cards),
        })
        time.sleep(0.2)

    cand_ids = sorted(pool.keys(), key=lambda cid: pool[cid]["rrf"], reverse=True)[: args.verify_limit]
    verified: list[dict[str, Any]] = []
    shop_hearts_acc: dict[str, list[int]] = {}
    resolved_cat = resolve_category(args.category)

    for cid in cand_ids:
        try:
            meta = fetch_item_meta(cid, cookie_header=cookie_header, target_avatar=args.avatar)
        except Exception:
            continue
        if meta.get("is_junk"):
            continue
        if meta.get("shop_subdomain") and meta["shop_subdomain"] in bl_shops:
            continue
        if resolved_cat and meta.get("category") and meta["category"] != resolved_cat:
            continue
        if window_days is not None and meta.get("age_days") is not None and meta["age_days"] > window_days:
            hearts = meta.get("wish_lists_count") or 0
            tier = (meta.get("avatar_compat") or {}).get("tier")
            if args.window == "365d" and hearts >= EVERGREEN_MIN_HEARTS and (not args.avatar or tier == "native"):
                meta["is_evergreen"] = True
            else:
                continue

        sub = meta.get("shop_subdomain")
        if sub and isinstance(meta.get("wish_lists_count"), int):
            shop_hearts_acc.setdefault(sub, []).append(meta["wish_lists_count"])
        verified.append(meta)
        time.sleep(0.12)

    mega_shops = {
        sub for sub, hs in shop_hearts_acc.items()
        if hs and (sum(hs) / len(hs)) >= args.mega_shop_hearts
    }
    for meta in verified:
        if meta.get("shop_subdomain") in mega_shops:
            pool[meta["id"]]["hub_penalty"] = 0.75

    ranked = compute_bucket_scores_and_partition(
        verified,
        pool,
        index_data["seen_items"],
        top_total=args.top,
        window_mode=args.window,
        niche_min_hearts=args.min_hearts,
        rising_min_velocity=args.min_velocity,
    )
    ranked["seeds"] = seed_ids
    ranked["scanned_shops"] = scanned_shops
    ranked["mega_shops_penalized"] = sorted(mega_shops)
    ranked["discovered_shop_edges"] = shop_edges
    return ranked


def cmd_shop(args: argparse.Namespace) -> dict[str, Any]:
    """Query a single BOOTH shop directly with an optional topic keyword and page."""
    cookie_header = load_cookie_header(args.cookies)
    sub = extract_shop_subdomain(args.shop) or args.shop.strip().lower()
    params: list[tuple[str, str]] = []
    if args.query.strip():
        params.append(("q", args.query.strip()))
    if args.page > 1:
        params.append(("page", str(args.page)))
    qs = f"?{urllib.parse.urlencode(params)}" if params else ""
    url = f"https://{sub}.booth.pm/items{qs}"
    page_html = fetch_page(url, cookie_header, use_playwright=args.playwright)
    items = parse_item_cards_from_html(page_html, limit=args.limit)
    fallback_unfiltered = False
    if not items and args.query.strip() and getattr(args, "fallback_list", False):
        fb_params = [("page", str(args.page))] if args.page > 1 else []
        fb_qs = f"?{urllib.parse.urlencode(fb_params)}" if fb_params else ""
        fb_url = f"https://{sub}.booth.pm/items{fb_qs}"
        fb_html = fetch_page(fb_url, cookie_header, use_playwright=args.playwright)
        items = parse_item_cards_from_html(fb_html, limit=args.limit)
        url = fb_url
        fallback_unfiltered = True
    return {
        "shop_subdomain": sub,
        "url": url,
        "fallback_unfiltered": fallback_unfiltered,
        "count": len(items),
        "items": items,
    }


def cmd_related(args: argparse.Namespace) -> dict[str, Any]:
    cookie_header = load_cookie_header(args.cookies)
    item_id = extract_item_id(args.target)
    url = f"https://booth.pm/ja/items/{item_id}"
    page_html = fetch_page(url, cookie_header, use_playwright=args.playwright)
    items = parse_item_cards_from_html(page_html, limit=args.limit, exclude_ids={item_id})
    shops = parse_related_shops_from_html(page_html, limit=10)
    return {"seed_id": item_id, "url": url, "count": len(items), "items": items, "related_shops": shops}


def cmd_home(args: argparse.Namespace) -> dict[str, Any]:
    cookie_header = load_cookie_header(args.cookies)
    url = "https://booth.pm/ja"
    page_html = fetch_page(url, cookie_header, use_playwright=args.playwright)
    items = parse_item_cards_from_html(page_html, limit=args.limit)
    return {
        "url": url,
        "authenticated": bool(cookie_header),
        "count": len(items),
        "items": items,
    }


def cmd_parse_json(args: argparse.Namespace) -> dict[str, Any]:
    raw = json.loads(Path(args.file).read_text(encoding="utf-8"))
    if isinstance(raw, list):
        return {"items": [clean_item_json(x, target_avatar=args.avatar) for x in raw]}
    return {"items": [clean_item_json(raw, target_avatar=args.avatar)]}


def _extract_candidate_rows_from_json(raw: Any, slot: str | None = None) -> list[dict[str, Any]]:
    """Extract (id, similarity, source) rows from VRCSeeker or booth_fetch JSON outputs."""
    rows: list[dict[str, Any]] = []
    if isinstance(raw, dict):
        # VRCSeeker decompose / normalized point output has `slots: {clothing, hair, accessories}`
        if isinstance(raw.get("slots"), dict):
            if slot and slot in raw["slots"]:
                rows.extend(raw["slots"][slot])
            else:
                for s_items in raw["slots"].values():
                    if isinstance(s_items, list):
                        rows.extend(s_items)
        # Raw VRCSeeker `decompose_search_point` or `decompose` output with `parts: [{pool, hits}]`
        elif isinstance(raw.get("parts"), list):
            for part in raw["parts"]:
                if not isinstance(part, dict):
                    continue
                pool = part.get("pool")
                if slot and pool and pool != slot:
                    continue
                hits = part.get("hits") or part.get("items") or []
                if isinstance(hits, list):
                    rows.extend(hits)
        elif isinstance(raw.get("buckets"), dict):
            for b_name in ("mainstream", "niche_gems", "rising_or_cross_avatar"):
                rows.extend(raw["buckets"].get(b_name) or [])
        elif isinstance(raw.get("items"), list):
            rows.extend(raw["items"])
        elif isinstance(raw.get("results"), list):
            rows.extend(raw["results"])
    elif isinstance(raw, list):
        rows.extend(raw)
    return [r for r in rows if isinstance(r, dict)]


def cmd_verify_ids(args: argparse.Namespace) -> dict[str, Any]:
    """Batch-verify VRCSeeker/Lens or manual BOOTH IDs concurrently with avatar-base filtering & ranking."""
    cookie_header = load_cookie_header(args.cookies)
    index_data = load_curated_index(args.index)
    bl_items = index_data["blacklist_items"]
    bl_shops = index_data["blacklist_shops"]
    seen_items = index_data["seen_items"]

    sim_map: dict[str, float] = {}
    src_map: dict[str, set[str]] = {}
    ordered_ids: list[str] = []
    seen_order: set[str] = set()

    def _register(raw_id: Any, sim: float | None = None, src: str = "manual") -> None:
        if not raw_id:
            return
        try:
            cid = extract_item_id(str(raw_id))
        except ValueError:
            return
        if cid in bl_items:
            return
        if cid not in seen_order:
            seen_order.add(cid)
            ordered_ids.append(cid)
        if isinstance(sim, (int, float)):
            if cid not in sim_map or float(sim) > sim_map[cid]:
                sim_map[cid] = float(sim)
        src_map.setdefault(cid, set()).add(src)

    if args.ids:
        for tok in args.ids.split(","):
            if tok.strip():
                _register(tok.strip(), src="manual_ids")

    for jf in args.from_json or []:
        raw = json.loads(Path(jf).read_text(encoding="utf-8"))
        for row in _extract_candidate_rows_from_json(raw, slot=args.slot):
            rid = row.get("item_id") or row.get("id") or row.get("url")
            sim = row.get("similarity")
            if sim is None and isinstance(row.get("score"), (int, float)) and 0.0 <= float(row["score"]) <= 1.0:
                sim = float(row["score"])
            _register(rid, sim=sim, src=row.get("vrcseeker_source") or Path(jf).stem)

    target_ids = ordered_ids[: args.limit]
    metas, errors = fetch_items_concurrent(
        target_ids,
        cookie_header=cookie_header,
        target_avatar=args.avatar,
        max_workers=DEFAULT_VERIFY_WORKERS,
    )

    resolved_cat = resolve_category(args.category) if args.category else None
    verified: list[dict[str, Any]] = []
    dropped = {"avatar_base": 0, "unavailable": 0, "adult": 0, "junk": 0, "category": 0, "blacklist_shop": 0}

    for meta in metas:
        cat = meta.get("category") or ""
        if not args.keep_avatars and cat == "3Dキャラクター":
            dropped["avatar_base"] += 1
            continue
        if meta.get("is_end_of_sale") or meta.get("is_sold_out"):
            dropped["unavailable"] += 1
            continue
        if meta.get("is_adult") and not args.adult:
            dropped["adult"] += 1
            continue
        if meta.get("is_junk"):
            dropped["junk"] += 1
            continue
        if meta.get("shop_subdomain") and meta["shop_subdomain"] in bl_shops:
            dropped["blacklist_shop"] += 1
            continue
        if resolved_cat and cat and cat != resolved_cat:
            dropped["category"] += 1
            continue
        verified.append(meta)

    max_hearts = max([m.get("wish_lists_count") or 0 for m in verified] or [1])
    for idx, m in enumerate(verified):
        cid = m["id"]
        s_rel = sim_map.get(cid, round(max(0.35, 1.0 - idx * 0.03), 3))
        s_qual = float(m.get("quality_score", 0.0))
        s_compat = float((m.get("avatar_compat") or {}).get("score", 0.3))
        hearts = m.get("wish_lists_count") or 0
        s_rep = math.log1p(hearts) / math.log1p(max_hearts) if max_hearts > 0 else 0.0
        seen_pen = SEEN_SOFT_ROTATION_FACTOR if cid in seen_items else 1.0
        score = (0.50 * s_rel + 0.15 * s_qual + 0.20 * s_compat + 0.15 * s_rep) * seen_pen
        m["sources"] = sorted(src_map.get(cid, set()))
        m["lens_similarity"] = sim_map.get(cid)
        m["seen_before"] = cid in seen_items
        m["final_score"] = round(score, 4)

    verified.sort(key=lambda x: x["final_score"], reverse=True)
    return {
        "ok": True,
        "avatar": args.avatar,
        "category": resolved_cat,
        "slot": args.slot,
        "checked": len(target_ids),
        "count": len(verified),
        "dropped": dropped,
        "errors": errors,
        "items": verified[: args.top],
    }


def cmd_contact_sheet(args: argparse.Namespace) -> dict[str, Any]:
    """Generate a numbered, metadata-annotated Contact Sheet PNG for low-cost visual vetting & browsing."""
    try:
        from PIL import Image, ImageDraw
    except ImportError as exc:
        raise RuntimeError("Pillow is required for contact-sheet: pip install pillow") from exc

    raw = json.loads(Path(args.from_json).read_text(encoding="utf-8"))
    items = _extract_candidate_rows_from_json(raw, slot=args.slot)[: args.max_items]
    if not items:
        return {"ok": False, "error": "no_items_to_render"}

    def _thumb_url(it: dict[str, Any]) -> str | None:
        thumbs = it.get("thumbnails")
        if isinstance(thumbs, list) and thumbs:
            return thumbs[0]
        return it.get("image_url")

    def _dl_one(it: dict[str, Any]) -> Image.Image | None:
        u = _thumb_url(it)
        if not u:
            return None
        try:
            raw_b, _ = download_image_bytes(u, timeout=15)
            return Image.open(io.BytesIO(raw_b)).convert("RGB")
        except Exception:
            return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        imgs = list(ex.map(_dl_one, items))

    cols = max(1, min(args.cols, len(items)))
    rows = (len(items) + cols - 1) // cols
    thumb = args.thumb_size
    pad = 12
    header_h = 38
    label_h = 54

    w = cols * (thumb + pad) + pad
    h = header_h + rows * (thumb + label_h + pad) + pad
    sheet = Image.new("RGB", (w, h), (246, 248, 251))
    draw = ImageDraw.Draw(sheet)

    title = args.title or f"BOOTH Contact Sheet ({len(items)} items)"
    draw.text((pad, 10), title.encode("ascii", "replace").decode("ascii"), fill=(22, 26, 34))

    badge_colors = {
        "native": ((22, 130, 68), "NATIVE"),
        "mochifitter_hot": ((194, 120, 3), "MOCHI"),
        "universal_texture": ((29, 100, 190), "UNIV-UV"),
        "uv_mismatch": ((185, 38, 38), "UV-DIFF"),
        "other": ((140, 60, 60), "OTHER"),
        "unknown": ((110, 115, 125), "CHECK"),
    }

    rendered_entries = []
    for idx, (it, im) in enumerate(zip(items, imgs), start=1):
        r, c = divmod(idx - 1, cols)
        x = pad + c * (thumb + pad)
        y = header_h + r * (thumb + label_h + pad)

        # Card background
        draw.rectangle([x - 2, y - 2, x + thumb + 2, y + thumb + label_h], fill=(255, 255, 255), outline=(224, 228, 235))
        if im is not None:
            im_copy = im.copy()
            im_copy.thumbnail((thumb, thumb), Image.Resampling.LANCZOS)
            sheet.paste(im_copy, (x + (thumb - im_copy.width) // 2, y + (thumb - im_copy.height) // 2))
        else:
            draw.text((x + 12, y + thumb // 2 - 6), "IMAGE UNAVAILABLE", fill=(180, 50, 50))

        # Top-left index pill
        draw.rectangle([x, y, x + 36, y + 22], fill=(20, 24, 33))
        draw.text((x + 8, y + 5), f"#{idx}", fill=(255, 255, 255))

        # Top-right compat badge
        tier = ((it.get("avatar_compat") or {}).get("tier") or "unknown")
        bg_col, tag_txt = badge_colors.get(tier, ((110, 115, 125), tier[:7].upper()))
        bw = max(56, len(tag_txt) * 7 + 12)
        draw.rectangle([x + thumb - bw, y, x + thumb, y + 22], fill=bg_col)
        draw.text((x + thumb - bw + 6, y + 5), tag_txt, fill=(255, 255, 255))

        iid = str(it.get("id") or it.get("item_id") or "?")
        price = it.get("target_avatar_price_jpy")
        if price is None:
            price = it.get("price_min_jpy")
        price_str = "FREE" if price == 0 else (f"{price} JPY" if isinstance(price, int) else "? JPY")
        hearts = it.get("wish_lists_count")
        if hearts is None:
            hearts = it.get("hearts")
        h_str = f"H:{hearts}" if isinstance(hearts, int) else "H:?"
        score = it.get("final_score")
        if score is None:
            score = it.get("lens_similarity") or it.get("score")
        sc_str = f"S:{float(score):.2f}" if isinstance(score, (int, float)) else ""

        draw.text((x + 6, y + thumb + 6), f"ID:{iid}  {price_str}", fill=(20, 24, 33))
        draw.text((x + 6, y + thumb + 24), f"{h_str}  {sc_str}", fill=(75, 85, 105))
        safe_title = (it.get("name") or "").encode("ascii", "ignore").decode("ascii").strip()[:28]
        draw.text((x + 6, y + thumb + 39), safe_title or f"booth/{iid}", fill=(115, 122, 135))

        rendered_entries.append({
            "index": idx,
            "id": iid,
            "name": it.get("name"),
            "price_jpy": price,
            "hearts": hearts,
            "compat_tier": tier,
            "url": it.get("url") or f"https://booth.pm/ja/items/{iid}",
        })

    out_path = Path(args.out).expanduser().resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, format="PNG")
    return {
        "ok": True,
        "contact_sheet": str(out_path),
        "uri": out_path.as_uri(),
        "count": len(rendered_entries),
        "items": rendered_entries,
    }


def cmd_index_update(args: argparse.Namespace) -> dict[str, Any]:
    """Create or atomically update local vrc_curated_index.json (seen_items, items, shops, blacklists)."""
    idx_path = Path(args.index).expanduser().resolve()
    today = dt.date.today().isoformat()
    if idx_path.is_file():
        data = json.loads(idx_path.read_text(encoding="utf-8"))
    else:
        tpl_path = Path(__file__).resolve().parent.parent / "assets" / "curated-index-template.json"
        if tpl_path.is_file():
            data = json.loads(tpl_path.read_text(encoding="utf-8"))
            data.pop("_example_entry", None)
        else:
            data = {
                "schema_version": 2,
                "updated_at": today,
                "owned_avatars": [],
                "favorite_shops": [],
                "shops": {},
                "blacklist_shops": [],
                "blacklist_items": [],
                "seen_items": {},
                "items": [],
            }

    data["schema_version"] = 2
    data["updated_at"] = today
    seen_map = data.setdefault("seen_items", {})
    shops_map = data.setdefault("shops", {})
    items_list = data.setdefault("items", [])
    bl_items = set(str(x) for x in data.setdefault("blacklist_items", []))
    bl_shops = set(str(x).lower() for x in data.setdefault("blacklist_shops", []))

    updated_counts = {"seen": 0, "approved": 0, "rejected": 0, "blacklist_shops": 0}

    if args.seen:
        for tok in args.seen.split(","):
            if not tok.strip():
                continue
            iid = extract_item_id(tok.strip())
            prev = seen_map.get(iid) or {}
            seen_map[iid] = {
                "last_shown_at": today,
                "times_shown": int(prev.get("times_shown", 0)) + 1,
                "status": prev.get("status", "seen"),
            }
            updated_counts["seen"] += 1

    if args.reject:
        for tok in args.reject.split(","):
            if not tok.strip():
                continue
            iid = extract_item_id(tok.strip())
            bl_items.add(iid)
            seen_map[iid] = {"last_shown_at": today, "times_shown": int((seen_map.get(iid) or {}).get("times_shown", 0)) + 1, "status": "rejected"}
            updated_counts["rejected"] += 1

    if args.blacklist_shop:
        for tok in args.blacklist_shop.split(","):
            sub = extract_shop_subdomain(tok.strip()) or tok.strip().lower()
            if sub:
                bl_shops.add(sub)
                updated_counts["blacklist_shops"] += 1

    if args.approved_json:
        raw = json.loads(Path(args.approved_json).read_text(encoding="utf-8"))
        rows = _extract_candidate_rows_from_json(raw)
        existing_by_id = {str(x.get("booth_id")): x for x in items_list if isinstance(x, dict) and x.get("booth_id")}
        for row in rows:
            iid = str(row.get("id") or row.get("item_id") or "")
            if not iid:
                continue
            entry = {
                "booth_id": iid,
                "name_jp": row.get("name"),
                "slot": args.slot or row.get("category") or "outfit",
                "shop_name": row.get("shop_name"),
                "price_jpy": row.get("target_avatar_price_jpy") if row.get("target_avatar_price_jpy") is not None else row.get("price_min_jpy"),
                "wish_lists_count": row.get("wish_lists_count"),
                "published_at": row.get("published_at"),
                "status": "approved",
                "compat_tier": (row.get("avatar_compat") or {}).get("tier"),
                "tags": (row.get("shader_hints") or []) + (row.get("gimmick_hints") or []),
                "updated_at": today,
            }
            existing_by_id[iid] = entry
            seen_map[iid] = {"last_shown_at": today, "times_shown": int((seen_map.get(iid) or {}).get("times_shown", 0)) + 1, "status": "approved"}
            sub = row.get("shop_subdomain")
            if sub:
                sh = shops_map.setdefault(sub, {
                    "shop_name": row.get("shop_name") or sub,
                    "shop_url": row.get("shop_url") or f"https://{sub}.booth.pm/",
                    "tier": "curated",
                    "last_crawled_at": today,
                })
                sh["last_crawled_at"] = today
            updated_counts["approved"] += 1
        data["items"] = list(existing_by_id.values())

    data["blacklist_items"] = sorted(bl_items)
    data["blacklist_shops"] = sorted(bl_shops)
    idx_path.parent.mkdir(parents=True, exist_ok=True)
    idx_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "index_path": str(idx_path), "updated": updated_counts}


def cmd_manifest_init(args: argparse.Namespace) -> dict[str, Any]:
    """Generate a machine-readable assembly_manifest.json skeleton from verified BOOTH IDs."""
    cookie_header = load_cookie_header(args.cookies)
    slot_inputs: list[tuple[str, str]] = []
    for slot_name, val in (
        ("outfit", args.outfit),
        ("hair", args.hair),
        ("eyes", args.eyes),
        ("makeup", args.makeup),
    ):
        if val:
            slot_inputs.append((slot_name, extract_item_id(val)))
    if args.accessories:
        for tok in args.accessories.split(","):
            if tok.strip():
                slot_inputs.append(("accessory", extract_item_id(tok.strip())))

    unique_ids = list(dict.fromkeys(iid for _, iid in slot_inputs))
    metas, errors = fetch_items_concurrent(unique_ids, cookie_header=cookie_header, target_avatar=args.avatar)
    meta_map = {m["id"]: m for m in metas}

    # Resolve avatar base booth_id from anchor_index.json if available
    avatar_booth_id = None
    idx_file = Path(__file__).resolve().parent.parent / "assets" / "anchors" / "anchor_index.json"
    if idx_file.is_file():
        a_data = json.loads(idx_file.read_text(encoding="utf-8")).get("anchors") or {}
        av_entry = a_data.get(args.avatar.strip().lower())
        if isinstance(av_entry, dict):
            avatar_booth_id = av_entry.get("booth_id")

    assets_entries = []
    total_jpy = 0
    for slot_name, iid in slot_inputs:
        m = meta_map.get(iid)
        if not m:
            continue
        price = m.get("target_avatar_price_jpy") if m.get("target_avatar_price_jpy") is not None else (m.get("price_min_jpy") or 0)
        if isinstance(price, int):
            total_jpy += price
        tier = (m.get("avatar_compat") or {}).get("tier") or "unknown"
        known_av = (m.get("supported_avatars") or {}).get("known_avatars_matched") or []
        assets_entries.append({
            "slot": slot_name,
            "booth_id": iid,
            "name_jp": m.get("name"),
            "shop_name": m.get("shop_name"),
            "url": m.get("url"),
            "purchase_variation": m.get("target_avatar_variation") or (m["variations"][0]["name"] if m.get("variations") else None),
            "price_jpy": price,
            "fit_method": "native" if tier in ("native", "universal_texture") else ("mochifitter" if tier == "mochifitter_hot" else "manual_check"),
            "mochifitter_source_avatar": known_av[0] if (tier == "mochifitter_hot" and known_av) else None,
            "shader_hints": m.get("shader_hints") or [],
            "recolor_files": m.get("recolor_file_hints") or [],
            "modular_avatar": "Modular Avatar" in (m.get("gimmick_hints") or []),
            "target_color_hex": None,
            "notes": "",
        })

    manifest = {
        "schema_version": 1,
        "generated_at": dt.date.today().isoformat(),
        "persona_title": args.title or f"{args.avatar}_styling",
        "avatar_base": {
            "slug": args.avatar.strip().lower(),
            "jp_name": AVATAR_JP_MAP.get(args.avatar.strip().lower(), args.avatar),
            "booth_id": avatar_booth_id,
        },
        "estimated_total_jpy": total_jpy,
        "assets": assets_entries,
        "eye_setup": {
            "mode": "path_a_booth_texture",
            "heterochromia": False,
            "left_eye_hex": None,
            "right_eye_hex": None,
            "notes": "",
        },
        "unity_assembly_notes": {
            "hide_base_meshes": ["default_outfit", "default_hair"],
            "shader_target": "lilToon",
            "physbone_checks": [],
        },
        "verify_errors": errors,
    }

    if args.out:
        out_p = Path(args.out).expanduser().resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"ok": True, "manifest_path": str(out_p), "estimated_total_jpy": total_jpy, "assets_count": len(assets_entries)}
    return manifest


def format_summary(command: str, output: dict[str, Any]) -> str:
    """Format a compact one-line-per-item summary for terminal inspection."""
    rows = _extract_candidate_rows_from_json(output)
    lines: list[str] = [f"[{command}] count={len(rows)}"]
    if output.get("fallback_unfiltered"):
        lines[0] += " (fallback_unfiltered=True)"
    if isinstance(output.get("gallery_sheet"), dict) and output["gallery_sheet"].get("ok"):
        lines.append(f"  gallery_sheet: {output['gallery_sheet']['path']} ({output['gallery_sheet']['count']} imgs)")
    for idx, it in enumerate(rows, start=1):
        iid = it.get("id") or it.get("item_id") or "?"
        price = it.get("target_avatar_price_jpy")
        if price is None:
            price = it.get("price_min_jpy")
        if price is None:
            price = it.get("price_jpy")
        price_s = f"JPY {price}" if price is not None else "-"
        hearts = it.get("wish_lists_count")
        h_s = f"H:{hearts}" if hearts is not None else ""
        tier = ((it.get("avatar_compat") or {}).get("tier") or "")
        var = it.get("target_avatar_variation") or ""
        name = str(it.get("name") or it.get("title") or "")[:52]
        parts = [f"  {idx:02d}. {iid}", price_s]
        if h_s:
            parts.append(h_s)
        if tier:
            parts.append(tier)
        if var:
            parts.append(f"[{var[:24]}]")
        if name:
            parts.append(name)
        lines.append(" | ".join(parts))
    errs = output.get("errors") or output.get("verify_errors") or []
    if errs:
        lines.append(f"  errors ({len(errs)}): {errs[:3]}")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--cookies", default=argparse.SUPPRESS, help="Path to Netscape cookies.txt, raw cookie file, or raw Cookie header string (or set BOOTH_COOKIE).")
    common.add_argument("-o", "--output", default=argparse.SUPPRESS, help="Optional file path to write UTF-8 JSON output directly.")
    common.add_argument("--summary", action="store_true", default=argparse.SUPPRESS, help="Print compact one-line-per-item summary to stdout.")

    parser = argparse.ArgumentParser(
        description="Lightweight BOOTH JSON, concurrent hybrid discovery, Contact Sheet, and manifest fetcher."
    )
    parser.add_argument(
        "--cookies",
        default=None,
        help="Path to Netscape cookies.txt, raw cookie file, or raw Cookie header string (or set BOOTH_COOKIE).",
    )
    parser.add_argument(
        "-o", "--output",
        default=None,
        help="Optional file path to write UTF-8 JSON output directly (avoids Windows PowerShell pipe encoding issues).",
    )
    parser.add_argument(
        "--summary",
        action="store_true",
        default=False,
        help="Print compact one-line-per-item summary to stdout.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_item = sub.add_parser("item", parents=[common], help="Fetch clean details via official /ja/items/{id}.json API.")
    p_item.add_argument("targets", nargs="+", help="One or more BOOTH item IDs or URLs.")
    p_item.add_argument("--avatar", help="Optional target avatar slug for compatibility scoring.")
    p_item.add_argument("--full-description", action="store_true", help="Include untruncated full Japanese description in output.")
    p_item.add_argument("--gallery-sheet", help="Optional PNG path to render all product images with index numbers.")
    p_item.set_defaults(func=cmd_item)

    p_dl = sub.add_parser("download", parents=[common], help="Download shortlisted BOOTH item images to a local temp directory.")
    p_dl.add_argument("--ids", required=True, help=f"Comma-separated BOOTH item IDs or URLs (shortlist only, max {MAX_DOWNLOAD_ITEMS}).")
    p_dl.add_argument("--out", required=True, help="Output directory for downloaded images.")
    p_dl.add_argument("--max-per-item", type=int, default=3, help=f"Max images to download per item (1-{MAX_IMAGES_PER_ITEM}, default 3).")
    p_dl.add_argument("--indices", help="Optional comma-separated 0-based image indices to download (e.g. 0,14,15).")
    p_dl.set_defaults(func=cmd_download)

    p_search = sub.add_parser("search", parents=[common], help="Search BOOTH with 3D category routing, pagination, and except_words[].")
    p_search.add_argument("query", nargs="?", default="", help="Search query (prefer Japanese/English BOOTH keywords).")
    p_search.add_argument("--category", help="3D category or alias (e.g. 3D衣装/衣装, 3D髪型/发型, 3D靴, 3D装飾品, 3Dテクスチャ, 3Dキャラクター).")
    p_search.add_argument("--avatar", help="Avatar slug or JP name to auto-bind '<JP>対応'.")
    p_search.add_argument("--exclude", help="Comma-separated extra words to pass via except_words[].")
    p_search.add_argument("--no-default-exclude", action="store_true", help="Disable default VRoid/立ち絵/TRPG exclusion.")
    p_search.add_argument("--tag", action="append", help="Optional exact BOOTH tag filter (repeatable, AND logic).")
    p_search.add_argument("--sort", default="popular", choices=["new", "popular", "wish_lists", "price_asc", "price_desc"])
    p_search.add_argument("--page", type=int, default=1, help="Starting page number (default 1).")
    p_search.add_argument("--max-pages", type=int, default=1, help="Max pages to scan (1-5, default 1).")
    p_search.add_argument("--adult", action="store_true", help="Include R-18 items (off by default).")
    p_search.add_argument("--limit", type=int, default=24)
    p_search.add_argument("--playwright", action="store_true", help="Use headless Playwright for JS-rendered results.")
    p_search.set_defaults(func=cmd_search)

    p_disc = sub.add_parser("discover", parents=[common], help="Stage 1 hybrid time-windowed dual-track search with 40/40/20 bucketing.")
    p_disc.add_argument("query", nargs="?", default="", help="Japanese/English BOOTH search keyword.")
    p_disc.add_argument("--category", default="3D衣装", help="3D category or alias (default 3D衣装).")
    p_disc.add_argument("--avatar", help="Target avatar slug (enables dual-track native + unbound MochiFitter recall).")
    p_disc.add_argument("--window", default="hybrid", choices=["hybrid", "7d", "30d", "180d", "365d", "all"],
                        help="Time window: hybrid (365d main + 30d rising), 7d, 30d, 180d, 365d, or all.")
    p_disc.add_argument("--max-pages", type=int, default=5, help="Max pages per track (1-5, default 5).")
    p_disc.add_argument("--lens-json", help="Optional path to BOOTH Lens MCP JSON output to fuse.")
    p_disc.add_argument("--index", help="Optional path to vrc_curated_index.json for seen rotation & blacklists.")
    p_disc.add_argument("--top", type=int, default=12, help="Total paid items across 40/40/20 buckets (default 12).")
    p_disc.add_argument("--verify-limit", type=int, default=36, help="Max raw candidates to verify via item JSON (default 36).")
    p_disc.add_argument("--min-hearts", type=int, default=NICHE_MIN_HEARTS, help=f"Anti-Trash Floor min hearts for niche/mainstream (default {NICHE_MIN_HEARTS}).")
    p_disc.add_argument("--min-velocity", type=float, default=RISING_MIN_VELOCITY, help=f"Anti-Trash Floor min wishlists/day for rising bucket (default {RISING_MIN_VELOCITY}).")
    p_disc.add_argument("--exclude", help="Comma-separated extra except_words[].")
    p_disc.add_argument("--no-default-exclude", action="store_true", help="Disable default VRoid/立ち絵/TRPG exclusion.")
    p_disc.add_argument("--tag", action="append", help="Optional exact BOOTH tag filter.")
    p_disc.add_argument("--adult", action="store_true", help="Include R-18 items.")
    p_disc.add_argument("--playwright", action="store_true", help="Use headless Playwright.")
    p_disc.set_defaults(func=cmd_discover)

    p_exp = sub.add_parser("expand", parents=[common], help="Deprecated static 2-hop crawler (see ADR-0004).")
    p_exp.add_argument("--seeds", required=True, help="Comma-separated 1-5 mid-tier seed BOOTH item IDs or URLs.")
    p_exp.add_argument("--query", default="", help="Topic guard keyword for Hop 2 shop search (e.g. ワンピース).")
    p_exp.add_argument("--category", default="3D衣装", help="Topic guard 3D category (default 3D衣装).")
    p_exp.add_argument("--avatar", help="Target avatar slug for compatibility scoring.")
    p_exp.add_argument("--window", default="365d", choices=["7d", "30d", "180d", "365d", "all"])
    p_exp.add_argument("--max-shops", type=int, default=5, help="Max related shops to crawl in Hop 2 (default 5).")
    p_exp.add_argument("--per-shop-limit", type=int, default=10, help="Max cards per shop in Hop 2 (default 10).")
    p_exp.add_argument("--mega-shop-hearts", type=int, default=3000, help="Avg hearts threshold for mega-shop hub penalty.")
    p_exp.add_argument("--top", type=int, default=12, help="Total output items (default 12).")
    p_exp.add_argument("--verify-limit", type=int, default=30, help="Max candidates to verify via item JSON (default 30).")
    p_exp.add_argument("--min-hearts", type=int, default=NICHE_MIN_HEARTS, help=f"Anti-Trash Floor min hearts for niche/mainstream (default {NICHE_MIN_HEARTS}).")
    p_exp.add_argument("--min-velocity", type=float, default=RISING_MIN_VELOCITY, help=f"Anti-Trash Floor min wishlists/day for rising bucket (default {RISING_MIN_VELOCITY}).")
    p_exp.add_argument("--index", help="Optional path to vrc_curated_index.json.")
    p_exp.add_argument("--playwright", action="store_true", help="Use headless Playwright (recommended for JS carousels).")
    p_exp.set_defaults(func=cmd_expand)

    p_shop = sub.add_parser("shop", parents=[common], help="Search inside a specific BOOTH shop by subdomain or URL.")
    p_shop.add_argument("shop", help="Shop subdomain (e.g. example-shop) or shop URL (https://example-shop.booth.pm/).")
    p_shop.add_argument("query", nargs="?", default="", help="Optional keyword filter inside the shop.")
    p_shop.add_argument("--page", type=int, default=1)
    p_shop.add_argument("--limit", type=int, default=24)
    p_shop.add_argument("--fallback-list", action="store_true", help="If keyword query returns 0 items, fetch the unfiltered shop listing.")
    p_shop.add_argument("--playwright", action="store_true")
    p_shop.set_defaults(func=cmd_shop)

    p_rel = sub.add_parser("related", parents=[common], help="Extract recommended/similar items and related shops from a seed BOOTH item page.")
    p_rel.add_argument("target", help="Seed BOOTH item ID or URL.")
    p_rel.add_argument("--limit", type=int, default=12)
    p_rel.add_argument("--playwright", action="store_true", help="Use headless Playwright for JS-rendered carousels.")
    p_rel.set_defaults(func=cmd_related)

    p_home = sub.add_parser("home", parents=[common], help="Fetch BOOTH home/personalized recommendations using local cookies.")
    p_home.add_argument("--limit", type=int, default=16)
    p_home.add_argument("--playwright", action="store_true", help="Use headless Playwright for JS-rendered carousels.")
    p_home.set_defaults(func=cmd_home)

    p_parse = sub.add_parser("parse-json", parents=[common], help="Clean an offline BOOTH item JSON file.")
    p_parse.add_argument("file", help="Path to a local BOOTH JSON file.")
    p_parse.add_argument("--avatar", help="Optional target avatar slug for compatibility scoring.")
    p_parse.set_defaults(func=cmd_parse_json)

    p_ver = sub.add_parser("verify-ids", parents=[common], help="Concurrently verify VRCSeeker or manual BOOTH IDs, filter avatar bases/sold-out, and rank.")
    p_ver.add_argument("--ids", help="Comma-separated BOOTH item IDs or URLs.")
    p_ver.add_argument("--from-json", action="append", help="VRCSeeker or booth_fetch JSON file(s) to extract IDs from (repeatable).")
    p_ver.add_argument("--slot", choices=["clothing", "hair", "accessories"], help="Optional slot filter when reading VRCSeeker decompose JSON.")
    p_ver.add_argument("--avatar", help="Target avatar slug for variation-verified native/MochiFitter scoring.")
    p_ver.add_argument("--category", help="Optional strict BOOTH 3D category filter (e.g. 3D衣装, 3D髪型, 3D装飾品, 3Dテクスチャ).")
    p_ver.add_argument("--keep-avatars", action="store_true", help="Keep 3Dキャラクター items instead of filtering them out.")
    p_ver.add_argument("--adult", action="store_true", help="Include R-18 items.")
    p_ver.add_argument("--index", help="Optional vrc_curated_index.json for blacklists and seen_items soft rotation.")
    p_ver.add_argument("--limit", type=int, default=24, help="Max candidate IDs to verify concurrently (default 24).")
    p_ver.add_argument("--top", type=int, default=12, help="Max ranked items to return (default 12).")
    p_ver.set_defaults(func=cmd_verify_ids)

    p_cs = sub.add_parser("contact-sheet", parents=[common], help="Render a numbered Contact Sheet PNG with prices, hearts, and compat badges.")
    p_cs.add_argument("--from-json", required=True, help="Path to discover / verify-ids / vrcseeker JSON.")
    p_cs.add_argument("--out", required=True, help="Output PNG path.")
    p_cs.add_argument("--slot", choices=["clothing", "hair", "accessories"], help="Optional slot if reading VRCSeeker decompose JSON.")
    p_cs.add_argument("--title", help="Optional ASCII header title.")
    p_cs.add_argument("--max-items", type=int, default=12, help="Max thumbnails to include (default 12).")
    p_cs.add_argument("--cols", type=int, default=4, help="Grid columns (default 4).")
    p_cs.add_argument("--thumb-size", type=int, default=240, help="Thumbnail cell size in px (default 240).")
    p_cs.set_defaults(func=cmd_contact_sheet)

    p_idx = sub.add_parser("index-update", parents=[common], help="Create or update vrc_curated_index.json (seen_items, approved items, blacklists).")
    p_idx.add_argument("--index", required=True, help="Path to vrc_curated_index.json.")
    p_idx.add_argument("--seen", help="Comma-separated BOOTH IDs shown to the user.")
    p_idx.add_argument("--reject", help="Comma-separated BOOTH IDs rejected/blacklisted by the user.")
    p_idx.add_argument("--blacklist-shop", help="Comma-separated shop subdomains/URLs to blacklist.")
    p_idx.add_argument("--approved-json", help="Path to verified JSON whose items should be saved as approved.")
    p_idx.add_argument("--slot", help="Slot label for --approved-json items.")
    p_idx.set_defaults(func=cmd_index_update)

    p_man = sub.add_parser("manifest-init", parents=[common], help="Build a machine-readable assembly_manifest.json from selected BOOTH IDs.")
    p_man.add_argument("--avatar", required=True, help="Target avatar slug (e.g. manuka).")
    p_man.add_argument("--title", help="Persona / styling title.")
    p_man.add_argument("--outfit", help="Selected outfit BOOTH ID or URL.")
    p_man.add_argument("--hair", help="Selected hair BOOTH ID or URL.")
    p_man.add_argument("--eyes", help="Selected eye texture BOOTH ID or URL.")
    p_man.add_argument("--makeup", help="Optional skin/makeup texture BOOTH ID or URL.")
    p_man.add_argument("--accessories", help="Optional comma-separated accessory BOOTH IDs.")
    p_man.add_argument("--out", help="Optional output file path for assembly_manifest.json.")
    p_man.set_defaults(func=cmd_manifest_init)

    return parser


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    parser = build_parser()
    args = parser.parse_args()
    try:
        output = args.func(args)
    except urllib.error.HTTPError as exc:
        print(json.dumps(classify_http_error(exc), ensure_ascii=False), file=sys.stderr)
        return 1
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1
    rendered = json.dumps(output, ensure_ascii=False, indent=2)
    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered, encoding="utf-8")
        if args.summary:
            print(format_summary(args.command, output))
            print(f"(Saved full JSON to {out_path.resolve()})")
    else:
        try:
            print(format_summary(args.command, output) if args.summary else rendered)
        except BrokenPipeError:
            return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
