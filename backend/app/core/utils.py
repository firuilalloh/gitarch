"""Shared pure utilities for currency formatting, UTC timestamps, and input normalization."""

from __future__ import annotations

import re
from datetime import datetime, timezone

_FILTER_SAFE_RE = re.compile(r"[^A-Za-z0-9\s\-/]")


def format_idr(val: int) -> str:
    """Format an integer Rupiah amount with dot thousand separators (e.g. Rp180.000.000)."""
    return f"Rp{int(val):,}".replace(",", ".")


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def sanitize_price_overrides(overrides: dict[str, int] | None) -> dict[str, int]:
    """Normalize and bound local material/labor unit price overrides (integer IDR)."""
    if not overrides:
        return {}
    cleaned: dict[str, int] = {}
    for k, v in list(overrides.items())[:60]:
        key = re.sub(r"[^A-Z0-9_]", "", str(k).strip().upper())[:48]
        try:
            val = int(v)
        except (TypeError, ValueError):
            continue
        if key and 0 <= val <= 1_000_000_000:
            cleaned[key] = val
    return cleaned


def sanitize_filter_text(raw: str | None, max_length: int = 64) -> str:
    """Strip PostgREST wildcard/control characters from user-supplied filter query params."""
    if not raw:
        return ""
    cleaned = _FILTER_SAFE_RE.sub("", str(raw).strip())
    return " ".join(cleaned.split())[:max_length]
