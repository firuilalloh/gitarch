-- ============================================================================
-- GitArch — 005_nullable_draft_project_fields.sql (Idempotent / Safe to Re-Run)
-- Menjadikan kolom spesifikasi proyek pada public.projects boleh NULL tanpa
-- nilai default otomatis, sehingga saat user klik "Add Project" (hanya title),
-- baris baru di DB benar-benar kosong sampai diisi/didiskusikan dengan AI.
-- Aman dijalankan di Supabase SQL Editor tanpa menghapus data proyek yang ada.
-- ============================================================================

ALTER TABLE public.projects
    ALTER COLUMN tag DROP NOT NULL,
    ALTER COLUMN tag DROP DEFAULT,
    ALTER COLUMN width DROP NOT NULL,
    ALTER COLUMN width DROP DEFAULT,
    ALTER COLUMN length DROP NOT NULL,
    ALTER COLUMN length DROP DEFAULT,
    ALTER COLUMN rooms_count DROP NOT NULL,
    ALTER COLUMN rooms_count DROP DEFAULT,
    ALTER COLUMN kdb DROP NOT NULL,
    ALTER COLUMN kdb DROP DEFAULT,
    ALTER COLUMN layout_json DROP NOT NULL,
    ALTER COLUMN layout_json DROP DEFAULT,
    ALTER COLUMN brief_text DROP NOT NULL,
    ALTER COLUMN brief_text DROP DEFAULT,
    ALTER COLUMN region_code DROP NOT NULL,
    ALTER COLUMN region_code DROP DEFAULT,
    ALTER COLUMN lot_shape DROP NOT NULL,
    ALTER COLUMN lot_shape DROP DEFAULT,
    ALTER COLUMN lot_width_m DROP NOT NULL,
    ALTER COLUMN lot_width_m DROP DEFAULT,
    ALTER COLUMN lot_depth_m DROP NOT NULL,
    ALTER COLUMN lot_depth_m DROP DEFAULT,
    ALTER COLUMN lot_facing DROP NOT NULL,
    ALTER COLUMN lot_facing DROP DEFAULT,
    ALTER COLUMN soil_type DROP NOT NULL,
    ALTER COLUMN soil_type DROP DEFAULT,
    ALTER COLUMN target_budget_idr DROP NOT NULL,
    ALTER COLUMN target_budget_idr DROP DEFAULT,
    ALTER COLUMN occupant_profile_json DROP NOT NULL,
    ALTER COLUMN occupant_profile_json DROP DEFAULT,
    ALTER COLUMN custom_price_overrides_json DROP NOT NULL,
    ALTER COLUMN custom_price_overrides_json DROP DEFAULT;
