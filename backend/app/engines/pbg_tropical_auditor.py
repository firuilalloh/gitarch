"""Deterministic Tropical Comfort, Sun-Path (07–17 WIB), Qibla, MEP & Pre-PBG Compliance Auditor."""

from __future__ import annotations

import math

from app.schemas.geometry import FloorplanGeometry
from app.schemas.rab import AuditCheckItem, SunPathSlot, TropicalAuditResult

_FACING_DEG: dict[str, float] = {
    "UTARA": 0.0,
    "TIMUR_LAUT": 45.0,
    "TIMUR": 90.0,
    "TENGGARA": 135.0,
    "SELATAN": 180.0,
    "BARAT_DAYA": 225.0,
    "BARAT": 270.0,
    "BARAT_LAUT": 315.0,
}


def _build_sun_path(facing: str) -> list[SunPathSlot]:
    """Deterministic Indonesian equatorial sun-path slots from 07.00 to 17.00 WIB."""
    slots_raw = [
        (7, 86.0, 18.0, "TIMUR", "Sinar pagi sehat masuk dari sisi timur; ideal untuk bukaan kamar & dapur."),
        (9, 82.0, 46.0, "TIMUR", "Cahaya alami optimal tanpa beban panas berlebih."),
        (12, 5.0, 84.0, "ATAP", "Matahari tepat di atas atap; plafon >= 3,0 m & insulasi atap menahan panas."),
        (14, 278.0, 62.0, "BARAT", "Radiasi mulai mengarah ke barat; kurangi kaca polos lebar tanpa kanopi."),
        (16, 274.0, 32.0, "BARAT", "Panas sore puncak dari barat; teritisan/kisi kayu penting meredam silau."),
        (17, 272.0, 14.0, "BARAT", "Cahaya sore rendah; taman depan/belakang menjaga sirkulasi udara sejuk."),
    ]
    result: list[SunPathSlot] = []
    for hr, az, el, hot_side, note in slots_raw:
        extra = ""
        if hot_side == facing and hr >= 14:
            extra = f" (Fasad depan hadap {facing} terkena panas sore langsung — disarankan kanopi/secondary skin)."
        result.append(
            SunPathSlot(
                hour_wib=hr,
                sun_azimuth_deg=az,
                sun_elevation_deg=el,
                hot_facade_side=hot_side,
                comfort_note=note + extra,
            )
        )
    return result


