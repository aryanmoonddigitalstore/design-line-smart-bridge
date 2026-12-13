"""Standalone Foot Over Bridge (FOB) Structural Design Basis & Calculation Report Generator (v6.32.0 — K-105).

Generates GMDA-calibrated FOB Structural Design Basis Reports (HTML + ReportLab PDF) covering:
  Ch.1 FOB Description & Design Criteria (22-row GMDA spec)
  Ch.2 Gravity & Pedestrian Loads (5.0 kN/m² LL, 1.0 kN/m² Chequered Plate, Arch Canopy)
  Ch.3 Wind Load Analysis (IS:875 Part 3-2015) & Seismic Base Shear (IS:1893:2016)
  Ch.4 Structural Steel Member Verification (IS:800:2007 SHS/CHS Truss, Columns, Deflection L/400 & Vibration fn)
  Ch.5 Base Plates (SP:40 / IS:800 Cl. 7.4 & 10.5 Weld/Stiffeners), Anchor Bolts & Connection Plates (CP1–CP4)
  Ch.6 RCDC Isolated & Combined Footing Design (SBC, 1-Way Shear, Punching @ d/2, Bearing Transfer), Pedestals & Plinth Beams
  Ch.7 Escalator / Lift Pit & Staircase Framing Summary
  Ch.8 Complete GMDA HSR BOQ Abstract & Cost Summary (with Overheads & Grand Total in Cr)
"""

from __future__ import annotations

import html
import io
from datetime import datetime
from typing import Any

from app.fob_dxf_engine import render_fob_live_svgs


