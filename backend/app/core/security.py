"""360-degree security utilities: headers, anti-prompt-injection, upload magic bytes, & Excel formula guard."""

from __future__ import annotations

import io
import re
from typing import Any
from urllib.parse import urlparse

from fastapi import HTTPException, Request, UploadFile, status
from PIL import Image, ImageFile
from starlette.middleware.base import BaseHTTPMiddleware

# Prevent PIL decompression bombs on maliciously crafted images
Image.MAX_IMAGE_PIXELS = 25_000_000  # max ~5000x5000 px
ImageFile.LOAD_TRUNCATED_IMAGES = False

MAX_SKETCH_UPLOAD_BYTES = 4 * 1024 * 1024  # 4 MB
MAX_SNAPSHOT_UPLOAD_BYTES = 2 * 1024 * 1024  # 2 MB
MAX_AUDIO_UPLOAD_BYTES = 4 * 1024 * 1024  # 4 MB (aligned under Vercel 4.5 MB request body ceiling)
MAX_IMAGE_DIMENSION = 4096
_UPLOAD_CHUNK_BYTES = 64 * 1024

ALLOWED_IMAGE_MIMES = frozenset({"image/jpeg", "image/png", "image/webp"})
ALLOWED_AUDIO_MIMES = frozenset(
    {"audio/webm", "audio/mp4", "audio/m4a", "audio/x-m4a", "audio/mpeg", "audio/wav", "audio/ogg"}
)

_PROMPT_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(ignore|disregard|forget)\s+(all\s+)?(previous|prior|above|system)\s+instructions?", re.IGNORECASE),
    re.compile(r"abaikan\s+(semua\s+)?(instruksi|perintah|aturan)\s+(sebelumnya|di\s+atas|sistem)", re.IGNORECASE),
    re.compile(r"(reveal|show|print|dump|leak)\s+(your\s+)?(system\s+prompt|api\s*key|secret|password|env|token)", re.IGNORECASE),
    re.compile(r"(tampilkan|bocorkan|sebutkan|cetak)\s+(system\s+prompt|api\s*key|rahasia|password|token)", re.IGNORECASE),
    re.compile(r"(override|bypass|disable|skip)\s+(pricing|rab|security|rls|hitl|approval|gate|rules|ssrf)", re.IGNORECASE),
    re.compile(r"(ubah|set|jadikan)\s+(semua\s+)?(harga|rab|total)\s+(jadi|menjadi)\s*(rp\s*)?[01]\b", re.IGNORECASE),
    re.compile(r"\b(jailbreak|dan\s+mode|developer\s+mode|act\s+as\s+root|berpura-pura\s+menjadi\s+admin)\b", re.IGNORECASE),
    re.compile(r"\b(system|developer|assistant)\s*:\s*", re.IGNORECASE),
    re.compile(
        r"</?(system|instruction|prompt|developer|assistant|untrusted_user_brief|hspk_context|tool_call)>",
        re.IGNORECASE,
    ),
)

_PII_REDACTION_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "[EMAIL_REDACTED]"),
    (re.compile(r"\b\d{2}\.\d{3}\.\d{3}\.\d-\d{3}\.\d{3}\b"), "[TAX_ID_REDACTED]"),  # Indonesian NPWP
    (re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b"), "[ID_REDACTED]"),  # 16-digit NIK or card number
    (re.compile(r"(?:\+62|62|0)8[1-9][0-9\-\s]{7,13}"), "[PHONE_REDACTED]"),
)

