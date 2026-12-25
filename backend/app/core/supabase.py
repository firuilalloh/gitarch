"""Per-request Supabase client factory (prevents cross-user session bleed & enforces RLS)."""

from __future__ import annotations

from fastapi import HTTPException, status
from supabase import Client, ClientOptions, create_client

from app.core.config import Settings, get_settings


def _require_supabase_config(settings: Settings) -> tuple[str, str]:
    if not settings.is_supabase_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Koneksi database Supabase belum dikonfigurasi pada server.",
        )
    return settings.supabase_url, settings.supabase_key


def create_anon_client(settings: Settings | None = None) -> Client:
    """Create an isolated per-request Supabase client (never shares mutable auth state)."""
    cfg = settings or get_settings()
    url, key = _require_supabase_config(cfg)
    return create_client(
        url,
        key,
        options=ClientOptions(
            auto_refresh_token=False,
            persist_session=False,
            postgrest_client_timeout=15,
        ),
    )


def create_user_client(access_token: str, settings: Settings | None = None) -> Client:
    """Create a per-request Supabase client scoped strictly to the user's JWT for PostgreSQL RLS."""
    cfg = settings or get_settings()
    url, key = _require_supabase_config(cfg)
    client = create_client(
        url,
        key,
        options=ClientOptions(
            auto_refresh_token=False,
            persist_session=False,
            postgrest_client_timeout=15,
            headers={"Authorization": f"Bearer {access_token}"},
        ),
    )
    # Ensure PostgREST & Storage requests always carry the user's JWT for RLS
    client.postgrest.auth(access_token)
    return client
