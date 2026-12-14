"""Professional Native AutoCAD R2018 CAD Primitives for Bridge Component Drawings (K-185..K-191).

Core Guarantees (K-190):
  1. NATIVE AutoCAD `DIMENSION` entities via `msp.add_linear_dim(...).render()` with
     true consultant `DIMSTYLE`s (`AIC_ARCH_DIM`, `AIC_ARROW_DIM`, `AIC_DIM_SM`) —
     NEVER exploded fake `LINE + TEXT` dimensions!
  2. SINGLE CONTINUOUS `LWPOLYLINE` with exact DXF `bulge` (`tan(theta/4)`) for EVERY
     rebar (`a1..a3` rounded stirrups, `d1..d3` tapered ties, `e1..e3` top X-loops,
     `j1..j3` bottom bulb X-loops, cranked `h1/k1a`, serpentine meshes `m1`/`M1`,
     End-Block `1..5`) — clicking any rebar in AutoCAD selects ONE continuous polyline!
  3. `K-185` Parallel-to-Sheet Distribution System (`1` thick bar + thin track `►|◄` +
     open intersection ring `○` + solid dot `●` -> outside bubble).
  4. `K-189` Coincident / Lapping Bar `135°` Small End-Bend with arrow pointing to end.
  5. All `SOLID` fills strictly `BYLAYER` (`color = 256`), sleek `1:5` CAD darts.
"""

from __future__ import annotations

import math
from typing import Any, Sequence

import ezdxf
from ezdxf.enums import TextEntityAlignment

SHEET_W = 841.0
SHEET_H = 594.0

# Exact DXF bulge constants: bulge = tan(sweep_angle / 4)
BULGE_90_CCW = math.tan(math.pi / 8.0)          # +0.41421356237309503
BULGE_90_CW = -BULGE_90_CCW
BULGE_135_CCW = math.tan(3.0 * math.pi / 16.0)  # +0.6681786379192989 (exact tangent 135° seismic hook!)
BULGE_135_CW = -BULGE_135_CCW
BULGE_180_CCW = 1.0
BULGE_180_CW = -1.0

CAD_LAYERS: dict[str, tuple[int, str, int]] = {
    # name: (ACI color, linetype, ISO lineweight in 1/100 mm)
    # Dual-background-safe ISO/IRC consulting pen table (v6.93.0 SSOT):
    # ACI 7 auto-inverts White on dark AutoCAD & Black on white PDF; NEVER dark ACI 5!
    "SHEET_BORDER":   (7,   "CONTINUOUS", 25),
    "TITLE_BLOCK":    (7,   "CONTINUOUS", 20),
    "CONC_OUTLINE":   (7,   "CONTINUOUS", 25),
    "CONC_HIDDEN":    (8,   "DASHED",     13),
    "CONC_HATCH":     (9,   "CONTINUOUS", 9),
    "CENTERLINE":     (4,   "CENTER",     13),
    "DIMENSIONS":     (3,   "CONTINUOUS", 15),
    "DIM":            (3,   "CONTINUOUS", 15),
    "RANGE_ARROW":    (3,   "CONTINUOUS", 15),
    "REBAR_MAIN":     (1,   "CONTINUOUS", 30),
    "REBAR_STIRRUP":  (4,   "CONTINUOUS", 20),
    "REBAR_MESH":     (3,   "CONTINUOUS", 20),
    "STEEL_MAIN":     (140, "CONTINUOUS", 30),
    "STEEL_DIST":     (4,   "CONTINUOUS", 20),
    "STEEL_STIFF":    (140, "CONTINUOUS", 20),
    "PT_CABLE":       (6,   "CONTINUOUS", 30),
    "PT_ANCHOR":      (140, "CONTINUOUS", 20),
    "CALLOUT_BUBBLE": (7,   "CONTINUOUS", 15),
    "TEXT_TITLE":     (7,   "CONTINUOUS", 20),
    "TEXT_NOTE":      (7,   "CONTINUOUS", 15),
    "TABLE_GRID":     (8,   "CONTINUOUS", 13),
}


def new_consultant_dxf() -> tuple[Any, Any]:
    """Create a clean AutoCAD R2018 DXF with ISO layers, Arial/Romans styles & Native DIMSTYLEs."""
    doc = ezdxf.new("R2018", setup=True)
    doc.header["$INSUNITS"] = 4
    doc.header["$MEASUREMENT"] = 1
    doc.header["$LTSCALE"] = 1.0
    doc.header["$LWDISPLAY"] = 0

    for name, (color, lt, lw) in CAD_LAYERS.items():
        if name not in doc.layers:
            lyr = doc.layers.add(name)
            lyr.color = color
            lyr.dxf.linetype = lt if lt in doc.linetypes else "CONTINUOUS"
            lyr.dxf.lineweight = lw

    # Clean consultant text styles
    if "AIC_TXT" not in doc.styles:
        doc.styles.add("AIC_TXT", font="arial.ttf")
    if "AIC_DIM_TXT" not in doc.styles:
        st = doc.styles.add("AIC_DIM_TXT", font="arial.ttf")
        st.dxf.width = 0.96

    # Native AutoCAD DIMSTYLE 1: Consultant Sleek Closed-Filled Arrow Dimension (matches Reference PDF 1:1!)
    if "AIC_ARCH_DIM" not in doc.dimstyles:
        ds = doc.dimstyles.new("AIC_ARCH_DIM")
        ds.dxf.dimtxsty = "AIC_DIM_TXT"
        ds.dxf.dimtxt = 2.35
        ds.dxf.dimasz = 2.15
        ds.dxf.dimtsz = 0.0
        ds.dxf.dimexo = 1.4
        ds.dxf.dimexe = 1.6
        ds.dxf.dimgap = 0.80
        ds.dxf.dimtad = 1
        ds.dxf.dimtih = 0
        ds.dxf.dimtoh = 0
        ds.dxf.dimtix = 0
        ds.dxf.dimdec = 0
        ds.dxf.dimclrd = 256
        ds.dxf.dimclre = 256
        ds.dxf.dimclrt = 256

    # Native AutoCAD DIMSTYLE 2: Sleek Closed-Filled Arrow Dimension (narrow 300/400/50/75 dims)
    if "AIC_ARROW_DIM" not in doc.dimstyles:
        ds2 = doc.dimstyles.new("AIC_ARROW_DIM")
        ds2.dxf.dimtxsty = "AIC_DIM_TXT"
        ds2.dxf.dimtxt = 2.25
        ds2.dxf.dimasz = 2.10
        ds2.dxf.dimtsz = 0.0
        ds2.dxf.dimexo = 1.2
        ds2.dxf.dimexe = 1.4
        ds2.dxf.dimgap = 0.75
        ds2.dxf.dimtad = 1
        ds2.dxf.dimtih = 0
        ds2.dxf.dimtoh = 0
        ds2.dxf.dimdec = 0
        ds2.dxf.dimclrd = 256
        ds2.dxf.dimclre = 256
        ds2.dxf.dimclrt = 256

    # Native AutoCAD DIMSTYLE 3: Compact Closed-Filled Arrow Dimension (tight chains: 150, 100, 200, 60 pitch)
    if "AIC_DIM_SM" not in doc.dimstyles:
        ds3 = doc.dimstyles.new("AIC_DIM_SM")
        ds3.dxf.dimtxsty = "AIC_DIM_TXT"
        ds3.dxf.dimtxt = 2.05
        ds3.dxf.dimasz = 1.70
        ds3.dxf.dimtsz = 0.0
        ds3.dxf.dimexo = 1.0
        ds3.dxf.dimexe = 1.2
        ds3.dxf.dimgap = 0.60
        ds3.dxf.dimtad = 1
        ds3.dxf.dimtih = 0
        ds3.dxf.dimtoh = 0
        ds3.dxf.dimdec = 0
        ds3.dxf.dimclrd = 256
        ds3.dxf.dimclre = 256
        ds3.dxf.dimclrt = 256

    return doc, doc.modelspace()


