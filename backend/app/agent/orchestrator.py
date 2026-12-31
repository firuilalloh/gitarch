"""8-Tool Agentic Orchestrator with Strict 2-Gate HITL State Machine & Real agent_tool_logs."""

from __future__ import annotations

import logging
import threading
import time
import uuid
from typing import Any

from fastapi import HTTPException, status

from app.agent.llm_gateway import parse_brief_collaborative, synthesize_architectural_advisory
from app.agent.webhook_dispatcher import dispatch_rfq_webhook, resolve_webhook_target
from app.core.config import Settings, get_settings
from app.core.security import detect_prompt_injection_signal, sanitize_untrusted_prompt_text
from app.core.utils import sanitize_price_overrides, utc_now_iso
from app.data.regional_prices import get_region_items, resolve_region_code

logger = logging.getLogger(__name__)
from app.engines.exporters import generate_excel_boq, generate_pdf_dossier
from app.engines.pbg_tropical_auditor import audit_floorplan
from app.engines.rab_engine import calculate_rab
from app.engines.spatial_solver import solve_three_options, to_frontend_legacy_layout
from app.schemas.agent import (
    AgentRunCreateRequest,
    ApproveDispatchRequest,
    ApproveLayoutRequest,
    RequestDispatchRequest,
    ToolLogEntry,
)
from app.schemas.geometry import FloorplanGeometry, OccupantProfile
from app.schemas.rab import RabCalculationResult, TropicalAuditResult

# Thread-safe in-memory mirror (used for offline tests and as fast fallback when DB tables aren't migrated yet)
_mem_lock = threading.Lock()
_mem_runs: dict[str, dict[str, Any]] = {}
_mem_versions: dict[str, dict[str, Any]] = {}


def clear_memory_store() -> None:
    with _mem_lock:
        _mem_runs.clear()
        _mem_versions.clear()


def get_memory_version(version_id: str, user_id: str) -> dict[str, Any] | None:
    with _mem_lock:
        ver = _mem_versions.get(version_id)
        if ver and ver.get("user_id") == user_id:
            return ver
    return None


def _load_version_record(version_id: str, user_id: str, db: Any | None = None) -> dict[str, Any] | None:
    """Load committed floorplan version from memory cache or directly from live Supabase."""
    cached = get_memory_version(version_id, user_id)
    if cached:
        return cached
    if db is None or not version_id:
        return None
    try:
        res = (
            db.table("floorplan_versions")
            .select("*")
            .eq("id", version_id)
            .eq("user_id", user_id)
            .execute()
        )
        if not res.data:
            return None
        row = res.data[0]
        title = "Proyek GitArch"
        proj_id = row.get("project_id")
        if proj_id:
            proj_res = (
                db.table("projects")
                .select("title")
                .eq("id", proj_id)
                .eq("user_id", user_id)
                .execute()
            )
            if proj_res.data and proj_res.data[0].get("title"):
                title = str(proj_res.data[0]["title"])
        geom = FloorplanGeometry.model_validate(row["geometry_json"])
        return {
            "id": row["id"],
            "project_id": row["project_id"],
            "user_id": row["user_id"],
            "title": title,
            "version_number": row["version_number"],
            "option_code": row["option_code"],
            "option_label": row["option_label"],
            "geometry": row["geometry_json"],
            "legacy_layout": to_frontend_legacy_layout(geom).model_dump(),
            "audit": row["audit_result_json"],
            "rab": row["rab_result_json"],
            "total_rab_stage1_idr": int(row["total_rab_stage1_idr"]),
            "total_rab_stage2_idr": int(row["total_rab_stage2_idr"]),
            "is_approved_by_human": bool(row["is_approved_by_human"]),
            "approved_at": row.get("approved_at"),
        }
    except Exception:
        return None


def _record_tool_log(
    run_state: dict[str, Any],
    *,
    tool_name: str,
    log_status: str,
    tool_input: dict[str, Any],
    tool_output_summary: dict[str, Any],
    duration_ms: int,
    db: Any | None = None,
) -> ToolLogEntry:
    step_order = max((int(t.get("step_order", 0)) for t in run_state["tool_logs"]), default=0) + 1
    entry = ToolLogEntry(
        step_order=step_order,
        tool_name=tool_name,
        status=log_status,  # type: ignore[arg-type]
        tool_input_json=tool_input,
        tool_output_summary_json=tool_output_summary,
        duration_ms=max(0, int(duration_ms)),
        created_at=utc_now_iso(),
    )
    run_state["tool_logs"].append(entry.model_dump())

    if db is not None and run_state.get("persisted_to_db"):
        try:
            db.table("agent_tool_logs").insert(
                {
                    "run_id": run_state["id"],
                    "user_id": run_state["user_id"],
                    "step_order": step_order,
                    "tool_name": tool_name,
                    "status": log_status,
                    "tool_input_json": tool_input,
                    "tool_output_summary_json": tool_output_summary,
                    "duration_ms": max(0, int(duration_ms)),
                }
            ).execute()
        except Exception as exc:
            logger.warning("Failed to persist agent_tool_logs step %s: %s", step_order, type(exc).__name__)
    return entry


