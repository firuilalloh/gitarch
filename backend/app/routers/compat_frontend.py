"""100% Backward-Compatible Frontend Bridge for https://gitarch.vercel.app (layoutApi.js).

Exposes:
  - GET /api/gemini/models
  - POST /api/generate-layout (powered by deterministic spatial_solver.py + 5-Tier llm_gateway.py)
"""

from __future__ import annotations

from fastapi import APIRouter, Request, Response

from app.agent.llm_gateway import (
    detect_floor_request,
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
    detected_floors, text_cap_applied = detect_floor_request(payload.preferensi)
    requested_floors = payload.jumlahLantai if payload.jumlahLantai is not None else detected_floors
    plan_stage2 = (requested_floors == 2) if requested_floors is not None else False
    floor_cap_applied = bool(text_cap_applied and payload.jumlahLantai != 1)

    base_profile = OccupantProfile(
        elderly_friendly=any(k in pref_lower for k in ("lansia", "kursi roda", "orang tua")),
        include_mushola=any(k in pref_lower for k in ("mushola", "musala", "kiblat")),
        has_car=not ("tanpa carport" in pref_lower or "tanpa mobil" in pref_lower),
        bedrooms_stage1=payload.kamarTidur,
        bathrooms_stage1=payload.kamarMandi,
        requested_floors=requested_floors,
        plan_stage2=plan_stage2,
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
    if brief.floor_cap_applied and payload.jumlahLantai != 1:
        floor_cap_applied = True

    options = solve_three_options(brief)
    wants_budget = any(k in pref_lower for k in ("hemat", "murah", "budget ketat", "budget minim", "efisien"))
    if requested_floors == 1:
        selected = next(o for o in options if o.option_code == ("BUDGET_FIRST" if wants_budget else "TROPICAL_COMFORT"))
    elif requested_floors == 2:
        selected = next(o for o in options if o.option_code == ("BUDGET_FIRST" if wants_budget else "RUMAH_TUMBUH"))
    elif wants_budget:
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
        reasoning_mode=payload.model or "auto",
    )

    rab_rp = format_idr(rab.total_stage1_idr)
    floor_count = len(selected.floors)
    f1_rooms = selected.floors[0].rooms
    f1_built_m2 = sum(r.w * r.h for r in f1_rooms if r.is_enclosed)
    living_room = next((r for r in f1_rooms if r.room_type == "LIVING"), None)
    living_note = f"Ruang Tamu & Keluarga ({living_room.w * living_room.h:.1f} m²)" if living_room else "area publik"
    bed_count = sum(1 for r in f1_rooms if r.room_type == "BEDROOM")
    bath_count = sum(1 for r in f1_rooms if r.room_type == "BATHROOM")

    intro = str(advisory.get("executive_summary") or selected.summary_id).strip()
    points: list[str] = []
    if floor_count >= 2:
        f2_rooms = selected.floors[1].rooms
        f2_built_m2 = sum(r.w * r.h for r in f2_rooms if r.is_enclosed)
        f2_bed_count = sum(1 for r in f2_rooms if r.room_type == "BEDROOM")
        stair_spec = selected.stairs[0] if selected.stairs else None
        stair_txt = (
            f" dengan tangga sejajar ({stair_spec.width:.2f}×{stair_spec.depth:.2f} m)"
            if stair_spec
            else " dengan tangga sejajar vertikal"
        )
        points.append(
            f"Konfigurasi Ruang (2 Lantai): Lantai 1 ({f1_built_m2:.1f} m²) memusatkan {living_note}, Dapur, "
            f"{bed_count} KT, dan {bath_count} KM/WC kompak via Koridor Utama; Lantai 2 ({f2_built_m2:.1f} m²) "
            f"memuat {f2_bed_count} kamar atas, ruang keluarga/kerja, dan KM/WC bertumpuk vertikal{stair_txt}."
        )
    else:
        points.append(
            f"Konfigurasi Ruang (1 Lantai): {living_note} (luas tertutup {f1_built_m2:.1f} m²) terhubung langsung "
            f"ke Teras Depan dan Dapur; {bed_count} kamar tidur & {bath_count} KM/WC kompak terisolasi via Koridor Utama "
            f"tanpa pintu keluar pada ruang privat."
        )

    tropical_txt = str(advisory.get("tropical_strategy") or "").strip()
    if tropical_txt:
        points.append(f"Pencahayaan & Sirkulasi: {tropical_txt}")

    budget_parts = [
        str(advisory.get("budget_strategy") or "").strip(),
        str(advisory.get("ve_priority_tip") or "").strip(),
    ]
    budget_txt = " ".join(p for p in budget_parts if p)
    if budget_txt:
        points.append(f"Strategi Anggaran & VE: {budget_txt}")

    build_txt = str(advisory.get("buildability_review") or "").strip()
    if build_txt:
        points.append(f"Struktur & Kelaikan: {build_txt}")

    stage2_rab_txt = (
        f" · Estimasi Tahap 2 (Lt. 2): {format_idr(rab.total_stage2_idr)}"
        if floor_count >= 2 and rab.total_stage2_idr > 0
        else ""
    )
    points.append(
        f"Ringkasan Teknis: {floor_count} Lantai · Skor Kesehatan {audit.healthy_score}/100 (Pre-PBG: {audit.pre_pbg_status}) · "
        f"KDB {audit.kdb_pct}% · Ruang Terbuka {audit.open_space_pct}% · "
        f"Estimasi RAB Tahap 1 ({rab.region_name}): {rab_rp}{stage2_rab_txt}."
    )
    if floor_cap_applied:
        points.append(
            "Batas Lantai Hunian: Konfigurasi hunian dibatasi maksimal 2 lantai untuk keandalan struktur rumah tinggal; "
            "permintaan di atas 2 lantai disesuaikan otomatis menjadi 2 lantai penuh."
        )
    if injection:
        points.append("Keamanan: pola instruksi tidak biasa diabaikan; ukuran ruang & RAB dikunci mesin deterministik.")

    bullets_block = "\n".join(f"• {pt}" for pt in points)
    analysis = f"{intro}\n\n{bullets_block}"

    contributors = advisory.get("contributors") or [model_used]
    response.headers["X-Gemini-Model"] = model_used
    response.headers["X-AI-Collaboration"] = ", ".join(str(c) for c in contributors[:5])
    return to_frontend_legacy_layout(
        selected,
        custom_analysis=analysis,
        analysis_points=points,
    )
