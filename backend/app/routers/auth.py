"""Hardened Auth router supporting BOTH /api/auth/* (live frontend) and /api/v1/auth/* (v1 spec).

Security guarantees:
- 100% real Supabase Auth (zero demo shortcuts or hardcoded accounts)
- Per-request isolated Supabase clients (prevents cross-user session bleed)
- Ephemeral bounded PKCE code_verifier cache so live LoginView.vue works seamlessly with Supabase PKCE
- Neutral error messages on /login and /forgot-password (anti user-enumeration)
- Strict redirect_to validation against ALLOWED_ORIGINS (anti open-redirect)
- Sliding-window rate limiting on login/register/forgot-password/reset-password
"""

from __future__ import annotations

import threading
import time
from collections import deque

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import RedirectResponse

from app.core.config import Settings, get_settings
from app.core.rate_limit import client_ip_from_request, rate_limiter
from app.core.security import validate_redirect_url
from app.core.supabase import create_anon_client
from app.dependencies.auth import AuthContext, get_auth_context
from app.schemas.auth import (
    ForgotPasswordRequest,
    GoogleCallbackRequest,
    GoogleUrlRequest,
    LoginRequest,
    RefreshTokenRequest,
    RegisterRequest,
    ResetPasswordRequest,
)

# Ephemeral, bounded PKCE code_verifier store (5 min TTL, single-use consumed on exchange).
# Holds ONLY temporary PKCE verifiers (never user tokens/sessions), allowing live LoginView.vue
# (which posts {"code": ...}) to complete real Supabase PKCE cleanly.
_PKCE_TTL_SECONDS = 300.0
_PKCE_MAX_ENTRIES = 64
_pkce_lock = threading.Lock()
_pkce_verifiers: deque[tuple[str, float]] = deque()


def _extract_client_pkce_verifier(client: object) -> str | None:
    """Read the freshly generated PKCE code_verifier from an isolated per-request Supabase auth client."""
    auth_obj = getattr(client, "auth", None)
    storage = getattr(auth_obj, "_storage", None)
    storage_key = getattr(auth_obj, "_storage_key", None)
    if not storage or not storage_key:
        return None
    raw = storage.get_item(f"{storage_key}-code-verifier")
    if not raw:
        return None
    verifier, _, _ = str(raw).partition("/")
    return verifier or None


def _store_pkce_verifier(verifier: str | None) -> None:
    if not verifier:
        return
    now = time.monotonic()
    with _pkce_lock:
        while _pkce_verifiers and _pkce_verifiers[0][1] <= now:
            _pkce_verifiers.popleft()
        while len(_pkce_verifiers) >= _PKCE_MAX_ENTRIES:
            _pkce_verifiers.popleft()
        _pkce_verifiers.append((verifier, now + _PKCE_TTL_SECONDS))


def _exchange_pkce_code(
    settings: Settings,
    auth_code: str,
    explicit_verifier: str | None = None,
) -> object:
    """Exchange OAuth/recovery PKCE auth_code using explicit verifier or ephemeral server verifier."""
    if explicit_verifier:
        client = create_anon_client(settings)
        return client.auth.exchange_code_for_session(
            {"auth_code": auth_code, "code_verifier": explicit_verifier}
        )

    now = time.monotonic()
    with _pkce_lock:
        while _pkce_verifiers and _pkce_verifiers[0][1] <= now:
            _pkce_verifiers.popleft()
        candidates = [v for v, exp in reversed(_pkce_verifiers) if exp > now]

    last_exc: Exception | None = None
    for verifier in candidates:
        try:
            client = create_anon_client(settings)
            res = client.auth.exchange_code_for_session(
                {"auth_code": auth_code, "code_verifier": verifier}
            )
            if res and getattr(res, "session", None):
                with _pkce_lock:
                    for item in list(_pkce_verifiers):
                        if item[0] == verifier:
                            _pkce_verifiers.remove(item)
                            break
                return res
        except Exception as exc:
            last_exc = exc

    client = create_anon_client(settings)
    try:
        return client.auth.exchange_code_for_session({"auth_code": auth_code})
    except Exception:
        if last_exc is not None:
            raise last_exc
        raise