def audit_floorplan(geometry: FloorplanGeometry) -> TropicalAuditResult:
    """Evaluate Tropical Healthy Score (0–100) and Pre-PBG / SNI Compliance deterministically."""
    lot = geometry.lot
    floor1 = geometry.floors[0]
    lot_area = lot.width_m * lot.depth_m
    built_area = sum(r.w * r.h for r in floor1.rooms if r.is_enclosed)
    open_area = max(0.0, lot_area - built_area)

    kdb_pct = round((built_area / lot_area) * 100.0, 1) if lot_area > 0 else 0.0
    open_space_pct = round((open_area / lot_area) * 100.0, 1) if lot_area > 0 else 0.0
    circ_pct = geometry.invariants_verified.circulation_ratio_pct

    septic = floor1.mep.septictank
    well = floor1.mep.clean_water_well
    septic_dist = round(math.hypot(septic.x - well.x, septic.y - well.y), 2)

    facing_deg = _FACING_DEG.get(lot.facing, 270.0)
    qibla_rel = round((lot.qibla_angle_deg - facing_deg) % 360.0, 1)

    sondir_required = lot.soil_type in ("TANAH_URUGAN", "LAHAN_MIRING")

    checks: list[AuditCheckItem] = []
    score = 100

    # 1. KDB & RTH Tropis
    if kdb_pct <= 60.0:
        checks.append(AuditCheckItem(code="KDB_LIMIT", label="Koefisien Dasar Bangunan (KDB)", status="HIJAU", detail=f"KDB {kdb_pct}% (<= 60% standar umum perumahan) dengan ruang terbuka {open_space_pct}%."))
    elif kdb_pct <= 70.0:
        score -= 10
        checks.append(AuditCheckItem(code="KDB_LIMIT", label="Koefisien Dasar Bangunan (KDB)", status="KUNING", detail=f"KDB {kdb_pct}% cukup padat; pastikan KDB maksimal RDTR kecamatan setempat."))
    else:
        score -= 22
        checks.append(AuditCheckItem(code="KDB_LIMIT", label="Koefisien Dasar Bangunan (KDB)", status="MERAH", detail=f"KDB {kdb_pct}% melebihi 70%; perlu penambahan taman terbuka/inner court."))

    # 2. Ventilasi Silang & Plafon Tropis
    has_front_open = any(not r.is_enclosed and r.y < 1.0 for r in floor1.rooms)
    has_rear_open = any(not r.is_enclosed and (r.y + r.h) > (lot.depth_m - 1.0) for r in floor1.rooms)
    if has_front_open and has_rear_open and floor1.ceiling_height_m >= 3.0:
        checks.append(AuditCheckItem(code="TROPICAL_VENT", label="Ventilasi Silang & Plafon Tropis", status="HIJAU", detail=f"Bukaan depan-belakang aktif dengan plafon {floor1.ceiling_height_m:.1f} m (>= 3,0 m)."))
    else:
        score -= 12
        checks.append(AuditCheckItem(code="TROPICAL_VENT", label="Ventilasi Silang & Plafon Tropis", status="KUNING", detail="Disarankan menambah ventilasi atas (bovenlicht) atau menaikkan plafon >= 3,0 m."))

    # 3. Jarak Sanitasi SNI (Septictank - Sumur Bersih >= 10 m)
    if septic_dist >= 10.0:
        checks.append(AuditCheckItem(code="SNI_SANITATION", label="Jarak Sanitasi SNI (Septictank–Sumur)", status="HIJAU", detail=f"Jarak {septic_dist:.2f} m memenuhi standar SNI >= 10 m."))
    elif septic_dist >= 7.5:
        score -= 8
        checks.append(AuditCheckItem(code="SNI_SANITATION", label="Jarak Sanitasi SNI (Septictank–Sumur)", status="KUNING", detail=f"Jarak {septic_dist:.2f} m (< 10 m karena kavling pendek); wajib bio-septictank kedap &/atau air PDAM."))
    else:
        score -= 15
        checks.append(AuditCheckItem(code="SNI_SANITATION", label="Jarak Sanitasi SNI (Septictank–Sumur)", status="MERAH", detail=f"Jarak {septic_dist:.2f} m terlalu dekat; wajib memakai saluran PDAM & bio-septictank pabrikan."))

    # 4. Struktur Gempa SNI 1726 & Wet-Zone Stacking
    max_span = geometry.invariants_verified.max_column_span_m
    if max_span <= 4.0 and geometry.invariants_verified.wet_zone_stacked:
        checks.append(AuditCheckItem(code="SNI_STRUCTURE", label="Grid Kolom Gempa SNI 1726 & 1 Shaft MEP", status="HIJAU", detail=f"Bentang kolom maks {max_span:.2f} m (<= 4,0 m) dengan 1 shaft pipa vertikal."))
    else:
        score -= 14
        checks.append(AuditCheckItem(code="SNI_STRUCTURE", label="Grid Kolom Gempa SNI 1726 & 1 Shaft MEP", status="KUNING", detail=f"Bentang kolom {max_span:.2f} m memerlukan verifikasi balok bertulang arsitek/sipil."))

    # 5. Kondisi Tanah & Kewajiban Uji Sondir
    if not sondir_required:
        checks.append(AuditCheckItem(code="SOIL_SONDIR", label="Kondisi Tanah & Pondasi", status="HIJAU", detail="Tanah datar keras — pondasi batu kali / footplate standar dapat digunakan."))
    else:
        score -= 10
        status_soil = "MERAH" if lot.soil_type == "LAHAN_MIRING" else "KUNING"
        checks.append(
            AuditCheckItem(
                code="SOIL_SONDIR",
                label="Kondisi Tanah & Uji Sondir",
                status=status_soil,
                detail=f"Kondisi {lot.soil_type}: WAJIB uji daya dukung tanah (Sondir) & perhitungan talud/urug sebelum konstruksi.",
            )
        )

    # 6. Efisiensi Sirkulasi & Gradien Privasi
    if circ_pct <= 15.0 and geometry.invariants_verified.privacy_sightline_safe:
        checks.append(AuditCheckItem(code="PRIVACY_CIRC", label="Privasi & Efisiensi Lorong", status="HIJAU", detail=f"Rasio sirkulasi {circ_pct:.1f}% (<= 15%) dengan proteksi anti-direct-sightline."))
    else:
        score -= 8
        checks.append(AuditCheckItem(code="PRIVACY_CIRC", label="Privasi & Efisiensi Lorong", status="KUNING", detail=f"Rasio sirkulasi {circ_pct:.1f}%; pertimbangkan partisi kisi kayu di area tamu."))

    # Overall Pre-PBG Status
    statuses = {c.status for c in checks}
    if "MERAH" in statuses:
        pre_pbg = "MERAH"
    elif "KUNING" in statuses:
        pre_pbg = "KUNING"
    else:
        pre_pbg = "HIJAU"

    return TropicalAuditResult(
        healthy_score=max(40, min(100, score)),
        pre_pbg_status=pre_pbg,  # type: ignore[arg-type]
        kdb_pct=kdb_pct,
        open_space_pct=open_space_pct,
        circulation_ratio_pct=circ_pct,
        septic_to_well_distance_m=septic_dist,
        qibla_angle_deg=lot.qibla_angle_deg,
        qibla_relative_to_front_deg=qibla_rel,
        sondir_required=sondir_required,
        checks=checks,
        sun_path=_build_sun_path(lot.facing),
        architect_disclaimer=(
            "Hasil ini merupakan pra-desain & simulasi kelayakan awal (Pre-PBG). Untuk pengurusan PBG/SIMBG resmi "
            "dan perhitungan struktur detail, teruskan paket BoQ ke arsitek berlisensi (STRA) melalui Gerbang Persetujuan #2."
        ),
    )