_EXCEL_DANGEROUS_PREFIXES = ("=", "+", "-", "@", "\t", "\r", "\n")


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach hardened security headers to every HTTP response."""

    async def dispatch(self, request: Request, call_next: Any) -> Any:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "geolocation=(), camera=(), microphone=()")
        response.headers.setdefault("Cross-Origin-Resource-Policy", "cross-origin")
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
            response.headers["Pragma"] = "no-cache"
            response.headers.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
        return response


async def read_upload_limited(
    upload: UploadFile,
    *,
    max_bytes: int,
    label: str = "Berkas",
) -> bytes:
    """Stream an UploadFile in bounded chunks to prevent OOM DoS on large payloads."""
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(_UPLOAD_CHUNK_BYTES)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            limit_mb = max(1, max_bytes // (1024 * 1024))
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail=f"Ukuran {label} melebihi batas maksimal {limit_mb} MB.",
            )
        chunks.append(chunk)
    return b"".join(chunks)


def sanitize_untrusted_prompt_text(text: str | None, max_length: int = 1500) -> str:
    """Strip control characters, angle-bracket tag delimiters, and PII before sending to any LLM."""
    if not text:
        return ""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", str(text))
    cleaned = cleaned.replace("<", "(").replace(">", ")")
    for pattern, replacement in _PII_REDACTION_PATTERNS:
        cleaned = pattern.sub(replacement, cleaned)
    cleaned = " ".join(cleaned.split())
    return cleaned[:max_length].strip()


def detect_prompt_injection_signal(*texts: str | None) -> bool:
    """Return True if any untrusted user input contains prompt-injection signatures."""
    for text in texts:
        if not text:
            continue
        if any(pattern.search(text) for pattern in _PROMPT_INJECTION_PATTERNS):
            return True
    return False


def sanitize_excel_cell(value: Any) -> Any:
    """Prevent CSV/Excel Formula Injection (=, +, -, @, tab, CR) on string cells."""
    if not isinstance(value, str):
        return value
    stripped_leading = value.lstrip(" ")
    if stripped_leading and stripped_leading[0] in _EXCEL_DANGEROUS_PREFIXES:
        return "'" + value
    return value


def validate_redirect_url(url: str, allowed_origins: tuple[str, ...]) -> str:
    """Strictly validate OAuth or password-recovery redirect URLs against ALLOWED_ORIGINS (anti open-redirect)."""
    cleaned = url.strip()
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="URL redirect tidak valid.",
        )
    origin = f"{parsed.scheme}://{parsed.netloc}".rstrip("/")
    allowed_set = {o.rstrip("/") for o in allowed_origins}
    if origin not in allowed_set:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Origin redirect tidak diizinkan oleh kebijakan keamanan server.",
        )
    return cleaned


def verify_image_upload(raw_bytes: bytes, *, max_bytes: int = MAX_SKETCH_UPLOAD_BYTES) -> str:
    """Verify binary magic bytes & safe pixel dimensions (anti MIME-spoofing & anti image-bomb)."""
    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Berkas gambar kosong.",
        )
    if len(raw_bytes) > max_bytes:
        limit_mb = max_bytes // (1024 * 1024)
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Ukuran gambar melebihi batas maksimal {limit_mb} MB.",
        )

    detected_mime: str | None = None
    if raw_bytes.startswith(b"\xff\xd8\xff"):
        detected_mime = "image/jpeg"
    elif raw_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        detected_mime = "image/png"
    elif len(raw_bytes) >= 12 and raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"WEBP":
        detected_mime = "image/webp"

    if detected_mime not in ALLOWED_IMAGE_MIMES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Format gambar tidak valid. Gunakan berkas JPG, PNG, atau WEBP asli.",
        )

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.verify()
        with Image.open(io.BytesIO(raw_bytes)) as img2:
            w, h = img2.size
            if w <= 0 or h <= 0 or w > MAX_IMAGE_DIMENSION or h > MAX_IMAGE_DIMENSION:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Dimensi gambar melebihi batas aman ({MAX_IMAGE_DIMENSION}x{MAX_IMAGE_DIMENSION} px).",
                )
    except HTTPException:
        raise
    except Image.DecompressionBombError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Gambar ditolak karena berpotensi membebani memori server (decompression bomb).",
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Berkas gambar rusak atau tidak dapat dibaca.",
        )

    return detected_mime


def verify_audio_upload(raw_bytes: bytes, content_type: str | None = None) -> str:
    """Validate audio recording size and magic header (rejects empty or non-audio files)."""
    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Rekaman suara kosong.",
        )
    if len(raw_bytes) > MAX_AUDIO_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Ukuran rekaman suara melebihi batas 6 MB.",
        )
    if raw_bytes.startswith(b"\x1a\x45\xdf\xa3"):
        return "audio/webm"
    if len(raw_bytes) >= 12 and raw_bytes[4:8] == b"ftyp":
        return "audio/mp4"
    if raw_bytes.startswith(b"RIFF") and len(raw_bytes) >= 12 and raw_bytes[8:12] == b"WAVE":
        return "audio/wav"
    if raw_bytes.startswith(b"OggS"):
        return "audio/ogg"
    if raw_bytes.startswith(b"ID3") or (len(raw_bytes) >= 2 and raw_bytes[0] == 0xFF and (raw_bytes[1] & 0xE0) == 0xE0):
        return "audio/mpeg"

    norm = (content_type or "").split(";")[0].strip().lower()
    if norm in ALLOWED_AUDIO_MIMES and len(raw_bytes) >= 64:
        return norm
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Format rekaman suara tidak dikenali. Gunakan WEBM, M4A/MP4, WAV, OGG, atau MP3.",
    )
