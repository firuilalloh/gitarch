-- ============================================================================
-- GitArch — 002_rls_and_storage.sql (Hardened PostgreSQL 17 RLS + Anti-IDOR)
-- ============================================================================

-- Revoke default public/anon privileges strictly on GitArch tables (safe alongside any existing tables)
REVOKE ALL ON
    public.hspk_regions,
    public.hspk_items,
    public.projects,
    public.floorplan_versions,
    public.agent_runs,
    public.agent_tool_logs,
    public.webhook_dispatches
FROM PUBLIC, anon;

-- Reference tables: read-only for authenticated users (and anon health/region catalog read)
GRANT SELECT ON public.hspk_regions, public.hspk_items TO authenticated, anon;

-- Private tables: authenticated CRUD governed strictly by RLS
GRANT SELECT, INSERT, UPDATE, DELETE ON
    public.projects,
    public.floorplan_versions,
    public.agent_runs,
    public.agent_tool_logs,
    public.webhook_dispatches
TO authenticated;

-- Enable RLS across all 7 tables
ALTER TABLE public.hspk_regions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.hspk_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.projects ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.floorplan_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.agent_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.agent_tool_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.webhook_dispatches ENABLE ROW LEVEL SECURITY;

-- Policies for Read-Only Reference Tables
DROP POLICY IF EXISTS "hspk_regions_read" ON public.hspk_regions;
CREATE POLICY "hspk_regions_read" ON public.hspk_regions
    FOR SELECT TO authenticated, anon USING (is_active = TRUE);

DROP POLICY IF EXISTS "hspk_items_read" ON public.hspk_items;
CREATE POLICY "hspk_items_read" ON public.hspk_items
    FOR SELECT TO authenticated, anon USING (TRUE);

-- Policies for Private Multi-Tenant Tables (all UPDATEs include USING + WITH CHECK)
DROP POLICY IF EXISTS "projects_select_own" ON public.projects;
CREATE POLICY "projects_select_own" ON public.projects
    FOR SELECT TO authenticated USING ((SELECT auth.uid()) = user_id);
DROP POLICY IF EXISTS "projects_insert_own" ON public.projects;
CREATE POLICY "projects_insert_own" ON public.projects
    FOR INSERT TO authenticated WITH CHECK ((SELECT auth.uid()) = user_id);
DROP POLICY IF EXISTS "projects_update_own" ON public.projects;
CREATE POLICY "projects_update_own" ON public.projects
    FOR UPDATE TO authenticated
    USING ((SELECT auth.uid()) = user_id)
    WITH CHECK ((SELECT auth.uid()) = user_id);
DROP POLICY IF EXISTS "projects_delete_own" ON public.projects;
CREATE POLICY "projects_delete_own" ON public.projects
    FOR DELETE TO authenticated USING ((SELECT auth.uid()) = user_id);

DROP POLICY IF EXISTS "versions_select_own" ON public.floorplan_versions;
CREATE POLICY "versions_select_own" ON public.floorplan_versions
    FOR SELECT TO authenticated USING ((SELECT auth.uid()) = user_id);
DROP POLICY IF EXISTS "versions_insert_own" ON public.floorplan_versions;
CREATE POLICY "versions_insert_own" ON public.floorplan_versions
    FOR INSERT TO authenticated WITH CHECK (
        (SELECT auth.uid()) = user_id
        AND EXISTS (SELECT 1 FROM public.projects p WHERE p.id = project_id AND p.user_id = (SELECT auth.uid()))
    );
DROP POLICY IF EXISTS "versions_update_own" ON public.floorplan_versions;
CREATE POLICY "versions_update_own" ON public.floorplan_versions
    FOR UPDATE TO authenticated
    USING ((SELECT auth.uid()) = user_id)
    WITH CHECK ((SELECT auth.uid()) = user_id);
DROP POLICY IF EXISTS "versions_delete_own" ON public.floorplan_versions;
CREATE POLICY "versions_delete_own" ON public.floorplan_versions
    FOR DELETE TO authenticated USING ((SELECT auth.uid()) = user_id);

