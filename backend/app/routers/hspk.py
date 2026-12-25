"""Read-only Indonesian Regional Averages (40 Regions / 34 Provinces), AHSP Items, & Live Land Price References."""

from __future__ import annotations

from fastapi import APIRouter, Query

from app.core.config import get_settings
from app.core.supabase import create_anon_client
from app.core.utils import sanitize_filter_text
from app.data.regional_prices import REGIONAL_AVERAGES, REGIONS_BY_CODE, get_region_items, resolve_region_code

router = APIRouter(prefix="/api/v1/hspk", tags=["HSPK & Regional Prices"])


@router.get("/regions")
def list_regions(island: str | None = Query(default=None)) -> dict[str, object]:
    """Return 40 Indonesian regions (live Supabase hspk_regions synced 1:1 with regional averages)."""
    settings = get_settings()
    rows: list[dict[str, object]] = []

    if settings.is_supabase_configured:
        try:
            client = create_anon_client(settings)
            res = (
                client.table("hspk_regions")
                .select("code,name,province,cost_index,qibla_default_deg,reference_year,source_note,is_active")
                .eq("is_active", True)
                .order("code")
                .execute()
            )
            if res.data:
                for row in res.data:
                    meta = REGIONS_BY_CODE.get(str(row.get("code") or ""))
                    row_island = meta.island if meta else "Indonesia"
                    if island and island.lower() not in row_island.lower():
                        continue
                    rows.append(
                        {
                            "code": row["code"],
                            "name": row["name"],
                            "province": row["province"],
                            "island": row_island,
                            "cost_index": float(row["cost_index"]),
                            "qibla_default_deg": float(row["qibla_default_deg"]),
                            "land_price_per_m2_idr": meta.land_price_per_m2_idr if meta else 0,
                            "reference_year": int(row["reference_year"]),
                            "source_note": row["source_note"],
                        }
                    )
        except Exception:
            rows = []

    if not rows:
        for r in REGIONAL_AVERAGES:
            if island and island.lower() not in r.island.lower():
                continue
            rows.append(
                {
                    "code": r.code,
                    "name": r.name,
                    "province": r.province,
                    "island": r.island,
                    "cost_index": r.cost_index,
                    "qibla_default_deg": r.qibla_default_deg,
                    "land_price_per_m2_idr": r.land_price_per_m2_idr,
                    "reference_year": r.reference_year,
                    "source_note": r.source_note,
                }
            )

    return {"count": len(rows), "regions": rows}


@router.get("/items")
def list_region_items(region: str = Query(default="sleman_diy")) -> dict[str, object]:
    """Return regionally calibrated AHSP construction unit prices (integer IDR) from live DB."""
    resolved = resolve_region_code(region)
    settings = get_settings()
    items: list[dict[str, object]] = []

    if settings.is_supabase_configured:
        try:
            client = create_anon_client(settings)
            res = (
                client.table("hspk_items")
                .select("region_code,item_code,category,name,unit,ahsp_coefficient,unit_price_idr,stage_default,is_ve_alternative")
                .eq("region_code", resolved)
                .order("category")
                .execute()
            )
            if res.data:
                items = list(res.data)
        except Exception:
            items = []

    if not items:
        items = get_region_items(resolved)

    reg_meta = REGIONS_BY_CODE[resolved]
    return {
        "region_code": resolved,
        "region_name": reg_meta.name,
        "province": reg_meta.province,
        "land_price_per_m2_idr": reg_meta.land_price_per_m2_idr,
        "source_note": reg_meta.source_note,
        "count": len(items),
        "items": items,
    }


@router.get("/land-prices")
def list_land_price_references(
    province: str | None = Query(default=None),
    island: str | None = Query(default=None),
) -> dict[str, object]:
    """Return live regional land price averages from public.land_price_references (separate from construction RAB)."""
    settings = get_settings()
    rows: list[dict[str, object]] = []

    if settings.is_supabase_configured:
        try:
            client = create_anon_client(settings)
            q = client.table("land_price_references").select(
                "id,area_name,province,island,scope_type,min_price_m2,max_price_m2,average_price_m2,estimate_100m2,data_type,data_period,source_name,notes,reference_year"
            )
            clean_province = sanitize_filter_text(province)
            clean_island = sanitize_filter_text(island)
            if clean_province:
                q = q.ilike("province", f"%{clean_province}%")
            if clean_island:
                q = q.ilike("island", f"%{clean_island}%")
            res = q.order("province").order("area_name").execute()
            if res.data:
                rows = list(res.data)
        except Exception:
            rows = []

    return {"count": len(rows), "references": rows}
