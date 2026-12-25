-- ============================================================================
-- GitArch — 001_schema_and_indexes.sql (Idempotent / Safe to Re-Run)
-- PostgreSQL 17 (Supabase) — 7 Core Tables + 6 Composite Indexes + Triggers
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- 1. public.hspk_regions (Master Wilayah, Indeks Konstruksi, Kiblat, & Rata-Rata Tanah)
CREATE TABLE IF NOT EXISTS public.hspk_regions (
    code TEXT PRIMARY KEY CHECK (code ~ '^[a-z0-9_]+$'),
    name TEXT NOT NULL,
    province TEXT NOT NULL,
    island TEXT NOT NULL DEFAULT 'Jawa',
    cost_index NUMERIC(5, 3) NOT NULL CHECK (cost_index > 0),
    qibla_default_deg NUMERIC(5, 2) NOT NULL DEFAULT 294.71 CHECK (qibla_default_deg >= 0 AND qibla_default_deg < 360),
    land_price_per_m2_idr BIGINT NOT NULL DEFAULT 5000000 CHECK (land_price_per_m2_idr >= 0),
    reference_year SMALLINT NOT NULL DEFAULT 2026,
    source_note TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE public.hspk_regions
    ADD COLUMN IF NOT EXISTS island TEXT NOT NULL DEFAULT 'Jawa';
ALTER TABLE public.hspk_regions
    ADD COLUMN IF NOT EXISTS land_price_per_m2_idr BIGINT NOT NULL DEFAULT 5000000;

-- 2. public.hspk_items (Katalog Harga Material & Upah AHSP — Sumber Tool #4 & #5)
CREATE TABLE IF NOT EXISTS public.hspk_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    region_code TEXT NOT NULL REFERENCES public.hspk_regions(code) ON DELETE RESTRICT,
    item_code TEXT NOT NULL,
    category TEXT NOT NULL CHECK (category IN (
        'PERSIAPAN', 'STRUKTUR_PONDASI', 'DINDING_PLESTER', 'LANTAI_FINISHING',
        'ATAP_PLAFON', 'KUSEN_PINTU_JENDELA', 'MEP_SANITASI', 'UPAH_TUKANG'
    )),
    name TEXT NOT NULL,
    unit TEXT NOT NULL CHECK (unit IN ('m2', 'm3', 'm1', 'titik', 'unit', 'ls', 'hok')),
    ahsp_coefficient NUMERIC(8, 4) NOT NULL DEFAULT 1.0000 CHECK (ahsp_coefficient > 0),
    unit_price_idr BIGINT NOT NULL CHECK (unit_price_idr >= 0 AND unit_price_idr <= 1000000000),
    stage_default SMALLINT NOT NULL DEFAULT 1 CHECK (stage_default IN (1, 2)),
    is_ve_alternative BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (region_code, item_code)
);

-- 3. public.projects (Proyek Kavling, Profil Penghuni & Override Harga Lokal)
CREATE TABLE IF NOT EXISTS public.projects (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    title TEXT NOT NULL CHECK (char_length(trim(title)) BETWEEN 2 AND 140),
    tag TEXT NOT NULL DEFAULT 'Minimalis',
    width NUMERIC(5, 2) NOT NULL DEFAULT 6.00,
    length NUMERIC(5, 2) NOT NULL DEFAULT 10.00,
    rooms_count INT NOT NULL DEFAULT 0,
    kdb NUMERIC(5, 2) NOT NULL DEFAULT 60.00,
    layout_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    brief_text TEXT NOT NULL DEFAULT '' CHECK (char_length(brief_text) <= 3000),
    region_code TEXT NOT NULL DEFAULT 'sleman_diy' REFERENCES public.hspk_regions(code),
    lot_shape TEXT NOT NULL DEFAULT 'rectangular' CHECK (lot_shape IN ('rectangular', 'trapezoid', 'irregular_slanted')),
    lot_width_m NUMERIC(5, 2) NOT NULL DEFAULT 6.00 CHECK (lot_width_m BETWEEN 4.00 AND 20.00),
    lot_depth_m NUMERIC(5, 2) NOT NULL DEFAULT 10.00 CHECK (lot_depth_m BETWEEN 6.00 AND 30.00),
    lot_facing TEXT NOT NULL DEFAULT 'BARAT' CHECK (lot_facing IN (
        'UTARA', 'TIMUR', 'SELATAN', 'BARAT', 'TIMUR_LAUT', 'TENGGARA', 'BARAT_DAYA', 'BARAT_LAUT'
    )),
    soil_type TEXT NOT NULL DEFAULT 'DATAR_KERAS' CHECK (soil_type IN ('DATAR_KERAS', 'TANAH_URUGAN', 'LAHAN_MIRING')),
    target_budget_idr BIGINT NOT NULL DEFAULT 180000000 CHECK (target_budget_idr BETWEEN 50000000 AND 5000000000),
    occupant_profile_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    custom_price_overrides_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    sketch_image_path TEXT,
    active_version_id UUID,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 4. public.floorplan_versions (Single Source of Truth: 2D = 3D = Audit = RAB)
CREATE TABLE IF NOT EXISTS public.floorplan_versions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    version_number INT NOT NULL CHECK (version_number >= 1),
    option_code TEXT NOT NULL CHECK (option_code IN ('BUDGET_FIRST', 'TROPICAL_COMFORT', 'RUMAH_TUMBUH')),
    option_label TEXT NOT NULL,
    geometry_json JSONB NOT NULL,
    invariants_passed BOOLEAN NOT NULL DEFAULT TRUE CHECK (invariants_passed = TRUE),
    audit_result_json JSONB NOT NULL,
    rab_result_json JSONB NOT NULL,
    total_rab_stage1_idr BIGINT NOT NULL CHECK (total_rab_stage1_idr >= 0),
    total_rab_stage2_idr BIGINT NOT NULL DEFAULT 0 CHECK (total_rab_stage2_idr >= 0),
    facade_image_path TEXT,
    pdf_owner_path TEXT,
    pdf_builder_path TEXT,
    xlsx_boq_path TEXT,
    is_approved_by_human BOOLEAN NOT NULL DEFAULT FALSE,
    approved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (project_id, version_number),
    CHECK (NOT is_approved_by_human OR approved_at IS NOT NULL)
);

-- Safe circular FK: projects.active_version_id -> floorplan_versions(id)
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'fk_projects_active_version'
    ) THEN
        ALTER TABLE public.projects
            ADD CONSTRAINT fk_projects_active_version
            FOREIGN KEY (active_version_id) REFERENCES public.floorplan_versions(id) ON DELETE SET NULL;
    END IF;
