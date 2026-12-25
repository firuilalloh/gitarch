"""Authentication dependency returning per-request RLS-scoped Supabase client."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from supabase import Client

from app.core.config import get_settings
from app.core.supabase import create_anon_client, create_user_client

security = HTTPBearer(auto_error=True)


@dataclass
class AuthContext:
    """Verified caller identity paired with an isolated RLS-scoped Supabase client."""

    user_id: str
    email: str
    name: str
    access_token: str
    db: Client


def _extract_display_name(user_obj: Any) -> str:
    metadata = getattr(user_obj, "user_metadata", None) or {}
    email = str(getattr(user_obj, "email", "") or "")
    return str(
        metadata.get("full_name")
        or metadata.get("name")
        or (email.split("@")[0] if "@" in email else "Pengguna GitArch")
    )


def get_auth_context(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> AuthContext:
    """Validate Bearer JWT via Supabase Auth and build a per-request RLS client."""
    token = (credentials.credentials or "").strip()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token autentikasi tidak ditemukan.",
        )

    settings = get_settings()
    try:
        anon_client = create_anon_client(settings)
        res = anon_client.auth.get_user(token)
        if not res or not res.user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token tidak valid atau sudah kedaluwarsa.",
            )
        user = res.user
        email = str(getattr(user, "email", "") or "").lower()
        return AuthContext(
            user_id=str(user.id),
            email=email,
            name=_extract_display_name(user),
            access_token=token,
            db=create_user_client(token, settings),
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Gagal memverifikasi sesi autentikasi. Silakan masuk kembali.",
        ) from exc


def get_current_user(ctx: AuthContext = Depends(get_auth_context)) -> Any:
    """Backward-compatible dependency returning a lightweight user object."""
    return type(
        "AuthenticatedUser",
        (),
        {
            "id": ctx.user_id,
            "email": ctx.email,
            "name": ctx.name,
            "user_metadata": {"full_name": ctx.name},
        },
    )()
