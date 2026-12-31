"""Canonical Single Source of Truth FloorplanGeometry v1.0 + Frontend Legacy Compat Schemas."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

LotShape = Literal["rectangular", "trapezoid", "irregular_slanted"]
CardinalFacing = Literal[
    "UTARA", "TIMUR", "SELATAN", "BARAT", "TIMUR_LAUT", "TENGGARA", "BARAT_DAYA", "BARAT_LAUT"
]
SoilType = Literal["DATAR_KERAS", "TANAH_URUGAN", "LAHAN_MIRING"]
OptionCode = Literal["BUDGET_FIRST", "TROPICAL_COMFORT", "RUMAH_TUMBUH"]
PrivacyZone = Literal["PUBLIK", "SEMI_PUBLIK", "PRIVAT", "SERVIS"]
LegacyRoomType = Literal["outdoor", "living", "service", "bedroom", "bath", "garden"]


class OccupantProfile(BaseModel):
    elderly_friendly: bool = False
    include_mushola: bool = False
    has_car: bool = True
    bedrooms_stage1: int = Field(default=2, ge=1, le=5)
    bathrooms_stage1: int = Field(default=1, ge=1, le=3)
    requested_floors: int | None = Field(default=None, ge=1, le=2)
    plan_stage2: bool = True
    future_proof_foundation: bool = True


class ParsedBrief(BaseModel):
    """Strict Pydantic contract for Tool #1 (parse_brief_and_site) output from LLM or fallback."""

    title: str = Field(default="Rencana Hunian Modern", min_length=2, max_length=140)
    region_code: str = Field(default="sleman_diy")
    lot_shape: LotShape = "rectangular"
    lot_width_m: float = Field(default=6.0, ge=4.0, le=20.0)
    lot_depth_m: float = Field(default=10.0, ge=6.0, le=30.0)
    lot_facing: CardinalFacing = "BARAT"
    soil_type: SoilType = "DATAR_KERAS"
    target_budget_idr: int = Field(default=180_000_000, ge=50_000_000, le=5_000_000_000)
    occupant_profile: OccupantProfile = Field(default_factory=OccupantProfile)
    floor_cap_applied: bool = False
    preferensi_summary: str = Field(default="", max_length=600)
    plan_steps: list[str] = Field(default_factory=list)


class FurnitureItem(BaseModel):
    type: str
    x: float
    y: float
    w: float
    h: float


class RoomGeometry(BaseModel):
    id: str
    name: str
    room_type: str
    legacy_type: LegacyRoomType
    zone: PrivacyZone
    x: float
    y: float
    w: float
    h: float
    ceiling_height_m: float = 3.2
    is_enclosed: bool = True
    has_natural_ventilation: bool = True
    furniture: list[FurnitureItem] = Field(default_factory=list)


WallSide = Literal["north", "south", "east", "west"]
OpeningType = Literal["door", "window", "vent"]


class DoorOpening(BaseModel):
    id: str
    from_room: str
    to_room: str
    x: float
    y: float
    width_m: float
    orientation: Literal["horizontal", "vertical"]


class WindowOpening(BaseModel):
    id: str
    room_id: str
    x: float
    y: float
    width_m: float
    orientation: Literal["horizontal", "vertical"]


class OpeningSpec(BaseModel):
    """Canonical wall-relative opening for 2D Konva & 3D Three.js/CSG (zero floating windows/doors)."""

    id: str
    type: OpeningType
    room_id: str
    target_room_id: str | None = None
    wall_side: WallSide
    position_ratio: float = Field(ge=0.05, le=0.95)
    width_m: float = Field(gt=0.2, le=3.0)
    height_m: float = Field(gt=0.15, le=2.8)
    elevation_m: float = Field(ge=0.0, le=2.8)


class StairSpec(BaseModel):
    """Canonical stair volume & floor-2 slab void specification."""

    id: str
    from_level: int = Field(default=1, ge=1, le=2)
    to_level: int = Field(default=2, ge=1, le=2)
    x: float
    z: float
    width: float
    depth: float
    direction: WallSide = "south"


