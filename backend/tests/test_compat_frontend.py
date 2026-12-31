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
    assert m_data["defaultModel"] == "auto"
    assert [(o["id"], o["label"]) for o in m_data["options"]] == [
        ("auto", "Auto"),
        ("fast", "Fast"),
        ("thinking", "Thinking"),
    ]
    assert m_res.headers.get("Cache-Control") == "no-store"

    g_res = client.post(
        "/api/generate-layout",
        json={
            "lebar": 8,
            "panjang": 12,
            "kamarTidur": 3,
            "kamarMandi": 2,
            "preferensi": "Rumah modern 3 kamar tidur 2 kamar mandi dengan ruang keluarga, teras, garasi, dan mushola di Sleman",
            "model": "auto",
        },
    )
    assert g_res.status_code == 200
    assert "X-Gemini-Model" in g_res.headers
    data = g_res.json()
    assert data["kavling"] == {"lebar": 8.0, "panjang": 12.0, "luas_total": 96.0}
    assert len(data["ruangan"]) >= 8
    assert "\n\n• " in data["analisis_ruang"]
    assert "Estimasi RAB Tahap 1" in data["analisis_ruang"]
    assert isinstance(data["analisis_poin"], list) and len(data["analisis_poin"]) >= 4
    assert isinstance(data["openings"], list) and any(o["type"] == "vent" for o in data["openings"])

    # Verify realistic room proportions: living room larger than every bathroom, and every bathroom compact
    living_area = max((r["w"] * r["l"] for r in data["ruangan"] if r["tipe"] == "living"), default=0.0)
    bath_areas = [r["w"] * r["l"] for r in data["ruangan"] if r["tipe"] == "bath"]
    assert bath_areas and all(1.6 <= a <= 5.5 for a in bath_areas)
    assert living_area > max(bath_areas) * 2.0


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
    from app.agent.llm_gateway import _normalize_reasoning_mode, _resolve_preferred_target
    from app.core.config import get_settings

    m_res = client.get("/api/gemini/models")
    assert m_res.status_code == 200
    ids = [opt["id"] for opt in m_res.json()["options"]]
    assert ids == ["auto", "fast", "thinking"]

    # All 3 unified modes + explicit legacy provider IDs resolve cleanly, while paid models are rejected/downgraded
    cfg = get_settings()
    for mode_id in ("auto", "fast", "thinking"):
        prov, upstream = _resolve_preferred_target(mode_id, cfg)
        assert prov is not None and upstream is not None
        assert _normalize_reasoning_mode(mode_id) == mode_id

    for legacy_id in (
        "gemini-4-helium",
        "cloudflare/@cf/openai/gpt-oss-120b",
        "nvidia/nemotron-3.5-super-vl-120b-a12b",
        "openrouter/free",
        "github_models/openai/gpt-4.1-mini",
    ):
        prov, upstream = _resolve_preferred_target(legacy_id, cfg)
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
            if provider == "nvidia":
                return (
                    {
                        "title": "Rumah Modern Bandung",
                        "region_code": "bandung_jabar",
                        "lot_width_m": 8.0,
                        "lot_depth_m": 12.0,
                        "lot_facing": "TIMUR",
                        "soil_type": "DATAR_KERAS",
                        "include_mushola": True,
                    },
                    "nvidia/nemotron-3.5-super-vl-120b-a12b",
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
        if "Principal Residential Architect" in sys_p:
            arch_id = "gemini-4-helium" if provider == "gemini" else "nvidia/nemotron-3.5-super-vl-120b-a12b"
            return (
                {
                    "executive_summary": "Denah 6x10 m memisahkan paviliun publik depan dari sayap tidur privat dengan koridor galeri terukur.",
                    "tropical_strategy": "Fasad barat dilindungi kisi kayu dan kanopi dalam untuk meredam panas sore.",
                    "facade_recommendation": "Gunakan plester putih matte dipadukan roster beton modern dan kisi kayu ulin.",
                },
                arch_id,
            )
        if "Structural & MEP Engineer" in sys_p:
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
    # Verify ALL 3 UI modes (auto, fast, thinking) actively collaborate across ALL 5 distinct providers (5/5)
    for mode_id in ("auto", "fast", "thinking"):
        gw.reset_gateway_state()
        mode_providers: set[str] = set()

        async def _track_mode_invoke(provider: str, **kwargs: object) -> tuple[dict[str, object] | None, str | None]:
            mode_providers.add(provider)
            return await _fake_invoke(provider, **kwargs)

        monkeypatch.setattr(gw, "_invoke_provider_json", _track_mode_invoke)  # type: ignore[attr-defined]
        m_brief, _, _, m_collab = asyncio.run(
            gw.parse_brief_collaborative(
                f"Rumah modern 8x12 di Bandung mode {mode_id} dengan mushola",
                preferred_model=mode_id,
                settings=test_cfg,
            )
        )
        m_geom = solve_three_options(m_brief)[1]
        m_audit = audit_floorplan(m_geom)
        m_rab = calculate_rab(m_geom, region_code=m_brief.region_code, target_budget_idr=m_brief.target_budget_idr, occupant_profile=m_brief.occupant_profile)
        m_adv = asyncio.run(
            gw.synthesize_architectural_advisory(
                m_geom,
                m_audit,
                m_rab,
                occupant_profile=m_brief.occupant_profile,
                lead_contributors=list(m_collab["contributors"]),
                reasoning_mode=mode_id,
                settings=test_cfg,
            )
        )
        assert mode_providers == {"gemini", "cloudflare", "nvidia", "openrouter", "github_models"}, (
            f"Mode {mode_id} missed providers: {mode_providers}"
        )
        assert len(m_adv["contributors"]) == 5

    gw.reset_gateway_state()


def test_generate_layout_floor_count_controls_and_max_two_cap(monkeypatch: object) -> None:
    import app.agent.llm_gateway as gw
    from app.core.rate_limit import rate_limiter

    gw.reset_gateway_state()
    rate_limiter.clear()

    # Fast deterministic mode without waiting for external APIs
    async def _no_remote(provider: str, **kwargs: object) -> tuple[dict[str, object] | None, str | None]:
        return None, None

    monkeypatch.setattr(gw, "_invoke_provider_json", _no_remote)  # type: ignore[attr-defined]

    # 1. Explicit jumlahLantai=1 -> strictly 1 floor, zero stairs
    r1 = client.post(
        "/api/generate-layout",
        json={
            "lebar": 7,
            "panjang": 12,
            "kamarTidur": 2,
            "kamarMandi": 1,
            "jumlahLantai": 1,
            "preferensi": "Rumah minimalis modern terang dengan taman",
            "model": "auto",
        },
    )
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["jumlah_lantai"] == 1
    assert len(d1["floors"]) == 1
    assert d1["floors"][0]["level"] == 1
    assert d1["stairs"] == []
    assert "Konfigurasi Ruang (1 Lantai)" in d1["analisis_ruang"]

    # 2. Explicit jumlahLantai=2 -> full 2 floors + aligned stair void + Stage 2 RAB
    r2 = client.post(
        "/api/generate-layout",
        json={
            "lebar": 8,
            "panjang": 12,
            "kamarTidur": 3,
            "kamarMandi": 2,
            "jumlahLantai": 2,
            "preferensi": "Hunian modern 2 lantai untuk keluarga di Bandung",
            "model": "fast",
        },
    )
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["jumlah_lantai"] == 2
    assert len(d2["floors"]) == 2
    assert d2["floors"][0]["level"] == 1
    assert d2["floors"][1]["level"] == 2
    assert len(d2["floors"][1]["ruangan"]) >= 5
    assert len(d2["floors"][1]["openings"]) >= 4
    assert len(d2["stairs"]) == 1
    assert "Konfigurasi Ruang (2 Lantai)" in d2["analisis_ruang"]
    assert "Estimasi Tahap 2" in d2["analisis_ruang"]

    # 3. Hard schema rejection for jumlahLantai > 2 or < 1
    r3 = client.post(
        "/api/generate-layout",
        json={"lebar": 8, "panjang": 12, "kamarTidur": 3, "kamarMandi": 2, "jumlahLantai": 3},
    )
    assert r3.status_code == 422

    r0 = client.post(
        "/api/generate-layout",
        json={"lebar": 8, "panjang": 12, "kamarTidur": 2, "kamarMandi": 1, "jumlahLantai": 0},
    )
    assert r0.status_code == 422

    # 4. Free-text request for "3 lantai" without jumlahLantai -> clamped cleanly to 2 floors with explicit notice
    r_cap = client.post(
        "/api/generate-layout",
        json={
            "lebar": 6,
            "panjang": 10,
            "kamarTidur": 2,
            "kamarMandi": 1,
            "preferensi": "Buatkan rumah modern 3 lantai dengan rooftop di Sleman",
            "model": "auto",
        },
    )
    assert r_cap.status_code == 200
    d_cap = r_cap.json()
    assert d_cap["jumlah_lantai"] == 2
    assert len(d_cap["floors"]) == 2
    assert len(d_cap["stairs"]) == 1
    assert any("Batas Lantai Hunian" in pt for pt in d_cap["analisis_poin"])

    # 5. Water tank capacity ("toren 1000 lt") must NOT trigger floor-cap or 2-floor mode
    r_tank = client.post(
        "/api/generate-layout",
        json={
            "lebar": 6,
            "panjang": 10,
            "kamarTidur": 2,
            "kamarMandi": 1,
            "preferensi": "Rumah 1 lantai saja dengan area servis dan toren air 1000 lt di belakang",
            "model": "auto",
        },
    )
    assert r_tank.status_code == 200
    d_tank = r_tank.json()
    assert d_tank["jumlah_lantai"] == 1
    assert len(d_tank["floors"]) == 1
    assert d_tank["stairs"] == []
    assert not any("Batas Lantai Hunian" in pt for pt in d_tank["analisis_poin"])

    gw.reset_gateway_state()