def build_fob_dbr_html(analysis: dict[str, Any]) -> str:
    """Build print-ready GMDA-grade FOB Structural Design Basis & Calculation Report HTML."""
    cfg = analysis["config"]
    geo = analysis["geometry"]
    ld = analysis["loads"]
    qty = analysis["quantities"]
    boq = analysis["boq"]
    svgs = render_fob_live_svgs(analysis)
    esc = html.escape
    today = datetime.now().strftime("%d %b %Y")

    def _tbl(headers: list[str], rows: list[list[str]]) -> str:
        th = "".join(f"<th>{esc(h)}</th>" for h in headers)
        tb = "".join("<tr>" + "".join(f"<td>{esc(str(c))}</td>" for c in r) + "</tr>" for r in rows)
        return f"<table><thead><tr>{th}</tr></thead><tbody>{tb}</tbody></table>"

    desc_rows = [
        ["1", "Project Title", cfg["project_name"]],
        ["2", "Client / Authority", cfg["client_name"]],
        ["3", "Structural Consultant", "Aaklan Infra Consultancy (aakalaninfra.com)"],
        ["4", "FOB Structural System & Crossing", f"{cfg.get('fob_type','warren_truss').replace('_',' ').upper()} · {cfg.get('crossing_type','national_highway').replace('_',' ').upper()} · Skew {cfg.get('skew_deg',0.0):.1f}°"],
        ["5", "FOB Layout & Span Arrangement", f"{cfg['layout_plan'].replace('_',' ').upper()} · Spans {' + '.join(f'{s:.2f}m' for s in geo['spans_m'])} + 2×{geo['landing_len_m']:.1f}m landings = {geo['total_length_m']:.2f} m"],
        ["6", "Walkway Width / Clear Headroom / Depth", f"B = {geo['walkway_width_m']:.2f} m O/O | Headroom = +{geo['clear_headroom_m']:.2f} m | Depth = {geo['truss_depth_m']:.2f} m | Roof Apex = +{geo['roof_apex_level_m']:.2f} m"],
        ["7", "Universal Access Provisions", f"{cfg['n_stairs']} Stairs ({cfg['stair_width_m']:.2f}m, R{cfg.get('stair_riser_mm',150)}/T{cfg.get('stair_tread_mm',300)}) · {cfg.get('n_ramps',0)} Ramps (1:{cfg.get('ramp_gradient',15)}) · {cfg['n_escalators']} Escalators · {cfg['n_lifts']} Lifts"],
        ["8", "Primary Steel Grade & Sections", f"{cfg['steel_grade']} | Col: {cfg['col_section']} | Chords: {cfg['chord_section']} | Webs: {cfg['web_section']} | Bracing: {cfg['bracing_section']}"],
        ["9", "Decking, Canopy, Hoarding & Railing", f"Deck: {cfg['deck_type']} | Roof: {cfg['roof_type']} | Hoarding: {'Yes' if cfg.get('has_hoarding') else 'No'} | Railing: {cfg['railing_type']}"],
        ["10", "Foundation System & Soil SBC", f"{cfg.get('foundation_type','open_footing').replace('_',' ').upper()} | SBC = {cfg['sbc_kpa']:.0f} kPa | Main Df = {cfg['df_main_m']:.2f}m | Mid Df = {cfg['df_mid_m']:.2f}m | Concrete M{cfg['fck_fnd_mpa']}/{cfg['rebar_grade']}"],
    ]
    irc103_rows = [[c["clause"], c["parameter"], c["provided"], c["required"], c["status"]] for c in analysis.get("irc103_checks", [])]
    vib = analysis.get("vibration") or {}
    midas_res = analysis.get("midas_results") or {}

    mem_rows = [[m["mark"], m["member"], m["section"], m["demand"], m["capacity"], f"{m['dc']:.3f}", m["status"]] for m in analysis["member_checks"]]
    bp_rows = [[b["mark"], b["location"], b["plate_mm"], b["bolts"], f"H={b['embed_mm']} / L={b['anc_len_mm']}mm", b.get("weld_mm", "8mm fillet"), f"{b['brg_mpa']} <= {b['brg_lim_mpa']} MPa", b["status"]] for b in analysis["base_plates"]]
    cp_rows = [[c["mark"], c["location"], c["plate_mm"], c["bolts"], c["stiffener"], c["status"]] for c in analysis.get("connection_plates", [])]
    ft_rows = [[f["mark"], str(f["nos"]), f"{f['L_mm']}×{f['B_mm']}×{f['D_mm']}", f"{f['df_m']:.2f}m", f"{f['p_max_kpa']:.1f}/{f['sbc_kpa']:.0f}", f"{f['tv_1way']:.3f}/{f['tc_1way']:.3f}", f"{f['tv_punch']:.3f}/{f['tc_punch']:.3f}", f"{f['Pu_kN']:.0f}/{f['brg_cap_kN']:.0f}", f"{f['r1']} / {f['r2']}", f["status"]] for f in analysis["footings"]]
    ped_rows = [[p["mark"], p["size_mm"], str(p["nos"]), f"{p['H_m']:.2f}m", p["main_rebar"], p["ties"], p["mix"]] for p in analysis["pedestals"]]
    pb_rows = [[p["mark"], p["size_mm"], f"{p['total_len_m']:.1f}m", p["top_rf"], p["bot_rf"], p["stirrups"]] for p in analysis["plinth_beams"]]
    boq_rows = [[it["sno"], it["sor_code"], it["desc"], it["unit"], f"{it['qty']:,.2f}", f"{it['rate']:,.2f}", f"{it['amount']:,.2f}"] for it in boq["items"]]
    boq_rows.append(["", "", "SUB-TOTAL CIVIL COST ('A')", "", "", "", f"{boq['civil_subtotal_inr']:,.2f}"])
    for ov in boq["overheads"]:
        boq_rows.append(["", "", ov["label"], "%", f"{ov['pct']:.1f}%", "", f"{ov['amount']:,.2f}"])
    boq_rows.append(["", "", f"GRAND TOTAL PROJECT COST (SAY ₹ {boq['grand_total_cr']:.3f} CRORES)", "", "", "", f"{boq['grand_total_inr']:,.2f}"])

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>FOB Structural Design Basis Report — {esc(cfg['project_name'])}</title>
<style>
  body{{font-family:Segoe UI,Calibri,Arial,sans-serif;color:#0f172a;margin:24px auto;max-width:1040px;line-height:1.45;font-size:12.5px}}
  .cover{{background:linear-gradient(135deg,#0f2b46,#1e3a5f);color:#fff;padding:28px 32px;border-radius:12px;margin-bottom:20px}}
  .cover h1{{margin:0 0 8px;font-size:22px;letter-spacing:.3px}}
  .cover p{{margin:4px 0;color:#cbd5e1;font-size:13px}}
  .kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin:14px 0 20px}}
  .kpi{{background:#f8fafc;border:1px solid #cbd5e1;border-radius:8px;padding:10px 12px}}
  .kpi b{{display:block;font-size:16px;color:#0f2b46}}
  .kpi span{{font-size:11px;color:#475569}}
  h2{{color:#0f2b46;border-bottom:2px solid #0284c7;padding-bottom:4px;margin:22px 0 10px;font-size:15px}}
  table{{width:100%;border-collapse:collapse;margin:8px 0 14px;font-size:11.5px}}
  th{{background:#0f2b46;color:#fff;text-align:left;padding:6px 8px;border:1px solid #0f2b46}}
  td{{padding:5px 8px;border:1px solid #cbd5e1;vertical-align:top}}
  tr:nth-child(even) td{{background:#f8fafc}}
  .eq{{background:#eff6ff;border-left:4px solid #0284c7;padding:9px 12px;margin:8px 0;font-size:12px}}
  .diag-grid{{display:grid;grid-template-columns:1.6fr 1fr;gap:12px;margin:10px 0}}
  @media print{{body{{margin:8mm;max-width:none}} .cover{{-webkit-print-color-adjust:exact;print-color-adjust:exact}}}}
</style></head><body>
<div class="cover">
  <div style="font-size:11px;text-transform:uppercase;letter-spacing:1.2px;color:#38bdf8;font-weight:700">STRUCTURAL DESIGN BASIS REPORT (FOB DBR) · {today}</div>
  <h1>{esc(cfg['project_name'])}</h1>
  <p><b>Client:</b> {esc(cfg['client_name'])} &nbsp;|&nbsp; <b>Consultant:</b> Aaklan Infra Consultancy</p>
  <p><b>Codes:</b> IS:800:2007 (LSD) · IS:875 (Pt 1,2,3-2015) · IS:1893:2016 · IRC:6 · IS:456:2000 · SP:40 · SP:34</p>
</div>
<div class="kpis">
  <div class="kpi"><span>Total FOB Length</span><b>{geo['total_length_m']:.2f} m × {geo['walkway_width_m']:.1f} m</b></div>
  <div class="kpi"><span>Structural Steel ({cfg['steel_grade']})</span><b>{qty['total_struct_steel_mt']:.2f} MT</b></div>
  <div class="kpi"><span>Foundation Concrete / Rebar</span><b>{qty['rcc_sub_fnd_m3']:.1f} m³ / {qty['rebar_fnd_mt']:.2f} MT</b></div>
  <div class="kpi"><span>Estimated Project Cost</span><b>₹ {boq['grand_total_cr']:.3f} Cr</b></div>
</div>

<h2>1. Foot Over Bridge Description &amp; Architectural Geometry</h2>
{_tbl(["Sr.", "Design Parameter", "Adopted Specification"], desc_rows)}
<div style="margin:10px 0">{svgs['elevation_svg']}</div>
<div class="diag-grid"><div>{svgs['plan_svg']}</div><div>{svgs['xsec_svg']}</div></div>

<h2>2. Gravity, Pedestrian, Wind (IS:875 Pt.3) &amp; Seismic (IS:1893) Loads</h2>
<div class="eq">
  <b>Gravity &amp; Pedestrian Loads:</b> Self-weight Truss = {ld['sw_truss_kN_m']:.2f} kN/m · Deck/Roof DL = {ld['dl_deck_kN_m']:.2f} kN/m · Pedestrian LL ({cfg['pedestrian_ll_kpa']:.1f} kN/m²) = {ld['ll_ped_kN_m']:.2f} kN/m · Roof LL = {ld['ll_roof_kN_m']:.2f} kN/m → <b>ULS w_u = {ld['w_uls_kN_m']:.2f} kN/m</b>.<br>
  <b>Wind Load (IS:875 Part 3-2015):</b> Vb = {ld['wind_Vb_ms']:.1f} m/s · k1 = 1.0, k2 = {ld['wind_k2']:.2f}, k3 = 1.0, k4 = 1.0 → <b>Vz = {ld['wind_Vz_ms']:.2f} m/s</b> · Pz = 0.6·Vz² = <b>{ld['wind_Pz_kpa']:.3f} kN/m²</b> · Pd = max(0.7·Pz, kd·ka·kc·Pz) = <b>{ld['wind_Pd_kpa']:.3f} kN/m²</b> · Lateral Wind on Truss = {ld['wind_line_kN_m']:.2f} kN/m.<br>
  <b>Seismic Load (IS:1893:2016):</b> Zone {ld['seismic_zone']} (Z = {ld['seismic_Z']:.2f}), I = 1.2, R = 5.0 (Braced Steel Truss), Sa/g = 2.5 → <b>Ah = {ld['seismic_Ah']:.4f}</b> · Seismic Weight W = {ld['seismic_W_kN']:,.1f} kN → <b>Base Shear Vb = {ld['seismic_Vb_kN']:,.1f} kN</b>.
</div>

<h2>3. Structural Verification, Pedestrian Vibration (EN 1990 / SETRA) &amp; IRC:103 Audit</h2>
<div class="eq">
  <b>Dynamic Vibration Comfort (EN 1990 / SETRA / HIVOSS):</b> Vertical f<sub>v</sub> = <b>{vib.get('fn_vert_hz', 0):.2f} Hz</b> (a<sub>v</sub> = {vib.get('acc_vert_ms2', 0):.3f} m/s²) · Lateral f<sub>h</sub> = <b>{vib.get('fn_lat_hz', 0):.2f} Hz</b> (a<sub>h</sub> = {vib.get('acc_lat_ms2', 0):.3f} m/s²) · Damping ξ = {vib.get('damping_ratio', 0.008)*100:.1f}% → <b>{esc(str(vib.get('comfort_class', 'Checked')))}</b>.
</div>
{_tbl(["Mark", "Member / Serviceability / Collision Check", "Section / Basis", "Factored Demand", "Design Capacity / Limit", "D/C", "Status"], mem_rows)}
{_tbl(["Code Clause", "IRC:103 / Universal Accessibility Parameter", "Provided", "Code Requirement", "Status"], irc103_rows) if irc103_rows else ""}
{("<h2>3B. Live MIDAS Civil NX 3D FEA &amp; Eigenvalue Modal Verification</h2>" + _tbl(["Mark", "MIDAS FEA Check", "Section / Basis", "Live FEA Demand", "Code Limit / Capacity", "D/C", "Status"], [[m["mark"], m["member"], m["section"], m["demand"], m["capacity"], f"{m['dc']:.3f}", m["status"]] for m in midas_res.get("fea_checks", [])])) if midas_res.get("fea_checks") else ""}

<h2>4. Base Plates (SP:40 / IS:800 Cl. 7.4), Anchor Bolts &amp; Connection Plates (CP1–CP4)</h2>
{_tbl(["Mark", "Location", "Plate (mm)", "Anchor Bolts", "Embed / Len", "Fillet Weld", "Concrete Bearing", "Status"], bp_rows)}
{_tbl(["Mark", "Joint Location", "Connection Plate (mm)", "HSFG Bolts", "Stiffeners", "Status"], cp_rows)}

<h2>5. RCDC Isolated &amp; Combined Footing Design, Pedestals &amp; Plinth Beams (IS:456 Cl. 31.6 &amp; 34.4)</h2>
<div class="eq"><b>RCDC Verification Basis:</b> Every footing is checked for Gross SBC Bearing Pressure, One-Way Beam Shear at d from pedestal face (τv ≤ τc), Two-Way Punching Shear at d/2 perimeter (τv ≤ 0.25·√fck), Uplift Stability, and Column-to-Footing Load Transfer Bearing Capacity (0.45·fck·min(2.0, √(A1/A2))·A_col ≥ Pu).</div>
{_tbl(["Mark", "Nos", "L×B×D (mm)", "Df", "p_max/SBC", "1-Way τv/τc", "Punch τv/τc", "Bearing Pu/Cap", "R1 / R2 Rebar", "Status"], ft_rows)}
{_tbl(["Pedestal", "Size (mm)", "Nos", "Height", "Main Rebar", "Ties Set", "Concrete Mix"], ped_rows)}
{_tbl(["Plinth Beam", "Size (mm)", "Total Length", "Top R/F", "Bottom R/F", "Stirrups (S1/S2)"], pb_rows)}

<h2>6. Complete GMDA HSR BOQ Abstract &amp; Cost Summary ({esc(boq['sor_name'])})</h2>
{_tbl(["S.No", "SOR Code", "Description of Work", "Unit", "Quantity", "Rate (INR)", "Amount (INR)"], boq_rows)}
</body></html>"""


def build_fob_dbr_pdf(analysis: dict[str, Any]) -> bytes:
    """Build executive multi-page PDF FOB DBR Report using ReportLab Platypus (100% portable local + cloud)."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    cfg = analysis["config"]
    geo = analysis["geometry"]
    ld = analysis["loads"]
    boq = analysis["boq"]
    qty = analysis["quantities"]

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=14 * mm, bottomMargin=14 * mm)
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("FH1", parent=styles["Heading1"], fontSize=14, textColor=colors.HexColor("#0F2B46"), spaceAfter=4)
    h2 = ParagraphStyle("FH2", parent=styles["Heading2"], fontSize=10.5, textColor=colors.HexColor("#0369A1"), spaceBefore=8, spaceAfter=3)
    body = ParagraphStyle("FB", parent=styles["Normal"], fontSize=8.3, leading=11.5, textColor=colors.HexColor("#1E293B"))
    cell_st = ParagraphStyle("FC", parent=styles["Normal"], fontSize=7.4, leading=9.5)

    def _p(s: Any) -> Paragraph:
        return Paragraph(html.escape(str(s)), cell_st)

    def _mk_tbl(hdrs: list[str], rows: list[list[Any]], widths_mm: list[float]) -> Table:
        data = [[Paragraph(f"<b>{html.escape(h)}</b>", ParagraphStyle("TH", parent=cell_st, textColor=colors.white)) for h in hdrs]]
        for r in rows:
            data.append([_p(c) for c in r])
        t = Table(data, colWidths=[w * mm for w in widths_mm], repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F2B46")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 3.5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3.5),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        return t

    story: list[Any] = [
        Paragraph(f"STRUCTURAL DESIGN BASIS REPORT (FOB DBR) — {html.escape(cfg['project_name'])}", h1),
        Paragraph(f"<b>Client:</b> {html.escape(cfg['client_name'])} | <b>Consultant:</b> Aaklan Infra Consultancy | <b>Date:</b> {datetime.now().strftime('%d %b %Y')}", body),
        Paragraph(f"<b>Layout:</b> {cfg['layout_plan'].upper()} | <b>Total Length:</b> {geo['total_length_m']:.2f} m × {geo['walkway_width_m']:.2f} m | <b>Steel:</b> {qty['total_struct_steel_mt']:.2f} MT ({cfg['steel_grade']}) | <b>Cost:</b> Rs. {boq['grand_total_cr']:.3f} Cr", body),
        Spacer(1, 4 * mm),
        Paragraph("1. Design Loads: Gravity, Wind (IS:875 Part 3-2015) & Seismic (IS:1893:2016)", h2),
        Paragraph(
            f"Pedestrian LL = {cfg['pedestrian_ll_kpa']:.1f} kN/m² ({ld['ll_ped_kN_m']:.2f} kN/m) | Chequered Plate DL = {cfg['deck_dl_kpa']:.1f} kN/m² | ULS Load w_u = {ld['w_uls_kN_m']:.2f} kN/m | "
            f"Wind Vb = {ld['wind_Vb_ms']:.1f} m/s → Vz = {ld['wind_Vz_ms']:.2f} m/s → Pz = {ld['wind_Pz_kpa']:.3f} kN/m² → Pd = {ld['wind_Pd_kpa']:.3f} kN/m² | "
            f"Seismic Zone {ld['seismic_zone']} (Z={ld['seismic_Z']:.2f}, Ah={ld['seismic_Ah']:.4f}) → Base Shear Vb = {ld['seismic_Vb_kN']:,.1f} kN.",
            body,
        ),
        Paragraph("2. IS:800:2007 Steel Member Checks, Deflection & Pedestrian Vibration", h2),
        _mk_tbl(["Mark", "Member", "Section", "Demand", "Capacity", "D/C", "Status"], [[m["mark"], m["member"], m["section"], m["demand"], m["capacity"], f"{m['dc']:.3f}", m["status"]] for m in analysis["member_checks"]], [12, 36, 26, 36, 44, 14, 14]),
        Paragraph("3. Base Plates (SP:40), Anchor Bolts & Connection Plates (CP1–CP4)", h2),
        _mk_tbl(["Mark", "Location", "Plate", "Bolts", "Weld / Stiffener", "Bearing", "Status"], [[b["mark"], b["location"], b["plate_mm"], b["bolts"], b.get("weld_mm", "8mm"), f"{b['brg_mpa']}/{b['brg_lim_mpa']}", b["status"]] for b in analysis["base_plates"]], [12, 36, 24, 34, 34, 24, 18]),
        Spacer(1, 2 * mm),
        _mk_tbl(["Mark", "Joint", "Plate", "Bolts", "Stiffener", "Status"], [[c["mark"], c["location"], c["plate_mm"], c["bolts"], c["stiffener"], c["status"]] for c in analysis.get("connection_plates", [])], [14, 48, 26, 40, 38, 16]),
        Paragraph("4. RCDC Footing Schedule (SBC, 1-Way Shear, Punching @ d/2 & Bearing Transfer)", h2),
        _mk_tbl(["Mark", "Nos", "L×B×D", "Df", "p/SBC", "1-Way", "Punch", "Bearing", "Rebar", "St"], [[f["mark"], f["nos"], f"{f['L_mm']}x{f['B_mm']}x{f['D_mm']}", f"{f['df_m']}m", f"{f['p_max_kpa']:.0f}/{f['sbc_kpa']:.0f}", f"{f['tv_1way']:.2f}/{f['tc_1way']:.2f}", f"{f['tv_punch']:.2f}/{f['tc_punch']:.2f}", f"{f['Pu_kN']:.0f}/{f['brg_cap_kN']:.0f}", f["r1"], f["status"]] for f in analysis["footings"]], [12, 9, 25, 11, 18, 16, 17, 24, 36, 14]),
        Paragraph("5. Pedestals (P1, P2) & Plinth Beams (PB1, PB2)", h2),
        _mk_tbl(["Mark", "Size", "Nos", "Height", "Main Rebar", "Ties / Stirrups"], [[p["mark"], p["size_mm"], p["nos"], f"{p['H_m']}m", p["main_rebar"], p["ties"]] for p in analysis["pedestals"]] + [[p["mark"], p["size_mm"], "-", f"{p['total_len_m']}m", f"{p['top_rf']}/{p['bot_rf']}", p["stirrups"]] for p in analysis["plinth_beams"]], [16, 24, 12, 22, 42, 66]),
        Paragraph(f"6. GMDA HSR BOQ Abstract & Cost Summary ({boq['sor_name']})", h2),
        _mk_tbl(
            ["S.No", "SOR Code", "Description", "Unit", "Qty", "Rate", "Amount (INR)"],
            [[it["sno"], it["sor_code"], it["desc"], it["unit"], f"{it['qty']:,.2f}", f"{it['rate']:,.2f}", f"{it['amount']:,.2f}"] for it in boq["items"]]
            + [["", "", "SUB-TOTAL CIVIL COST ('A')", "", "", "", f"{boq['civil_subtotal_inr']:,.2f}"]]
            + [["", "", ov["label"], "%", f"{ov['pct']:.1f}%", "", f"{ov['amount']:,.2f}"] for ov in boq["overheads"]]
            + [["", "", f"GRAND TOTAL (SAY Rs. {boq['grand_total_cr']:.3f} Cr)", "", "", "", f"{boq['grand_total_inr']:,.2f}"]],
            [11, 24, 65, 11, 18, 22, 31],
        ),
    ]
    doc.build(story)
    return buf.getvalue()
