"""RLS-scoped Projects CRUD endpoints (/api/v1/projects & /api/projects — 100% real Supabase persistence)."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.core.rate_limit import client_ip_from_request, rate_limiter
from app.core.security import sanitize_untrusted_prompt_text
from app.core.utils import sanitize_price_overrides
from app.data.regional_prices import resolve_region_code
from app.dependencies.auth import AuthContext, get_auth_context
from app.schemas.agent import ProjectCreateRequest, ProjectUpdateRequest


def _build_projects_router(prefix: str) -> APIRouter:
    router = APIRouter(prefix=prefix, tags=["Projects"])

    @router.get("")
    def list_projects(ctx: AuthContext = Depends(get_auth_context)) -> dict[str, object]:
        """List authenticated user's projects (RLS enforced via user JWT)."""
        try:
            res = (
                ctx.db.table("projects")
                .select("*")
                .eq("user_id", ctx.user_id)
                .order("updated_at", desc=True)
                .limit(50)
                .execute()
            )
            projects = res.data or []
            return {"count": len(projects), "projects": projects}
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Gagal memuat daftar proyek dari database.",
            )

    @router.post("", status_code=status.HTTP_201_CREATED)
    def create_project(
        payload: ProjectCreateRequest,
        request: Request,
        ctx: AuthContext = Depends(get_auth_context),
    ) -> dict[str, object]:
        """Create a clean draft project under the user's RLS scope (omits unset fields so DB stores NULL)."""
        rate_limiter.check(
            f"projects:write:{ctx.user_id}:{client_ip_from_request(request)}",
            limit=40,
            window_seconds=300,
            message="Terlalu banyak perubahan proyek dalam waktu singkat.",
        )
        clean_title = sanitize_untrusted_prompt_text(payload.title, max_length=140)
        if len(clean_title) < 2:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Nama proyek minimal 2 karakter.",
            )

        row: dict[str, object] = {
            "user_id": ctx.user_id,
            "title": clean_title,
        }
        if payload.tag is not None:
            clean_tag = sanitize_untrusted_prompt_text(payload.tag, max_length=80)
            if clean_tag:
                row["tag"] = clean_tag
        w = payload.resolved_width()
        d = payload.resolved_depth()
        if w is not None:
            row["width"] = w
            row["lot_width_m"] = w
        if d is not None:
            row["length"] = d
            row["lot_depth_m"] = d
        if payload.rooms_count is not None:
            row["rooms_count"] = payload.rooms_count
        if payload.kdb is not None:
            row["kdb"] = payload.kdb
        if payload.layout_json is not None:
            row["layout_json"] = payload.layout_json
        if payload.brief_text is not None:
            clean_brief = sanitize_untrusted_prompt_text(payload.brief_text, max_length=3000)
            if clean_brief:
                row["brief_text"] = clean_brief
        if payload.region_code is not None and payload.region_code.strip():
            row["region_code"] = resolve_region_code(payload.region_code)
        if payload.lot_shape is not None:
            row["lot_shape"] = payload.lot_shape
        if payload.lot_facing is not None:
            row["lot_facing"] = payload.lot_facing
        if payload.soil_type is not None:
            row["soil_type"] = payload.soil_type
        if payload.target_budget_idr is not None:
            row["target_budget_idr"] = payload.target_budget_idr
        if payload.occupant_profile is not None:
            row["occupant_profile_json"] = payload.occupant_profile.model_dump()
        if payload.custom_price_overrides is not None:
            row["custom_price_overrides_json"] = sanitize_price_overrides(payload.custom_price_overrides)

        try:
            res = ctx.db.table("projects").insert(row).execute()
            if not res.data:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Gagal membuat proyek baru.")
            return {"project": res.data[0]}
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Gagal menyimpan proyek ke database.",
            )

    @router.get("/{project_id}")
    def get_project_detail(
        project_id: UUID,
        ctx: AuthContext = Depends(get_auth_context),
    ) -> dict[str, object]:
        """Fetch project detail along with its saved floorplan versions and recent webhook dispatches."""
        pid = str(project_id)
        try:
            proj_res = (
                ctx.db.table("projects")
                .select("*")
                .eq("id", pid)
                .eq("user_id", ctx.user_id)
                .execute()
            )
            if not proj_res.data:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proyek tidak ditemukan.")

            vers_res = (
                ctx.db.table("floorplan_versions")
                .select("*")
                .eq("project_id", pid)
                .eq("user_id", ctx.user_id)
                .order("version_number", desc=True)
                .execute()
            )
            wh_res = (
                ctx.db.table("webhook_dispatches")
                .select("*")
                .eq("project_id", pid)
                .eq("user_id", ctx.user_id)
                .order("created_at", desc=True)
                .limit(10)
                .execute()
            )
            return {
                "project": proj_res.data[0],
                "versions": vers_res.data or [],
                "webhook_dispatches": wh_res.data or [],
            }
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Gagal mengambil detail proyek.",
            )

    @router.patch("/{project_id}")
    def update_project(
        project_id: UUID,
        payload: ProjectUpdateRequest,
        request: Request,
        ctx: AuthContext = Depends(get_auth_context),
    ) -> dict[str, object]:
        rate_limiter.check(
            f"projects:write:{ctx.user_id}:{client_ip_from_request(request)}",
            limit=40,
            window_seconds=300,
            message="Terlalu banyak perubahan proyek dalam waktu singkat.",
        )
        pid = str(project_id)
        updates: dict[str, object] = {}
        if payload.title is not None:
            clean_title = sanitize_untrusted_prompt_text(payload.title, max_length=140)
            if len(clean_title) < 2:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Nama proyek minimal 2 karakter.",
                )
            updates["title"] = clean_title
        if payload.tag is not None:
            updates["tag"] = sanitize_untrusted_prompt_text(payload.tag, max_length=80)
        if payload.brief_text is not None:
            updates["brief_text"] = sanitize_untrusted_prompt_text(payload.brief_text, max_length=3000)
        if payload.region_code is not None and payload.region_code.strip():
            updates["region_code"] = resolve_region_code(payload.region_code)
        if payload.lot_shape is not None:
            updates["lot_shape"] = payload.lot_shape
        new_w = payload.lot_width_m if payload.lot_width_m is not None else payload.width
        new_d = payload.lot_depth_m if payload.lot_depth_m is not None else payload.length
        if new_w is not None:
            updates["width"] = float(new_w)
            updates["lot_width_m"] = float(new_w)
        if new_d is not None:
            updates["length"] = float(new_d)
            updates["lot_depth_m"] = float(new_d)
        if payload.lot_facing is not None:
            updates["lot_facing"] = payload.lot_facing
        if payload.soil_type is not None:
            updates["soil_type"] = payload.soil_type
        if payload.rooms_count is not None:
            updates["rooms_count"] = payload.rooms_count
        if payload.kdb is not None:
            updates["kdb"] = payload.kdb
        if payload.layout_json is not None:
            updates["layout_json"] = payload.layout_json
        if payload.target_budget_idr is not None:
            updates["target_budget_idr"] = payload.target_budget_idr
        if payload.occupant_profile is not None:
            updates["occupant_profile_json"] = payload.occupant_profile.model_dump()
        if payload.custom_price_overrides is not None:
            updates["custom_price_overrides_json"] = sanitize_price_overrides(payload.custom_price_overrides)

        if not updates:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tidak ada perubahan yang dikirim.")

        try:
            res = (
                ctx.db.table("projects")
                .update(updates)
                .eq("id", pid)
                .eq("user_id", ctx.user_id)
                .execute()
            )
            if not res.data:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proyek tidak ditemukan.")
            return {"project": res.data[0]}
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Gagal memperbarui proyek.")

    @router.delete("/{project_id}", status_code=status.HTTP_200_OK)
    def delete_project(
        project_id: UUID,
        request: Request,
        ctx: AuthContext = Depends(get_auth_context),
    ) -> dict[str, str]:
        rate_limiter.check(
            f"projects:write:{ctx.user_id}:{client_ip_from_request(request)}",
            limit=40,
            window_seconds=300,
            message="Terlalu banyak perubahan proyek dalam waktu singkat.",
        )
        pid = str(project_id)
        try:
            check = (
                ctx.db.table("projects")
                .select("id")
                .eq("id", pid)
                .eq("user_id", ctx.user_id)
                .execute()
            )
            if not check.data:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proyek tidak ditemukan.")
            ctx.db.table("projects").delete().eq("id", pid).eq("user_id", ctx.user_id).execute()
            return {"message": "Proyek berhasil dihapus."}
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Gagal menghapus proyek.")

    return router


router = _build_projects_router("/api/v1/projects")
compat_router = _build_projects_router("/api/projects")
