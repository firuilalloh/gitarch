"""Verify all 4 geometric invariants across lot sizes, options, elderly/mushola, & trapezoid lots."""

from __future__ import annotations

import pytest

from app.engines.spatial_solver import solve_three_options, to_frontend_legacy_layout
from app.schemas.geometry import OccupantProfile, ParsedBrief


@pytest.mark.parametrize(
    "width,depth,shape,elderly,mushola,beds,baths,has_car",
    [
        (4.0, 6.0, "rectangular", False, False, 1, 1, False),
        (4.5, 8.0, "rectangular", False, False, 2, 1, False),
        (5.0, 10.0, "rectangular", False, False, 2, 1, True),
        (6.0, 10.0, "rectangular", True, True, 2, 1, True),
        (6.0, 10.0, "rectangular", False, False, 2, 1, False),
        (6.5, 11.0, "irregular_slanted", True, False, 2, 1, True),
        (7.0, 12.0, "rectangular", True, True, 3, 1, True),
        (8.0, 12.0, "rectangular", False, True, 3, 2, True),
        (8.0, 14.0, "trapezoid", False, True, 3, 2, True),
        (12.0, 18.0, "rectangular", True, True, 4, 2, True),
        (20.0, 30.0, "rectangular", False, True, 5, 3, True),
    ],
)
def test_four_invariants_pass_across_all_three_options(
    width: float,
    depth: float,
    shape: str,
    elderly: bool,
    mushola: bool,
    beds: int,
    baths: int,
    has_car: bool,
) -> None:
    brief = ParsedBrief(
        title="Uji Invariant Geometri",
        region_code="sleman_diy",
        lot_shape=shape,  # type: ignore[arg-type]
        lot_width_m=width,
        lot_depth_m=depth,
        lot_facing="BARAT",
        soil_type="DATAR_KERAS",
        target_budget_idr=200_000_000,
        occupant_profile=OccupantProfile(
            elderly_friendly=elderly,
            include_mushola=mushola,
            has_car=has_car,
            bedrooms_stage1=beds,
            bathrooms_stage1=baths,
            plan_stage2=True,
        ),
    )

    options = solve_three_options(brief)
    assert len(options) == 3

    for geom in options:
        inv = geom.invariants_verified
        assert inv.exact_bounding_fit is True, f"{geom.option_code} bounding err={inv.bounding_error_m2}"
        assert inv.bounding_error_m2 <= 0.015
        assert inv.zero_overlap is True
        assert inv.all_rooms_connected is True
        assert inv.real_scale_compliant is True
        assert inv.privacy_sightline_safe is True
        assert inv.wet_zone_stacked is True
        assert inv.vertical_stair_aligned is True
        assert inv.max_column_span_m <= 4.05
        assert inv.all_passed is True
        assert len(geom.floors) <= 2

        # Architectural sanity: every Floor 1 & Floor 2 bathroom must have a high transom vent (boven) and compact size
        for fl in geom.floors:
            bath_ids = {r.id for r in fl.rooms if r.room_type == "BATHROOM"}
            vent_room_ids = {op.room_id for op in fl.openings if op.type == "vent"}
            assert bath_ids.issubset(vent_room_ids)
            assert all((r.w * r.h) <= 6.2 for r in fl.rooms if r.room_type == "BATHROOM")
        if len(geom.floors) == 2:
            assert len(geom.stairs) >= 1
        else:
            assert len(geom.stairs) == 0

        if shape in ("trapezoid", "irregular_slanted"):
            assert geom.lot.trapezoid_note is not None
            assert len(geom.lot.polygon_points) == 4


@pytest.mark.parametrize("req_floors", [1, 2])
def test_explicit_requested_floors_honored_strictly_across_lot_widths(req_floors: int) -> None:
    for width, depth, beds, baths in [(4.5, 8.0, 2, 1), (6.0, 10.0, 2, 1), (8.0, 12.0, 3, 2)]:
        brief = ParsedBrief(
            lot_width_m=width,
            lot_depth_m=depth,
            occupant_profile=OccupantProfile(
                bedrooms_stage1=beds,
                bathrooms_stage1=baths,
                requested_floors=req_floors,
                plan_stage2=(req_floors == 2),
            ),
        )
        for geom in solve_three_options(brief):
            assert geom.invariants_verified.all_passed is True
            assert len(geom.floors) == req_floors
            legacy = to_frontend_legacy_layout(geom)
            assert legacy.jumlah_lantai == req_floors
            assert len(legacy.floors) == req_floors
            if req_floors == 1:
                assert legacy.stairs == []
            else:
                assert len(legacy.stairs) == 1
                assert legacy.floors[1].level == 2
                assert len(legacy.floors[1].ruangan) >= 5
                assert len(legacy.floors[1].openings) >= 4


def test_legacy_frontend_adapter_matches_presets_contract() -> None:
    brief = ParsedBrief(lot_width_m=6.0, lot_depth_m=10.0)
    geom = solve_three_options(brief)[2]  # RUMAH_TUMBUH
    legacy = to_frontend_legacy_layout(geom)

    assert legacy.kavling.lebar == 6.0
    assert legacy.kavling.panjang == 10.0
    assert legacy.kavling.luas_total == 60.0
    assert legacy.jumlah_lantai == 2
    assert len(legacy.floors) == 2
    assert len(legacy.stairs) == 1
    assert len(legacy.ruangan) >= 5

    valid_types = {"outdoor", "living", "service", "bedroom", "bath", "garden"}
    area_sum = 0.0
    for room in legacy.ruangan:
        assert room.tipe in valid_types
        assert room.w > 0 and room.l > 0
        area_sum += room.w * room.l

    assert abs(area_sum - 60.0) <= 0.02
