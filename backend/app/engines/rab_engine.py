"""100% Deterministic Integer-IDR RAB AHSP Engine (Zero Float Error, Zero LLM Math)."""

from __future__ import annotations

from typing import Any

from app.data.regional_prices import REGIONS_BY_CODE, get_region_items, resolve_region_code
from app.schemas.geometry import FloorplanGeometry, OccupantProfile
from app.schemas.rab import (
    ConfidenceBand,
    LandValueEstimate,
    RabCalculationResult,
    RabLineItem,
    ValueEngineeringOption,
)


def _r2(val: float) -> float:
    return round(float(val), 2)


def _safe_price(price_map: dict[str, dict[str, Any]], code: str, overrides: dict[str, int]) -> tuple[int, bool]:
    if code in overrides:
        val = int(overrides[code])
        if 0 <= val <= 1_000_000_000:
            return val, True
    return int(price_map[code]["unit_price_idr"]), False


def calculate_rab(
    geometry: FloorplanGeometry,
    *,
    region_code: str,
    target_budget_idr: int,
    occupant_profile: OccupantProfile,
    custom_price_overrides: dict[str, int] | None = None,
    apply_ve_codes: list[str] | None = None,
    include_future_proof_foundation: bool | None = None,
    db_items_override: list[dict[str, Any]] | None = None,
) -> RabCalculationResult:
    """Deterministically calculate integer-IDR Stage 1 & Stage 2 RAB from FloorplanGeometry + regional prices."""
    resolved_code = resolve_region_code(region_code)
    region = REGIONS_BY_CODE[resolved_code]

    raw_items = db_items_override if db_items_override else get_region_items(resolved_code)
    price_map: dict[str, dict[str, Any]] = {str(it["item_code"]): it for it in raw_items}
    # Fill any missing item codes from authoritative regional catalog so engine never crashes
    for fallback_item in get_region_items(resolved_code):
        price_map.setdefault(fallback_item["item_code"], fallback_item)

    overrides = custom_price_overrides or {}
    ve_set = {v.strip().upper() for v in (apply_ve_codes or []) if v and v.strip()}
    use_footplate = (
        occupant_profile.future_proof_foundation
        if include_future_proof_foundation is None
        else bool(include_future_proof_foundation)
    )

    lot = geometry.lot
    f1 = geometry.floors[0]
    lot_area = _r2(lot.width_m * lot.depth_m)

    enclosed_f1 = [r for r in f1.rooms if r.is_enclosed]
    built_area_f1 = _r2(sum(r.w * r.h for r in enclosed_f1))
    carport_area = _r2(sum(r.w * r.h for r in f1.rooms if r.room_type == "CARPORT"))

    # Effective wall length (avoiding double counting shared interior walls: ~0.68 of sum of perimeters)
    raw_perim_f1 = sum(2.0 * (r.w + r.h) for r in enclosed_f1)
    effective_wall_len_f1 = _r2(raw_perim_f1 * 0.68)
    opening_deduction_m2 = _r2((len(f1.doors) * 1.8) + (len(f1.windows) * 1.4))
    wall_area_f1 = _r2(max(24.0, (effective_wall_len_f1 * f1.ceiling_height_m) - opening_deduction_m2))

    # Structural volumes
    foundation_vol_m3 = _r2(effective_wall_len_f1 * 0.36)
    concrete_vol_m3 = _r2(max(3.2, built_area_f1 * 0.145))
    footplate_count = max(6, min(12, len(f1.columns) // 2 + 2))
    bath_count = max(1, sum(1 for r in enclosed_f1 if r.room_type == "BATHROOM"))
    elderly_doors = sum(1 for d in f1.doors if d.width_m >= 0.90) if occupant_profile.elderly_friendly else 0
    std_doors = max(1, len(f1.doors) - elderly_doors)
    win_count = max(3, len(f1.windows))
    elec_points = f1.mep.electrical_points.lamps + f1.mep.electrical_points.sockets + f1.mep.electrical_points.ac_points

    lines: list[RabLineItem] = []

    def _add_line(item_code: str, volume: float, stage: int = 1) -> int:
        if volume <= 0 or item_code not in price_map:
            return 0
        meta = price_map[item_code]
        unit_price, is_ovr = _safe_price(price_map, item_code, overrides)
        coeff = float(meta["ahsp_coefficient"])
        subtotal = int(round(volume * coeff * unit_price))
        lines.append(
            RabLineItem(
                item_code=item_code,
                category=str(meta["category"]),
                name=str(meta["name"]),
                unit=str(meta["unit"]),
                volume=_r2(volume),
                ahsp_coefficient=coeff,
                unit_price_idr=unit_price,
                subtotal_idr=subtotal,
                stage=1 if stage == 1 else 2,
                is_overridden=is_ovr,
            )
        )
        return subtotal

    # --- STAGE 1 LINE ITEMS ---
    _add_line("PERSIAPAN_BOUWPLANK", lot_area, 1)
    _add_line("PONDASI_BATU_KALI", foundation_vol_m3, 1)

    footplate_unit_price, _ = _safe_price(price_map, "PONDASI_FOOTPLATE_LT2", overrides)
    footplate_delta_idr = int(round(footplate_count * footplate_unit_price))
    if use_footplate:
        _add_line("PONDASI_FOOTPLATE_LT2", float(footplate_count), 1)

    _add_line("BETON_STRUKTUR_SNI", concrete_vol_m3, 1)

    if lot.soil_type in ("TANAH_URUGAN", "LAHAN_MIRING"):
        urug_vol = _r2(lot_area * (0.45 if lot.soil_type == "LAHAN_MIRING" else 0.30))
        _add_line("URUG_TANAH_TALUD", urug_vol, 1)

    _add_line("DINDING_BATA_RINGAN", wall_area_f1, 1)
    _add_line("PLESTER_ACI_CAT", wall_area_f1, 1)

    # Flooring: default Granit 60x60 unless VE_KERAMIK_50 applied or BUDGET_FIRST option
    use_keramik_ve = ("VE_KERAMIK_50" in ve_set) or (geometry.option_code == "BUDGET_FIRST")
    if use_keramik_ve:
        _add_line("LANTAI_KERAMIK_50", built_area_f1, 1)
    else:
        _add_line("LANTAI_GRANIT_60", built_area_f1, 1)

    if carport_area > 0:
        if "VE_CARPORT_RABAT" in ve_set:
            _add_line("CARPORT_RABAT_HEMAT", _r2(carport_area * 0.65), 1)
        else:
            _add_line("CARPORT_RABAT_HEMAT", carport_area, 1)

    roof_factor = 1.05 if "VE_ATAP_EFISIEN" in ve_set else 1.15
    _add_line("ATAP_BAJA_RINGAN", _r2(built_area_f1 * roof_factor), 1)
    plafon_area = _r2(built_area_f1 * (0.85 if "VE_PLAFON_EFFICIENT" in ve_set else 1.0))
    _add_line("PLAFON_GYPSUM", plafon_area, 1)

    if elderly_doors > 0:
        _add_line("PINTU_RAMAH_LANSIA", float(elderly_doors), 1)
    _add_line("PINTU_STANDAR", float(std_doors), 1)
    _add_line("JENDELA_ALUMINIUM", float(win_count), 1)

    _add_line("MEP_TITIK_LISTRIK", float(elec_points), 1)
    _add_line("MEP_SHAFT_PIPA", 1.0, 1)
    _add_line("SANITAIR_KM_WC", float(bath_count), 1)
    _add_line("SEPTICTANK_RESAPAN", 1.0, 1)

    # --- STAGE 2 LINE ITEMS (if Floor 2 exists) ---
    if len(geometry.floors) >= 2:
        f2 = geometry.floors[1]
        enclosed_f2 = [r for r in f2.rooms if r.is_enclosed]
        built_area_f2 = _r2(sum(r.w * r.h for r in enclosed_f2))
        wall_area_f2 = _r2(max(18.0, sum(2.0 * (r.w + r.h) for r in enclosed_f2) * 0.68 * 3.0 - 8.0))
        _add_line("DAK_BETON_STAGE2", built_area_f2, 2)
        _add_line("DINDING_BATA_RINGAN", wall_area_f2, 2)
        _add_line("PLESTER_ACI_CAT", wall_area_f2, 2)
        _add_line("LANTAI_KERAMIK_50" if use_keramik_ve else "LANTAI_GRANIT_60", built_area_f2, 2)
        _add_line("PLAFON_GYPSUM", built_area_f2, 2)
        _add_line("SANITAIR_KM_WC", 1.0, 2)

    total_stage1 = sum(li.subtotal_idr for li in lines if li.stage == 1)
    total_stage2 = sum(li.subtotal_idr for li in lines if li.stage == 2)
    total_combined = total_stage1 + total_stage2

    over_delta = total_stage1 - target_budget_idr
    is_over = over_delta > 0

    # Deterministic Value-Engineering options (NEVER reduces bedroom count!)
    ve_suggestions: list[ValueEngineeringOption] = []
    if not use_keramik_ve:
        granit_p, _ = _safe_price(price_map, "LANTAI_GRANIT_60", overrides)
        keramik_p, _ = _safe_price(price_map, "LANTAI_KERAMIK_50", overrides)
        saving_floor = max(0, int(round(built_area_f1 * 1.05 * (granit_p - keramik_p))))
        if saving_floor > 0:
            ve_suggestions.append(
                ValueEngineeringOption(
                    ve_code="VE_KERAMIK_50",
                    title="Ganti Lantai Granit 60×60 ke Keramik 50×50 SNI",
                    description="Menurunkan biaya finishing lantai secara signifikan tanpa mengurangi luas maupun jumlah kamar tidur.",
                    savings_idr=saving_floor,
                    projected_stage1_idr=max(0, total_stage1 - saving_floor),
                    keeps_bedroom_count=True,
                )
            )
    if "VE_ATAP_EFISIEN" not in ve_set:
        atap_p, _ = _safe_price(price_map, "ATAP_BAJA_RINGAN", overrides)
        saving_roof = int(round(built_area_f1 * 0.10 * 1.15 * atap_p))
        if saving_roof > 0:
            ve_suggestions.append(
                ValueEngineeringOption(
                    ve_code="VE_ATAP_EFISIEN",
                    title="Optimasi Kemiringan & Overstek Atap Pelana Tropis",
                    description="Mengurangi limbah potongan rangka baja ringan sambil tetap menjaga talang bebas rembes tetangga.",
                    savings_idr=saving_roof,
                    projected_stage1_idr=max(0, total_stage1 - saving_roof),
                    keeps_bedroom_count=True,
                )
            )
    if "VE_PLAFON_EFFICIENT" not in ve_set:
        plaf_p, _ = _safe_price(price_map, "PLAFON_GYPSUM", overrides)
        saving_plaf = int(round(built_area_f1 * 0.15 * plaf_p))
        if saving_plaf > 0:
            ve_suggestions.append(
                ValueEngineeringOption(
                    ve_code="VE_PLAFON_EFFICIENT",
                    title="Plafon Flat Minimalis (Tanpa Drop-Ceiling Dekoratif)",
                    description="Menghemat rangka hollow & upah pasang plafon pada area servis sambil mempertahankan ketinggian tropis.",
                    savings_idr=saving_plaf,
                    projected_stage1_idr=max(0, total_stage1 - saving_plaf),
                    keeps_bedroom_count=True,
                )
            )
    if carport_area > 0 and "VE_CARPORT_RABAT" not in ve_set:
        carp_p, _ = _safe_price(price_map, "CARPORT_RABAT_HEMAT", overrides)
        saving_carp = int(round(carport_area * 0.35 * carp_p))
        if saving_carp > 0:
            ve_suggestions.append(
                ValueEngineeringOption(
                    ve_code="VE_CARPORT_RABAT",
                    title="Carport Jalur Roda Rabat Beton + Rumput Resapan",
                    description="Hemat material cor sekaligus meningkatkan daya resap air hujan kavling.",
                    savings_idr=saving_carp,
                    projected_stage1_idr=max(0, total_stage1 - saving_carp),
                    keeps_bedroom_count=True,
                )
            )

    low_idr = int(round(total_stage1 * 0.90))
    high_idr = int(round(total_stage1 * 1.15))
    contingency_idr = int(round(total_stage1 * 0.10))

    land_est = LandValueEstimate(
        region_code=region.code,
        region_name=region.name,
        province=region.province,
        land_price_per_m2_idr=region.land_price_per_m2_idr,
        lot_area_m2=lot_area,
        estimated_land_total_idr=int(round(lot_area * region.land_price_per_m2_idr)),
        source_note=f"Referensi terpisah estimasi nilai tanah rata-rata kawasan ({region.source_note}); tidak termasuk ke total RAB bangunan.",
    )

    return RabCalculationResult(
        region_code=region.code,
        region_name=region.name,
        source_note=region.source_note,
        items=lines,
        total_stage1_idr=total_stage1,
        total_stage2_idr=total_stage2,
        total_combined_idr=total_combined,
        future_proof_foundation_included=use_footplate,
        future_proof_foundation_delta_idr=footplate_delta_idr,
        target_budget_idr=target_budget_idr,
        is_over_budget=is_over,
        over_budget_delta_idr=over_delta,
        confidence_band=ConfidenceBand(
            low_idr=low_idr,
            baseline_idr=total_stage1,
            high_idr=high_idr,
            contingency_10pct_idr=contingency_idr,
            band_note="Rentang pengaman pra-desain -10% s.d. +15% (sudah memperhitungkan cadangan tak terduga 10%).",
        ),
        land_estimate=land_est,
        applied_ve_codes=sorted(ve_set),
        ve_suggestions=ve_suggestions,
    )