# -----------------------------------------------------------------------------
# BASIC CLEAN PRIMITIVES (LWPOLYLINE-FIRST, BYLAYER SOLIDS)
# -----------------------------------------------------------------------------
def cad_line(msp, x1: float, y1: float, x2: float, y2: float, layer: str = "CONC_OUTLINE"):
    return msp.add_line((float(x1), float(y1)), (float(x2), float(y2)), dxfattribs={"layer": layer})


def cad_fillet_rebar_pts(
    pts: Sequence[tuple],
    r_bend: float = 1.15,
    close: bool = False,
) -> list[tuple[float, float, float]]:
    """Convert plain (x, y) rebar polyline vertices into continuous (x, y, bulge) with smooth circular mandrel bends.
    Exact tangent arcs (`bulge = ±tan(alpha/4)`) with `t <= 0.46 * min(L1, L2)` so consecutive bends NEVER overlap
    and tight U-hairpins automatically form silky-smooth 180° rounded bends (IRC:112 / IS:2502 drafting standard).
    """
    raw = [(float(p[0]), float(p[1])) for p in pts]
    n = len(raw)
    if n < 3 or r_bend <= 0.0:
        return [(x, y, 0.0) for x, y in raw]

    # Drop consecutive duplicate points to prevent zero-length segments
    clean: list[tuple[float, float]] = [raw[0]]
    for p in raw[1:]:
        if math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 1e-4:
            clean.append(p)
    if close and len(clean) >= 2 and math.hypot(clean[0][0] - clean[-1][0], clean[0][1] - clean[-1][1]) <= 1e-4:
        clean.pop()
    n = len(clean)
    if n < 3:
        return [(x, y, 0.0) for x, y in clean]

    out: list[tuple[float, float, float]] = []
    indices = range(n) if close else range(n)
    for i in indices:
        if not close and (i == 0 or i == n - 1):
            out.append((clean[i][0], clean[i][1], 0.0))
            continue
        p_prev = clean[(i - 1) % n]
        p_cur = clean[i]
        p_next = clean[(i + 1) % n]
        vx1, vy1 = p_cur[0] - p_prev[0], p_cur[1] - p_prev[1]
        vx2, vy2 = p_next[0] - p_cur[0], p_next[1] - p_cur[1]
        L1 = math.hypot(vx1, vy1)
        L2 = math.hypot(vx2, vy2)
        if L1 < 0.25 or L2 < 0.25:
            out.append((p_cur[0], p_cur[1], 0.0))
            continue
        ux1, uy1 = vx1 / L1, vy1 / L1
        ux2, uy2 = vx2 / L2, vy2 / L2
        dot_v = max(-1.0, min(1.0, ux1 * ux2 + uy1 * uy2))
        alpha = math.acos(dot_v)  # deflection angle (pi/2 for 90 deg corner)
        cr = ux1 * uy2 - uy1 * ux2
        if alpha < 0.18 or alpha > 2.96 or abs(cr) < 1e-6:
            out.append((p_cur[0], p_cur[1], 0.0))
            continue
        tan_half = math.tan(alpha * 0.5)
        t_req = r_bend * tan_half
        t_lim = 0.46 * min(L1, L2)
        t = min(t_req, t_lim)
        if t < 0.08:
            out.append((p_cur[0], p_cur[1], 0.0))
            continue
        t1x, t1y = p_cur[0] - ux1 * t, p_cur[1] - uy1 * t
        t2x, t2y = p_cur[0] + ux2 * t, p_cur[1] + uy2 * t
        bulge = (1.0 if cr > 0.0 else -1.0) * math.tan(alpha * 0.25)
        out.append((t1x, t1y, bulge))
        out.append((t2x, t2y, 0.0))
    return out


def cad_pl(
    msp,
    pts: Sequence[tuple],
    layer: str = "CONC_OUTLINE",
    close: bool = False,
    const_width: float = 0.0,
    fillet_r: float | None = None,
):
    """Emit ONE single continuous LWPOLYLINE.
    Each item in `pts` may be `(x, y)` or `(x, y, bulge)` (auto-converted to DXF format `xyb`).
    For REBAR_* layers with 3+ plain (x, y) points (and no explicit bulges), automatically applies smooth
    circular mandrel bends (`cad_fillet_rebar_pts`) unless `fillet_r=0.0`!
    """
    has_explicit_bulge = any(len(p) >= 3 and abs(float(p[2])) > 1e-6 for p in pts)
    use_fillet = (
        (fillet_r is not None and fillet_r > 0.0)
        or (fillet_r is None and str(layer).startswith("REBAR_") and len(pts) >= 3 and not has_explicit_bulge)
    )
    if use_fillet:
        r_eff = float(fillet_r) if fillet_r is not None else 1.15
        fmt_pts = cad_fillet_rebar_pts(pts, r_bend=r_eff, close=close)
    else:
        fmt_pts = []
        for p in pts:
            if len(p) == 2:
                fmt_pts.append((float(p[0]), float(p[1]), 0.0))
            else:
                fmt_pts.append((float(p[0]), float(p[1]), float(p[2])))
    pl = msp.add_lwpolyline(fmt_pts, format="xyb", close=close, dxfattribs={"layer": layer})
    # K-219 PERMANENT FIX: NEVER set const_width > 0 on REBAR_* or PT_CABLE LWPOLYLINEs!
    # Combining const_width>0 with rounded mandrel bulges causes ribbon-clipping that drops straight
    # segments, and thin const_width ribbons (<0.35mm) vanish at A1 plot DPI. Use ISO BYLAYER lineweight instead!
    ly_str = str(layer)
    if const_width > 0.0 and not (ly_str.startswith("REBAR_") or ly_str == "PT_CABLE"):
        pl.dxf.const_width = float(const_width)
    return pl


