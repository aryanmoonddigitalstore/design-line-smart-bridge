"""Native MIDAS CIM V210 + CAD INFRA-DESIGN V210 Import Pack Generator (Guideline G-11 & G-12).

Strictly produces native MIDAS CIM inputs, optional manual CAD ID LISP helpers, and an HTML Calculation Dossier:
  - <slug>_3D.ifc (IFC4 solids across all 12 bridge types, verified via ifcopenshell.geom)
  - cim_text_sections/*.csv (Official Article 36400563333401 *SETTING_USER_SECTION / *SECTION_SHAPE, shape / *PLATE_LINE, UTF-8)
  - cim_curve_library/<slug>_Main_Curve.csv (Official Article 36400571621017 Text File : Curve, UTF-8)
  - cim_assembly/<slug>_Assembly_Unit.csv (Official Article 36400543340057 *SETTING / *CONSTRAINT_PLANE / *MAIN_CONSTRAINT_PATH, UTF-8)
  - user_sections_dxf/*.dxf (1:1 true-mm closed LWPOLYLINE profiles for CIMUSERSECTION)
  - alignment/<slug>_CIM_Layout.csv (Official Article 36400587903129 *SETTING / *HORIZONTAL_ALIGNMENT_BY_LENGTH) & <slug>_Alignment.xml (LandXML 1.2)
  - cad_id_helpers/CAD_ID_Bridge_Helper.lsp (Optional manual APPLOAD convenience helper for CAD INFRA-DESIGN V210)
  - civil_nx/<slug>.mct + CIM_COMPATIBILITY.txt
  - <slug>_CIM_Params_BOQ.xlsx (5-sheet Params + Stage-1 vs Stage-2 BOQ + Manual CIM Guide)
  - ../IRC_Verification_Report.html (Calculation dossier only — NEVER a substitute Python 2D drawing!)
"""

from __future__ import annotations

import html
import math
import shutil
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Any

import ezdxf
try:
    import ifcopenshell
    import ifcopenshell.geom
except ImportError:
    ifcopenshell = None  # type: ignore[assignment]
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from app.civil_nx_builders.common import BridgeSpec


def _ifc_guid() -> str:
    return ifcopenshell.guid.compress(uuid.uuid4().hex)


def _i_poly(h: float, bft: float, tft: float, tw: float, bfb: float, tfb: float, top_z: float) -> list[tuple[float, float]]:
    z0, z1 = top_z, top_z - tft
    z2, z3 = top_z - h + tfb, top_z - h
    bt, bb, hw = bft / 2.0, bfb / 2.0, tw / 2.0
    return [(-bt, z0), (bt, z0), (bt, z1), (hw, z1), (hw, z2), (bb, z2), (bb, z3), (-bb, z3), (-bb, z2), (-hw, z2), (-hw, z1), (-bt, z1)]


def _psc_i_poly(D_g: float, bw: float, top_z: float) -> list[tuple[float, float]]:
    bt, bf, hw = 0.40, 0.35, max(0.14, bw / 2.0)
    z0 = top_z
    return [
        (-bt, z0), (bt, z0), (bt, z0 - 0.16), (hw, z0 - 0.30), (hw, z0 - D_g + 0.35),
        (bf, z0 - D_g + 0.20), (bf, z0 - D_g), (-bf, z0 - D_g), (-bf, z0 - D_g + 0.20),
        (-hw, z0 - D_g + 0.35), (-hw, z0 - 0.30), (-bt, z0 - 0.16),
    ]


def _rect(cx: float, cy: float, w: float, h: float) -> list[tuple[float, float]]:
    hw, hh = w / 2.0, h / 2.0
    return [(cx - hw, cy - hh), (cx + hw, cy - hh), (cx + hw, cy + hh), (cx - hw, cy + hh)]


