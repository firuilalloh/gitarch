"""Project CRUD, Agentic Run, HITL Approval Gate, and Webhook schemas."""

from __future__ import annotations

import json
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.geometry import CardinalFacing, LotShape, OccupantProfile, OptionCode, SoilType

_MAX_LAYOUT_JSON_BYTES = 200_000


def _validate_layout_json_size(value: dict[str, Any] | None) -> dict[str, Any] | None:
    if value is None:
        return None
    if len(json.dumps(value, separators=(",", ":")).encode("utf-8")) > _MAX_LAYOUT_JSON_BYTES:
        raise ValueError("Ukuran layout_json melebihi batas maksimal 200 KB.")
    return value


class ProjectCreateRequest(BaseModel):
    """Create a blank draft project (only `title` required; all spec fields stay NULL until Studio/AI fills them)."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "title": "Rumah Tropis Keluarga",
            }
        }
    )

    title: str = Field(min_length=2, max_length=140)
    tag: str | None = Field(default=None, max_length=80)
    brief_text: str | None = Field(default=None, max_length=3000)
    region_code: str | None = None
    lot_shape: LotShape | None = None
    lot_width_m: float | None = Field(default=None, ge=4.0, le=20.0)
    lot_depth_m: float | None = Field(default=None, ge=6.0, le=30.0)
    width: float | None = Field(default=None, ge=4.0, le=20.0)
    length: float | None = Field(default=None, ge=6.0, le=30.0)
    lot_facing: CardinalFacing | None = None
    soil_type: SoilType | None = None
    target_budget_idr: int | None = Field(default=None, ge=50_000_000, le=5_000_000_000)
    rooms_count: int | None = Field(default=None, ge=0, le=50)
    kdb: float | None = Field(default=None, ge=10.0, le=100.0)
    layout_json: dict[str, Any] | None = None
    occupant_profile: OccupantProfile | None = None
    custom_price_overrides: dict[str, int] | None = None

    @field_validator("title")
    @classmethod
    def check_title_non_blank(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Nama proyek minimal 2 karakter.")
        return cleaned

    @field_validator("layout_json")
    @classmethod
    def check_layout_size(cls, v: dict[str, Any] | None) -> dict[str, Any] | None:
        return _validate_layout_json_size(v)

    def resolved_width(self) -> float | None:
        val = self.lot_width_m if self.lot_width_m is not None else self.width
        return float(val) if val is not None else None

    def resolved_depth(self) -> float | None:
        val = self.lot_depth_m if self.lot_depth_m is not None else self.length
        return float(val) if val is not None else None


class ProjectUpdateRequest(BaseModel):
    """Partial project update used from Studio after AI discussion or manual edits."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "tag": "Tropis Modern",
                "region_code": "sleman_diy",
                "lot_width_m": 7.0,
                "lot_depth_m": 12.0,
                "lot_facing": "TIMUR",
                "target_budget_idr": 250_000_000,
                "rooms_count": 8,
                "kdb": 58.5,
            }
        }
    )

    title: str | None = Field(default=None, min_length=2, max_length=140)
    tag: str | None = Field(default=None, max_length=80)
    brief_text: str | None = Field(default=None, max_length=3000)
    region_code: str | None = None
    lot_shape: LotShape | None = None
    lot_width_m: float | None = Field(default=None, ge=4.0, le=20.0)
    lot_depth_m: float | None = Field(default=None, ge=6.0, le=30.0)
    width: float | None = Field(default=None, ge=4.0, le=20.0)
    length: float | None = Field(default=None, ge=6.0, le=30.0)
    lot_facing: CardinalFacing | None = None
    soil_type: SoilType | None = None
    rooms_count: int | None = Field(default=None, ge=0, le=50)
    kdb: float | None = Field(default=None, ge=10.0, le=100.0)
    layout_json: dict[str, Any] | None = None
    target_budget_idr: int | None = Field(default=None, ge=50_000_000, le=5_000_000_000)
    occupant_profile: OccupantProfile | None = None
    custom_price_overrides: dict[str, int] | None = None

    @field_validator("title")
    @classmethod
    def check_title_non_blank(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Nama proyek minimal 2 karakter.")
        return cleaned

    @field_validator("layout_json")
    @classmethod
    def check_layout_size(cls, v: dict[str, Any] | None) -> dict[str, Any] | None:
        return _validate_layout_json_size(v)


class AgentRunCreateRequest(BaseModel):
    project_id: UUID | None = None
    goal_prompt: str = Field(min_length=5, max_length=3000)
    region_code: str | None = None
    lot_shape: LotShape | None = None
    lot_width_m: float | None = Field(default=None, ge=4.0, le=20.0)
    lot_depth_m: float | None = Field(default=None, ge=6.0, le=30.0)
    lot_facing: CardinalFacing | None = None
    soil_type: SoilType | None = None
    target_budget_idr: int | None = Field(default=None, ge=50_000_000, le=5_000_000_000)
    occupant_profile: OccupantProfile | None = None
    custom_price_overrides: dict[str, int] = Field(default_factory=dict)
    input_modality: Literal["TEXT", "AUDIO", "SKETCH_IMAGE", "MULTIMODAL"] = "TEXT"


class ApproveLayoutRequest(BaseModel):
    """Approval Gate #1 payload: Human authorizes committing chosen option + optional VE/local price edits."""

    decision: Literal["APPROVED", "REJECTED"] = "APPROVED"
    selected_option_code: OptionCode = "RUMAH_TUMBUH"
    apply_ve_codes: list[str] = Field(default_factory=list)
    custom_price_overrides: dict[str, int] = Field(default_factory=dict)
    include_future_proof_foundation: bool | None = None


class RequestDispatchRequest(BaseModel):
    """Prepare Gate #2 preview before human authorizes file export & webhook dispatch."""

    partner_label: str = Field(default="Mitra Arsitek & Kontraktor", max_length=120)
    custom_webhook_url: str | None = Field(default=None, max_length=1024)
    note_for_partner: str = Field(
        default="Permintaan verifikasi pra-desain & perbandingan RAB konstruksi (GitArch).",
        max_length=500,
    )


class ApproveDispatchRequest(BaseModel):
    """Approval Gate #2 payload: Human explicitly authorizes file generation + outgoing webhook."""

    decision: Literal["APPROVED", "REJECTED"] = "APPROVED"
    custom_webhook_url: str | None = Field(default=None, max_length=1024)


class ToolLogEntry(BaseModel):
    step_order: int
    tool_name: str
    status: Literal["STARTED", "SUCCESS", "FAILED", "WAITING_HITL"]
    tool_input_json: dict[str, Any] = Field(default_factory=dict)
    tool_output_summary_json: dict[str, Any] = Field(default_factory=dict)
    duration_ms: int = 0
    created_at: str
