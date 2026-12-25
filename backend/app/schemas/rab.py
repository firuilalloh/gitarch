"""Deterministic Integer-IDR RAB & Pre-PBG Tropical Audit schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class AuditCheckItem(BaseModel):
    code: str
    label: str
    status: Literal["HIJAU", "KUNING", "MERAH"]
    detail: str


class SunPathSlot(BaseModel):
    hour_wib: int
    sun_azimuth_deg: float
    sun_elevation_deg: float
    hot_facade_side: str
    comfort_note: str


class TropicalAuditResult(BaseModel):
    healthy_score: int = Field(ge=0, le=100)
    pre_pbg_status: Literal["HIJAU", "KUNING", "MERAH"]
    kdb_pct: float
    open_space_pct: float
    circulation_ratio_pct: float
    septic_to_well_distance_m: float
    qibla_angle_deg: float
    qibla_relative_to_front_deg: float
    sondir_required: bool
    checks: list[AuditCheckItem]
    sun_path: list[SunPathSlot]
    architect_disclaimer: str


class RabLineItem(BaseModel):
    item_code: str
    category: str
    name: str
    unit: str
    volume: float
    ahsp_coefficient: float
    unit_price_idr: int
    subtotal_idr: int
    stage: Literal[1, 2]
    is_overridden: bool = False


class ConfidenceBand(BaseModel):
    low_idr: int
    baseline_idr: int
    high_idr: int
    contingency_10pct_idr: int
    band_note: str


class LandValueEstimate(BaseModel):
    region_code: str
    region_name: str
    province: str
    land_price_per_m2_idr: int
    lot_area_m2: float
    estimated_land_total_idr: int
    source_note: str


class ValueEngineeringOption(BaseModel):
    ve_code: str
    title: str
    description: str
    savings_idr: int
    projected_stage1_idr: int
    keeps_bedroom_count: bool = True


class RabCalculationResult(BaseModel):
    region_code: str
    region_name: str
    source_note: str
    items: list[RabLineItem]
    total_stage1_idr: int
    total_stage2_idr: int
    total_combined_idr: int
    future_proof_foundation_included: bool
    future_proof_foundation_delta_idr: int
    target_budget_idr: int
    is_over_budget: bool
    over_budget_delta_idr: int
    confidence_band: ConfidenceBand
    land_estimate: LandValueEstimate
    applied_ve_codes: list[str] = Field(default_factory=list)
    ve_suggestions: list[ValueEngineeringOption] = Field(default_factory=list)