def cad_rect(msp, x: float, y: float, w: float, h: float, layer: str = "CONC_OUTLINE"):
    return cad_pl(msp, [(x, y), (x + w, y), (x + w, y + h), (x, y + h)], layer=layer, close=True)


def cad_circle(msp, cx: float, cy: float, r: float, layer: str = "CONC_OUTLINE"):
    return msp.add_circle((float(cx), float(cy)), float(r), dxfattribs={"layer": layer})


def cad_dot(
    msp,
    cx: float,
    cy: float,
    r: float = 0.45,
    layer: str = "REBAR_MAIN",
    allow_large: bool = False,
):
    """True solid rebar cross-section dot (closed filled circle via 2-vertex bulge=1 LWPOLYLINE with const_width=r).

    Clamps cut-bar dot radius on `REBAR_` / `STEEL_` / `PT_` layers to `<= 0.48 mm` (`<= 0.96 mm` dia)
    unless `allow_large=True` so cut-bar dots stay crisp and never render blobby.
    """
    r_eff = float(r)
    ly_u = str(layer or "").upper()
    if not allow_large and (ly_u.startswith("REBAR_") or ly_u.startswith("STEEL_") or ly_u.startswith("PT_")):
        r_eff = min(r_eff, 0.48)
    r_eff = max(0.05, r_eff)
    # Single clean closed filled LWPOLYLINE donut (1 entity instead of circle + hatch!)
    pl = msp.add_lwpolyline(
        [(float(cx - r_eff * 0.5), float(cy), 1.0), (float(cx + r_eff * 0.5), float(cy), 1.0)],
        format="xyb",
        close=True,
        dxfattribs={"layer": layer},
    )
    pl.dxf.const_width = r_eff
    return pl


def cad_solid_tri(msp, pts: Sequence[tuple[float, float]], layer: str = "TEXT_TITLE"):
    """BYLAYER solid triangle (color=256) for sleek 1:5 CAD arrowheads & section cut markers."""
    p = [(float(x), float(y)) for x, y in pts]
    if len(p) == 3:
        p = [p[0], p[1], p[2], p[2]]
    return msp.add_solid(p, dxfattribs={"layer": layer, "color": 256})


def _sanitize_cad_text(text: Any) -> str:
    """Replace Unicode diameter symbols (Ø/ø/Φ) that render as solid black blobs in DXF/Matplotlib with clean ASCII 'DIA'."""
    s = str(text)
    if any(ch in s for ch in ("\u00d8", "\u00f8", "\u03a6", "\u03c6")):
        for ch in ("\u00d8", "\u00f8", "\u03a6", "\u03c6"):
            s = s.replace(f" {ch}", " DIA").replace(ch, " DIA")
        while "  " in s:
            s = s.replace("  ", " ")
        s = s.replace("DIAx", "DIA x ").replace("DIA@", "DIA @").replace("DIA)", " DIA)")
    return s


def cad_text(
    msp,
    text: str,
    x: float,
    y: float,
    h: float = 2.4,
    layer: str = "TEXT_NOTE",
    align: TextEntityAlignment = TextEntityAlignment.LEFT,
    rot: float = 0.0,
):
    t = msp.add_text(
        _sanitize_cad_text(text),
        dxfattribs={
            "height": float(h),
            "layer": layer,
            "rotation": float(rot),
            "style": "AIC_TXT",
        },
    )
    t.set_placement((float(x), float(y)), align=align)
    return t


def cad_title_underlined(msp, title: str, subtitle: str, cx: float, y: float, h: float = 2.8):
    clean_t = _sanitize_cad_text(title)
    cad_text(msp, clean_t, cx, y, h=h, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)
    w_est = len(clean_t) * h * 0.92
    cad_line(msp, cx - w_est / 2.0, y - h * 0.86, cx + w_est / 2.0, y - h * 0.86, layer="TEXT_TITLE")
    if subtitle:
        # K-219: Generous clearance (2.10*h) so subtitle NEVER touches or collides with the title underline!
        cad_text(msp, _sanitize_cad_text(subtitle), cx, y - h * 2.10, h=h * 0.72, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)


# -----------------------------------------------------------------------------
# K-190 NATIVE AUTOCAD ASSOCIATIVE DIMENSION HELPERS (ZERO FAKE LINE+TEXT DIMS!)
# -----------------------------------------------------------------------------
def cad_dim_h(
    msp,
    x1: float,
    x2: float,
    y_line: float,
    y_from: float,
    text_val: str,
    h: float = 2.25,
    above: bool = True,
    style: str = "AIC_ARCH_DIM",
):
    """Emit ONE TRUE Native AutoCAD Horizontal `DIMENSION` entity with sleek closed arrows (ISO/IRC standard)."""
    if x2 < x1:
        x1, x2 = x2, x1
    if abs(x2 - x1) < 0.05:
        return None
    text_val = _sanitize_cad_text(text_val)
    use_style = "AIC_DIM_SM" if h <= 1.95 and style == "AIC_ARCH_DIM" else style
    # ISO standard: dimension text ALWAYS sits cleanly ABOVE the dim line (dimtad=1) for crisp readability!
    ovr: dict[str, Any] = {
        "dimtxt": float(h),
        "dimasz": round(max(1.35, min(2.3, h * 0.90)), 2),
        "dimclrd": 256,
        "dimclre": 256,
        "dimclrt": 256,
        "dimtad": 1,
        "dimtih": 0,
        "dimtoh": 0,
    }
    if abs(x2 - x1) < len(str(text_val)) * h * 0.85:
        ovr["dimtmove"] = 2
    dim = msp.add_linear_dim(
        base=(0.5 * (x1 + x2), float(y_line)),
        p1=(float(x1), float(y_from)),
        p2=(float(x2), float(y_from)),
        angle=0.0,
        dimstyle=use_style,
        override=ovr,
        text=str(text_val),
        dxfattribs={"layer": "DIMENSIONS"},
    )
    dim.render()
    return dim


