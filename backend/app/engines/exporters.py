"""2-Mode PDF Dossier (Pemilik Rumah & Lembar Lapangan Tukang) + Anti-Formula-Injection Excel BoQ."""

from __future__ import annotations

import io
from typing import Any, Literal
from xml.sax.saxutils import escape as xml_escape

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.security import sanitize_excel_cell
from app.core.utils import format_idr
from app.schemas.geometry import FloorplanGeometry
from app.schemas.rab import RabCalculationResult, TropicalAuditResult


def generate_pdf_dossier(
    *,
    project_title: str,
    geometry: FloorplanGeometry,
    audit: TropicalAuditResult,
    rab: RabCalculationResult,
    mode: Literal["owner", "builder"] = "owner",
    advisory: dict[str, Any] | None = None,
) -> bytes:
    """Generate a clean 2-Mode PDF report (owner summary OR field builder spec sheet)."""
    buf = io.BytesIO()
    safe_title = xml_escape(project_title)
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"GitArch - {project_title}",
    )

    styles = getSampleStyleSheet()
    navy = colors.HexColor("#13173A")
    indigo = colors.HexColor("#4F46E5")
    tint = colors.HexColor("#EEF2FF")
    slate = colors.HexColor("#475569")

    title_style = ParagraphStyle("GTitle", parent=styles["Heading1"], fontSize=15, textColor=navy, spaceAfter=4)
    sub_style = ParagraphStyle("GSub", parent=styles["Normal"], fontSize=9, textColor=slate, spaceAfter=10)
    h2_style = ParagraphStyle("GH2", parent=styles["Heading2"], fontSize=11, textColor=navy, spaceBefore=10, spaceAfter=5)
    body_style = ParagraphStyle("GBody", parent=styles["Normal"], fontSize=8.8, leading=12.5)

    mode_label = (
        "Mode Pemilik Rumah (Ringkasan Desain, Skor Tropis & Anggaran)"
        if mode == "owner"
        else "Mode Lembar Lapangan Tukang (Dimensi Ruang, Grid Kolom SNI & Titik MEP)"
    )

    story = [
        Paragraph(f"GitArch — {safe_title}", title_style),
        Paragraph(
            f"{xml_escape(mode_label)} | {xml_escape(geometry.option_label)} | Wilayah: {xml_escape(rab.region_name)}",
            sub_style,
        ),
        Paragraph(xml_escape(geometry.summary_id), body_style),
        Spacer(1, 6),
    ]

    # Key metrics summary table
    lot = geometry.lot
    summary_rows = [
        ["Kavling & Hadap", f"{lot.width_m:.1f} x {lot.depth_m:.1f} m ({lot.width_m * lot.depth_m:.1f} m²) · Hadap {lot.facing}", "Skor Tropis / Pre-PBG", f"{audit.healthy_score}/100 ({audit.pre_pbg_status})"],
        ["KDB / Ruang Terbuka", f"KDB {audit.kdb_pct}% · Terbuka {audit.open_space_pct}%", "Arah Kiblat", f"{audit.qibla_angle_deg}° BL (Relatif {audit.qibla_relative_to_front_deg}°)"],
        ["RAB Bangunan Tahap 1", format_idr(rab.total_stage1_idr), "Rentang Aman (-10%/+15%)", f"{format_idr(rab.confidence_band.low_idr)} – {format_idr(rab.confidence_band.high_idr)}"],
        ["Estimasi Tahap 2 (Lt.2)", format_idr(rab.total_stage2_idr), "Ref. Tanah Kawasan (Terpisah)", f"{format_idr(rab.land_estimate.land_price_per_m2_idr)}/m²"],
    ]
    t_sum = Table(summary_rows, colWidths=[38 * mm, 52 * mm, 44 * mm, 44 * mm])
    t_sum.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), tint),
                ("BACKGROUND", (2, 0), (2, -1), tint),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(t_sum)

    # Room schedule table
    story.append(Paragraph("Daftar Ruang & Dimensi Presisi (Lantai 1)", h2_style))
    room_rows = [["ID", "Nama Ruang", "Zona", "Koordinat (x,y)", "Ukuran (m)", "Luas (m²)"]]
    for r in geometry.floors[0].rooms:
        room_rows.append([r.id, r.name, r.zone, f"({r.x:.2f}, {r.y:.2f})", f"{r.w:.2f} × {r.h:.2f}", f"{r.w * r.h:.2f}"])
    t_rooms = Table(room_rows, colWidths=[14 * mm, 56 * mm, 26 * mm, 30 * mm, 28 * mm, 24 * mm])
    t_rooms.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), navy),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7.8),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(t_rooms)

    if len(geometry.floors) >= 2:
        story.append(Paragraph("Daftar Ruang & Dimensi Presisi (Lantai 2)", h2_style))
        f2_rows = [["ID", "Nama Ruang", "Zona", "Koordinat (x,y)", "Ukuran (m)", "Luas (m²)"]]
        for r in geometry.floors[1].rooms:
            f2_rows.append([r.id, r.name, r.zone, f"({r.x:.2f}, {r.y:.2f})", f"{r.w:.2f} × {r.h:.2f}", f"{r.w * r.h:.2f}"])
        t_rooms_f2 = Table(f2_rows, colWidths=[14 * mm, 56 * mm, 26 * mm, 30 * mm, 28 * mm, 24 * mm])
        t_rooms_f2.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), indigo),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.8),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(t_rooms_f2)

    if mode == "builder":
        f1 = geometry.floors[0]
        story.append(Paragraph("Catatan Teknis Lapangan (Kolom SNI 1726 & Titik MEP)", h2_style))
        mep = f1.mep
        tech_lines = [
            f"• Jumlah Lantai Terencana: {len(geometry.floors)} lantai (maksimal 2 lantai hunian).",
            f"• Jumlah Titik Kolom Struktur SNI: {len(f1.columns)} titik (bentang maks {geometry.invariants_verified.max_column_span_m:.2f} m).",
            f"• Shaft Pipa Air Kotor/Bersih (Wet-Zone): koordinat ({mep.pipe_shaft.x:.2f}, {mep.pipe_shaft.y:.2f}) m.",
            f"• Septictank: ({mep.septictank.x:.2f}, {mep.septictank.y:.2f}) m | Sumur Bersih: ({mep.clean_water_well.x:.2f}, {mep.clean_water_well.y:.2f}) m (jarak {audit.septic_to_well_distance_m:.2f} m).",
            f"• Arah Talang Atap (Bebas Rembes Tetangga): {', '.join(mep.roof_drain_directions)}.",
            f"• Instalasi Listrik: {mep.electrical_points.lamps} lampu, {mep.electrical_points.sockets} stopkontak, {mep.electrical_points.ac_points} titik AC, MCB {mep.electrical_points.mcb_va} VA.",
        ]
        if geometry.stairs:
            st = geometry.stairs[0]
            tech_lines.insert(
                2,
                f"• Bukaan Void Tangga Lantai 2: koordinat ({st.x:.2f}, {st.z:.2f}) m · ukuran {st.width:.2f} × {st.depth:.2f} m (sejajar vertikal Lt. 1–2).",
            )
        for line in tech_lines:
            story.append(Paragraph(xml_escape(line), body_style))
    else:
        story.append(Paragraph("Ringkasan RAB Konstruksi (AHSP Permen PUPR No. 8/2023)", h2_style))
        rab_rows = [["Kode", "Pekerjaan", "Vol", "Sat", "Harga Satuan", "Subtotal"]]
        for it in rab.items[:14]:
            rab_rows.append([it.item_code[:16], it.name[:44], f"{it.volume:.1f}", it.unit, format_idr(it.unit_price_idr), format_idr(it.subtotal_idr)])
        t_rab = Table(rab_rows, colWidths=[28 * mm, 64 * mm, 14 * mm, 12 * mm, 28 * mm, 32 * mm])
        t_rab.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), indigo),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.4),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                    ("PADDING", (0, 0), (-1, -1), 3.5),
                ]
            )
        )
        story.append(t_rab)

    if isinstance(advisory, dict) and advisory.get("executive_summary"):
        story.append(Paragraph("Rekomendasi Panel Konsultan Arsitek & Strategi Material", h2_style))
        adv_lines = [
            f"• Ringkasan Konsultan: {advisory.get('executive_summary', '')}",
            f"• Strategi Iklim Tropis: {advisory.get('tropical_strategy', '')}",
            f"• Rekomendasi Fasad: {advisory.get('facade_recommendation', '')}",
            f"• Strategi Anggaran & VE: {advisory.get('budget_strategy', '')} {advisory.get('ve_priority_tip', '')}".strip(),
            f"• Audit Struktur, MEP & Pre-PBG: {advisory.get('buildability_review', '')}",
        ]
        for line in adv_lines:
            if line.split(":", 1)[-1].strip():
                story.append(Paragraph(xml_escape(line), body_style))

    story.append(Spacer(1, 8))
    story.append(Paragraph(f"<i>Catatan: {xml_escape(audit.architect_disclaimer)}</i>", sub_style))
    doc.build(story)
    return buf.getvalue()


