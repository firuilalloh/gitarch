"""GitArch FastAPI Application Entrypoint (Hardened CORS, Security Headers, & Dual-Contract Routing)."""

from __future__ import annotations

import logging

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.security import SecurityHeadersMiddleware
from app.routers import agent, auth, compat_frontend, exports, health, hspk, projects

logger = logging.getLogger(__name__)
settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "GitArch — Agentic AI Architectural Co-Pilot Backend (Tech League 2026, GDGoC IPB). "
        "Deterministic Spatial Solver (4 Invariants), Tropical/Pre-PBG Auditor, Integer-IDR RAB AHSP, "
        "5-Tier Free AI Gateway, 2 HITL Approval Gates, & Anti-SSRF Webhook."
    ),
)

# 1. Hardened Security Headers Middleware
app.add_middleware(SecurityHeadersMiddleware)

# 2. Strict CORS Middleware (NO wildcard *; explicitly exposes X-Gemini-Model for Frontend layoutApi.js)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.allowed_origins),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
    expose_headers=["X-Gemini-Model", "X-AI-Collaboration", "Retry-After"],
)


# 3. Safe Global Exception Handlers (NEVER leak stack traces, SQL queries, or server secrets)
@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
    msg = exc.detail if isinstance(exc.detail, str) else "Permintaan tidak dapat diproses."
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": msg, "error": msg},
        headers=exc.headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    first_err = exc.errors()[0] if exc.errors() else {}
    loc = ".".join(str(p) for p in first_err.get("loc", []) if p != "body")
    msg = f"Input tidak valid pada '{loc}': periksa kembali nilai yang dimasukkan." if loc else "Format data masukan tidak valid."
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": msg, "error": msg},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled server exception: %s", type(exc).__name__)
    msg = "Terjadi kendala internal pada server. Silakan coba beberapa saat lagi."
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": msg, "error": msg},
    )


# 4. Mount All Routers
app.include_router(health.router)
app.include_router(auth.router)            # /api/auth/* (live https://gitarch.vercel.app compat)
app.include_router(auth.v1_router)         # /api/v1/auth/* (full Tech League v1 contract)
app.include_router(compat_frontend.router) # /api/gemini/models & /api/generate-layout
app.include_router(hspk.router)            # /api/v1/hspk/* (40 regions / 34 provinces + AHSP items)
app.include_router(projects.router)        # /api/v1/projects/* (RLS CRUD)
app.include_router(projects.compat_router) # /api/projects/* (Frontend dashboard bridge)
app.include_router(agent.router)           # /api/v1/agent/* (8 tools + 2 HITL gates + FLUX facade)
app.include_router(exports.router)         # /api/v1/exports/* (PDF 2-Mode & Excel BoQ)
