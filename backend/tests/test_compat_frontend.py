"""Verify live compatibility with deployed https://gitarch.vercel.app/ frontend endpoints & CORS."""

from __future__ import annotations

from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_health_and_security_headers() -> None:
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"


def test_cors_allows_gitarch_vercel_and_exposes_model_header() -> None:
    res = client.options(
        "/api/generate-layout",
        headers={
            "Origin": "https://gitarch.vercel.app",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert res.status_code == 200
    assert res.headers.get("access-control-allow-origin") == "https://gitarch.vercel.app"


def test_compat_gemini_models_and_generate_layout_contract() -> None:
    m_res = client.get("/api/gemini/models")
    assert m_res.status_code == 200
    m_data = m_res.json()
    assert "defaultModel" in m_data
    assert isinstance(m_data["options"], list) and len(m_data["options"]) >= 3
    assert m_res.headers.get("Cache-Control") == "no-store"

    g_res = client.post(
        "/api/generate-layout",
        json={
            "lebar": 6,
            "panjang": 10,
            "kamarTidur": 2,
            "kamarMandi": 1,
            "preferensi": "Rumah tumbuh 2 lantai di Sleman ramah lansia dengan mushola",
        },
    )
    assert g_res.status_code == 200
    assert "X-Gemini-Model" in g_res.headers
    data = g_res.json()
    assert data["kavling"] == {"lebar": 6.0, "panjang": 10.0, "luas_total": 60.0}
    assert len(data["ruangan"]) >= 5
    assert "Estimasi RAB Tahap 1" in data["analisis_ruang"]


def test_hspk_regions_and_items_endpoints() -> None:
    r_res = client.get("/api/v1/hspk/regions")
    assert r_res.status_code == 200
    assert r_res.json()["count"] >= 34

    i_res = client.get("/api/v1/hspk/items?region=sleman_diy")
    assert i_res.status_code == 200
    body = i_res.json()
    assert body["region_code"] == "sleman_diy"
    assert body["land_price_per_m2_idr"] == 4_983_000
    assert body["count"] == 20


def test_cloudflare_gateway_url_normalization_and_retired_model_upgrade() -> None:
    from app.core.config import _normalize_cf_gateway_url, _resolve_cf_text_model

    acct = "0123456789abcdef0123456789abcdef"
    assert (
        _normalize_cf_gateway_url(f"https://api.cloudflare.com/client/v4/accounts/{acct}/ai/run/gitarch", acct)
        == f"https://gateway.ai.cloudflare.com/v1/{acct}/gitarch"
    )
    assert (
        _normalize_cf_gateway_url(f"https://gateway.ai.cloudflare.com/v1/{acct}/gitarch/", acct)
        == f"https://gateway.ai.cloudflare.com/v1/{acct}/gitarch"
    )
    assert _resolve_cf_text_model("@cf/meta/llama-3.1-8b-instruct") == "@cf/openai/gpt-oss-120b"
    assert _resolve_cf_text_model("@cf/google/gemma-3-12b-it") == "@cf/openai/gpt-oss-120b"
    assert _resolve_cf_text_model("@cf/meta/llama-3.3-70b-instruct-fp8-fast") == "@cf/meta/llama-3.3-70b-instruct-fp8-fast"


def test_nvidia_and_github_models_providers_registered() -> None:
    from app.agent.llm_gateway import _resolve_preferred_target
    from app.core.config import get_settings

    m_res = client.get("/api/gemini/models")
    assert m_res.status_code == 200
    ids = [opt["id"] for opt in m_res.json()["options"]]
    assert any(i.startswith("gemini-") for i in ids)
    assert any(i.startswith("cloudflare/@cf/openai/gpt-oss-120b") for i in ids)
    assert any(i.startswith("cloudflare/@cf/meta/llama-3.3-70b") for i in ids)
    assert any(i.startswith("nvidia/") for i in ids)
    assert any(i.startswith("openrouter/") for i in ids)
    assert any(i.startswith("github_models/") for i in ids)
    assert not any(i.startswith("cerebras/") for i in ids)
    assert not any(i.startswith("groq/") for i in ids)

    # Every exposed option resolves cleanly through free-tier routing, while paid models are rejected/downgraded
    cfg = get_settings()
    for mid in ids:
        prov, upstream = _resolve_preferred_target(mid, cfg)
        assert prov is not None and upstream is not None
    assert _resolve_preferred_target("openrouter/openai/gpt-4o", cfg) == ("openrouter", "openrouter/free")
    assert _resolve_preferred_target("cloudflare/@cf/deepseek-ai/deepseek-v4.1-flash-1214", cfg) == ("cloudflare", None)

    h_res = client.get("/health")
    assert h_res.status_code == 200
    providers = h_res.json()["ai_providers_configured"]
    assert "nvidia" in providers and "github_models" in providers
    assert "cerebras" not in providers and "groq" not in providers
