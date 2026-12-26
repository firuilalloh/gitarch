"""Verify blank draft project creation (no hardcoded defaults) and Studio PATCH updates."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.dependencies.auth import AuthContext, get_auth_context
from app.schemas.agent import ProjectCreateRequest
from main import app


class _FakeTable:
    def __init__(self, captured: list[tuple[str, dict[str, Any]]]) -> None:
        self._captured = captured
        self._op = ""
        self._payload: dict[str, Any] = {}

    def insert(self, payload: dict[str, Any]) -> _FakeTable:
        self._op = "insert"
        self._payload = dict(payload)
        self._captured.append(("insert", dict(payload)))
        return self

    def update(self, payload: dict[str, Any]) -> _FakeTable:
        self._op = "update"
        self._payload = dict(payload)
        self._captured.append(("update", dict(payload)))
        return self

    def eq(self, _col: str, _val: Any) -> _FakeTable:
        return self

    def execute(self) -> SimpleNamespace:
        row = {"id": str(uuid4()), **self._payload}
        return SimpleNamespace(data=[row])


class _FakeDB:
    def __init__(self) -> None:
        self.captured: list[tuple[str, dict[str, Any]]] = []

    def table(self, name: str) -> _FakeTable:
        assert name == "projects"
        return _FakeTable(self.captured)


def test_project_create_request_has_zero_hardcoded_spec_defaults() -> None:
    req = ProjectCreateRequest(title="  Rumah Keluarga  ")
    assert req.title == "Rumah Keluarga"
    assert req.tag is None
    assert req.brief_text is None
    assert req.region_code is None
    assert req.lot_shape is None
    assert req.lot_width_m is None
    assert req.lot_depth_m is None
    assert req.width is None
    assert req.length is None
    assert req.lot_facing is None
    assert req.soil_type is None
    assert req.target_budget_idr is None
    assert req.rooms_count is None
    assert req.kdb is None
    assert req.layout_json is None
    assert req.occupant_profile is None
    assert req.custom_price_overrides is None
    assert req.resolved_width() is None
    assert req.resolved_depth() is None

    with pytest.raises(ValidationError):
        ProjectCreateRequest(title="   ")


def test_create_draft_project_inserts_only_user_id_and_title() -> None:
    fake_db = _FakeDB()
    uid = str(uuid4())
    app.dependency_overrides[get_auth_context] = lambda: AuthContext(
        user_id=uid,
        email="tester@example.com",
        name="Tester",
        access_token="tok",
        db=fake_db,
    )
    try:
        client = TestClient(app)
        res = client.post("/api/v1/projects", json={"title": "Rumah Impian"})
        assert res.status_code == 201
        assert len(fake_db.captured) == 1
        op, inserted = fake_db.captured[0]
        assert op == "insert"
        assert inserted == {"user_id": uid, "title": "Rumah Impian"}

        # Compat alias /api/projects behaves identically
        res2 = client.post("/api/projects", json={"title": "Rumah Kedua"})
        assert res2.status_code == 201
        assert fake_db.captured[1][1] == {"user_id": uid, "title": "Rumah Kedua"}
    finally:
        app.dependency_overrides.clear()


def test_patch_project_populates_studio_and_ai_fields_cleanly() -> None:
    fake_db = _FakeDB()
    uid = str(uuid4())
    pid = str(uuid4())
    app.dependency_overrides[get_auth_context] = lambda: AuthContext(
        user_id=uid,
        email="tester@example.com",
        name="Tester",
        access_token="tok",
        db=fake_db,
    )
    try:
        client = TestClient(app)
        res = client.patch(
            f"/api/v1/projects/{pid}",
            json={
                "tag": "Tropis Modern",
                "region_code": "Sleman",
                "lot_shape": "rectangular",
                "lot_width_m": 7.0,
                "lot_depth_m": 12.0,
                "lot_facing": "TIMUR",
                "soil_type": "DATAR_KERAS",
                "target_budget_idr": 250_000_000,
                "rooms_count": 8,
                "kdb": 58.5,
                "brief_text": "2 kamar tidur, mushola, dan taman belakang",
                "custom_price_overrides": {"DND_BATA_RINGAN": 145000},
            },
        )
        assert res.status_code == 200
        assert len(fake_db.captured) == 1
        op, updated = fake_db.captured[0]
        assert op == "update"
        assert updated["tag"] == "Tropis Modern"
        assert updated["region_code"] == "sleman_diy"
        assert updated["width"] == 7.0 and updated["lot_width_m"] == 7.0
        assert updated["length"] == 12.0 and updated["lot_depth_m"] == 12.0
        assert updated["lot_shape"] == "rectangular"
        assert updated["lot_facing"] == "TIMUR"
        assert updated["soil_type"] == "DATAR_KERAS"
        assert updated["target_budget_idr"] == 250_000_000
        assert updated["rooms_count"] == 8
        assert updated["kdb"] == 58.5
        assert updated["custom_price_overrides_json"] == {"DND_BATA_RINGAN": 145000}
    finally:
        app.dependency_overrides.clear()
