# -*- coding: utf-8 -*-
"""Bidirectional Parametric AutoLISP (`.lsp`) Engine for PSC I-Beam / L-Girder (`K-120`, `v6.37.0`).

Implements the Hybrid Declarative + Executable `DL-SD AutoLISP (.lsp)` standard:
  1. `generate_psci_parametric_lsp(payload)` -> Produces a complete, self-contained AutoCAD `.lsp`
     containing BOTH:
       • Top S-Expression Rule Header (`*DL_META*`, `*DL_PARAMS*`, `*DL_BARS*`) for 100% lossless
         machine re-import, `Auto` mode competition, and MIDAS `Dia / Spacing` optimization; AND
       • Executable AutoCAD `entmake` + `_.DIMLINEAR` program (`c:LGIRDER` / `c:DLSD`) with
         21 semantic ACI-colored layers (`CONCRETE`, `REBAR_MAIN`, `REBAR_WEB_SKIN`, `REBAR_STIRRUP`,
         `REBAR_DOT`, `REBAR_MESH`, `DIMENSIONS`, `BAR_LABELS`, `TEXT_LABELS`, `SECTION_CENTER`,
         `VIEW_TITLES`, `SCHEDULE_GRID/TEXT/SHAPES`, `NOTES`, `BORDER`, `TITLEBLOCK*`, `CONSULTANT_LOGO`).
  2. `parse_imported_lsp_to_template(lsp_text, filename)` -> Safe pure-Python S-expression parser &
     sandboxed evaluator that imports BOTH `DL-SD` parametric `.lsp` files AND standalone AutoCAD
     L-Girder `.lsp` scripts (such as `REINFORCEMENT_DETAILS_45m_L_GIRDER.lsp`) into a validated
     Custom `psci_girder` Rebar Template (`studioState.layers`, `sprayGroups`, `params`, `cover`).
  3. `execute_and_compile_lsp(lsp_text, theme)` -> Executes `.lsp` in the deterministic `LispRuntime`,
     verifies 21-layer `ByLayer` purity, and compiles:
       • R2018 AutoCAD `.dxf` (with real associative `DIMENSION` entities & `0` audit errors)
       • Instant pure-vector `.svg` (`dark` AutoCAD Modelspace `#11161d` or `light` White Print)
       • Vector A1 `.pdf`
"""
from __future__ import annotations

import html
import io
import math
import re
import uuid
from collections import Counter
from typing import Any

import ezdxf
from ezdxf.enums import TextEntityAlignment

from app.rebar_builtin_catalog import COMPONENT_DEFAULT_PARAMS, get_default_builtin_for_component
from app.rebar_spec_v2 import nearest_dia, normalize_shape
from app.rebar_spray_engine import compile_layers_to_spray_groups, evaluate_spray_groups_3d

# AutoCAD Dark Modelspace ACI Palette
ACI_DARK_HEX: dict[int, str] = {
    1: "#ff2b2b",    # Red (REBAR_MAIN, SECTION_CENTER, SCHEDULE_SHAPES)
    2: "#ffe600",    # Yellow (REBAR_DOT, BAR_LABELS, VIEW_TITLES)
    3: "#00ff44",    # Green (CONCRETE)
    4: "#00f0ff",    # Cyan (DIMENSIONS, SCHEDULE_GRID)
    5: "#3b82f6",    # Blue
    6: "#ff38ff",    # Magenta (REBAR_STIRRUP, PT_CABLES)
    7: "#ffffff",    # White (BORDER, SCHEDULE_TEXT, NOTES, TITLEBLOCK_TEXT)
    8: "#94a3b8",    # Grey (TITLEBLOCK, CONCRETE_HIDDEN, HATCH)
    9: "#cbd5e1",    # Light Grey
    30: "#ff8c1a",   # Orange (REBAR_WEB_SKIN, REBAR_HIDDEN, EARTH_FILTER)
    40: "#ffc107",   # Gold/Amber (REBAR_MESH, BEARING_STOPPER)
    92: "#6ee7b7",   # Spring Green (TEXT_LABELS)
    140: "#38bdf8",  # Azure Blue (CONSULTANT_LOGO)
    200: "#e879f9",  # Violet (PT_DUCT)
    252: "#64748b",  # Fine Hatch Grey
}

# Crisp White-Sheet Print Palette (high-contrast plotting equivalents)
ACI_LIGHT_HEX: dict[int, str] = {
    1: "#dc2626",    # Red
    2: "#b45309",    # Dark Amber/Gold (readable on white!)
    3: "#15803d",    # Structural Green
    4: "#0369a1",    # Deep Cyan
    5: "#1d4ed8",    # Royal Blue
    6: "#a21caf",    # Deep Magenta
    7: "#0f172a",    # Ink Black
    8: "#475569",    # Slate Grey
    9: "#64748b",    # Mid Slate
    30: "#c2410c",   # Burnt Orange
    40: "#a16207",   # Deep Gold
    92: "#047857",   # Deep Emerald
    140: "#0284c7",  # Consultant Azure
    200: "#7e22ce",  # Deep Violet
    252: "#64748b",  # Fine Hatch Slate
}


class Sym(str):
    """AutoLISP symbol token."""


class DottedPair:
    """AutoLISP `(car . cdr)` cons pair."""

    def __init__(self, car: Any, cdr: Any) -> None:
        self.car = car
        self.cdr = cdr

    def __repr__(self) -> str:
        return f"({self.car!r} . {self.cdr!r})"


def tokenize_lisp(src: str) -> list[Any]:
    tokens: list[Any] = []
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
            buf: list[str] = []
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
                raise ValueError("Unclosed string literal in AutoLISP (.lsp) file.")
            tokens.append(("STR", "".join(buf)))
        else:
            j = i
            while j < n and (not src[j].isspace()) and src[j] not in ("(", ")", '"', ";"):
                j += 1
            tokens.append(src[i:j])
            i = j
    return tokens


def parse_sexprs(tokens: list[Any]) -> list[Any]:
    pos, n = 0, len(tokens)

    def parse_one() -> Any:
        nonlocal pos
        if pos >= n:
            raise ValueError("Unexpected end of AutoLISP (.lsp) tokens.")
        t = tokens[pos]
        pos += 1
        if isinstance(t, tuple) and t[0] == "STR":
            return t[1]
        if t == "'":
            return [Sym("QUOTE"), parse_one()]
        if t == "(":
            items: list[Any] = []
            while pos < n and tokens[pos] != ")":
                if tokens[pos] == ".":
                    pos += 1
                    cdr_val = parse_one()
                    if pos >= n or tokens[pos] != ")":
                        raise ValueError("Expected ')' after dotted pair in .lsp.")
                    pos += 1
                    if not items:
                        raise ValueError("Invalid dotted pair without car in .lsp.")
                    return DottedPair(items[0], cdr_val)
                items.append(parse_one())
            if pos >= n or tokens[pos] != ")":
                raise ValueError("Unbalanced '(' in AutoLISP (.lsp) file.")
            pos += 1
            return items
        up = str(t).upper()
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

    out: list[Any] = []
    while pos < n:
        out.append(parse_one())
    return out