class StructuralColumn(BaseModel):
    x: float
    y: float
    size_cm: int = 15
    is_stage2_ready: bool = True


class Point2D(BaseModel):
    x: float
    y: float


class ElectricalPoints(BaseModel):
    lamps: int
    sockets: int
    ac_points: int
    mcb_va: int


class MepSpec(BaseModel):
    pipe_shaft: Point2D
    septictank: Point2D
    clean_water_well: Point2D
    roof_drain_directions: list[str]
    electrical_points: ElectricalPoints


class FloorLevelGeometry(BaseModel):
    level: int = Field(ge=1, le=2)
    stage: int = Field(ge=1, le=2)
    ceiling_height_m: float = 3.2
    rooms: list[RoomGeometry]
    doors: list[DoorOpening]
    windows: list[WindowOpening]
    openings: list[OpeningSpec] = Field(default_factory=list)
    columns: list[StructuralColumn]
    mep: MepSpec


class OrthogonalCore(BaseModel):
    x: float
    y: float
    w: float
    h: float


class LotSpec(BaseModel):
    shape: LotShape
    width_m: float
    depth_m: float
    facing: CardinalFacing
    soil_type: SoilType
    qibla_angle_deg: float
    polygon_points: list[list[float]]
    orthogonal_core: OrthogonalCore
    trapezoid_note: str | None = None


class InvariantsReport(BaseModel):
    exact_bounding_fit: bool
    bounding_error_m2: float
    zero_overlap: bool
    all_rooms_connected: bool
    real_scale_compliant: bool
    privacy_sightline_safe: bool
    wet_zone_stacked: bool
    vertical_stair_aligned: bool
    max_column_span_m: float
    circulation_ratio_pct: float
    all_passed: bool


class FloorplanGeometry(BaseModel):
    schema_version: str = "1.0"
    option_code: OptionCode
    option_label: str
    summary_id: str
    lot: LotSpec
    floors: list[FloorLevelGeometry]
    stairs: list[StairSpec] = Field(default_factory=list)
    invariants_verified: InvariantsReport


# --- Existing Frontend Compatibility Schemas (`frontend/src/services/layoutApi.js`) ---
class LegacyGenerateLayoutRequest(BaseModel):
    lebar: float = Field(default=6.0, ge=4.0, le=20.0)
    panjang: float = Field(default=10.0, ge=6.0, le=30.0)
    kamarTidur: int = Field(default=2, ge=1, le=5)
    kamarMandi: int = Field(default=1, ge=1, le=3)
    jumlahLantai: int | None = Field(default=None, ge=1, le=2)
    preferensi: str = Field(default="", max_length=2000)
    layoutSaatIni: dict[str, Any] | None = None
    model: str | None = None


class LegacyRoomOutput(BaseModel):
    id: str
    nama: str
    tipe: LegacyRoomType
    x: float
    z: float
    w: float
    l: float
    tinggi: float


class LegacyFloorOutput(BaseModel):
    level: int = Field(ge=1, le=2)
    wall_height: float = 3.2
    ruangan: list[LegacyRoomOutput]
    openings: list[OpeningSpec] = Field(default_factory=list)


class LegacyKavlingOutput(BaseModel):
    lebar: float
    panjang: float
    luas_total: float


class LegacyLayoutResponse(BaseModel):
    kavling: LegacyKavlingOutput
    analisis_ruang: str
    analisis_poin: list[str] = Field(default_factory=list)
    jumlah_lantai: int = Field(default=1, ge=1, le=2)
    wall_height: float = 3.2
    ruangan: list[LegacyRoomOutput]
    openings: list[OpeningSpec] = Field(default_factory=list)
    floors: list[LegacyFloorOutput] = Field(default_factory=list)
    stairs: list[StairSpec] = Field(default_factory=list)
