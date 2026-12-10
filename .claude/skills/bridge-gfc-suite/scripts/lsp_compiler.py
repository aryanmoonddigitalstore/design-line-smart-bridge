# -*- coding: utf-8 -*-
"""Universal Strict AutoLISP (.lsp) Evaluator, Semantic Layer & Native Dimension Auditor,
R2018 Colored DXF Exporter, and High-Zoom Dark-Canvas AutoCAD Visual Verifier.

Usage:
    python verify_any_lsp.py "<path/to/sheet.lsp>" "<CMD_NAME>" "<out_preview_dir>"
"""
from __future__ import annotations

import math
import os
import sys
from collections import Counter
import ezdxf
from ezdxf.enums import TextEntityAlignment
try:  # PyMuPDF >= 1.24.3 prints a deprecation warning to stdout on `import fitz`
    import pymupdf as fitz
except ImportError:
    import fitz
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle as MplCircle, Polygon as MplPoly, Arc as MplArc

ACI_DARK_HEX = {
    1:   "#ff2b2b",  # Red (REBAR_MAIN, SECTION_CENTER, SCHEDULE_SHAPES)
    2:   "#ffe600",  # Yellow (REBAR_DOT, BAR_LABELS, VIEW_TITLES)
    3:   "#00ff44",  # Green (CONCRETE)
    4:   "#00f0ff",  # Cyan (DIMENSIONS, SCHEDULE_GRID)
    5:   "#3b82f6",  # Blue (WATER / HFL)
    6:   "#ff38ff",  # Magenta (REBAR_STIRRUP, PT_CABLES)
    7:   "#ffffff",  # White on dark canvas (BORDER, SCHEDULE_TEXT, NOTES, TITLEBLOCK_TEXT)
    8:   "#94a3b8",  # Grey (TITLEBLOCK, CONCRETE_HIDDEN, HATCH)
    9:   "#cbd5e1",  # Light Grey
    30:  "#ff8c1a",  # Orange (REBAR_WEB_SKIN, REBAR_HIDDEN, EARTH)
    40:  "#ffc107",  # Gold/Amber (REBAR_MESH, BEARING)
    92:  "#6ee7b7",  # Spring Green (TEXT_LABELS)
    140: "#38bdf8",  # Azure Blue (CONSULTANT_LOGO)
    200: "#e879f9",  # Violet (PT_DUCT)
    252: "#64748b",  # Slate Hatch
}


class Sym(str):
    pass


class DottedPair:
    def __init__(self, car, cdr):
        self.car = car
        self.cdr = cdr
    def __repr__(self):
        return f"({self.car!r} . {self.cdr!r})"


def tokenize_lisp(src: str):
    tokens = []
    i, n = 0, len(src)
    while i < n:
        c = src[i]
        if c.isspace():
            i += 1
        elif c == ";":
            while i < n and src[i] != "\n":
                i += 1
        elif c in ("(", ")", "'"):
            tokens.append(c)
            i += 1
        elif c == '"':
            i += 1
            buf = []
            while i < n:
                if src[i] == "\\" and i + 1 < n:
                    nxt = src[i + 1]
                    buf.append("\n" if nxt == "n" else nxt)
                    i += 2
                elif src[i] == '"':
                    i += 1
                    break
                else:
                    buf.append(src[i])
                    i += 1
            else:
                raise SyntaxError("Unclosed string literal in .lsp!")
            tokens.append(("STR", "".join(buf)))
        else:
            j = i
            while j < n and (not src[j].isspace()) and src[j] not in ("(", ")", '"', ";"):
                j += 1
            tokens.append(src[i:j])
            i = j
    return tokens


def parse_sexprs(tokens):
    pos, n = 0, len(tokens)

    def parse_one():
        nonlocal pos
        t = tokens[pos]
        pos += 1
        if isinstance(t, tuple) and t[0] == "STR":
            return t[1]
        if t == "'":
            return [Sym("QUOTE"), parse_one()]
        if t == "(":
            items = []
            while pos < n and tokens[pos] != ")":
                if tokens[pos] == ".":
                    pos += 1
                    cdr_val = parse_one()
                    assert tokens[pos] == ")", f"Expected ')' after dotted pair cdr at pos {pos}"
                    pos += 1
                    return DottedPair(items[0], cdr_val)
                items.append(parse_one())
            assert pos < n and tokens[pos] == ")", "Unbalanced '(' in .lsp!"
            pos += 1
            return items
        up = t.upper()
        if up == "NIL":
            return None
        if up == "T":
            return True
        try:
            return int(t)
        except ValueError:
            pass
        try:
            return float(t)
        except ValueError:
            pass
        return Sym(up)

    out = []
    while pos < n:
        out.append(parse_one())
    return out


