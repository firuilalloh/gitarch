"""100% Backward-Compatible Frontend Bridge for https://gitarch.vercel.app (layoutApi.js).

Exposes:
  - GET /api/gemini/models
  - POST /api/generate-layout (powered by deterministic spatial_solver.py + 5-Tier llm_gateway.py)
"""

from __future__ import annotations

from fastapi import APIRouter, Request, Response

from app.agent.llm_gateway import (
    get_available_model_options,
    parse_brief_collaborative,
    synthesize_architectural_advisory,
)
from app.core.rate_limit import client_ip_from_request, rate_limiter
from app.core.security import detect_prompt_injection_signal
from app.core.utils import format_idr
from app.engines.pbg_tropical_auditor import audit_floorplan
from app.engines.rab_engine import calculate_rab
from app.engines.spatial_solver import solve_three_options, to_frontend_legacy_layout
from app.schemas.geometry import LegacyGenerateLayoutRequest, LegacyLayoutResponse, OccupantProfile

router = APIRouter(prefix="/api", tags=["Frontend Compat Bridge"])


@router.get("/gemini/models")
def list_models() -> dict[str, object]:
    """Return available AI models in the exact shape expected by frontend/src/services/layoutApi.js."""
    return get_available_model_options()


@router.post("/generate-layout", response_model=LegacyLayoutResponse)
async def generate_layout_compat(
    payload: LegacyGenerateLayoutRequest,
    request: Request,
    response: Response,
) -> LegacyLayoutResponse:
    """Deterministic zero-hallucination layout generator powered by Multi-Provider AI Collaboration."""
    ip = client_ip_from_request(request)
    rate_limiter.check(
        f"compat:generate:{ip}",
        limit=25,
        window_seconds=300,
        message="Terlalu banyak permintaan pembuatan denah.",
    )

    pref_lower = (payload.preferensi or "").lower()
    injection = detect_prompt_injection_signal(payload.preferensi)

    base_profile = OccupantProfile(
        elderly_friendly=any(k in pref_lower for k in ("lansia", "kursi roda", "orang tua")),
        include_mushola=any(k in pref_lower for k in ("mushola", "musala", "kiblat")),
        has_car=not ("tanpa carport" in pref_lower or "tanpa mobil" in pref_lower),
        bedrooms_stage1=payload.kamarTidur,
        bathrooms_stage1=payload.kamarMandi,
        plan_stage2=any(k in pref_lower for k in ("2 lantai", "lantai 2", "rumah tumbuh", "tumbuh")),
    )

    brief, model_used, _, collab_meta = await parse_brief_collaborative(
        payload.preferensi or f"Rumah {payload.lebar}x{payload.panjang}m {payload.kamarTidur} kamar tidur",
        overrides={
            "lot_width_m": payload.lebar,
            "lot_depth_m": payload.panjang,
            "occupant_profile": base_profile,
        },
        preferred_model=payload.model,
    )

    options = solve_three_options(brief)
    if "tumbuh" in pref_lower or "2 lantai" in pref_lower or "lantai 2" in pref_lower:
        selected = next(o for o in options if o.option_code == "RUMAH_TUMBUH")
    elif any(k in pref_lower for k in ("hemat", "murah", "budget ketat", "budget minim", "efisien")):
        selected = next(o for o in options if o.option_code == "BUDGET_FIRST")
    else:
        selected = next(o for o in options if o.option_code == "TROPICAL_COMFORT")

    audit = audit_floorplan(selected)
    rab = calculate_rab(
        selected,
        region_code=brief.region_code,
        target_budget_idr=brief.target_budget_idr,
        occupant_profile=brief.occupant_profile,
    )
    advisory = await synthesize_architectural_advisory(
        selected,
        audit,
        rab,
        occupant_profile=brief.occupant_profile,
        lead_contributors=list(collab_meta.get("contributors") or []),
    )

    rab_rp = format_idr(rab.total_stage1_idr)
    extra_warn = (
        " [Peringatan: teks tidak biasa diabaikan, ukuran & estimasi dikunci mesin deterministik.]"
        if injection
        else ""
    )

    if advisory.get("roles"):
        build_note = f"{advisory['buildability_review']} " if advisory.get("buildability_review") else ""
        analysis = (
            f"{advisory['executive_summary']} "
            f"{advisory['tropical_strategy']} "
            f"{advisory['budget_strategy']} "
            f"{build_note}"
            f"Data Terkunci — Skor Tropis {audit.healthy_score}/100 (Pre-PBG: {audit.pre_pbg_status}, KDB {audit.kdb_pct}%), "
            f"Estimasi RAB Tahap 1 ({rab.region_name}): {rab_rp}.{extra_warn}"
        )
    else:
        analysis = (
            f"{selected.summary_id} "
            f"Skor Tropis {audit.healthy_score}/100 (Pre-PBG: {audit.pre_pbg_status}, KDB {audit.kdb_pct}%). "
            f"Estimasi RAB Tahap 1 ({rab.region_name}): {rab_rp}.{extra_warn}"
        )

    contributors = advisory.get("contributors") or [model_used]
    response.headers["X-Gemini-Model"] = model_used
    response.headers["X-AI-Collaboration"] = ", ".join(str(c) for c in contributors[:5])
    return to_frontend_legacy_layout(selected, custom_analysis=analysis)
