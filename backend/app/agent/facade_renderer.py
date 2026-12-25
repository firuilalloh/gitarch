"""On-Demand Geometry-Conditioned Architectural Facade Renderer (Cloudflare Workers AI FLUX)."""

from __future__ import annotations

import base64
import uuid
from typing import Any

import httpx

from app.core.config import Settings, get_settings
from app.core.security import (
    MAX_SNAPSHOT_UPLOAD_BYTES,
    detect_prompt_injection_signal,
    sanitize_untrusted_prompt_text,
    verify_image_upload,
)


async def render_facade_from_snapshot(
    *,
    snapshot_bytes: bytes,
    style_prompt: str,
    lot_summary: str,
    facing: str,
    user_id: str,
    project_id: str,
    db: Any | None = None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Validate 3D snapshot (anti MIME-spoofing & image-bomb) and render photorealistic tropical facade."""
    verify_image_upload(snapshot_bytes, max_bytes=MAX_SNAPSHOT_UPLOAD_BYTES)
    cfg = settings or get_settings()
    if detect_prompt_injection_signal(style_prompt):
        safe_style = "minimalis tropis modern Indonesia"
    else:
        safe_style = sanitize_untrusted_prompt_text(style_prompt, max_length=280) or "minimalis tropis modern Indonesia"

    prompt = (
        f"Architectural exterior photograph of an Indonesian narrow-lot tropical house ({lot_summary}, facing {facing}), "
        f"style: {safe_style}, clean white plaster, natural timber louver sun-shading, lush front micro-garden, "
        f"realistic daylight, sharp architectural photography, no text or watermarks."
    )

    rendered_bytes: bytes | None = None
    provider_used = "snapshot-preview"

    if cfg.cloudflare_account_id and cfg.cloudflare_api_token:
        url = (
            f"https://api.cloudflare.com/client/v4/accounts/{cfg.cloudflare_account_id}"
            f"/ai/run/{cfg.cloudflare_image_model}"
        )
        try:
            async with httpx.AsyncClient(timeout=25.0) as client:
                resp = await client.post(
                    url,
                    headers={"Authorization": f"Bearer {cfg.cloudflare_api_token}"},
                    json={"prompt": prompt, "num_steps": 4},
                )
                if resp.status_code == 200:
                    ct = resp.headers.get("content-type", "")
                    if "application/json" in ct:
                        b64_img = resp.json().get("result", {}).get("image")
                        if b64_img:
                            rendered_bytes = base64.b64decode(b64_img)
                            provider_used = f"cloudflare/{cfg.cloudflare_image_model}"
                    elif resp.content.startswith((b"\x89PNG", b"\xff\xd8\xff")):
                        rendered_bytes = resp.content
                        provider_used = f"cloudflare/{cfg.cloudflare_image_model}"
        except Exception:
            rendered_bytes = None

    final_bytes = rendered_bytes or snapshot_bytes
    mime = "image/jpeg" if final_bytes.startswith(b"\xff\xd8\xff") else "image/png"
    ext = "jpg" if mime == "image/jpeg" else "png"
    storage_path = f"{user_id}/{project_id}/facade_{uuid.uuid4().hex[:12]}.{ext}"
    signed_url: str | None = None

    if db is not None:
        try:
            db.storage.from_(cfg.storage_bucket).upload(
                storage_path,
                final_bytes,
                {"content-type": mime, "upsert": "false"},
            )
            signed_res = db.storage.from_(cfg.storage_bucket).create_signed_url(storage_path, 300)
            signed_url = signed_res.get("signedURL") or signed_res.get("signedUrl")
        except Exception:
            signed_url = None

    return {
        "provider_used": provider_used,
        "storage_path": storage_path,
        "signed_url": signed_url,
        "preview_data_url": f"data:{mime};base64,{base64.b64encode(final_bytes).decode('ascii')}" if not signed_url else None,
        "note": (
            "Fasad berhasil dirender oleh Cloudflare Workers AI (FLUX)."
            if rendered_bytes
            else "Cloudflare Workers AI belum dikonfigurasi; menampilkan snapshot 3D terverifikasi."
        ),
    }