def generate_excel_boq(
    *,
    project_title: str,
    geometry: FloorplanGeometry,
    audit: TropicalAuditResult,
    rab: RabCalculationResult,
) -> bytes:
    """Generate a 3-sheet Excel BoQ (.xlsx) with strict Anti-Excel Formula Injection sanitization."""
    wb = Workbook()

    header_fill = PatternFill(start_color="13173A", end_color="13173A", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF", size=10)
    bold_font = Font(bold=True, size=10)

    # Sheet 1: Ringkasan_Proyek
    ws1 = wb.active
    ws1.title = "Ringkasan_Proyek"
    summary_data = [
        ("Parameter", "Nilai"),
        ("Judul Proyek", project_title),
        ("Opsi Terpilih", geometry.option_label),
        ("Wilayah Acuan", f"{rab.region_name} ({rab.region_code})"),
        ("Ukuran Kavling", f"{geometry.lot.width_m} x {geometry.lot.depth_m} m ({geometry.lot.width_m * geometry.lot.depth_m:.1f} m²)"),
        ("Hadap & Kondisi Tanah", f"{geometry.lot.facing} / {geometry.lot.soil_type}"),
        ("Skor Tropis & Pre-PBG", f"{audit.healthy_score}/100 ({audit.pre_pbg_status})"),
        ("Total RAB Bangunan Tahap 1 (Rp)", rab.total_stage1_idr),
        ("Total RAB Bangunan Tahap 2 (Rp)", rab.total_stage2_idr),
        ("Rentang Aman Bawah -10% (Rp)", rab.confidence_band.low_idr),
        ("Rentang Aman Atas +15% (Rp)", rab.confidence_band.high_idr),
        ("Ref. Harga Tanah Kawasan (Rp/m²)", rab.land_estimate.land_price_per_m2_idr),
        ("Estimasi Nilai Tanah Terpisah (Rp)", rab.land_estimate.estimated_land_total_idr),
        ("Sumber Referensi", rab.source_note),
    ]
    for r_idx, (k, v) in enumerate(summary_data, start=1):
        c1 = ws1.cell(row=r_idx, column=1, value=sanitize_excel_cell(k))
        c2 = ws1.cell(row=r_idx, column=2, value=sanitize_excel_cell(v))
        if r_idx == 1:
            c1.fill = c2.fill = header_fill
            c1.font = c2.font = header_font
        else:
            c1.font = bold_font
    ws1.column_dimensions["A"].width = 36
    ws1.column_dimensions["B"].width = 62

    # Sheet 2: RAB_BoQ_AHSP
    ws2 = wb.create_sheet("RAB_BoQ_AHSP")
    headers = ["Tahap", "Kode Item", "Kategori", "Uraian Pekerjaan", "Volume", "Satuan", "Koef. AHSP", "Harga Satuan (Rp)", "Subtotal (Rp)", "Harga Lokal?"]
    for col_i, h_text in enumerate(headers, start=1):
        cell = ws2.cell(row=1, column=col_i, value=sanitize_excel_cell(h_text))
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    for row_i, item in enumerate(rab.items, start=2):
        vals = [
            f"Tahap {item.stage}",
            item.item_code,
            item.category,
            item.name,
            item.volume,
            item.unit,
            item.ahsp_coefficient,
            item.unit_price_idr,
            item.subtotal_idr,
            "Ya" if item.is_overridden else "Ref",
        ]
        for col_i, val in enumerate(vals, start=1):
            ws2.cell(row=row_i, column=col_i, value=sanitize_excel_cell(val))

    total_row = len(rab.items) + 2
    ws2.cell(row=total_row, column=8, value="TOTAL TAHAP 1").font = bold_font
    ws2.cell(row=total_row, column=9, value=rab.total_stage1_idr).font = bold_font
    ws2.cell(row=total_row + 1, column=8, value="TOTAL TAHAP 2").font = bold_font
    ws2.cell(row=total_row + 1, column=9, value=rab.total_stage2_idr).font = bold_font

    for col_letter, width in [("A", 10), ("B", 24), ("C", 20), ("D", 48), ("E", 10), ("F", 9), ("G", 11), ("H", 18), ("I", 20), ("J", 12)]:
        ws2.column_dimensions[col_letter].width = width

    # Sheet 3: Audit_PrePBG_dan_Ruang
    ws3 = wb.create_sheet("Audit_PrePBG_dan_Ruang")
    ws3_headers = ["Kode Cek", "Kriteria Audit", "Status", "Keterangan"]
    for col_i, h_text in enumerate(ws3_headers, start=1):
        cell = ws3.cell(row=1, column=col_i, value=sanitize_excel_cell(h_text))
        cell.fill = header_fill
        cell.font = header_font
    for row_i, chk in enumerate(audit.checks, start=2):
        for col_i, val in enumerate([chk.code, chk.label, chk.status, chk.detail], start=1):
            ws3.cell(row=row_i, column=col_i, value=sanitize_excel_cell(val))
    for col_letter, width in [("A", 18), ("B", 34), ("C", 12), ("D", 68)]:
        ws3.column_dimensions[col_letter].width = width

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()
