"""Anti-SSRF Real HTTPS Webhook Dispatcher (Tool #8 — strictly gated by Approval Gate #2)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import httpx
from fastapi import HTTPException, status

from app.core.config import Settings, get_settings
from app.core.ssrf import validate_webhook_url


@dataclass(frozen=True)
class WebhookDispatchResult:
    target_type: str
    target_host: str
    http_status: int | None
    delivered: bool
    error_reason: str | None
    payload_summary: dict[str, Any]
    approved_by_user_at: str


def _fmt_idr(val: int) -> str:
    return f"Rp{int(val):,}".replace(",", ".")


def resolve_webhook_target(
    custom_webhook_url: str | None,
    settings: Settings | None = None,
) -> tuple[str, str, str]:
    """Validate target HTTPS webhook URL via Anti-SSRF guard and return (url, host, target_type)."""
    cfg = settings or get_settings()
    raw_url = (custom_webhook_url or "").strip() or cfg.partner_webhook_url.strip()
    if not raw_url:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="URL webhook HTTPS mitra wajib diisi (atau atur PARTNER_WEBHOOK_URL di server) sebelum mengirim paket.",
        )

    target_url, target_host = validate_webhook_url(raw_url, resolve_dns=True)
    host_lower = target_host.lower()
    target_type = (
        "DEMO_DISCORD"
        if (host_lower == "discord.com" or host_lower.endswith(".discord.com") or host_lower.endswith("discordapp.com"))
        else "CUSTOM_HTTPS"
    )
    return target_url, target_host, target_type


async def dispatch_rfq_webhook(
    *,
    project_title: str,
    region_name: str,
    option_label: str,
    lot_summary: str,
    stage1_rab_idr: int,
    stage2_rab_idr: int,
    healthy_score: int,
    pre_pbg_status: str,
    partner_label: str,
    note_for_partner: str,
    custom_webhook_url: str | None = None,
    approved_by_user_at: str | None = None,
    settings: Settings | None = None,
) -> WebhookDispatchResult:
    """Send an authorized real HTTPS RFQ JSON payload to a validated partner webhook endpoint."""
    if not approved_by_user_at:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Pengiriman Webhook ditolak: wajib melalui otorisasi manusia pada Approval Gate #2.",
        )

    target_url, target_host, target_type = resolve_webhook_target(custom_webhook_url, settings=settings)

    payload_summary = {
        "project_title": project_title,
        "region": region_name,
        "option": option_label,
        "lot": lot_summary,
        "rab_stage1_idr": stage1_rab_idr,
        "rab_stage2_idr": stage2_rab_idr,
        "healthy_score": healthy_score,
        "pre_pbg_status": pre_pbg_status,
        "partner_label": partner_label,
        "note": note_for_partner,
        "approved_by_user_at": approved_by_user_at,
    }

    wire_body: dict[str, Any] = {
        "username": "GitArch Co-Pilot (RFQ Mitra)",
        "content": (
            f"**[GitArch RFQ Terotorisasi Gate #2]** `{project_title}`\n"
            f"• **Kavling & Wilayah:** {lot_summary} — {region_name}\n"
            f"• **Opsi Terpilih:** {option_label}\n"
            f"• **RAB Tahap 1:** {_fmt_idr(stage1_rab_idr)} | **Tahap 2:** {_fmt_idr(stage2_rab_idr)}\n"
            f"• **Audit Tropis / Pre-PBG:** Skor {healthy_score}/100 (`{pre_pbg_status}`)\n"
            f"• **Catatan:** {note_for_partner}\n"
            f"_Disetujui pengguna pada {approved_by_user_at}._"
        ),
        "gitarch_rfq": payload_summary,
    }

    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=False) as client:
            resp = await client.post(
                target_url,
                json=wire_body,
                headers={"User-Agent": "GitArch-Agent/1.0"},
            )
            delivered = 200 <= resp.status_code < 300
            return WebhookDispatchResult(
                target_type=target_type,
                target_host=target_host,
                http_status=resp.status_code,
                delivered=delivered,
                error_reason=None if delivered else f"Server mitra mengembalikan HTTP {resp.status_code}.",
                payload_summary=payload_summary,
                approved_by_user_at=approved_by_user_at,
            )
    except httpx.TimeoutException:
        return WebhookDispatchResult(
            target_type=target_type,
            target_host=target_host,
            http_status=None,
            delivered=False,
            error_reason="Permintaan webhook melewati batas waktu 10 detik.",
            payload_summary=payload_summary,
            approved_by_user_at=approved_by_user_at,
        )
    except Exception:
        return WebhookDispatchResult(
            target_type=target_type,
            target_host=target_host,
            http_status=None,
            delivered=False,
            error_reason="Gagal menghubungi server webhook tujuan.",
            payload_summary=payload_summary,
            approved_by_user_at=approved_by_user_at,
        )


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
