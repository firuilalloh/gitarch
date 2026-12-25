"""Centralized server-only settings loader for GitArch Backend."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

# Load backend/.env if present (never fails if absent during tests/CI)
_BACKEND_DIR = Path(__file__).resolve().parents[2]
load_dotenv(_BACKEND_DIR / ".env")
load_dotenv()

_DEFAULT_ORIGINS = (
    "https://gitarch.vercel.app",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3001",
    "http://127.0.0.1:3001",
)


def _split_csv(raw: str) -> tuple[str, ...]:
    items = [part.strip().rstrip("/") for part in raw.split(",") if part.strip()]
    seen: list[str] = []
    for item in items:
        if item != "*" and item not in seen:
            seen.append(item)
    return tuple(seen)


def _normalize_cf_gateway_url(raw_url: str, account_id: str) -> str:
    """Accept official gateway.ai.cloudflare.com/v1/<acct>/<gw> or auto-normalize Cloudflare's new REST URL."""
    cleaned = raw_url.strip().rstrip("/")
    if not cleaned:
        return ""
    if cleaned.startswith("https://gateway.ai.cloudflare.com/v1/"):
        return cleaned
    # Auto-convert accidental paste of https://api.cloudflare.com/client/v4/accounts/<id>/ai/run/<gw>
    marker = "/ai/run/"
    if "api.cloudflare.com" in cleaned and marker in cleaned and account_id:
        gw_id = cleaned.split(marker, 1)[1].strip("/").split("/")[0]
        if gw_id:
            return f"https://gateway.ai.cloudflare.com/v1/{account_id}/{gw_id}"
    return ""


def _resolve_cf_text_model(raw_model: str) -> str:
    """Replace retired Cloudflare models (410 Gone) or empty value with flagship free-tier model."""
    cleaned = raw_model.strip()
    retired = {
        "",
        "@cf/meta/llama-3.1-8b-instruct",
        "@cf/meta/llama-3.1-8b-instruct-fp8",
        "@cf/google/gemma-3-12b-it",
    }
    if cleaned in retired:
        return "@cf/openai/gpt-oss-120b"
    return cleaned


@dataclass(frozen=True)
class Settings:
    """Immutable application settings loaded from environment variables."""

    app_name: str
    app_version: str
    supabase_url: str
    supabase_key: str
    frontend_url: str
    allowed_origins: tuple[str, ...]
    llm_provider_order: tuple[str, ...]
    cloudflare_ai_gateway_url: str
    cloudflare_ai_gateway_token: str
    gemini_api_key: str
    gemini_api_key_fallback: str
    gemini_model: str
    gemini_fallback_model: str
    nvidia_api_key: str
    nvidia_model: str
    github_models_token: str
    github_models_model: str
    cloudflare_account_id: str
    cloudflare_api_token: str
    cloudflare_text_model: str
    cloudflare_image_model: str
    cloudflare_whisper_model: str
    openrouter_api_key: str
    openrouter_model: str
    partner_webhook_url: str
    ai_collaboration_enabled: bool = True
    storage_bucket: str = "project-assets"

    @property
    def is_supabase_configured(self) -> bool:
        return bool(
            self.supabase_url
            and self.supabase_key
            and "your-supabase" not in self.supabase_url.lower()
            and "<project-ref>" not in self.supabase_url.lower()
        )

    @property
    def gemini_keys(self) -> tuple[str, ...]:
        keys: list[str] = []
        for k in (self.gemini_api_key, self.gemini_api_key_fallback):
            cleaned = k.strip()
            if cleaned and cleaned not in keys:
                keys.append(cleaned)
        return tuple(keys)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Build and cache application settings without crashing tests when .env is absent."""
    supabase_url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
    supabase_key = (
        os.getenv("SUPABASE_KEY", "").strip()
        or os.getenv("SUPABASE_PUBLISHABLE_KEY", "").strip()
        or os.getenv("SUPABASE_ANON_KEY", "").strip()
    )
    frontend_url = os.getenv("FRONTEND_URL", "https://gitarch.vercel.app").strip().rstrip("/")

    raw_origins = os.getenv("ALLOWED_ORIGINS", "")
    parsed_origins = list(_split_csv(raw_origins)) if raw_origins.strip() else []
    for origin in (frontend_url, *_DEFAULT_ORIGINS):
        cleaned = origin.strip().rstrip("/")
        if cleaned and cleaned != "*" and cleaned not in parsed_origins:
            parsed_origins.append(cleaned)

    raw_order = os.getenv("LLM_PROVIDER_ORDER", "gemini,cloudflare,nvidia,openrouter,github_models")
    provider_order = tuple(
        p.strip().lower() for p in raw_order.split(",") if p.strip()
    ) or ("gemini", "cloudflare", "nvidia", "openrouter", "github_models")

    cf_account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    cf_gateway_url = _normalize_cf_gateway_url(os.getenv("CLOUDFLARE_AI_GATEWAY_URL", ""), cf_account_id)
    cf_text_model = _resolve_cf_text_model(os.getenv("CLOUDFLARE_TEXT_MODEL", ""))

    return Settings(
        app_name="GitArch API",
        app_version="1.0.0",
        supabase_url=supabase_url,
        supabase_key=supabase_key,
        frontend_url=frontend_url,
        allowed_origins=tuple(parsed_origins),
        llm_provider_order=provider_order,
        cloudflare_ai_gateway_url=cf_gateway_url,
        cloudflare_ai_gateway_token=os.getenv("CLOUDFLARE_AI_GATEWAY_TOKEN", "").strip(),
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_api_key_fallback=os.getenv("GEMINI_API_KEY_FALLBACK", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-4-helium").strip() or "gemini-4-helium",
        gemini_fallback_model=(
            os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite").strip()
            or "gemini-3.5-flash-lite"
        ),
        nvidia_api_key=os.getenv("NVIDIA_API_KEY", "").strip(),
        nvidia_model=(
            os.getenv("NVIDIA_MODEL", "nvidia/nemotron-3.5-super-vl-120b-a12b").strip()
            or "nvidia/nemotron-3.5-super-vl-120b-a12b"
        ),
        github_models_token=os.getenv("GITHUB_MODELS_TOKEN", "").strip(),
        github_models_model=(
            os.getenv("GITHUB_MODELS_MODEL", "openai/gpt-4.1-mini").strip()
            or "openai/gpt-4.1-mini"
        ),
        cloudflare_account_id=cf_account_id,
        cloudflare_api_token=os.getenv("CLOUDFLARE_API_TOKEN", "").strip(),
        cloudflare_text_model=cf_text_model,
        cloudflare_image_model=(
            os.getenv("CLOUDFLARE_IMAGE_MODEL", "@cf/black-forest-labs/flux-1-schnell").strip()
            or "@cf/black-forest-labs/flux-1-schnell"
        ),
        cloudflare_whisper_model=(
            os.getenv("CLOUDFLARE_WHISPER_MODEL", "@cf/openai/whisper-large-v3-turbo").strip()
            or "@cf/openai/whisper-large-v3-turbo"
        ),
        openrouter_api_key=os.getenv("OPENROUTER_API_KEY", "").strip(),
        openrouter_model=os.getenv("OPENROUTER_MODEL", "openrouter/free").strip() or "openrouter/free",
        partner_webhook_url=os.getenv("PARTNER_WEBHOOK_URL", "").strip(),
        ai_collaboration_enabled=os.getenv("AI_COLLABORATION_ENABLED", "true").strip().lower()
        not in ("0", "false", "no", "off"),
    )