DROP POLICY IF EXISTS "runs_select_own" ON public.agent_runs;
CREATE POLICY "runs_select_own" ON public.agent_runs
    FOR SELECT TO authenticated USING ((SELECT auth.uid()) = user_id);
DROP POLICY IF EXISTS "runs_insert_own" ON public.agent_runs;
CREATE POLICY "runs_insert_own" ON public.agent_runs
    FOR INSERT TO authenticated WITH CHECK (
        (SELECT auth.uid()) = user_id
        AND EXISTS (SELECT 1 FROM public.projects p WHERE p.id = project_id AND p.user_id = (SELECT auth.uid()))
    );
DROP POLICY IF EXISTS "runs_update_own" ON public.agent_runs;
CREATE POLICY "runs_update_own" ON public.agent_runs
    FOR UPDATE TO authenticated
    USING ((SELECT auth.uid()) = user_id)
    WITH CHECK ((SELECT auth.uid()) = user_id);
DROP POLICY IF EXISTS "runs_delete_own" ON public.agent_runs;
CREATE POLICY "runs_delete_own" ON public.agent_runs
    FOR DELETE TO authenticated USING ((SELECT auth.uid()) = user_id);

DROP POLICY IF EXISTS "tool_logs_select_own" ON public.agent_tool_logs;
CREATE POLICY "tool_logs_select_own" ON public.agent_tool_logs
    FOR SELECT TO authenticated USING ((SELECT auth.uid()) = user_id);
DROP POLICY IF EXISTS "tool_logs_insert_own" ON public.agent_tool_logs;
CREATE POLICY "tool_logs_insert_own" ON public.agent_tool_logs
    FOR INSERT TO authenticated WITH CHECK (
        (SELECT auth.uid()) = user_id
        AND EXISTS (SELECT 1 FROM public.agent_runs r WHERE r.id = run_id AND r.user_id = (SELECT auth.uid()))
    );

DROP POLICY IF EXISTS "webhooks_select_own" ON public.webhook_dispatches;
CREATE POLICY "webhooks_select_own" ON public.webhook_dispatches
    FOR SELECT TO authenticated USING ((SELECT auth.uid()) = user_id);
DROP POLICY IF EXISTS "webhooks_insert_own" ON public.webhook_dispatches;
CREATE POLICY "webhooks_insert_own" ON public.webhook_dispatches
    FOR INSERT TO authenticated WITH CHECK (
        (SELECT auth.uid()) = user_id
        AND EXISTS (SELECT 1 FROM public.agent_runs r WHERE r.id = run_id AND r.user_id = (SELECT auth.uid()))
    );

-- Private Storage Bucket: project-assets (max 4 MB, strict MIME, 2-level path {user_id}/{project_id}/{file})
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES (
    'project-assets',
    'project-assets',
    FALSE,
    4194304,
    ARRAY[
        'image/jpeg',
        'image/png',
        'image/webp',
        'application/pdf',
        'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    ]
)
ON CONFLICT (id) DO UPDATE SET
    public = EXCLUDED.public,
    file_size_limit = EXCLUDED.file_size_limit,
    allowed_mime_types = EXCLUDED.allowed_mime_types;

DROP POLICY IF EXISTS "project_assets_own_read" ON storage.objects;
CREATE POLICY "project_assets_own_read" ON storage.objects
    FOR SELECT TO authenticated
    USING (bucket_id = 'project-assets' AND (storage.foldername(name))[1] = (SELECT auth.uid())::text);

DROP POLICY IF EXISTS "project_assets_own_insert" ON storage.objects;
CREATE POLICY "project_assets_own_insert" ON storage.objects
    FOR INSERT TO authenticated
    WITH CHECK (bucket_id = 'project-assets' AND (storage.foldername(name))[1] = (SELECT auth.uid())::text);

DROP POLICY IF EXISTS "project_assets_own_delete" ON storage.objects;
CREATE POLICY "project_assets_own_delete" ON storage.objects
    FOR DELETE TO authenticated
    USING (bucket_id = 'project-assets' AND (storage.foldername(name))[1] = (SELECT auth.uid())::text);