def cad_dim_v(
    msp,
    y1: float,
    y2: float,
    x_line: float,
    x_from: float,
    text_val: str,
    h: float = 2.25,
    left: bool = True,
    style: str = "AIC_ARCH_DIM",
    outside_shift: float = 0.0,
):
    """Emit ONE TRUE Native AutoCAD Vertical `DIMENSION` entity — ALWAYS upright (bottom-to-top, dimtad=1)!"""
    if y2 < y1:
        y1, y2 = y2, y1
    if abs(y2 - y1) < 0.05:
        return None
    text_val = _sanitize_cad_text(text_val)
    use_style = "AIC_DIM_SM" if h <= 1.95 and style == "AIC_ARCH_DIM" else style
    ovr: dict[str, Any] = {
        "dimtxt": float(h),
        "dimasz": round(max(1.35, min(2.3, h * 0.90)), 2),
        "dimclrd": 256,
        "dimclre": 256,
        "dimclrt": 256,
        "dimtad": 1,
        "dimtih": 0,
        "dimtoh": 0,
        "dimtmove": 2,
    }
    dim = msp.add_linear_dim(
        base=(float(x_line), 0.5 * (y1 + y2)),
        p1=(float(x_from), float(y1)),
        p2=(float(x_from), float(y2)),
        angle=90.0,
        dimstyle=use_style,
        override=ovr,
        text=str(text_val),
        dxfattribs={"layer": "DIMENSIONS"},
    )
    if outside_shift != 0.0:
        # Place narrow vertical text cleanly outside arrows (above if >0, below if <0), aligned with dim line!
        txt_half_len = len(str(text_val)) * h * 0.34
        tx = (x_line - h * 0.72) if left else (x_line - h * 0.72)
        if outside_shift < 0.0:
            ty = y1 - abs(outside_shift) - txt_half_len
        else:
            ty = y2 + abs(outside_shift) + txt_half_len
        dim.set_location((float(tx), float(ty)), leader=False, relative=False)
    dim.render()
    return dim


def cad_dim_h_narrow_arrows(
    msp,
    x_left: float,
    x_right: float,
    y: float,
    y_from: float,
    label_text: str,
    side: str = "right",
    h: float = 2.1,
):
    """Emit ONE TRUE Native AutoCAD `DIMENSION` with sleek closed outside arrows & clean outside text for narrow widths (300/400/50/75)."""
    label_text = _sanitize_cad_text(label_text)
    if x_right < x_left:
        x_left, x_right = x_right, x_left
    txt_w = len(str(label_text)) * h * 0.62
    gap_out = max(5.5, txt_w * 0.5 + 3.2)
    tx = (x_right + gap_out) if side == "right" else (x_left - gap_out)
    dim = msp.add_linear_dim(
        base=(0.5 * (x_left + x_right), float(y)),
        p1=(float(x_left), float(y_from)),
        p2=(float(x_right), float(y_from)),
        angle=0.0,
        dimstyle="AIC_ARROW_DIM",
        override={
            "dimtxt": float(h),
            "dimasz": round(max(1.5, min(2.2, h * 0.92)), 2),
            "dimatfit": 1,
            "dimtmove": 2,
            "dimtad": 1,
            "dimclrd": 256,
            "dimclre": 256,
            "dimclrt": 256,
        },
        text=str(label_text),
        dxfattribs={"layer": "DIMENSIONS"},
    )
    dim.set_location((float(tx), float(y + h * 0.72)), leader=False, relative=False)
    dim.render()
    return dim


# -----------------------------------------------------------------------------
# K-190 SINGLE CONTINUOUS BULGE-LWPOLYLINE REBAR BUILDERS (ZERO BROKEN PIECES!)
# -----------------------------------------------------------------------------
def cad_stirrup_single_pl(
    msp,
    cx: float,
    hw: float,
    y_bot: float,
    y_top: float,
    rf: float = 1.15,
    layer: str = "REBAR_STIRRUP",
    double_hook: bool = False,
):
    """ONE SINGLE CONTINUOUS `LWPOLYLINE` closed stirrup with 4 rounded 90-deg bulge bends + mathematically tangent 135-deg seismic hooks!"""
    x1, x2 = cx - hw, cx + hw
    r = min(rf, hw * 0.36, (y_top - y_bot) * 0.18)
    if double_hook:
        # Exact IS:2502 / IRC:112 circular-pin tangency at top-right corner O = (x2-r, y_top-r):
        # Two smooth parallel 135-deg hooks curving around the corner pin & extending inward at 225-deg!
        cx_c, cy_c = x2 - r, y_top - r
        s45 = math.sqrt(0.5)
        d45 = r * s45
        l_hk = min(2.2, max(0.85, hw * 0.50), (y_top - y_bot) * 0.20)
        # Tangent point 2 (CW 135° from top (cx_c, y_top) -> angle -45°)
        pt2_x, pt2_y = cx_c + d45, cy_c - d45
        h2_x, h2_y = pt2_x - l_hk * s45, pt2_y - l_hk * s45
        # Tangent point 1 (CCW 135° from right (x2, cy_c) -> angle +135°)
        pt1_x, pt1_y = cx_c - d45, cy_c + d45
        h1_x, h1_y = pt1_x - l_hk * s45, pt1_y - l_hk * s45
        pts = [
            (h2_x, h2_y, 0.0),
            (pt2_x, pt2_y, BULGE_135_CCW),
            (cx_c, y_top, 0.0),
            (x1 + r, y_top, BULGE_90_CCW),
            (x1, y_top - r, 0.0),
            (x1, y_bot + r, BULGE_90_CCW),
            (x1 + r, y_bot, 0.0),
            (x2 - r, y_bot, BULGE_90_CCW),
            (x2, y_bot + r, 0.0),
            (x2, cy_c, BULGE_135_CCW),
            (pt1_x, pt1_y, 0.0),
            (h1_x, h1_y, 0.0),
        ]
        return cad_pl(msp, pts, layer=layer, close=False)
    else:
        pts = [
            (x2 - r, y_top, 0.0),
            (x1 + r, y_top, BULGE_90_CCW),
            (x1, y_top - r, 0.0),
            (x1, y_bot + r, BULGE_90_CCW),
            (x1 + r, y_bot, 0.0),
            (x2 - r, y_bot, BULGE_90_CCW),
            (x2, y_bot + r, 0.0),
            (x2, y_top - r, BULGE_90_CCW),
        ]
        return cad_pl(msp, pts, layer=layer, close=True)


def cad_top_xloop_single_pl(
    msp,
    cx: float,
    ht_in: float,
    y_deck_proj: float,
    y_e_side: float,
    x_e_leg: float,
    y_e_at_leg: float,
    y_e_leg_bot: float,
    rf: float = 1.15,
    layer: str = "REBAR_STIRRUP",
):
    """ONE SINGLE CONTINUOUS `LWPOLYLINE` for e1/e2/e3 top shear-connector X-loop with smooth circular mandrel bends on ALL 6 corners (M-13/M-28)!"""
    r = min(rf, ht_in * 0.25)
    raw_pts = [
        (cx - x_e_leg, y_e_leg_bot),
        (cx - x_e_leg, y_e_at_leg),
        (cx + ht_in, y_e_side),
        (cx + ht_in, y_deck_proj),
        (cx - ht_in, y_deck_proj),
        (cx - ht_in, y_e_side),
        (cx + x_e_leg, y_e_at_leg),
        (cx + x_e_leg, y_e_leg_bot),
    ]
    return cad_pl(msp, raw_pts, layer=layer, close=False, fillet_r=r)


