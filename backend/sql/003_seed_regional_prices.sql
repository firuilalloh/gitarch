-- ============================================================================
-- GitArch — 003_seed_regional_prices.sql (40 Regions / 34 Provinces + 800 AHSP Items)
-- Matches live Supabase public.hspk_regions & public.hspk_items 1:1 (idempotent upsert)
-- ============================================================================

INSERT INTO public.hspk_regions (code, name, province, cost_index, qibla_default_deg, reference_year, source_note, is_active)
VALUES
    ('sleman_diy', 'Kabupaten Sleman (Rata-rata)', 'DI Yogyakarta', 1.000, 294.71, 2026, 'Rata-rata pasar lokal 2026 (AHSP Permen PUPR No. 8/2023) & rata-rata tanah Sleman', TRUE),
    ('yogyakarta_diy', 'Kota Yogyakarta (Rata-rata)', 'DI Yogyakarta', 1.030, 294.71, 2026, 'Rata-rata pasar lokal 2026 (AHSP PUPR) & rata-rata provinsi DI Yogyakarta', TRUE),
    ('bantul_diy', 'Kabupaten Bantul (Rata-rata)', 'DI Yogyakarta', 0.980, 294.68, 2026, 'Rata-rata pasar lokal 2026 (AHSP PUPR) & rata-rata tanah Bantul', TRUE),
    ('kulon_progo_diy', 'Kabupaten Kulon Progo (Rata-rata)', 'DI Yogyakarta', 0.960, 294.75, 2026, 'Rata-rata pasar lokal 2026 (AHSP PUPR) & referensi Kulon Progo', TRUE),
    ('gunungkidul_diy', 'Kabupaten Gunungkidul (Rata-rata)', 'DI Yogyakarta', 0.950, 294.60, 2026, 'Rata-rata pasar lokal 2026 (AHSP PUPR) & kawasan Gunungkidul', TRUE),
    ('jabodetabek', 'Jabodetabek / DKI Jakarta (Rata-rata Tapak)', 'DKI Jakarta', 1.180, 295.15, 2026, 'Rata-rata pasar lokal 2026 (AHSP PUPR) & rata-rata tanah tapak Jakarta non-CBD', TRUE),
    ('tangerang_banten', 'Tangerang / Banten (Rata-rata)', 'Banten', 1.140, 295.22, 2026, 'Rata-rata pasar lokal 2026 (AHSP PUPR) & rata-rata tanah tapak Tangerang', TRUE),
    ('bekasi_jabar', 'Bekasi (Rata-rata)', 'Jawa Barat', 1.130, 295.10, 2026, 'Rata-rata pasar lokal 2026 (AHSP PUPR) & rata-rata tanah tapak Bekasi', TRUE),
    ('bogor_depok_jabar', 'Bogor - Depok (Rata-rata)', 'Jawa Barat', 1.120, 295.14, 2026, 'Rata-rata pasar lokal 2026 (AHSP PUPR) & rata-rata tanah tapak Bogor-Depok', TRUE),
    ('bandung_jabar', 'Bandung / Jawa Barat (Rata-rata)', 'Jawa Barat', 1.080, 295.15, 2026, 'Rata-rata pasar lokal 2026 (AHSP PUPR) & rata-rata Jawa Barat / Bandung', TRUE),
    ('semarang_jateng', 'Semarang / Jawa Tengah (Rata-rata)', 'Jawa Tengah', 1.020, 294.50, 2026, 'Rata-rata pasar lokal 2026 (AHSP PUPR) & perkiraan rata-rata Jawa Tengah', TRUE),
    ('surabaya_jatim', 'Surabaya / Jawa Timur (Rata-rata Tapak)', 'Jawa Timur', 1.100, 294.03, 2026, 'Rata-rata pasar lokal 2026 (AHSP PUPR) & rata-rata hunian Surabaya', TRUE),
    ('bali_umum', 'Bali (Rata-rata Provinsi)', 'Bali', 1.150, 293.75, 2026, 'Rata-rata pasar lokal 2026 (AHSP PUPR) & rata-rata Bali', TRUE),
    ('medan_sumut', 'Medan / Sumatera Utara (Rata-rata)', 'Sumatera Utara', 1.050, 292.79, 2026, 'Rata-rata pasar lokal 2026 (AHSP PUPR) & rata-rata Sumatera Utara', TRUE),
    ('aceh', 'Aceh (Rata-rata Provinsi)', 'Aceh', 1.070, 292.20, 2026, 'Rata-rata pasar lokal 2026 & provinsi Aceh', TRUE),
    ('sumatera_barat', 'Sumatera Barat (Rata-rata Provinsi)', 'Sumatera Barat', 1.050, 294.55, 2026, 'Rata-rata pasar lokal 2026 & provinsi Sumatera Barat', TRUE),
    ('riau', 'Riau (Rata-rata Provinsi)', 'Riau', 1.060, 293.75, 2026, 'Rata-rata pasar lokal 2026 & provinsi Riau', TRUE),
    ('kepulauan_riau', 'Kepulauan Riau (Rata-rata Provinsi)', 'Kepulauan Riau', 1.140, 293.05, 2026, 'Rata-rata pasar lokal 2026 & provinsi Kepulauan Riau', TRUE),
    ('jambi', 'Jambi (Rata-rata Provinsi)', 'Jambi', 1.040, 294.50, 2026, 'Rata-rata pasar lokal 2026 & provinsi Jambi', TRUE),
    ('sumatera_selatan', 'Sumatera Selatan (Rata-rata Provinsi)', 'Sumatera Selatan', 1.050, 294.68, 2026, 'Rata-rata pasar lokal 2026 & provinsi Sumatera Selatan', TRUE),
    ('bengkulu', 'Bengkulu (Rata-rata Provinsi)', 'Bengkulu', 1.040, 295.35, 2026, 'Rata-rata pasar lokal 2026 & provinsi Bengkulu', TRUE),
    ('lampung', 'Lampung (Rata-rata Provinsi)', 'Lampung', 1.020, 295.22, 2026, 'Rata-rata pasar lokal 2026 & provinsi Lampung', TRUE),
    ('bangka_belitung', 'Kep. Bangka Belitung (Rata-rata)', 'Kep. Bangka Belitung', 1.080, 294.15, 2026, 'Rata-rata pasar lokal 2026 & provinsi Bangka Belitung', TRUE),
    ('kalimantan_barat', 'Kalimantan Barat (Rata-rata)', 'Kalimantan Barat', 1.100, 292.25, 2026, 'Rata-rata pasar lokal 2026 & provinsi Kalimantan Barat', TRUE),
    ('kalimantan_tengah', 'Kalimantan Tengah (Rata-rata)', 'Kalimantan Tengah', 1.110, 292.65, 2026, 'Rata-rata pasar lokal 2026 & provinsi Kalimantan Tengah', TRUE),
    ('kalimantan_selatan', 'Kalimantan Selatan (Rata-rata)', 'Kalimantan Selatan', 1.100, 292.62, 2026, 'Rata-rata pasar lokal 2026 & provinsi Kalimantan Selatan', TRUE),
    ('kalimantan_timur', 'Kalimantan Timur (Rata-rata)', 'Kalimantan Timur', 1.160, 292.15, 2026, 'Rata-rata pasar lokal 2026 & provinsi Kalimantan Timur', TRUE),
    ('ntb', 'Nusa Tenggara Barat (Rata-rata)', 'Nusa Tenggara Barat', 1.060, 293.55, 2026, 'Rata-rata pasar lokal 2026 & provinsi NTB', TRUE),
    ('ntt', 'Nusa Tenggara Timur (Rata-rata)', 'Nusa Tenggara Timur', 1.100, 292.75, 2026, 'Rata-rata pasar lokal 2026 & provinsi NTT', TRUE),
    ('sulawesi_utara', 'Sulawesi Utara (Rata-rata)', 'Sulawesi Utara', 1.120, 291.35, 2026, 'Rata-rata pasar lokal 2026 & provinsi Sulawesi Utara', TRUE),
    ('gorontalo', 'Gorontalo (Rata-rata Provinsi)', 'Gorontalo', 1.100, 291.55, 2026, 'Rata-rata pasar lokal 2026 & provinsi Gorontalo', TRUE),
    ('sulawesi_tengah', 'Sulawesi Tengah (Rata-rata)', 'Sulawesi Tengah', 1.110, 291.95, 2026, 'Rata-rata pasar lokal 2026 & provinsi Sulawesi Tengah', TRUE),
    ('sulawesi_barat', 'Sulawesi Barat (Rata-rata)', 'Sulawesi Barat', 1.090, 292.40, 2026, 'Rata-rata pasar lokal 2026 & provinsi Sulawesi Barat', TRUE),
    ('sulawesi_selatan', 'Sulawesi Selatan (Rata-rata)', 'Sulawesi Selatan', 1.090, 292.55, 2026, 'Rata-rata pasar lokal 2026 & provinsi Sulawesi Selatan', TRUE),
    ('sulawesi_tenggara', 'Sulawesi Tenggara (Rata-rata)', 'Sulawesi Tenggara', 1.100, 292.10, 2026, 'Rata-rata pasar lokal 2026 & provinsi Sulawesi Tenggara', TRUE),
    ('maluku', 'Maluku (Rata-rata Provinsi)', 'Maluku', 1.180, 291.45, 2026, 'Rata-rata pasar lokal 2026 & provinsi Maluku', TRUE),
    ('maluku_utara', 'Maluku Utara (Rata-rata)', 'Maluku Utara', 1.180, 291.15, 2026, 'Rata-rata pasar lokal 2026 & provinsi Maluku Utara', TRUE),
    ('papua', 'Papua (Rata-rata Provinsi)', 'Papua', 1.280, 291.10, 2026, 'Rata-rata pasar lokal 2026 & provinsi Papua', TRUE),
    ('papua_barat', 'Papua Barat (Rata-rata Provinsi)', 'Papua Barat', 1.250, 291.20, 2026, 'Rata-rata pasar lokal 2026 & provinsi Papua Barat', TRUE),
    ('perdesaan_umum', 'Kawasan Perdesaan Umum Indonesia', 'Seluruh Indonesia', 0.920, 294.70, 2026, 'Rata-rata pasar lokal perdesaan Indonesia 2026', TRUE)
