#!/usr/bin/env python3
"""Direct Streamable-HTTP MCP client for VRCSeeker (ex-BOOTH Lens) with .env support.

Connects directly to https://booth.catlee.fun/mcp/ using VRCSEEKER_API_KEY loaded from
environment variables or a local `.env` file, avoiding host-specific MCP configuration.

Supported subcommands:
  health      Check VRCSeeker service & loaded search pools (clothing/hair/accessories)
  text        Natural-language search (CN/EN/JP) via `search_by_text`
  image       Visual similarity search from a local image file via `search_by_image`
  image-url   Visual similarity search from a public image URL via `search_by_image_url`
  decompose   Whole-outfit decomposition & multi-pool reverse search via `decompose_by_image`
  crop        Follow-up box search using query_id via `decompose_search_crop`
  point       SAM 2 click-point segmentation search via `decompose_search_point`

Key safeguards built in:
- Explicit non-default User-Agent header (avoids Cloudflare 403 on default Python-urllib UA)
- Optional `--filter-avatars` (enabled by default for `clothing` pool) removes full
  `オリジナル3Dモデル` avatar bases that VRCSeeker indexes inside the clothing pool.
- Outputs clean JSON directly consumable by `booth_fetch.py verify-ids` and `discover --lens-json`.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_MCP_URL = "https://booth.catlee.fun/mcp/"
DEFAULT_HEALTH_URL = "https://booth.catlee.fun/api/health"
DEFAULT_USER_AGENT = "vrc-avatar-styling-client/1.0 (https://booth.catlee.fun/)"

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent

AVATAR_BASE_PATTERNS = (
    "オリジナル3dモデル",
    "オリジナル３dモデル",
    "オリジナル3ｄモデル",
    "オリジナル3dアバター",
    "オリジナル３dアバター",
    "original 3d model",
    "original 3d avatar",
    "vrchat向けオリジナル3d",
    "vrchat想定オリジナル3d",
)
AVATAR_BASE_RE = re.compile(
    r"(オリジナル\s*[3３]\s*[dDＤ]\s*(モデル|アバター)|original\s*3d\s*(model|avatar))",
    re.I,
)
# Exclude false positives where an outfit says "オリジナル3Dモデル〇〇対応"
COMPAT_SUFFIX_RE = re.compile(r"(対応|専用|向け衣装|衣装|コーデ|セット|服|ドレス|スーツ|ワンピース)")


def load_dotenv_candidates(explicit_env: str | None = None) -> dict[str, str]:
    """Load key=value pairs from .env without overriding already-set OS env vars."""
    candidates: list[Path] = []
    if explicit_env:
        candidates.append(Path(explicit_env).expanduser().resolve())
    candidates.extend([
        Path.cwd() / ".env",
        SKILL_ROOT / ".env",
        SKILL_ROOT.parent / ".env",
    ])
    loaded: dict[str, str] = {}
    for path in candidates:
        if not path.is_file():
            continue
        try:
            for raw_line in path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if k and k not in loaded:
                    loaded[k] = v
        except OSError:
            continue
    return loaded


def get_config(explicit_env: str | None = None) -> tuple[str, str]:
    dotenv = load_dotenv_candidates(explicit_env)
    api_key = (
        os.environ.get("VRCSEEKER_API_KEY")
        or os.environ.get("BOOTH_LENS_API_KEY")
        or dotenv.get("VRCSEEKER_API_KEY")
        or dotenv.get("BOOTH_LENS_API_KEY")
        or ""
    ).strip()
    mcp_url = (
        os.environ.get("VRCSEEKER_MCP_URL")
        or dotenv.get("VRCSEEKER_MCP_URL")
        or DEFAULT_MCP_URL
    ).strip()
    return api_key, mcp_url


def is_likely_avatar_base(item: dict[str, Any]) -> bool:
    """Detect full avatar bases mixed into VRCSeeker's clothing pool."""
    name = (item.get("name") or item.get("title") or "").strip()
    if not name:
        return False
    low = name.lower()
    if any(p in low for p in AVATAR_BASE_PATTERNS) or AVATAR_BASE_RE.search(name):
        # Keep outfits that explicitly mention 対応/衣装/コーデ alongside an avatar name
        if COMPAT_SUFFIX_RE.search(name):
            return False
        return True
    # Also catch fan/character full 3D models ("3Dモデル「...」" without outfit indicators)
    if re.search(r"3dモデル[「『【]", name, re.I) and not COMPAT_SUFFIX_RE.search(name):
        return True
    return False