def cad_bot_xloop_single_pl(
    msp,
    cx: float,
    hb_in: float,
    y_bot_cov: float,
    y_j_side: float,
    x_j_leg: float,
    y_j_at_leg: float,
    y_j_leg_top: float,
    rf: float = 1.15,
    layer: str = "REBAR_STIRRUP",
):
    """ONE SINGLE CONTINUOUS `LWPOLYLINE` for j1/j2/j3 bottom bulb X-loop with smooth circular mandrel bends on ALL 6 corners (M-13/M-28)!"""
    r = min(rf, hb_in * 0.25)
    raw_pts = [
        (cx - x_j_leg, y_j_leg_top),
        (cx - x_j_leg, y_j_at_leg),
        (cx + hb_in, y_j_side),
        (cx + hb_in, y_bot_cov),
        (cx - hb_in, y_bot_cov),
        (cx - hb_in, y_j_side),
        (cx + x_j_leg, y_j_at_leg),
        (cx + x_j_leg, y_j_leg_top),
    ]
    return cad_pl(msp, raw_pts, layer=layer, close=False, fillet_r=r)


def cad_serpentine_vert_single_pl(
    msp,
    xs: Sequence[float],
    y_bot: float,
    y_top: float,
    r_max: float = 3.6,
    layer: str = "REBAR_MESH",
):
    """ONE SINGLE CONTINUOUS `LWPOLYLINE` for ALL vertical serpentine mesh legs + top/bottom semicircular/rounded U-bends!"""
    pts: list[tuple[float, float, float]] = []
    n = len(xs)
    for i, x in enumerate(xs):
        going_up = (i % 2 == 0)
        if i == 0:
            pts.append((x, y_bot, 0.0))
        if i < n - 1:
            xn = xs[i + 1]
            half_s = 0.5 * abs(xn - x)
            if going_up:
                if half_s <= r_max + 0.5:
                    # Exact semicircle CW from (x, y_top-half_s) to (xn, y_top-half_s) peaking at y_top!
                    pts.append((x, y_top - half_s, BULGE_180_CW))
                    pts.append((xn, y_top - half_s, 0.0))
                else:
                    r = r_max
                    pts.append((x, y_top - r, BULGE_90_CW))
                    pts.append((x + r, y_top, 0.0))
                    pts.append((xn - r, y_top, BULGE_90_CW))
                    pts.append((xn, y_top - r, 0.0))
            else:
                if half_s <= r_max + 0.5:
                    pts.append((x, y_bot + half_s, BULGE_180_CCW))
                    pts.append((xn, y_bot + half_s, 0.0))
                else:
                    r = r_max
                    pts.append((x, y_bot + r, BULGE_90_CCW))
                    pts.append((x + r, y_bot, 0.0))
                    pts.append((xn - r, y_bot, BULGE_90_CCW))
                    pts.append((xn, y_bot + r, 0.0))
        else:
            pts.append((x, y_top if going_up else y_bot, 0.0))
    return cad_pl(msp, pts, layer=layer, close=False)


def cad_serpentine_horiz_single_pl(
    msp,
    ys: Sequence[float],
    x_left: float,
    x_right: float,
    layer: str = "REBAR_MESH",
):
    """ONE SINGLE CONTINUOUS `LWPOLYLINE` for ALL horizontal serpentine mesh legs + alternating left/right 180-deg U-bends!"""
    pts: list[tuple[float, float, float]] = []
    n = len(ys)
    for i, y in enumerate(ys):
        going_right = (i % 2 == 0)
        if i == 0:
            pts.append((x_left, y, 0.0))
        if i < n - 1:
            yn = ys[i + 1]
            r = 0.5 * abs(yn - y)
            if going_right:
                pts.append((x_right - r, y, BULGE_180_CCW))
                pts.append((x_right - r, yn, 0.0))
            else:
                pts.append((x_left + r, y, BULGE_180_CW))
                pts.append((x_left + r, yn, 0.0))
        else:
            pts.append((x_right if going_right else x_left, y, 0.0))
    return cad_pl(msp, pts, layer=layer, close=False)


# -----------------------------------------------------------------------------
# K-185, K-189 & CALLOUT LEADERS (SINGLE POLYLINE LEADERS + SLEEK 1:5 ARROWS)
# -----------------------------------------------------------------------------
def cad_leader_arrow(
    msp,
    tip_x: float,
    tip_y: float,
    elbow_x: float,
    elbow_y: float,
    text_x: float,
    lines: Sequence[str],
    h: float = 1.85,
    layer: str = "CALLOUT_BUBBLE",
):
    """Single-polyline leader + sleek 1:5 BYLAYER arrowhead + clean multi-line text."""
    cad_pl(msp, [(tip_x, tip_y), (elbow_x, elbow_y), (text_x, elbow_y)], layer=layer)
    dx, dy = elbow_x - tip_x, elbow_y - tip_y
    d = max(0.01, math.hypot(dx, dy))
    ux, uy = dx / d, dy / d
    px, py = -uy, ux
    al, aw = 1.85, 0.35
    cad_solid_tri(
        msp,
        [(tip_x, tip_y), (tip_x + ux * al + px * aw, tip_y + uy * al + py * aw), (tip_x + ux * al - px * aw, tip_y + uy * al - py * aw)],
        layer=layer,
    )
    align = TextEntityAlignment.MIDDLE_LEFT if text_x >= elbow_x else TextEntityAlignment.MIDDLE_RIGHT
    off_x = 1.2 if text_x >= elbow_x else -1.2
    for idx, ln in enumerate(lines):
        cad_text(msp, ln, text_x + off_x, elbow_y - idx * (h * 1.45), h=h, layer="TEXT_NOTE", align=align)


def cad_callout_bubble(
    msp,
    mark: str,
    bx: float,
    by: float,
    tx: float,
    ty: float,
    r: float = 2.4,
    suffix: str = "",
    arrow: bool = True,
):
    """Single-polyline orthogonal leader + sleek 1:5 arrowhead + circular bar-mark bubble (NEVER crosses circle!)."""
    if abs(bx - tx) > r + 0.6 and abs(by - ty) > 0.2:
        dx_h = 1.0 if bx > tx else -1.0
        cad_pl(msp, [(tx, ty), (tx, by), (bx - dx_h * r, by)], layer="CALLOUT_BUBBLE")
        ax_d, ay_d = 0.0, (1.0 if by > ty else -1.0)
    elif abs(bx - tx) > 0.2 and abs(by - ty) > r + 0.6:
        dy_v = 1.0 if by > ty else -1.0
        y_jog = by - dy_v * (r + 1.4)
        cad_pl(msp, [(tx, ty), (tx, y_jog), (bx, y_jog), (bx, by - dy_v * r)], layer="CALLOUT_BUBBLE")
        ax_d, ay_d = 0.0, dy_v
    else:
        dx, dy = bx - tx, by - ty
        dist = max(0.01, math.hypot(dx, dy))
        cad_pl(msp, [(tx, ty), (bx - (dx / dist) * r, by - (dy / dist) * r)], layer="CALLOUT_BUBBLE")
        ax_d, ay_d = dx / dist, dy / dist
    if arrow:
        al, aw = 1.75, 0.34
        px, py = -ay_d, ax_d
        cad_solid_tri(
            msp,
            [(tx, ty), (tx + ax_d * al + px * aw, ty + ay_d * al + py * aw), (tx + ax_d * al - px * aw, ty + ay_d * al - py * aw)],
            layer="CALLOUT_BUBBLE",
        )
    cad_circle(msp, bx, by, r, layer="CALLOUT_BUBBLE")
    m_txt = str(mark)
    h_bub = 1.48 if len(m_txt) >= 3 else 1.80
    cad_text(msp, m_txt, bx, by, h=h_bub, layer="CALLOUT_BUBBLE", align=TextEntityAlignment.MIDDLE_CENTER)
    if suffix:
        cad_text(msp, suffix, bx + r + 1.1, by, h=1.65, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_LEFT)


