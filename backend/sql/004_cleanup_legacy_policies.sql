-- ============================================================================
-- GitArch — 004_cleanup_legacy_policies.sql
-- Opsional jalankan 1x di Supabase SQL Editor untuk menghapus 4 policy duplikat
-- lama {public} pada tabel projects dan memperketat 2 policy pada profiles.
-- (4 policy hardened {authenticated} pada projects tetap dipertahankan.)
-- ============================================================================

DROP POLICY IF EXISTS "User bisa membuat project sendiri" ON public.projects;
DROP POLICY IF EXISTS "User bisa menghapus project sendiri" ON public.projects;
DROP POLICY IF EXISTS "User bisa mengupdate project sendiri" ON public.projects;
DROP POLICY IF EXISTS "User hanya bisa melihat project sendiri" ON public.projects;

DROP POLICY IF EXISTS "User bisa melihat profil sendiri" ON public.profiles;
DROP POLICY IF EXISTS "User bisa mengupdate profil sendiri" ON public.profiles;

DROP POLICY IF EXISTS "profiles_select_own" ON public.profiles;
CREATE POLICY "profiles_select_own" ON public.profiles
    FOR SELECT TO authenticated
    USING ((SELECT auth.uid()) = id);

DROP POLICY IF EXISTS "profiles_update_own" ON public.profiles;
CREATE POLICY "profiles_update_own" ON public.profiles
    FOR UPDATE TO authenticated
    USING ((SELECT auth.uid()) = id)
    WITH CHECK ((SELECT auth.uid()) = id);