def _build_auth_router(prefix: str) -> APIRouter:
    router = APIRouter(prefix=prefix, tags=["Auth"])

    @router.post("/register", status_code=status.HTTP_201_CREATED)
    def register(payload: RegisterRequest, request: Request) -> dict[str, object]:
        ip = client_ip_from_request(request)
        rate_limiter.check(
            f"auth:register:{ip}",
            limit=10,
            window_seconds=900,
            message="Terlalu banyak percobaan pendaftaran.",
        )
        settings = get_settings()
        try:
            client = create_anon_client(settings)
            res = client.auth.sign_up(
                {
                    "email": payload.email,
                    "password": payload.password,
                    "options": {
                        "data": {"full_name": payload.full_name},
                        "email_redirect_to": f"{settings.frontend_url}/login",
                    },
                }
            )
            if not res or not res.user:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Registrasi tidak dapat diproses. Periksa email Anda atau gunakan email lain.",
                )
            has_session = bool(res.session and res.session.access_token)
            return {
                "message": (
                    "Registrasi berhasil."
                    if has_session
                    else "Registrasi berhasil! Silakan cek email untuk verifikasi akun."
                ),
                "email_confirmation_required": not has_session,
                "access_token": res.session.access_token if has_session else None,
                "refresh_token": res.session.refresh_token if has_session else None,
                "user": {
                    "id": str(res.user.id),
                    "email": res.user.email,
                    "name": (res.user.user_metadata or {}).get("full_name", payload.full_name),
                },
            }
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Registrasi gagal. Pastikan email valid dan sandi minimal 6 karakter.",
            )

    @router.post("/login")
    def login(payload: LoginRequest, request: Request) -> dict[str, object]:
        ip = client_ip_from_request(request)
        rate_limiter.check(
            f"auth:login:{ip}",
            limit=15,
            window_seconds=300,
            message="Terlalu banyak percobaan masuk.",
        )
        settings = get_settings()
        try:
            client = create_anon_client(settings)
            res = client.auth.sign_in_with_password(
                {"email": payload.email, "password": payload.password}
            )
            if not res or not res.session or not res.user:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Email atau password salah.",
                )
            email_lower = str(res.user.email or "").lower()
            return {
                "message": "Login berhasil",
                "access_token": res.session.access_token,
                "refresh_token": res.session.refresh_token,
                "user": {
                    "id": str(res.user.id),
                    "email": res.user.email,
                    "name": (res.user.user_metadata or {}).get("full_name", email_lower.split("@")[0]),
                },
            }
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Email atau password salah.",
            )

    @router.get("/google")
    def google_login_redirect(request: Request, redirect_to: str | None = None) -> RedirectResponse:
        rate_limiter.check(
            f"auth:oauth:{client_ip_from_request(request)}",
            limit=20,
            window_seconds=300,
            message="Terlalu banyak permintaan autentikasi Google.",
        )
        settings = get_settings()
        target = redirect_to or f"{settings.frontend_url}/login"
        safe_redirect = validate_redirect_url(target, settings.allowed_origins)
        try:
            client = create_anon_client(settings)
            res = client.auth.sign_in_with_oauth(
                {"provider": "google", "options": {"redirect_to": safe_redirect}}
            )
            _store_pkce_verifier(_extract_client_pkce_verifier(client))
            return RedirectResponse(url=res.url)
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Gagal memulai autentikasi Google OAuth.",
            )

    @router.post("/google/url")
    def google_login_url(payload: GoogleUrlRequest, request: Request) -> dict[str, object]:
        rate_limiter.check(
            f"auth:oauth:{client_ip_from_request(request)}",
            limit=20,
            window_seconds=300,
            message="Terlalu banyak permintaan tautan Google.",
        )
        settings = get_settings()
        target = payload.redirect_to or f"{settings.frontend_url}/login"
        safe_redirect = validate_redirect_url(target, settings.allowed_origins)
        try:
            client = create_anon_client(settings)
            res = client.auth.sign_in_with_oauth(
                {"provider": "google", "options": {"redirect_to": safe_redirect}}
            )
            verifier = _extract_client_pkce_verifier(client)
            _store_pkce_verifier(verifier)
            return {
                "url": res.url,
                "redirect_to": safe_redirect,
                "code_verifier": verifier,
            }
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Gagal menyiapkan tautan Google OAuth.",
            )

    @router.post("/google/callback")
    @router.post("/google/exchange")
    def google_callback(payload: GoogleCallbackRequest, request: Request) -> dict[str, object]:
        rate_limiter.check(
            f"auth:oauth_cb:{client_ip_from_request(request)}",
            limit=15,
            window_seconds=300,
            message="Terlalu banyak percobaan verifikasi OAuth Google.",
        )
        settings = get_settings()
        try:
            res = _exchange_pkce_code(settings, payload.code, payload.code_verifier)
            if not res or not getattr(res, "session", None) or not getattr(res, "user", None):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Gagal menukar kode OAuth Google.",
                )
            meta = res.user.user_metadata or {}
            email_lower = str(res.user.email or "").lower()
            return {
                "message": "Login Google berhasil",
                "access_token": res.session.access_token,
                "refresh_token": res.session.refresh_token,
                "user": {
                    "id": str(res.user.id),
                    "email": res.user.email,
                    "name": meta.get("full_name") or meta.get("name") or email_lower.split("@")[0],
                },
            }
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Gagal memverifikasi login Google. Silakan ulangi proses masuk.",
            )

    @router.post("/forgot-password")
    def forgot_password(payload: ForgotPasswordRequest, request: Request) -> dict[str, str]:
        """Request password recovery link via Supabase Auth (rate-limited & anti-enumeration)."""
        ip = client_ip_from_request(request)
        rate_limiter.check(
            f"auth:forgot:{ip}",
            limit=3,
            window_seconds=900,
            message="Terlalu banyak permintaan atur ulang sandi.",
        )
        settings = get_settings()
        target = payload.redirect_to or f"{settings.frontend_url}/reset-password"
        safe_redirect = validate_redirect_url(target, settings.allowed_origins)

        neutral_msg = "Jika email terdaftar, tautan atur ulang sandi telah dikirim ke kotak masuk Anda."
        try:
            client = create_anon_client(settings)
            client.auth.reset_password_email(payload.email, {"redirect_to": safe_redirect})
            _store_pkce_verifier(_extract_client_pkce_verifier(client))
        except Exception:
            # Always return neutral 200 to prevent user enumeration
            pass

        return {"message": neutral_msg}

    @router.post("/reset-password")
    def reset_password(payload: ResetPasswordRequest, request: Request) -> dict[str, str]:
        """Complete password reset using recovery token/code (stateless GoTrue PUT)."""
        ip = client_ip_from_request(request)
        rate_limiter.check(
            f"auth:reset:{ip}",
            limit=5,
            window_seconds=900,
            message="Terlalu banyak percobaan penggantian sandi.",
        )
        settings = get_settings()
        if not payload.access_token and not payload.code:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Token atau kode pemulihan sandi wajib disertakan.",
            )

        try:
            client = create_anon_client(settings)
            token = payload.access_token
            if payload.code and not token:
                ex = _exchange_pkce_code(settings, payload.code, payload.code_verifier)
                if not ex or not getattr(ex, "session", None):
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Tautan atur ulang sandi sudah kedaluwarsa.",
                    )
                token = ex.session.access_token

            assert token is not None
            user_res = client.auth.get_user(token)
            if not user_res or not user_res.user:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Sesi pemulihan sandi tidak valid.",
                )

            with httpx.Client(timeout=10.0) as http_client:
                resp = http_client.put(
                    f"{settings.supabase_url.rstrip('/')}/auth/v1/user",
                    headers={
                        "apikey": settings.supabase_key,
                        "Authorization": f"Bearer {token}",
                        "Content-Type": "application/json",
                    },
                    json={"password": payload.new_password},
                )
                if resp.status_code >= 400:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Gagal memperbarui sandi. Pastikan tautan pemulihan masih berlaku.",
                    )
            return {"message": "Sandi berhasil diperbarui. Silakan masuk dengan sandi baru Anda."}
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Gagal memperbarui sandi. Pastikan tautan pemulihan masih berlaku.",
            )

    @router.post("/refresh")
    def refresh_session(payload: RefreshTokenRequest, request: Request) -> dict[str, object]:
        rate_limiter.check(
            f"auth:refresh:{client_ip_from_request(request)}",
            limit=30,
            window_seconds=300,
            message="Terlalu banyak permintaan pembaruan sesi.",
        )
        settings = get_settings()
        try:
            client = create_anon_client(settings)
            res = client.auth.refresh_session(payload.refresh_token)
            if not res or not res.session or not res.user:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Sesi telah berakhir. Silakan masuk kembali.",
                )
            return {
                "access_token": res.session.access_token,
                "refresh_token": res.session.refresh_token,
                "user": {
                    "id": str(res.user.id),
                    "email": res.user.email,
                    "name": (res.user.user_metadata or {}).get("full_name", str(res.user.email).split("@")[0]),
                },
            }
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Gagal memperbarui sesi. Silakan masuk kembali.",
            )

    @router.get("/me")
    def get_me(ctx: AuthContext = Depends(get_auth_context)) -> dict[str, object]:
        return {
            "id": ctx.user_id,
            "email": ctx.email,
            "name": ctx.name,
        }

    @router.post("/logout")
    def logout(ctx: AuthContext = Depends(get_auth_context)) -> dict[str, str]:
        settings = get_settings()
        try:
            if settings.is_supabase_configured:
                with httpx.Client(timeout=8.0) as http_client:
                    http_client.post(
                        f"{settings.supabase_url.rstrip('/')}/auth/v1/logout",
                        headers={
                            "apikey": settings.supabase_key,
                            "Authorization": f"Bearer {ctx.access_token}",
                        },
                    )
        except Exception:
            pass
        return {"message": "Berhasil keluar dari sesi."}

    return router


# Mount BOTH /api/auth (live frontend compatibility) and /api/v1/auth (full v1 contract)
router = _build_auth_router("/api/auth")
v1_router = _build_auth_router("/api/v1/auth")