def cad_k185_thick_rep_bar(msp, x: float, y1: float, y2: float, layer: str = "REBAR_STIRRUP", width: float = 0.34):
    """K-185: ONE single crisp medium-thick LWPOLYLINE representative bar in Elevation/Plan (prominent yet sleek, never bloated!)."""
    cad_pl(msp, [(x, y1), (x, y2)], layer=layer, const_width=width)


def cad_k185_dist_track(msp, y_dist: float, x_bounds: Sequence[float], layer: str = "CALLOUT_BUBBLE", end_arrow: bool = False):
    """K-185: Thin horizontal distribution path with MANDATORY perpendicular boundary lines (|) at EVERY arrow tip!"""
    al, aw, tk = 1.75, 0.33, 1.85
    cad_line(msp, x_bounds[0], y_dist, x_bounds[-1], y_dist, layer=layer)
    # Start boundary ALWAYS gets a perpendicular ending line (|) + inward arrow!
    xs0 = x_bounds[0]
    cad_line(msp, xs0, y_dist - tk, xs0, y_dist + tk, layer=layer)
    cad_solid_tri(msp, [(xs0, y_dist), (xs0 + al, y_dist + aw), (xs0 + al, y_dist - aw)], layer=layer)
    # Intermediate zone boundaries: perpendicular tick (|) + opposing arrows (►|◄)
    for xb in x_bounds[1:-1]:
        cad_line(msp, xb, y_dist - tk, xb, y_dist + tk, layer=layer)
        cad_solid_tri(msp, [(xb, y_dist), (xb - al, y_dist + aw), (xb - al, y_dist - aw)], layer=layer)
        cad_solid_tri(msp, [(xb, y_dist), (xb + al, y_dist + aw), (xb + al, y_dist - aw)], layer=layer)
    # End boundary ALWAYS gets a perpendicular line (|) (plus arrow if not open to symmetry)
    xe = x_bounds[-1]
    cad_line(msp, xe, y_dist - tk, xe, y_dist + tk, layer=layer)
    if end_arrow:
        cad_solid_tri(msp, [(xe, y_dist), (xe - al, y_dist + aw), (xe - al, y_dist - aw)], layer=layer)


def cad_k185_dist_track_v(msp, x_dist: float, y_lo: float, y_hi: float, layer: str = "CALLOUT_BUBBLE"):
    """K-185 Vertical Distribution Path (for h1/i1/k1a/k1 in Elevation): vertical line + top/bot arrows + perpendicular stop lines (—)!"""
    al, aw, tk = 1.65, 0.32, 1.75
    cad_line(msp, x_dist, y_lo, x_dist, y_hi, layer=layer)
    # Top perpendicular ending line + UP arrow
    cad_line(msp, x_dist - tk, y_hi, x_dist + tk, y_hi, layer=layer)
    cad_solid_tri(msp, [(x_dist, y_hi), (x_dist - aw, y_hi - al), (x_dist + aw, y_hi - al)], layer=layer)
    # Bottom perpendicular ending line + DOWN arrow
    cad_line(msp, x_dist - tk, y_lo, x_dist + tk, y_lo, layer=layer)
    cad_solid_tri(msp, [(x_dist, y_lo), (x_dist - aw, y_lo + al), (x_dist + aw, y_lo + al)], layer=layer)


