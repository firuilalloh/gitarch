"""Agentic Orchestrator & 2 Human-in-the-Loop Approval Gate endpoints (/api/v1/agent/*)."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status

from app.agent.facade_renderer import render_facade_from_snapshot
from app.agent.llm_gateway import transcribe_audio
from app.agent.orchestrator import (
    _load_version_record,
    approve_dispatch_gate2,
    approve_layout_gate1,
    get_agent_run,
    request_dispatch_gate2,
    start_agent_run,
)
from app.core.rate_limit import client_ip_from_request, rate_limiter
from app.core.security import (
    MAX_AUDIO_UPLOAD_BYTES,
    MAX_SKETCH_UPLOAD_BYTES,
    MAX_SNAPSHOT_UPLOAD_BYTES,
    read_upload_limited,
    verify_audio_upload,
    verify_image_upload,
)
from app.dependencies.auth import AuthContext, get_auth_context
from app.schemas.agent import (
    AgentRunCreateRequest,
    ApproveDispatchRequest,
    ApproveLayoutRequest,
    RequestDispatchRequest,
)

router = APIRouter(prefix="/api/v1/agent", tags=["Agentic Orchestrator & HITL"])


@router.post("/runs", status_code=status.HTTP_201_CREATED)
async def create_agent_run(
    payload: AgentRunCreateRequest,
    request: Request,
    ctx: AuthContext = Depends(get_auth_context),
) -> dict[str, object]:
    """Start an autonomous 8-Tool agent run (Tools 1–5) pausing strictly at Approval Gate #1."""
    ip = client_ip_from_request(request)
    rate_limiter.check(
        f"agent:run:{ctx.user_id}:{ip}",
        limit=15,
        window_seconds=300,
        message="Terlalu banyak permintaan eksekusi Agen AI.",
    )
    run = await start_agent_run(payload, user_id=ctx.user_id, db=ctx.db)
    return {"run": run}


@router.post("/runs/multimodal", status_code=status.HTTP_201_CREATED)
async def create_multimodal_agent_run(
    request: Request,
    project_id: UUID | None = Form(default=None),
    goal_prompt: str = Form(default=""),
    region_code: str | None = Form(default=None),
    audio_file: UploadFile | None = File(default=None),
    sketch_file: UploadFile | None = File(default=None),
    ctx: AuthContext = Depends(get_auth_context),
) -> dict[str, object]:
    """Multimodal Agentic entry supporting voice dictation (Cloudflare Whisper) & lot sketch upload (anti-malware)."""
    ip = client_ip_from_request(request)
    rate_limiter.check(
        f"agent:multimodal:{ctx.user_id}:{ip}",
        limit=10,
        window_seconds=300,
        message="Terlalu banyak unggahan multimodal ke Agen AI.",
    )

    combined_prompt = goal_prompt.strip()
    modality = "TEXT"

    if audio_file is not None:
        audio_bytes = await read_upload_limited(
            audio_file, max_bytes=MAX_AUDIO_UPLOAD_BYTES, label="rekaman suara"
        )
        verify_audio_upload(audio_bytes, audio_file.content_type)
        transcript = await transcribe_audio(audio_bytes, audio_file.filename or "brief.webm")
        if transcript:
            combined_prompt = f"{combined_prompt} {transcript}".strip()
        modality = "AUDIO"

    if sketch_file is not None:
        sketch_bytes = await read_upload_limited(
            sketch_file, max_bytes=MAX_SKETCH_UPLOAD_BYTES, label="sketsa kavling"
        )
        verify_image_upload(sketch_bytes, max_bytes=MAX_SKETCH_UPLOAD_BYTES)
        modality = "MULTIMODAL" if modality == "AUDIO" else "SKETCH_IMAGE"

    if len(combined_prompt) < 5:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mohon masukkan instruksi teks atau rekaman suara minimal 5 karakter.",
        )

    req_model = AgentRunCreateRequest(
        project_id=project_id,
        goal_prompt=combined_prompt,
        region_code=region_code,
        input_modality=modality,  # type: ignore[arg-type]
    )
    run = await start_agent_run(req_model, user_id=ctx.user_id, db=ctx.db)
    return {"run": run}