def _load_db_hspk_items(db: Any | None, region_code: str) -> list[dict[str, Any]]:
    if db is not None:
        try:
            res = db.table("hspk_items").select("*").eq("region_code", region_code).execute()
            if res.data:
                return list(res.data)
        except Exception:
            pass
    return get_region_items(region_code)


async def start_agent_run(
    payload: AgentRunCreateRequest,
    *,
    user_id: str,
    db: Any | None = None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Execute Tools 1–5 autonomously and pause strictly at Approval Gate #1 (AWAITING_APPROVAL_LAYOUT)."""
    cfg = settings or get_settings()
    run_id = str(uuid.uuid4())
    project_id = str(payload.project_id) if payload.project_id else str(uuid.uuid4())
    clean_overrides = sanitize_price_overrides(payload.custom_price_overrides)

    injection_flagged = detect_prompt_injection_signal(payload.goal_prompt)
    safe_prompt = sanitize_untrusted_prompt_text(payload.goal_prompt, max_length=2000)

    run_state: dict[str, Any] = {
        "id": run_id,
        "project_id": project_id,
        "user_id": user_id,
        "goal_prompt": safe_prompt,
        "input_modality": payload.input_modality,
        "status": "RUNNING",
        "plan_steps": [],
        "tool_logs": [],
        "pending_proposal": None,
        "committed_version_id": None,
        "gate1_decision": None,
        "gate1_decided_at": None,
        "pending_dispatch": None,
        "gate2_decision": None,
        "gate2_decided_at": None,
        "model_used": None,
        "prompt_injection_flagged": injection_flagged,
        "warnings": (
            ["Teks instruksi memuat pola tidak biasa; sistem mengunci ukuran & perhitungan RAB secara deterministik."]
            if injection_flagged
            else []
        ),
        "persisted_to_db": False,
        "created_at": utc_now_iso(),
        "updated_at": utc_now_iso(),
    }

    # --- TOOL #1: parse_brief_and_site (1x LLM via 5-Tier Free Gateway + Zero-PII) ---
    t0 = time.perf_counter()
    explicit_overrides = {
        k: v
        for k, v in {
            "region_code": payload.region_code,
            "lot_shape": payload.lot_shape,
            "lot_width_m": payload.lot_width_m,
            "lot_depth_m": payload.lot_depth_m,
            "lot_facing": payload.lot_facing,
            "soil_type": payload.soil_type,
            "target_budget_idr": payload.target_budget_idr,
            "occupant_profile": payload.occupant_profile,
        }.items()
        if v is not None
    }
    brief, model_used, was_cached, brief_collab = await parse_brief_collaborative(
        safe_prompt, overrides=explicit_overrides, settings=cfg
    )
    t1_ms = int((time.perf_counter() - t0) * 1000)
    run_state["model_used"] = model_used
    run_state["plan_steps"] = brief.plan_steps
    if brief.floor_cap_applied:
        run_state["warnings"].append(
            "Konfigurasi hunian dibatasi maksimal 2 lantai untuk keandalan struktur rumah tinggal; permintaan di atas 2 lantai disesuaikan otomatis menjadi 2 lantai penuh."
        )

    # Persist initial project & agent_runs record to Supabase (strictly honoring live RLS policies)
    if db is not None:
        try:
            if not payload.project_id:
                proj_res = (
                    db.table("projects")
                    .insert(
                        {
                            "id": project_id,
                            "user_id": user_id,
                            "title": brief.title,
                            "tag": f"Tipe {int(round(brief.lot_width_m * brief.lot_depth_m * 0.6))} • Tropis",
                            "width": brief.lot_width_m,
                            "length": brief.lot_depth_m,
                            "rooms_count": 0,
                            "kdb": 60,
                            "layout_json": {},
                            "brief_text": safe_prompt,
                            "region_code": brief.region_code,
                            "lot_shape": brief.lot_shape,
                            "lot_width_m": brief.lot_width_m,
                            "lot_depth_m": brief.lot_depth_m,
                            "lot_facing": brief.lot_facing,
                            "soil_type": brief.soil_type,
                            "target_budget_idr": brief.target_budget_idr,
                            "occupant_profile_json": brief.occupant_profile.model_dump(),
                            "custom_price_overrides_json": clean_overrides,
                        }
                    )
                    .execute()
                )
                if proj_res.data:
                    project_id = str(proj_res.data[0]["id"])
                    run_state["project_id"] = project_id

            # Live RLS agent_runs_insert_own requires status='QUEUED' on INSERT, then UPDATE to RUNNING
            db.table("agent_runs").insert(
                {
                    "id": run_id,
                    "project_id": project_id,
                    "user_id": user_id,
                    "goal_prompt": safe_prompt,
                    "input_modality": payload.input_modality,
                    "status": "QUEUED",
                    "plan_steps_json": brief.plan_steps,
                    "model_used": model_used,
                    "prompt_injection_flagged": injection_flagged,
                }
            ).execute()
            db.table("agent_runs").update({"status": "RUNNING"}).eq("id", run_id).eq("user_id", user_id).execute()
            run_state["persisted_to_db"] = True
        except Exception as exc:
            logger.warning("Failed to persist initial agent run to Supabase: %s", type(exc).__name__)
            run_state["persisted_to_db"] = False

    _record_tool_log(
        run_state,
        tool_name="parse_brief_and_site",
        log_status="SUCCESS",
        tool_input={"modality": payload.input_modality, "prompt_chars": len(safe_prompt)},
        tool_output_summary={
            "model_used": model_used,
            "cached": was_cached,
            "collaboration_mode": brief_collab.get("mode"),
            "contributors": brief_collab.get("contributors"),
            "consensus_agreed": brief_collab.get("consensus_agreed"),
            "enriched_fields": brief_collab.get("enriched_fields"),
            "lot": f"{brief.lot_width_m}x{brief.lot_depth_m}m ({brief.lot_shape})",
            "region_code": brief.region_code,
            "target_budget_idr": brief.target_budget_idr,
        },
        duration_ms=t1_ms,
        db=db,
    )

    # --- TOOL #2: solve_spatial_layout (0x LLM — 100% Pure Python + 4 Invariants) ---
    t0 = time.perf_counter()
    options: list[FloorplanGeometry] = solve_three_options(brief)
    t2_ms = int((time.perf_counter() - t0) * 1000)
    _record_tool_log(
        run_state,
        tool_name="solve_spatial_layout",
        log_status="SUCCESS",
        tool_input={"lot": f"{brief.lot_width_m}x{brief.lot_depth_m}", "shape": brief.lot_shape},
        tool_output_summary={
            "options_generated": [o.option_code for o in options],
            "all_invariants_passed": all(o.invariants_verified.all_passed for o in options),
        },
        duration_ms=t2_ms,
        db=db,
    )

    # --- TOOL #3: audit_tropical_mep_pbg (0x LLM — Rule Engine) ---
    t0 = time.perf_counter()
    audits: dict[str, TropicalAuditResult] = {o.option_code: audit_floorplan(o) for o in options}
    t3_ms = int((time.perf_counter() - t0) * 1000)
    _record_tool_log(
        run_state,
        tool_name="audit_tropical_mep_pbg",
        log_status="SUCCESS",
        tool_input={"facing": brief.lot_facing, "soil_type": brief.soil_type},
        tool_output_summary={
            code: {"healthy_score": a.healthy_score, "pre_pbg": a.pre_pbg_status, "kdb_pct": a.kdb_pct}
            for code, a in audits.items()
        },
        duration_ms=t3_ms,
        db=db,
    )

    # --- TOOL #4: query_hspk_and_calculate_rab (0x LLM — Supabase DB Query + Deterministic Integer IDR) ---
    t0 = time.perf_counter()
    hspk_rows = _load_db_hspk_items(db, brief.region_code)
    rabs: dict[str, RabCalculationResult] = {
        o.option_code: calculate_rab(
            o,
            region_code=brief.region_code,
            target_budget_idr=brief.target_budget_idr,
            occupant_profile=brief.occupant_profile,
            custom_price_overrides=clean_overrides,
            db_items_override=hspk_rows,
        )
        for o in options
    }
    t4_ms = int((time.perf_counter() - t0) * 1000)
    primary_rab = rabs["RUMAH_TUMBUH"]
    _record_tool_log(
        run_state,
        tool_name="query_hspk_and_calculate_rab",
        log_status="SUCCESS",
        tool_input={"region_code": brief.region_code, "items_queried": len(hspk_rows)},
        tool_output_summary={
            "rumah_tumbuh_stage1_idr": primary_rab.total_stage1_idr,
            "target_budget_idr": brief.target_budget_idr,
            "is_over_budget": primary_rab.is_over_budget,
            "over_budget_delta_idr": primary_rab.over_budget_delta_idr,
        },
        duration_ms=t4_ms,
        db=db,
    )

    # --- TOOL #5: propose_value_engineering (Adaptive Self-Correction when over-budget!) ---
    adaptive_ve_triggered = primary_rab.is_over_budget
    recommended_ve_codes: list[str] = []
    projected_after_ve_idr = primary_rab.total_stage1_idr

    if adaptive_ve_triggered and primary_rab.ve_suggestions:
        t0 = time.perf_counter()
        running_total = primary_rab.total_stage1_idr
        for sugg in sorted(primary_rab.ve_suggestions, key=lambda s: s.savings_idr, reverse=True):
            recommended_ve_codes.append(sugg.ve_code)
            running_total = max(0, running_total - sugg.savings_idr)
            if running_total <= brief.target_budget_idr:
                break
        simulated_rab = calculate_rab(
            next(o for o in options if o.option_code == "RUMAH_TUMBUH"),
            region_code=brief.region_code,
            target_budget_idr=brief.target_budget_idr,
            occupant_profile=brief.occupant_profile,
            custom_price_overrides=clean_overrides,
            apply_ve_codes=recommended_ve_codes,
            db_items_override=hspk_rows,
        )
        projected_after_ve_idr = simulated_rab.total_stage1_idr
        t5_ms = int((time.perf_counter() - t0) * 1000)
        _record_tool_log(
            run_state,
            tool_name="propose_value_engineering",
            log_status="WAITING_HITL",
            tool_input={"over_budget_delta_idr": primary_rab.over_budget_delta_idr},
            tool_output_summary={
                "recommended_ve_codes": recommended_ve_codes,
                "before_idr": primary_rab.total_stage1_idr,
                "after_ve_idr": projected_after_ve_idr,
                "savings_idr": primary_rab.total_stage1_idr - projected_after_ve_idr,
                "waiting_gate": "APPROVAL_GATE_1",
            },
            duration_ms=t5_ms,
            db=db,
        )

    # Parallel Specialist AI Advisory Panel (Senior Architect 120B + Budget/VE Advisor on locked facts)
    primary_geom = next(o for o in options if o.option_code == "RUMAH_TUMBUH")
    advisory_panel = await synthesize_architectural_advisory(
        primary_geom,
        audits["RUMAH_TUMBUH"],
        primary_rab,
        occupant_profile=brief.occupant_profile,
        lead_contributors=list(brief_collab.get("contributors") or []),
        settings=cfg,
    )

    # STOP strictly at Approval Gate #1
    pending_proposal = {
        "brief": brief.model_dump(),
        "adaptive_ve_triggered": adaptive_ve_triggered,
        "recommended_ve_codes": recommended_ve_codes,
        "projected_after_ve_idr": projected_after_ve_idr,
        "ai_collaboration": {
            "brief_consensus": brief_collab,
            "advisory_panel": advisory_panel,
        },
        "options": [
            {
                "option_code": o.option_code,
                "option_label": o.option_label,
                "geometry": o.model_dump(),
                "legacy_layout": to_frontend_legacy_layout(o).model_dump(),
                "audit": audits[o.option_code].model_dump(),
                "rab": rabs[o.option_code].model_dump(),
            }
            for o in options
        ],
    }

    run_state["status"] = "AWAITING_APPROVAL_LAYOUT"
    run_state["pending_proposal"] = pending_proposal
    run_state["updated_at"] = utc_now_iso()

    if db is not None and run_state.get("persisted_to_db"):
        try:
            db.table("agent_runs").update(
                {
                    "status": "AWAITING_APPROVAL_LAYOUT",
                    "pending_proposal_json": pending_proposal,
                }
            ).eq("id", run_id).eq("user_id", user_id).execute()
        except Exception:
            pass

    with _mem_lock:
        _mem_runs[run_id] = run_state

    return run_state


def get_agent_run(run_id: str, *, user_id: str, db: Any | None = None) -> dict[str, Any]:
    with _mem_lock:
        cached = _mem_runs.get(run_id)
        if cached and cached.get("user_id") == user_id:
            return cached

    if db is not None:
        try:
            res = db.table("agent_runs").select("*").eq("id", run_id).eq("user_id", user_id).execute()
            if res.data:
                row = res.data[0]
                logs_res = (
                    db.table("agent_tool_logs")
                    .select("*")
                    .eq("run_id", run_id)
                    .order("step_order", desc=False)
                    .execute()
                )
                return {
                    "id": row["id"],
                    "project_id": row["project_id"],
                    "user_id": row["user_id"],
                    "goal_prompt": row["goal_prompt"],
                    "input_modality": row["input_modality"],
                    "status": row["status"],
                    "plan_steps": row.get("plan_steps_json") or [],
                    "tool_logs": logs_res.data or [],
                    "pending_proposal": row.get("pending_proposal_json"),
                    "committed_version_id": row.get("committed_version_id"),
                    "gate1_decision": row.get("gate1_decision"),
                    "gate1_decided_at": row.get("gate1_decided_at"),
                    "pending_dispatch": row.get("pending_dispatch_json"),
                    "gate2_decision": row.get("gate2_decision"),
                    "gate2_decided_at": row.get("gate2_decided_at"),
                    "model_used": row.get("model_used"),
                    "prompt_injection_flagged": bool(row.get("prompt_injection_flagged")),
                    "persisted_to_db": True,
                    "created_at": row.get("created_at"),
                    "updated_at": row.get("updated_at"),
                }
        except Exception:
            pass

    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sesi agen tidak ditemukan.")


def approve_layout_gate1(
    run_id: str,
    payload: ApproveLayoutRequest,
    *,
    user_id: str,
    db: Any | None = None,
) -> dict[str, Any]:
    """Approval Gate #1: Enforces AWAITING_APPROVAL_LAYOUT state and executes Tool #6 commit_approved_plan."""
    run_state = get_agent_run(run_id, user_id=user_id, db=db)

    if run_state["status"] != "AWAITING_APPROVAL_LAYOUT":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Approval Gate #1 tidak dapat diproses pada status '{run_state['status']}'.",
        )

    decided_at = utc_now_iso()
    if payload.decision == "REJECTED":
        run_state["status"] = "REJECTED"
        run_state["gate1_decision"] = "REJECTED"
        run_state["gate1_decided_at"] = decided_at
        run_state["updated_at"] = decided_at
        if db is not None and run_state.get("persisted_to_db"):
            try:
                db.table("agent_runs").update(
                    {"status": "REJECTED", "gate1_decision": "REJECTED", "gate1_decided_at": decided_at}
                ).eq("id", run_id).eq("user_id", user_id).execute()
            except Exception as exc:
                logger.warning("Failed to persist Gate #1 rejection: %s", type(exc).__name__)
        with _mem_lock:
            _mem_runs[run_id] = run_state
        return run_state

    t0 = time.perf_counter()
    proposal = run_state.get("pending_proposal") or {}
    opt_entry = next(
        (o for o in proposal.get("options", []) if o["option_code"] == payload.selected_option_code),
        proposal.get("options", [None])[0],
    )
    if not opt_entry:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Opsi denah terpilih tidak ditemukan.")

    geometry = FloorplanGeometry.model_validate(opt_entry["geometry"])
    if not geometry.invariants_verified.all_passed:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Denah gagal lulus 4 Invariant geometris dan ditolak sebelum disimpan.",
        )

    brief_dict = proposal.get("brief") or {}
    region_code = resolve_region_code(brief_dict.get("region_code"))
    occupant_prof = OccupantProfile.model_validate(brief_dict.get("occupant_profile") or {})
    hspk_rows = _load_db_hspk_items(db, region_code)
    clean_overrides = sanitize_price_overrides(payload.custom_price_overrides)

    # Recalculate RAB deterministically with user's chosen VE codes & local shop price overrides
    final_rab = calculate_rab(
        geometry,
        region_code=region_code,
        target_budget_idr=int(brief_dict.get("target_budget_idr") or 180_000_000),
        occupant_profile=occupant_prof,
        custom_price_overrides=clean_overrides,
        apply_ve_codes=payload.apply_ve_codes,
        include_future_proof_foundation=payload.include_future_proof_foundation,
        db_items_override=hspk_rows,
    )
    final_audit = TropicalAuditResult.model_validate(opt_entry["audit"])

    version_id = str(uuid.uuid4())
    version_num = 1
    legacy_layout_dict = to_frontend_legacy_layout(geometry).model_dump()
    floor1_rooms = geometry.floors[0].rooms
    built_area_stage1 = sum(r.w * r.h for r in floor1_rooms if r.is_enclosed)
    if db is not None and run_state.get("persisted_to_db"):
        try:
            ver_list = (
                db.table("floorplan_versions")
                .select("version_number")
                .eq("project_id", run_state["project_id"])
                .order("version_number", desc=True)
                .limit(1)
                .execute()
            )
            if ver_list.data:
                version_num = int(ver_list.data[0]["version_number"]) + 1

            # Live RLS versions_insert_own requires is_approved_by_human=False & approved_at=None on INSERT,
            # followed by UPDATE once human Gate #1 authorization is confirmed.
            db.table("floorplan_versions").insert(
                {
                    "id": version_id,
                    "project_id": run_state["project_id"],
                    "user_id": user_id,
                    "version_number": version_num,
                    "option_code": geometry.option_code,
                    "option_label": geometry.option_label,
                    "geometry_json": geometry.model_dump(),
                    "invariants_passed": True,
                    "audit_result_json": final_audit.model_dump(),
                    "rab_result_json": final_rab.model_dump(),
                    "total_rab_stage1_idr": final_rab.total_stage1_idr,
                    "total_rab_stage2_idr": final_rab.total_stage2_idr,
                    "is_approved_by_human": False,
                    "approved_at": None,
                }
            ).execute()
            db.table("floorplan_versions").update(
                {
                    "is_approved_by_human": True,
                    "approved_at": decided_at,
                }
            ).eq("id", version_id).eq("user_id", user_id).execute()
            approved_budget = int(brief_dict.get("target_budget_idr") or final_rab.total_stage1_idr or 180_000_000)
            approved_budget = max(50_000_000, min(5_000_000_000, approved_budget))
            db.table("projects").update(
                {
                    "active_version_id": version_id,
                    "tag": f"Tipe {int(round(built_area_stage1))} • {geometry.option_label[:32]}",
                    "width": geometry.lot.width_m,
                    "length": geometry.lot.depth_m,
                    "lot_width_m": geometry.lot.width_m,
                    "lot_depth_m": geometry.lot.depth_m,
                    "lot_shape": geometry.lot.shape,
                    "lot_facing": geometry.lot.facing,
                    "soil_type": geometry.lot.soil_type,
                    "region_code": region_code,
                    "target_budget_idr": approved_budget,
                    "brief_text": str(run_state.get("goal_prompt") or "")[:3000],
                    "occupant_profile_json": occupant_prof.model_dump(),
                    "rooms_count": len(floor1_rooms),
                    "kdb": final_audit.kdb_pct,
                    "layout_json": legacy_layout_dict,
                    "custom_price_overrides_json": clean_overrides,
                }
            ).eq("id", run_state["project_id"]).eq("user_id", user_id).execute()
            db.table("agent_runs").update(
                {
                    "status": "LAYOUT_COMMITTED",
                    "committed_version_id": version_id,
                    "gate1_decision": "APPROVED",
                    "gate1_decided_at": decided_at,
                }
            ).eq("id", run_id).eq("user_id", user_id).execute()
        except Exception as exc:
            logger.warning("Failed to persist Gate #1 approval to Supabase: %s", type(exc).__name__)

    version_record = {
        "id": version_id,
        "project_id": run_state["project_id"],
        "user_id": user_id,
        "title": brief_dict.get("title") or "Proyek GitArch",
        "version_number": version_num,
        "option_code": geometry.option_code,
        "option_label": geometry.option_label,
        "geometry": geometry.model_dump(),
        "legacy_layout": legacy_layout_dict,
        "audit": final_audit.model_dump(),
        "rab": final_rab.model_dump(),
        "total_rab_stage1_idr": final_rab.total_stage1_idr,
        "total_rab_stage2_idr": final_rab.total_stage2_idr,
        "advisory": (proposal.get("ai_collaboration") or {}).get("advisory_panel"),
        "is_approved_by_human": True,
        "approved_at": decided_at,
    }
    t6_ms = int((time.perf_counter() - t0) * 1000)

    _record_tool_log(
        run_state,
        tool_name="commit_approved_plan",
        log_status="SUCCESS",
        tool_input={
            "selected_option_code": geometry.option_code,
            "applied_ve_codes": payload.apply_ve_codes,
            "local_overrides_count": len(payload.custom_price_overrides),
        },
        tool_output_summary={
            "committed_version_id": version_id,
            "version_number": version_num,
            "final_stage1_idr": final_rab.total_stage1_idr,
            "invariants_passed": True,
        },
        duration_ms=t6_ms,
        db=db,
    )

    run_state["status"] = "LAYOUT_COMMITTED"
    run_state["committed_version_id"] = version_id
    run_state["committed_version"] = version_record
    run_state["gate1_decision"] = "APPROVED"
    run_state["gate1_decided_at"] = decided_at
    run_state["updated_at"] = decided_at

    with _mem_lock:
        _mem_versions[version_id] = version_record
        _mem_runs[run_id] = run_state

    return run_state


