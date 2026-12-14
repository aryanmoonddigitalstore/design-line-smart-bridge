# Master Engineering & Implementation Plan — v6.93.0 (K-258)

*(Permanent project copy synced with Antigravity planning artifact — created 2026-12-14 prior to any v6.93.0 code edits.)*

## 1. GitHub CAD Repository Research Summary
Studied live source architectures of:
- `CRAJKUMARSINGH/BridgeCAD-Enterprise-Suite` (MIT): 7-sheet IRC/MoRTH GAD architecture, `contract.py`, `layout_audit.py`, deterministic sheet verification.
- `XiaoGuai23/cad-operations-skill` (MIT, 42★): Single `sheet_manifest` driving index/album/BOQ, shared `support_layout` dimension chain across views, re-open DXF verification.
- `konohatrong/structural-drafter`: Single canonical `pens.py` ACI-to-lineweight table (`ACI 7` auto-inverting text, `ACI 1` main bars, `ACI 30/4` stirrups, `ACI 2/3` dims/leaders, `$LWDISPLAY=0`).
- `jmurgass99/rebardxf` (MIT) & `AxelTAG/etacad`: Modular `Bar`/`Stirrup`/`SpacedBars` with explicit distribution range lines, arrows, and representative dots.
- `dongsheng123132/rebar-table-audit`: Deterministic DXF rebar schedule arithmetic verifier (`count × cut_len × unit_wt == row_wt`, `sum == total`).
- `amrit3701/FreeCAD-Reinforcement` (72★) & `osdag-admin/OsdagBridge`: Shared core component model driving 3D + 2D + BBS + cut lists.

## 2. Verified Root Causes & Architectural Plan
1. **Mixed Multi-Span 3-Span Bridge GAD & Component Architecture:**
   - Root cause: `res.S` collapses to deepest mid-span while `P.type` stays base type; GAD SH-01/SH-02, 3D→2D (`x_mid` Span 1 only), `_computeLive3DSignature` (missing `spans[1..]`), and Master ZIPs only handle 1 superstructure type.
   - Fix: Create `app/bridge_drawing_manifest.py` (`resolve_unique_span_types`) driving SH-01 multi-span Elev/Plan/Insets, SH-02 multi-section (`SECTION 1-1`, `SECTION 1A-1A`, `SECTION 2-2`, `DETAIL-'A'`, `DETAIL-'B'`), 3D→2D per-span-group slices, and Mixed Master ZIP; eliminate silent PSC fallback for `box`/`sbox`/`slab`/`boxb`/`truss`/`arch`/`cs`/`extra`/`susp` and unify `well`/`cfort`/`spill`/`splayed` abutment routing.
2. **Global DXF Quality (`app/cad_style_ssot.py`):**
   - Zero black unreadable labels: remove all dark TrueColor `layer.rgb` overrides (`cad_2d_settings.py:276-285`, `formal_cad.py:153-155`, `custom_sheet_composer.py:65-82`) and dark `ACI 5`/`ACI 8` text; enforce pure `ACI 7` (auto-flipping) for text/borders/titleblocks.
   - Zero oversized bar lines/dots: `$LWDISPLAY = 0` universally (`cad_native_primitives.py:67`), eliminate `const_width = 0.5..2.4 mm` rebar bypasses, fix `rebar_2d_gfc_dxf.py:2146` `1.9×` radius bug, clamp `cad_dot` radii to `0.35–0.45 mm`.
   - Universal IS:2502/SP:34 Bar Array Path (`draw_bar_range` with ticks, arrows, solid dot `●` / crossing `○`) wired across `SH03–SH15`, `pile_abutment` Sh-02, `pile_pier` Sh-02, `psc_*`, `composite_*`, `tbeam_*`, `rebar_2d_gfc_dxf`, and `rebar_section_slicer_dxf`.
3. **Exact Pile Cap Dimensions (`3.6 m` c/c for Ø1.2 m & `150 mm` outer edge):**
   - Exact `edge_mm = D/2 + 150 mm` (remove `0.625*D` floor in `component_shape_settings.py:346` + 5 copies); fix `5400→5100` (`pcD=1800`) defaults; fix Rebar Studio concrete piles (`1.25D→1.5D` & `150→75 mm` embedment); fix `rebar_section_slicer_dxf.py:1606-1614` & `segment_ast_checker.py:1937` (`0.75*D` bug); fix `pileUnit` `+1.0→+0.30`; unify `Dp=1.2m` fallback & pass full `pileCentersMm`/`nPiles` everywhere.
4. **Unified Bar Naming, Shape Binding & Single-Source Steel Sync (Piles, Pile Cap, Piers, Pier Head):**
   - Unified global marks: `PP1/PP2` (Piles), `F1..F7` (Pile Cap), `P1..P7` (Pier Shaft), `PC1..PC9` (Pier Head).
   - Fix `bridge_3d_viewer.js:2342,2419` & `rebar_studio_panel.js:910-931,2045,2174` (cutwater + flat/curved/stepped concrete + multi-pile grids + `capEmbedMm` + `PP2` embedment).
   - Fix `parametric_gfc_context.py:2388` (`n_piers * pier_col_count`, `max_rows=14`), add `PC2` to `pile_pier_parametric.py`, add `PP1/PP2/F6` to `pile_abutment_parametric.py:_pcap_alias`, fix `stage1_upgrade.js:2618` `f.rebarKgCap` & sync Stage-1 BOQ to live 3D BBS weights.
5. **Single Default Active Template per Component + Custom Save:**
   - Keep all 56 catalog definitions intact for backward compatibility; tag `uiVisibility: "primary_default"`; add shared shape-aware `resolveActiveDefaultTemplate()` (incl. `PC-05` stepped cap); show 1 Active Default + User Saved Custom Templates (`💾 Save as Custom Template`) in Studio UI.