def build_ifc4_bridge(spec: BridgeSpec, out_ifc: Path) -> dict[str, Any]:
    """Generate clean valid IFC4 3D BrIM model for any BridgeSpec and verify all solids via ifcopenshell.geom."""
    f = ifcopenshell.file(schema="IFC4")
    org = f.createIfcOrganization(Name="Design Line Consultancy Services Pvt Ltd")
    person = f.createIfcPerson(FamilyName="Bridge Engineer")
    pa = f.createIfcPersonAndOrganization(ThePerson=person, TheOrganization=org)
    app = f.createIfcApplication(ApplicationDeveloper=org, Version="1.0", ApplicationFullName="Design Line Smart Bridge MIDAS", ApplicationIdentifier="DLSB")
    owner = f.createIfcOwnerHistory(OwningUser=pa, OwningApplication=app, State="READWRITE", ChangeAction="ADDED", CreationDate=int(datetime.now().timestamp()))

    u_assign = f.createIfcUnitAssignment([
        f.createIfcSIUnit(UnitType="LENGTHUNIT", Name="METRE"),
        f.createIfcSIUnit(UnitType="AREAUNIT", Name="SQUARE_METRE"),
        f.createIfcSIUnit(UnitType="VOLUMEUNIT", Name="CUBIC_METRE"),
        f.createIfcSIUnit(UnitType="PLANEANGLEUNIT", Name="RADIAN"),
    ])
    pt0 = f.createIfcCartesianPoint((0.0, 0.0, 0.0))
    dz = f.createIfcDirection((0.0, 0.0, 1.0))
    dx = f.createIfcDirection((1.0, 0.0, 0.0))
    dy = f.createIfcDirection((0.0, 1.0, 0.0))
    dnx = f.createIfcDirection((-1.0, 0.0, 0.0))

    wcs = f.createIfcAxis2Placement3D(pt0, dz, dx)
    ctx = f.createIfcGeometricRepresentationContext(ContextIdentifier="Model", ContextType="Model", CoordinateSpaceDimension=3, Precision=1e-5, WorldCoordinateSystem=wcs)
    body_ctx = f.createIfcGeometricRepresentationSubContext(ContextIdentifier="Body", ContextType="Model", ParentContext=ctx, TargetView="MODEL_VIEW")

    proj = f.createIfcProject(GlobalId=_ifc_guid(), OwnerHistory=owner, Name=spec.project_name, RepresentationContexts=[ctx], UnitsInContext=u_assign)
    site_lp = f.createIfcLocalPlacement(RelativePlacement=wcs)
    site = f.createIfcSite(GlobalId=_ifc_guid(), OwnerHistory=owner, Name="Bridge Site", ObjectPlacement=site_lp, CompositionType="ELEMENT")
    bldg_lp = f.createIfcLocalPlacement(PlacementRelTo=site_lp, RelativePlacement=wcs)
    bldg = f.createIfcBuilding(GlobalId=_ifc_guid(), OwnerHistory=owner, Name=spec.slug, ObjectPlacement=bldg_lp, CompositionType="ELEMENT")
    f.createIfcRelAggregates(GlobalId=_ifc_guid(), OwnerHistory=owner, RelatingObject=proj, RelatedObjects=[site])
    f.createIfcRelAggregates(GlobalId=_ifc_guid(), OwnerHistory=owner, RelatingObject=site, RelatedObjects=[bldg])

    storeys = {}
    st_objs = []
    for sname in ("01_Superstructure_Main", "02_Superstructure_Deck", "03_Bearings_Stoppers", "04_Substructure"):
        sp = f.createIfcLocalPlacement(PlacementRelTo=bldg_lp, RelativePlacement=wcs)
        st = f.createIfcBuildingStorey(GlobalId=_ifc_guid(), OwnerHistory=owner, Name=sname, ObjectPlacement=sp, CompositionType="ELEMENT", Elevation=0.0)
        storeys[sname] = (st, sp, [])
        st_objs.append(st)
    f.createIfcRelAggregates(GlobalId=_ifc_guid(), OwnerHistory=owner, RelatingObject=bldg, RelatedObjects=st_objs)

    counts: dict[str, int] = {}

    def add_solid(
        storey_key: str,
        cls_name: str,
        name: str,
        outer_pts: list[tuple[float, float]],
        depth: float,
        ox: float,
        oy: float,
        oz: float,
        axis_dir=dz,
        ref_dir=dx,
        predef: str | None = None,
        inner_voids: list[list[tuple[float, float]]] | None = None,
    ) -> None:
        if depth <= 1e-4 or len(outer_pts) < 3:
            return
        _, sp, lst = storeys[storey_key]
        pts = [f.createIfcCartesianPoint((float(a), float(b))) for a, b in outer_pts]
        pts.append(pts[0])
        outer_curve = f.createIfcPolyline(pts)
        if inner_voids:
            vcurves = []
            for vp in inner_voids:
                vpts = [f.createIfcCartesianPoint((float(a), float(b))) for a, b in vp]
                vpts.append(vpts[0])
                vcurves.append(f.createIfcPolyline(vpts))
            prof = f.createIfcArbitraryProfileDefWithVoids(ProfileType="AREA", ProfileName=name, OuterCurve=outer_curve, InnerCurves=vcurves)
        else:
            prof = f.createIfcArbitraryClosedProfileDef(ProfileType="AREA", ProfileName=name, OuterCurve=outer_curve)
        pos3d = f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((0.0, 0.0, 0.0)), dz, dx)
        solid = f.createIfcExtrudedAreaSolid(SweptArea=prof, Position=pos3d, ExtrudedDirection=dz, Depth=float(depth))
        rep = f.createIfcShapeRepresentation(ContextOfItems=body_ctx, RepresentationIdentifier="Body", RepresentationType="SweptSolid", Items=[solid])
        pds = f.createIfcProductDefinitionShape(Representations=[rep])
        ax = f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((float(ox), float(oy), float(oz))), axis_dir, ref_dir)
        lp = f.createIfcLocalPlacement(PlacementRelTo=sp, RelativePlacement=ax)
        kwargs: dict[str, Any] = {"GlobalId": _ifc_guid(), "OwnerHistory": owner, "Name": name, "ObjectPlacement": lp, "Representation": pds}
        if predef and cls_name in ("IfcBeam", "IfcSlab", "IfcPlate", "IfcColumn", "IfcWall", "IfcFooting"):
            kwargs["PredefinedType"] = predef
        ent = f.create_entity(cls_name, **kwargs)
        lst.append(ent)
        counts[cls_name] = counts.get(cls_name, 0) + 1

    def add_line_member(storey_key: str, cls_name: str, name: str, p1: tuple[float, float, float], p2: tuple[float, float, float], w: float, h: float) -> None:
        vx, vy, vz = p2[0] - p1[0], p2[1] - p1[1], p2[2] - p1[2]
        length = math.sqrt(vx * vx + vy * vy + vz * vz)
        if length <= 1e-4:
            return
        ux, uy, uz = vx / length, vy / length, vz / length
        # Construct orthogonal ref direction
        if abs(uz) < 0.9:
            rx, ry, rz = -uy, ux, 0.0
        else:
            rx, ry, rz = 1.0, 0.0, 0.0
        rn = math.sqrt(rx * rx + ry * ry + rz * rz)
        rx, ry, rz = rx / rn, ry / rn, rz / rn
        ax_d = f.createIfcDirection((float(ux), float(uy), float(uz)))
        rf_d = f.createIfcDirection((float(rx), float(ry), float(rz)))
        add_solid(storey_key, cls_name, name, _rect(0.0, 0.0, w, h), length, p1[0], p1[1], p1[2], axis_dir=ax_d, ref_dir=rf_d)

    bt = spec.bridge_type
    L_eff = spec.L_eff_m
    L_exp = spec.L_exp_m
    brg_off = max(0.0, (L_exp - L_eff) / 2.0)
    dw = spec.deck_width_m
    hw_d = dw / 2.0
    cw = spec.cw_width_m
    hw_c = cw / 2.0
    ds = spec.D_total_m if bt == "slab" else spec.ds_m
    wc = spec.wc_m

    def add_deck_and_barriers(x_start: float, length: float, include_wc: bool = True) -> None:
        crown = hw_d * 0.025
        deck_pts = [(-hw_d, -ds), (hw_d, -ds), (hw_d, 0.0), (0.0, crown), (-hw_d, 0.0)]
        add_solid("02_Superstructure_Deck", "IfcSlab", "Deck_Slab_Camber", deck_pts, length, x_start, 0.0, 0.0, axis_dir=dx, ref_dir=dy, predef="FLOOR")
        if include_wc:
            wc_drop = hw_c * 0.025
            wc_pts = [(-hw_c, crown - wc_drop), (0.0, crown), (hw_c, crown - wc_drop), (hw_c, crown - wc_drop + wc), (0.0, crown + wc), (-hw_c, crown - wc_drop + wc)]
            add_solid("02_Superstructure_Deck", "IfcSlab", "Wearing_Coat_AC", wc_pts, length, x_start, 0.0, 0.0, axis_dir=dx, ref_dir=dy, predef="ROOF")
        for sgn, lbl in [(-1.0, "L"), (+1.0, "R")]:
            y_cb = sgn * (hw_d - 0.225)
            cb_pts = [(y_cb - 0.225, 0.0), (y_cb + 0.225, 0.0), (y_cb + 0.225, 1.00), (y_cb - 0.225, 1.00)]
            add_solid("02_Superstructure_Deck", "IfcBeam", f"Crash_Barrier_{lbl}", cb_pts, length, x_start, 0.0, 0.0, axis_dir=dx, ref_dir=dy, predef="BEAM")

    z_soffit = -spec.D_total_m

    if bt == "splate":
        sp = spec.girder_spacing_m
        ys = [round(-(spec.nG - 1) * sp / 2.0 + g * sp, 4) for g in range(spec.nG)]
        D_g = spec.hw_m + spec.tft_m + spec.tfb_m
        z_soffit = -(ds + D_g)
        oh = max(0.0, (spec.L_steel_m - L_eff) / 2.0)
        g_prof = _i_poly(D_g, spec.bft_m, spec.tft_m, spec.tw_m, spec.bfb_m, spec.tfb_m, -ds)
        pitch = L_eff / max(4, spec.n_panels)
        splices_x = [5.2, L_eff - 5.2] if L_eff > 14.0 else []

        for gi, yc in enumerate(ys, start=1):
            add_solid("01_Superstructure_Main", "IfcBeam", f"Main_Plate_Girder_G{gi}", g_prof, spec.L_steel_m, -oh, yc, 0.0, axis_dir=dx, ref_dir=dy, predef="BEAM")
            stiff_h = D_g - spec.tft_m - spec.tfb_m
            stiff_z0 = z_soffit + spec.tfb_m
            for st_i in range(spec.n_panels + 1):
                sx = st_i * pitch
                if any(abs(sx - spx) < 0.70 for spx in splices_x):
                    continue
                is_brg = st_i in (0, spec.n_panels)
                sw = 0.19 if is_brg else 0.10
                for sgn, lbl in [(-1.0, "L"), (+1.0, "R")]:
                    add_solid("01_Superstructure_Main", "IfcPlate", f"Stiff_G{gi}_{st_i}_{lbl}", _rect(sx, sgn * (spec.tw_m / 2.0 + sw / 2.0), 0.012, sw), stiff_h, 0.0, yc, stiff_z0, predef="SHEET")
            for s_i, spx in enumerate(splices_x, start=1):
                add_solid("01_Superstructure_Main", "IfcPlate", f"Splice_Top_G{gi}_{s_i}", _rect(spx, yc, 1.17, spec.bft_m), 0.016, 0.0, 0.0, -ds, predef="SHEET")
                add_solid("01_Superstructure_Main", "IfcPlate", f"Splice_Bot_G{gi}_{s_i}", _rect(spx, yc, 1.17, spec.bfb_m), 0.016, 0.0, 0.0, z_soffit - 0.016, predef="SHEET")

        xg_prof = _i_poly(spec.xg_H_m, spec.xg_B_m, spec.xg_tf_m, spec.xg_tw_m, spec.xg_B_m, spec.xg_tf_m, -ds)
        br_prof = _i_poly(0.60, 0.20, 0.012, 0.010, 0.20, 0.012, -0.35)
        for bay_i in range(len(ys) - 1):
            for ex in (0.0, L_eff):
                add_solid("01_Superstructure_Main", "IfcBeam", f"End_XG_{ex:.1f}_B{bay_i+1}", xg_prof, sp, ex, ys[bay_i], 0.0, axis_dir=dy, ref_dir=dnx, predef="BEAM")
            for frac in (0.25, 0.50, 0.75):
                add_solid("01_Superstructure_Main", "IfcBeam", f"Int_Brace_{frac:.2f}_B{bay_i+1}", br_prof, sp, L_eff * frac, ys[bay_i], 0.0, axis_dir=dy, ref_dir=dnx, predef="BEAM")

        add_deck_and_barriers(-brg_off, L_exp)

    elif bt == "sbox":
        sp = spec.girder_spacing_m
        ys = [round(-(spec.nG - 1) * sp / 2.0 + g * sp, 4) for g in range(spec.nG)]
        D_g = spec.D_girder_m
        z_soffit = -(ds + D_g)
        b_top, b_bot = 1.60, 1.15
        tub_outer = [(-b_top / 2 - 0.3, -ds), (-b_top / 2 + 0.3, -ds), (-b_top / 2 + 0.3, -ds - 0.025), (-b_top / 2, -ds - 0.025), (-b_bot / 2, z_soffit), (b_bot / 2, z_soffit), (b_top / 2, -ds - 0.025), (b_top / 2 - 0.3, -ds - 0.025), (b_top / 2 - 0.3, -ds), (b_top / 2 + 0.3, -ds), (b_top / 2 + 0.3, -ds - 0.025), (b_top / 2 + 0.04, -ds - 0.025), (b_bot / 2 + 0.03, z_soffit - 0.03), (-b_bot / 2 - 0.03, z_soffit - 0.03), (-b_top / 2 - 0.04, -ds - 0.025), (-b_top / 2 - 0.3, -ds - 0.025)]
        for gi, yc in enumerate(ys, start=1):
            add_solid("01_Superstructure_Main", "IfcBeam", f"Steel_Tub_G{gi}", tub_outer, L_eff + 0.8, -0.4, yc, 0.0, axis_dir=dx, ref_dir=dy, predef="BEAM")
        add_deck_and_barriers(-brg_off, L_exp)

    elif bt == "psci":
        sp = spec.girder_spacing_m
        ys = [round(-(spec.nG - 1) * sp / 2.0 + g * sp, 4) for g in range(spec.nG)]
        D_g = spec.D_girder_m
        z_soffit = -(ds + D_g)
        g_prof = _psc_i_poly(D_g, spec.bw_m, -ds)
        for sp_k, s_len in enumerate(spec.span_lengths_m):
            x0 = sum(spec.span_lengths_m[:sp_k])
            for gi, yc in enumerate(ys, start=1):
                add_solid("01_Superstructure_Main", "IfcBeam", f"PSC_IGirder_S{sp_k+1}_G{gi}", g_prof, s_len + 0.6, x0 - 0.3, yc, 0.0, axis_dir=dx, ref_dir=dy, predef="BEAM")
            diaph_prof = _rect(0.0, -ds - D_g * 0.45, 0.30, D_g * 0.72)
            for bay_i in range(len(ys) - 1):
                for dfrac in (0.0, 0.5, 1.0):
                    add_solid("01_Superstructure_Main", "IfcBeam", f"PSC_Diaph_S{sp_k+1}_{dfrac:.1f}_B{bay_i+1}", diaph_prof, sp, x0 + dfrac * s_len, ys[bay_i], 0.0, axis_dir=dy, ref_dir=dnx, predef="BEAM")
        add_deck_and_barriers(-brg_off, L_exp)

    elif bt == "box":
        D_b = max(1.6, spec.D_total_m)
        z_soffit = -D_b
        wb_bot = max(3.0, dw - 2.4)
        outer = [(-hw_d, 0.0), (hw_d, 0.0), (hw_d, -0.25), (wb_bot / 2 + 0.6, -0.45), (wb_bot / 2, -D_b), (-wb_bot / 2, -D_b), (-wb_bot / 2 - 0.6, -0.45), (-hw_d, -0.25)]
        inner = [(-(wb_bot / 2 - 0.45), -D_b + 0.28), ((wb_bot / 2 - 0.45), -D_b + 0.28), ((wb_bot / 2 - 0.25), -0.35), (-(wb_bot / 2 - 0.25), -0.35)]
        add_solid("01_Superstructure_Main", "IfcBeam", "PSC_Box_Girder_1Cell", outer, L_exp, -brg_off, 0.0, 0.0, axis_dir=dx, ref_dir=dy, inner_voids=[inner], predef="BEAM")
        add_deck_and_barriers(-brg_off, L_exp, include_wc=True)

    elif bt in ("tbeam", "slab"):
        if bt == "slab":
            z_soffit = -spec.D_total_m
            add_solid("01_Superstructure_Main", "IfcSlab", "RCC_Solid_Slab", [(-hw_d, -spec.D_total_m), (hw_d, -spec.D_total_m), (hw_d, 0.0), (-hw_d, 0.0)], L_exp, -brg_off, 0.0, 0.0, axis_dir=dx, ref_dir=dy, predef="FLOOR")
            add_deck_and_barriers(-brg_off, L_exp, include_wc=True)
        else:
            sp = spec.girder_spacing_m
            ys = [round(-(spec.nG - 1) * sp / 2.0 + g * sp, 4) for g in range(spec.nG)]
            z_soffit = -spec.D_total_m
            w_prof = _rect(0.0, -ds - (spec.D_total_m - ds) / 2.0, spec.bw_m, spec.D_total_m - ds)
            for gi, yc in enumerate(ys, start=1):
                add_solid("01_Superstructure_Main", "IfcBeam", f"RCC_TBeam_Web_G{gi}", w_prof, L_eff + 0.4, -0.2, yc, 0.0, axis_dir=dx, ref_dir=dy, predef="BEAM")
            add_deck_and_barriers(-brg_off, L_exp)

    elif bt == "boxb":
        # Multi-cell closed box extruded along Y (-dw/2 to +dw/2)
        n_c = max(1, spec.cells)
        cw_cell, tw_b, ts_b, tb_b, hc_b = spec.cell_width_m, spec.tw_box_m, spec.ts_m, spec.tb_m, spec.cell_height_m
        L_box = n_c * cw_cell + (n_c + 1) * tw_b
        H_box = hc_b + ts_b + tb_b
        outer = [(0.0, 0.0), (L_box, 0.0), (L_box, -H_box), (0.0, -H_box)]
        voids = []
        for c_i in range(n_c):
            x1 = tw_b + c_i * (cw_cell + tw_b)
            x2 = x1 + cw_cell
            voids.append([(x1, -ts_b), (x2, -ts_b), (x2, -ts_b - hc_b), (x1, -ts_b - hc_b)])
        add_solid("01_Superstructure_Main", "IfcSlab", f"RCC_{n_c}Cell_Box_Barrel", outer, dw, 0.0, -hw_d, 0.0, axis_dir=dy, ref_dir=dnx, inner_voids=voids, predef="FLOOR")
        for r_sgn, r_lbl in [(-1.0, "L"), (+1.0, "R")]:
            for end_x, e_lbl, e_sgn in [(0.0, "A1", -1.0), (L_box, "A2", +1.0)]:
                add_solid("04_Substructure", "IfcWall", f"Wing_Wall_{e_lbl}_{r_lbl}", _rect(end_x + e_sgn * 1.5, r_sgn * (hw_d + 0.4), 3.0, 0.35), H_box + spec.cover_m, 0.0, 0.0, -H_box, predef="SOLIDWALL")

    elif bt == "truss":
        nd = max(6, int(spec.n_panels // 2 * 2))
        a = L_eff / nd
        h = max(5.5, spec.truss_h_m)
        hbt = max(6.0, spec.truss_bt_m) / 2.0
        for s_y, side in [(-hbt, "L"), (+hbt, "R")]:
            for i in range(nd):
                add_line_member("01_Superstructure_Main", "IfcBeam", f"BotChord_{side}_{i}", (i * a, s_y, 0.0), ((i + 1) * a, s_y, 0.0), 0.65, 0.65)
            for i in range(1, nd - 1):
                add_line_member("01_Superstructure_Main", "IfcBeam", f"TopChord_{side}_{i}", (i * a, s_y, h), ((i + 1) * a, s_y, h), 0.65, 0.65)
            add_line_member("01_Superstructure_Main", "IfcBeam", f"EndPost_{side}_1", (0.0, s_y, 0.0), (a, s_y, h), 0.65, 0.65)
            add_line_member("01_Superstructure_Main", "IfcBeam", f"EndPost_{side}_2", (L_eff, s_y, 0.0), (L_eff - a, s_y, h), 0.65, 0.65)
            for i in range(1, nd):
                add_line_member("01_Superstructure_Main", "IfcBeam", f"Vert_{side}_{i}", (i * a, s_y, 0.0), (i * a, s_y, h), 0.45, 0.45)
            for i in range(1, nd - 1):
                p_a = (i * a, s_y, 0.0 if i % 2 == 1 else h)
                p_b = ((i + 1) * a, s_y, h if i % 2 == 1 else 0.0)
                add_line_member("01_Superstructure_Main", "IfcBeam", f"Diag_{side}_{i}", p_a, p_b, 0.45, 0.45)
        for i in range(nd + 1):
            add_line_member("01_Superstructure_Main", "IfcBeam", f"CrossGirder_{i}", (i * a, -hbt, 0.0), (i * a, hbt, 0.0), 0.35, 0.85)
        add_deck_and_barriers(0.0, L_eff)

    else:
        # Long-span spine + arch/pylons
        add_solid("01_Superstructure_Main", "IfcBeam", f"LongSpan_Deck_{bt}", _rect(0.0, -spec.D_total_m / 2.0, dw, spec.D_total_m), L_eff, 0.0, 0.0, 0.0, axis_dir=dx, ref_dir=dy, predef="BEAM")
        add_line_member("01_Superstructure_Main", "IfcColumn", "Pylon_Main", (L_eff * 0.25, 0.0, -2.0), (L_eff * 0.25, 0.0, 0.2 * L_eff), 2.5, 2.5)
        add_deck_and_barriers(0.0, L_eff)

    # Substructure: Bearings + Pedestals + Abutments/Piers for non-box-culvert bridges
    if bt != "boxb":
        supp_xs = [sum(spec.span_lengths_m[:k]) for k in range(len(spec.span_lengths_m) + 1)]
        ys_brg = [-(spec.nG - 1) * spec.girder_spacing_m / 2.0 + g * spec.girder_spacing_m for g in range(spec.nG)] if bt in ("splate", "sbox", "psci", "tbeam") else [-2.5, 2.5]
        z_brg_b = z_soffit - spec.sole_t_m - spec.brg_h_m
        z_ped_b = z_brg_b - spec.ped_h_m
        for s_i, sx in enumerate(supp_xs):
            lbl = "A1" if s_i == 0 else ("A2" if s_i == len(supp_xs) - 1 else f"P{s_i}")
            for bi, by in enumerate(ys_brg, start=1):
                add_solid("03_Bearings_Stoppers", "IfcBuildingElementProxy", f"Bearing_{lbl}_B{bi}", _rect(sx, by, 0.50, 0.50), spec.brg_h_m, 0.0, 0.0, z_brg_b)
                add_solid("03_Bearings_Stoppers", "IfcColumn", f"Pedestal_{lbl}_B{bi}", _rect(sx, by, 0.90, 0.90), spec.ped_h_m, 0.0, 0.0, z_ped_b, predef="COLUMN")
            add_solid("04_Substructure", "IfcBeam", f"Cap_{lbl}", _rect(sx, 0.0, 1.50, dw), 0.70, 0.0, 0.0, z_ped_b - 0.70, predef="BEAM")
            add_solid("04_Substructure", "IfcWall", f"Stem_{lbl}", _rect(sx, 0.0, 0.90, dw), 3.60, 0.0, 0.0, z_ped_b - 4.30, predef="SOLIDWALL")
            add_solid("04_Substructure", "IfcFooting", f"Foundation_{lbl}", _rect(sx, 0.0, 4.50, dw), 1.40, 0.0, 0.0, z_ped_b - 5.70, predef="PAD_FOOTING")

    for _, (st, _, lst) in storeys.items():
        if lst:
            f.createIfcRelContainedInSpatialStructure(GlobalId=_ifc_guid(), OwnerHistory=owner, RelatingStructure=st, RelatedElements=lst)

    out_ifc.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(out_ifc))

    # Strict geometric verification via ifcopenshell.geom
    f_chk = ifcopenshell.open(str(out_ifc))
    settings = ifcopenshell.geom.settings()
    bad_geo = 0
    for prod in f_chk.by_type("IfcProduct"):
        if prod.is_a("IfcSite") or prod.is_a("IfcBuilding") or prod.is_a("IfcBuildingStorey"):
            continue
        try:
            sh = ifcopenshell.geom.create_shape(settings, prod)
            if len(sh.geometry.verts) < 9:
                bad_geo += 1
        except Exception:
            bad_geo += 1

    return {"ifc_path": str(out_ifc), "bytes": out_ifc.stat().st_size, "entities": counts, "total_products": sum(counts.values()), "bad_geo": bad_geo}


def _write_user_section_csv(out_dir: Path, fname: str, sec_name: str, mat_type: str, pts_mm: list[tuple[float, float]], ref_y: float = 0.0, plate_lines: list[str] | None = None) -> Path:
    lines = [
        "*SETTING_USER_SECTION",
        ";NAME, MATERIAL TYPE",
        f"{sec_name}, {mat_type}",
        "",
        f"*SECTION_SHAPE, {sec_name}_Shape",
        ";LOOP (START VERTEX), X, Y, R, CW, BLEND TYPE, R (FILLET), L1 (CHAMFER), L2 (CHAMFER)",
    ]
    for i, (x, y) in enumerate(pts_mm):
        lines.append(f"{1 if i == 0 else 0}, {x:.4f}, {y:.4f}, 0.0000, 0, none, , , ")
    if plate_lines:
        lines.extend([
            "",
            "*PLATE_LINE",
            ";NAME, GEOMETRY TYPE, METHOD, X (START), Y (START), X (END), Y (END), X (OTHER), Y (OTHER), REVERSE, TAPERED, THICKNESS(START), THICKNESS(END), VARIATION TYPE, ORDER, RADIUS, CONVEXITY",
            *plate_lines,
        ])
    lines.extend(["", "*REFERENCE_LINE", ";NAME, ORIGIN(X), ORIGIN(Y), ROTATION ANGLE", f"Ref_Origin, 0, {ref_y:.1f}, 0"])
    p = out_dir / fname
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def _write_cad_id_helper_files(
    pack_dir: Path,
    spec: BridgeSpec,
    dxf_files: list[Path],
    summary: dict[str, Any],
) -> dict[str, Path]:
    """Generate optional manual CAD INFRA-DESIGN V210 AutoLISP helper and clean up legacy desktop auto-click files."""
    # Remove any legacy desktop automation artifacts inside pack_dir
    legacy_bat = pack_dir / "Auto_Run_CIM_and_CAD_ID.bat"
    if legacy_bat.exists():
        legacy_bat.unlink()
    legacy_dir = pack_dir / "cad_id_automation"
    if legacy_dir.exists() and legacy_dir.is_dir():
        shutil.rmtree(legacy_dir, ignore_errors=True)

    cad_dir = pack_dir / "cad_id_helpers"
    cad_dir.mkdir(parents=True, exist_ok=True)

    # Optional manual AutoLISP convenience module (loaded via APPLOAD inside CAD INFRA-DESIGN V210)
    my_val = (summary.get("max_uls_My_kNm") or {}).get("value", "n/a")
    dz_val = summary.get("max_ll_deflection_mm", "n/a")
    dz_lim = summary.get("deflection_limit_mm", "n/a")
    dc_val = summary.get("worst_dc", "n/a")
    ins_forms = "\n".join(
        f'  (command "_.-INSERT" "{dxf_p.as_posix()}" "{idx * 12000},0" 1 1 0)'
        for idx, dxf_p in enumerate(dxf_files)
    )
    lsp_src = "\n".join([
        f";;; Design Line Smart Bridge — Optional Manual CAD INFRA-DESIGN V210 Helper ({spec.project_name})",
        '(defun c:DL_SYNC (/ )',
        '  (setvar "CMDECHO" 0)',
        '  (command "_.UPDATEVIEW")',
        '  (command "_.REGENALL")',
        '  (command "_.ZOOM" "_E")',
        f'  (princ "\\n[Design Line] Synced CIM views | ULS My={my_val} kNm | LL dz={dz_val}/{dz_lim} mm | Worst DC={dc_val}")',
        '  (princ)',
        ')',
        '(defun c:DL_SECTIONS (/ old_fd)',
        '  (setq old_fd (getvar "FILEDIA"))',
        '  (setvar "FILEDIA" 0)',
        '  (setvar "INSUNITS" 4)',
        ins_forms,
        '  (setvar "FILEDIA" old_fd)',
        '  (command "_.ZOOM" "_E")',
        '  (command "_.REGENALL")',
        '  (princ "\\n[Design Line] Inserted 1:1 true-mm user section DXFs. Select outline and run CIMUSERSECTION.")',
        '  (princ)',
        ')',
        '(defun c:DL_AUTODIM (/ )',
        '  (command "_.VIEWAUTODIMENSION")',
        '  (command "_.DIMENSIONALIGN")',
        '  (command "_.ANNOTATIONALIGN")',
        '  (command "_.REGENALL")',
        '  (princ "\\n[Design Line] Executed VIEWAUTODIMENSION + DIMENSIONALIGN + ANNOTATIONALIGN.")',
        '  (princ)',
        ')',
        '(defun c:DL_EXPORT_ALL (/ )',
        '  (command "_.QSAVE")',
        '  (command "_.EXPORTSHEETS")',
        '  (princ "\\n[Design Line] Saved project and launched EXPORTSHEETS.")',
        '  (princ)',
        ')',
        '(princ "\\n[Design Line] Optional CAD INFRA-DESIGN V210 commands loaded: DL_SECTIONS, DL_SYNC, DL_AUTODIM, DL_EXPORT_ALL\\n")',
        '(princ)',
    ])
    lsp_path = cad_dir / "CAD_ID_Bridge_Helper.lsp"
    lsp_path.write_text(lsp_src + "\n", encoding="utf-8")

    return {
        "cad_helper_lsp": lsp_path,
    }


def build_cim_pack(
    spec: BridgeSpec,
    pack_dir: Path,
    stage2_summary: dict[str, Any],
    mct_src: Path | None,
    boq_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    """Generate the complete native MIDAS CIM V210 + CAD INFRA-DESIGN V210 Pack (G-11 compliant)."""
    pack_dir.mkdir(parents=True, exist_ok=True)
    bt = spec.bridge_type

    # 1. IFC4 3D Model
    ifc_path = pack_dir / f"{spec.slug}_3D.ifc"
    ifc_info = build_ifc4_bridge(spec, ifc_path)

    # 2. Official UTF-8 CIM Text User Section CSVs (mm, Article 36400563333401)
    text_dir = pack_dir / "cim_text_sections"
    text_dir.mkdir(parents=True, exist_ok=True)
    csv_files: list[Path] = []
    dw_mm = spec.deck_width_m * 1000.0
    ds_mm = spec.ds_m * 1000.0
    crown_mm = (dw_mm / 2.0) * 0.025
    deck_pts_mm = [(-dw_mm / 2.0, -ds_mm), (dw_mm / 2.0, -ds_mm), (dw_mm / 2.0, 0.0), (0.0, crown_mm), (-dw_mm / 2.0, 0.0)]
    csv_files.append(_write_user_section_csv(text_dir, "01_Deck_Slab_Camber_Concrete.csv", f"{spec.slug}_Deck_Slab", "concrete", deck_pts_mm, ref_y=-ds_mm))

    primary_girder_sec = f"{spec.slug}_Deck_Slab"
    if bt in ("splate", "sbox"):
        h, b1, tf1, tw, b2, tf2 = spec.D_girder_m * 1000.0, spec.bft_m * 1000.0, spec.tft_m * 1000.0, spec.tw_m * 1000.0, spec.bfb_m * 1000.0, spec.tfb_m * 1000.0
        g_pts = _i_poly(h, b1, tf1, tw, b2, tf2, 0.0)
        pls = [
            f"Top_Flange, line, start-end, {-b1/2:.4f}, {-tf1/2:.4f}, {b1/2:.4f}, {-tf1/2:.4f}, , , 0, 0, {tf1:.2f}, {tf1:.2f}, linear, 1, , ",
            f"Web, line, start-end, 0.0000, {-tf1:.4f}, 0.0000, {-(h-tf2):.4f}, , , 0, 0, {tw:.2f}, {tw:.2f}, linear, 2, , ",
            f"Bot_Flange, line, start-end, {-b2/2:.4f}, {-(h-tf2/2):.4f}, {b2/2:.4f}, {-(h-tf2/2):.4f}, , , 0, 0, {tf2:.2f}, {tf2:.2f}, linear, 3, , ",
        ]
        primary_girder_sec = f"{spec.slug}_Main_Girder_E350"
        csv_files.append(_write_user_section_csv(text_dir, "02_Main_Steel_Girder.csv", primary_girder_sec, "steel", g_pts, ref_y=0.0, plate_lines=pls))
    elif bt in ("psci", "tbeam", "box"):
        D_mm = spec.D_girder_m * 1000.0
        pts = _psc_i_poly(D_mm / 1000.0, spec.bw_m, 0.0)
        pts_mm = [(x * 1000.0, y * 1000.0) for x, y in pts]
        primary_girder_sec = f"{spec.slug}_Main_Girder_Concrete"
        csv_files.append(_write_user_section_csv(text_dir, "02_Main_Concrete_Girder.csv", primary_girder_sec, "concrete", pts_mm, ref_y=0.0))

    if bt in ("splate", "sbox"):
        xh, xb, xtf, xtw = spec.xg_H_m * 1000.0, spec.xg_B_m * 1000.0, spec.xg_tf_m * 1000.0, spec.xg_tw_m * 1000.0
        xg_pts = _i_poly(xh, xb, xtf, xtw, xb, xtf, 0.0)
        xg_pls = [
            f"XG_Top, line, start-end, {-xb/2:.4f}, {-xtf/2:.4f}, {xb/2:.4f}, {-xtf/2:.4f}, , , 0, 0, {xtf:.2f}, {xtf:.2f}, linear, 1, , ",
            f"XG_Web, line, start-end, 0.0000, {-xtf:.4f}, 0.0000, {-(xh-xtf):.4f}, , , 0, 0, {xtw:.2f}, {xtw:.2f}, linear, 2, , ",
            f"XG_Bot, line, start-end, {-xb/2:.4f}, {-(xh-xtf/2):.4f}, {xb/2:.4f}, {-(xh-xtf/2):.4f}, , , 0, 0, {xtf:.2f}, {xtf:.2f}, linear, 3, , ",
        ]
        csv_files.append(_write_user_section_csv(text_dir, "03_End_Cross_Girder.csv", f"{spec.slug}_End_Cross_Girder", "steel", xg_pts, ref_y=0.0, plate_lines=xg_pls))
    elif bt in ("psci", "tbeam"):
        dh_mm = max(700.0, spec.D_girder_m * 720.0)
        diaph_pts = [(-150.0, 0.0), (150.0, 0.0), (150.0, -dh_mm), (-150.0, -dh_mm)]
        csv_files.append(_write_user_section_csv(text_dir, "03_End_Cross_Girder.csv", f"{spec.slug}_End_Diaphragm", "concrete", diaph_pts, ref_y=0.0))

    if bt != "boxb":
        ped_pts = [(-450.0, -450.0), (450.0, -450.0), (450.0, 450.0), (-450.0, 450.0)]
        csv_files.append(_write_user_section_csv(text_dir, "04_Abutment_Pedestal.csv", f"{spec.slug}_Pedestal_900", "concrete", ped_pts, ref_y=0.0))

    # 3. Official UTF-8 CIM Curve Library CSV (Article 36400571621017)
    curve_dir = pack_dir / "cim_curve_library"
    curve_dir.mkdir(parents=True, exist_ok=True)
    curve_csv = curve_dir / f"{spec.slug}_Main_Curve.csv"
    curve_lines = [
        "*SETTING_USER_SECTION",
        ";NAME, UNIT LENGTH, DIRECTION, ALIGN TYPE",
        f"{spec.slug}_Curve, {spec.L_eff_m:.4f}, x+, auto",
        "",
        "*CONSTRAINT_PLANE",
        ";NAME, LOCATION, MEASURE, ALIGN ORIGIN, RATIO, SKEW, REFERENCE POINT, ROTATION ANGLE",
        "A1, 0.0000, by distance, start, , 0, , ",
        f"Midspan, {spec.L_eff_m / 2.0:.4f}, by distance, start, , 0, , ",
        f"A2, {spec.L_eff_m:.4f}, by distance, start, , 0, , ",
        "",
        "*MAIN_CONSTRAINT_PATH",
        ";NAME, PLANE(START), PLANE(END), VARIABLE PATH, OFFSET-Y(START), OFFSET-Z(START), OFFSET-Y(END), OFFSET-Z(END), VARIATION TYPE(Y-AXIS), ORDER(Y-AXIS), RADIUS(Y-AXIS), CONVEXITY(Y-AXIS), VARIATION TYPE(Z-AXIS), ORDER(Z-AXIS), RADIUS(Z-AXIS), CONVEXITY(Z-AXIS), REFERENCE POINT, CALCULATION POINT",
        "Main_Path, default(start), default(end), 0, 0.0000, 0.0000, , , , , , , , , , , 0.0000, 0.0000",
        "",
        "*PATH_LINKED_ENTITY",
        ";NAME, PATH, TAPERED SECTION, SECTION(START), X(START), Y(START), Z(START), VXX(START), VXY(START), VXZ(START), VYX(START), VYY(START), VYZ(START), SECTION(END), X(END), Y(END), Z(END), VXX(END), VXY(END), VXZ(END), VYX(END), VYY(END), VYZ(END), PARAMETER(START), PARAMETER(END)",
        f"Main_Girder_Entity, default, 0, {primary_girder_sec}, , 0.0000, 0.0000, , 1.0000, 0.0000, , 0.0000, 1.0000, , , , , , , , , , , , ",
    ]
    curve_csv.write_text("\n".join(curve_lines) + "\n", encoding="utf-8")

    # 4. Official UTF-8 CIM Assembly Unit CSV (Article 36400543340057)
    asm_dir = pack_dir / "cim_assembly"
    asm_dir.mkdir(parents=True, exist_ok=True)
    asm_path = asm_dir / f"{spec.slug}_Assembly_Unit.csv"
    n_g = max(1, spec.nG) if bt in ("splate", "sbox", "psci", "tbeam") else 1
    sp_g = spec.girder_spacing_m if n_g > 1 else 0.0
    girder_ys = [round(-(n_g - 1) * sp_g / 2.0 + gi * sp_g, 4) for gi in range(n_g)]
    asm_lines = [
        "*SETTING",
        ";NAME, UNIT LENGTH, DIRECTION, ALIGN TYPE",
        f"{spec.slug}_Assembly, {spec.L_eff_m:.4f}, , auto",
        "",
        "*CONSTRAINT_PLANE",
        ";NAME, LOCATION, MEASURE, ALIGN ORIGIN, RATIO, SKEW, REFERENCE POINT, ROTATION ANGLE",
        "A1_Support, 0.0000, by distance, start, , 0, , ",
        f"Midspan_Diaph, {spec.L_eff_m / 2.0:.4f}, by distance, start, , 0, , ",
        f"A2_Support, {spec.L_eff_m:.4f}, by distance, start, , 0, , ",
        "",
        "*MAIN_CONSTRAINT_PATH",
        ";NAME, PLANE(START), PLANE(END), VARIABLE PATH, OFFSET-Y(START), OFFSET-Z(START), OFFSET-Y(END), OFFSET-Z(END), VARIATION TYPE(Y-AXIS), ORDER(Y-AXIS), RADIUS(Y-AXIS), CONVEXITY(Y-AXIS), VARIATION TYPE(Z-AXIS), ORDER(Z-AXIS), RADIUS(Z-AXIS), CONVEXITY(Z-AXIS), REFERENCE POINT, CALCULATION POINT",
    ]
    for gi, yc in enumerate(girder_ys, start=1):
        asm_lines.append(f"Girder_Path_{gi}, default(start), default(end), 0, {yc:.4f}, 0.0000, , , , , , , , , , , 0.0000, 0.0000")
    asm_path.write_text("\n".join(asm_lines) + "\n", encoding="utf-8")

    # 5. 1:1 true-mm DXF User Sections (for CAD INFRA-DESIGN CIMUSERSECTION)
    dxf_dir = pack_dir / "user_sections_dxf"
    dxf_dir.mkdir(parents=True, exist_ok=True)
    dxf_files: list[Path] = []
    doc_d = ezdxf.new("R2010")
    doc_d.header["$INSUNITS"] = 4
    doc_d.layers.add("DECK_CONCRETE", color=2)
    doc_d.modelspace().add_lwpolyline(deck_pts_mm, close=True, dxfattribs={"layer": "DECK_CONCRETE"})
    p_dxf1 = dxf_dir / "SEC_01_Deck_Slab_Camber.dxf"
    doc_d.saveas(p_dxf1)
    dxf_files.append(p_dxf1)

    if bt in ("splate", "sbox", "psci", "tbeam"):
        doc_g = ezdxf.new("R2010")
        doc_g.header["$INSUNITS"] = 4
        doc_g.layers.add("GIRDER_SECTION", color=4)
        g_dxf_pts = (
            _i_poly(spec.D_girder_m * 1000.0, spec.bft_m * 1000.0, spec.tft_m * 1000.0, spec.tw_m * 1000.0, spec.bfb_m * 1000.0, spec.tfb_m * 1000.0, 0.0)
            if bt in ("splate", "sbox")
            else [(x * 1000.0, y * 1000.0) for x, y in _psc_i_poly(spec.D_girder_m, spec.bw_m, 0.0)]
        )
        doc_g.modelspace().add_lwpolyline(g_dxf_pts, close=True, dxfattribs={"layer": "GIRDER_SECTION"})
        p_dxf2 = dxf_dir / "SEC_02_Main_Girder.dxf"
        doc_g.saveas(p_dxf2)
        dxf_files.append(p_dxf2)

    # 6. Official UTF-8 CIM Layout CSV (Article 36400587903129) & LandXML 1.2
    align_dir = pack_dir / "alignment"
    align_dir.mkdir(parents=True, exist_ok=True)
    layout_csv = align_dir / f"{spec.slug}_CIM_Layout.csv"
    sk_str = f"{spec.skew_deg:.4f}"
    seg_rows = [f"A1, , {sk_str}, on"]
    cum_x = 0.0
    for idx_s, sl in enumerate(spec.span_lengths_m, start=1):
        seg_rows.append(f"Span{idx_s}_Mid, {cum_x + sl / 2.0:.4f}, {sk_str}, on")
        cum_x += sl
        if idx_s < len(spec.span_lengths_m):
            seg_rows.append(f"P{idx_s}, {cum_x:.4f}, {sk_str}, on")
    seg_rows.append(f"A2, , {sk_str}, on")
    sup_lvls = list(getattr(spec, "support_levels", []) or [])
    z_a1 = float(sup_lvls[0].get("frl_m", 0.0)) - float(sup_lvls[0].get("frl_m", 0.0)) if sup_lvls else 0.0
    z_a2 = (float(sup_lvls[-1].get("frl_m", 0.0)) - float(sup_lvls[0].get("frl_m", 0.0))) if len(sup_lvls) >= 2 else 0.0
    se_val = -abs(float(getattr(spec, "superelev_pct", 2.5) or 2.5)) / 100.0
    cr_val = float(getattr(spec, "curve_radius_m", 0.0) or 0.0)
    cr_str = f"{cr_val:.4f}" if cr_val > 0 else ""
    h_type = "curve" if cr_val > 0 else "straight"
    layout_csv.write_text(
        "\n".join([
            "*SETTING",
            ";NAME, ORIGIN-X, ORIGIN-Y, INITIAL ANGLE, START STATION, ALIGNMENT, GEOGRAPHIC COORDINATE",
            "Main_Layout, 0.0000, 0.0000, 0.0000, 0.0000, by length, ",
            "",
            "*HORIZONTAL_ALIGNMENT_BY_LENGTH, Main_Layout",
            ";TYPE, LENGTH, R, RS, RE",
            f"{h_type}, {spec.L_eff_m:.4f}, {cr_str}, , ",
            "",
            "*VERTICAL_ALIGNMENT, Main_Layout",
            ";TYPE, STATION, ELEVATION, PARABOLIC LENGTH, RADIUS",
            f"straight, 0.0000, {z_a1:.4f}, , ",
            f"straight, {spec.L_eff_m:.4f}, {z_a2:.4f}, , ",
            "",
            "*SEGMENT, Main_Layout",
            ";NAME, STATION, SKEW, LABEL",
            *seg_rows,
            "",
            "*LEFT_SUPERELEVATION, Main_Layout",
            ";STATION, SUPERELEVATION",
            f"0.0000, {se_val:.4f}",
            f"{spec.L_eff_m:.4f}, {se_val:.4f}",
            "",
            "*RIGHT_SUPERELEVATION, Main_Layout",
            ";STATION, SUPERELEVATION",
            f"0.0000, {se_val:.4f}",
            f"{spec.L_eff_m:.4f}, {se_val:.4f}",
            "",
            "*ASSEMBLY_UNIT",
            ";NAME, LAYOUT, SEGMENT(START), SEGMENT(END), DIRECTION, ALIGN TYPE",
            f"{spec.slug}_Assembly, Main_Layout, A1, A2, from start, tangential",
        ]) + "\n",
        encoding="utf-8",
    )
    lxml = ET.Element("LandXML", {"xmlns": "http://www.landxml.org/schema/LandXML-1.2", "version": "1.2", "date": datetime.now().strftime("%Y-%m-%d")})
    ET.SubElement(lxml, "Units")
    al = ET.SubElement(ET.SubElement(lxml, "Alignments", {"name": "Alignments"}), "Alignment", {"name": spec.slug, "length": f"{spec.L_eff_m:.3f}", "staStart": "0.000"})
    ln = ET.SubElement(ET.SubElement(al, "CoordGeom"), "Line", {"dir": "0.0", "length": f"{spec.L_eff_m:.3f}"})
    ET.SubElement(ln, "Start").text = "0.000 0.000"
    ET.SubElement(ln, "End").text = f"0.000 {spec.L_eff_m:.3f}"
    xml_path = align_dir / f"{spec.slug}_Alignment.xml"
    ET.indent(lxml, space="  ")
    ET.ElementTree(lxml).write(xml_path, encoding="utf-8", xml_declaration=True)

    # 7. Optional Manual CAD INFRA-DESIGN V210 Helper LISP (no desktop auto-click scripts)
    cad_paths = _write_cad_id_helper_files(pack_dir, spec, dxf_files, stage2_summary)

    # 8. Civil NX .mct + Official CIM Compatibility Flag
    mct_direct_cim = bt in ("box", "tbeam", "slab", "boxb", "truss")
    cnx_dir = pack_dir / "civil_nx"
    cnx_dir.mkdir(parents=True, exist_ok=True)
    mct_copy_path = None
    if mct_src and mct_src.exists():
        mct_copy_path = cnx_dir / mct_src.name
        shutil.copy2(mct_src, mct_copy_path)
    compat_txt = cnx_dir / "CIM_COMPATIBILITY.txt"
    compat_txt.write_text(
        (
            f"Bridge Type: {bt.upper()}\n"
            f"Direct File > Import > MIDAS CIVIL (.mct) in CIM V210: {'SUPPORTED' if mct_direct_cim else 'NOT COMPATIBLE (MIDAS Article 36382149070233)'}\n"
            "Manual Native MIDAS CIM V210 + CAD INFRA-DESIGN V210 Workflow:\n"
            "  Step 1: Open MIDAS CIM V210 -> Ctrl+N (New Project) so Base/Model/Application tabs appear.\n"
            "  Step 2: Top-Left Blue CIM Icon (NOT Base > File Reference File) -> Import -> IFC -> select *_3D.ifc -> Ctrl+S.\n"
            "  Step 3 (Optional CSVs): Base > Property > User Section > Text File (cim_text_sections/*.csv), Curve, Assembly, Layout.\n"
            "  Step 4: Application > Drawing > Drawing View > By Plane -> Application > CAD ID > Run.\n"
            "  Step 5: In CAD ID, load views, run VD / Sheet Setting (SS) / File > Export > Export sheet as DWG file.\n"
        ),
        encoding="utf-8",
    )

    # 9. 5-Sheet Excel Params & Stage-1 vs Stage-2 BOQ Workbook
    xlsx_path = pack_dir / f"{spec.slug}_CIM_Params_BOQ.xlsx"
    wb = openpyxl.Workbook()
    fill = PatternFill("solid", fgColor="1E3A5F")
    f_hdr = Font(bold=True, color="FFFFFF", size=11)

    def fill_ws(ws, hdrs: list[str], rows: list[list[Any]]) -> None:
        ws.append(hdrs)
        for ci in range(1, len(hdrs) + 1):
            c = ws.cell(row=1, column=ci)
            c.fill = fill
            c.font = f_hdr
            c.alignment = Alignment(horizontal="center", vertical="center")
        for r in rows:
            ws.append(r)
        for ci in range(1, len(hdrs) + 1):
            ml = max((len(str(ws.cell(row=ri, column=ci).value or "")) for ri in range(1, ws.max_row + 1)), default=12)
            ws.column_dimensions[get_column_letter(ci)].width = min(max(ml + 4, 14), 54)

    ws1 = wb.active
    ws1.title = "Civil_NX_Verified_Summary"
    chk_rows = [[c["group"], c["label"], c["demand"], c["limit"], c["dc"], c["status"]] for c in stage2_summary.get("checks", [])]
    fill_ws(ws1, ["Group", "IRC Check", "Demand", "Code Limit", "D/C Ratio", "Status"], chk_rows)

    ws2 = wb.create_sheet("Superstructure_Schedule")
    fill_ws(ws2, ["Parameter", "Value"], [
        ["Bridge Type", spec.bridge_type.upper()],
        ["Spans x Total Effective Span (m)", f"{spec.spans} | {spec.L_eff_m:.2f} m"],
        ["Skew Angle / Curve Radius", f"{getattr(spec, 'skew_deg', 0.0):.1f} deg / {'Straight' if getattr(spec, 'curve_radius_m', 0.0) <= 0 else str(spec.curve_radius_m) + ' m'}"],
        ["IRC Live Load / Thermal", f"{getattr(spec, 'live_load_class', 'std')} / ±{getattr(spec, 'thermal_delta_t_c', 20.0):.0f} C"],
        ["Deck / Carriageway Width (m)", f"{spec.deck_width_m:.2f} / {spec.cw_width_m:.2f}"],
        ["Overall Superstructure Depth (m)", f"{spec.D_total_m:.3f}"],
        ["Girders / Cells / Panels", f"nG={spec.nG} @ {spec.girder_spacing_m:.2f}m | cells={spec.cells}"],
        ["Materials (Girder / Deck / Rebar / Steel)", f"M{int(spec.fckG)} / M{int(spec.fckD)} / {getattr(spec, 'rebar_grade', 'Fe500D')} / {getattr(spec, 'steel_grade', 'E350')}"],
        ["Exposure / Seismic Zone / Soil / Wind", f"{getattr(spec, 'exposure', 'moderate')} / Zone {spec.zone} / {spec.soil_key} / {getattr(spec, 'wind_vb_mps', 39.0)} m/s"],
    ])

    ws3 = wb.create_sheet("Bearings_Substructure")
    fill_ws(ws3, ["Item", "Details"], [
        ["Bearing Type & Articulation", f"{getattr(spec, 'bearing_type', 'auto').upper()} ({getattr(spec, 'restraint_scheme', 'auto')}) via RIGD+ELNK"],
        ["Abutment Type / Pier & Abut Found", f"{getattr(spec, 'abutment_type', 'wall')} / Pier={getattr(spec, 'found_pier', 'auto')} / Abut={getattr(spec, 'found_abut', 'auto')}"],
        ["Bearing Height / Pedestal Height (m)", f"{spec.brg_h_m:.3f} / {spec.ped_h_m:.3f}"],
        ["Safe Bearing Capacity (kPa)", spec.sbc_kpa],
        ["Max Live Load Deflection (mm)", stage2_summary.get("max_ll_deflection_mm", "n/a")],
        ["Mode 1 Freq / Period", f"{stage2_summary.get('mode1_freq_hz', 'n/a')} Hz / {stage2_summary.get('mode1_period_s', 'n/a')} s"],
    ])

    ws4 = wb.create_sheet("Stage1_vs_Stage2_BOQ")
    fill_ws(
        ws4,
        ["BOQ Item", "Unit", "Stage-1 Concept", "Stage-2 Civil NX Verified", "Delta"],
        [[r["item"], r["unit"], r["stage1_qty"], r["stage2_qty"], r["delta"]] for r in boq_rows],
    )

    ws5 = wb.create_sheet("CIM_V210_Manual_Guide")
    fill_ws(ws5, ["Step", "Manual Action in MIDAS CIM V210 / CAD INFRA-DESIGN", "Target File / Command"], [
        [1, "Open MIDAS CIM V210 and create a New Project (Ctrl+N)", "Base / Model / Application tabs active"],
        [2, "Click Top-Left Blue CIM Icon (NOT Base > File) -> Import -> IFC -> Save .cimz (Ctrl+S)", ifc_path.name],
        [3, "Optional Parametric CSVs: Base -> Property -> User Section / Curve / Assembly / Layout -> Text File", "cim_text_sections/*.csv"],
        [4, "Slice Views: Application -> Drawing -> Drawing View -> By Plane -> Application -> CAD ID -> Run", "01_GAD_Plan, 02_Longitudinal_Elevation, 03_Midspan_Cross_Section"],
        [5, "In CAD ID CIM View Mode: double-click views in Work Tree, run View Auto Dimension (VD) + Align", "Optional APPLOAD: CAD_ID_Bridge_Helper.lsp"],
        [6, "Switch to CAD View Mode: Sheet Setting (SS) or drag titleblock + type 'sheet', arrange views", "Scale 1:100 GAD / 1:25–1:50 Sections"],
        [7, "Save .mdwg (Ctrl+S) -> File -> Export -> Export sheet as DWG file + Ctrl+P PDF", "EXPORTSHEETS / UPDATEVIEW sync"],
    ])
    wb.save(xlsx_path)

    return {
        "pack_dir": str(pack_dir),
        "ifc_path": str(ifc_path),
        "ifc_info": ifc_info,
        "text_csvs": [str(p) for p in csv_files],
        "curve_csv": str(curve_csv),
        "assembly_csv": str(asm_path),
        "dxf_sections": [str(p) for p in dxf_files],
        "layout_csv": str(layout_csv),
        "landxml_path": str(xml_path),
        "cad_helper_lsp": str(cad_paths["cad_helper_lsp"]),
        "mct_path": str(mct_copy_path) if mct_copy_path else "",
        "mct_direct_cim_compatible": mct_direct_cim,
        "xlsx_path": str(xlsx_path),
    }


def write_irc_calculation_report(
    run_dir: Path,
    run_result: dict[str, Any],
) -> Path:
    """Write printable HTML Engineering Calculation Dossier (NOT a CAD sheet — Policy G-11)."""
    spec = run_result["final_spec"]
    sm = run_result["final_summary"]
    checks = sm.get("checks", [])
    boq = run_result.get("boq_reconciliation", [])
    iters = run_result.get("iterations", [])
    caps = run_result.get("captures", [])
    cim = run_result.get("cim_pack", {})

    chk_html = "".join(
        f"<tr><td>{html.escape(c['group'])}</td><td>{html.escape(c['label'])}</td><td>{html.escape(str(c['demand']))}</td><td>{html.escape(str(c['limit']))}</td><td>{c['dc']:.3f}</td><td><b>{html.escape(c['status'])}</b></td></tr>"
        for c in checks
    )
    boq_html = "".join(
        f"<tr><td>{html.escape(r['item'])}</td><td>{html.escape(r['unit'])}</td><td>{r['stage1_qty']}</td><td>{r['stage2_qty']}</td><td>{r['delta']}</td></tr>"
        for r in boq
    )
    it_html = "".join(
        f"<tr><td>{it['iteration']}</td><td>{it['worst_dc']:.3f}</td><td>{it['all_pass']}</td><td>{html.escape(it['action_taken'])}</td></tr>"
        for it in iters
    )
    img_html = "".join(
        f"<figure style='flex:1;min-width:280px;margin:0'><img src='{html.escape(Path(c['path']).name)}' style='width:100%;border:1px solid #ccc;border-radius:6px'><figcaption style='font-size:12px;color:#444'>{html.escape(c.get('label',''))}</figcaption></figure>"
        for c in caps if c.get("ok") and c.get("path")
    )

    doc = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>IRC Verification Report — {html.escape(spec['project_name'])}</title>
<style>
body{{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;max-width:1100px;margin:24px auto;padding:0 18px;color:#111;line-height:1.45}}
h1,h2{{margin:18px 0 8px;color:#0a5c3d}} table{{width:100%;border-collapse:collapse;margin:8px 0 18px;font-size:13.5px}}
th,td{{border:1px solid #d0d7de;padding:6px 9px;text-align:left}} th{{background:#f0f6f3}}
.note{{background:#f5f8f6;border-left:4px solid #0a6b48;padding:10px 14px;margin:12px 0;font-size:13.5px}}
.imgs{{display:flex;flex-wrap:wrap;gap:12px;margin:12px 0}}
@media print{{button{{display:none}}}}
</style></head><body>
<h1>MIDAS Civil NX Stage-2 IRC Verification Dossier</h1>
<p><b>Consultant:</b> Design Line Consultancy Services Pvt Ltd &middot; Plot No. 21, Advocate Colony, Kaimri Road, Hisar &middot; <b>Project:</b> {html.escape(spec['project_name'])} &middot; <b>Status:</b> {'ALL PASS' if sm.get('all_pass') else 'REVIEW REQUIRED'}</p>
<div class="note"><b>Policy G-11 Drawing Note:</b> This document is an analytical IRC calculation &amp; verification report. All official 3D BrIM models and 2D production/fabrication drawings are generated natively inside <b>MIDAS CIM V210 + CAD INFRA-DESIGN V210</b> using the generated pack in <code>{html.escape(cim.get('pack_dir','cim_v210_pack'))}</code>.</div>
<h2>1. Live Civil NX Finite Element Captures</h2>
<div class="imgs">{img_html}</div>
<h2>2. Closed-Loop Optimization Iterations</h2>
<table><tr><th>Iter</th><th>Worst D/C</th><th>All Pass</th><th>Action / Sizing Update</th></tr>{it_html}</table>
<h2>3. Quantitative IRC Compliance Scorecard</h2>
<table><tr><th>Group</th><th>Check</th><th>Demand</th><th>Code Limit</th><th>D/C</th><th>Status</th></tr>{chk_html}</table>
<h2>4. Stage-1 Concept vs Stage-2 Civil NX Verified Quantities</h2>
<table><tr><th>Item</th><th>Unit</th><th>Stage-1 Concept</th><th>Stage-2 Verified</th><th>Delta</th></tr>{boq_html}</table>
<h2>5. Senior Engineering Review Notes</h2>
<div class="note">{html.escape(run_result.get('ai_commentary',''))}</div>
</body></html>"""
    rep_path = run_dir / "IRC_Verification_Report.html"
    rep_path.write_text(doc, encoding="utf-8")
    return rep_path