@router.get("/runs/{run_id}")
def read_agent_run(
    run_id: UUID,
    ctx: AuthContext = Depends(get_auth_context),
) -> dict[str, object]:
    """Fetch current run status, plan steps, real agent_tool_logs, and pending gate payloads."""
    run = get_agent_run(str(run_id), user_id=ctx.user_id, db=ctx.db)
    return {"run": run}


@router.post("/runs/{run_id}/approve-layout")
def approve_layout(
    run_id: UUID,
    payload: ApproveLayoutRequest,
    ctx: AuthContext = Depends(get_auth_context),
) -> dict[str, object]:
    """Approval Gate #1 (HITL): Authorize committing chosen layout, VE options, & local shop price edits."""
    run = approve_layout_gate1(str(run_id), payload, user_id=ctx.user_id, db=ctx.db)
    return {"run": run}


@router.post("/runs/{run_id}/render-facade")
async def render_facade_endpoint(
    run_id: UUID,
    request: Request,
    style_prompt: str = Form(default="Minimalis tropis modern Indonesia"),
    snapshot_file: UploadFile = File(...),
    ctx: AuthContext = Depends(get_auth_context),
) -> dict[str, object]:
    """On-Demand 3D Snapshot -> Photorealistic Facade Render via Cloudflare Workers AI (max 3x/10m)."""
    rate_limiter.check(
        f"agent:facade:{ctx.user_id}",
        limit=3,
        window_seconds=600,
        message="Batas Render Fasad (maks 3 kali per 10 menit) telah tercapai.",
    )
    run = get_agent_run(str(run_id), user_id=ctx.user_id, db=ctx.db)
    ver_id = run.get("committed_version_id")
    ver = run.get("committed_version") or (
        _load_version_record(str(ver_id), ctx.user_id, ctx.db) if ver_id else None
    )
    lot_summary = "6x10 m"
    facing = "BARAT"
    if ver and ver.get("geometry"):
        lot = ver["geometry"].get("lot", {})
        lot_summary = f"{lot.get('width_m', 6)}x{lot.get('depth_m', 10)} m"
        facing = str(lot.get("facing", "BARAT"))

    raw = await read_upload_limited(
        snapshot_file, max_bytes=MAX_SNAPSHOT_UPLOAD_BYTES, label="snapshot 3D"
    )
    result = await render_facade_from_snapshot(
        snapshot_bytes=raw,
        style_prompt=style_prompt,
        lot_summary=lot_summary,
        facing=facing,
        user_id=ctx.user_id,
        project_id=str(run["project_id"]),
        db=ctx.db,
    )
    return {"facade": result}


@router.post("/runs/{run_id}/request-dispatch")
def prepare_dispatch(
    run_id: UUID,
    payload: RequestDispatchRequest,
    ctx: AuthContext = Depends(get_auth_context),
) -> dict[str, object]:
    """Prepare Gate #2 dispatch preview (PDF 2 Mode, Excel BoQ, & validated RFQ Webhook target)."""
    run = request_dispatch_gate2(str(run_id), payload, user_id=ctx.user_id, db=ctx.db)
    return {"run": run}


@router.post("/runs/{run_id}/approve-dispatch")
async def approve_dispatch(
    run_id: UUID,
    payload: ApproveDispatchRequest,
    request: Request,
    ctx: AuthContext = Depends(get_auth_context),
) -> dict[str, object]:
    """Approval Gate #2 (HITL): Execute Tool #7 (PDF/Excel) & Tool #8 (Anti-SSRF Webhook)."""
    ip = client_ip_from_request(request)
    rate_limiter.check(
        f"agent:dispatch:{ctx.user_id}:{ip}",
        limit=10,
        window_seconds=600,
        message="Terlalu banyak permintaan pengiriman RFQ.",
    )
    run = await approve_dispatch_gate2(str(run_id), payload, user_id=ctx.user_id, db=ctx.db)
    return {"run": run}