END $$;

-- 5. public.agent_runs (State Machine Orkestrasi Agen & 2 Approval Gate HITL)
CREATE TABLE IF NOT EXISTS public.agent_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    goal_prompt TEXT NOT NULL,
    input_modality TEXT NOT NULL DEFAULT 'TEXT' CHECK (input_modality IN ('TEXT', 'AUDIO', 'SKETCH_IMAGE', 'MULTIMODAL')),
    status TEXT NOT NULL DEFAULT 'QUEUED' CHECK (status IN (
        'QUEUED', 'RUNNING', 'AWAITING_APPROVAL_LAYOUT', 'LAYOUT_COMMITTED',
        'AWAITING_APPROVAL_DISPATCH', 'COMPLETED', 'REJECTED', 'FAILED'
    )),
    plan_steps_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    pending_proposal_json JSONB,
    committed_version_id UUID REFERENCES public.floorplan_versions(id) ON DELETE SET NULL,
    gate1_decision TEXT CHECK (gate1_decision IN ('APPROVED', 'REJECTED')),
    gate1_decided_at TIMESTAMPTZ,
    pending_dispatch_json JSONB,
    gate2_decision TEXT CHECK (gate2_decision IN ('APPROVED', 'REJECTED')),
    gate2_decided_at TIMESTAMPTZ,
    model_used TEXT,
    prompt_injection_flagged BOOLEAN NOT NULL DEFAULT FALSE,
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 6. public.agent_tool_logs (Jejak Eksekusi 8 Tool Nyata -> Live Agent Trace)
CREATE TABLE IF NOT EXISTS public.agent_tool_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id UUID NOT NULL REFERENCES public.agent_runs(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    step_order SMALLINT NOT NULL CHECK (step_order >= 1),
    tool_name TEXT NOT NULL CHECK (tool_name IN (
        'parse_brief_and_site', 'solve_spatial_layout', 'audit_tropical_mep_pbg',
        'query_hspk_and_calculate_rab', 'propose_value_engineering',
        'commit_approved_plan', 'generate_dossier_files', 'dispatch_rfq_webhook'
    )),
    status TEXT NOT NULL CHECK (status IN ('STARTED', 'SUCCESS', 'FAILED', 'WAITING_HITL')),
    tool_input_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    tool_output_summary_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    duration_ms INT NOT NULL DEFAULT 0 CHECK (duration_ms >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (run_id, step_order)
);

-- 7. public.webhook_dispatches (Bukti Audit Pengiriman RFQ Mitra — Tool #8)
CREATE TABLE IF NOT EXISTS public.webhook_dispatches (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
    run_id UUID NOT NULL REFERENCES public.agent_runs(id) ON DELETE CASCADE,
    version_id UUID NOT NULL REFERENCES public.floorplan_versions(id) ON DELETE RESTRICT,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    target_type TEXT NOT NULL CHECK (target_type IN ('DEMO_DISCORD', 'CUSTOM_HTTPS')),
    target_host TEXT NOT NULL,
    payload_summary_json JSONB NOT NULL,
    http_status SMALLINT,
    delivered BOOLEAN NOT NULL DEFAULT FALSE,
    error_reason TEXT,
    approved_by_user_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 6 Composite Performance Indexes
CREATE INDEX IF NOT EXISTS idx_hspk_items_region_cat ON public.hspk_items (region_code, category);
CREATE INDEX IF NOT EXISTS idx_projects_user_updated ON public.projects (user_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_versions_project_ver ON public.floorplan_versions (project_id, version_number DESC);
CREATE INDEX IF NOT EXISTS idx_runs_project_created ON public.agent_runs (project_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_tool_logs_run_step ON public.agent_tool_logs (run_id, step_order ASC);
CREATE INDEX IF NOT EXISTS idx_webhook_project_created ON public.webhook_dispatches (project_id, created_at DESC);

-- Automatic updated_at trigger
CREATE OR REPLACE FUNCTION public.gitarch_set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = public
AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_projects_updated_at ON public.projects;
CREATE TRIGGER trg_projects_updated_at
    BEFORE UPDATE ON public.projects
    FOR EACH ROW EXECUTE FUNCTION public.gitarch_set_updated_at();

DROP TRIGGER IF EXISTS trg_agent_runs_updated_at ON public.agent_runs;
CREATE TRIGGER trg_agent_runs_updated_at
    BEFORE UPDATE ON public.agent_runs
    FOR EACH ROW EXECUTE FUNCTION public.gitarch_set_updated_at();
