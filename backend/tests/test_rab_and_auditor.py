"""Verify integer-IDR RAB AHSP engine, 40-region Excel averages, overrides, VE, & Pre-PBG auditor."""

from __future__ import annotations

from app.data.regional_prices import REGIONAL_AVERAGES, REGIONS_BY_CODE, resolve_region_code
from app.engines.pbg_tropical_auditor import audit_floorplan
from app.engines.rab_engine import calculate_rab
from app.engines.spatial_solver import solve_three_options
from app.schemas.geometry import OccupantProfile, ParsedBrief


def test_regional_averages_dataset_excludes_cbd_outliers() -> None:
    assert len(REGIONAL_AVERAGES) == 40
    # Jakarta residential average from Cushman & Wakefield (~15.97jt), NOT SCBD 250jt outlier
    assert REGIONS_BY_CODE["jabodetabek"].land_price_per_m2_idr == 15_969_000
    assert REGIONS_BY_CODE["sleman_diy"].land_price_per_m2_idr == 4_983_000
    assert REGIONS_BY_CODE["papua"].land_price_per_m2_idr == 10_000_000
    assert resolve_region_code("Kabupaten Sleman Jogja") == "sleman_diy"
    assert resolve_region_code("Kota Yogyakarta") == "yogyakarta_diy"
    assert "yogyakarta_diy" in REGIONS_BY_CODE
    assert resolve_region_code("Surabaya Jawa Timur") == "surabaya_jatim"


def test_rab_integer_idr_overrides_and_value_engineering() -> None:
    brief = ParsedBrief(
        region_code="sleman_diy",
        lot_width_m=6.0,
        lot_depth_m=10.0,
        target_budget_idr=130_000_000,
        occupant_profile=OccupantProfile(bedrooms_stage1=2, plan_stage2=True, future_proof_foundation=True),
    )
    geom = solve_three_options(brief)[2]  # RUMAH_TUMBUH

    base_rab = calculate_rab(
        geom,
        region_code="sleman_diy",
        target_budget_idr=130_000_000,
        occupant_profile=brief.occupant_profile,
    )
    assert isinstance(base_rab.total_stage1_idr, int)
    assert isinstance(base_rab.total_stage2_idr, int)
    assert base_rab.total_stage1_idr > 0
    assert base_rab.total_stage2_idr > 0
    assert base_rab.future_proof_foundation_delta_idr > 0
    assert base_rab.confidence_band.low_idr < base_rab.total_stage1_idr < base_rab.confidence_band.high_idr
    assert base_rab.land_estimate.estimated_land_total_idr == 60 * 4_983_000
    assert len(base_rab.ve_suggestions) >= 2
    assert all(s.keeps_bedroom_count for s in base_rab.ve_suggestions)

    # Apply VE_KERAMIK_50 and verify real deterministic savings
    ve_rab = calculate_rab(
        geom,
        region_code="sleman_diy",
        target_budget_idr=130_000_000,
        occupant_profile=brief.occupant_profile,
        apply_ve_codes=["VE_KERAMIK_50"],
    )
    assert ve_rab.total_stage1_idr < base_rab.total_stage1_idr

    # Apply local shop price override and verify recalculation
    ovr_rab = calculate_rab(
        geom,
        region_code="sleman_diy",
        target_budget_idr=130_000_000,
        occupant_profile=brief.occupant_profile,
        custom_price_overrides={"DINDING_BATA_RINGAN": 120_000},
    )
    assert any(it.item_code == "DINDING_BATA_RINGAN" and it.is_overridden for it in ovr_rab.items)
    assert ovr_rab.total_stage1_idr < base_rab.total_stage1_idr


def test_auditor_flags_sondir_on_slanted_or_fill_soil() -> None:
    brief = ParsedBrief(
        region_code="sleman_diy",
        lot_width_m=6.0,
        lot_depth_m=10.0,
        lot_facing="BARAT",
        soil_type="LAHAN_MIRING",
    )
    geom = solve_three_options(brief)[1]
    audit = audit_floorplan(geom)

    assert audit.sondir_required is True
    assert audit.pre_pbg_status == "MERAH"
    assert len(audit.sun_path) == 6
    assert audit.qibla_angle_deg == 294.71
