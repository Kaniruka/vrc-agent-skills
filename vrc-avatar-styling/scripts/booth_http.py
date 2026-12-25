"""Shared BOOTH HTTP constants and Cloudflare challenge diagnostics."""

from __future__ import annotations

import os
import urllib.error
from typing import Any

USER_AGENT = os.environ.get(
    "BOOTH_USER_AGENT",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36",
)


def classify_http_error(exc: urllib.error.HTTPError) -> dict[str, Any]:
    """Return a structured diagnostic payload distinguishing Cloudflare 403 challenges."""
    headers = getattr(exc, "headers", None)
    cf_mitigated = ""
    cf_ray = ""
    if headers is not None:
        cf_mitigated = str(headers.get("Cf-Mitigated") or headers.get("cf-mitigated") or "").strip().lower()
        cf_ray = str(headers.get("CF-RAY") or headers.get("cf-ray") or "").strip()

    is_cloudflare = exc.code == 403 and (
        "challenge" in cf_mitigated
        or (bool(cf_ray) and str(headers.get("Server") or "").lower().startswith("cloudflare") if headers else False)
    )
    url = str(getattr(exc, "url", "") or "")

    if is_cloudflare:
        payload: dict[str, Any] = {
            "ok": False,
            "error": "cloudflare_challenge",
            "http_status": exc.code,
            "reason": str(exc.reason),
            "url": url,
            "hint": "BOOTH 对当前出口 IP 触发了 Cloudflare 人机验证（Cf-Mitigated: challenge），请切换代理节点后重试，勿尝试绕过验证。",
        }
        if cf_ray:
            payload["cf_ray"] = cf_ray
        return payload

    return {
        "ok": False,
        "error": "http_error",
        "http_status": exc.code,
        "reason": str(exc.reason),
        "url": url,
    }
