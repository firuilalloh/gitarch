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
    body = h_res.json()
    assert body["ai_collaboration_mode"] == "multi-provider-ensemble"
    providers = body["ai_providers_configured"]
    assert "nvidia" in providers and "github_models" in providers
    assert "cerebras" not in providers and "groq" not in providers


def test_multi_provider_consensus_and_specialist_advisory_pipeline(monkeypatch: object) -> None:
    import asyncio

    import app.agent.llm_gateway as gw
    from app.core.config import Settings
    from app.engines.pbg_tropical_auditor import audit_floorplan
    from app.engines.rab_engine import calculate_rab
    from app.engines.spatial_solver import solve_three_options

    gw.reset_gateway_state()
    test_cfg = Settings(
        app_name="GitArch API",
        app_version="1.0.0",
        supabase_url="",
        supabase_key="",
        frontend_url="https://gitarch.vercel.app",
        allowed_origins=("https://gitarch.vercel.app",),
        llm_provider_order=("gemini", "cloudflare", "nvidia", "openrouter", "github_models"),
        cloudflare_ai_gateway_url="",
        cloudflare_ai_gateway_token="",
        gemini_api_key="test-gem",
        gemini_api_key_fallback="",
        gemini_model="gemini-4-helium",
        gemini_fallback_model="gemini-3.5-flash-lite",
        nvidia_api_key="test-nv",
        nvidia_model="nvidia/nemotron-3.5-super-vl-120b-a12b",
        github_models_token="test-gh",
        github_models_model="openai/gpt-4.1-mini",
        cloudflare_account_id="test-acct",
        cloudflare_api_token="test-cf",
        cloudflare_text_model="@cf/openai/gpt-oss-120b",
        cloudflare_image_model="@cf/black-forest-labs/flux-1-schnell",
        cloudflare_whisper_model="@cf/openai/whisper-large-v3-turbo",
        openrouter_api_key="test-or",
        openrouter_model="openrouter/free",
        partner_webhook_url="",
        ai_collaboration_enabled=True,
    )

    calls: list[str] = []

    async def _fake_invoke(provider: str, **kwargs: object) -> tuple[dict[str, object] | None, str | None]:
        calls.append(provider)
        sys_p = str(kwargs.get("system_prompt") or "")
        if "parser brief" in sys_p:
            if provider == "gemini":
                # Lead missed elderly_friendly & soil_type; Peer will enrich them
                return (
                    {
                        "title": "Rumah Tropis Bandung",
                        "region_code": "bandung_jabar",
                        "lot_width_m": 6.0,
                        "lot_depth_m": 10.0,
                        "lot_facing": "BARAT",
                        "soil_type": "DATAR_KERAS",
                        "elderly_friendly": False,
                        "include_mushola": True,
                    },
                    "gemini-4-helium",
                )
            return (
                {
                    "title": "Rumah Tropis Bandung",
                    "region_code": "bandung_jabar",
                    "soil_type": "TANAH_URUGAN",
                    "elderly_friendly": True,
                    "include_mushola": True,
                },
                "cloudflare/@cf/meta/llama-3.3-70b-instruct-fp8-fast",
            )
        if "Arsitek Utama" in sys_p:
            return (
                {
                    "executive_summary": "Denah 6x10 m memisahkan zona publik-privat secara terukur dengan ruang terbuka depan belakang.",
                    "tropical_strategy": "Fasad barat dilindungi kisi kayu dan kanopi dalam untuk meredam panas sore.",
                    "facade_recommendation": "Gunakan plester putih matte dipadukan roster beton tropis dan kayu ulin.",
                },
                "nvidia/nemotron-3.5-super-vl-120b-a12b",
            )
        if "Insinyur Sipil" in sys_p:
            return (
                {
                    "buildability_review": "Grid kolom SNI 1726 bentang <= 4m dan 1 shaft MEP sudah optimal; uji sondir wajib sebelum pondasi.",
                },
                "github_models/openai/gpt-4.1-mini",
            )
        return (
            {
                "budget_strategy": "Alokasi anggaran Bandung efisien dengan prioritas struktur pondasi tanah urugan.",
                "ve_priority_tip": "Ganti granit ke keramik 50x50 SNI untuk penghematan cepat tanpa mengurangi kamar.",
                "contractor_brief_note": "Wajib lakukan uji sondir lokal sebelum pengecoran footplate tahap 1.",
            },
            "openrouter/nvidia/nemotron-3.5-super-vl:free",
        )

    monkeypatch.setattr(gw, "_invoke_provider_json", _fake_invoke)  # type: ignore[attr-defined]

    brief, lead_model, cached, collab = asyncio.run(
        gw.parse_brief_collaborative(
            "Rumah tumbuh 6x10 hadap barat di Bandung tanah urugan ramah lansia dengan mushola",
            settings=test_cfg,
        )
    )
    assert cached is False
    assert lead_model == "gemini-4-helium"
    assert collab["mode"] == "dual-provider-consensus"
    assert collab["consensus_agreed"] is True
    assert "elderly_friendly" in collab["enriched_fields"]
    assert "soil_type" in collab["enriched_fields"]
    assert brief.occupant_profile.elderly_friendly is True
    assert brief.soil_type == "TANAH_URUGAN"

    geom = solve_three_options(brief)[2]
    audit = audit_floorplan(geom)
    rab = calculate_rab(geom, region_code=brief.region_code, target_budget_idr=brief.target_budget_idr, occupant_profile=brief.occupant_profile)

    advisory = asyncio.run(
        gw.synthesize_architectural_advisory(
            geom,
            audit,
            rab,
            occupant_profile=brief.occupant_profile,
            lead_contributors=list(collab["contributors"]),
            settings=test_cfg,
        )
    )
    assert advisory["collaboration_mode"] == "multi-provider-ensemble"
    assert len(advisory["contributors"]) == 5  # ALL 5 providers: Gemini + Cloudflare + NVIDIA + OpenRouter + GitHub Models!
    assert "architect_consultant" in advisory["roles"]
    assert "budget_ve_advisor" in advisory["roles"]
    assert "buildability_pbg_reviewer" in advisory["roles"]
    assert "kisi kayu" in advisory["tropical_strategy"]
    assert "keramik 50x50" in advisory["ve_priority_tip"]
    assert "sondir" in advisory["buildability_review"]

    # Second call hits advisory hash-cache instantly (zero extra LLM calls)
    before_count = len(calls)
    advisory_cached = asyncio.run(
        gw.synthesize_architectural_advisory(
            geom,
            audit,
            rab,
            occupant_profile=brief.occupant_profile,
            lead_contributors=list(collab["contributors"]),
            settings=test_cfg,
        )
    )
    assert advisory_cached["cached"] is True
    assert len(calls) == before_count
    gw.reset_gateway_state()