def filter_avatar_items(items: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    kept: list[dict[str, Any]] = []
    dropped = 0
    for it in items:
        if is_likely_avatar_base(it):
            dropped += 1
        else:
            kept.append(it)
    return kept, dropped


def parse_mcp_payload(raw: str) -> dict[str, Any]:
    """Parse JSON or SSE (`event: message` / `data: ...`) response from Streamable HTTP MCP."""
    text = raw.strip()
    if text.startswith("{"):
        outer = json.loads(text)
    else:
        objs: list[dict[str, Any]] = []
        for line in text.splitlines():
            if line.startswith("data:"):
                payload = line[5:].strip()
                if payload:
                    try:
                        objs.append(json.loads(payload))
                    except json.JSONDecodeError:
                        pass
        outer = objs[-1] if objs else {"ok": False, "error": "empty_sse_response", "raw": text[:400]}

    if "error" in outer and isinstance(outer["error"], dict):
        return {"ok": False, "mcp_error": outer["error"]}

    result = outer.get("result")
    if isinstance(result, dict):
        if isinstance(result.get("structuredContent"), dict):
            return result["structuredContent"]
        content = result.get("content")
        if isinstance(content, list) and content:
            first = content[0]
            if isinstance(first, dict) and isinstance(first.get("text"), str):
                try:
                    return json.loads(first["text"])
                except json.JSONDecodeError:
                    return {"ok": not result.get("isError", False), "text": first["text"]}
    return outer


def call_mcp_tool(
    tool_name: str,
    arguments: dict[str, Any],
    api_key: str,
    mcp_url: str = DEFAULT_MCP_URL,
    timeout: float = 45.0,
) -> dict[str, Any]:
    if not api_key:
        return {
            "ok": False,
            "error": "missing_api_key",
            "message": (
                "VRCSEEKER_API_KEY is not configured. Copy .env.example to .env and set "
                "VRCSEEKER_API_KEY=bl_live_... (obtainable at https://booth.catlee.fun/)."
            ),
        }

    payload = {
        "jsonrpc": "2.0",
        "id": int(time.time() * 1000) % 1_000_000,
        "method": "tools/call",
        "params": {"name": tool_name, "arguments": arguments},
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "User-Agent": DEFAULT_USER_AGENT,
    }
    t0 = time.perf_counter()
    req = urllib.request.Request(
        mcp_url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
            elapsed = round(time.perf_counter() - t0, 3)
            parsed = parse_mcp_payload(raw)
            if isinstance(parsed, dict):
                parsed.setdefault("client_seconds", elapsed)
            return parsed
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")
        try:
            err_json = json.loads(body)
        except Exception:
            err_json = {"raw": body[:400]}
        return {
            "ok": False,
            "http_status": exc.code,
            "error": err_json.get("error") or f"http_{exc.code}",
            "message": err_json.get("message") or str(exc),
            "client_seconds": round(time.perf_counter() - t0, 3),
        }
    except Exception as exc:
        return {
            "ok": False,
            "error": "network_error",
            "message": str(exc),
            "client_seconds": round(time.perf_counter() - t0, 3),
        }


def encode_image_file(path_str: str, max_side: int = 1024) -> str:
    """Read local image file as base64 JPEG/PNG, optionally downscaling huge images."""
    p = Path(path_str).expanduser().resolve()
    if not p.is_file():
        raise FileNotFoundError(f"Image file not found: {p}")
    raw_bytes = p.read_bytes()
    # Downscale if large and Pillow is available (keeps payload fast and <20MB)
    if len(raw_bytes) > 1_500_000:
        try:
            import io
            from PIL import Image

            with Image.open(io.BytesIO(raw_bytes)) as im:
                im = im.convert("RGB")
                im.thumbnail((max_side, max_side))
                buf = io.BytesIO()
                im.save(buf, format="JPEG", quality=92)
                raw_bytes = buf.getvalue()
        except Exception:
            pass
    return base64.b64encode(raw_bytes).decode("ascii")


def normalize_for_booth_fetch(items: list[dict[str, Any]], source_tag: str) -> list[dict[str, Any]]:
    """Attach normalized `similarity` and `source` fields for `booth_fetch.py` fusion."""
    out: list[dict[str, Any]] = []
    for idx, it in enumerate(items):
        copy = dict(it)
        copy["item_id"] = str(copy.get("item_id") or "")
        # VRCSeeker text scores can be negative logits; map monotonically to (0, 1]
        raw_sc = copy.get("score")
        if isinstance(raw_sc, (int, float)):
            if 0.0 <= raw_sc <= 1.0:
                sim = float(raw_sc)
            else:
                # Rank-preserved sigmoid mapping for negative text scores
                sim = round(1.0 / (1.0 + pow(2.718281828, -float(raw_sc) * 0.5)), 4)
        else:
            sim = round(max(0.1, 1.0 - idx * 0.04), 4)
        copy["similarity"] = sim
        copy["vrcseeker_source"] = source_tag
        out.append(copy)
    return out


def cmd_health(args: argparse.Namespace) -> dict[str, Any]:
    api_key, mcp_url = get_config(args.env_file)
    if api_key:
        res = call_mcp_tool("health", {}, api_key, mcp_url, timeout=15.0)
        res["auth_configured"] = True
        return res
    # Fallback to public /api/health endpoint when no key is set
    try:
        req = urllib.request.Request(DEFAULT_HEALTH_URL, headers={"User-Agent": DEFAULT_USER_AGENT})
        with urllib.request.urlopen(req, timeout=12.0) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
            data["auth_configured"] = False
            data["note"] = "Public health OK, but VRCSEEKER_API_KEY is not set in .env (MCP search disabled)."
            return data
    except Exception as exc:
        return {"ok": False, "auth_configured": False, "error": str(exc)}


def cmd_text(args: argparse.Namespace) -> dict[str, Any]:
    api_key, mcp_url = get_config(args.env_file)
    res = call_mcp_tool(
        "search_by_text",
        {"query": args.query, "pool": args.pool, "top_k": args.top_k},
        api_key,
        mcp_url,
    )
    if res.get("ok") and isinstance(res.get("items"), list):
        items = res["items"]
        dropped = 0
        if args.pool == "clothing" and not args.keep_avatars:
            items, dropped = filter_avatar_items(items)
        res["items"] = normalize_for_booth_fetch(items, f"vrcseeker_text:{args.pool}")
        res["filtered_avatar_bases"] = dropped
        res["total"] = len(res["items"])
    return res


def cmd_image(args: argparse.Namespace) -> dict[str, Any]:
    api_key, mcp_url = get_config(args.env_file)
    b64 = encode_image_file(args.image)
    # Request extra top_k for clothing pool to absorb avatar-base filtering
    req_k = min(50, max(args.top_k, args.top_k + 10)) if (args.pool == "clothing" and not args.keep_avatars) else args.top_k
    res = call_mcp_tool(
        "search_by_image",
        {"image_base64": b64, "pool": args.pool, "top_k": req_k},
        api_key,
        mcp_url,
    )
    if res.get("ok") and isinstance(res.get("items"), list):
        items = res["items"]
        dropped = 0
        if args.pool == "clothing" and not args.keep_avatars:
            items, dropped = filter_avatar_items(items)
        items = items[: args.top_k]
        res["items"] = normalize_for_booth_fetch(items, f"vrcseeker_image:{args.pool}")
        res["filtered_avatar_bases"] = dropped
        res["total"] = len(res["items"])
    return res


def cmd_image_url(args: argparse.Namespace) -> dict[str, Any]:
    api_key, mcp_url = get_config(args.env_file)
    req_k = min(50, max(args.top_k, args.top_k + 10)) if (args.pool == "clothing" and not args.keep_avatars) else args.top_k
    res = call_mcp_tool(
        "search_by_image_url",
        {"image_url": args.url, "pool": args.pool, "top_k": req_k},
        api_key,
        mcp_url,
    )
    if res.get("ok") and isinstance(res.get("items"), list):
        items = res["items"]
        dropped = 0
        if args.pool == "clothing" and not args.keep_avatars:
            items, dropped = filter_avatar_items(items)
        items = items[: args.top_k]
        res["items"] = normalize_for_booth_fetch(items, f"vrcseeker_image_url:{args.pool}")
        res["filtered_avatar_bases"] = dropped
        res["total"] = len(res["items"])
    return res


def cmd_decompose(args: argparse.Namespace) -> dict[str, Any]:
    api_key, mcp_url = get_config(args.env_file)
    b64 = encode_image_file(args.image)
    # Use larger top_k so clothing pool retains plenty of real outfits after filtering avatar bases
    req_k = min(50, max(args.top_k, args.top_k + 12)) if not args.keep_avatars else args.top_k
    res = call_mcp_tool(
        "decompose_by_image",
        {"image_base64": b64, "top_k": req_k, "detail": args.detail},
        api_key,
        mcp_url,
        timeout=60.0,
    )
    if res.get("ok") and isinstance(res.get("parts"), list):
        summary_by_slot: dict[str, list[dict[str, Any]]] = {"clothing": [], "hair": [], "accessories": []}
        seen_by_slot: dict[str, set[str]] = {"clothing": set(), "hair": set(), "accessories": set()}
        total_dropped = 0

        for part in res["parts"]:
            pool = part.get("pool") or "clothing"
            pid = part.get("id") or pool
            hits = part.get("hits") or part.get("items") or []
            dropped = 0
            if pool == "clothing" and not args.keep_avatars:
                hits, dropped = filter_avatar_items(hits)
                total_dropped += dropped
            hits = normalize_for_booth_fetch(hits[: args.top_k], f"vrcseeker_decompose:{pid}")
            part["hits"] = hits
            part["filtered_avatar_bases"] = dropped

            if pool in summary_by_slot:
                for it in hits:
                    iid = str(it.get("item_id") or "")
                    if iid and iid not in seen_by_slot[pool]:
                        seen_by_slot[pool].add(iid)
                        summary_by_slot[pool].append(it)

        res["filtered_avatar_bases_total"] = total_dropped
        res["slots"] = summary_by_slot
    return res


def cmd_crop(args: argparse.Namespace) -> dict[str, Any]:
    api_key, mcp_url = get_config(args.env_file)
    boxes = json.loads(args.boxes_json)
    return call_mcp_tool(
        "decompose_search_crop",
        {"query_id": args.query_id, "boxes": boxes, "top_k": args.top_k},
        api_key,
        mcp_url,
    )


def cmd_point(args: argparse.Namespace) -> dict[str, Any]:
    api_key, mcp_url = get_config(args.env_file)
    req_k = min(50, max(args.top_k, args.top_k + 10)) if (args.pool == "clothing" and not args.keep_avatars) else args.top_k
    res = call_mcp_tool(
        "decompose_search_point",
        {"query_id": args.query_id, "point": [args.x, args.y], "pool": args.pool, "top_k": req_k},
        api_key,
        mcp_url,
    )
    if not res.get("ok"):
        return res

    total_dropped = 0
    flat_items: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    slots: dict[str, list[dict[str, Any]]] = {"clothing": [], "hair": [], "accessories": []}

    if isinstance(res.get("parts"), list):
        for part in res["parts"]:
            pool = part.get("pool") or args.pool
            hits = part.get("hits") or part.get("items") or []
            dropped = 0
            if pool == "clothing" and not args.keep_avatars:
                hits, dropped = filter_avatar_items(hits)
                total_dropped += dropped
            hits = normalize_for_booth_fetch(hits[: args.top_k], f"vrcseeker_point:{pool}")
            part["hits"] = hits
            part["filtered_avatar_bases"] = dropped
            for it in hits:
                iid = str(it.get("item_id") or "")
                if iid and iid not in seen_ids:
                    seen_ids.add(iid)
                    flat_items.append(it)
                    if pool in slots:
                        slots[pool].append(it)
    elif isinstance(res.get("items"), list):
        items = res["items"]
        if args.pool == "clothing" and not args.keep_avatars:
            items, total_dropped = filter_avatar_items(items)
        flat_items = normalize_for_booth_fetch(items[: args.top_k], f"vrcseeker_point:{args.pool}")
        if args.pool in slots:
            slots[args.pool] = list(flat_items)

    res["items"] = flat_items
    res["slots"] = slots
    res["filtered_avatar_bases"] = total_dropped
    res["total"] = len(flat_items)
    return res


def format_summary(command: str, result: dict[str, Any]) -> str:
    """Format a compact one-line-per-hit summary for terminal inspection."""
    if not result.get("ok", True):
        return f"[{command}] ERROR: {result.get('error') or result.get('message') or 'unknown error'}"

    lines: list[str] = []
    if command == "health":
        pools = result.get("pools") or result.get("health") or {}
        lines.append(f"[health] ok=True auth={result.get('authenticated')} pools={list(pools.keys()) if isinstance(pools, dict) else pools}")
        return "\n".join(lines)

    if isinstance(result.get("slots"), dict) and command == "decompose":
        qid = result.get("query_id") or "-"
        lines.append(
            f"[decompose] query_id={qid} filtered_avatars={result.get('filtered_avatar_bases_total', 0)}"
        )
        for slot_name, items in result["slots"].items():
            if not items:
                continue
            lines.append(f"  -- {slot_name} ({len(items)}) --")
            for idx, it in enumerate(items, start=1):
                sim = it.get("similarity")
                sim_s = f"{float(sim):.3f}" if isinstance(sim, (int, float)) else "-"
                price = it.get("price")
                price_s = f"JPY {price}" if price is not None else "-"
                title = str(it.get("title") or it.get("name") or "")[:60]
                lines.append(f"  {idx:02d}. {it.get('item_id')} | sim={sim_s} | {price_s} | {title}")
        return "\n".join(lines)

    items = result.get("items") if isinstance(result.get("items"), list) else []
    qid = result.get("query_id")
    hdr = f"[{command}] count={len(items)}"
    if qid:
        hdr += f" query_id={qid}"
    if "filtered_avatar_bases" in result:
        hdr += f" filtered_avatars={result['filtered_avatar_bases']}"
    lines.append(hdr)
    for idx, it in enumerate(items, start=1):
        sim = it.get("similarity")
        sim_s = f"{float(sim):.3f}" if isinstance(sim, (int, float)) else "-"
        price = it.get("price")
        price_s = f"JPY {price}" if price is not None else "-"
        title = str(it.get("title") or it.get("name") or "")[:60]
        lines.append(f"  {idx:02d}. {it.get('item_id')} | sim={sim_s} | {price_s} | {title}")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--env-file", default=argparse.SUPPRESS, help="Optional explicit path to .env file.")
    common.add_argument("-o", "--output", default=argparse.SUPPRESS, help="Write JSON output to file instead of stdout.")
    common.add_argument("--summary", action="store_true", default=argparse.SUPPRESS, help="Print compact one-line-per-hit summary to stdout.")

    p = argparse.ArgumentParser(
        description="Direct VRCSeeker (ex-BOOTH Lens) Streamable-HTTP MCP client with .env support."
    )
    p.add_argument("--env-file", default=None, help="Optional explicit path to .env file.")
    p.add_argument("-o", "--output", default=None, help="Write JSON output to file instead of stdout.")
    p.add_argument("--summary", action="store_true", default=False, help="Print compact one-line-per-hit summary to stdout.")
    sub = p.add_subparsers(dest="command", required=True)

    sp_h = sub.add_parser("health", parents=[common], help="Check VRCSeeker health & loaded pools.")
    sp_h.set_defaults(func=cmd_health)

    sp_t = sub.add_parser("text", parents=[common], help="Natural-language search (CN/EN/JP).")
    sp_t.add_argument("query", help="Search query (up to 200 chars).")
    sp_t.add_argument("--pool", choices=("clothing", "hair", "accessories"), default="clothing")
    sp_t.add_argument("--top-k", type=int, default=12)
    sp_t.add_argument("--keep-avatars", action="store_true", help="Do not filter out full avatar bases.")
    sp_t.set_defaults(func=cmd_text)

    sp_i = sub.add_parser("image", parents=[common], help="Visual search from a local image file.")
    sp_i.add_argument("image", help="Path to local 3D image.")
    sp_i.add_argument("--pool", choices=("clothing", "hair", "accessories"), default="clothing")
    sp_i.add_argument("--top-k", type=int, default=12)
    sp_i.add_argument("--keep-avatars", action="store_true")
    sp_i.set_defaults(func=cmd_image)

    sp_u = sub.add_parser("image-url", parents=[common], help="Visual neighbor search from a public image URL.")
    sp_u.add_argument("url", help="Public http(s) image URL (e.g., a BOOTH item photo).")
    sp_u.add_argument("--pool", choices=("clothing", "hair", "accessories"), default="clothing")
    sp_u.add_argument("--top-k", type=int, default=12)
    sp_u.add_argument("--keep-avatars", action="store_true")
    sp_u.set_defaults(func=cmd_image_url)

    sp_d = sub.add_parser("decompose", parents=[common], help="Whole-outfit decomposition & multi-pool reverse search.")
    sp_d.add_argument("image", help="Path to 3D Concept Dressing or outfit image.")
    sp_d.add_argument("--detail", choices=("basic", "full"), default="basic")
    sp_d.add_argument("--top-k", type=int, default=12)
    sp_d.add_argument("--keep-avatars", action="store_true")
    sp_d.set_defaults(func=cmd_decompose)

    sp_c = sub.add_parser("crop", parents=[common], help="Follow-up search on specific detail boxes from decompose.")
    sp_c.add_argument("--query-id", required=True)
    sp_c.add_argument("--boxes-json", required=True, help="JSON array of box dicts.")
    sp_c.add_argument("--top-k", type=int, default=12)
    sp_c.set_defaults(func=cmd_crop)

    sp_p = sub.add_parser("point", parents=[common], help="SAM 2 click-point segmentation search from decompose.")
    sp_p.add_argument("--query-id", required=True)
    sp_p.add_argument("--x", type=float, required=True, help="Normalized X (0..1).")
    sp_p.add_argument("--y", type=float, required=True, help="Normalized Y (0..1).")
    sp_p.add_argument("--pool", choices=("clothing", "hair", "accessories"), default="clothing")
    sp_p.add_argument("--top-k", type=int, default=12)
    sp_p.add_argument("--keep-avatars", action="store_true")
    sp_p.set_defaults(func=cmd_point)

    return p


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    parser = build_parser()
    args = parser.parse_args()
    result = args.func(args)
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        out_path = Path(args.output).expanduser().resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
        if args.summary:
            print(format_summary(args.command, result))
            print(f"(Saved full JSON to {out_path})")
        else:
            print(f"Saved VRCSeeker output to {out_path}")
    else:
        try:
            print(format_summary(args.command, result) if args.summary else text)
        except BrokenPipeError:
            return 0
    return 0 if result.get("ok", True) else 1


if __name__ == "__main__":
    raise SystemExit(main())