def cad_bar_range(
    msp,
    p0: tuple[float, float],
    p1: tuple[float, float],
    rep_pt: tuple[float, float] | None,
    label: str,
    mark: str | None = None,
    is_crossing: bool = False,
    text_h: float = 1.45,
    offset_dir: Any = None,
) -> dict[str, Any]:
    """Canonical IS:2502 / SP:34 Bar Distribution Range Indicator.

    Draws:
      - Crisp distribution extent line `p0 -> p1` on layer `RANGE_ARROW` (`const_width=0`)
      - Perpendicular boundary ticks (`2.2 mm` total) at both ends `p0` & `p1`
      - Filled outward arrowheads (`2.0 x 0.7 mm` solid triangles) at `p0` & `p1`
      - Representative-bar anchor at projected `rep_pt`: solid filled dot `●` (`r=0.75`)
        or open circle `○` (`r=1.05`) when `is_crossing=True`
      - Optional leader/text callout (`label` + circular `mark` bubble if given),
        offset cleanly perpendicular to the extent line so it never overlaps the line!
    """
    x0, y0 = float(p0[0]), float(p0[1])
    x1, y1 = float(p1[0]), float(p1[1])
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy)
    if L < 1e-4:
        return {"proj_pt": (x0, y0), "p0": (x0, y0), "p1": (x1, y1), "mark": mark, "label": label}

    # Ensure required layers exist on parent doc (zero undeclared layers)
    doc = getattr(msp, "doc", None)
    if doc is not None:
        for lname in ("RANGE_ARROW", "CALLOUT_BUBBLE", "TEXT_NOTE"):
            if lname not in doc.layers and lname in CAD_LAYERS:
                c, lt, lw = CAD_LAYERS[lname]
                lyr = doc.layers.add(lname)
                lyr.color = c
                lyr.dxf.linetype = lt if lt in doc.linetypes else "CONTINUOUS"
                lyr.dxf.lineweight = lw

    ux, uy = dx / L, dy / L
    # Unit normal perpendicular to extent line
    nx, ny = -uy, ux

    # Resolve offset direction cleanly (supports None, (ox, oy), +/-1, or "up"/"down"/"left"/"right")
    if offset_dir is None:
        if ny < -0.1 or (abs(ny) <= 0.1 and nx < 0.0):
            nx, ny = -nx, -ny
    elif isinstance(offset_dir, str):
        od = offset_dir.strip().lower()
        want = {"up": (0.0, 1.0), "down": (0.0, -1.0), "right": (1.0, 0.0), "left": (-1.0, 0.0)}.get(od)
        if want is not None and (nx * want[0] + ny * want[1]) < 0.0:
            nx, ny = -nx, -ny
    elif isinstance(offset_dir, (int, float)):
        if float(offset_dir) < 0.0:
            nx, ny = -nx, -ny
    elif isinstance(offset_dir, Sequence) and len(offset_dir) >= 2:
        ox, oy = float(offset_dir[0]), float(offset_dir[1])
        if (nx * ox + ny * oy) < 0.0:
            nx, ny = -nx, -ny

    range_layer = "RANGE_ARROW"
    # 1. Distribution extent line (const_width = 0)
    cad_line(msp, x0, y0, x1, y1, layer=range_layer)

    # 2. Perpendicular boundary ticks (2.2 mm total -> +/-1.1 mm)
    half_tk = 1.1
    cad_line(msp, x0 - nx * half_tk, y0 - ny * half_tk, x0 + nx * half_tk, y0 + ny * half_tk, layer=range_layer)
    cad_line(msp, x1 - nx * half_tk, y1 - ny * half_tk, x1 + nx * half_tk, y1 + ny * half_tk, layer=range_layer)

    # 3. Crisp filled outward arrowheads (2.0 x 0.7 mm solid triangles)
    al = min(2.0, 0.35 * L)
    aw = 0.35
    cad_solid_tri(
        msp,
        [(x0, y0), (x0 + ux * al + nx * aw, y0 + uy * al + ny * aw), (x0 + ux * al - nx * aw, y0 + uy * al - ny * aw)],
        layer=range_layer,
    )
    cad_solid_tri(
        msp,
        [(x1, y1), (x1 - ux * al + nx * aw, y1 - uy * al + ny * aw), (x1 - ux * al - nx * aw, y1 - uy * al - ny * aw)],
        layer=range_layer,
    )

    # 4. Projected point on extent line from representative bar (`rep_pt`)
    if rep_pt is not None:
        rx, ry = float(rep_pt[0]), float(rep_pt[1])
        t_proj = max(0.0, min(L, (rx - x0) * ux + (ry - y0) * uy))
    else:
        t_proj = 0.5 * L
    px_p = x0 + t_proj * ux
    py_p = y0 + t_proj * uy

    if is_crossing:
        r_mark = 1.05
        cad_circle(msp, px_p, py_p, r_mark, layer="CALLOUT_BUBBLE")
    else:
        r_mark = 0.75
        cad_dot(msp, px_p, py_p, r=r_mark, layer="CALLOUT_BUBBLE", allow_large=True)

    # 5. Optional leader + bar-mark bubble + readable text callout (strictly clear of extent line)
    th = max(0.9, float(text_h))
    mk_clean = str(mark).strip() if mark is not None else ""
    lbl_clean = str(label or "").strip()
    is_mostly_horiz = abs(ux) >= abs(uy)

    if mk_clean:
        r_bub = max(1.85, th * 1.35)
        off_d = max(4.2, r_bub + 2.2)
        bx = px_p + nx * off_d
        by = py_p + ny * off_d
        # Short leader from dot/ring rim to bubble rim
        cad_line(
            msp,
            px_p + nx * r_mark,
            py_p + ny * r_mark,
            bx - nx * r_bub,
            by - ny * r_bub,
            layer="CALLOUT_BUBBLE",
        )
        cad_circle(msp, bx, by, r_bub, layer="CALLOUT_BUBBLE")
        h_mk = min(th * 0.95, r_bub * (0.68 if len(mk_clean) >= 3 else 0.85))
        cad_text(msp, mk_clean, bx, by, h=h_mk, layer="CALLOUT_BUBBLE", align=TextEntityAlignment.MIDDLE_CENTER)
        if lbl_clean:
            if is_mostly_horiz or nx >= 0.0:
                cad_text(msp, lbl_clean, bx + r_bub + 1.0, by, h=th, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_LEFT)
            else:
                cad_text(msp, lbl_clean, bx - r_bub - 1.0, by, h=th, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_RIGHT)
    elif lbl_clean:
        off_d = max(1.85, half_tk + 0.65 + 0.25 * th)
        tx = px_p + nx * off_d
        ty = py_p + ny * off_d
        if is_mostly_horiz:
            al_txt = TextEntityAlignment.BOTTOM_CENTER if ny >= 0.0 else TextEntityAlignment.TOP_CENTER
        else:
            al_txt = TextEntityAlignment.MIDDLE_LEFT if nx >= 0.0 else TextEntityAlignment.MIDDLE_RIGHT
        cad_text(msp, lbl_clean, tx, ty, h=th, layer="TEXT_NOTE", align=al_txt)

    return {
        "proj_pt": (px_p, py_p),
        "p0": (x0, y0),
        "p1": (x1, y1),
        "mark": mk_clean or None,
        "label": lbl_clean,
    }


def cad_jagged_break_line(msp, x1: float, y1: float, x2: float, y2: float, layer: str = "CONC_OUTLINE"):
    """Architectural jagged cut/break line (—/\\—) for cut Cross-Girder walls in Plan."""
    mx, my = 0.5 * (x1 + x2), 0.5 * (y1 + y2)
    dx, dy = x2 - x1, y2 - y1
    d = max(0.01, math.hypot(dx, dy))
    ux, uy = dx / d, dy / d
    px, py = -uy, ux
    j = min(1.5, d * 0.16)
    a = min(1.8, d * 0.22)
    cad_pl(msp, [
        (x1, y1),
        (mx - ux * j, my - uy * j),
        (mx - ux * (j * 0.35) + px * a, my - uy * (j * 0.35) + py * a),
        (mx + ux * (j * 0.35) - px * a, my + uy * (j * 0.35) - py * a),
        (mx + ux * j, my + uy * j),
        (x2, y2),
    ], layer=layer)


def cad_k185_dist_callout(
    msp,
    mark: str,
    x_rep: float,
    y_dist: float,
    x_bub: float,
    y_bub: float,
    dot_side: int = 1,
    r: float = 2.3,
    paired_left_mark: str | None = None,
):
    """K-185: Open intersection ring (○) at exact crossing + solid dot (●) -> clean leader stopping strictly at bubble rim!"""
    cad_circle(msp, x_rep, y_dist, 0.72, layer="CALLOUT_BUBBLE")
    x_dot = x_rep + dot_side * 1.85
    cad_dot(msp, x_dot, y_dist, r=0.44, layer="CALLOUT_BUBBLE")
    dy_v = 1.0 if y_bub > y_dist else -1.0
    if abs(x_bub - x_dot) > r + 0.8:
        dx_b = 1.0 if x_bub > x_dot else -1.0
        cad_pl(msp, [(x_dot, y_dist), (x_dot, y_bub), (x_bub - dx_b * r, y_bub)], layer="CALLOUT_BUBBLE")
    else:
        y_jog = y_bub - dy_v * (r + 1.4)
        cad_pl(msp, [(x_dot, y_dist), (x_dot, y_jog), (x_bub, y_jog), (x_bub, y_bub - dy_v * r)], layer="CALLOUT_BUBBLE")
    cad_circle(msp, x_bub, y_bub, r, layer="CALLOUT_BUBBLE")
    m_txt = str(mark)
    h_bub = 1.48 if len(m_txt) >= 3 else 1.80
    cad_text(msp, m_txt, x_bub, y_bub, h=h_bub, layer="CALLOUT_BUBBLE", align=TextEntityAlignment.MIDDLE_CENTER)
    if paired_left_mark:
        x_plus = x_bub - r - 2.3
        x_left = x_plus - 2.3 - r
        cad_text(msp, "+", x_plus, y_bub, h=1.75, layer="CALLOUT_BUBBLE", align=TextEntityAlignment.MIDDLE_CENTER)
        cad_circle(msp, x_left, y_bub, r, layer="CALLOUT_BUBBLE")
        pm_txt = str(paired_left_mark)
        cad_text(msp, pm_txt, x_left, y_bub, h=(1.48 if len(pm_txt) >= 3 else 1.80), layer="CALLOUT_BUBBLE", align=TextEntityAlignment.MIDDLE_CENTER)


