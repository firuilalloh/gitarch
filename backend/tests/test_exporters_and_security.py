"""Verify 2-Mode PDF, Anti-Excel Formula Injection, Magic Bytes upload guard, & Auth security."""

from __future__ import annotations

import io

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from PIL import Image

from app.core.security import sanitize_excel_cell, validate_redirect_url, verify_image_upload
from app.engines.exporters import generate_excel_boq, generate_pdf_dossier
from app.engines.pbg_tropical_auditor import audit_floorplan
from app.engines.rab_engine import calculate_rab
from app.engines.spatial_solver import solve_three_options
from app.schemas.geometry import ParsedBrief
from main import app


def test_pdf_two_modes_and_excel_anti_formula_injection() -> None:
    brief = ParsedBrief(lot_width_m=6.0, lot_depth_m=10.0)
    geom = solve_three_options(brief)[2]
    audit = audit_floorplan(geom)
    rab = calculate_rab(geom, region_code="sleman_diy", target_budget_idr=180_000_000, occupant_profile=brief.occupant_profile)

    pdf_owner = generate_pdf_dossier(project_title="Rumah Sleman", geometry=geom, audit=audit, rab=rab, mode="owner")
    pdf_builder = generate_pdf_dossier(project_title="Rumah Sleman", geometry=geom, audit=audit, rab=rab, mode="builder")
    assert pdf_owner.startswith(b"%PDF-") and len(pdf_owner) > 1000
    assert pdf_builder.startswith(b"%PDF-") and len(pdf_builder) > 1000

    # Inject malicious Excel formula into project title
    evil_title = "=CMD|' /C calc'!A0"
    xlsx_bytes = generate_excel_boq(project_title=evil_title, geometry=geom, audit=audit, rab=rab)
    wb = load_workbook(io.BytesIO(xlsx_bytes))
    assert set(wb.sheetnames) == {"Ringkasan_Proyek", "RAB_BoQ_AHSP", "Audit_PrePBG_dan_Ruang"}
    cell_val = wb["Ringkasan_Proyek"]["B2"].value
    assert isinstance(cell_val, str) and cell_val.startswith("'=CMD")
    assert sanitize_excel_cell("+1+1") == "'+1+1"
    assert sanitize_excel_cell("@SUM(A1:A5)") == "'@SUM(A1:A5)"


def test_upload_magic_bytes_rejects_spoofed_files_and_accepts_real_png() -> None:
    # Fake executable masquerading as image
    with pytest.raises(HTTPException) as exc:
        verify_image_upload(b"MZ\x90\x00\x03\x00\x00\x00not_a_real_image")
    assert exc.value.status_code == 400

    # Valid tiny PNG
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(79, 70, 229)).save(buf, format="PNG")
    assert verify_image_upload(buf.getvalue()) == "image/png"


def test_redirect_open_redirect_protection_and_no_demo_endpoints() -> None:
    allowed = ("https://gitarch.vercel.app", "http://localhost:5173")
    assert validate_redirect_url("https://gitarch.vercel.app/reset-password", allowed) == "https://gitarch.vercel.app/reset-password"

    with pytest.raises(HTTPException) as exc:
        validate_redirect_url("https://evil-phish.example/steal", allowed)
    assert exc.value.status_code == 400

    client = TestClient(app)
    res = client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "pengguna@gitarch.id", "redirect_to": "https://gitarch.vercel.app/reset-password"},
    )
    assert res.status_code == 200
    assert "Jika email terdaftar" in res.json()["message"]

    # Zero demo login shortcuts in production
    assert client.post("/api/auth/demo-session").status_code == 404
    assert client.post("/api/v1/auth/demo-session").status_code == 404


def test_pkce_verifier_store_and_register_password_schema() -> None:
    from app.routers.auth import _pkce_verifiers, _store_pkce_verifier
    from app.schemas.auth import RegisterRequest

    # Matches live LoginView.vue placeholder ("Minimal 6 karakter")
    req = RegisterRequest(full_name="Budi Santoso", email="budi@example.com", password="abc123")
    assert req.full_name == "Budi Santoso"

    _pkce_verifiers.clear()
    _store_pkce_verifier("test_verifier_123456")
    assert any(v == "test_verifier_123456" for v, _ in _pkce_verifiers)
    _pkce_verifiers.clear()


def test_pdf_xml_markup_injection_is_safely_escaped() -> None:
    brief = ParsedBrief(lot_width_m=6.0, lot_depth_m=10.0)
    geom = solve_three_options(brief)[2]
    audit = audit_floorplan(geom)
    rab = calculate_rab(geom, region_code="sleman_diy", target_budget_idr=180_000_000, occupant_profile=brief.occupant_profile)

    malicious_title = "Rumah A & B <para><b><script>alert(1)</script>"
    malicious_advisory = {
        "executive_summary": "Ringkasan <script> & <b>aman</b>",
        "tropical_strategy": "Angin silang <tag> optimal",
        "facade_recommendation": "Kisi kayu & roster",
        "budget_strategy": "Hemat <= 180jt",
        "ve_priority_tip": "Keramik 50x50",
    }
    pdf_owner = generate_pdf_dossier(
        project_title=malicious_title, geometry=geom, audit=audit, rab=rab, mode="owner", advisory=malicious_advisory
    )
    pdf_builder = generate_pdf_dossier(
        project_title=malicious_title, geometry=geom, audit=audit, rab=rab, mode="builder", advisory=malicious_advisory
    )
    assert pdf_owner.startswith(b"%PDF-") and len(pdf_owner) > 1000
    assert pdf_builder.startswith(b"%PDF-") and len(pdf_builder) > 1000


def test_bounded_upload_rejects_oversized_stream_and_filter_and_jsonb_limits() -> None:
    import asyncio
    from fastapi import UploadFile
    from pydantic import ValidationError

    from app.core.security import read_upload_limited
    from app.core.utils import sanitize_filter_text
    from app.schemas.agent import ProjectCreateRequest

    # Bounded stream reader rejects oversized upload with HTTP 413
    oversized = UploadFile(filename="bomb.png", file=io.BytesIO(b"A" * (1024 * 1024 + 128)))
    with pytest.raises(HTTPException) as exc_413:
        asyncio.run(read_upload_limited(oversized, max_bytes=1024 * 1024, label="gambar"))
    assert exc_413.value.status_code == 413

    # PostgREST filter sanitization removes wildcards & control chars
    assert sanitize_filter_text("Jawa%,id.eq.1;DROP TABLE--") == "Jawaideq1DROP TABLE--"

    # Oversized layout_json (> 200 KB) is rejected at schema validation
    with pytest.raises(ValidationError):
        ProjectCreateRequest(title="Proyek Uji", layout_json={"blob": "x" * 210_000})

    # CSP header is enforced on /api/* endpoints
    client = TestClient(app)
    res = client.get("/api/gemini/models")
    assert res.status_code == 200
    assert "frame-ancestors 'none'" in (res.headers.get("Content-Security-Policy") or "")
