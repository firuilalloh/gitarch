"""Health & anti-cold-start / anti-Supabase-auto-pause ping endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from app.core.config import get_settings
from app.core.supabase import create_anon_client

router = APIRouter(tags=["Health"])


@router.get("/")
def root_health() -> dict[str, str]:
    settings = get_settings()
    return {
        "status": "ok",
        "service": "GitArch Backend",
        "version": settings.app_version,
    }


@router.get("/health")
def health_check() -> dict[str, object]:
    """Lightweight health check that touches hspk_regions to keep Render & Supabase Free Tier warm."""
    settings = get_settings()
    db_status = "unconfigured"
    regions_count = 0

    if settings.is_supabase_configured:
        try:
            client = create_anon_client(settings)
            res = client.table("hspk_regions").select("code").eq("is_active", True).execute()
            db_status = "connected"
            regions_count = len(res.data or [])
        except Exception:
            db_status = "degraded"

    return {
        "status": "ok",
        "service": "GitArch Backend",
        "version": settings.app_version,
        "database": db_status,
        "regions_in_db": regions_count,
        "ai_collaboration_mode": (
            "multi-provider-ensemble" if settings.ai_collaboration_enabled else "single-provider-failover"
        ),
        "ai_collaboration_roles": {
            "brief_lead_parser": "gemini",
            "brief_peer_consensus": "cloudflare",
            "architect_consultant": "nvidia",
            "budget_ve_advisor": "openrouter",
            "buildability_pbg_reviewer": "github_models",
            "voice_and_facade_multimodal": "cloudflare",
        },
        "ai_providers_configured": {
            "gemini": bool(settings.gemini_keys),
            "nvidia": bool(settings.nvidia_api_key),
            "github_models": bool(settings.github_models_token),
            "cloudflare_ai": bool(settings.cloudflare_account_id and settings.cloudflare_api_token),
            "openrouter": bool(settings.openrouter_api_key),
            "cloudflare_gateway": bool(settings.cloudflare_ai_gateway_url),
        },
    }