def request_dispatch_gate2(
    run_id: str,
    payload: RequestDispatchRequest,
    *,
    user_id: str,
    db: Any | None = None,
) -> dict[str, Any]:
    """Prepare Gate #2 preview (PDF 2 Mode, Excel BoQ, & validated RFQ target) and pause for human approval."""
    run_state = get_agent_run(run_id, user_id=user_id, db=db)

    if run_state["status"] not in ("LAYOUT_COMMITTED", "AWAITING_APPROVAL_DISPATCH"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Harus menyetujui denah di Approval Gate #1 terlebih dahulu sebelum menyiapkan pengiriman.",
        )

    # Pre-validate real HTTPS partner webhook URL against SSRF right during Gate #2 preview
    _, safe_host, target_type = resolve_webhook_target(payload.custom_webhook_url)

    ver_id = run_state.get("committed_version_id")
    ver = run_state.get("committed_version") or (_load_version_record(str(ver_id), user_id, db) if ver_id else None)
    if not ver:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Versi denah tersimpan tidak ditemukan.")

    preview = {
        "version_id": ver["id"],
        "project_title": ver["title"],
        "partner_label": sanitize_untrusted_prompt_text(payload.partner_label, max_length=120),
        "target_type": target_type,
        "target_host": safe_host,
        "note_for_partner": sanitize_untrusted_prompt_text(payload.note_for_partner, max_length=500),
        "files_to_generate": [
            f"/api/v1/exports/{ver['id']}/pdf?mode=owner",
            f"/api/v1/exports/{ver['id']}/pdf?mode=builder",
            f"/api/v1/exports/{ver['id']}/xlsx",
        ],
        "rab_stage1_idr": ver["total_rab_stage1_idr"],
        "rab_stage2_idr": ver["total_rab_stage2_idr"],
    }

    run_state["status"] = "AWAITING_APPROVAL_DISPATCH"
    run_state["pending_dispatch"] = preview
    run_state["updated_at"] = utc_now_iso()

    if db is not None and run_state.get("persisted_to_db"):
        try:
            db.table("agent_runs").update(
                {"status": "AWAITING_APPROVAL_DISPATCH", "pending_dispatch_json": preview}
            ).eq("id", run_id).eq("user_id", user_id).execute()
        except Exception as exc:
            logger.warning("Failed to persist Gate #2 preview: %s", type(exc).__name__)

    with _mem_lock:
        _mem_runs[run_id] = run_state

    return run_state