def cad_k189_end_tick_callout(
    msp,
    mark: str,
    x_end: float,
    y_bar: float,
    x_bub: float,
    y_bub: float,
    tick_dx: float = 1.8,
    tick_dy: float = -1.8,
    r: float = 2.3,
    bar_layer: str = "REBAR_MAIN",
):
    """K-189: Small 135-deg angled end-bend on an overlapping/lapped bar + sleek leader arrow pointing directly to that end!"""
    xt, yt = x_end + tick_dx, y_bar + tick_dy
    cad_pl(msp, [(x_end, y_bar), (xt, yt)], layer=bar_layer, const_width=0.22)
    cad_callout_bubble(msp, mark, x_bub, y_bub, xt, yt, r=r, arrow=True)


def cad_cut_marker(msp, label: str, x: float, y_top: float, y_bot: float, direction: int = 1):
    for y in (y_top, y_bot):
        cad_line(msp, x, y - 2.8, x, y + 2.8, layer="TEXT_TITLE")
        tip_x = x + direction * 4.8
        cad_solid_tri(msp, [(x, y + 1.6), (tip_x, y), (x, y - 1.6)], layer="TEXT_TITLE")
        cad_text(msp, str(label), tip_x + direction * 2.5, y, h=2.6, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)


def cad_cut_marker_horiz(msp, label: str, x: float, y: float, up: bool = False):
    cad_line(msp, x - 3.2, y, x + 3.2, y, layer="TEXT_TITLE")
    sgn = 1.0 if up else -1.0
    cad_solid_tri(msp, [(x - 1.5, y), (x, y + sgn * 4.2), (x + 1.5, y)], layer="TEXT_TITLE")
    cad_text(msp, str(label), x + 3.4, y + sgn * 2.4, h=2.4, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_LEFT)


def cad_draw_a1_frame_and_titleblock(
    msp,
    spec: dict[str, Any],
    sheet_title: str,
    drg_no: str,
    scale_txt: str,
):
    """Standard A1 Consultant Sheet Border & Title Block (Aaklan Infra Consultancy — pure consultancy branding!)."""
    cad_rect(msp, 0, 0, SHEET_W, SHEET_H, layer="SHEET_BORDER")
    cad_rect(msp, 10, 10, SHEET_W - 20, SHEET_H - 20, layer="SHEET_BORDER")
    cad_rect(msp, 10, 10, SHEET_W - 20, 40, layer="TITLE_BLOCK")
    for vx in (125, 295, 470, 625):
        cad_line(msp, vx, 10, vx, 50, layer="TITLE_BLOCK")
    # Revision grid (10..125)
    for ry in (18, 26):
        cad_line(msp, 10, ry, 125, ry, layer="TABLE_GRID")
    for vx in (28, 52):
        cad_line(msp, vx, 10, vx, 26, layer="TABLE_GRID")
    cad_text(msp, "REV", 19, 14, h=1.8, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)
    cad_text(msp, "DATE", 40, 14, h=1.8, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)
    cad_text(msp, "DESCRIPTION OF REVISIONS", 88, 14, h=1.7, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)
    cad_text(msp, "R0", 19, 22, h=1.8, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)
    cad_text(msp, "GFC", 40, 22, h=1.7, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)
    cad_text(msp, "ISSUED FOR CONSTRUCTION", 88, 22, h=1.65, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)

    # Project box (125..295)
    cad_text(msp, "PROJECT:", 130, 45, h=1.8, layer="TEXT_NOTE")
    cad_text(msp, spec["project_title"], 130, 35, h=2.3, layer="TEXT_TITLE")
    cad_text(msp, f"SUPERSTRUCTURE · {spec['span_label']} · {spec['grade_girder']} / {spec['grade_steel']}", 130, 25, h=1.85, layer="TEXT_NOTE")
    cad_text(msp, f"COVER = {int(spec['cover_mm'])} mm · L={int(spec['L_total'])} · D={int(spec['D'])} mm", 130, 15, h=1.8, layer="TEXT_NOTE")

    # Consultant box (295..470)
    cad_text(msp, "CONSULTANT:", 300, 45, h=1.8, layer="TEXT_NOTE")
    cad_text(msp, spec["consultant"], 382, 31, h=3.4, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)
    cad_text(msp, "CIVIL & BRIDGE ENGINEERING CONSULTANCY · HISAR", 382, 20, h=1.9, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)
    cad_text(msp, "aakalaninfra.com  |  contact@aakalaninfra.com", 382, 14, h=1.8, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)

    # Sign-off grid (470..625)
    for ry in (20, 30, 40):
        cad_line(msp, 470, ry, 625, ry, layer="TABLE_GRID")
    cad_line(msp, 535, 10, 535, 50, layer="TABLE_GRID")
    for lbl, val, y in (("DESIGNED BY", "BRIDGE ENGINEER", 45), ("CHECKED BY", "SR. ENGINEER", 35), ("APPROVED BY", "CONSULTANT", 25), ("SCALE", scale_txt, 15)):
        cad_text(msp, lbl, 475, y, h=1.8, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_LEFT)
        cad_text(msp, val, 542, y, h=1.9, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_LEFT)

    # Drawing Title & Number (625..831)
    cad_line(msp, 625, 22, SHEET_W - 10, 22, layer="TABLE_GRID")
    cad_text(msp, "DRAWING TITLE:", 630, 45, h=1.8, layer="TEXT_NOTE")
    cad_text(msp, sheet_title, 728, 34, h=2.7, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)
    cad_text(msp, f"({spec['span_label']})", 728, 26, h=2.0, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_CENTER)
    cad_text(msp, "DRG. NO.:", 630, 16, h=1.8, layer="TEXT_NOTE", align=TextEntityAlignment.MIDDLE_LEFT)
    cad_text(msp, drg_no, 738, 16, h=2.3, layer="TEXT_TITLE", align=TextEntityAlignment.MIDDLE_CENTER)
