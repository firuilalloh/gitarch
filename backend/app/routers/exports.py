"""Deterministic 2-Mode PDF & Anti-Formula-Injection Excel BoQ export endpoints (/api/v1/exports/*)."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status

from app.agent.orchestrator import get_memory_version
from app.core.rate_limit import client_ip_from_request, rate_limiter
from app.dependencies.auth import AuthContext, get_auth_context
from app.engines.exporters import generate_excel_boq, generate_pdf_dossier
from app.schemas.geometry import FloorplanGeometry
from app.schemas.rab import RabCalculationResult, TropicalAuditResult

router = APIRouter(prefix="/api/v1/exports", tags=["Exports (PDF 2-Mode & Excel BoQ)"])


def _load_version_for_export(
    version_id: str, ctx: AuthContext
) -> tuple[str, FloorplanGeometry, TropicalAuditResult, RabCalculationResult, dict[str, object] | None]:
    mem = get_memory_version(version_id, ctx.user_id)
    if mem:
        return (
            str(mem.get("title") or "Proyek GitArch"),
            FloorplanGeometry.model_validate(mem["geometry"]),
            TropicalAuditResult.model_validate(mem["audit"]),
            RabCalculationResult.model_validate(mem["rab"]),
            mem.get("advisory") if isinstance(mem.get("advisory"), dict) else None,
        )

    try:
        res = (
            ctx.db.table("floorplan_versions")
            .select("*")
            .eq("id", version_id)
            .eq("user_id", ctx.user_id)
            .execute()
        )
        if res.data:
            row = res.data[0]
            title = "Proyek GitArch"
            proj_id = row.get("project_id")
            if proj_id:
                proj_res = (
                    ctx.db.table("projects")
                    .select("title")
                    .eq("id", proj_id)
                    .eq("user_id", ctx.user_id)
                    .execute()
                )
                if proj_res.data and proj_res.data[0].get("title"):
                    title = str(proj_res.data[0]["title"])
            return (
                title,
                FloorplanGeometry.model_validate(row["geometry_json"]),
                TropicalAuditResult.model_validate(row["audit_result_json"]),
                RabCalculationResult.model_validate(row["rab_result_json"]),
                None,
            )
    except Exception:
        pass

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Versi denah tidak ditemukan atau Anda tidak memiliki akses.",
    )


@router.get("/{version_id}/pdf")
def export_pdf(
    version_id: UUID,
    request: Request,
    mode: Literal["owner", "builder"] = Query(default="owner"),
    ctx: AuthContext = Depends(get_auth_context),
) -> Response:
    """Download 2-Mode PDF Dossier: 'owner' (Pemilik Rumah) or 'builder' (Lembar Lapangan Tukang)."""
    rate_limiter.check(
        f"exports:pdf:{ctx.user_id}:{client_ip_from_request(request)}",
        limit=20,
        window_seconds=300,
        message="Terlalu banyak permintaan unduhan PDF.",
    )
    vid = str(version_id)
    title, geometry, audit, rab, advisory = _load_version_for_export(vid, ctx)
    pdf_bytes = generate_pdf_dossier(
        project_title=title,
        geometry=geometry,
        audit=audit,
        rab=rab,
        mode=mode,
        advisory=advisory,
    )
    suffix = "Pemilik" if mode == "owner" else "Tukang"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="GitArch_{suffix}_{vid[:8]}.pdf"'},
    )


@router.get("/{version_id}/xlsx")
def export_xlsx(
    version_id: UUID,
    request: Request,
    ctx: AuthContext = Depends(get_auth_context),
) -> Response:
    """Download 3-sheet Excel BoQ (.xlsx) with strict Anti-Excel Formula Injection sanitization."""
    rate_limiter.check(
        f"exports:xlsx:{ctx.user_id}:{client_ip_from_request(request)}",
        limit=20,
        window_seconds=300,
        message="Terlalu banyak permintaan unduhan Excel BoQ.",
    )
    vid = str(version_id)
    title, geometry, audit, rab, _ = _load_version_for_export(vid, ctx)
    xlsx_bytes = generate_excel_boq(
        project_title=title,
        geometry=geometry,
        audit=audit,
        rab=rab,
    )
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="GitArch_BoQ_{vid[:8]}.xlsx"'},
    )