async def approve_dispatch_gate2(
    run_id: str,
    payload: ApproveDispatchRequest,
    *,
    user_id: str,
    db: Any | None = None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Approval Gate #2: Enforces AWAITING_APPROVAL_DISPATCH state, runs Tool #7 (PDF/Excel) & Tool #8 (Webhook)."""
    run_state = get_agent_run(run_id, user_id=user_id, db=db)

    if run_state["status"] != "AWAITING_APPROVAL_DISPATCH":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Approval Gate #2 tidak dapat diproses pada status '{run_state['status']}'.",
        )

    decided_at = utc_now_iso()
    if payload.decision == "REJECTED":
        run_state["status"] = "LAYOUT_COMMITTED"
        run_state["gate2_decision"] = "REJECTED"
        run_state["gate2_decided_at"] = decided_at
        run_state["updated_at"] = decided_at
        if db is not None and run_state.get("persisted_to_db"):
            try:
                db.table("agent_runs").update(
                    {"status": "LAYOUT_COMMITTED", "gate2_decision": "REJECTED", "gate2_decided_at": decided_at}
                ).eq("id", run_id).eq("user_id", user_id).execute()
            except Exception as exc:
                logger.warning("Failed to persist Gate #2 rejection: %s", type(exc).__name__)
        with _mem_lock:
            _mem_runs[run_id] = run_state
        return run_state

    ver_id = str(run_state.get("committed_version_id") or "")
    ver = run_state.get("committed_version") or _load_version_record(ver_id, user_id, db)
    if not ver:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Versi denah untuk ekspor tidak ditemukan.")

    geometry = FloorplanGeometry.model_validate(ver["geometry"])
    audit = TropicalAuditResult.model_validate(ver["audit"])
    rab = RabCalculationResult.model_validate(ver["rab"])

    # --- TOOL #7: generate_dossier_files (0x LLM — PDF 2 Mode + Excel BoQ Anti-Formula-Injection) ---
    t0 = time.perf_counter()
    advisory_notes = ver.get("advisory")
    pdf_owner = generate_pdf_dossier(
        project_title=ver["title"], geometry=geometry, audit=audit, rab=rab, mode="owner", advisory=advisory_notes
    )
    pdf_builder = generate_pdf_dossier(
        project_title=ver["title"], geometry=geometry, audit=audit, rab=rab, mode="builder", advisory=advisory_notes
    )
    xlsx_boq = generate_excel_boq(project_title=ver["title"], geometry=geometry, audit=audit, rab=rab)
    t7_ms = int((time.perf_counter() - t0) * 1000)

    _record_tool_log(
        run_state,
        tool_name="generate_dossier_files",
        log_status="SUCCESS",
        tool_input={"version_id": ver_id},
        tool_output_summary={
            "pdf_owner_bytes": len(pdf_owner),
            "pdf_builder_bytes": len(pdf_builder),
            "xlsx_boq_bytes": len(xlsx_boq),
        },
        duration_ms=t7_ms,
        db=db,
    )

    # --- TOOL #8: dispatch_rfq_webhook (0x LLM — Anti-SSRF HTTPS POST) ---
    t0 = time.perf_counter()
    preview = run_state.get("pending_dispatch") or {}
    lot_summary = f"{geometry.lot.width_m:g}×{geometry.lot.depth_m:g} m ({geometry.lot.shape}, hadap {geometry.lot.facing})"
    wh_res = await dispatch_rfq_webhook(
        project_title=ver["title"],
        region_name=rab.region_name,
        option_label=geometry.option_label,
        lot_summary=lot_summary,
        stage1_rab_idr=rab.total_stage1_idr,
        stage2_rab_idr=rab.total_stage2_idr,
        healthy_score=audit.healthy_score,
        pre_pbg_status=audit.pre_pbg_status,
        partner_label=str(preview.get("partner_label") or "Mitra Arsitek"),
        note_for_partner=str(preview.get("note_for_partner") or ""),
        custom_webhook_url=payload.custom_webhook_url,
        approved_by_user_at=decided_at,
        settings=settings,
    )
    t8_ms = int((time.perf_counter() - t0) * 1000)

    _record_tool_log(
        run_state,
        tool_name="dispatch_rfq_webhook",
        log_status="SUCCESS" if wh_res.delivered else "FAILED",
        tool_input={"target_type": wh_res.target_type, "target_host": wh_res.target_host},
        tool_output_summary={
            "http_status": wh_res.http_status,
            "delivered": wh_res.delivered,
            "error_reason": wh_res.error_reason,
        },
        duration_ms=t8_ms,
        db=db,
    )

    if db is not None and run_state.get("persisted_to_db"):
        try:
            # Update agent_runs with gate2_decision='APPROVED' FIRST so live RLS webhook_insert_own passes
            db.table("agent_runs").update(
                {
                    "status": "COMPLETED",
                    "gate2_decision": "APPROVED",
                    "gate2_decided_at": decided_at,
                }
            ).eq("id", run_id).eq("user_id", user_id).execute()
            db.table("webhook_dispatches").insert(
                {
                    "project_id": run_state["project_id"],
                    "run_id": run_id,
                    "version_id": ver_id,
                    "user_id": user_id,
                    "target_type": wh_res.target_type,
                    "target_host": wh_res.target_host,
                    "payload_summary_json": wh_res.payload_summary,
                    "http_status": wh_res.http_status,
                    "delivered": wh_res.delivered,
                    "error_reason": wh_res.error_reason,
                    "approved_by_user_at": decided_at,
                }
            ).execute()
        except Exception as exc:
            logger.warning("Failed to persist Gate #2 webhook dispatch: %s", type(exc).__name__)

    run_state["status"] = "COMPLETED"
    run_state["gate2_decision"] = "APPROVED"
    run_state["gate2_decided_at"] = decided_at
    run_state["dispatch_result"] = {
        "target_type": wh_res.target_type,
        "target_host": wh_res.target_host,
        "http_status": wh_res.http_status,
        "delivered": wh_res.delivered,
        "error_reason": wh_res.error_reason,
        "approved_by_user_at": decided_at,
        "downloads": {
            "pdf_owner": f"/api/v1/exports/{ver_id}/pdf?mode=owner",
            "pdf_builder": f"/api/v1/exports/{ver_id}/pdf?mode=builder",
            "xlsx_boq": f"/api/v1/exports/{ver_id}/xlsx",
        },
    }
    run_state["updated_at"] = decided_at

    with _mem_lock:
        _mem_runs[run_id] = run_state

    return run_state