class LispRuntime:
    """Deterministic, sandboxed pure-Python AutoLISP evaluator for `entmake` + `_.DIMLINEAR`."""

    def __init__(self, max_steps: int = 4_000_000) -> None:
        self.max_steps = max_steps
        self.steps = 0
        self.globals: dict[str, Any] = {"PI": math.pi, "T": True, "NIL": None}
        self.sysvars: dict[str, Any] = {
            "CMDECHO": 1, "OSMODE": 4133, "FILLMODE": 1, "CLAYER": "0",
            "CECOLOR": "BYLAYER", "CELTYPE": "BYLAYER", "LTSCALE": 1.0,
            "DIMLFAC": 1.0, "DIMTXT": 2.15, "DIMASZ": 2.0,
        }
        self.tables: dict[str, dict[str, Any]] = {
            "LTYPE": {"CONTINUOUS": True},
            "LAYER": {"0": {"color": 7, "ltype": "CONTINUOUS", "lw": 25}},
            "STYLE": {"STANDARD": True},
            "DIMSTYLE": {"STANDARD": {"DIMLFAC": 1.0}},
        }
        self.active_dimstyle = "STANDARD"
        self.entities: list[tuple[str, str, dict[int, list[Any]]]] = []
        self.dimensions: list[dict[str, Any]] = []

    def _tick(self) -> None:
        self.steps += 1
        if self.steps > self.max_steps:
            raise RuntimeError("AutoLISP execution step limit exceeded.")

    def validate_and_store_entmake(self, elist: list[Any]) -> bool:
        pairs: list[tuple[int, Any]] = []
        for item in elist or []:
            if isinstance(item, DottedPair):
                pairs.append((int(item.car), item.cdr))
            elif isinstance(item, list) and len(item) >= 2 and isinstance(item[0], int):
                pairs.append((int(item[0]), item[1:]))
            else:
                raise ValueError(f"Invalid entmake DXF group in .lsp: {item!r}")
        gmap: dict[int, list[Any]] = {}
        for k, v in pairs:
            gmap.setdefault(k, []).append(v)

        etype = str(gmap[0][0]).upper()
        if etype == "LTYPE":
            self.tables["LTYPE"][str(gmap[2][0]).upper()] = gmap
            return True
        if etype == "STYLE":
            self.tables["STYLE"][str(gmap[2][0]).upper()] = gmap
            return True
        if etype == "LAYER":
            name = str(gmap[2][0]).upper()
            lt = str(gmap.get(6, ["CONTINUOUS"])[0]).upper()
            col = int(gmap.get(62, [7])[0])
            lw = int(gmap.get(370, [25])[0])
            if lt not in self.tables["LTYPE"]:
                self.tables["LTYPE"][lt] = True
            self.tables["LAYER"][name] = {"color": col, "ltype": lt, "lw": lw}
            return True

        lay = str(gmap.get(8, ["0"])[0]).upper()
        if lay not in self.tables["LAYER"]:
            self.tables["LAYER"][lay] = {"color": 7, "ltype": "CONTINUOUS", "lw": 20}
        self.entities.append((etype, lay, gmap))
        return True

    def handle_command(self, args: list[Any]) -> None:
        if not args:
            return None
        cmd = str(args[0]).upper()
        if cmd in ("_.LAYER", "_LAYER", "LAYER"):
            return None
        if cmd in ("_.DIMSTYLE", "_DIMSTYLE", "DIMSTYLE"):
            if len(args) >= 3:
                sub = str(args[1]).upper()
                sname = str(args[2]).upper()
                if sub == "_S":
                    self.tables["DIMSTYLE"][sname] = {
                        "DIMLFAC": float(self.sysvars.get("DIMLFAC", 1.0)),
                        "DIMTXT": float(self.sysvars.get("DIMTXT", 2.15)),
                        "DIMASZ": float(self.sysvars.get("DIMASZ", 2.0)),
                    }
                    self.active_dimstyle = sname
                elif sub == "_R" and sname in self.tables["DIMSTYLE"]:
                    self.active_dimstyle = sname
        elif cmd in ("_.DIMLINEAR", "_DIMLINEAR", "DIMLINEAR", "_.DIMALIGNED", "_DIMALIGNED", "DIMALIGNED"):
            lay = str(self.sysvars.get("CLAYER", "DIMENSIONS")).upper()
            p1, p2 = args[1], args[2]
            rest = args[3:]
            txt_ovr = None
            is_al = "ALIGN" in cmd
            orient = "_ALIGNED" if is_al else "_H"
            pdim = rest[-1]
            idx = 0
            while idx < len(rest) - 1:
                tok = str(rest[idx]).upper()
                if tok == "_T" and idx + 1 < len(rest) - 1:
                    txt_ovr = str(rest[idx + 1])
                    idx += 2
                elif tok in ("_H", "_V") and not is_al:
                    orient = tok
                    idx += 1
                else:
                    idx += 1
            ds_cfg = self.tables["DIMSTYLE"].get(self.active_dimstyle, {"DIMLFAC": 1.0})
            lfac = float(ds_cfg.get("DIMLFAC", 1.0))
            if orient == "_ALIGNED":
                meas = math.hypot(float(p2[0]) - float(p1[0]), float(p2[1]) - float(p1[1])) * lfac
            elif orient == "_H":
                meas = abs(float(p2[0]) - float(p1[0])) * lfac
            else:
                meas = abs(float(p2[1]) - float(p1[1])) * lfac
            disp = txt_ovr if txt_ovr else str(int(round(meas)))
            self.dimensions.append({
                "layer": lay,
                "dimstyle": self.active_dimstyle,
                "orient": orient,
                "p1": [float(p1[0]), float(p1[1]), 0.0],
                "p2": [float(p2[0]), float(p2[1]), 0.0],
                "pdim": [float(pdim[0]), float(pdim[1]), 0.0],
                "text": disp,
                "measured_mm": round(meas, 1),
                "lfac": lfac,
            })
        return None

    def eval(self, expr: Any, env: dict[str, Any] | None = None) -> Any:
        self._tick()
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
                while True:
                    c = self.eval(args[0], env)
                    if c is None or c is False:
                        break
                    for s in args[1:]:
                        r = self.eval(s, env)
                return r
            if op == "REPEAT":
                cnt = max(0, int(self.eval(args[0], env) or 0))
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
        if name == "+":
            return sum(ev_args)
        if name == "-":
            return -ev_args[0] if len(ev_args) == 1 else ev_args[0] - sum(ev_args[1:])
        if name == "*":
            prod: Any = 1
            for x in ev_args:
                prod *= x
            return prod
        if name == "/":
            res: Any = ev_args[0]
            for x in ev_args[1:]:
                res = res / x if (isinstance(res, float) or isinstance(x, float)) else int(res // x)
            return res
        if name == "1+":
            return ev_args[0] + 1
        if name == "1-":
            return ev_args[0] - 1
        if name == "REM":
            return ev_args[0] % ev_args[1]
        if name == "ABS":
            return abs(ev_args[0])
        if name == "MIN":
            return min(ev_args)
        if name == "MAX":
            return max(ev_args)
        if name == "SQRT":
            return math.sqrt(float(ev_args[0]))
        if name == "SIN":
            return math.sin(float(ev_args[0]))
        if name == "COS":
            return math.cos(float(ev_args[0]))
        if name == "TAN":
            return math.tan(float(ev_args[0]))
        if name == "ATAN":
            return math.atan2(float(ev_args[0]), float(ev_args[1])) if len(ev_args) > 1 else math.atan(float(ev_args[0]))
        if name == "EXPT":
            return float(ev_args[0]) ** float(ev_args[1])
        if name == "EXP":
            return math.exp(float(ev_args[0]))
        if name == "LOG":
            return math.log(float(ev_args[0]))
        if name == "POLAR":
            pt_p, ang_p, dst_p = ev_args[0], float(ev_args[1]), float(ev_args[2])
            return [
                float(pt_p[0]) + dst_p * math.cos(ang_p),
                float(pt_p[1]) + dst_p * math.sin(ang_p),
                float(pt_p[2]) if len(pt_p) > 2 else 0.0,
            ]
        if name == "DISTANCE":
            p_a, p_b = ev_args[0], ev_args[1]
            return math.hypot(float(p_b[0]) - float(p_a[0]), float(p_b[1]) - float(p_a[1]))
        if name == "ANGLE":
            p_a, p_b = ev_args[0], ev_args[1]
            return math.atan2(float(p_b[1]) - float(p_a[1]), float(p_b[0]) - float(p_a[0]))
        if name == "FLOAT":
            return float(ev_args[0])
        if name == "FIX":
            return int(ev_args[0])
        if name == "ATOI":
            try:
                return int(float(str(ev_args[0]).strip() or "0"))
            except ValueError:
                return 0
        if name == "ATOF":
            try:
                return float(str(ev_args[0]).strip() or "0")
            except ValueError:
                return 0.0
        if name == "ITOA":
            return str(int(ev_args[0]))
        if name == "RTOS":
            mode_r = int(ev_args[1]) if len(ev_args) > 1 else 2
            prec_r = int(ev_args[2]) if len(ev_args) > 2 else 2
            _ = mode_r
            return f"{float(ev_args[0]):.{prec_r}f}"
        if name == "STRCASE":
            return str(ev_args[0]).lower() if (len(ev_args) > 1 and ev_args[1]) else str(ev_args[0]).upper()
        if name == "WCMATCH":
            return True
        if name == "=":
            return True if ev_args[0] == ev_args[1] else None
        if name == "/=":
            return True if ev_args[0] != ev_args[1] else None
        if name == "<":
            return True if ev_args[0] < ev_args[1] else None
        if name == "<=":
            return True if ev_args[0] <= ev_args[1] else None
        if name == ">":
            return True if ev_args[0] > ev_args[1] else None
        if name == ">=":
            return True if ev_args[0] >= ev_args[1] else None
        if name == "NOT":
            return True if (ev_args[0] is None or ev_args[0] is False) else None
        if name == "LIST":
            return list(ev_args)
        if name == "CONS":
            if isinstance(ev_args[1], list):
                return [ev_args[0]] + ev_args[1]
            if ev_args[1] is None:
                return [ev_args[0]]
            return DottedPair(ev_args[0], ev_args[1])
        if name == "ASSOC":
            key_a = ev_args[0]
            alist = ev_args[1] or []
            for pair in alist:
                if isinstance(pair, DottedPair) and pair.car == key_a:
                    return pair
                if isinstance(pair, list) and pair and pair[0] == key_a:
                    return pair
            return None
        if name == "APPEND":
            out_a: list[Any] = []
            for seq in ev_args:
                if seq:
                    out_a.extend(seq)
            return out_a
        if name == "CAR":
            return ev_args[0].car if isinstance(ev_args[0], DottedPair) else ev_args[0][0]
        if name == "CDR":
            return ev_args[0].cdr if isinstance(ev_args[0], DottedPair) else ev_args[0][1:]
        if name == "CADR":
            return ev_args[0][1]
        if name == "CADDR":
            return ev_args[0][2]
        if name == "CADDDR":
            return ev_args[0][3]
        if name == "NTH":
            return ev_args[1][int(ev_args[0])]
        if name == "LENGTH":
            return len(ev_args[0] or [])
        if name == "STRLEN":
            return len(str(ev_args[0]))
        if name == "STRCAT":
            return "".join(str(x) for x in ev_args)
        if name == "SUBSTR":
            s_in = str(ev_args[0])
            st_idx = max(0, int(ev_args[1]) - 1)
            return s_in[st_idx:st_idx + int(ev_args[2])] if len(ev_args) > 2 else s_in[st_idx:]
        if name == "REVERSE":
            return list(reversed(ev_args[0] or []))
        if name == "LAST":
            seq_l = ev_args[0] or []
            return seq_l[-1] if seq_l else None
        if name == "MEMBER":
            seq_m = ev_args[1] or []
            for idx_m, it_m in enumerate(seq_m):
                if it_m == ev_args[0]:
                    return seq_m[idx_m:]
            return None
        if name in ("EQUAL", "EQ"):
            if len(ev_args) > 2 and isinstance(ev_args[0], (int, float)) and isinstance(ev_args[1], (int, float)):
                return True if abs(float(ev_args[0]) - float(ev_args[1])) <= float(ev_args[2]) else None
            return True if ev_args[0] == ev_args[1] else None
        if name == "NULL":
            return True if (ev_args[0] is None or ev_args[0] == []) else None
        if name == "ZEROP":
            return True if float(ev_args[0] or 0) == 0.0 else None
        if name == "MINUSP":
            return True if float(ev_args[0] or 0) < 0.0 else None
        if name == "PLUSP":
            return True if float(ev_args[0] or 0) > 0.0 else None
        if name == "MAPCAR":
            f_in, seq = ev_args[0], ev_args[1] or []
            lam = self.eval(f_in, env) if (isinstance(f_in, list) and str(f_in[0]).upper() == "LAMBDA") else f_in
            out_m: list[Any] = []
            for it in seq:
                _, ap, body, clos = lam
                fenv = dict(clos)
                fenv[ap[0]] = it
                r = None
                for s in body:
                    r = self.eval(s, fenv)
                out_m.append(r)
            return out_m
        if name == "BOUNDP":
            sym_nm = str(ev_args[0]).upper()
            return True if (sym_nm in env or sym_nm in self.globals) else None
        if name == "GETVAR":
            return self.sysvars.get(str(ev_args[0]).upper(), 0)
        if name == "SETVAR":
            self.sysvars[str(ev_args[0]).upper()] = ev_args[1]
            return ev_args[1]
        if name == "TBLSEARCH":
            return self.tables.get(str(ev_args[0]).upper(), {}).get(str(ev_args[1]).upper())
        if name == "ENTMAKE":
            return self.validate_and_store_entmake(ev_args[0])
        if name == "COMMAND":
            return self.handle_command(ev_args)
        if name in ("PRINC", "PRIN1", "PRINT", "PROMPT", "TERPRI", "VL-LOAD-COM"):
            return None
        raise NameError(f"Unsupported AutoLISP function in sandbox: {name}")


def _alist_to_dict(alist: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if not isinstance(alist, list):
        return out
    for item in alist:
        if isinstance(item, DottedPair):
            out[str(item.car).strip().upper()] = item.cdr
        elif isinstance(item, list) and len(item) >= 2:
            out[str(item[0]).strip().upper()] = item[1]
    return out


def _lisp_escape(s: Any) -> str:
    return str(s or "").replace("\\", "\\\\").replace('"', '\\"').replace("\r", " ").replace("\n", " ")


def _extract_psci_schedule_model(payload: dict[str, Any]) -> dict[str, Any]:
    """Normalize incoming Studio / Stage-3 payload into exact 3-zone L-Girder geometry + bar schedule + BBS."""
    def_tpl = get_default_builtin_for_component("psci_girder")
    raw_params = dict(COMPONENT_DEFAULT_PARAMS["psci_girder"])
    if isinstance(payload.get("params"), dict):
        for k, v in payload["params"].items():
            if v is not None:
                raw_params[k] = v

    sp_mm = max(12000.0, float(raw_params.get("span", 44500)))
    deck_w = max(5500.0, float(raw_params.get("deckW", 8400)))
    girder_d = max(1200.0, float(raw_params.get("girderD", 3020)))
    slab_t = max(180.0, min(400.0, float(raw_params.get("slabT", 220))))
    web_b = max(200.0, min(600.0, float(raw_params.get("webB", 300))))
    bulb_w = max(web_b + 200.0, min(1300.0, float(raw_params.get("bulbW", 900))))
    tf_w = max(bulb_w, float(raw_params.get("topFlangeW") or max(bulb_w, web_b + 340.0)))
    eb_len = round(min(max(1200.0, float(raw_params.get("endBlockL") or min(2300.0, 0.08 * sp_mm))), 0.22 * sp_mm))
    tap_len = round(min(max(1000.0, float(raw_params.get("taperL") or min(2000.0, 0.07 * sp_mm))), 0.20 * sp_mm))
    trans_len = round(min(1500.0, max(600.0, 0.5 * tap_len)))
    n_girders = max(2, int(round(float(raw_params.get("nGirders", 3)))))

    raw_params.update({
        "span": round(sp_mm),
        "deckW": round(deck_w),
        "girderD": round(girder_d),
        "slabT": round(slab_t),
        "webB": round(web_b),
        "bulbW": round(bulb_w),
        "topFlangeW": round(tf_w),
        "endBlockL": int(eb_len),
        "taperL": int(tap_len),
        "nGirders": n_girders,
    })

    cover_mm = int(round(max(30.0, min(85.0, float(payload.get("cover_mm") or payload.get("cover") or 40)))))
    conc_grade = str(payload.get("concreteGrade") or payload.get("concrete_grade") or "M50").strip() or "M50"
    steel_grade = str(payload.get("steelGrade") or payload.get("steel_grade") or "Fe500D").strip() or "Fe500D"
    tpl_name = str(payload.get("templateName") or payload.get("name") or def_tpl["name"]).strip()
    code_ref = str(payload.get("codeRef") or payload.get("code_ref") or def_tpl["codeRef"]).strip()
    pattern = str(payload.get("pattern") or payload.get("activePattern") or "uniform_straight")
    cut_ratio = float(payload.get("cutRatio") if payload.get("cutRatio") is not None else 0.0)
    stirrup_zone = str(payload.get("stirrupZone") or "zoned_3")

    # Resolve layers or sprayGroups
    in_layers = payload.get("layers")
    in_sgs = payload.get("sprayGroups") or payload.get("spray_groups")
    if isinstance(in_layers, list) and len(in_layers) > 0:
        layers_use = [dict(x) for x in in_layers if isinstance(x, dict)]
        sgs = compile_layers_to_spray_groups("psci_girder", raw_params, cover_mm, layers_use, pattern, cut_ratio, stirrup_zone)
    elif isinstance(in_sgs, list) and len(in_sgs) > 0:
        sgs = [dict(x) for x in in_sgs if isinstance(x, dict)]
        layers_use = []
        for idx, g in enumerate(sgs):
            gp = g.get("gap") if isinstance(g.get("gap"), dict) else {}
            mode_g = "count" if gp.get("mode") == "count" else "spacing"
            qty_g = int(gp.get("count", 6)) if mode_g == "count" else int(gp.get("end_gap_mm") or gp.get("gap_mm") or 125)
            layers_use.append({
                "id": str(g.get("id") or f"L{idx + 1}"),
                "mark": str(g.get("mark") or f"B{idx + 1}"),
                "role": str(g.get("role") or "main"),
                "desc": str(g.get("desc") or g.get("role") or "Bar"),
                "shape": str(g.get("shape") or "00 (Straight)"),
                "dia": nearest_dia(g.get("dia_mm") or g.get("dia") or 12, 12),
                "altDia": nearest_dia(g.get("alt_dia_mm") or g.get("altDia") or 0, 0),
                "mode": mode_g,
                "qty": qty_g,
                "endPitchMm": int(gp.get("end_gap_mm") or qty_g),
                "midPitchMm": int(gp.get("mid_gap_mm") or qty_g),
                "legs": int(g.get("legs") or 2),
                "strandsPerCable": int(g.get("strands_per_cable") or 0),
                "visible": g.get("visible") is not False,
                "color": str(g.get("color") or "#ef4444"),
            })
    else:
        layers_use = [dict(x) for x in def_tpl["studioState"]["layers"]]
        sgs = compile_layers_to_spray_groups("psci_girder", raw_params, cover_mm, layers_use, pattern, cut_ratio, stirrup_zone)

    ev = evaluate_spray_groups_3d("psci_girder", raw_params, cover_mm, sgs, max_vis_per_instance=64)

    by_role: dict[str, dict[str, Any]] = {}
    for ly in layers_use:
        if ly.get("visible") is False:
            continue
        r = str(ly.get("role") or "").lower()
        if r not in by_role:
            by_role[r] = ly

    def _pick(role: str, def_dia: int, def_qty: int, def_end: int = 100, def_mid: int = 150, def_legs: int = 2, def_strands: int = 19) -> dict[str, int]:
        ly = by_role.get(role)
        if not ly:
            return {"dia": def_dia, "qty": def_qty, "end": def_end, "mid": def_mid, "legs": def_legs, "strands": def_strands}
        dia_v = nearest_dia(ly.get("dia") or ly.get("dia_mm") or def_dia, def_dia)
        qty_v = max(2, int(round(float(ly.get("qty") or def_qty))))
        end_v = max(50, int(round(float(ly.get("endPitchMm") or qty_v or def_end))))
        mid_v = max(end_v, int(round(float(ly.get("midPitchMm") or max(end_v, def_mid)))))
        legs_v = max(2, int(round(float(ly.get("legs") or def_legs))))
        str_v = max(7, int(round(float(ly.get("strandsPerCable") or ly.get("strands_per_cable") or def_strands))))
        return {"dia": dia_v, "qty": qty_v, "end": end_v, "mid": mid_v, "legs": legs_v, "strands": str_v}

    pt_cfg = _pick("pt_tendon", 16, 6, def_strands=19)
    a_cfg = _pick("tie", 12, 100, 100, 150, 4)
    d_cfg = _pick("tf_hairpin", 10, 100, 100, 200, 2)
    e_cfg = _pick("shear_loop", 12, 100, 100, 200, 2)
    b_cfg = _pick("top_bar", 12, 10)
    c_cfg = _pick("tf_soffit", 10, 10)
    g_cfg = _pick("main", 16, 6)
    k_cfg = _pick("bulb_side", 10, 12)
    j_cfg = _pick("bulb_link", 10, 100, 100, 200, 2)
    h_cfg = _pick("eb_outer_skin", 12, 24)
    i_cfg = _pick("skin", 10, 24)
    m_cfg = _pick("bearing_mesh", 8, 75, 75, 75, 2)
    pb_cfg = _pick("haunch", 20, 60, 60, 60, 2)

    def _mid_trans_pitch(p_end: int, p_mid: int) -> int:
        if p_mid <= p_end + 15:
            return p_end
        return int(round((0.5 * (p_end + p_mid)) / 25.0) * 25) or p_end

    lap_mm = max(560, int(round((56.0 * k_cfg["dia"]) / 50.0) * 50))

    return {
        "params": raw_params,
        "cover_mm": cover_mm,
        "concrete_grade": conc_grade,
        "steel_grade": steel_grade,
        "template_name": tpl_name,
        "code_ref": code_ref,
        "pattern": pattern,
        "cut_ratio": cut_ratio,
        "stirrup_zone": stirrup_zone,
        "layers": layers_use,
        "spray_groups": sgs,
        "eval_3d": ev,
        "eb_len": int(eb_len),
        "tap_len": int(tap_len),
        "trans_len": int(trans_len),
        "lap_mm": lap_mm,
        "bars": {
            "pt": pt_cfg,
            "a": {**a_cfg, "trans": a_cfg["end"]},
            "d": {**d_cfg, "trans": _mid_trans_pitch(d_cfg["end"], d_cfg["mid"])},
            "e": {**e_cfg, "trans": _mid_trans_pitch(e_cfg["end"], e_cfg["mid"])},
            "b": b_cfg,
            "c": c_cfg,
            "g": g_cfg,
            "k": k_cfg,
            "j": {**j_cfg, "trans": _mid_trans_pitch(j_cfg["end"], j_cfg["mid"])},
            "h": h_cfg,
            "i": i_cfg,
            "m": m_cfg,
            "pb": pb_cfg,
        },
        "project_title": str(payload.get("projectTitle") or f"CONSTRUCTION OF {sp_mm / 1000.0:.1f} m SPAN PSC I-GIRDER BRIDGE").upper(),
        "client_name": str(payload.get("clientName") or "PROJECT AUTHORITY / CLIENT").upper(),
        "drg_no": str(payload.get("drawingNo") or "DLCSPL-GFC-PSCI-RF-01").upper(),
        "span_label": str(payload.get("spanLabel") or f"(GIRDER {sp_mm / 1000.0:.3f}m | {n_girders} GIRDERS)").upper(),
    }


def generate_psci_parametric_lsp(payload: dict[str, Any] | None = None) -> str:
    """Generate a 100% parametric, 21-layer ACI-colored Hybrid `DL-SD AutoLISP (.lsp)` program."""
    m = _extract_psci_schedule_model(payload or {})
    p = m["params"]
    b = m["bars"]
    ev = m["eval_3d"]

    sp_mm = int(p["span"])
    half_sp = int(round(0.5 * sp_mm))
    eb_mm = int(m["eb_len"])
    tap_mm = int(m["tap_len"])
    trans_mm = int(m["trans_len"])
    mid_half_mm = max(800, half_sp - eb_mm - tap_mm - trans_mm)
    mid_plus_tr_mm = half_sp - eb_mm - tap_mm
    lap_mm = int(m["lap_mm"])

    # Pick exact metric scale for 1:S_LONG so half-girder fits cleanly in [73.5 .. 350.0] mm on A1 sheet
    s_long = 75
    for cand_s in (50, 60, 75, 80, 85, 90, 100, 110, 125):
        w_draw = half_sp / float(cand_s)
        if 195.0 <= w_draw <= 274.0:
            s_long = cand_s
            break
    else:
        s_long = max(50, int(math.ceil(half_sp / 270.0 / 5.0) * 5))

    # Pick cross-section scale (1:25 up to 2600mm precast depth, 1:28 / 1:30 for deeper 45m-52m girders)
    h_pre_mm = max(1100, int(p["girderD"] - p["slabT"]))
    s_sec = 25 if (h_pre_mm / 25.0) <= 104.0 else (28 if (h_pre_mm / 28.0) <= 104.0 else 30)

    # Cross-section scaled half-widths & heights (in A1 paper mm)
    hw_tf = round(0.5 * float(p["topFlangeW"]) / s_sec, 2)
    hw_bulb = round(0.5 * float(p["bulbW"]) / s_sec, 2)
    hw_web = round(0.5 * float(p["webB"]) / s_sec, 2)
    hw_tap = round(0.5 * (hw_bulb + hw_web), 2)
    h_sec = round(float(h_pre_mm) / s_sec, 2)
    cov_s = round(max(1.2, float(m["cover_mm"]) / s_sec), 2)

    # Plan view scaled half-widths at 1:s_long
    pw_bulb = round(0.5 * float(p["bulbW"]) / s_long, 2)
    pw_web = round(0.5 * float(p["webB"]) / s_long, 2)
    lap_draw = round(float(lap_mm) / s_long, 2)

    # Elevation vertical Y coordinates scaled 100% parametrically from girderD & slabT (K-122 / K-125)
    yb_el = 506.81
    h_el = round(max(14.0, min(42.5, float(h_pre_mm) / float(s_long))), 2)
    sl_el = round(max(1.8, min(6.0, float(p["slabT"]) / float(s_long))), 2)

    def _yel(y_ref: float) -> float:
        if y_ref <= 542.15:
            return round(yb_el + ((y_ref - 506.81) / 35.34) * h_el, 2)
        return round(yb_el + h_el + ((y_ref - 542.15) / 1.92) * sl_el, 2)

    y_el_top = round(yb_el + h_el, 2)
    y_el_dslab = round(yb_el + h_el + sl_el, 2)
    y_el_bub = round(y_el_dslab + 5.6, 2)
    y_el_dim_top = round(y_el_bub + 8.8, 2)
    y_el_cut_b = round(y_el_dim_top + 4.4, 2)
    y_el_cut_t = round(min(588.2, y_el_cut_b + 8.6), 2)
    dowel_dys = " ".join(f"{_yel(v):.2f}" for v in (514.2, 517.8, 521.4, 525.0, 528.6, 532.2, 535.8, 539.4))

    n_g = max(1, int(p["nGirders"]))
    hysd_1g = round(float(ev["hysd_steel_kg"]) / n_g, 1)
    pt_1g = round(float(ev["pt_strand_kg"]) / n_g, 1)
    tot_span_mt = round(float(ev["total_steel_kg"]) / 1000.0, 2)

    # Build declarative *DL_BARS* list for 100% lossless round-trip import
    dl_bars_lines: list[str] = []
    for ly in m["layers"]:
        if ly.get("visible") is False:
            continue
        mk = _lisp_escape(ly.get("mark", "B1"))
        rl = _lisp_escape(ly.get("role", "main"))
        sh = _lisp_escape(normalize_shape(ly.get("shape"), "00 (Straight)"))
        cl = _lisp_escape(ly.get("color", "#ef4444"))
        ds = _lisp_escape(ly.get("desc", rl))
        dia_i = int(nearest_dia(ly.get("dia") or 12, 12))
        alt_i = int(nearest_dia(ly.get("altDia") or 0, 0))
        md_s = "count" if ly.get("mode") == "count" else "spacing"
        qty_i = int(round(float(ly.get("qty") or 6)))
        ep_i = int(round(float(ly.get("endPitchMm") or qty_i)))
        mp_i = int(round(float(ly.get("midPitchMm") or qty_i)))
        lg_i = int(round(float(ly.get("legs") or 2)))
        st_i = int(round(float(ly.get("strandsPerCable") or ly.get("strands_per_cable") or 0)))
        dl_bars_lines.append(
            f'  \'(("MARK" . "{mk}") ("ROLE" . "{rl}") ("DIA" . {dia_i}) ("ALT_DIA" . {alt_i}) '
            f'("MODE" . "{md_s}") ("QTY" . {qty_i}) ("END_PITCH" . {ep_i}) ("MID_PITCH" . {mp_i}) '
            f'("LEGS" . {lg_i}) ("STRANDS" . {st_i}) ("SHAPE" . "{sh}") ("COLOR" . "{cl}") ("DESC" . "{ds}"))'
        )
    dl_bars_block = "\n".join(dl_bars_lines)

    # Compute symmetrically spaced longitudinal dot offsets for Section views
    n_b1 = max(4, min(16, int(b["b"]["qty"])))
    b1_dxs = " ".join(f"{(-hw_tf + cov_s + i * (2.0 * (hw_tf - cov_s) / max(1, n_b1 - 1))):.2f}" for i in range(n_b1))
    n_c1_wing = max(2, min(8, int(b["c"]["qty"]) // 2))
    c1_left = [round(-hw_tf + cov_s + i * ((hw_tf - hw_web - 1.2 * cov_s) / max(1, n_c1_wing - 1)), 2) for i in range(n_c1_wing)]
    c1_dxs = " ".join(f"{v:.2f}" for v in (c1_left + [-v for v in reversed(c1_left)]))
    n_g1 = max(4, min(12, int(b["g"]["qty"])))
    g1_dxs = " ".join(f"{(-hw_bulb + cov_s + i * (2.0 * (hw_bulb - cov_s) / max(1, n_g1 - 1))):.2f}" for i in range(n_g1))
    n_web_rows = max(4, min(16, int(b["i"]["qty"]) // 2))
    n_k_rows = max(3, min(8, int(b["k"]["qty"]) // 2))

    c_half = max(2, int(b["c"]["qty"]) // 2)
    h_half = max(2, int(b["h"]["qty"]) // 2)
    i_half = max(2, int(b["i"]["qty"]) // 2)
    k_half = max(2, int(b["k"]["qty"]) // 2)
    a3_legs_lbl = f"{max(4, b['a']['legs'])}L"

    # Exact integer bar counts (`NOS.`) per girder across End-Block, Taper/Transition & Mid-Span zones
    n_a1 = 2 * max(4, int(math.ceil(mid_half_mm / max(50.0, float(b["a"]["mid"])))))
    n_a2 = 2 * max(2, int(math.ceil((tap_mm + trans_mm) / max(50.0, float(b["a"]["trans"])))))
    n_a3 = 2 * max(4, int(math.ceil(eb_mm / max(50.0, float(b["a"]["end"])))))
    n_d1 = 2 * max(4, int(math.ceil(mid_half_mm / max(50.0, float(b["d"]["mid"])))))
    n_d2 = 2 * max(2, int(math.ceil((tap_mm + trans_mm) / max(50.0, float(b["d"]["trans"])))))
    n_d3 = 2 * max(4, int(math.ceil(eb_mm / max(50.0, float(b["d"]["end"])))))
    n_e1 = 2 * max(4, int(math.ceil(mid_half_mm / max(50.0, float(b["e"]["mid"])))))
    n_e2 = 2 * max(2, int(math.ceil((tap_mm + trans_mm) / max(50.0, float(b["e"]["trans"])))))
    n_e3 = 2 * max(4, int(math.ceil(eb_mm / max(50.0, float(b["e"]["end"])))))
    n_j1 = max(2, n_a1 // 2)
    n_j2 = max(2, n_a2 // 2)
    n_j3 = max(2, n_a3 // 2)

    proj_lines = [m["project_title"][i:i + 40] for i in range(0, min(120, len(m["project_title"])), 40)] or ["PSC I-GIRDER BRIDGE"]
    while len(proj_lines) < 3:
        proj_lines.append("")

    return f''';; ============================================================================
;; DESIGN LINE CONSULTANCY SERVICES — PARAMETRIC HYBRID DL-SD AUTOLISP (.LSP)
;; FORMAT  : DL-SD-LSP-1.0 (Bidirectional Custom Template Input + GFC SD Output)
;; DRAWING : REINFORCEMENT DETAILS OF {sp_mm / 1000.0:.3f}m PSC L-GIRDER {m["span_label"]}
;; SHEET   : A1 LANDSCAPE (841 x 594 mm) — 21 SEMANTIC ACI-COLORED LAYERS
;;           * Longitudinal Views (Elevation, Web Plan, Flange Plan) : 1:{s_long}
;;           * Cross Sections (Section A-A, B-B, C-C, D-D)           : 1:{s_sec}
;;           * Bearing Mesh Type 'm1' Serpentine Detail              : 1:10
;; USAGE   : 1) In AutoCAD: APPLOAD -> Type Command: LGIRDER  (or DLSD)
;;           2) In Design Line Smart Bridge: Rebar Studio -> Import .LSP
;; ============================================================================

;; ----------------------------------------------------------------------------
;; 0. DECLARATIVE PARAMETRIC RULE HEADER (READ BY SMART BRIDGE .LSP IMPORTER)
;; ----------------------------------------------------------------------------
(setq *DL_META*
  '(("FORMAT" . "DL-SD-LSP-1.0")
    ("COMPONENT" . "psci_girder")
    ("BRIDGE_KEY" . "rcc_girder")
    ("NAME" . "{_lisp_escape(m["template_name"])}")
    ("CODE_REF" . "{_lisp_escape(m["code_ref"])}")
    ("CONCRETE_GRADE" . "{_lisp_escape(m["concrete_grade"])}")
    ("STEEL_GRADE" . "{_lisp_escape(m["steel_grade"])}")
    ("COVER_MM" . {m["cover_mm"]})
    ("PATTERN" . "{_lisp_escape(m["pattern"])}")
    ("STIRRUP_ZONE" . "{_lisp_escape(m["stirrup_zone"])}")))

(setq *DL_PARAMS*
  '(("SPAN_MM" . {sp_mm})
    ("DECK_W_MM" . {int(p["deckW"])})
    ("GIRDER_D_MM" . {int(p["girderD"])})
    ("WEB_B_MM" . {int(p["webB"])})
    ("BULB_W_MM" . {int(p["bulbW"])})
    ("TOP_FLANGE_W_MM" . {int(p["topFlangeW"])})
    ("SLAB_T_MM" . {int(p["slabT"])})
    ("END_BLOCK_L_MM" . {eb_mm})
    ("TAPER_L_MM" . {tap_mm})
    ("TRANS_L_MM" . {trans_mm})
    ("LAP_MM" . {lap_mm})
    ("N_GIRDERS" . {n_g})))

(setq *DL_BARS*
  (list
{dl_bars_block}
  ))

;; ----------------------------------------------------------------------------
;; 1. LINETYPES, TEXT STYLE, 21 COLORED LAYERS & METRIC NATIVE DIMSTYLES
;; ----------------------------------------------------------------------------
(defun dl-ensure-ltypes ()
  (if (not (tblsearch "LTYPE" "DASHED"))
    (entmake
      (list
        '(0 . "LTYPE")
        '(100 . "AcDbSymbolTableRecord")
        '(100 . "AcDbLinetypeTableRecord")
        '(2 . "DASHED")
        '(70 . 0)
        '(3 . "Dashed __ __ __")
        '(72 . 65)
        '(73 . 2)
        '(40 . 3.0)
        '(49 . 2.0) '(74 . 0)
        '(49 . -1.0) '(74 . 0)
      )
    )
  )
  (if (not (tblsearch "LTYPE" "CENTER"))
    (entmake
      (list
        '(0 . "LTYPE")
        '(100 . "AcDbSymbolTableRecord")
        '(100 . "AcDbLinetypeTableRecord")
        '(2 . "CENTER")
        '(70 . 0)
        '(3 . "Center ____ _ ____")
        '(72 . 65)
        '(73 . 4)
        '(40 . 8.0)
        '(49 . 4.5) '(74 . 0)
        '(49 . -1.0) '(74 . 0)
        '(49 . 1.5) '(74 . 0)
        '(49 . -1.0) '(74 . 0)
      )
    )
  )
)

(defun dl-make-layer (name col ltype lw)
  (if (not (tblsearch "LAYER" name))
    (entmake
      (list
        '(0 . "LAYER")
        '(100 . "AcDbSymbolTableRecord")
        '(100 . "AcDbLayerTableRecord")
        (cons 2 name)
        '(70 . 0)
        (cons 62 col)
        (cons 6 ltype)
        (cons 370 lw)
      )
    )
    (command "_.LAYER" "_C" (itoa col) name "_LT" ltype name "_LW" (/ (float lw) 100.0) name "")
  )
)

(defun dl-setup-layers-and-styles ()
  (dl-ensure-ltypes)
  (if (not (tblsearch "STYLE" "DL_ROMANS"))
    (entmake
      (list
        '(0 . "STYLE")
        '(100 . "AcDbSymbolTableRecord")
        '(100 . "AcDbTextStyleTableRecord")
        '(2 . "DL_ROMANS")
        '(70 . 0)
        '(40 . 0.0)
        '(41 . 0.85)
        '(50 . 0.0)
        '(71 . 0)
        '(42 . 2.2)
        '(3 . "romans.shx")
        '(4 . "")
      )
    )
  )

  (dl-make-layer "BORDER"          7   "CONTINUOUS" 35)
  (dl-make-layer "TITLEBLOCK"      8   "CONTINUOUS" 20)
  (dl-make-layer "TITLEBLOCK_TEXT" 7   "CONTINUOUS" 18)
  (dl-make-layer "CONSULTANT_LOGO" 140 "CONTINUOUS" 25)

  (dl-make-layer "CONCRETE"        3   "CONTINUOUS" 30)
  (dl-make-layer "CONCRETE_HIDDEN" 8   "DASHED"     15)

  (dl-make-layer "REBAR_MAIN"      1   "CONTINUOUS" 25)
  (dl-make-layer "REBAR_WEB_SKIN"  30  "CONTINUOUS" 20)
  (dl-make-layer "REBAR_HIDDEN"    30  "DASHED"     18)
  (dl-make-layer "REBAR_STIRRUP"   6   "CONTINUOUS" 20)
  (dl-make-layer "REBAR_DOT"       2   "CONTINUOUS" 25)
  (dl-make-layer "REBAR_MESH"      40  "CONTINUOUS" 20)

  (dl-make-layer "DIMENSIONS"      4   "CONTINUOUS" 13)
  (dl-make-layer "BAR_LABELS"      2   "CONTINUOUS" 15)
  (dl-make-layer "TEXT_LABELS"     92  "CONTINUOUS" 15)
  (dl-make-layer "SECTION_CENTER"  1   "CONTINUOUS" 18)
  (dl-make-layer "VIEW_TITLES"     2   "CONTINUOUS" 25)

  (dl-make-layer "SCHEDULE_GRID"   4   "CONTINUOUS" 20)
  (dl-make-layer "SCHEDULE_TEXT"   7   "CONTINUOUS" 18)
  (dl-make-layer "SCHEDULE_SHAPES" 1   "CONTINUOUS" 20)
  (dl-make-layer "NOTES"           7   "CONTINUOUS" 18)

  (setvar "DIMTXSTY" "DL_ROMANS")
  (setvar "DIMCLRD"  256)
  (setvar "DIMCLRE"  256)
  (setvar "DIMCLRT"  256)
  (setvar "DIMLWD"   -1)
  (setvar "DIMLWE"   -1)
  (setvar "DIMTXT"   2.15)
  (setvar "DIMASZ"   2.00)
  (setvar "DIMEXE"   1.10)
  (setvar "DIMEXO"   0.60)
  (setvar "DIMGAP"   0.55)
  (setvar "DIMTAD"   1)
  (setvar "DIMTIH"   0)
  (setvar "DIMTOH"   0)
  (setvar "DIMLUNIT" 2)
  (setvar "DIMDEC"   0)
  (setvar "DIMZIN"   8)
  (setvar "DIMATFIT" 3)
  (setvar "DIMTMOVE" 0)
  (setvar "DIMSAH"   0)
  (setvar "DIMBLK"   "")

  (setvar "DIMLFAC" {float(s_long):.1f})
  (if (tblsearch "DIMSTYLE" "GFC_DIM_LONG")
    (command "_.DIMSTYLE" "_S" "GFC_DIM_LONG" "_Y")
    (command "_.DIMSTYLE" "_S" "GFC_DIM_LONG")
  )

  (setvar "DIMLFAC" {float(s_sec):.1f})
  (if (tblsearch "DIMSTYLE" "GFC_DIM_SEC")
    (command "_.DIMSTYLE" "_S" "GFC_DIM_SEC" "_Y")
    (command "_.DIMSTYLE" "_S" "GFC_DIM_SEC")
  )

  (setvar "DIMLFAC" 10.0)
  (if (tblsearch "DIMSTYLE" "GFC_DIM_10")
    (command "_.DIMSTYLE" "_S" "GFC_DIM_10" "_Y")
    (command "_.DIMSTYLE" "_S" "GFC_DIM_10")
  )
)

;; ----------------------------------------------------------------------------
;; 2. PURE BYLAYER CAD ENTITY & ANNOTATION HELPERS
;; ----------------------------------------------------------------------------
(defun dl-line (lay x1 y1 x2 y2)
  (entmake (list '(0 . "LINE") (cons 8 lay) '(62 . 256) (list 10 (float x1) (float y1) 0.0) (list 11 (float x2) (float y2) 0.0)))
)

(defun dl-ltype-line (lay ltype x1 y1 x2 y2)
  (entmake (list '(0 . "LINE") (cons 8 lay) (cons 6 ltype) '(62 . 256) (list 10 (float x1) (float y1) 0.0) (list 11 (float x2) (float y2) 0.0)))
)

(defun dl-poly (lay pts closed)
  (entmake
    (append
      (list '(0 . "LWPOLYLINE") '(100 . "AcDbEntity") (cons 8 lay) '(62 . 256) '(100 . "AcDbPolyline") (cons 90 (length pts)) (cons 70 (if closed 1 0)) '(43 . 0.0))
      (mapcar '(lambda (p) (list 10 (float (car p)) (float (cadr p)))) pts)
    )
  )
)

(defun dl-rect (lay x1 y1 x2 y2)
  (dl-poly lay (list (list x1 y1) (list x2 y1) (list x2 y2) (list x1 y2)) T)
)

(defun dl-circle (lay cx cy r)
  (entmake (list '(0 . "CIRCLE") (cons 8 lay) '(62 . 256) (list 10 (float cx) (float cy) 0.0) (cons 40 (float r))))
)

(defun dl-dot-on (lay cx cy r)
  (entmake
    (list '(0 . "LWPOLYLINE") '(100 . "AcDbEntity") (cons 8 lay) '(62 . 256) '(100 . "AcDbPolyline") '(90 . 2) '(70 . 1)
      (cons 43 (float r)) (list 10 (float (- cx (* 0.5 r))) (float cy)) '(42 . 1.0) (list 10 (float (+ cx (* 0.5 r))) (float cy)) '(42 . 1.0)
    )
  )
)

(defun dl-dot (cx cy r) (dl-dot-on "REBAR_DOT" cx cy r))

(defun dl-arc (lay cx cy r ang1-deg ang2-deg)
  (entmake (list '(0 . "ARC") (cons 8 lay) '(62 . 256) (list 10 (float cx) (float cy) 0.0) (cons 40 (float r)) (cons 50 (* pi (/ (float ang1-deg) 180.0))) (cons 51 (* pi (/ (float ang2-deg) 180.0)))))
)

(defun dl-solid3 (lay x1 y1 x2 y2 x3 y3)
  (entmake (list '(0 . "SOLID") (cons 8 lay) '(62 . 256) (list 10 (float x1) (float y1) 0.0) (list 11 (float x2) (float y2) 0.0) (list 12 (float x3) (float y3) 0.0) (list 13 (float x3) (float y3) 0.0)))
)

(defun dl-text (lay x y h txt rot-deg halign valign wid)
  (setq pt (list (float x) (float y) 0.0))
  (setq rot-rad (* pi (/ (float rot-deg) 180.0)))
  (if (and (= halign 0) (= valign 0))
    (entmake (list '(0 . "TEXT") (cons 8 lay) '(62 . 256) '(7 . "DL_ROMANS") (cons 10 pt) (cons 40 (float h)) (cons 41 (float wid)) (cons 50 rot-rad) (cons 1 txt)))
    (entmake (list '(0 . "TEXT") (cons 8 lay) '(62 . 256) '(7 . "DL_ROMANS") (cons 10 pt) (cons 11 pt) (cons 40 (float h)) (cons 41 (float wid)) (cons 50 rot-rad) (cons 72 halign) (cons 73 valign) (cons 1 txt)))
  )
)

(defun dl-title-ul-on (lay cx y h txt)
  (dl-text lay cx y h txt 0.0 1 0 0.90)
  (setq halfw (* 0.43 h (strlen txt)))
  (dl-line lay (- cx halfw) (- y (* 0.32 h)) (+ cx halfw) (- y (* 0.32 h)))
)

(defun dl-title-ul (cx y h txt) (dl-title-ul-on "VIEW_TITLES" cx y h txt))

(defun dl-arrow (lay xfrom yfrom xtip ytip alen awid)
  (setq dx (- xtip xfrom) dy (- ytip yfrom) L (sqrt (+ (* dx dx) (* dy dy))))
  (if (> L 0.001)
    (progn
      (setq ux (/ dx L) uy (/ dy L) px (- uy) py ux bx (- xtip (* alen ux)) by (- ytip (* alen uy)))
      (dl-solid3 lay xtip ytip (+ bx (* 0.5 awid px)) (+ by (* 0.5 awid py)) (- bx (* 0.5 awid px)) (- by (* 0.5 awid py)))
    )
  )
)

(defun dl-bm (cx cy r lbl)
  (dl-circle "BAR_LABELS" cx cy r)
  (dl-text "BAR_LABELS" cx cy (* r 0.72) lbl 0.0 1 2 0.82)
)

(defun dl-dim-h (dstyle x1 x2 yext1 yext2 ydim txt-ovr)
  (setvar "CLAYER" "DIMENSIONS")
  (command "_.DIMSTYLE" "_R" dstyle)
  (setq p1 (list (float x1) (float yext1) 0.0) p2 (list (float x2) (float yext2) 0.0) pd (list (float (* 0.5 (+ x1 x2))) (float ydim) 0.0))
  (if (and txt-ovr (> (strlen txt-ovr) 0))
    (command "_.DIMLINEAR" p1 p2 "_T" txt-ovr "_H" pd)
    (command "_.DIMLINEAR" p1 p2 "_H" pd)
  )
)

(defun dl-dim-v (dstyle y1 y2 xext1 xext2 xdim txt-ovr)
  (setvar "CLAYER" "DIMENSIONS")
  (command "_.DIMSTYLE" "_R" dstyle)
  (setq p1 (list (float xext1) (float y1) 0.0) p2 (list (float xext2) (float y2) 0.0) pd (list (float xdim) (float (* 0.5 (+ y1 y2))) 0.0))
  (if (and txt-ovr (> (strlen txt-ovr) 0))
    (command "_.DIMLINEAR" p1 p2 "_T" txt-ovr "_V" pd)
    (command "_.DIMLINEAR" p1 p2 "_V" pd)
  )
)

(defun dl-range-v (lay y1 y2 xext xline)
  (dl-line lay (- xext 0.5) y1 (- xline 1.2) y1)
  (dl-line lay (- xext 0.5) y2 (- xline 1.2) y2)
  (dl-line lay xline y1 xline y2)
  (dl-arrow lay xline (+ y1 3.0) xline y1 2.1 0.70)
  (dl-arrow lay xline (- y2 3.0) xline y2 2.1 0.70)
)

(defun dl-sec-cut-top (x ybot ytop lbl)
  (dl-line "SECTION_CENTER" x ybot x ytop)
  (dl-solid3 "SECTION_CENTER" x ytop x (- ytop 3.6) (+ x 3.5) (- ytop 1.8))
  (dl-text "SECTION_CENTER" (+ x 4.2) (- ytop 2.9) 3.1 lbl 0.0 0 0 0.90)
)

(defun dl-sec-cut-bot (x ytop ybot lbl)
  (dl-line "SECTION_CENTER" x ytop x ybot)
  (dl-solid3 "SECTION_CENTER" x ybot x (+ ybot 3.6) (+ x 3.5) (+ ybot 1.8))
  (dl-text "SECTION_CENTER" (+ x 4.2) (+ ybot 0.6) 3.1 lbl 0.0 0 0 0.90)
)

(defun dl-symmetry-mark (xsym ybot ytop yflag)
  (dl-ltype-line "SECTION_CENTER" "CENTER" xsym ybot xsym ytop)
  (dl-line "SECTION_CENTER" (- xsym 6.5) yflag (+ xsym 6.5) yflag)
  (dl-solid3 "SECTION_CENTER" (- xsym 6.2) yflag xsym yflag (- xsym 1.2) (- yflag 1.5))
  (dl-solid3 "SECTION_CENTER" (+ xsym 6.2) yflag xsym yflag (+ xsym 1.2) (- yflag 1.5))
  (dl-line "SECTION_CENTER" (- xsym 0.7) (- yflag 4.2) (+ xsym 0.7) yflag)
  (dl-line "SECTION_CENTER" (+ xsym 0.7) (- yflag 4.2) (- xsym 0.7) yflag)
  (dl-text "SECTION_CENTER" (- xsym 0.2) (+ yflag 2.0) 2.5 "C" 0.0 0 0 0.85)
  (dl-text "SECTION_CENTER" (+ xsym 0.5) (+ yflag 1.1) 2.5 "L" 0.0 0 0 0.85)
  (dl-text "SECTION_CENTER" (+ xsym 3.6) (+ yflag 1.6) 2.3 "OF SYMMETRY" 0.0 0 0 0.85)
)

(defun dl-break-h (x1 x2 y)
  (setq xm (* 0.5 (+ x1 x2)))
  (dl-poly "CONCRETE_HIDDEN" (list (list x1 y) (list (- xm 0.9) y) (list (- xm 0.45) (+ y 1.1)) (list (+ xm 0.45) (- y 1.1)) (list (+ xm 0.9) y) (list x2 y)) nil)
)

;; ----------------------------------------------------------------------------
;; 3. VIEW 1: ELEVATION SHOWING REINF. DETAILS OF LONGITUDINAL GIRDER (1:{s_long})
;; ----------------------------------------------------------------------------
(defun dl-draw-elevation ()
  (setq x0 73.41
        x1 (+ x0 (/ {float(eb_mm):.1f} {float(s_long):.1f}))
        x2 (+ x1 (/ {float(tap_mm):.1f} {float(s_long):.1f}))
        x3 (+ x2 (/ {float(trans_mm):.1f} {float(s_long):.1f}))
        xs (+ x3 (/ {float(mid_half_mm):.1f} {float(s_long):.1f}))
        xlap {lap_draw:.2f}
        yb {yb_el:.2f}
        ybulb1 {_yel(510.16):.2f}
        ybulb2 {_yel(512.15):.2f}
        ytf1   {_yel(536.83):.2f}
        ytf2   {_yel(540.13):.2f}
        ygtop  {y_el_top:.2f}
        ydslab {y_el_dslab:.2f})

  (dl-line "CONCRETE" x0 yb xs yb)
  (dl-line "CONCRETE" x0 yb x0 ydslab)
  (dl-poly "CONCRETE" (list (list 70.32 {_yel(537.89):.2f}) (list 70.32 ydslab) (list xs ydslab)) nil)
  (dl-line "CONCRETE" 70.32 {_yel(537.89):.2f} x0 {_yel(537.89):.2f})
  (dl-line "CONCRETE" 72.98 {_yel(543.22):.2f} xs {_yel(543.22):.2f})
  (dl-line "CONCRETE" x0 ygtop xs ygtop)
  (dl-line "CONCRETE" 82.72 ytf2 xs ytf2)
  (dl-line "CONCRETE" 82.72 ytf2 82.72 ybulb2)
  (dl-line "CONCRETE" x1 {_yel(538.14):.2f} x2 ytf1)
  (dl-line "CONCRETE" x2 ytf1 xs ytf1)
  (dl-line "CONCRETE" x1 ybulb1 x1 {_yel(538.14):.2f})
  (dl-line "CONCRETE" x2 ybulb2 x2 ytf1)
  (dl-line "CONCRETE" x1 ybulb1 xs ybulb1)
  (dl-line "CONCRETE" x0 ybulb2 82.72 ybulb2)
  (dl-line "CONCRETE" x2 ybulb2 xs ybulb2)
  (dl-line "CONCRETE" x1 ybulb1 x2 ybulb2)

  ;; End Cross-Girder dowel U-bars & dots
  (dl-rect "REBAR_HIDDEN" 77.39 ybulb2 82.72 ygtop)
  (dl-rect "REBAR_MAIN"   78.06 {_yel(513.16):.2f} 82.08 {_yel(541.50):.2f})
  (foreach dy '({dowel_dys})
    (dl-dot 78.55 dy 0.42)
    (dl-dot 81.60 dy 0.42)
  )
  (dl-text "TEXT_LABELS" 24.5 {_yel(524.2):.2f} 2.05 "DOWEL BARS"     0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" 24.5 {_yel(521.3):.2f} 2.05 "FOR END CROSS"  0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" 24.5 {_yel(518.4):.2f} 2.05 "GIRDER"         0.0 0 0 0.84)
  (dl-line "TEXT_LABELS" 46.5 {_yel(525.0):.2f} 61.5 {_yel(525.0):.2f})
  (dl-arrow "TEXT_LABELS" 61.5 {_yel(525.0):.2f} 78.0 {_yel(528.2):.2f} 1.8 0.60)
  (dl-arrow "TEXT_LABELS" 61.5 {_yel(525.0):.2f} 78.0 {_yel(525.0):.2f} 1.8 0.60)

  (dl-ltype-line "REBAR_HIDDEN" "DASHED" (- xs 2.0) ybulb1 (- xs 2.0) ygtop)
  (dl-ltype-line "REBAR_HIDDEN" "DASHED" (- xs 1.3) {_yel(510.62):.2f} (- xs 1.3) ygtop)

  ;; Bearing Mesh 'm1' double layer
  (dl-ltype-line "REBAR_MESH" "DASHED" 76.75 {_yel(507.55):.2f} 83.48 {_yel(507.55):.2f})
  (dl-ltype-line "REBAR_MESH" "DASHED" 76.75 {_yel(509.35):.2f} 83.48 {_yel(509.35):.2f})
  (dl-rect "TEXT_LABELS" 24.2 504.2 46.2 511.2)
  (dl-text "TEXT_LABELS" 25.2 508.3 2.05 "MESH REINF." 0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" 25.2 505.3 2.05 "TYPE \\"m1\\"" 0.0 0 0 0.84)
  (dl-line "TEXT_LABELS" 46.2 505.2 61.2 505.2)
  (dl-arrow "TEXT_LABELS" 61.2 505.2 77.2 {_yel(507.55):.2f} 1.7 0.55)

  ;; Longitudinal reinforcement lines
  (dl-line "REBAR_MAIN"     74.08 {_yel(539.33):.2f} (- xs 0.08) {_yel(539.33):.2f})
  (dl-line "REBAR_MAIN"     74.08 {_yel(537.38):.2f} (- xs 0.08) {_yel(537.38):.2f})
  (dl-line "REBAR_MAIN"     74.08 {_yel(533.10):.2f} (+ x2 xlap) {_yel(533.10):.2f})
  (dl-line "REBAR_MAIN"     74.08 {_yel(527.77):.2f} (+ x2 xlap) {_yel(527.77):.2f})
  (dl-line "REBAR_WEB_SKIN" 74.08 {_yel(523.71):.2f} (- xs 0.08) {_yel(523.71):.2f})
  (dl-line "REBAR_WEB_SKIN" 74.08 {_yel(515.96):.2f} (- xs 0.08) {_yel(515.96):.2f})
  (dl-line "REBAR_MAIN"     74.08 {_yel(508.76):.2f} (- xs 0.08) {_yel(508.76):.2f})
  (dl-line "REBAR_MAIN"     74.08 {_yel(509.55):.2f} (+ x2 xlap) {_yel(509.55):.2f})
  (dl-line "REBAR_MAIN"     (- x2 xlap) {_yel(508.15):.2f} (- xs 0.08) {_yel(508.15):.2f})
  (dl-dim-h "GFC_DIM_LONG" (- x2 xlap) x2 yb yb 501.40 "")
  (dl-dim-h "GFC_DIM_LONG" x2 (+ x2 xlap) yb yb 501.40 "")

  ;; Representative vertical stirrups & bulb links in Zone-3 (End-Block/Taper), Zone-2 (Trans), Zone-1 (Mid)
  (setq xa3 (* 0.5 (+ x0 x1))
        xb3 (* 0.5 (+ x1 x2))
        xc2 (* 0.5 (+ x2 x3))
        xd1 (+ x3 (* 0.52 (- xs x3))))
  (dl-line "REBAR_STIRRUP" (- xa3 2.0) {_yel(535.8):.2f}  (- xa3 2.0) {_yel(543.4):.2f})
  (dl-line "REBAR_STIRRUP" (+ xa3 1.5) {_yel(508.76):.2f} (+ xa3 1.5) {_yel(543.4):.2f})
  (dl-line "REBAR_STIRRUP" xb3         {_yel(508.76):.2f} xb3         {_yel(543.4):.2f})
  (dl-line "REBAR_STIRRUP" (- xc2 1.8) {_yel(535.8):.2f}  (- xc2 1.8) {_yel(543.4):.2f})
  (dl-line "REBAR_STIRRUP" (+ xc2 1.8) {_yel(508.76):.2f} (+ xc2 1.8) {_yel(543.4):.2f})
  (dl-line "REBAR_STIRRUP" (- xd1 2.0) {_yel(535.8):.2f}  (- xd1 2.0) {_yel(543.4):.2f})
  (dl-line "REBAR_STIRRUP" (+ xd1 2.0) {_yel(508.76):.2f} (+ xd1 2.0) {_yel(543.4):.2f})

  (dl-line "REBAR_STIRRUP" (+ x1 4.0)   {_yel(508.15):.2f} (+ x1 4.0)   {_yel(516.8):.2f})
  (dl-line "REBAR_STIRRUP" (+ xc2 3.0)  {_yel(508.15):.2f} (+ xc2 3.0)  {_yel(516.8):.2f})
  (dl-line "REBAR_STIRRUP" (+ xd1 16.0) {_yel(508.15):.2f} (+ xd1 16.0) {_yel(516.8):.2f})

  ;; Bar-Mark Callouts & Leaders on BAR_LABELS
  (dl-bm  77.11 {y_el_bub:.2f} 3.05 "d3")
  (dl-text "BAR_LABELS" 83.40 {y_el_bub:.2f} 2.3 "+" 0.0 1 2 0.85)
  (dl-bm  89.68 {y_el_bub:.2f} 3.05 "e3")
  (dl-poly "BAR_LABELS" (list (list 92.73 {y_el_bub:.2f}) (list (+ xa3 0.2) {y_el_bub:.2f}) (list (+ xa3 0.2) {_yel(542.46):.2f}) (list (- xa3 2.0) {_yel(542.46):.2f})) nil)
  (dl-dot-on "BAR_LABELS" (- xa3 2.0) {_yel(540.5):.2f} 0.35)

  (dl-bm 101.58 {y_el_bub:.2f} 3.05 "h1")
  (dl-poly "BAR_LABELS" (list (list 98.53 {y_el_bub:.2f}) (list (+ xa3 1.5) {y_el_bub:.2f}) (list (+ xa3 1.5) {_yel(515.96):.2f})) nil)

  (dl-bm 111.50 {y_el_bub:.2f} 3.05 "a3")
  (dl-poly "BAR_LABELS" (list (list 114.55 {y_el_bub:.2f}) (list (+ xb3 2.0) {y_el_bub:.2f}) (list (+ xb3 2.0) {_yel(534.08):.2f}) (list xb3 {_yel(534.08):.2f})) nil)
  (dl-dot-on "BAR_LABELS" xb3 {_yel(534.08):.2f} 0.35)

  (dl-bm 122.00 {y_el_bub:.2f} 3.05 "d2")
  (dl-text "BAR_LABELS" 128.00 {y_el_bub:.2f} 2.3 "+" 0.0 1 2 0.85)
  (dl-bm 134.00 {y_el_bub:.2f} 3.05 "e2")
  (dl-poly "BAR_LABELS" (list (list 137.05 {y_el_bub:.2f}) (list (- xc2 1.8) {y_el_bub:.2f}) (list (- xc2 1.8) {_yel(542.46):.2f})) nil)
  (dl-dot-on "BAR_LABELS" (- xc2 1.8) {_yel(540.5):.2f} 0.35)

  (dl-bm 146.50 {y_el_bub:.2f} 3.05 "a2")
  (dl-poly "BAR_LABELS" (list (list 143.45 {y_el_bub:.2f}) (list (+ xc2 1.8) {y_el_bub:.2f}) (list (+ xc2 1.8) {_yel(534.08):.2f})) nil)
  (dl-dot-on "BAR_LABELS" (+ xc2 1.8) {_yel(534.08):.2f} 0.35)

  (dl-bm 157.50 {y_el_bub:.2f} 3.05 "b1")
  (dl-poly "BAR_LABELS" (list (list 154.45 {y_el_bub:.2f}) (list 152.50 {y_el_bub:.2f}) (list 152.50 {_yel(539.33):.2f})) nil)

  (dl-bm 169.00 {y_el_bub:.2f} 3.05 "c1")
  (dl-poly "BAR_LABELS" (list (list 165.95 {y_el_bub:.2f}) (list 164.00 {y_el_bub:.2f}) (list 164.00 {_yel(537.38):.2f})) nil)

  (dl-bm 180.50 {y_el_bub:.2f} 3.05 "i1")
  (dl-poly "BAR_LABELS" (list (list 177.45 {y_el_bub:.2f}) (list 175.00 {y_el_bub:.2f}) (list 175.00 {_yel(515.96):.2f})) nil)

  (dl-bm (- xd1 16.0) {y_el_bub:.2f} 3.05 "d1")
  (dl-text "BAR_LABELS" (- xd1 10.0) {y_el_bub:.2f} 2.3 "+" 0.0 1 2 0.85)
  (dl-bm (- xd1 4.0)  {y_el_bub:.2f} 3.05 "e1")
  (dl-poly "BAR_LABELS" (list (list (- xd1 0.95) {y_el_bub:.2f}) (list (- xd1 2.0) {_yel(542.46):.2f})) nil)
  (dl-dot-on "BAR_LABELS" (- xd1 2.0) {_yel(540.5):.2f} 0.35)

  (dl-bm (+ xd1 8.5) {y_el_bub:.2f} 3.05 "a1")
  (dl-poly "BAR_LABELS" (list (list (+ xd1 5.45) {y_el_bub:.2f}) (list (+ xd1 2.0) {y_el_bub:.2f}) (list (+ xd1 2.0) {_yel(534.08):.2f})) nil)
  (dl-dot-on "BAR_LABELS" (+ xd1 2.0) {_yel(534.08):.2f} 0.35)

  ;; DECK SLAB note
  (dl-poly "TEXT_LABELS" (list (list (+ xd1 24.0) {y_el_bub:.2f}) (list (+ xd1 20.5) {y_el_bub:.2f}) (list (+ xd1 20.5) {_yel(543.6):.2f})) nil)
  (dl-text "TEXT_LABELS" (+ xd1 24.8) {y_el_bub - 1.1:.2f} 3.0 "DECK SLAB" 0.0 0 0 0.88)

  ;; Mid-bulb j3, j2, j1 callouts
  (dl-bm (+ x1 10.5) {_yel(519.79):.2f} 3.05 "j3")
  (dl-poly "BAR_LABELS" (list (list (+ x1 7.45) {_yel(519.79):.2f}) (list (+ x1 4.0) {_yel(515.0):.2f})) nil)
  (dl-bm (+ xc2 9.5) {_yel(519.66):.2f} 3.05 "j2")
  (dl-poly "BAR_LABELS" (list (list (+ xc2 6.45) {_yel(519.66):.2f}) (list (+ xc2 3.0) {_yel(515.0):.2f})) nil)
  (dl-bm (+ xd1 22.5) {_yel(519.66):.2f} 3.05 "j1")
  (dl-poly "BAR_LABELS" (list (list (+ xd1 19.45) {_yel(519.66):.2f}) (list (+ xd1 16.0) {_yel(515.0):.2f})) nil)

  ;; Bottom row k1a, k1, g1 callouts
  (dl-bm  85.24 500.06 3.35 "k1a")
  (dl-poly "BAR_LABELS" (list '(88.59 500.06) '(90.8 500.06) (list 90.8 {_yel(509.55):.2f})) nil)

  (dl-bm (- x2 14.0) 500.27 3.35 "k1")
  (dl-poly "BAR_LABELS" (list (list (- x2 10.65) 500.27) (list (- x2 3.0) {_yel(508.15):.2f})) nil)

  (dl-bm (+ x2 14.0) 500.27 3.35 "k1a")
  (dl-poly "BAR_LABELS" (list (list (+ x2 10.65) 500.27) (list (+ x2 3.0) {_yel(509.55):.2f})) nil)

  (dl-bm (+ xd1 4.0) 501.50 3.05 "g1")
  (dl-poly "BAR_LABELS" (list (list (+ xd1 0.95) 501.50) (list (- xd1 2.0) 501.50) (list (- xd1 2.0) {_yel(508.76):.2f})) nil)

  ;; Native Associative Horizontal & Vertical Dimensions (100% Parametric with span, girderD & slabT!)
  (dl-dim-v "GFC_DIM_LONG" yb ygtop  x0 x0 67.60 "")
  (dl-dim-v "GFC_DIM_LONG" yb ydslab x0 x0 62.40 "")

  (dl-dim-h "GFC_DIM_LONG" x0 x1 ydslab ygtop  {y_el_dim_top:.2f} "")
  (dl-dim-h "GFC_DIM_LONG" x1 x2 ygtop  ygtop  {y_el_dim_top:.2f} "")
  (dl-dim-h "GFC_DIM_LONG" x2 x3 ygtop  ygtop  {y_el_dim_top:.2f} "")
  (dl-dim-h "GFC_DIM_LONG" x3 xs ygtop  ydslab {y_el_dim_top:.2f} "")

  (dl-dim-h "GFC_DIM_LONG" x0 x1 yb yb 493.80 "")
  (dl-dim-h "GFC_DIM_LONG" x1 x2 yb yb 493.80 "")
  (dl-dim-h "GFC_DIM_LONG" x2 xs yb yb 493.80 "")
  (dl-dim-h "GFC_DIM_LONG" x0 xs 493.80 493.80 489.20 "")

  ;; Section Cut Arrows A-A, B-B, C-C, D-D
  (dl-sec-cut-top xa3 {y_el_cut_b:.2f} {y_el_cut_t:.2f} "A")
  (dl-sec-cut-top xb3 {y_el_cut_b:.2f} {y_el_cut_t:.2f} "B")
  (dl-sec-cut-top xc2 {y_el_cut_b:.2f} {y_el_cut_t:.2f} "C")
  (dl-sec-cut-top (+ x3 (* 0.25 (- xs x3))) {y_el_cut_b:.2f} {y_el_cut_t:.2f} "D")

  (dl-sec-cut-bot xa3 487.5 478.5 "A")
  (dl-sec-cut-bot xb3 487.5 478.5 "B")
  (dl-sec-cut-bot xc2 487.5 478.5 "C")
  (dl-sec-cut-bot (+ x3 (* 0.25 (- xs x3))) 487.5 478.5 "D")

  (dl-symmetry-mark xs 488.0 {y_el_dim_top + 2.0:.2f} {y_el_bub + 2.8:.2f})

  (dl-title-ul 205.0 469.5 3.6 "ELEVATION SHOWING REINF.DETAILS")
  (dl-title-ul 205.0 463.8 3.6 "OF LONGITUDINAL GIRDER")
  (dl-text "VIEW_TITLES" 205.0 458.8 2.4 "(SCALE 1:{s_long})" 0.0 1 0 0.85)
)

;; ----------------------------------------------------------------------------
;; 4. VIEW 2: HALF PLAN SHOWING WEB REINF. DETAILS (SCALE 1:{s_long})
;; ----------------------------------------------------------------------------
(defun dl-draw-web-plan ()
  (setq x0 73.58
        x1 (+ x0 (/ {float(eb_mm):.1f} {float(s_long):.1f}))
        x2 (+ x1 (/ {float(tap_mm):.1f} {float(s_long):.1f}))
        x3 (+ x2 (/ 600.0 {float(s_long):.1f}))
        xs (+ x0 (/ {float(half_sp):.1f} {float(s_long):.1f}))
        yc 418.72
        yb0 (- yc {pw_bulb:.2f})
        yt0 (+ yc {pw_bulb:.2f})
        yw0 (- yc {pw_web:.2f})
        yw1 (+ yc {pw_web:.2f}))

  (dl-line "CONCRETE" 77.55 yt0 77.55 435.95)
  (dl-line "CONCRETE" 82.89 yt0 82.89 435.95)
  (dl-break-h 76.2 84.2 435.95)
  (dl-line "CONCRETE" 77.55 409.41 77.55 yb0)
  (dl-line "CONCRETE" 82.89 409.41 82.89 yb0)
  (dl-break-h 76.2 84.2 409.41)

  (dl-line "CONCRETE" (- xs 2.00) yw1 (- xs 2.00) 436.67)
  (dl-line "CONCRETE" (- xs 2.00) 409.02 (- xs 2.00) yw0)
  (dl-break-h (- xs 3.4) (+ xs 1.3) 436.67)
  (dl-break-h (- xs 3.4) (+ xs 1.3) 409.02)

  (dl-line "CONCRETE" x0 yb0 x0 yt0)
  (dl-line "CONCRETE" x0 yt0 77.55 yt0)
  (dl-line "CONCRETE" 82.89 yt0 x1 yt0)
  (dl-line "CONCRETE" x1 yt0 x2 yw1)
  (dl-line "CONCRETE" x2 yw1 (- xs 2.00) yw1)
  (dl-line "CONCRETE" x0 yb0 77.55 yb0)
  (dl-line "CONCRETE" 82.89 yb0 x1 yb0)
  (dl-line "CONCRETE" x1 yb0 x2 yw0)
  (dl-line "CONCRETE" x2 yw0 (- xs 2.00) yw0)

  (dl-line "REBAR_MAIN" 78.23 409.41 78.23 435.95)
  (dl-line "REBAR_MAIN" 82.25 409.41 82.25 435.95)
  (dl-line "REBAR_MAIN" (- xs 1.30) 409.02 (- xs 1.30) 436.67)

  (dl-poly "REBAR_MAIN" (list (list 74.55 (- yt0 1.4)) (list 74.55 (- yt0 0.65)) (list x1 (- yt0 0.65)) (list x2 (- yw1 0.55)) (list x3 (- yw1 0.55))) nil)
  (dl-poly "REBAR_MAIN" (list (list 74.55 (+ yb0 1.4)) (list 74.55 (+ yb0 0.65)) (list x1 (+ yb0 0.65)) (list x2 (+ yw0 0.55)) (list x3 (+ yw0 0.55))) nil)

  (dl-line "REBAR_WEB_SKIN" 76.24 (- yw1 0.55) xs (- yw1 0.55))
  (dl-line "REBAR_WEB_SKIN" 76.24 (+ yw0 0.55) xs (+ yw0 0.55))

  (dl-bm  95.36 429.50 3.05 "h1")
  (dl-poly "BAR_LABELS" (list (list 92.31 429.50) (list 86.87 429.50) (list 86.87 (+ yb0 0.65))) nil)
  (dl-bm 111.44 429.50 3.05 "i1")
  (dl-poly "BAR_LABELS" (list (list 108.39 429.50) (list 102.66 429.50) (list 102.66 (+ yw0 0.55))) nil)

  (dl-text "TEXT_LABELS" 133.5 438.2 2.05 "DOWEL BARS FOR END CROSS & INTERMEDIATE GIRDER SHALL BE LEFT IN" 0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" 133.5 435.4 2.05 "POSITION WHILE CASTING OF LONGITUDINAL GIRDER" 0.0 0 0 0.84)
  (dl-arrow "TEXT_LABELS" 131.5 434.34 82.25 434.34 2.0 0.65)
  (dl-line  "TEXT_LABELS" 131.5 434.34 82.25 434.34)

  (dl-dim-h "GFC_DIM_LONG" x0 x1 yb0 yb0 403.50 "")
  (dl-dim-h "GFC_DIM_LONG" x1 x2 yb0 yw0 403.50 "")
  (dl-dim-h "GFC_DIM_LONG" x2 x3 yw0 yw0 403.50 "")

  (dl-symmetry-mark xs 402.0 450.0 445.13)
  (dl-title-ul 205.0 392.0 3.6 "HALF PLAN SHOWING WEB REINF.DETAILS")
  (dl-title-ul 205.0 386.3 3.6 "OF LONGITUDINAL GIRDER")
  (dl-text "VIEW_TITLES" 205.0 381.3 2.4 "(SCALE 1:{s_long})" 0.0 1 0 0.85)
)

;; ----------------------------------------------------------------------------
;; 5. VIEW 3: HALF PLAN SHOWING BOTTOM FLANGE REINF. (SCALE 1:{s_long})
;; ----------------------------------------------------------------------------
(defun dl-draw-flange-plan ()
  (setq x0 73.58
        x1 (+ x0 (/ {float(eb_mm):.1f} {float(s_long):.1f}))
        x2 (+ x1 (/ {float(tap_mm):.1f} {float(s_long):.1f}))
        x3 (+ x2 (/ {float(trans_mm):.1f} {float(s_long):.1f}))
        xs (+ x0 (/ {float(half_sp):.1f} {float(s_long):.1f}))
        xlap {lap_draw:.2f}
        yc 356.24
        yb0 (- yc {pw_bulb:.2f})
        yt0 (+ yc {pw_bulb:.2f})
        yw0 (- yc {pw_web:.2f})
        yw1 (+ yc {pw_web:.2f}))

  (dl-rect "CONCRETE" x0 yb0 xs yt0)
  (dl-line "CONCRETE" x1 yt0 x2 yw1)
  (dl-line "CONCRETE" x2 yw1 xs yw1)
  (dl-line "CONCRETE" x1 yb0 x2 yw0)
  (dl-line "CONCRETE" x2 yw0 xs yw0)

  (dl-line "REBAR_MAIN" 74.25 (- yt0 0.65) (+ x2 xlap) (- yt0 0.65))
  (dl-line "REBAR_MAIN" (- x2 xlap) (- yt0 1.05) xs (- yt0 1.05))
  (dl-line "REBAR_MAIN" 74.25 (+ yc 1.15) xs (+ yc 1.15))
  (dl-line "REBAR_MAIN" 74.25 (- yc 1.15) xs (- yc 1.15))
  (dl-line "REBAR_MAIN" 74.25 (+ yb0 0.65) (+ x2 xlap) (+ yb0 0.65))
  (dl-line "REBAR_MAIN" (- x2 xlap) (+ yb0 1.05) xs (+ yb0 1.05))

  (dl-line "REBAR_STIRRUP" (* 0.5 (+ x1 x2)) (+ yb0 0.4) (* 0.5 (+ x1 x2)) (- yt0 0.4))
  (dl-line "REBAR_STIRRUP" (* 0.5 (+ x2 x3)) (+ yb0 0.4) (* 0.5 (+ x2 x3)) (- yt0 0.4))
  (dl-line "REBAR_STIRRUP" (+ x3 (* 0.35 (- xs x3))) (+ yb0 0.4) (+ x3 (* 0.35 (- xs x3))) (- yt0 0.4))

  (dl-bm  94.04 367.09 3.35 "k1a")
  (dl-poly "BAR_LABELS" (list (list 90.69 367.09) (list 88.35 367.09) (list 88.35 (+ yb0 0.65))) nil)
  (dl-bm (+ x3 18.0) 366.59 3.05 "g1")
  (dl-poly "BAR_LABELS" (list (list (+ x3 14.95) 366.59) (list (+ x3 12.0) (- yc 1.15))) nil)
  (dl-bm (+ x3 42.0) 366.67 3.35 "k1")
  (dl-poly "BAR_LABELS" (list (list (+ x3 38.65) 366.67) (list (+ x3 35.0) (+ yb0 1.05))) nil)

  (dl-dim-h "GFC_DIM_LONG" (- x2 xlap) x2 yb0 yb0 345.80 "")
  (dl-dim-h "GFC_DIM_LONG" x2 (+ x2 xlap) yb0 yb0 345.80 "")
  (dl-dim-h "GFC_DIM_LONG" x0 x1 yb0 yb0 337.31 "")
  (dl-dim-h "GFC_DIM_LONG" x1 x2 yb0 yb0 337.31 "")
  (dl-dim-h "GFC_DIM_LONG" x2 x3 yb0 yb0 337.31 "")
  (dl-dim-h "GFC_DIM_LONG" x3 xs yb0 yb0 337.31 "")
  (dl-dim-h "GFC_DIM_LONG" x0 xs 337.31 337.31 331.72 "")

  (dl-symmetry-mark xs 330.0 379.0 374.31)
  (dl-title-ul 205.0 315.3 3.6 "HALF PLAN SHOWING BOTTOM FLANGE")
  (dl-title-ul 205.0 309.6 3.6 "REINF. OF LONGITUDINAL GIRDER")
  (dl-text "TEXT_LABELS" 161.2 301.5 2.15 "(BAR MARK" 0.0 0 2 0.85)
  (dl-bm 180.06 301.52 2.65 "a1")
  (dl-text "TEXT_LABELS" 184.5 301.5 2.15 "," 0.0 0 2 0.85)
  (dl-bm 191.16 301.52 2.65 "a2")
  (dl-text "TEXT_LABELS" 196.8 301.5 2.15 "&" 0.0 0 2 0.85)
  (dl-bm 203.90 301.52 2.65 "a3")
  (dl-text "TEXT_LABELS" 208.5 301.5 2.15 "NOT SHOWN FOR CLARITY)" 0.0 0 2 0.85)
  (dl-text "VIEW_TITLES" 205.0 296.0 2.4 "(SCALE 1:{s_long})" 0.0 1 0 0.85)
)

;; ----------------------------------------------------------------------------
;; 6. VIEW 4: DETAIL OF {b["m"]["dia"]} DIA MESH TYPE 'm1' (SCALE 1:10)
;; ----------------------------------------------------------------------------
(defun dl-draw-mesh-m1 ()
  (setq xL 100.84 xR 168.34 yB 173.10 yT 240.60 pitch 7.50 rad 3.75)
  (dl-rect "REBAR_MESH" xL yB xR yT)
  (setq i 0)
  (while (<= i 9)
    (setq y (+ yB (* i pitch)))
    (dl-line "REBAR_MESH" (+ xL rad) y (- xR rad) y)
    (if (< i 9)
      (if (= (rem i 2) 0)
        (dl-arc "REBAR_MESH" (- xR rad) (+ y rad) rad 270.0 90.0)
        (dl-arc "REBAR_MESH" (+ xL rad) (+ y rad) rad 90.0 270.0)
      )
    )
    (setq i (1+ i))
  )
  (setq j 0)
  (while (<= j 9)
    (setq x (+ xL (* j pitch)))
    (dl-line "REBAR_MESH" x (+ yB rad) x (- yT rad))
    (if (< j 9)
      (if (= (rem j 2) 1)
        (dl-arc "REBAR_MESH" (+ x rad) (- yT rad) rad 0.0 180.0)
        (dl-arc "REBAR_MESH" (+ x rad) (+ yB rad) rad 180.0 360.0)
      )
    )
    (setq j (1+ j))
  )
  (dl-dim-h "GFC_DIM_10" xL xR yT yT 258.19 "")
  (dl-dim-h "GFC_DIM_10" (+ xL (* 2 pitch)) (+ xL (* 3 pitch)) yT yT 250.27 "{b['m']['end']} (TYP.)")
  (dl-dim-v "GFC_DIM_10" yB yT xL xL 83.27 "")
  (dl-dim-v "GFC_DIM_10" (+ yB (* 2 pitch)) (+ yB (* 3 pitch)) xL xL 91.19 "{b['m']['end']} (TYP.)")

  (dl-title-ul 134.6 155.5 3.8 "DETAIL OF {b['m']['dia']} %%c")
  (dl-title-ul 134.6 149.2 3.8 "MESH TYPE 'm1'")
  (dl-text "VIEW_TITLES" 134.6 143.8 2.4 "(SCALE-1:10)" 0.0 1 0 0.85)
  (dl-text "TEXT_LABELS" 134.6 139.8 2.3 "(IN TWO LAYERS ABOVE BEARING)" 0.0 1 0 0.85)
)

;; ----------------------------------------------------------------------------
;; 7. PARAMETRIC CROSS-SECTION GENERATOR AT SCALE 1:{s_sec} (SECTIONS A-A..D-D)
;; ----------------------------------------------------------------------------
(defun dl-draw-cross-section (cx yb mode sec-title d-mk e-mk a-mk j-mk)
  (setq hw-tf {hw_tf:.2f}
        hw-b  {hw_bulb:.2f}
        hw-w  {hw_web:.2f}
        hw
          (cond
            ((= mode "AA") hw-b)
            ((= mode "BB") {hw_tap:.2f})
            (T              hw-w)
          )
        y-tf-top (+ yb {h_sec:.2f})
        y-tf-lip (- y-tf-top 6.00)
        y-tf-web (- y-tf-lip 3.80)
        y-bulb-lip (+ yb 8.50)
        y-bulb-web (if (= mode "BB") (+ yb 13.00) (+ yb 16.00))
        cov-s {cov_s:.2f})

  ;; 1. Concrete Outline
  (if (= mode "AA")
    (dl-poly "CONCRETE"
      (list
        (list (- cx hw-b)  yb)
        (list (+ cx hw-b)  yb)
        (list (+ cx hw-b)  y-tf-web)
        (list (+ cx hw-tf) y-tf-lip)
        (list (+ cx hw-tf) y-tf-top)
        (list (- cx hw-tf) y-tf-top)
        (list (- cx hw-tf) y-tf-lip)
        (list (- cx hw-b)  y-tf-web)
      )
      T
    )
    (dl-poly "CONCRETE"
      (list
        (list (- cx hw-b)  yb)
        (list (+ cx hw-b)  yb)
        (list (+ cx hw-b)  y-bulb-lip)
        (list (+ cx hw)    y-bulb-web)
        (list (+ cx hw)    y-tf-web)
        (list (+ cx hw-tf) y-tf-lip)
        (list (+ cx hw-tf) y-tf-top)
        (list (- cx hw-tf) y-tf-top)
        (list (- cx hw-tf) y-tf-lip)
        (list (- cx hw)    y-tf-web)
        (list (- cx hw)    y-bulb-web)
        (list (- cx hw-b)  y-bulb-lip)
      )
      T
    )
  )

  ;; 2. Top Flange Hairpin (d) + Projecting Deck Shear Loop (e)
  (setq y-proj (+ y-tf-top 7.50)
        x-tf-in (- hw-tf cov-s)
        x-sh-in (* 0.72 x-tf-in))
  (dl-poly "REBAR_STIRRUP"
    (list
      (list (- cx (* 0.45 hw-w)) (- y-tf-web 2.4))
      (list (+ cx x-sh-in) (+ y-tf-lip 1.0))
      (list (+ cx x-sh-in) y-proj)
      (list (- cx x-sh-in) y-proj)
      (list (- cx x-sh-in) (+ y-tf-lip 1.0))
      (list (+ cx (* 0.45 hw-w)) (- y-tf-web 2.4))
    )
    nil
  )
  (dl-poly "REBAR_STIRRUP"
    (list
      (list (- cx (* 0.55 x-tf-in)) (- y-tf-lip 1.2))
      (list (- cx x-tf-in) (+ y-tf-lip 0.4))
      (list (- cx x-tf-in) (- y-tf-top cov-s))
      (list (+ cx x-tf-in) (- y-tf-top cov-s))
      (list (+ cx x-tf-in) (+ y-tf-lip 0.4))
      (list (+ cx (* 0.55 x-tf-in)) (- y-tf-lip 1.2))
    )
    nil
  )

  ;; 3. Main Vertical Web Stirrups (a3 4L / a2 2L / a1 2L)
  (setq y-st-bot (+ yb cov-s)
        x-w-in (max 2.2 (- hw-w cov-s)))
  (if (or (= mode "AA") (= mode "BB"))
    (progn
      (setq x-out (max (+ x-w-in 2.0) (- hw cov-s)))
      (dl-rect "REBAR_STIRRUP" (- cx x-out)  y-st-bot (+ cx x-out)  y-proj)
      (dl-rect "REBAR_STIRRUP" (- cx x-w-in) y-st-bot (+ cx x-w-in) y-proj)
      (dl-line "REBAR_STIRRUP" (+ cx x-out)  y-proj (+ cx (- x-out 1.6))  (- y-proj 1.6))
      (dl-line "REBAR_STIRRUP" (+ cx x-w-in) y-proj (+ cx (- x-w-in 1.5)) (- y-proj 1.5))
    )
    (progn
      (dl-rect "REBAR_STIRRUP" (- cx x-w-in) y-st-bot (+ cx x-w-in) y-proj)
      (dl-line "REBAR_STIRRUP" (+ cx x-w-in) y-proj (+ cx (- x-w-in 1.5)) (- y-proj 1.5))
    )
  )

  ;; 4. Bottom Bulb Splayed Confinement Link (j3/j2/j1) outside solid Section A-A
  (if (/= mode "AA")
    (progn
      (setq x-b-in (- hw-b cov-s))
      (dl-poly "REBAR_STIRRUP"
        (list
          (list (- cx (* 0.5 x-w-in)) (+ yb 22.0))
          (list (- cx (* 0.5 x-w-in)) (+ yb 18.0))
          (list (+ cx x-b-in) (+ y-bulb-lip 0.2))
          (list (+ cx x-b-in) y-st-bot)
          (list (- cx x-b-in) y-st-bot)
          (list (- cx x-b-in) (+ y-bulb-lip 0.2))
          (list (+ cx (* 0.5 x-w-in)) (+ yb 18.0))
          (list (+ cx (* 0.5 x-w-in)) (+ yb 22.0))
        )
        nil
      )
    )
  )

  ;; 5. Longitudinal Rebar Dots (b1, c1, h1/i1, k1/k1a, g1)
  (foreach dx '({b1_dxs})
    (dl-dot (+ cx dx) (- y-tf-top (+ cov-s 0.45)) 0.42)
  )
  (foreach dx '({c1_dxs})
    (dl-dot (+ cx dx) (- y-tf-lip 0.4) 0.38)
  )
  (setq r 0)
  (setq web-span-y (- y-tf-web (+ yb 24.0)))
  (setq web-step (/ web-span-y (float (max 1 (1- {n_web_rows})))))
  (while (< r {n_web_rows})
    (setq yw (+ yb 24.0 (* r web-step)))
    (if (or (= mode "AA") (= mode "BB"))
      (progn
        (setq xo (- hw (+ cov-s 0.4)))
        (dl-dot (- cx xo) yw 0.38)
        (dl-dot (+ cx xo) yw 0.38)
        (dl-dot (- cx (- x-w-in 0.35)) yw 0.38)
        (dl-dot (+ cx (- x-w-in 0.35)) yw 0.38)
      )
      (progn
        (dl-dot (- cx (- x-w-in 0.35)) yw 0.38)
        (dl-dot (+ cx (- x-w-in 0.35)) yw 0.38)
      )
    )
    (setq r (1+ r))
  )

  ;; Bulb side bars k1a / k1
  (setq k 0)
  (while (< k {n_k_rows})
    (setq yk (+ yb 9.2 (* k 2.1)))
    (setq xk (if (= mode "AA") (- hw-b (+ cov-s 0.4)) (if (= mode "BB") (- hw (+ cov-s 0.4)) (- hw-b (+ cov-s (* k 1.4))))))
    (dl-dot (- cx (max 2.0 xk)) yk 0.38)
    (dl-dot (+ cx (max 2.0 xk)) yk 0.38)
    (setq k (1+ k))
  )

  ;; g1 bottom bulb soffit bars + comb leader
  (foreach dx '({g1_dxs})
    (dl-dot (+ cx dx) (+ yb cov-s 0.55) 0.46)
    (dl-line "BAR_LABELS" (+ cx dx) (+ yb cov-s 0.55) (+ cx dx) (- yb 6.8))
  )
  (dl-line "BAR_LABELS" (- cx (- hw-b cov-s)) (- yb 6.8) (+ cx hw-b 4.5) (- yb 6.8))
  (dl-bm (+ cx hw-b 8.0) (- yb 6.8) 3.30 "g1")

  ;; Key Section Callouts on BAR_LABELS & TEXT_LABELS
  (dl-bm cx (+ y-proj 11.5) 2.65 "b1")
  (dl-line "BAR_LABELS" cx (- y-tf-top cov-s) cx (+ y-proj 8.85))
  (dl-bm (- cx 8.0) (+ y-proj 6.5) 2.65 d-mk)
  (dl-line "BAR_LABELS" (- cx 8.0) (- y-tf-top cov-s) (- cx 8.0) (+ y-proj 3.85))
  (dl-bm (+ cx hw-tf 6.5) (- y-proj 1.2) 2.65 e-mk)
  (dl-line "BAR_LABELS" (+ cx x-sh-in) (- y-proj 1.2) (+ cx hw-tf 3.85) (- y-proj 1.2))
  (dl-bm (+ cx hw-tf 5.5) (- y-tf-lip 1.2) 2.65 "c1")
  (dl-line "BAR_LABELS" (+ cx (* 0.7 hw-tf)) (- y-tf-lip 1.2) (+ cx hw-tf 2.85) (- y-tf-lip 1.2))

  (dl-bm (+ cx hw-b 6.5) (+ yb (* 0.42 {h_sec:.2f})) 3.20 a-mk)
  (dl-line "BAR_LABELS" (+ cx (if (or (= mode "AA") (= mode "BB")) (- hw cov-s) x-w-in)) (+ yb (* 0.42 {h_sec:.2f})) (+ cx hw-b 3.3) (+ yb (* 0.42 {h_sec:.2f})))

  (dl-bm (+ cx hw-b 6.5) (+ yb 14.5) 3.20 (if (or (= mode "AA") (= mode "BB")) "k1a" "k1"))
  (dl-line "BAR_LABELS" (+ cx (- hw-b cov-s)) (+ yb 14.5) (+ cx hw-b 3.3) (+ yb 14.5))

  (if (/= mode "AA")
    (progn
      (dl-bm (- cx hw-b 6.5) (+ yb 5.5) 3.20 j-mk)
      (dl-line "BAR_LABELS" (- cx (- hw-b cov-s)) (+ yb 5.5) (- cx hw-b 3.3) (+ yb 5.5))
    )
  )

  (if (or (= mode "AA") (= mode "BB"))
    (progn
      (dl-bm (- cx hw-b 6.5) (+ yb (* 0.62 {h_sec:.2f})) 2.65 "h1")
      (dl-text "TEXT_LABELS" (- cx hw-b 5.8) (+ yb (* 0.67 {h_sec:.2f})) 2.0 "OUTER B/F" 90.0 0 0 0.84)
      (dl-bm (- cx hw-b 6.5) (+ yb (* 0.34 {h_sec:.2f})) 2.65 "i1")
      (dl-text "TEXT_LABELS" (- cx hw-b 5.8) (+ yb (* 0.39 {h_sec:.2f})) 2.0 "INNER B/F" 90.0 0 0 0.84)
    )
    (progn
      (dl-bm (- cx hw-b 5.5) (+ yb (* 0.46 {h_sec:.2f})) 2.65 "i1")
      (dl-text "TEXT_LABELS" (- cx hw-b 4.8) (+ yb (* 0.51 {h_sec:.2f})) 2.05 "BOTH FACE" 90.0 0 0 0.84)
    )
  )

  ;; Parametric Concrete Outer Width, Web & Depth Dimensions Across ALL Sections A-A..D-D (K-122 / K-125)
  (dl-dim-h "GFC_DIM_SEC" (- cx hw-b)  (+ cx hw-b)  yb       yb       (- yb 12.2)       "")
  (dl-dim-h "GFC_DIM_SEC" (- cx hw-tf) (+ cx hw-tf) y-tf-top y-tf-top (+ y-proj 15.8)   "")
  (if (or (= mode "CC") (= mode "DD"))
    (dl-dim-h "GFC_DIM_SEC" (- cx hw-w) (+ cx hw-w) (+ yb (* 0.50 {h_sec:.2f})) (+ yb (* 0.50 {h_sec:.2f})) (+ yb (* 0.56 {h_sec:.2f})) "")
  )
  (if (or (= mode "BB") (= mode "DD"))
    (dl-dim-v "GFC_DIM_SEC" yb y-tf-top (+ cx hw-tf) (+ cx hw-tf) (+ cx hw-tf 13.5) "")
  )

  (dl-title-ul cx (- yb 20.8) 3.9 sec-title)
  (dl-text "VIEW_TITLES" cx (- yb 25.8) 2.4 "(SCALE 1:{s_sec})" 0.0 1 0 0.85)
)

;; ----------------------------------------------------------------------------
;; 8. LIVE SCHEDULE OF BEAM REINFORCEMENT + BBS & PT SUMMARY BOX
;; ----------------------------------------------------------------------------
(defun dl-draw-schedule ()
  (setq x0 689.65 x1 701.67 x2 721.66 x3 750.95 x4 796.71)
  (dl-title-ul-on "VIEW_TITLES" 743.0 568.2 3.1 "SCHEDULE OF BEAM REINFORCEMENT")

  (dl-rect "SCHEDULE_GRID" x0 342.60 x4 564.81)
  (dl-line "SCHEDULE_GRID" x1 342.60 x1 564.81)
  (dl-line "SCHEDULE_GRID" x2 555.29 x2 564.81)
  (dl-line "SCHEDULE_GRID" x2 342.60 x2 521.76)
  (dl-line "SCHEDULE_GRID" x3 342.60 x3 564.81)

  (dl-line "SCHEDULE_GRID" x0 555.29 x4 555.29)
  (dl-text "SCHEDULE_TEXT" 695.66 561.0 1.95 "BAR"  0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 695.66 557.8 1.95 "MKD." 0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 711.66 561.3 1.95 "DIA OF BAR" 0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 711.66 557.8 1.95 "(mm)"       0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 736.30 561.3 1.95 "SPACINGS/NOS." 0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 736.30 557.8 1.95 "(mm)"          0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 773.83 559.8 2.05 "SHAPE" 0.0 1 2 0.85)

  (foreach yr '(545.13 534.97 521.76 508.59 497.04 484.80 473.20 461.52 450.51 437.35 426.64 417.28 407.97 399.03 388.20 376.98 365.72 354.16)
    (dl-line "SCHEDULE_GRID" x0 yr x4 yr)
  )

  ;; a1, a2, a3
  (dl-bm 695.68 550.2 2.95 "a1")
  (dl-text "SCHEDULE_TEXT"   706.5 551.6 1.95 "2L {b['a']['dia']}%%c STIRRUP"      0.0 0 2 0.82)
  (dl-text "SCHEDULE_TEXT"   706.5 548.2 1.90 "@{b['a']['mid']} C/C ({n_a1} NOS)"   0.0 0 2 0.80)
  (dl-rect "SCHEDULE_SHAPES" 770.2 546.5 775.0 554.0)
  (dl-line "SCHEDULE_SHAPES" 775.0 554.0 773.8 552.8)

  (dl-bm 695.68 540.0 2.95 "a2")
  (dl-text "SCHEDULE_TEXT"   706.5 541.6 1.95 "2L {b['a']['dia']}%%c STIRRUP"      0.0 0 2 0.82)
  (dl-text "SCHEDULE_TEXT"   706.5 538.2 1.90 "@{b['a']['trans']} C/C ({n_a2} NOS)" 0.0 0 2 0.80)
  (dl-rect "SCHEDULE_SHAPES" 770.2 536.3 775.0 543.8)
  (dl-text "SCHEDULE_TEXT"   780.5 541.5 1.85 "VARYING" 0.0 0 2 0.84)

  (dl-bm 695.68 528.6 2.95 "a3")
  (dl-text "SCHEDULE_TEXT"   706.5 530.2 1.95 "{a3_legs_lbl} {b['a']['dia']}%%c STIRRUP" 0.0 0 2 0.82)
  (dl-text "SCHEDULE_TEXT"   706.5 526.8 1.90 "@{b['a']['end']} C/C ({n_a3} NOS)"        0.0 0 2 0.80)
  (dl-rect "SCHEDULE_SHAPES" 767.6 524.2 775.0 532.2)
  (dl-rect "SCHEDULE_SHAPES" 769.8 524.2 772.8 532.2)
  (dl-text "SCHEDULE_TEXT"   775.6 528.2 1.80 "SIZE VARYING" 0.0 0 2 0.82)

  ;; b1 & c1
  (dl-bm 695.68 515.39 2.95 "b1")
  (dl-text "SCHEDULE_TEXT"   711.5 515.39 2.05 "{b['b']['dia']}"      0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT"   735.5 515.39 2.05 "{b['b']['qty']} NOS"  0.0 1 2 0.85)
  (dl-line "SCHEDULE_SHAPES" 759.0 515.66 782.0 515.66)

  (dl-bm 695.68 502.22 2.95 "c1")
  (dl-text "SCHEDULE_TEXT"   711.5 502.8 2.05 "{b['c']['dia']}"       0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT"   735.5 502.8 2.05 "2X{c_half} NOS"        0.0 1 2 0.85)
  (dl-line "SCHEDULE_SHAPES" 759.0 503.68 782.0 503.68)

  ;; d1, d2, d3
  (foreach row '((490.9 "d1" "{b['d']['mid']} C/C ({n_d1}N)") (479.0 "d2" "{b['d']['trans']} C/C ({n_d2}N)") (467.4 "d3" "{b['d']['end']} C/C ({n_d3}N)"))
    (setq ym (car row) mk (cadr row) sp (caddr row))
    (dl-bm 695.68 ym 2.95 mk)
    (dl-text "SCHEDULE_TEXT" 711.5 ym 2.05 "{b['d']['dia']}" 0.0 1 2 0.85)
    (dl-text "SCHEDULE_TEXT" 735.5 ym 1.85 sp                0.0 1 2 0.80)
    (dl-poly "SCHEDULE_SHAPES" (list (list 764.5 (- ym 1.3)) (list 761.2 (- ym 0.4)) (list 761.2 (+ ym 1.5)) (list 775.8 (+ ym 1.5)) (list 775.8 (- ym 0.4)) (list 772.5 (- ym 1.3))) nil)
  )

  ;; e1, e2, e3
  (foreach row '((456.0 "e1" "{b['e']['mid']} C/C ({n_e1}N)") (444.0 "e2" "{b['e']['trans']} C/C ({n_e2}N)") (432.0 "e3" "{b['e']['end']} C/C ({n_e3}N)"))
    (setq ym (car row) mk (cadr row) sp (caddr row))
    (dl-bm 695.68 ym 2.95 mk)
    (dl-text "SCHEDULE_TEXT" 711.5 ym 2.05 "{b['e']['dia']}" 0.0 1 2 0.85)
    (dl-text "SCHEDULE_TEXT" 735.5 (+ ym 0.8) 1.85 sp        0.0 1 2 0.80)
    (dl-poly "SCHEDULE_SHAPES" (list (list 766.8 (- ym 4.8)) (list 766.8 (- ym 3.6)) (list 772.2 (- ym 1.2)) (list 772.2 (+ ym 4.2)) (list 764.4 (+ ym 4.2)) (list 764.4 (- ym 1.2)) (list 769.8 (- ym 3.6)) (list 769.8 (- ym 4.8))) nil)
    (dl-text "SCHEDULE_TEXT" 774.2 (- ym 3.8) 1.95 "150" 0.0 0 2 0.84)
  )

  ;; g1, h1, i1
  (dl-bm 695.68 421.87 2.95 "g1")
  (dl-text "SCHEDULE_TEXT"   711.5 421.87 2.05 "{b['g']['dia']}"      0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT"   735.5 421.87 2.05 "{b['g']['qty']} NOS." 0.0 1 2 0.85)
  (dl-line "SCHEDULE_SHAPES" 758.0 422.40 781.0 422.40)

  (dl-bm 695.68 412.60 2.95 "h1")
  (dl-text "SCHEDULE_TEXT"   711.5 412.0 2.05 "{b['h']['dia']}"       0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT"   735.5 414.3 1.95 "2X{h_half} NOS"        0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT"   735.5 410.5 1.95 "(EQ. SPACE)"           0.0 1 2 0.82)
  (dl-poly "SCHEDULE_SHAPES" '((758.2 414.2) (757.0 414.2) (757.0 410.8) (765.0 410.8) (772.8 412.0) (781.6 412.0)) nil)

  (dl-bm 695.68 404.05 2.95 "i1")
  (dl-text "SCHEDULE_TEXT"   711.5 403.5 2.05 "{b['i']['dia']}"       0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT"   735.5 405.5 1.95 "2X{i_half} NOS"        0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT"   735.5 401.6 1.95 "(EQ. SPACE)"           0.0 1 2 0.82)
  (dl-line "SCHEDULE_SHAPES" 758.1 403.31 781.2 403.31)

  ;; j1, j2, j3
  (foreach row '((393.6 "j1" "{b['j']['mid']} C/C ({n_j1}N)" "a1")
                 (382.6 "j2" "{b['j']['trans']} C/C ({n_j2}N)" "a2")
                 (371.3 "j3" "{b['j']['end']} C/C ({n_j3}N)" "a3"))
    (setq ym (car row) mk (cadr row) sp (caddr row) amk (cadddr row))
    (dl-bm 695.68 (+ ym 1.2) 2.95 mk)
    (dl-text "SCHEDULE_TEXT" 711.5 ym 2.05 "{b['j']['dia']}"        0.0 1 2 0.85)
    (dl-text "SCHEDULE_TEXT" 735.8 (+ ym 3.5) 1.80 sp               0.0 1 2 0.80)
    (dl-text "SCHEDULE_TEXT" 735.8 (+ ym 0.7) 1.80 "WITH ALT. BAR"  0.0 1 2 0.80)
    (dl-bm 733.2 (- ym 2.7) 1.85 amk)
    (dl-poly "SCHEDULE_SHAPES" (list (list 767.4 (+ ym 4.5)) (list 767.4 (+ ym 3.1)) (list 772.9 (+ ym 0.3)) (list 772.9 (- ym 4.2)) (list 765.0 (- ym 4.2)) (list 765.0 (+ ym 0.3)) (list 770.5 (+ ym 3.1)) (list 770.5 (+ ym 4.5))) nil)
    (dl-text "SCHEDULE_TEXT" 771.5 (+ ym 3.2) 1.95 "150" 0.0 0 2 0.84)
  )

  ;; k1 & k1a
  (dl-bm 695.68 359.52 2.95 "k1")
  (dl-text "SCHEDULE_TEXT"   711.5 359.52 2.05 "{b['k']['dia']}"     0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT"   735.5 359.52 2.05 "2X{k_half} NOS."     0.0 1 2 0.85)
  (dl-line "SCHEDULE_SHAPES" 760.4 359.28 781.5 359.28)

  (dl-bm 695.68 347.96 2.95 "k1a")
  (dl-text "SCHEDULE_TEXT"   711.5 347.96 2.05 "{b['k']['dia']}"     0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT"   735.5 347.96 2.05 "2X{k_half} NOS."     0.0 1 2 0.85)
  (dl-line "SCHEDULE_SHAPES" 760.4 347.73 781.5 347.73)

  ;; IS:2502 / LRPC Steel Summary Box (>100% Consultant-Exceeding!)
  (dl-rect "SCHEDULE_GRID" 676.0 313.5 833.0 338.8)
  (dl-line "SCHEDULE_GRID" 676.0 332.2 833.0 332.2)
  (dl-text "VIEW_TITLES"   754.5 335.4 2.15 "IS:2502 BBS & PRESTRESS QUANTITY SUMMARY" 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 678.5 328.2 1.90 "PT CABLES (PT1): {b['pt']['qty']} NOS x {b['pt']['strands']}T15.2 LRPC = {pt_1g:.1f} kg/GIRDER" 0.0 0 2 0.82)
  (dl-text "SCHEDULE_TEXT" 678.5 323.2 1.90 "HYSD REBAR ({_lisp_escape(m['steel_grade'])}): {hysd_1g:.1f} kg/GIRDER  |  SPIRAL PB1: {b['pb']['dia']}%%c @ {b['pb']['end']}" 0.0 0 2 0.82)
  (dl-text "SCHEDULE_TEXT" 678.5 318.0 1.95 "TOTAL SPAN STEEL ({n_g} GIRDERS, HYSD + PT): {tot_span_mt:.2f} MT ({ev['steel_ratio_kg_m3']:.1f} kg/cu.m)" 0.0 0 2 0.83)
)

;; ----------------------------------------------------------------------------
;; 9. GENERAL NOTES (DYNAMIC CONCRETE, STEEL, COVER & LAP LENGTH)
;; ----------------------------------------------------------------------------
(defun dl-draw-notes ()
  (setq xn 676.0 yn 306.0)
  (dl-text "NOTES" xn yn 3.6 "NOTES:-" 0.0 0 0 0.90)
  (dl-line "NOTES" xn (- yn 1.1) (+ xn 27.0) (- yn 1.1))

  (setq notes-list
    (list
      '(0.0  "1. ALL DIMENSIONS ARE IN MILLIMETERS UNLESS OTHERWISE SPECIFIED.")
      '(0.0  "2. DIMENSIONS ARE NOT TO BE SCALED. ONLY WRITTEN DIMENSIONS")
      '(4.2  "SHALL BE FOLLOWED.")
      '(0.0  "3. GRADE OF CONCRETE IN VARIOUS COMPONENTS SHALL BE AS FOLLOWS.")
      '(4.2  "a)  PSC GIRDER ----------------------------------- {_lisp_escape(m['concrete_grade'])}")
      '(4.2  "b)  DECK SLAB / CRASH BARRIER ------------------- M40")
      '(4.2  "c)  END & INTERMEDIATE DIAPHRAGM ---------------- M40")
      '(0.0  "4. ALL UNTENSIONED REINFORCEMENT BARS SHALL BE H.Y.S.D.")
      '(4.2  "GRADE {_lisp_escape(m['steel_grade'])} CONFORMING TO IS:1786 / IRC:112.")
      '(0.0  "5. CLEAR COVER TO OUTERMOST STEEL IS {m['cover_mm']}mm.")
      '(0.0  "6. COMPOSITE SHEAR LOOPS (a1..a3 & e1..e3) SHALL PROJECT")
      '(4.2  "INTO CAST-IN-SITU DECK SLAB AS PER CROSS-SECTIONS.")
      '(0.0  "7. LAP LENGTH SHALL BE 56 TIMES OF DIA OF BAR ({lap_mm}mm MIN).")
      '(0.0  "8. LAP LENGTH SHALL BE PROVIDED IN STAGGERED MANNER AND NOT")
      '(4.2  "MORE THAN 50% OF REINFORCEMENT LAPPED AT ONE SECTION.")
      '(0.0  "9. ANCHORAGE LENGTH OF REINF. BARS SHALL BE 35xDIA OF BAR.")
      '(0.0  "10. READ IN CONJUNCTION WITH GAD, CABLE PROFILE, END-BLOCK")
      '(4.2  "ANCHORAGE, CROSS-GIRDER & DECK SLAB REINFORCEMENT DRGS.")
    )
  )
  (setq cur-y (- yn 6.2))
  (foreach item notes-list
    (dl-text "NOTES" (+ xn (car item)) cur-y 2.00 (cadr item) 0.0 0 0 0.82)
    (setq cur-y (- cur-y 3.70))
  )
)

;; ----------------------------------------------------------------------------
;; 10. A1 SHEET BORDER, REVISION TABLE & DESIGN LINE TITLE BLOCK
;; ----------------------------------------------------------------------------
(defun dl-draw-border-and-titleblock ()
  (dl-rect "BORDER" 0.55 5.21 839.13 590.50)
  (dl-line "BORDER" 0.55 49.23 839.13 49.23)

  (foreach xv '(10.08 31.33 112.48 209.93 310.60 436.08 597.32 635.42 686.99 717.42)
    (dl-line "TITLEBLOCK" xv 5.21 xv 49.23)
  )
  (foreach yr '(10.12 15.71 21.29 26.88 32.47 38.06 43.65)
    (dl-line "TITLEBLOCK" 0.55 yr 112.48 yr)
  )
  (dl-text "TITLEBLOCK_TEXT"  5.31 7.66 2.0 "REV"  0.0 1 2 0.82)
  (dl-text "TITLEBLOCK_TEXT" 20.70 7.66 2.0 "DATE" 0.0 1 2 0.82)
  (dl-text "TITLEBLOCK_TEXT" 71.90 7.66 2.0 "DESCRIPTION OF REVISIONS" 0.0 1 2 0.82)

  (dl-text "TITLEBLOCK_TEXT" 115.2 44.5 2.0 "CLIENT / AUTHORITY :" 0.0 0 0 0.84)
  (dl-text "TITLEBLOCK_TEXT" 116.5 28.5 2.2 "{_lisp_escape(m['client_name'][:36])}" 0.0 0 0 0.84)

  (dl-text "TITLEBLOCK_TEXT" 212.5 44.5 2.0  "PROJECT :" 0.0 0 0 0.84)
  (dl-text "TITLEBLOCK_TEXT" 214.8 33.2 2.15 "{_lisp_escape(proj_lines[0])}" 0.0 0 0 0.80)
  (dl-text "TITLEBLOCK_TEXT" 214.8 27.6 2.15 "{_lisp_escape(proj_lines[1])}" 0.0 0 0 0.80)
  (dl-text "TITLEBLOCK_TEXT" 214.8 22.0 2.15 "{_lisp_escape(proj_lines[2])}" 0.0 0 0 0.80)

  (dl-text "TITLEBLOCK_TEXT" 313.5 44.5 2.0 "CONSULTANT :" 0.0 0 0 0.84)
  (dl-solid3 "CONSULTANT_LOGO" 331.0 36.2 327.2 28.5 330.3 29.5)
  (dl-solid3 "CONSULTANT_LOGO" 331.0 36.2 334.8 28.5 331.7 29.5)
  (dl-poly   "CONSULTANT_LOGO" '((324.5 30.2) (331.0 25.8) (337.5 30.2) (335.8 31.3) (331.0 28.0) (326.2 31.3)) T)
  (dl-text   "CONSULTANT_LOGO" 331.0 21.8 2.8  "DESIGN LINE"          0.0 1 0 0.85)
  (dl-text   "CONSULTANT_LOGO" 331.0 18.8 1.55 "CONSULTANCY SERVICES" 0.0 1 0 0.82)

  (dl-text "TITLEBLOCK_TEXT" 351.0 32.5 2.40 "DESIGN LINE CONSULTANCY SERVICES PVT LTD" 0.0 0 0 0.80)
  (dl-text "TITLEBLOCK_TEXT" 351.0 27.6 2.05 "SCO 752-754, 7TH FLOOR, SATYA THE HIVE,"  0.0 0 0 0.80)
  (dl-text "TITLEBLOCK_TEXT" 351.0 23.2 2.05 "SECTOR 102, GURUGRAM-122505"              0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 351.0 18.8 2.05 "SMART BRIDGE PARAMETRIC GFC ENGINE"       0.0 0 0 0.82)

  (foreach yr '(14.01 22.82 31.62 40.43)
    (dl-line "TITLEBLOCK" 597.32 yr 686.99 yr)
  )
  (dl-text "TITLEBLOCK_TEXT" 601.5 44.8 2.2  "DRAWN BY"    0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 661.2 44.8 2.5  "DLCS"        0.0 1 2 0.86)
  (dl-text "TITLEBLOCK_TEXT" 601.5 36.0 2.2  "DESIGNED BY" 0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 661.2 36.0 2.5  "DLCS"        0.0 1 2 0.86)
  (dl-text "TITLEBLOCK_TEXT" 601.5 27.2 2.2  "CHECKED BY"  0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 661.2 27.2 2.5  "AK"          0.0 1 2 0.86)
  (dl-text "TITLEBLOCK_TEXT" 601.5 18.4 2.2  "APPROVED BY" 0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 661.2 18.4 2.5  "AK"          0.0 1 2 0.86)
  (dl-text "TITLEBLOCK_TEXT" 601.5  9.6 2.2  "TEMPLATE:"   0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 661.2  9.6 2.05 "{_lisp_escape(m['template_name'][:14])}" 0.0 1 2 0.82)

  (dl-line "TITLEBLOCK" 686.99 36.41 839.13 36.41)
  (dl-line "TITLEBLOCK" 686.99 19.64 839.13 19.64)
  (dl-text "TITLEBLOCK_TEXT" 689.5 42.5 2.5  "STATUS   :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 778.0 42.5 2.8  "GFC / SD"   0.0 1 2 0.88)

  (dl-text "TITLEBLOCK_TEXT" 689.5 28.0 2.5  "TITLE     :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 778.0 32.6 2.25 "REINFORCEMENT DETAILS OF {sp_mm / 1000.0:.3f}m" 0.0 1 2 0.82)
  (dl-text "TITLEBLOCK_TEXT" 778.0 27.8 2.25 "PRECAST PSC L-GIRDER"                          0.0 1 2 0.82)
  (dl-text "TITLEBLOCK_TEXT" 778.0 22.8 2.15 "{_lisp_escape(m['span_label'])}"               0.0 1 2 0.82)

  (dl-text "TITLEBLOCK_TEXT" 689.5 12.4 2.5  "DRG. NO. :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 778.0 12.4 2.5  "{_lisp_escape(m['drg_no'])}" 0.0 1 2 0.85)
)

;; ----------------------------------------------------------------------------
;; 11. MASTER COMMANDS: LGIRDER & DLSD
;; ----------------------------------------------------------------------------
(defun c:LGIRDER ( / *error* old-cmd old-osm old-fil old-lay old-col old-lt old-lts)
  (setq old-cmd (getvar "CMDECHO")
        old-osm (getvar "OSMODE")
        old-fil (getvar "FILLMODE")
        old-lay (getvar "CLAYER")
        old-col (getvar "CECOLOR")
        old-lt  (getvar "CELTYPE")
        old-lts (getvar "LTSCALE"))

  (defun *error* (msg)
    (if old-osm (setvar "OSMODE"   old-osm))
    (if old-fil (setvar "FILLMODE" old-fil))
    (if old-lay (setvar "CLAYER"   old-lay))
    (if old-col (setvar "CECOLOR"  old-col))
    (if old-lt  (setvar "CELTYPE"  old-lt))
    (if old-lts (setvar "LTSCALE"  old-lts))
    (if old-cmd (setvar "CMDECHO"  old-cmd))
    (princ)
  )

  (setvar "CMDECHO"     0)
  (setvar "OSMODE"      0)
  (setvar "FILLMODE"    1)
  (setvar "CECOLOR"     "BYLAYER")
  (setvar "CELTYPE"     "BYLAYER")
  (setvar "MEASUREMENT" 1)
  (setvar "INSUNITS"    4)
  (setvar "LTSCALE"     1.0)
  (setvar "LWDISPLAY"   0)

  (dl-setup-layers-and-styles)
  (dl-draw-elevation)
  (dl-draw-web-plan)
  (dl-draw-flange-plan)
  (dl-draw-mesh-m1)

  (dl-draw-cross-section 455.17 445.05 "AA" "SECTION A-A" "d3" "e3" "a3" "j3")
  (dl-draw-cross-section 552.91 445.05 "BB" "SECTION B-B" "d3" "e3" "a3" "j3")
  (dl-draw-cross-section 466.33 263.61 "CC" "SECTION C-C" "d2" "e2" "a2" "j2")
  (dl-draw-cross-section 540.28 263.61 "DD" "SECTION D-D" "d1" "e1" "a1" "j1")

  (dl-draw-schedule)
  (dl-draw-notes)
  (dl-draw-border-and-titleblock)

  (setvar "CLAYER"   "0")
  (setvar "OSMODE"   old-osm)
  (setvar "FILLMODE" old-fil)
  (setvar "CECOLOR"  old-col)
  (setvar "CELTYPE"  old-lt)
  (command "_.REGEN")
  (command "_.ZOOM" "_.E")
  (setvar "CMDECHO"  old-cmd)
  (princ)
)

(defun c:DLSD () (c:LGIRDER))
(princ "\n[Design Line Smart Bridge] Loaded Precast PSC L-Girder Shop Drawing. Type LGIRDER or DLSD to draw.\n")
(princ)
'''


def _run_lsp_program(lsp_text: str, cmd_name: str | None = None) -> LispRuntime:
    rt = LispRuntime()
    for ex in parse_sexprs(tokenize_lisp(lsp_text)):
        rt.eval(ex)
    if cmd_name:
        fn_sym = cmd_name.upper() if cmd_name.upper().startswith("C:") else f"C:{cmd_name.upper()}"
        if fn_sym in rt.globals:
            rt.eval([Sym(fn_sym)])
            return rt
    if "C:LGIRDER" in rt.globals:
        rt.eval([Sym("C:LGIRDER")])
    elif "C:DLSD" in rt.globals:
        rt.eval([Sym("C:DLSD")])
    elif "C:DL_SD" in rt.globals:
        rt.eval([Sym("C:DL_SD")])
    else:
        for k in list(rt.globals.keys()):
            if k.startswith("C:") and k not in ("C:PDFNOW", "C:PDFCOLOR"):
                rt.eval([Sym(k)])
                break
    return rt


def generate_component_parametric_lsp(payload: dict[str, Any] | None = None) -> str:
    """Universal 21-layer `DL-SD-LSP-1.0` generator across ALL 13 studio components (`K-125`)."""
    p_in = payload or {}
    cid = str(p_in.get("component") or p_in.get("activeComp") or "psci_girder").strip().lower()
    if cid == "psci_girder":
        return generate_psci_parametric_lsp(p_in)
    from app.rebar_autolisp_all_components import generate_general_component_parametric_lsp
    return generate_general_component_parametric_lsp(cid, p_in)


def parse_imported_lsp_to_template(
    lsp_text: str,
    filename: str = "imported_lgirder.lsp",
    fallback_comp: str = "psci_girder",
) -> dict[str, Any]:
    """Parse ANY `DL-SD` parametric `.lsp` (any of 13 components!) OR standalone AutoCAD `.lsp` into a Custom Template."""
    from app.rebar_spec_v2 import STUDIO_TO_BRIDGE_KEY

    src = str(lsp_text or "").strip()
    if not src:
        raise ValueError("Empty .lsp file provided.")

    rt = _run_lsp_program(src)
    meta_raw = _alist_to_dict(rt.globals.get("*DL_META*"))
    prms_raw = _alist_to_dict(rt.globals.get("*DL_PARAMS*"))
    bars_raw = rt.globals.get("*DL_BARS*")

    # Detect studio component (`*DL_META*` -> `C:<CMD>` command name -> `fallback_comp`)
    cmd_to_comp = {
        "C:LGIRDER": "psci_girder",
        "C:DECKSLAB": "solid_slab",
        "C:CROSSGIRDER": "cross_girder",
        "C:TBEAM": "tbeam_3g",
        "C:PSCBOX": "psc_box_1cell",
        "C:BOXCULVERT": "box_2cell",
        "C:ABUTMENT": "abutment",
        "C:PIERCAP": "pier_cap",
        "C:PIERCIRC": "pier_circ",
        "C:PIERRECT": "pier_rect",
        "C:PILECAP": "pile_cap",
        "C:FOOTING": "open_footing",
        "C:WELLCAISSON": "well_caisson",
    }
    imp_comp = str(meta_raw.get("COMPONENT") or "").strip().lower()
    if imp_comp not in COMPONENT_DEFAULT_PARAMS:
        for k_cmd, c_map in cmd_to_comp.items():
            if k_cmd in rt.globals:
                imp_comp = c_map
                break
    if imp_comp not in COMPONENT_DEFAULT_PARAMS:
        imp_comp = str(fallback_comp or "psci_girder").strip().lower()
    if imp_comp not in COMPONENT_DEFAULT_PARAMS:
        imp_comp = "psci_girder"

    imp_bridge_key = str(meta_raw.get("BRIDGE_KEY") or STUDIO_TO_BRIDGE_KEY.get(imp_comp, "rcc_girder")).strip()
    def_tpl = get_default_builtin_for_component(imp_comp)
    base_params = dict(COMPONENT_DEFAULT_PARAMS[imp_comp])

    clean_stem = re.sub(r"\.lsp$", "", str(filename or f"Custom_{imp_comp}"), flags=re.IGNORECASE).replace("_", " ").strip()
    tpl_name = str(meta_raw.get("NAME") or f"LSP: {clean_stem[:44]}").strip()
    code_ref = str(meta_raw.get("CODE_REF") or "AutoLISP (.lsp) Parametric SD Import").strip()
    conc_grade = str(meta_raw.get("CONCRETE_GRADE") or def_tpl.get("concreteGrade") or "M45").strip()
    steel_grade = str(meta_raw.get("STEEL_GRADE") or def_tpl.get("steelGrade") or "Fe500D").strip()
    cover_mm = int(round(float(meta_raw.get("COVER_MM") or def_tpl.get("cover") or 40)))
    pattern = str(meta_raw.get("PATTERN") or def_tpl.get("pattern") or "uniform_straight")
    cut_ratio = float(meta_raw.get("CUT_RATIO") if meta_raw.get("CUT_RATIO") is not None else float(def_tpl.get("cutRatio") or 0.0))
    stirrup_zone = str(meta_raw.get("STIRRUP_ZONE") or def_tpl.get("stirrupZone") or "zoned_3")

    if prms_raw:
        key_map = {
            "SPAN_MM": "span",
            "DECK_W_MM": "deckW",
            "GIRDER_D_MM": "girderD",
            "WEB_B_MM": "webB",
            "BULB_W_MM": "bulbW",
            "TOP_FLANGE_W_MM": "topFlangeW",
            "SLAB_T_MM": "slabT",
            "END_BLOCK_L_MM": "endBlockL",
            "TAPER_L_MM": "taperL",
            "N_GIRDERS": "nGirders",
        }
        for k_js in list(base_params.keys()):
            key_map[k_js.upper()] = k_js
        for k_lsp, k_js in key_map.items():
            if k_lsp in prms_raw and prms_raw[k_lsp] is not None and k_js in base_params:
                base_params[k_js] = int(round(float(prms_raw[k_lsp])))

    layers_out: list[dict[str, Any]] = []
    if isinstance(bars_raw, list) and len(bars_raw) >= 1:
        for idx, b_item in enumerate(bars_raw):
            bd = _alist_to_dict(b_item)
            if not bd:
                continue
            role = str(bd.get("ROLE") or "main").lower()
            mode = "count" if str(bd.get("MODE") or "spacing").lower() == "count" else "spacing"
            qty = max(2, int(round(float(bd.get("QTY") or (6 if mode == "count" else 125)))))
            layers_out.append({
                "id": f"LSP_{idx + 1}",
                "mark": str(bd.get("MARK") or f"B{idx + 1}")[:8],
                "role": role,
                "desc": str(bd.get("DESC") or f"Imported .LSP {role}")[:72],
                "shape": normalize_shape(bd.get("SHAPE"), "PT (Parabolic)" if role == "pt_tendon" else "00 (Straight)"),
                "dia": nearest_dia(bd.get("DIA") or 12, 12),
                "altDia": nearest_dia(bd.get("ALT_DIA") or 0, 0),
                "mode": mode,
                "qty": qty,
                "endPitchMm": max(50, int(round(float(bd.get("END_PITCH") or qty)))),
                "midPitchMm": max(50, int(round(float(bd.get("MID_PITCH") or qty)))),
                "legs": max(2, int(round(float(bd.get("LEGS") or 2)))),
                "strandsPerCable": max(0, int(round(float(bd.get("STRANDS") or (19 if role == "pt_tendon" else 0))))),
                "visible": True,
                "color": str(bd.get("COLOR") or ("#d946ef" if role == "pt_tendon" else "#ef4444")),
            })
    else:
        # Fallback Heuristic Extractor for standalone AutoCAD `.lsp` files (e.g. REINFORCEMENT_DETAILS_45m_L_GIRDER.lsp!)
        all_texts = [str(gm[1][0]).strip() for et, _, gm in rt.entities if et == "TEXT" and 1 in gm]
        joined = " \n ".join(all_texts)

        m_cov = re.search(r"COVER[^\n0-9]*(\d{2})\s*mm", joined, flags=re.IGNORECASE)
        if m_cov:
            cover_mm = int(m_cov.group(1))
        m_conc = re.search(r"(?:PSC\s+GIRDER|CONCRETE)[^\nM]*(M\d{2})", joined, flags=re.IGNORECASE)
        if m_conc:
            conc_grade = m_conc.group(1).upper()
        if re.search(r"Fe[- ]?550", joined, flags=re.IGNORECASE):
            steel_grade = "Fe550D"
        elif re.search(r"Fe[- ]?500|Fe[- ]?415", joined, flags=re.IGNORECASE):
            steel_grade = "Fe500D"

        h_dims = sorted({int(round(d["measured_mm"])) for d in rt.dimensions if d["orient"] == "_H" and d["measured_mm"] >= 1000})
        if h_dims and imp_comp == "psci_girder":
            max_h = max(h_dims)
            if 12000 <= max_h <= 28000:
                base_params["span"] = 2 * max_h
            for dv in h_dims:
                if 1400 <= dv <= 3200:
                    base_params["endBlockL"] = dv
                    break

        layers_out = [dict(x) for x in def_tpl["studioState"]["layers"]]
        by_mk = {str(ly["mark"]).lower(): ly for ly in layers_out}

        m_a3 = re.search(r"([246])L\s*(\d{2})\s*(?:%%c|Ø|DIA)?\s*STIRRUP", src, flags=re.IGNORECASE)
        if m_a3 and "a1" in by_mk:
            by_mk["a1"]["legs"] = int(m_a3.group(1))
            by_mk["a1"]["dia"] = nearest_dia(int(m_a3.group(2)), 12)
        pitches_a = [int(x) for x in re.findall(r"@\s*(\d{2,3})\s*C/C", joined, flags=re.IGNORECASE)]
        if pitches_a and "a1" in by_mk:
            by_mk["a1"]["endPitchMm"] = min(pitches_a)
            by_mk["a1"]["qty"] = min(pitches_a)
            by_mk["a1"]["midPitchMm"] = max(pitches_a)

        m_g1 = re.search(r'"g1".*?"(\d{2})".*?"(\d+)\s*NOS', src, flags=re.IGNORECASE | re.DOTALL)
        if m_g1 and "g1" in by_mk:
            by_mk["g1"]["dia"] = nearest_dia(int(m_g1.group(1)), 16)
            by_mk["g1"]["qty"] = max(2, int(m_g1.group(2)))

        m_b1 = re.search(r'"b1".*?"(\d{2})".*?"(\d+)\s*NOS', src, flags=re.IGNORECASE | re.DOTALL)
        if m_b1 and "b1" in by_mk:
            by_mk["b1"]["dia"] = nearest_dia(int(m_b1.group(1)), 12)
            by_mk["b1"]["qty"] = max(2, int(m_b1.group(2)))

    sgs = compile_layers_to_spray_groups(imp_comp, base_params, cover_mm, layers_out, pattern, cut_ratio, stirrup_zone)
    ev = evaluate_spray_groups_3d(imp_comp, base_params, cover_mm, sgs, max_vis_per_instance=64)

    tpl_id = f"LSP-{uuid.uuid4().hex[:6].upper()}"
    main_dia = next((int(ly["dia"]) for ly in layers_out if ly["role"] in ("main", "deck_tr", "stem_earth", "bot_x", "cap_top")), int(layers_out[0]["dia"]) if layers_out else 16)
    tie_ly = next((ly for ly in layers_out if ly["role"] in ("tie", "deck_long", "dist", "bot_y")), layers_out[-1] if layers_out else {"dia": 12, "endPitchMm": 125})

    template_obj = {
        "id": tpl_id,
        "name": tpl_name,
        "comp": imp_bridge_key,
        "component": imp_bridge_key,
        "studioComp": imp_comp,
        "custom": True,
        "specVersion": 3,
        "lspSource": True,
        "codeRef": code_ref,
        "arrangementTag": "AutoLISP (.lsp)",
        "pattern": pattern,
        "stirrupZone": stirrup_zone,
        "concreteGrade": conc_grade,
        "steelGrade": steel_grade,
        "cover": cover_mm,
        "cutMin": 0.0,
        "cutMax": 0.40,
        "cutRatio": cut_ratio,
        "curtailShare": 0.0,
        "hookType": "135",
        "allowedDias": [10, 12, 16, 20, 25, 28, 32],
        "minSpacingMm": int(tie_ly.get("endPitchMm") or tie_ly.get("qty") or 100),
        "maxSpacingMm": 225,
        "desc": f"Imported from AutoLISP ({filename}): {len(layers_out)} parametric bar groups, {len(rt.tables['LAYER']) - 1} CAD layers, {len(rt.dimensions)} associative dimensions.",
        "totalSteelKg": float(ev["total_steel_kg"]),
        "defaultParams": base_params,
        "sprayGroups": sgs,
        "studioState": {
            "specVersion": 3,
            "activeComp": imp_comp,
            "concreteGrade": conc_grade,
            "steelGrade": steel_grade,
            "cover": cover_mm,
            "activePattern": pattern,
            "cutRatio": cut_ratio,
            "stirrupZone": stirrup_zone,
            "params": base_params,
            "layers": layers_out,
            "customSprayGroups": [],
        },
        "summary": f"Ø{main_dia} + Ø{int(tie_ly.get('dia', 12))}@{int(tie_ly.get('endPitchMm') or tie_ly.get('qty') or 125)} (.LSP)",
    }

    return {
        "ok": True,
        "component": imp_comp,
        "bridge_component": imp_bridge_key,
        "template": template_obj,
        "params": base_params,
        "cover_mm": cover_mm,
        "layers_count": len(layers_out),
        "cad_layers_count": len(rt.tables["LAYER"]) - 1,
        "entities_count": len(rt.entities),
        "dimensions_count": len(rt.dimensions),
        "eval_3d_summary": {
            "concrete_m3": ev["concrete_m3"],
            "hysd_steel_kg": ev["hysd_steel_kg"],
            "pt_strand_kg": ev["pt_strand_kg"],
            "total_steel_kg": ev["total_steel_kg"],
            "steel_ratio_kg_m3": ev["steel_ratio_kg_m3"],
            "irc112_pass": ev["irc112_pass"],
        },
    }


def compile_lsp_to_dxf_doc(
    lsp_text: str,
    cmd_name: str | None = None,
) -> tuple[ezdxf.document.Drawing, LispRuntime, dict[str, Any]]:
    """Execute `.lsp` in `LispRuntime` and build an `ezdxf` R2018 Drawing with colored layers & associative DIMENSIONs."""
    rt = _run_lsp_program(lsp_text, cmd_name=cmd_name)
    doc = ezdxf.new("R2018", setup=True)
    doc.header["$INSUNITS"] = 4
    doc.header["$MEASUREMENT"] = 1
    doc.header["$LWDISPLAY"] = 0
    msp = doc.modelspace()

    if "DASHED2" not in doc.linetypes:
        doc.linetypes.add("DASHED2", pattern=[3.0, 2.0, -1.0])
    if "CENTER2" not in doc.linetypes:
        doc.linetypes.add("CENTER2", pattern=[8.0, 4.5, -1.0, 1.5, -1.0])

    for lname, meta in rt.tables["LAYER"].items():
        if lname != "0" and lname not in doc.layers:
            lt_use = "DASHED2" if meta["ltype"] == "DASHED" else ("CENTER2" if meta["ltype"] == "CENTER" else "CONTINUOUS")
            doc.layers.add(lname, color=int(meta["color"]), linetype=lt_use, lineweight=int(meta["lw"]))

    for sname, scfg in rt.tables["DIMSTYLE"].items():
        if sname not in doc.dimstyles:
            ds = doc.dimstyles.new(sname)
            ds.dxf.dimlfac = float(scfg.get("DIMLFAC", 1.0))
            ds.dxf.dimtxt = float(scfg.get("DIMTXT", 2.15))
            ds.dxf.dimasz = float(scfg.get("DIMASZ", 2.0))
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
        meta = rt.tables["LAYER"].get(lay, {"color": 7, "ltype": "CONTINUOUS", "lw": 20})
        lt_raw = str(gmap.get(6, [meta["ltype"]])[0]).upper()
        dxf_lt = "DASHED2" if lt_raw == "DASHED" else ("CENTER2" if lt_raw == "CENTER" else "BYLAYER")

        if etype == "LINE":
            p1, p2 = gmap[10][0], gmap[11][0]
            msp.add_line((p1[0], p1[1]), (p2[0], p2[1]), dxfattribs={"layer": lay, "linetype": dxf_lt})
        elif etype == "LWPOLYLINE":
            closed = bool(int(gmap.get(70, [0])[0]) & 1)
            cwid = float(gmap.get(43, [0.0])[0])
            pts = gmap[10]
            bulges = gmap.get(42, [])
            if closed and len(pts) == 2 and len(bulges) == 2 and cwid > 0:
                msp.add_lwpolyline(
                    [(pts[0][0], pts[0][1], cwid, cwid, 1.0), (pts[1][0], pts[1][1], cwid, cwid, 1.0)],
                    format="xyseb",
                    close=True,
                    dxfattribs={"layer": lay},
                )
            else:
                msp.add_lwpolyline([(p[0], p[1]) for p in pts], close=closed, dxfattribs={"layer": lay, "linetype": dxf_lt})
        elif etype == "CIRCLE":
            c, r = gmap[10][0], float(gmap[40][0])
            msp.add_circle((c[0], c[1]), r, dxfattribs={"layer": lay})
        elif etype == "ARC":
            c, r = gmap[10][0], float(gmap[40][0])
            a1, a2 = math.degrees(float(gmap[50][0])), math.degrees(float(gmap[51][0]))
            msp.add_arc((c[0], c[1]), r, a1, a2, dxfattribs={"layer": lay})
        elif etype == "SOLID":
            p1, p2, p3 = gmap[10][0], gmap[11][0], gmap[12][0]
            p4 = gmap[13][0] if 13 in gmap and gmap[13] else p3
            msp.add_solid([(p1[0], p1[1]), (p2[0], p2[1]), (p3[0], p3[1]), (p4[0], p4[1])], dxfattribs={"layer": lay})
        elif etype == "TEXT":
            p = gmap.get(11, gmap[10])[0]
            h = float(gmap[40][0])
            rot = math.degrees(float(gmap.get(50, [0.0])[0]))
            raw_txt = str(gmap[1][0]).replace("%%c", " DIA ").replace("%%C", " DIA ").replace("%%d", " deg ").replace("%%p", "+/-")
            ha_code, va_code = int(gmap.get(72, [0])[0]), int(gmap.get(73, [0])[0])
            t_ent = msp.add_text(raw_txt, dxfattribs={"layer": lay, "height": h, "rotation": rot})
            align_enum = TextEntityAlignment.LEFT
            if ha_code == 1 and va_code == 2:
                align_enum = TextEntityAlignment.MIDDLE_CENTER
            elif ha_code == 1:
                align_enum = TextEntityAlignment.CENTER
            elif ha_code == 0 and va_code == 2:
                align_enum = TextEntityAlignment.MIDDLE_LEFT
            elif ha_code == 2 and va_code == 2:
                align_enum = TextEntityAlignment.MIDDLE_RIGHT
            elif ha_code == 2:
                align_enum = TextEntityAlignment.RIGHT
            t_ent.set_placement((p[0], p[1]), align=align_enum)

    for d in rt.dimensions:
        p1, p2, pd, txt = d["p1"], d["p2"], d["pdim"], d["text"]
        if d["orient"] == "_ALIGNED":
            ang = math.degrees(math.atan2(p2[1] - p1[1], p2[0] - p1[0]))
        else:
            ang = 0.0 if d["orient"] == "_H" else 90.0
        scfg_d = rt.tables["DIMSTYLE"].get(d["dimstyle"], {})
        d_txt_h = float(scfg_d.get("DIMTXT", 2.15))
        d_asz = float(scfg_d.get("DIMASZ", 2.0))
        use_ovr = any(ch.isalpha() or ch in "()@x×=/+-±" for ch in txt)
        dim_obj = msp.add_linear_dim(
            base=(pd[0], pd[1]),
            p1=(p1[0], p1[1]),
            p2=(p2[0], p2[1]),
            angle=ang,
            dimstyle=d["dimstyle"],
            override={"dimtxt": d_txt_h, "dimasz": d_asz},
            text=txt if use_ovr else "<>",
            dxfattribs={"layer": "DIMENSIONS"},
        )
        dim_obj.render()

    aud = doc.audit()
    counts = Counter(lay for _, lay, _ in rt.entities)
    counts["DIMENSIONS"] += len(rt.dimensions)
    audit_info = {
        "audit_errors": len(aud.errors),
        "custom_layers_count": len(rt.tables["LAYER"]) - 1,
        "entities_count": len(rt.entities),
        "dimensions_count": len(rt.dimensions),
        "layer_counts": dict(counts),
    }
    return doc, rt, audit_info


def render_lsp_runtime_to_svg(rt: LispRuntime, theme: str = "dark") -> str:
    """Render executed `LispRuntime` entities + native dimensions into a crisp A1 `<svg>` (< 8 ms!)."""
    th_low = str(theme or "dark").lower()
    is_mono = th_low in ("mono", "monochrome", "bw", "white_bw", "white", "white_plot")
    is_dark = not (is_mono or th_low == "light")
    bg = "#11161d" if is_dark else "#ffffff"
    pal = ACI_DARK_HEX if is_dark else ACI_LIGHT_HEX
    H_SVG = 594.0

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 841 594" width="100%" style="background:{bg};border-radius:8px;display:block;max-height:78vh">',
        f'<rect x="0" y="0" width="841" height="594" fill="{bg}"/>',
    ]

    for etype, lay, gmap in rt.entities:
        meta = rt.tables["LAYER"].get(lay, {"color": 7, "ltype": "CONTINUOUS", "lw": 20})
        col = "#000000" if is_mono else pal.get(int(meta["color"]), "#ffffff" if is_dark else "#0f172a")
        sw = max(0.26, int(meta["lw"]) / 95.0)
        lt_raw = str(gmap.get(6, [meta["ltype"]])[0]).upper()
        dash = ' stroke-dasharray="2.4,1.2"' if lt_raw == "DASHED" else (' stroke-dasharray="4.8,1.1,1.4,1.1"' if lt_raw == "CENTER" else "")

        if etype == "LINE":
            p1, p2 = gmap[10][0], gmap[11][0]
            parts.append(f'<line x1="{p1[0]:.2f}" y1="{H_SVG - p1[1]:.2f}" x2="{p2[0]:.2f}" y2="{H_SVG - p2[1]:.2f}" stroke="{col}" stroke-width="{sw:.2f}"{dash}/>')
        elif etype == "LWPOLYLINE":
            closed = bool(int(gmap.get(70, [0])[0]) & 1)
            cwid = float(gmap.get(43, [0.0])[0])
            pts = gmap[10]
            bulges = gmap.get(42, [])
            if closed and len(pts) == 2 and len(bulges) == 2 and cwid > 0:
                cx, cy = 0.5 * (pts[0][0] + pts[1][0]), 0.5 * (pts[0][1] + pts[1][1])
                parts.append(f'<circle cx="{cx:.2f}" cy="{H_SVG - cy:.2f}" r="{cwid:.2f}" fill="{col}"/>')
            else:
                p_str = " ".join(f"{p[0]:.2f},{H_SVG - p[1]:.2f}" for p in pts)
                tag = "polygon" if closed else "polyline"
                parts.append(f'<{tag} points="{p_str}" fill="none" stroke="{col}" stroke-width="{sw:.2f}" stroke-linejoin="round"{dash}/>')
        elif etype == "CIRCLE":
            c, r = gmap[10][0], float(gmap[40][0])
            parts.append(f'<circle cx="{c[0]:.2f}" cy="{H_SVG - c[1]:.2f}" r="{r:.2f}" fill="none" stroke="{col}" stroke-width="{sw:.2f}"/>')
        elif etype == "ARC":
            c, r = gmap[10][0], float(gmap[40][0])
            a1, a2 = float(gmap[50][0]), float(gmap[51][0])
            sweep = a2 - a1
            if sweep < 0:
                sweep += 2.0 * math.pi
            sx, sy = c[0] + r * math.cos(a1), H_SVG - (c[1] + r * math.sin(a1))
            ex, ey = c[0] + r * math.cos(a2), H_SVG - (c[1] + r * math.sin(a2))
            lg = 1 if sweep > math.pi else 0
            parts.append(f'<path d="M {sx:.2f},{sy:.2f} A {r:.2f},{r:.2f} 0 {lg},0 {ex:.2f},{ey:.2f}" fill="none" stroke="{col}" stroke-width="{sw:.2f}"/>')
        elif etype == "SOLID":
            p1, p2, p3 = gmap[10][0], gmap[11][0], gmap[12][0]
            p4 = gmap[13][0] if 13 in gmap and gmap[13] else p3
            pts_sol = f"{p1[0]:.2f},{H_SVG - p1[1]:.2f} {p2[0]:.2f},{H_SVG - p2[1]:.2f} {p3[0]:.2f},{H_SVG - p3[1]:.2f}"
            if math.hypot(p4[0] - p3[0], p4[1] - p3[1]) > 0.02:
                pts_sol += f" {p4[0]:.2f},{H_SVG - p4[1]:.2f}"
            parts.append(f'<polygon points="{pts_sol}" fill="{col}"/>')
        elif etype == "TEXT":
            p = gmap.get(11, gmap[10])[0]
            h = float(gmap[40][0])
            rot = math.degrees(float(gmap.get(50, [0.0])[0]))
            disp = html.escape(str(gmap[1][0]).replace("%%c", "Ø").replace("%%C", "Ø").replace("%%d", "°").replace("%%p", "±"))
            ha_code, va_code = int(gmap.get(72, [0])[0]), int(gmap.get(73, [0])[0])
            anchor = "middle" if ha_code == 1 else ("end" if ha_code == 2 else "start")
            dom_b = "central" if va_code == 2 else ("hanging" if va_code == 3 else "alphabetic")
            tx, ty = p[0], H_SVG - p[1]
            tr = f' transform="rotate({-rot:.1f} {tx:.2f} {ty:.2f})"' if abs(rot) > 0.1 else ""
            parts.append(f'<text x="{tx:.2f}" y="{ty:.2f}" fill="{col}" font-family="Arial,sans-serif" font-size="{h / 0.72:.2f}" text-anchor="{anchor}" dominant-baseline="{dom_b}"{tr}>{disp}</text>')

    dim_col = "#000000" if is_mono else pal[4]
    for d in rt.dimensions:
        p1, p2, pd, txt = d["p1"], d["p2"], d["pdim"], html.escape(d["text"])
        scfg_d = rt.tables["DIMSTYLE"].get(d["dimstyle"], {})
        d_fsize = max(2.05, min(3.4, float(scfg_d.get("DIMTXT", 2.15)))) / 0.72
        if d["orient"] == "_H":
            x1, x2, yd = p1[0], p2[0], pd[1]
            s1 = 1.0 if yd >= p1[1] else -1.0
            s2 = 1.0 if yd >= p2[1] else -1.0
            parts.append(f'<line x1="{x1:.2f}" y1="{H_SVG - (p1[1] + 0.6 * s1):.2f}" x2="{x1:.2f}" y2="{H_SVG - (yd + 1.1 * s1):.2f}" stroke="{dim_col}" stroke-width="0.24"/>')
            parts.append(f'<line x1="{x2:.2f}" y1="{H_SVG - (p2[1] + 0.6 * s2):.2f}" x2="{x2:.2f}" y2="{H_SVG - (yd + 1.1 * s2):.2f}" stroke="{dim_col}" stroke-width="0.24"/>')
            parts.append(f'<line x1="{x1:.2f}" y1="{H_SVG - yd:.2f}" x2="{x2:.2f}" y2="{H_SVG - yd:.2f}" stroke="{dim_col}" stroke-width="0.26"/>')
            tx = 0.5 * (x1 + x2)
            parts.append(f'<text x="{tx:.2f}" y="{H_SVG - (yd + 0.65):.2f}" fill="{dim_col}" font-family="Arial,sans-serif" font-size="{d_fsize:.2f}" text-anchor="middle">{txt}</text>')
        elif d["orient"] == "_V":
            y1, y2, xd = p1[1], p2[1], pd[0]
            s1 = 1.0 if xd >= p1[0] else -1.0
            s2 = 1.0 if xd >= p2[0] else -1.0
            parts.append(f'<line x1="{p1[0] + 0.6 * s1:.2f}" y1="{H_SVG - y1:.2f}" x2="{xd + 1.1 * s1:.2f}" y2="{H_SVG - y1:.2f}" stroke="{dim_col}" stroke-width="0.24"/>')
            parts.append(f'<line x1="{p2[0] + 0.6 * s2:.2f}" y1="{H_SVG - y2:.2f}" x2="{xd + 1.1 * s2:.2f}" y2="{H_SVG - y2:.2f}" stroke="{dim_col}" stroke-width="0.24"/>')
            parts.append(f'<line x1="{xd:.2f}" y1="{H_SVG - y1:.2f}" x2="{xd:.2f}" y2="{H_SVG - y2:.2f}" stroke="{dim_col}" stroke-width="0.26"/>')
            ty_cad = 0.5 * (y1 + y2)
            tx_v, ty_v = xd - 0.75, H_SVG - ty_cad
            parts.append(f'<text x="{tx_v:.2f}" y="{ty_v:.2f}" fill="{dim_col}" font-family="Arial,sans-serif" font-size="{d_fsize:.2f}" text-anchor="middle" transform="rotate(-90 {tx_v:.2f} {ty_v:.2f})">{txt}</text>')
        else:
            ang_d = math.degrees(math.atan2(p2[1] - p1[1], p2[0] - p1[0]))
            parts.append(f'<line x1="{p1[0]:.2f}" y1="{H_SVG - p1[1]:.2f}" x2="{p2[0]:.2f}" y2="{H_SVG - p2[1]:.2f}" stroke="{dim_col}" stroke-width="0.26"/>')
            tx_a, ty_a = pd[0], H_SVG - pd[1]
            parts.append(f'<text x="{tx_a:.2f}" y="{ty_a:.2f}" fill="{dim_col}" font-family="Arial,sans-serif" font-size="{d_fsize:.2f}" text-anchor="middle" transform="rotate({-ang_d:.1f} {tx_a:.2f} {ty_a:.2f})">{txt}</text>')

    parts.append("</svg>")
    return "".join(parts)


def render_lsp_runtime_to_pdf_bytes(rt: LispRuntime, theme: str = "dark") -> bytes:
    """Render executed `LispRuntime` to an exact A1 (`841 x 594 mm`) vector PDF with crisp CAD arrowheads."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Arc as MplArc, Circle as MplCircle, Polygon as MplPoly

    th_low = str(theme or "dark").lower()
    is_mono = th_low in ("mono", "monochrome", "bw", "white_bw", "white", "white_plot")
    is_dark = not (is_mono or th_low == "light")
    bg = "#11161d" if is_dark else "#ffffff"
    pal = ACI_DARK_HEX if is_dark else ACI_LIGHT_HEX

    fig, ax = plt.subplots(figsize=(841.0 / 25.4, 594.0 / 25.4), dpi=200)
    fig.patch.set_facecolor(bg)
    ax.set_facecolor(bg)
    ax.set_position([0, 0, 1, 1])
    ax.set_xlim(0, 841.0)
    ax.set_ylim(0, 594.0)
    ax.set_aspect("equal")
    ax.axis("off")

    pt_per_001mm = 72.0 / 2540.0

    def _pdf_arrow(tx_p: float, ty_p: float, dx_p: float, dy_p: float, c_p: str, al: float = 1.80, aw: float = 0.56) -> None:
        bx_p, by_p = tx_p - dx_p * al, ty_p - dy_p * al
        px_p, py_p = -dy_p * (0.5 * aw), dx_p * (0.5 * aw)
        ax.add_patch(MplPoly([(tx_p, ty_p), (bx_p + px_p, by_p + py_p), (bx_p - px_p, by_p - py_p)], closed=True, facecolor=c_p, edgecolor=c_p, linewidth=0.15, zorder=7))

    for etype, lay, gmap in rt.entities:
        meta = rt.tables["LAYER"].get(lay, {"color": 7, "ltype": "CONTINUOUS", "lw": 20})
        col = "#000000" if is_mono else pal.get(int(meta["color"]), "#ffffff" if is_dark else "#0f172a")
        lw = max(0.25 if not is_dark else 0.44, int(meta["lw"]) * pt_per_001mm)
        lt_raw = str(gmap.get(6, [meta["ltype"]])[0]).upper()
        ls = (0, (4.5, 2.4)) if lt_raw == "DASHED" else ((0, (9.0, 2.2, 1.4, 2.2)) if lt_raw == "CENTER" else "-")
        if etype == "LINE":
            p1, p2 = gmap[10][0], gmap[11][0]
            ax.plot([p1[0], p2[0]], [p1[1], p2[1]], color=col, linewidth=lw, linestyle=ls, solid_capstyle="round")
        elif etype == "LWPOLYLINE":
            closed = bool(int(gmap.get(70, [0])[0]) & 1)
            cwid = float(gmap.get(43, [0.0])[0])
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
            c, r = gmap[10][0], float(gmap[40][0])
            ax.add_patch(MplCircle((c[0], c[1]), radius=r, fill=False, edgecolor=col, linewidth=lw))
        elif etype == "ARC":
            c, r = gmap[10][0], float(gmap[40][0])
            a1, a2 = math.degrees(float(gmap[50][0])), math.degrees(float(gmap[51][0]))
            if a2 < a1:
                a2 += 360.0
            ax.add_patch(MplArc((c[0], c[1]), 2 * r, 2 * r, angle=0.0, theta1=a1, theta2=a2, edgecolor=col, linewidth=lw))
        elif etype == "SOLID":
            p1, p2, p3 = gmap[10][0], gmap[11][0], gmap[12][0]
            p4 = gmap[13][0] if 13 in gmap and gmap[13] else p3
            ax.add_patch(MplPoly([(p1[0], p1[1]), (p2[0], p2[1]), (p3[0], p3[1]), (p4[0], p4[1])], closed=True, facecolor=col, edgecolor=col, linewidth=0.15))
        elif etype == "TEXT":
            p = gmap.get(11, gmap[10])[0]
            h = float(gmap[40][0])
            rot = math.degrees(float(gmap.get(50, [0.0])[0]))
            disp = str(gmap[1][0]).replace("%%c", "Ø").replace("%%C", "Ø").replace("%%d", "°").replace("%%p", "±")
            ha_code, va_code = int(gmap.get(72, [0])[0]), int(gmap.get(73, [0])[0])
            mpl_ha = "center" if ha_code == 1 else ("right" if ha_code == 2 else "left")
            mpl_va = "center" if va_code == 2 else ("top" if va_code == 3 else "baseline")
            ax.text(p[0], p[1], disp, fontsize=h * (72.0 / 25.4) / 0.72, color=col, rotation=rot, ha=mpl_ha, va=mpl_va, family="sans-serif", rotation_mode="anchor")

    dim_col = "#000000" if is_mono else pal[4]
    dim_lw = 0.36 if not is_dark else 0.50
    for d in rt.dimensions:
        p1, p2, pd, txt = d["p1"], d["p2"], d["pdim"], d["text"]
        scfg_d = rt.tables["DIMSTYLE"].get(d["dimstyle"], {})
        d_txt_h = float(scfg_d.get("DIMTXT", 2.15))
        alen = max(1.65, float(scfg_d.get("DIMASZ", 1.85)) * 0.90)
        if d["orient"] == "_H":
            x1, x2, yd = p1[0], p2[0], pd[1]
            if x1 > x2:
                x1, x2, p1, p2 = x2, x1, p2, p1
            span = x2 - x1
            s1 = 1.0 if yd >= p1[1] else -1.0
            s2 = 1.0 if yd >= p2[1] else -1.0
            ax.plot([x1, x1], [p1[1] + 0.55 * s1, yd + 1.05 * s1], color=dim_col, linewidth=dim_lw)
            ax.plot([x2, x2], [p2[1] + 0.55 * s2, yd + 1.05 * s2], color=dim_col, linewidth=dim_lw)
            if span >= 4.0 * alen:
                ax.plot([x1, x2], [yd, yd], color=dim_col, linewidth=dim_lw)
                _pdf_arrow(x1, yd, -1.0, 0.0, dim_col, al=alen)
                _pdf_arrow(x2, yd, 1.0, 0.0, dim_col, al=alen)
            else:
                ax.plot([x1 - 2.5 * alen, x2 + 2.5 * alen], [yd, yd], color=dim_col, linewidth=dim_lw)
                if span > 0.05:
                    _pdf_arrow(x1, yd, 1.0, 0.0, dim_col, al=min(alen, 1.35), aw=0.46)
                    _pdf_arrow(x2, yd, -1.0, 0.0, dim_col, al=min(alen, 1.35), aw=0.46)
            ax.text(0.5 * (x1 + x2), yd + 0.55, txt, fontsize=d_txt_h * (72.0 / 25.4) / 0.72, color=dim_col, ha="center", va="baseline")
        elif d["orient"] == "_V":
            y1, y2, xd = p1[1], p2[1], pd[0]
            if y1 > y2:
                y1, y2, p1, p2 = y2, y1, p2, p1
            span = y2 - y1
            s1 = 1.0 if xd >= p1[0] else -1.0
            s2 = 1.0 if xd >= p2[0] else -1.0
            ax.plot([p1[0] + 0.55 * s1, xd + 1.05 * s1], [y1, y1], color=dim_col, linewidth=dim_lw)
            ax.plot([p2[0] + 0.55 * s2, xd + 1.05 * s2], [y2, y2], color=dim_col, linewidth=dim_lw)
            if span >= 4.0 * alen:
                ax.plot([xd, xd], [y1, y2], color=dim_col, linewidth=dim_lw)
                _pdf_arrow(xd, y1, 0.0, -1.0, dim_col, al=alen)
                _pdf_arrow(xd, y2, 0.0, 1.0, dim_col, al=alen)
            else:
                ax.plot([xd, xd], [y1 - 2.5 * alen, y2 + 2.5 * alen], color=dim_col, linewidth=dim_lw)
                if span > 0.05:
                    _pdf_arrow(xd, y1, 0.0, 1.0, dim_col, al=min(alen, 1.35), aw=0.46)
                    _pdf_arrow(xd, y2, 0.0, -1.0, dim_col, al=min(alen, 1.35), aw=0.46)
            ax.text(xd - 0.55, 0.5 * (y1 + y2), txt, fontsize=d_txt_h * (72.0 / 25.4) / 0.72, color=dim_col, rotation=90.0, ha="center", va="baseline", rotation_mode="anchor")
        else:
            ang_a = math.degrees(math.atan2(p2[1] - p1[1], p2[0] - p1[0]))
            ax.plot([p1[0], pd[0]], [p1[1], pd[1]], color=dim_col, linewidth=dim_lw)
            ax.plot([p2[0], pd[0]], [p2[1], pd[1]], color=dim_col, linewidth=dim_lw)
            ax.plot([p1[0], p2[0]], [p1[1], p2[1]], color=dim_col, linewidth=dim_lw)
            ax.text(pd[0], pd[1], txt, fontsize=d_txt_h * (72.0 / 25.4) / 0.72, color=dim_col, rotation=ang_a, ha="center", va="baseline")

    bio = io.BytesIO()
    fig.savefig(bio, format="pdf", facecolor=bg)
    plt.close(fig)
    return bio.getvalue()


def render_raw_lsp_bundle(
    lsp_text: str,
    cmd_name: str | None = None,
    theme: str = "dark",
    include_pdf: bool = False,
    sheet_id: str = "LSP",
) -> dict[str, Any]:
    """Compile any standalone or parametric `.lsp` into R2018 `.dxf` + `<svg>` + optional `.pdf` bytes."""
    doc, rt, audit_info = compile_lsp_to_dxf_doc(lsp_text, cmd_name=cmd_name)
    audit_info["component"] = sheet_id
    audit_info["layer_count"] = int(audit_info.get("custom_layers_count", 21))
    audit_info["native_dimensions"] = int(audit_info.get("dimensions_count", 0))
    sio = io.StringIO()
    doc.write(sio)
    dxf_bytes = sio.getvalue().encode("utf-8")
    svg_text = render_lsp_runtime_to_svg(rt, theme=theme)
    pdf_bytes = render_lsp_runtime_to_pdf_bytes(rt, theme=theme) if include_pdf else b""
    return {
        "ok": True,
        "component": sheet_id,
        "lsp_text": lsp_text,
        "dxf_bytes": dxf_bytes,
        "svg_text": svg_text,
        "pdf_bytes": pdf_bytes,
        "audit": audit_info,
    }


def render_component_lsp_bundle(payload: dict[str, Any] | None = None, theme: str = "dark", include_pdf: bool = False) -> dict[str, Any]:
    """Generate `.lsp` + `.dxf` + `.svg` (+ optional `.pdf` bytes) for ANY of the 13 bridge studio components."""
    p_obj = payload or {}
    cid = str(p_obj.get("component") or p_obj.get("activeComp") or "psci_girder").strip().lower()
    if cid not in COMPONENT_DEFAULT_PARAMS:
        cid = "psci_girder"
    lsp_text = generate_component_parametric_lsp(p_obj)
    res = render_raw_lsp_bundle(lsp_text, cmd_name=None, theme=theme, include_pdf=include_pdf, sheet_id=cid)
    audit_info = res["audit"]
    try:
        def_t = get_default_builtin_for_component(cid)
        p_in = dict(COMPONENT_DEFAULT_PARAMS[cid])
        if isinstance(p_obj.get("params"), dict):
            p_in.update({k: v for k, v in p_obj["params"].items() if v is not None})
        cov_in = float(p_obj.get("cover_mm") or p_obj.get("cover") or def_t.get("cover") or 40.0)
        lys_in = p_obj.get("layers")
        if not isinstance(lys_in, list) or not lys_in:
            lys_in = def_t["studioState"]["layers"]
        sgs_ev = compile_layers_to_spray_groups(cid, p_in, cov_in, lys_in, "uniform_straight", 0.0, "zoned_3")
        ev_wt = evaluate_spray_groups_3d(cid, p_in, cov_in, sgs_ev, max_vis_per_instance=16)
        audit_info["hysd_steel_kg"] = round(float(ev_wt.get("hysd_steel_kg", 0.0)), 1)
        audit_info["pt_strand_kg"] = round(float(ev_wt.get("pt_strand_kg", 0.0)), 1)
        audit_info["total_steel_kg"] = round(float(ev_wt.get("total_steel_kg", 0.0)), 1)
    except Exception:
        pass
    return res


render_psci_lsp_bundle = render_component_lsp_bundle


def build_psci_lsp_payload_from_gfc_ctx(ctx: Any) -> dict[str, Any]:
    """Build a 100% live-synced AutoLISP payload from `UnifiedBridgeGFCContext` (Stage-3 / MIDAS / Active Template)."""
    from app import rebar_template_store
    from app.rebar_builtin_catalog import get_builtin_by_id

    sp_c2c = int(round(ctx.spans_mm[0])) if getattr(ctx, "spans_mm", None) else 45000
    girder_l = max(12000, sp_c2c - 500)
    eb_tot = int(round(float(getattr(ctx, "end_block_len_mm", 1800)) + 500.0))
    tap_l = int(round(float(getattr(ctx, "taper_len_mm", 2000))))
    g_cfg = getattr(ctx, "g_cfg", None)

    def_tpl = get_default_builtin_for_component("psci_girder")
    layers = [dict(x) for x in def_tpl["studioState"]["layers"]]
    tpl_name = def_tpl["name"]
    cover_mm = 40

    if g_cfg is not None:
        tpl_name = str(getattr(g_cfg, "template_name", tpl_name) or tpl_name)
        cover_mm = int(round(float(getattr(g_cfg, "cover_mm", 40) or 40)))
        want_id = str(getattr(g_cfg, "template_id", "") or "")
        snap = rebar_template_store.get_store_snapshot()
        found_tpl = None
        for ct in (snap.get("custom_templates") or []):
            if ct.get("id") == want_id and ct.get("studioComp") == "psci_girder":
                found_tpl = ct
                break
        if found_tpl is None and isinstance((snap.get("auto_optimized") or {}).get("rcc_girder"), dict):
            ao = snap["auto_optimized"]["rcc_girder"]
            if ao.get("id") == want_id or getattr(g_cfg, "is_auto_optimized", False):
                found_tpl = ao
        if found_tpl is None and want_id:
            bt_cand = get_builtin_by_id(want_id)
            if bt_cand and bt_cand.get("studioComp") == "psci_girder":
                found_tpl = bt_cand
        if found_tpl and isinstance((found_tpl.get("studioState") or {}).get("layers"), list):
            layers = [dict(x) for x in found_tpl["studioState"]["layers"]]

        # Sync any MIDAS / Auto-tuned main & stirrup diameters/spacings onto layers!
        for ly in layers:
            rl = str(ly.get("role") or "").lower()
            if rl == "main" and getattr(g_cfg, "main_dia_mm", 0):
                ly["dia"] = int(g_cfg.main_dia_mm)
                if getattr(g_cfg, "main_count", 0) >= 4:
                    ly["qty"] = int(g_cfg.main_count)
            elif rl == "tie" and getattr(g_cfg, "stirrup_dia_mm", 0):
                ly["dia"] = int(g_cfg.stirrup_dia_mm)
                ly["endPitchMm"] = int(round(float(g_cfg.stirrup_spc_end_mm)))
                ly["qty"] = int(round(float(g_cfg.stirrup_spc_end_mm)))
                ly["midPitchMm"] = int(round(float(g_cfg.stirrup_spc_mid_mm)))
                if getattr(g_cfg, "stirrup_legs", 0) >= 2:
                    ly["legs"] = int(g_cfg.stirrup_legs)

    n_sp = len(getattr(ctx, "spans_mm", [45000]))
    fck_g = int(round(float(getattr(ctx, "fck_girder", 50) or 50)))
    fy_v = int(round(float(getattr(ctx, "fy_mpa", 500) or 500)))

    return {
        "component": "psci_girder",
        "templateName": tpl_name,
        "concreteGrade": f"M{fck_g}",
        "steelGrade": f"Fe{fy_v}D",
        "cover_mm": cover_mm,
        "projectTitle": str(getattr(ctx, "project_title", "") or f"CONSTRUCTION OF {sp_c2c / 1000.0:.1f}m SPAN PSC I-GIRDER BRIDGE"),
        "clientName": str(getattr(ctx, "client_name", "") or "PROJECT AUTHORITY / CLIENT"),
        "drawingNo": "DLCSPL-GFC-PSCI-LG-01",
        "spanLabel": f"(SPAN {n_sp}x{sp_c2c / 1000.0:.1f}m | {int(getattr(ctx, 'n_girders', 3))} GIRDERS)",
        "params": {
            "span": girder_l,
            "deckW": int(round(float(getattr(ctx, "deck_w_mm", 8400)))),
            "girderD": int(round(float(getattr(ctx, "super_depth_mm", 3020)))),
            "webB": int(round(float(getattr(ctx, "web_thk_mm", 300)))),
            "bulbW": int(round(float(getattr(ctx, "bulb_w_mm", 900)))),
            "topFlangeW": int(round(float(getattr(ctx, "top_flange_w_mm", 1000)))),
            "slabT": int(round(float(getattr(ctx, "slab_thk_mm", 220)))),
            "endBlockL": eb_tot,
            "taperL": tap_l,
            "nGirders": int(getattr(ctx, "n_girders", 3)),
        },
        "layers": layers,
    }


def build_all_bridge_lsp_payloads_from_gfc_ctx(ctx: Any) -> list[dict[str, Any]]:
    """Return ready-to-compile 21-layer AutoLISP payloads for ALL active components of ANY of the 12 bridge families."""
    from app.rebar_section_slicer_dxf import _map_bridge_params_to_studio
    from app.rebar_spec_v2 import STUDIO_TO_BRIDGE_KEY
    from app.segment_ast_checker import _resolve_active_spray_groups_for_component

    bt = str(getattr(ctx, "bridge_type", "tbeam") or "tbeam").strip().lower()
    sp_c2c = int(round(ctx.spans_mm[0])) if getattr(ctx, "spans_mm", None) else 25000
    n_sp = max(1, len(getattr(ctx, "spans_mm", [sp_c2c]) or [sp_c2c]))
    deck_w = int(round(float(getattr(ctx, "deck_w_mm", 8500))))
    slab_t = int(round(float(getattr(ctx, "slab_thk_mm", 225))))
    sup_d = int(round(float(getattr(ctx, "super_depth_mm", 1800))))
    fy_v = int(round(float(getattr(ctx, "fy_mpa", 500) or 500)))
    fck_sub = int(round(float(getattr(ctx, "fck_sub", 35) or 35)))
    fck_sup = int(round(float(getattr(ctx, "fck_girder", 40) or 40)))
    proj_title = str(getattr(ctx, "project_title", "") or f"CONSTRUCTION OF {n_sp}x{sp_c2c / 1000.0:.1f}m SPAN BRIDGE")
    client_nm = str(getattr(ctx, "client_name", "") or "PROJECT AUTHORITY / CLIENT")

    raw_p = getattr(ctx, "raw_params", None) if isinstance(getattr(ctx, "raw_params", None), dict) else {}
    geo3d = getattr(ctx, "geometry_3d", None) if isinstance(getattr(ctx, "geometry_3d", None), dict) else {}

    active_specs: list[tuple[str, str, str]] = []
    if bt == "boxb":
        active_specs.append(("box_2cell", "RCC Box Bridge / Culvert", "01_BOX_CULVERT_SD"))
    else:
        if bt == "psci":
            active_specs.append(("psci_girder", "Precast PSC L-Girder", "01_PSC_L_GIRDER_SD"))
            active_specs.append(("solid_slab", "Deck Slab & Crash Barrier", "02_DECK_SLAB_SD"))
            active_specs.append(("cross_girder", "End & Int. Cross Girder", "03_CROSS_GIRDER_SD"))
        elif bt == "tbeam":
            active_specs.append(("tbeam_3g", "RCC T-Beam Girder & Deck", "01_RCC_TBEAM_SD"))
            active_specs.append(("solid_slab", "Deck Slab & Crash Barrier", "02_DECK_SLAB_SD"))
            active_specs.append(("cross_girder", "End & Int. Cross Girder", "03_CROSS_GIRDER_SD"))
        elif bt in ("box", "extra"):
            active_specs.append(("psc_box_1cell", "PSC Box Girder & PT", "01_PSC_BOX_GIRDER_SD"))
            active_specs.append(("solid_slab", "Top Deck & Crash Barrier", "02_DECK_SLAB_SD"))
        elif bt == "slab":
            active_specs.append(("solid_slab", "Solid / PSC Deck Slab", "01_SOLID_SLAB_SD"))
        else:
            # Steel Composite (`splate`, `sbox`), `truss`, `arch`, `cs`, `susp`: RCC Composite Deck + Cross-Girder + Substructure!
            active_specs.append(("solid_slab", "Composite RCC Deck & Barrier", "01_COMPOSITE_DECK_SD"))
            active_specs.append(("cross_girder", "End Diaphragm / Cross Beam", "02_CROSS_GIRDER_SD"))

        if n_sp >= 2:
            active_specs.append(("pier_cap", "RCC Pier Cap & Pedestals", "04_PIER_CAP_SD"))
            p_type = str(getattr(ctx, "pier_type", "") or raw_p.get("pier") or "circ").lower()
            if any(k in p_type for k in ("wall", "rect", "solid", "pylon", "portal")):
                active_specs.append(("pier_rect", "Rectangular / Wall Pier", "05_PIER_SHAFT_SD"))
            else:
                active_specs.append(("pier_circ", "Circular RCC Pier Shaft", "05_PIER_SHAFT_SD"))

        active_specs.append(("abutment", "RCC Abutment & Dirt Wall", "06_ABUTMENT_SD"))

        f_type = str(getattr(ctx, "fnd_type", "") or raw_p.get("fnd") or "pile").lower()
        if any(k in f_type for k in ("open", "raft", "spread", "shallow")):
            active_specs.append(("open_footing", "RCC Open Foundation", "07_OPEN_FOOTING_SD"))
        elif "well" in f_type or "caisson" in f_type:
            active_specs.append(("well_caisson", "Well Caisson Foundation", "07_WELL_CAISSON_SD"))
        else:
            active_specs.append(("pile_cap", "RCC Pile Cap & Bored Piles", "07_PILE_CAP_SD"))

    out_list: list[dict[str, Any]] = []
    for idx_s, (cid, label_ui, file_stem) in enumerate(active_specs, start=1):
        out_list.append(build_component_lsp_payload_from_gfc_ctx(ctx, cid, label_ui, file_stem, idx_s))
    return out_list


def build_component_lsp_payload_from_gfc_ctx(ctx: Any, cid: str, label_ui: str, file_stem: str, idx_s: int = 1) -> dict[str, Any]:
    """Build ONE ready-to-compile component AutoLISP payload (used by the full pack and the K-139 3-Tier modular pack)."""
    from app.rebar_section_slicer_dxf import _map_bridge_params_to_studio
    from app.rebar_spec_v2 import STUDIO_TO_BRIDGE_KEY
    from app.segment_ast_checker import _resolve_active_spray_groups_for_component

    bt = str(getattr(ctx, "bridge_type", "tbeam") or "tbeam").strip().lower()
    sp_c2c = int(round(ctx.spans_mm[0])) if getattr(ctx, "spans_mm", None) else 25000
    n_sp = max(1, len(getattr(ctx, "spans_mm", [sp_c2c]) or [sp_c2c]))
    deck_w = int(round(float(getattr(ctx, "deck_w_mm", 8500))))
    slab_t = int(round(float(getattr(ctx, "slab_thk_mm", 225))))
    sup_d = int(round(float(getattr(ctx, "super_depth_mm", 1800))))
    fy_v = int(round(float(getattr(ctx, "fy_mpa", 500) or 500)))
    fck_sub = int(round(float(getattr(ctx, "fck_sub", 35) or 35)))
    fck_sup = int(round(float(getattr(ctx, "fck_girder", 40) or 40)))
    proj_title = str(getattr(ctx, "project_title", "") or f"CONSTRUCTION OF {n_sp}x{sp_c2c / 1000.0:.1f}m SPAN BRIDGE")
    client_nm = str(getattr(ctx, "client_name", "") or "PROJECT AUTHORITY / CLIENT")
    raw_p = getattr(ctx, "raw_params", None) if isinstance(getattr(ctx, "raw_params", None), dict) else {}
    geo3d = getattr(ctx, "geometry_3d", None) if isinstance(getattr(ctx, "geometry_3d", None), dict) else {}

    if cid == "psci_girder":
        pl = build_psci_lsp_payload_from_gfc_ctx(ctx)
        pl["label"] = label_ui
        pl["file_stem"] = file_stem
        return pl

    if True:
        b_key = STUDIO_TO_BRIDGE_KEY.get(cid, "deck_slab")
        base_p = _map_bridge_params_to_studio(cid, raw_p, geo3d=geo3d)
        if cid == "solid_slab":
            base_p["slW"] = deck_w
            base_p["slD"] = sup_d if bt == "slab" else slab_t
            base_p["slL"] = max(4000, min(18000, sp_c2c))
        elif cid == "tbeam_3g":
            base_p.update({"span": sp_c2c, "deckW": deck_w, "girderD": sup_d, "slabT": slab_t, "nGirders": int(getattr(ctx, "n_girders", 3))})
        elif cid == "psc_box_1cell":
            base_p.update({"span": sp_c2c, "deckW": deck_w, "boxD": sup_d, "topT": max(240, slab_t)})
        elif cid == "cross_girder":
            base_p.update({"cgL": max(3200, deck_w - 1600), "cgD": max(750, sup_d - slab_t - 150)})
        elif cid == "box_2cell":
            base_p.update({"cellW": max(2000, sp_c2c), "barrel": deck_w})

        prms_res, cov_res, sgs_res, tpl_lbl = _resolve_active_spray_groups_for_component(cid, b_key, base_p, None, None)
        fck_use = fck_sup if cid in ("tbeam_3g", "psc_box_1cell", "solid_slab", "cross_girder") else fck_sub
        return {
            "component": cid,
            "label": label_ui,
            "file_stem": file_stem,
            "templateName": str(tpl_lbl or cid),
            "concreteGrade": f"M{max(30, fck_use)}",
            "steelGrade": f"Fe{fy_v}D",
            "cover_mm": int(round(float(cov_res or 45))),
            "projectTitle": proj_title,
            "clientName": client_nm,
            "drawingNo": f"DLCSPL-GFC-{bt.upper()}-SD-{idx_s:02d}",
            "spanLabel": f"(SPAN {n_sp}x{sp_c2c / 1000.0:.1f}m | {label_ui.upper()})",
            "params": prms_res,
            "sprayGroups": sgs_res,
        }