ON CONFLICT (code) DO UPDATE SET
    name = EXCLUDED.name,
    province = EXCLUDED.province,
    cost_index = EXCLUDED.cost_index,
    qibla_default_deg = EXCLUDED.qibla_default_deg,
    reference_year = EXCLUDED.reference_year,
    source_note = EXCLUDED.source_note,
    is_active = EXCLUDED.is_active;

WITH base_items (item_code, category, name, unit, ahsp_coefficient, base_price_idr, stage_default, is_ve_alternative) AS (
    VALUES
        ('PERSIAPAN_BOUWPLANK', 'PERSIAPAN', 'Pembersihan Lahan & Pengukuran Bouwplank', 'm2', 1.0000::numeric, 65000::bigint, 1::smallint, FALSE),
        ('PONDASI_BATU_KALI', 'STRUKTUR_PONDASI', 'Pondasi Batu Kali Menerus (Standar 1 Lantai)', 'm3', 1.0000::numeric, 980000::bigint, 1::smallint, FALSE),
        ('PONDASI_FOOTPLATE_LT2', 'STRUKTUR_PONDASI', 'Pondasi Footplate Beton Bertulang Siap 2 Lantai (80x80 cm)', 'titik', 1.0000::numeric, 1850000::bigint, 1::smallint, FALSE),
        ('BETON_STRUKTUR_SNI', 'STRUKTUR_PONDASI', 'Beton Bertulang Sloof, Kolom Utama SNI 1726 & Ring Balk', 'm3', 1.0000::numeric, 4150000::bigint, 1::smallint, FALSE),
        ('URUG_TANAH_TALUD', 'STRUKTUR_PONDASI', 'Urug Tanah Padat / Talud Pengaman (Tanah Urugan / Miring)', 'm3', 1.0000::numeric, 320000::bigint, 1::smallint, FALSE),
        ('DINDING_BATA_RINGAN', 'DINDING_PLESTER', 'Pasangan Dinding Bata Ringan (Hebel 10 cm + Mortar)', 'm2', 1.0000::numeric, 155000::bigint, 1::smallint, FALSE),
        ('PLESTER_ACI_CAT', 'DINDING_PLESTER', 'Plester, Acian & Pengecatan Dinding 2 Sisi (Cat Tropis)', 'm2', 1.0000::numeric, 135000::bigint, 1::smallint, FALSE),
        ('LANTAI_GRANIT_60', 'LANTAI_FINISHING', 'Pasang Lantai Homogenous Tile / Granit 60x60 cm', 'm2', 1.0500::numeric, 295000::bigint, 1::smallint, FALSE),
        ('LANTAI_KERAMIK_50', 'LANTAI_FINISHING', 'Pasang Lantai Keramik 50x50 cm (Alternatif Hemat VE)', 'm2', 1.0500::numeric, 175000::bigint, 1::smallint, TRUE),
        ('ATAP_BAJA_RINGAN', 'ATAP_PLAFON', 'Rangka Atap Baja Ringan + Genteng Metal Pasir + Talang Bebas Rembes', 'm2', 1.1500::numeric, 275000::bigint, 1::smallint, FALSE),
        ('PLAFON_GYPSUM', 'ATAP_PLAFON', 'Plafon Gypsum 9mm Rangka Hollow (Plafon Tropis >= 3m)', 'm2', 1.0000::numeric, 135000::bigint, 1::smallint, FALSE),
        ('PINTU_STANDAR', 'KUSEN_PINTU_JENDELA', 'Kusen Aluminium/Kayu + Daun Pintu Standar + Handle', 'unit', 1.0000::numeric, 1850000::bigint, 1::smallint, FALSE),
        ('PINTU_RAMAH_LANSIA', 'KUSEN_PINTU_JENDELA', 'Kusen + Pintu Lebar >= 90 cm Ramah Lansia/Kursi Roda (Tanpa Ambang)', 'unit', 1.0000::numeric, 2250000::bigint, 1::smallint, FALSE),
        ('JENDELA_ALUMINIUM', 'KUSEN_PINTU_JENDELA', 'Jendela Aluminium Kaca Bening + Ventilasi Silang', 'unit', 1.0000::numeric, 1350000::bigint, 1::smallint, FALSE),
        ('MEP_TITIK_LISTRIK', 'MEP_SANITASI', 'Instalasi Titik Lampu, Stopkontak, AC & Panel MCB SNI', 'titik', 1.0000::numeric, 245000::bigint, 1::smallint, FALSE),
        ('MEP_SHAFT_PIPA', 'MEP_SANITASI', 'Instalasi 1 Shaft Pipa Air Bersih & Air Kotor (Wet-Zone Stacking)', 'ls', 1.0000::numeric, 4200000::bigint, 1::smallint, FALSE),
        ('SANITAIR_KM_WC', 'MEP_SANITASI', 'Paket Sanitair KM/WC (Kloset Duduk, Shower, Keramik Anti-Slip)', 'unit', 1.0000::numeric, 4650000::bigint, 1::smallint, FALSE),
        ('SEPTICTANK_RESAPAN', 'MEP_SANITASI', 'Bio-Septictank + Sumur Resapan Air Hujan (Jarak >= 10m dari Sumur)', 'unit', 1.0000::numeric, 4500000::bigint, 1::smallint, FALSE),
        ('DAK_BETON_STAGE2', 'STRUKTUR_PONDASI', 'Pelat Dak Beton Bertulang + Tangga Beton (Tahap 2 Naik Lantai 2)', 'm2', 1.0000::numeric, 1350000::bigint, 2::smallint, FALSE),
        ('CARPORT_RABAT_HEMAT', 'LANTAI_FINISHING', 'Perkerasan Carport Rabat Beton / Grass Block (Alternatif Hemat VE)', 'm2', 1.0000::numeric, 210000::bigint, 1::smallint, TRUE)
)
INSERT INTO public.hspk_items (
    region_code, item_code, category, name, unit, ahsp_coefficient, unit_price_idr, stage_default, is_ve_alternative
)
SELECT
    r.code,
    b.item_code,
    b.category,
    b.name,
    b.unit,
    b.ahsp_coefficient,
    (ROUND((b.base_price_idr * r.cost_index) / 1000.0) * 1000)::bigint,
    b.stage_default,
    b.is_ve_alternative
FROM public.hspk_regions r
CROSS JOIN base_items b
ON CONFLICT (region_code, item_code) DO UPDATE SET
    category = EXCLUDED.category,
    name = EXCLUDED.name,
    unit = EXCLUDED.unit,
    ahsp_coefficient = EXCLUDED.ahsp_coefficient,
    unit_price_idr = EXCLUDED.unit_price_idr,
    stage_default = EXCLUDED.stage_default,
    is_ve_alternative = EXCLUDED.is_ve_alternative,
    updated_at = NOW();