class LispRuntime:
    def __init__(self):
        self.globals = {"PI": math.pi, "T": True, "NIL": None}
        self.sysvars = {
            "CMDECHO": 1, "OSMODE": 4133, "FILLMODE": 1, "CLAYER": "0",
            "CECOLOR": "BYLAYER", "CELTYPE": "BYLAYER", "LTSCALE": 1.0,
            "DIMLFAC": 1.0, "DIMTXT": 2.15, "DIMASZ": 2.0,
        }
        self.tables = {
            "LTYPE": {"CONTINUOUS": True},
            "LAYER": {"0": {"color": 7, "ltype": "CONTINUOUS", "lw": 25}},
            "STYLE": {"STANDARD": True},
            "DIMSTYLE": {"STANDARD": {"DIMLFAC": 1.0}},
        }
        self.active_dimstyle = "STANDARD"
        self.entities = []
        self.dimensions = []

    def validate_and_store_entmake(self, elist):
        pairs = []
        for item in elist:
            if isinstance(item, DottedPair):
                pairs.append((item.car, item.cdr))
            elif isinstance(item, list) and len(item) >= 2 and isinstance(item[0], int):
                pairs.append((item[0], item[1:]))
            else:
                raise AssertionError(f"Invalid entmake group: {item!r}")
        gmap = {}
        for k, v in pairs:
            gmap.setdefault(k, []).append(v)

        etype = gmap[0][0]
        if etype == "LTYPE":
            self.tables["LTYPE"][gmap[2][0].upper()] = gmap
            return True
        if etype == "STYLE":
            self.tables["STYLE"][gmap[2][0].upper()] = gmap
            return True
        if etype == "LAYER":
            name = gmap[2][0].upper()
            lt = gmap.get(6, ["CONTINUOUS"])[0].upper()
            col = int(gmap.get(62, [7])[0])
            lw = int(gmap.get(370, [25])[0])
            assert lw in (-3, 0, 5, 9, 13, 15, 18, 20, 25, 30, 35, 40, 50, 53, 60, 70), f"Invalid ISO lineweight {lw} on {name}"
            assert lt in self.tables["LTYPE"], f"Layer {name} missing linetype {lt}"
            self.tables["LAYER"][name] = {"color": col, "ltype": lt, "lw": lw}
            return True

        lay = gmap.get(8, ["0"])[0].upper()
        assert lay in self.tables["LAYER"], f"Entity {etype} uses undefined layer {lay}!"
        assert gmap.get(62, [256])[0] == 256, f"Entity {etype} on {lay} is not ByLayer (62 . 256)!"
        if 6 in gmap:
            assert gmap[6][0].upper() in self.tables["LTYPE"]
        if etype == "LWPOLYLINE":
            subs = gmap.get(100, [])
            assert "AcDbEntity" in subs and "AcDbPolyline" in subs
            assert gmap[90][0] == len(gmap[10]), f"LWPOLYLINE vertex count mismatch {gmap[90][0]} != {len(gmap[10])}"
        elif etype == "TEXT":
            ha, va = gmap.get(72, [0])[0], gmap.get(73, [0])[0]
            if ha != 0 or va != 0:
                assert 11 in gmap, "Aligned TEXT must include group 11 point!"
        self.entities.append((etype, lay, gmap))
        return True

    def handle_command(self, args):
        if not args:
            return None
        cmd = str(args[0]).upper()
        if cmd in ("_.DIMSTYLE", "_DIMSTYLE", "DIMSTYLE"):
            sub = str(args[1]).upper()
            sname = str(args[2]).upper()
            if sub == "_S":
                self.tables["DIMSTYLE"][sname] = {
                    "DIMLFAC": float(self.sysvars.get("DIMLFAC", 1.0)),
                    "DIMTXT": float(self.sysvars.get("DIMTXT", 2.15)),
                    "DIMASZ": float(self.sysvars.get("DIMASZ", 2.0)),
                }
                self.active_dimstyle = sname
            elif sub == "_R":
                assert sname in self.tables["DIMSTYLE"], f"Unknown DimStyle {sname}"
                self.active_dimstyle = sname
        elif cmd in ("_.DIMLINEAR", "_DIMLINEAR", "DIMLINEAR", "_.DIMALIGNED", "_DIMALIGNED", "DIMALIGNED"):
            lay = str(self.sysvars.get("CLAYER", "0")).upper()
            assert lay == "DIMENSIONS", f"{cmd} called on wrong layer {lay}!"
            p1, p2 = args[1], args[2]
            rest = args[3:]
            txt_ovr = None
            orient = "_ALIGNED" if "ALIGNED" in cmd else "_H"
            pdim = rest[-1]
            idx = 0
            while idx < len(rest) - 1:
                tok = str(rest[idx]).upper()
                if tok == "_T":
                    txt_ovr = str(rest[idx + 1])
                    idx += 2
                elif tok in ("_H", "_V"):
                    orient = tok
                    idx += 1
                else:
                    idx += 1
            ds_cfg = self.tables["DIMSTYLE"][self.active_dimstyle]
            lfac = ds_cfg["DIMLFAC"]
            if orient == "_H":
                meas = abs(p2[0] - p1[0]) * lfac
            elif orient == "_V":
                meas = abs(p2[1] - p1[1]) * lfac
            else:
                meas = math.hypot(p2[0] - p1[0], p2[1] - p1[1]) * lfac
            disp = txt_ovr if txt_ovr else str(int(round(meas)))
            self.dimensions.append({
                "layer": lay,
                "dimstyle": self.active_dimstyle,
                "orient": orient,
                "p1": p1,
                "p2": p2,
                "pdim": pdim,
                "text": disp,
                "lfac": lfac,
            })
        return None

    def eval(self, expr, env=None):
        if env is None:
            env = {}
        if isinstance(expr, Sym):
            return env[expr] if expr in env else self.globals.get(expr)
        if expr is None or isinstance(expr, (int, float, str, bool, DottedPair)):
            return expr
        if not isinstance(expr, list) or not expr:
            return None

        op, args = expr[0], expr[1:]
        if isinstance(op, Sym):
            if op == "QUOTE":
                return args[0]
            if op == "DEFUN":
                fname = str(args[0]).upper()
                params_raw = args[1] or []
                ap, lp, in_loc = [], [], False
                for p in params_raw:
                    if p == "/":
                        in_loc = True
                    elif in_loc:
                        lp.append(str(p).upper())
                    else:
                        ap.append(str(p).upper())
                target_env = env if fname == "*ERROR*" else self.globals
                target_env[fname] = ("FUNC", ap, lp, args[2:])
                return Sym(fname)
            if op == "LAMBDA":
                ap = [str(p).upper() for p in (args[0] or []) if p != "/"]
                return ("LAMBDA", ap, args[1:], dict(env))
            if op == "SETQ":
                val = None
                for i in range(0, len(args), 2):
                    vn = str(args[i]).upper()
                    val = self.eval(args[i + 1], env)
                    if vn in env:
                        env[vn] = val
                    else:
                        self.globals[vn] = val
                return val
            if op == "IF":
                c = self.eval(args[0], env)
                return self.eval(args[1], env) if (c is not None and c is not False) else (self.eval(args[2], env) if len(args) > 2 else None)
            if op == "COND":
                for cl in args:
                    t = self.eval(cl[0], env)
                    if t is not None and t is not False:
                        r = t
                        for s in cl[1:]:
                            r = self.eval(s, env)
                        return r
                return None
            if op == "PROGN":
                r = None
                for s in args:
                    r = self.eval(s, env)
                return r
            if op == "WHILE":
                r = None
                guard = 0
                while True:
                    guard += 1
                    assert guard < 200000, "Infinite WHILE loop in .lsp!"
                    c = self.eval(args[0], env)
                    if c is None or c is False:
                        break
                    for s in args[1:]:
                        r = self.eval(s, env)
                return r
            if op == "REPEAT":
                cnt = int(self.eval(args[0], env) or 0)
                r = None
                for _ in range(cnt):
                    for s in args[1:]:
                        r = self.eval(s, env)
                return r
            if op == "FOREACH":
                vn = str(args[0]).upper()
                seq = self.eval(args[1], env) or []
                r = None
                senv = dict(env)
                for it in seq:
                    senv[vn] = it
                    for s in args[2:]:
                        r = self.eval(s, senv)
                for k in env:
                    env[k] = senv[k]
                return r
            if op == "AND":
                for a in args:
                    v = self.eval(a, env)
                    if v is None or v is False:
                        return None
                return True
            if op == "OR":
                for a in args:
                    v = self.eval(a, env)
                    if v is not None and v is not False:
                        return True
                return None

        ev_args = [self.eval(a, env) for a in args]
        fn = self.eval(op, env) if not isinstance(op, Sym) else (env.get(op) or self.globals.get(op))
        if isinstance(fn, tuple) and fn[0] == "FUNC":
            _, ap, lp, body = fn
            fenv = {k: v for k, v in zip(ap, ev_args)}
            for loc in lp:
                fenv[loc] = None
            r = None
            for s in body:
                r = self.eval(s, fenv)
            return r
        if isinstance(fn, tuple) and fn[0] == "LAMBDA":
            _, ap, body, clos = fn
            fenv = dict(clos)
            for k, v in zip(ap, ev_args):
                fenv[k] = v
            r = None
            for s in body:
                r = self.eval(s, fenv)
            return r

        name = str(op).upper()
        if name == "+": return sum(ev_args)
        if name == "-": return -ev_args[0] if len(ev_args) == 1 else ev_args[0] - sum(ev_args[1:])
        if name == "*":
            p = 1
            for x in ev_args: p *= x
            return p
        if name == "/":
            r = ev_args[0]
            for x in ev_args[1:]:
                r = r / x if (isinstance(r, float) or isinstance(x, float)) else int(r // x)
            return r
        if name == "1+": return ev_args[0] + 1
        if name == "1-": return ev_args[0] - 1
        if name == "REM": return ev_args[0] % ev_args[1]
        if name == "ABS": return abs(ev_args[0])
        if name == "SQRT": return math.sqrt(ev_args[0])
        if name == "SIN": return math.sin(ev_args[0])
        if name == "COS": return math.cos(ev_args[0])
        if name == "ATAN": return math.atan2(ev_args[0], ev_args[1]) if len(ev_args) > 1 else math.atan(ev_args[0])
        if name == "EXPT": return ev_args[0] ** ev_args[1]
        if name == "MIN": return min(ev_args)
        if name == "MAX": return max(ev_args)
        if name == "FIX": return int(ev_args[0])
        if name == "FLOAT": return float(ev_args[0])
        if name == "ITOA": return str(int(ev_args[0]))
        if name == "RTOS":
            prec = int(ev_args[2]) if len(ev_args) > 2 else 2
            return f"{float(ev_args[0]):.{prec}f}"
        if name == "STRCASE": return str(ev_args[0]).lower() if (len(ev_args) > 1 and ev_args[1]) else str(ev_args[0]).upper()
        if name == "SUBSTR":
            s = str(ev_args[0])
            st = max(0, int(ev_args[1]) - 1)
            return s[st:st + int(ev_args[2])] if len(ev_args) > 2 else s[st:]
        if name == "WCMATCH": return True
        if name in ("=", "EQUAL", "EQ"): return True if ev_args[0] == ev_args[1] else None
        if name == "/=": return True if ev_args[0] != ev_args[1] else None
        if name == "<": return True if ev_args[0] < ev_args[1] else None
        if name == "<=": return True if ev_args[0] <= ev_args[1] else None
        if name == ">": return True if ev_args[0] > ev_args[1] else None
        if name == ">=": return True if ev_args[0] >= ev_args[1] else None
        if name in ("NOT", "NULL"): return True if (ev_args[0] is None or ev_args[0] is False or ev_args[0] == []) else None
        if name == "LIST": return list(ev_args)
        if name == "CONS":
            if isinstance(ev_args[1], list): return [ev_args[0]] + ev_args[1]
            if ev_args[1] is None: return [ev_args[0]]
            return DottedPair(ev_args[0], ev_args[1])
        if name == "APPEND":
            out = []
            for l in ev_args:
                if l: out.extend(l)
            return out
        if name == "REVERSE": return list(reversed(ev_args[0] or []))
        if name == "NTH": return (ev_args[1] or [])[int(ev_args[0])]
        if name == "ASSOC":
            key = ev_args[0]
            for pair in (ev_args[1] or []):
                if isinstance(pair, DottedPair) and pair.car == key:
                    return pair
                if isinstance(pair, list) and pair and pair[0] == key:
                    return pair
            return None
        if name == "CAR": return ev_args[0].car if isinstance(ev_args[0], DottedPair) else ev_args[0][0]
        if name == "CDR": return ev_args[0].cdr if isinstance(ev_args[0], DottedPair) else ev_args[0][1:]
        if name == "CADR": return ev_args[0][1]
        if name == "CADDR": return ev_args[0][2]
        if name == "CADDDR": return ev_args[0][3]
        if name == "LENGTH": return len(ev_args[0] or [])
        if name == "STRLEN": return len(str(ev_args[0]))
        if name == "STRCAT": return "".join(str(x) for x in ev_args)
        if name == "POLAR":
            pt, ang, dist = ev_args[0], float(ev_args[1]), float(ev_args[2])
            return [pt[0] + dist * math.cos(ang), pt[1] + dist * math.sin(ang), 0.0]
        if name == "DISTANCE":
            p1, p2 = ev_args[0], ev_args[1]
            return math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        if name == "ANGLE":
            p1, p2 = ev_args[0], ev_args[1]
            return math.atan2(p2[1] - p1[1], p2[0] - p1[0])
        if name == "MAPCAR":
            f_in, seq = ev_args[0], ev_args[1] or []
            lam = self.eval(f_in, env) if (isinstance(f_in, list) and str(f_in[0]).upper() == "LAMBDA") else f_in
            out = []
            for it in seq:
                _, ap, body, clos = lam
                fenv = dict(clos); fenv[ap[0]] = it
                r = None
                for s in body: r = self.eval(s, fenv)
                out.append(r)
            return out
        if name == "GETVAR": return self.sysvars.get(str(ev_args[0]).upper(), 0)
        if name == "SETVAR":
            self.sysvars[str(ev_args[0]).upper()] = ev_args[1]
            return ev_args[1]
        if name == "TBLSEARCH":
            return self.tables.get(str(ev_args[0]).upper(), {}).get(str(ev_args[1]).upper())
        if name == "ENTMAKE": return self.validate_and_store_entmake(ev_args[0])
        if name == "COMMAND": return self.handle_command(ev_args)
        if name in ("PRINC", "PRINT", "TERPRI", "VL-LOAD-COM"): return None
        raise NameError(f"Unknown AutoLISP function: {name}")


def _draw_dim_arrow(ax, tip_x: float, tip_y: float, dir_x: float, dir_y: float, col: str, alen: float = 1.85, awid: float = 0.56):
    """Draw a crisp filled narrow CAD arrowhead pointing to (tip_x, tip_y) along unit vector (dir_x, dir_y)."""
    bx = tip_x - dir_x * alen
    by = tip_y - dir_y * alen
    px, py = -dir_y * (0.5 * awid), dir_x * (0.5 * awid)
    ax.add_patch(
        MplPoly(
            [(tip_x, tip_y), (bx + px, by + py), (bx - px, by - py)],
            closed=True,
            facecolor=col,
            edgecolor=col,
            linewidth=0.15,
            zorder=7,
        )
    )


def _render_cad_figure(rt: LispRuntime, pdf_path: str, png_path: str | None, white_plot: bool = False):
    bg = "#ffffff" if white_plot else "#11161d"
    sheet_w = float(rt.globals.get("*DL_SHEET_W*") or 841.0)
    sheet_h = float(rt.globals.get("*DL_SHEET_H*") or 594.0)
    fig, ax = plt.subplots(figsize=(sheet_w / 25.4, sheet_h / 25.4), dpi=200)
    fig.patch.set_facecolor(bg)
    ax.set_facecolor(bg)
    ax.set_position([0, 0, 1, 1])
    ax.set_xlim(0, sheet_w)
    ax.set_ylim(0, sheet_h)
    ax.set_aspect("equal")
    ax.axis("off")

    pt_per_001mm = 72.0 / 2540.0

    def layer_color_and_lw(lay: str, meta: dict):
        lw_pt = max(0.24, meta["lw"] * pt_per_001mm)
        if not white_plot:
            return ACI_DARK_HEX.get(meta["color"], "#ffffff"), max(0.42, lw_pt)
        if lay in ("HATCH", "EARTH_FILTER"):
            return "#2b2b2b", max(0.22, lw_pt * 0.85)
        if lay in ("SECTION_CENTER",):
            return "#1a1a1a", max(0.26, lw_pt * 0.90)
        if lay in ("DIMENSIONS",):
            return "#000000", max(0.30, lw_pt * 0.90)
        return "#000000", lw_pt

    for etype, lay, gmap in rt.entities:
        meta = rt.tables["LAYER"][lay]
        col, lw = layer_color_and_lw(lay, meta)
        lt_raw = gmap.get(6, [meta["ltype"]])[0].upper()
        ls = (0, (4.5, 2.4)) if lt_raw == "DASHED" else ((0, (9.0, 2.2, 1.4, 2.2)) if lt_raw == "CENTER" else "-")

        if etype == "LINE":
            p1, p2 = gmap[10][0], gmap[11][0]
            ax.plot([p1[0], p2[0]], [p1[1], p2[1]], color=col, linewidth=lw, linestyle=ls, solid_capstyle="round")
        elif etype == "LWPOLYLINE":
            closed = bool(gmap.get(70, [0])[0] & 1)
            cwid = gmap.get(43, [0.0])[0]
            pts = gmap[10]
            bulges = gmap.get(42, [])
            if closed and len(pts) == 2 and len(bulges) == 2 and cwid > 0:
                cx, cy = 0.5 * (pts[0][0] + pts[1][0]), 0.5 * (pts[0][1] + pts[1][1])
                ax.add_patch(MplCircle((cx, cy), radius=cwid, facecolor=col, edgecolor="none", zorder=6))
            else:
                xy = [(p[0], p[1]) for p in pts]
                xs = [p[0] for p in xy] + ([xy[0][0]] if closed else [])
                ys = [p[1] for p in xy] + ([xy[0][1]] if closed else [])
                lw_use = max(lw, cwid * 2.83465) if cwid > 0 else lw
                ax.plot(xs, ys, color=col, linewidth=lw_use, linestyle=ls, solid_joinstyle="miter", solid_capstyle="round")
        elif etype == "CIRCLE":
            c, r = gmap[10][0], gmap[40][0]
            ax.add_patch(MplCircle((c[0], c[1]), radius=r, fill=False, edgecolor=col, linewidth=lw))
        elif etype == "ARC":
            c, r = gmap[10][0], gmap[40][0]
            a1, a2 = math.degrees(gmap[50][0]), math.degrees(gmap[51][0])
            if a2 < a1:
                a2 += 360.0
            ax.add_patch(MplArc((c[0], c[1]), 2 * r, 2 * r, angle=0.0, theta1=a1, theta2=a2, edgecolor=col, linewidth=lw))
        elif etype == "SOLID":
            p1, p2, p3, p4 = gmap[10][0], gmap[11][0], gmap[12][0], gmap[13][0]
            ax.add_patch(MplPoly([(p1[0], p1[1]), (p2[0], p2[1]), (p3[0], p3[1]), (p4[0], p4[1])], closed=True, facecolor=col, edgecolor=col, linewidth=0.15))
        elif etype == "TEXT":
            p = gmap.get(11, gmap[10])[0]
            h = gmap[40][0]
            rot = math.degrees(gmap.get(50, [0.0])[0])
            raw_txt = str(gmap[1][0])
            disp_txt = raw_txt.replace("%%c", "Ø").replace("%%C", "Ø").replace("%%d", "°").replace("%%p", "±")
            ha_code, va_code = gmap.get(72, [0])[0], gmap.get(73, [0])[0]
            mpl_ha = "center" if ha_code == 1 else ("right" if ha_code == 2 else "left")
            mpl_va = "center" if va_code == 2 else ("top" if va_code == 3 else "baseline")
            ax.text(
                p[0], p[1], disp_txt,
                fontsize=h * (72.0 / 25.4) / 0.72,
                color=col,
                rotation=rot,
                ha=mpl_ha,
                va=mpl_va,
                family="sans-serif",
                rotation_mode="anchor",
            )

    dim_col = "#000000" if white_plot else ACI_DARK_HEX[4]
    dim_lw = 0.34 if white_plot else 0.48
    alen = 1.75
    for d in rt.dimensions:
        p1, p2, pd, txt = d["p1"], d["p2"], d["pdim"], d["text"]
        if d["orient"] == "_H":
            x1, x2, yd = p1[0], p2[0], pd[1]
            if x1 > x2:
                x1, x2 = x2, x1
                p1, p2 = p2, p1
            span = x2 - x1
            s1 = 1.0 if yd >= p1[1] else -1.0
            s2 = 1.0 if yd >= p2[1] else -1.0
            ax.plot([x1, x1], [p1[1] + 0.55 * s1, yd + 1.05 * s1], color=dim_col, linewidth=dim_lw)
            ax.plot([x2, x2], [p2[1] + 0.55 * s2, yd + 1.05 * s2], color=dim_col, linewidth=dim_lw)
            if span >= 4.0 * alen:
                ax.plot([x1, x2], [yd, yd], color=dim_col, linewidth=dim_lw)
                _draw_dim_arrow(ax, x1, yd, -1.0, 0.0, dim_col, alen=alen)
                _draw_dim_arrow(ax, x2, yd, 1.0, 0.0, dim_col, alen=alen)
            else:
                ax.plot([x1 - 2.6 * alen, x2 + 2.6 * alen], [yd, yd], color=dim_col, linewidth=dim_lw)
                if span > 0.05:
                    _draw_dim_arrow(ax, x1, yd, 1.0, 0.0, dim_col, alen=min(alen, 1.35), awid=0.46)
                    _draw_dim_arrow(ax, x2, yd, -1.0, 0.0, dim_col, alen=min(alen, 1.35), awid=0.46)
            ax.text(0.5 * (x1 + x2), yd + 0.52, txt, fontsize=1.92 * (72.0 / 25.4) / 0.72, color=dim_col, ha="center", va="baseline")
        elif d["orient"] == "_V":
            y1, y2, xd = p1[1], p2[1], pd[0]
            if y1 > y2:
                y1, y2 = y2, y1
                p1, p2 = p2, p1
            span = y2 - y1
            s1 = 1.0 if xd >= p1[0] else -1.0
            s2 = 1.0 if xd >= p2[0] else -1.0
            ax.plot([p1[0] + 0.55 * s1, xd + 1.05 * s1], [y1, y1], color=dim_col, linewidth=dim_lw)
            ax.plot([p2[0] + 0.55 * s2, xd + 1.05 * s2], [y2, y2], color=dim_col, linewidth=dim_lw)
            if span >= 4.0 * alen:
                ax.plot([xd, xd], [y1, y2], color=dim_col, linewidth=dim_lw)
                _draw_dim_arrow(ax, xd, y1, 0.0, -1.0, dim_col, alen=alen)
                _draw_dim_arrow(ax, xd, y2, 0.0, 1.0, dim_col, alen=alen)
            else:
                ax.plot([xd, xd], [y1 - 2.6 * alen, y2 + 2.6 * alen], color=dim_col, linewidth=dim_lw)
                if span > 0.05:
                    _draw_dim_arrow(ax, xd, y1, 0.0, 1.0, dim_col, alen=min(alen, 1.35), awid=0.46)
                    _draw_dim_arrow(ax, xd, y2, 0.0, -1.0, dim_col, alen=min(alen, 1.35), awid=0.46)
            ax.text(xd - 0.52, 0.5 * (y1 + y2), txt, fontsize=1.92 * (72.0 / 25.4) / 0.72, color=dim_col, rotation=90.0, ha="center", va="baseline", rotation_mode="anchor")
        else:
            ang = math.degrees(math.atan2(p2[1] - p1[1], p2[0] - p1[0]))
            ax.plot([p1[0], pd[0]], [p1[1], pd[1]], color=dim_col, linewidth=dim_lw)
            ax.plot([p2[0], pd[0]], [p2[1], pd[1]], color=dim_col, linewidth=dim_lw)
            ax.plot([p1[0], p2[0]], [p1[1], p2[1]], color=dim_col, linewidth=dim_lw)
            ax.text(pd[0], pd[1], txt, fontsize=1.92 * (72.0 / 25.4) / 0.72, color=dim_col, rotation=ang, ha="center", va="baseline")

    fig.savefig(pdf_path, format="pdf", facecolor=bg)
    if png_path:
        fig.savefig(png_path, dpi=180, facecolor=bg)
    plt.close(fig)


def verify_and_render(lsp_path: str, cmd_name: str, out_dir: str) -> dict:
    os.makedirs(out_dir, exist_ok=True)
    with open(lsp_path, "r", encoding="utf-8") as f:
        src = f.read()

    assert "c:DLSD" in src or "C:DLSD" in src, "Must define universal shortcut (defun c:DLSD () ...)!"
    assert "(princ" in src[-450:].lower(), "Must include APPLOAD command banner at tail of .lsp!"

    rt = LispRuntime()
    for ex in parse_sexprs(tokenize_lisp(src)):
        rt.eval(ex)
    fn_sym = cmd_name.upper() if cmd_name.upper().startswith("C:") else f"C:{cmd_name.upper()}"
    assert fn_sym in rt.globals, f"Command {fn_sym} not defined in {lsp_path}!"
    rt.eval([Sym(fn_sym)])

    counts = Counter(lay for _, lay, _ in rt.entities)
    counts["DIMENSIONS"] += len(rt.dimensions)
    assert "DL_TEXT" not in rt.tables["LAYER"], "Generic DL_TEXT layer is forbidden!"
    assert len(rt.entities) >= 80, f"Too few entities ({len(rt.entities)}) in {lsp_path}!"
    assert len(rt.dimensions) >= 4 or counts.get("DIMENSIONS", 0) >= 4, f"Missing DIMENSIONS in {lsp_path}!"

    doc = ezdxf.new("R2013", setup=True)
    msp = doc.modelspace()
    doc.linetypes.add("DASHED2", pattern=[3.0, 2.0, -1.0])
    doc.linetypes.add("CENTER2", pattern=[8.0, 4.5, -1.0, 1.5, -1.0])

    for lname, meta in rt.tables["LAYER"].items():
        if lname != "0" and lname not in doc.layers:
            lt_use = "DASHED2" if meta["ltype"] == "DASHED" else ("CENTER2" if meta["ltype"] == "CENTER" else "CONTINUOUS")
            doc.layers.add(lname, color=meta["color"], linetype=lt_use, lineweight=meta["lw"])

    for sname, scfg in rt.tables["DIMSTYLE"].items():
        if sname not in doc.dimstyles:
            ds = doc.dimstyles.new(sname)
            ds.dxf.dimlfac = scfg["DIMLFAC"]
            ds.dxf.dimtxt = scfg.get("DIMTXT", 2.15)
            ds.dxf.dimasz = scfg.get("DIMASZ", 2.0)
            ds.dxf.dimexe = 1.1
            ds.dxf.dimexo = 0.6
            ds.dxf.dimgap = 0.55
            ds.dxf.dimtad = 1
            ds.dxf.dimtih = 0
            ds.dxf.dimtoh = 0
            ds.dxf.dimdec = 0
            ds.dxf.dimclrd = 256
            ds.dxf.dimclre = 256
            ds.dxf.dimclrt = 256

    for etype, lay, gmap in rt.entities:
        meta = rt.tables["LAYER"][lay]
        lt_raw = gmap.get(6, [meta["ltype"]])[0].upper()
        dxf_lt = "DASHED2" if lt_raw == "DASHED" else ("CENTER2" if lt_raw == "CENTER" else "BYLAYER")

        if etype == "LINE":
            p1, p2 = gmap[10][0], gmap[11][0]
            msp.add_line((p1[0], p1[1]), (p2[0], p2[1]), dxfattribs={"layer": lay, "linetype": dxf_lt})
        elif etype == "LWPOLYLINE":
            closed = bool(gmap.get(70, [0])[0] & 1)
            cwid = gmap.get(43, [0.0])[0]
            pts = gmap[10]
            bulges = gmap.get(42, [])
            if closed and len(pts) == 2 and len(bulges) == 2 and cwid > 0:
                msp.add_lwpolyline([(pts[0][0], pts[0][1], cwid, cwid, 1.0), (pts[1][0], pts[1][1], cwid, cwid, 1.0)], format="xyseb", close=True, dxfattribs={"layer": lay})
            else:
                xy = [(p[0], p[1]) for p in pts]
                msp.add_lwpolyline(xy, close=closed, dxfattribs={"layer": lay})
        elif etype == "CIRCLE":
            c, r = gmap[10][0], gmap[40][0]
            msp.add_circle((c[0], c[1]), r, dxfattribs={"layer": lay})
        elif etype == "ARC":
            c, r = gmap[10][0], gmap[40][0]
            a1, a2 = math.degrees(gmap[50][0]), math.degrees(gmap[51][0])
            msp.add_arc((c[0], c[1]), r, a1, a2, dxfattribs={"layer": lay})
        elif etype == "SOLID":
            p1, p2, p3, p4 = gmap[10][0], gmap[11][0], gmap[12][0], gmap[13][0]
            msp.add_solid([(p1[0], p1[1]), (p2[0], p2[1]), (p3[0], p3[1]), (p4[0], p4[1])], dxfattribs={"layer": lay})
        elif etype == "TEXT":
            p = gmap.get(11, gmap[10])[0]
            h = gmap[40][0]
            rot = math.degrees(gmap.get(50, [0.0])[0])
            raw_txt = str(gmap[1][0])
            ha_code, va_code = gmap.get(72, [0])[0], gmap.get(73, [0])[0]
            t_ent = msp.add_text(raw_txt, dxfattribs={"layer": lay, "height": h, "rotation": rot})
            align_enum = TextEntityAlignment.LEFT
            if ha_code == 1 and va_code == 2: align_enum = TextEntityAlignment.MIDDLE_CENTER
            elif ha_code == 1: align_enum = TextEntityAlignment.CENTER
            elif ha_code == 0 and va_code == 2: align_enum = TextEntityAlignment.MIDDLE_LEFT
            elif ha_code == 2 and va_code == 2: align_enum = TextEntityAlignment.MIDDLE_RIGHT
            elif ha_code == 2: align_enum = TextEntityAlignment.RIGHT
            t_ent.set_placement((p[0], p[1]), align=align_enum)

    for d in rt.dimensions:
        p1, p2, pd, txt = d["p1"], d["p2"], d["pdim"], d["text"]
        if d["orient"] == "_ALIGNED":
            ang = math.degrees(math.atan2(p2[1] - p1[1], p2[0] - p1[0]))
        else:
            ang = 0.0 if d["orient"] == "_H" else 90.0
        dim_obj = msp.add_linear_dim(
            base=(pd[0], pd[1]),
            p1=(p1[0], p1[1]),
            p2=(p2[0], p2[1]),
            angle=ang,
            dimstyle=d["dimstyle"],
            override={"dimtxt": 2.0, "dimasz": 1.8},
            text=txt if any(ch.isalpha() or ch in "()@x×=" for ch in txt) else "<>",
            dxfattribs={"layer": "DIMENSIONS"},
        )
        dim_obj.render()

    stem = os.path.splitext(os.path.basename(lsp_path))[0]
    dxf_out = os.path.join(out_dir, f"{stem}.dxf")
    pdf_out = os.path.join(out_dir, f"{stem}_AUTOCAD_PREVIEW.pdf")
    png_out = os.path.join(out_dir, f"{stem}_AUTOCAD_PREVIEW.png")
    wpdf_out = os.path.join(out_dir, f"{stem}_WHITE_PLOT.pdf")
    wpng_out = os.path.join(out_dir, f"{stem}_WHITE_PLOT.png")

    try:
        doc.saveas(dxf_out)
    except PermissionError:
        dxf_out = os.path.join(out_dir, f"{stem}_UPDATED.dxf")
        doc.saveas(dxf_out)
    try:
        _render_cad_figure(rt, pdf_out, png_out, white_plot=False)
    except PermissionError:
        pdf_out = os.path.join(out_dir, f"{stem}_AUTOCAD_PREVIEW_UPDATED.pdf")
        png_out = os.path.join(out_dir, f"{stem}_AUTOCAD_PREVIEW_UPDATED.png")
        _render_cad_figure(rt, pdf_out, png_out, white_plot=False)
    try:
        _render_cad_figure(rt, wpdf_out, wpng_out, white_plot=True)
    except PermissionError:
        wpdf_out = os.path.join(out_dir, f"{stem}_WHITE_PLOT_UPDATED.pdf")
        wpng_out = os.path.join(out_dir, f"{stem}_WHITE_PLOT_UPDATED.png")
        _render_cad_figure(rt, wpdf_out, wpng_out, white_plot=True)

    aud = doc.audit()
    assert len(aud.errors) == 0, f"DXF audit errors on {stem}: {aud.errors}"

    print(f"[PASS] {stem} | cmd={fn_sym} | entities={len(rt.entities)} | dims={len(rt.dimensions)} | dxf_errors=0 | white_pdf={wpdf_out}")
    return {
        "entities": len(rt.entities),
        "dims": len(rt.dimensions),
        "dxf_errors": len(aud.errors),
        "layers": dict(counts),
        "dxf_path": dxf_out,
        "white_pdf": wpdf_out,
        "white_png": wpng_out,
    }


if __name__ == "__main__":
    verify_and_render(sys.argv[1], sys.argv[2], sys.argv[3])