6. **Per-Component Individual Extra FOS (Check Panel Only — Excluded from Reports/BOQ):**
   - Store in dedicated `window.DL_CHECK_EXTRA_FOS` (outside `P` — never sent to Report/BOQ/GAD/Handover!).
   - Split `{st}:concrete:pier_cap` (`capD`, `fckS`) from `:concrete:pier` (`pier_stem`).
   - Scale demand targets by `fos_conc` (`midas_ast_source.py`) and `fos_steel` BEFORE subtracting `peer_prov` (`bar_steel_decision_engine.py`).
   - Compact `🛡 Extra FOS` collapsible drawer inside `dual_check_panel.js` (`1.00–2.00`, step `0.05`, Reset All, inline `×1.20` badge).

## 3. Phased Rollout Gates
- Phase 1: Core DXF Style SSOT + Pile Cap `3.6m/150mm` SSOT + `bridge_drawing_manifest.py`
- Phase 2: Mixed-Span GAD + Global DXF Contrast/Lineweight/Bar-Array-Path + Permutation Routing
- Phase 3: Single Default Active Template + Unified Marks + Shape Binding + Steel Sync
- Phase 4: Per-Component Individual Extra FOS (Check Panel Only) + Full Pytest/Vision/Playwright E2E + Cloud Deploy (`v6.93.0`)


---

## 9. Extra Phase 5 (`K-259`) — AI-Explanatory Self-Describing DXF Output Architecture

**Goal:** Make EVERY generated `.dxf` output file so clear, structured, and self-explanatory that **any external AI (Claude, Gemini, ChatGPT, Codex) or our own in-app Export AI** can deterministically inspect, understand, and surgically edit the `.dxf` file without guessing handles, scales, or layers.

### 9.1 Dual-Layer Self-Explanatory Design (`app/dxf_ai_explainer.py`)
1. **Embedded Inside Every `.dxf` (100% Native AutoCAD Compatible, Zero Visual Clutter):**
   - **Self-Documenting Layer Table (`layer.description`):** Every layer in `doc.layers` carries a clear semantic description (`role`, `ACI color`, `plot pen mm`, `const_width=0 rule`, `editing rules`).
   - **AutoCAD Header `$CUSTOMPROPERTY` Metadata:** `DL_APP`, `DL_VERSION`, `DL_SHEET_ID`, `DL_GENERATOR_MODULE`, `DL_BRIDGE_SUMMARY`, `DL_UNITS=mm`, `DL_PAPER_SIZE=A1(841x594)`, `DL_TITLEBLOCK_BBOX`, `DL_AI_GUIDE_SIDECAR`.
   - **Entity-Level AutoCAD XDATA (`APPID="DL_AI_MAP"`):** Non-visual semantic tags attached to entities (`view_id`, `semantic_group`, `bar_mark`, `editable_field`) computed automatically by spatial clustering + layer/text/bubble/table/titleblock parsing right before saving!
2. **Automatic Companion Sidecar Files (`<sheet>.ai_guide.json` + `<sheet>.ai_edit_readme.md`):**
   - Bundled automatically alongside every `.dxf` inside **ALL Export ZIPs** (Standard GAD ZIP, Master Bridge ZIP, Component Native ZIP, Formal GFC Pack ZIP) AND available via direct API download (`/api/export/dxf-ai-guide`) + readable by Export AI!
   - Exact schema of `<sheet>.ai_guide.json`:
     - `meta`: `dxf_filename`, `sha256`, `sheet_id`, `generator`, `app_version`, `bridge_summary`, `units`, `paper_bbox`, `titleblock_forbidden_bbox`
     - `parametric_inputs`: exact `P`, `component_shapes`, `rebar_cfgs`, `span_groups` snapshot used to build this DXF (so AI can either regenerate OR edit in-place!)
     - `layers`: every layer with ACI color, plot lineweight, entity count, and editing rules
     - `views[]`: every view detected/registered on the sheet (`view_id`, `title`, `scale_label`, `scale_factor`, `paper_bbox`, `entity_count`, `handles_by_layer`)
     - `bar_marks[]`: every bar mark (`PP1`, `F1`, `P1`, `PC1`, `W1`, ...) with exact `bubble_handles`, `schedule_row_handles`, `callout_text_handles`, `dia_mm`, `spacing_or_count`, `cut_len_mm`, `weight_kg`, and deterministic BBS formula
     - `titleblock_fields`: exact `TEXT`/`MTEXT` handles for `PROJECT`, `DRAWING_TITLE`, `DRG_NO`, `SCALE`, `CLIENT`, `CONSULTANT`, `DATE`, `REV`
     - `dimensions_and_notes`: categorized handles for all dimensions, RL elevation markers, and general notes
     - `ai_edit_guardrails` & `ezdxf_recipes`: strict CAD rules (`pure ACI 7 only`, `$LWDISPLAY=0`, `const_width=0 on REBAR_*`, `stay outside titleblock_forbidden_bbox`, `keep BBS sum synced`) + copy-paste `ezdxf` edit functions (`edit_titleblock_field`, `update_bar_mark_spec`, `shift_view_entities`, `edit_dimension_text`, `verify_after_edit`).
   - `<sheet>.ai_edit_readme.md`: concise human + AI quick-reference card summarizing the sheet's views, bar marks, scales, and exact handles so dropping the `.dxf` + `.ai_guide.json` + `.ai_edit_readme.md` into ANY AI chat enables instant, zero-hallucination DXF modification!
