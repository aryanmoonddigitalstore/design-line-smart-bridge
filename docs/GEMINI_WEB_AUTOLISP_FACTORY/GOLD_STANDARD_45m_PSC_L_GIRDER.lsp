;; ============================================================================
;; DESIGN LINE CONSULTANCY SERVICES — PARAMETRIC HYBRID DL-SD AUTOLISP (.LSP)
;; FORMAT  : DL-SD-LSP-1.0 (Bidirectional Custom Template Input + GFC SD Output)
;; DRAWING : REINFORCEMENT DETAILS OF 44.500m PSC L-GIRDER (GIRDER 44.500M | 3 GIRDERS)
;; SHEET   : A1 LANDSCAPE (841 x 594 mm) — 21 SEMANTIC ACI-COLORED LAYERS
;;           * Longitudinal Views (Elevation, Web Plan, Flange Plan) : 1:85
;;           * Cross Sections (Section A-A, B-B, C-C, D-D)           : 1:28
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
    ("NAME" . "Consultant 3-Zone Precast PSC L-Girder (6×19T15.2 Splayed PT + 4L→2L a1..a3 + d/e/j/m1)")
    ("CODE_REF" . "IRC:112 Cl. 10.3/13.5 & Verified Consultant GFC Standard (Default)")
    ("CONCRETE_GRADE" . "M50")
    ("STEEL_GRADE" . "Fe500D")
    ("COVER_MM" . 40)
    ("PATTERN" . "uniform_straight")
    ("STIRRUP_ZONE" . "zoned_3")))

(setq *DL_PARAMS*
  '(("SPAN_MM" . 44500)
    ("DECK_W_MM" . 8400)
    ("GIRDER_D_MM" . 3020)
    ("WEB_B_MM" . 300)
    ("BULB_W_MM" . 900)
    ("TOP_FLANGE_W_MM" . 1000)
    ("SLAB_T_MM" . 220)
    ("END_BLOCK_L_MM" . 2300)
    ("TAPER_L_MM" . 2000)
    ("TRANS_L_MM" . 1000)
    ("LAP_MM" . 560)
    ("N_GIRDERS" . 3)))

(setq *DL_BARS*
  (list
  '(("MARK" . "PT1") ("ROLE" . "pt_tendon") ("DIA" . 16) ("ALT_DIA" . 0) ("MODE" . "count") ("QTY" . 6) ("END_PITCH" . 6) ("MID_PITCH" . 6) ("LEGS" . 2) ("STRANDS" . 19) ("SHAPE" . "PT (Parabolic)") ("COLOR" . "#d946ef") ("DESC" . "Splayed Parabolic PT Cables (6×19T15.2 LRPC, ±200mm Bulb Splay)"))
  '(("MARK" . "a1") ("ROLE" . "tie") ("DIA" . 12) ("ALT_DIA" . 0) ("MODE" . "spacing") ("QTY" . 100) ("END_PITCH" . 100) ("MID_PITCH" . 150) ("LEGS" . 4) ("STRANDS" . 0) ("SHAPE" . "51 (135° Tie)") ("COLOR" . "#ec4899") ("DESC" . "Web 3-Zone Stirrups: 4L Varying (a3 @100) → 2L (a2 @100 / a1 @150)"))
  '(("MARK" . "d1") ("ROLE" . "tf_hairpin") ("DIA" . 10) ("ALT_DIA" . 0) ("MODE" . "spacing") ("QTY" . 100) ("END_PITCH" . 100) ("MID_PITCH" . 200) ("LEGS" . 2) ("STRANDS" . 0) ("SHAPE" . "21 (U-Bar)") ("COLOR" . "#8b5cf6") ("DESC" . "Top-Flange Transverse Hairpins (d3 @100 / d2 @150 / d1 @200)"))
  '(("MARK" . "e1") ("ROLE" . "shear_loop") ("DIA" . 12) ("ALT_DIA" . 0) ("MODE" . "spacing") ("QTY" . 100) ("END_PITCH" . 100) ("MID_PITCH" . 200) ("LEGS" . 2) ("STRANDS" . 0) ("SHAPE" . "51 (135° Tie)") ("COLOR" . "#3b82f6") ("DESC" . "Composite Deck Shear-Connector Loops (e3 @100 / e2 @150 / e1 @200)"))
  '(("MARK" . "b1") ("ROLE" . "top_bar") ("DIA" . 12) ("ALT_DIA" . 0) ("MODE" . "count") ("QTY" . 10) ("END_PITCH" . 10) ("MID_PITCH" . 10) ("LEGS" . 2) ("STRANDS" . 0) ("SHAPE" . "00 (Straight)") ("COLOR" . "#06b6d4") ("DESC" . "Top Flange Top Longitudinal Bars (10 Nos)"))
  '(("MARK" . "c1") ("ROLE" . "tf_soffit") ("DIA" . 10) ("ALT_DIA" . 0) ("MODE" . "count") ("QTY" . 10) ("END_PITCH" . 10) ("MID_PITCH" . 10) ("LEGS" . 2) ("STRANDS" . 0) ("SHAPE" . "00 (Straight)") ("COLOR" . "#0ea5e9") ("DESC" . "Top Flange Sloped Underside Bars (2×5 Nos)"))
  '(("MARK" . "g1") ("ROLE" . "main") ("DIA" . 16) ("ALT_DIA" . 0) ("MODE" . "count") ("QTY" . 6) ("END_PITCH" . 6) ("MID_PITCH" . 6) ("LEGS" . 2) ("STRANDS" . 0) ("SHAPE" . "00 (Straight)") ("COLOR" . "#ef4444") ("DESC" . "Bottom Bulb Soffit Main Longitudinal Bars (6 Nos)"))
  '(("MARK" . "k1") ("ROLE" . "bulb_side") ("DIA" . 10) ("ALT_DIA" . 0) ("MODE" . "count") ("QTY" . 12) ("END_PITCH" . 12) ("MID_PITCH" . 12) ("LEGS" . 2) ("STRANDS" . 0) ("SHAPE" . "00 (Straight)") ("COLOR" . "#e11d48") ("DESC" . "Bottom Bulb Side & End-Block Splice Bars (k1+k1a, 2×6 Nos, 600 Lap)"))
  '(("MARK" . "j1") ("ROLE" . "bulb_link") ("DIA" . 10) ("ALT_DIA" . 0) ("MODE" . "spacing") ("QTY" . 100) ("END_PITCH" . 100) ("MID_PITCH" . 200) ("LEGS" . 2) ("STRANDS" . 0) ("SHAPE" . "51 (135° Tie)") ("COLOR" . "#f97316") ("DESC" . "Bottom Bulb Splayed Confinement Links (j3 @100 / j2 @150 / j1 @200)"))
  '(("MARK" . "h1") ("ROLE" . "eb_outer_skin") ("DIA" . 12) ("ALT_DIA" . 0) ("MODE" . "count") ("QTY" . 24) ("END_PITCH" . 24) ("MID_PITCH" . 24) ("LEGS" . 2) ("STRANDS" . 0) ("SHAPE" . "41 (45° Crank)") ("COLOR" . "#dc2626") ("DESC" . "End-Block & Taper Cranked Outer-Face Bars (2×12 Nos + 600 Ld)"))
  '(("MARK" . "i1") ("ROLE" . "skin") ("DIA" . 10) ("ALT_DIA" . 0) ("MODE" . "count") ("QTY" . 24) ("END_PITCH" . 24) ("MID_PITCH" . 24) ("LEGS" . 2) ("STRANDS" . 0) ("SHAPE" . "00 (Straight)") ("COLOR" . "#f59e0b") ("DESC" . "Web Both-Face Continuous Longitudinal Skin Bars (2×12 Nos)"))
  '(("MARK" . "m1") ("ROLE" . "bearing_mesh") ("DIA" . 8) ("ALT_DIA" . 0) ("MODE" . "spacing") ("QTY" . 75) ("END_PITCH" . 75) ("MID_PITCH" . 75) ("LEGS" . 2) ("STRANDS" . 0) ("SHAPE" . "21 (U-Bar)") ("COLOR" . "#eab308") ("DESC" . "Bearing 2-Layer Serpentine Mesh Type 'm1' (8Ø @ 75 c/c, 675×675)"))
  '(("MARK" . "PB1") ("ROLE" . "haunch") ("DIA" . 20) ("ALT_DIA" . 0) ("MODE" . "spacing") ("QTY" . 60) ("END_PITCH" . 60) ("MID_PITCH" . 60) ("LEGS" . 2) ("STRANDS" . 0) ("SHAPE" . "77 (Helical)") ("COLOR" . "#10b981") ("DESC" . "End-Block T20 Helical Anchorage Bursting Spirals (IRC:SP:105)"))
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

  (setvar "DIMLFAC" 85.0)
  (if (tblsearch "DIMSTYLE" "GFC_DIM_LONG")
    (command "_.DIMSTYLE" "_S" "GFC_DIM_LONG" "_Y")
    (command "_.DIMSTYLE" "_S" "GFC_DIM_LONG")
  )

  (setvar "DIMLFAC" 28.0)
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
;; 3. VIEW 1: ELEVATION SHOWING REINF. DETAILS OF LONGITUDINAL GIRDER (1:85)
;; ----------------------------------------------------------------------------
(defun dl-draw-elevation ()
  (setq x0 73.41
        x1 (+ x0 (/ 2300.0 85.0))
        x2 (+ x1 (/ 2000.0 85.0))
        x3 (+ x2 (/ 1000.0 85.0))
        xs (+ x3 (/ 16950.0 85.0))
        xlap 6.59
        yb 506.81
        ybulb1 509.93
        ybulb2 511.79
        ytf1   534.79
        ytf2   537.87
        ygtop  539.75
        ydslab 542.34)

  (dl-line "CONCRETE" x0 yb xs yb)
  (dl-line "CONCRETE" x0 yb x0 ydslab)
  (dl-poly "CONCRETE" (list (list 70.32 535.78) (list 70.32 ydslab) (list xs ydslab)) nil)
  (dl-line "CONCRETE" 70.32 535.78 x0 535.78)
  (dl-line "CONCRETE" 72.98 541.19 xs 541.19)
  (dl-line "CONCRETE" x0 ygtop xs ygtop)
  (dl-line "CONCRETE" 82.72 ytf2 xs ytf2)
  (dl-line "CONCRETE" 82.72 ytf2 82.72 ybulb2)
  (dl-line "CONCRETE" x1 536.01 x2 ytf1)
  (dl-line "CONCRETE" x2 ytf1 xs ytf1)
  (dl-line "CONCRETE" x1 ybulb1 x1 536.01)
  (dl-line "CONCRETE" x2 ybulb2 x2 ytf1)
  (dl-line "CONCRETE" x1 ybulb1 xs ybulb1)
  (dl-line "CONCRETE" x0 ybulb2 82.72 ybulb2)
  (dl-line "CONCRETE" x2 ybulb2 xs ybulb2)
  (dl-line "CONCRETE" x1 ybulb1 x2 ybulb2)

  ;; End Cross-Girder dowel U-bars & dots
  (dl-rect "REBAR_HIDDEN" 77.39 ybulb2 82.72 ygtop)
  (dl-rect "REBAR_MAIN"   78.06 512.73 82.08 539.14)
  (foreach dy '(513.70 517.05 520.41 523.76 527.12 530.48 533.83 537.19)
    (dl-dot 78.55 dy 0.42)
    (dl-dot 81.60 dy 0.42)
  )
  (dl-text "TEXT_LABELS" 24.5 523.02 2.05 "DOWEL BARS"     0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" 24.5 520.32 2.05 "FOR END CROSS"  0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" 24.5 517.61 2.05 "GIRDER"         0.0 0 0 0.84)
  (dl-line "TEXT_LABELS" 46.5 523.76 61.5 523.76)
  (dl-arrow "TEXT_LABELS" 61.5 523.76 78.0 526.75 1.8 0.60)
  (dl-arrow "TEXT_LABELS" 61.5 523.76 78.0 523.76 1.8 0.60)

  (dl-ltype-line "REBAR_HIDDEN" "DASHED" (- xs 2.0) ybulb1 (- xs 2.0) ygtop)
  (dl-ltype-line "REBAR_HIDDEN" "DASHED" (- xs 1.3) 510.36 (- xs 1.3) ygtop)

  ;; Bearing Mesh 'm1' double layer
  (dl-ltype-line "REBAR_MESH" "DASHED" 76.75 507.50 83.48 507.50)
  (dl-ltype-line "REBAR_MESH" "DASHED" 76.75 509.18 83.48 509.18)
  (dl-rect "TEXT_LABELS" 24.2 504.2 46.2 511.2)
  (dl-text "TEXT_LABELS" 25.2 508.3 2.05 "MESH REINF." 0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" 25.2 505.3 2.05 "TYPE \"m1\"" 0.0 0 0 0.84)
  (dl-line "TEXT_LABELS" 46.2 505.2 61.2 505.2)
  (dl-arrow "TEXT_LABELS" 61.2 505.2 77.2 507.50 1.7 0.55)

  ;; Longitudinal reinforcement lines
  (dl-line "REBAR_MAIN"     74.08 537.12 (- xs 0.08) 537.12)
  (dl-line "REBAR_MAIN"     74.08 535.30 (- xs 0.08) 535.30)
  (dl-line "REBAR_MAIN"     74.08 531.31 (+ x2 xlap) 531.31)
  (dl-line "REBAR_MAIN"     74.08 526.35 (+ x2 xlap) 526.35)
  (dl-line "REBAR_WEB_SKIN" 74.08 522.56 (- xs 0.08) 522.56)
  (dl-line "REBAR_WEB_SKIN" 74.08 515.34 (- xs 0.08) 515.34)
  (dl-line "REBAR_MAIN"     74.08 508.63 (- xs 0.08) 508.63)
  (dl-line "REBAR_MAIN"     74.08 509.36 (+ x2 xlap) 509.36)
  (dl-line "REBAR_MAIN"     (- x2 xlap) 508.06 (- xs 0.08) 508.06)
  (dl-dim-h "GFC_DIM_LONG" (- x2 xlap) x2 yb yb 501.40 "")
  (dl-dim-h "GFC_DIM_LONG" x2 (+ x2 xlap) yb yb 501.40 "")

  ;; Representative vertical stirrups & bulb links in Zone-3 (End-Block/Taper), Zone-2 (Trans), Zone-1 (Mid)
  (setq xa3 (* 0.5 (+ x0 x1))
        xb3 (* 0.5 (+ x1 x2))
        xc2 (* 0.5 (+ x2 x3))
        xd1 (+ x3 (* 0.52 (- xs x3))))
  (dl-line "REBAR_STIRRUP" (- xa3 2.0) 533.83  (- xa3 2.0) 541.44)
  (dl-line "REBAR_STIRRUP" (+ xa3 1.5) 508.63 (+ xa3 1.5) 541.44)
  (dl-line "REBAR_STIRRUP" xb3         508.63 xb3         541.44)
  (dl-line "REBAR_STIRRUP" (- xc2 1.8) 533.83  (- xc2 1.8) 541.44)
  (dl-line "REBAR_STIRRUP" (+ xc2 1.8) 508.63 (+ xc2 1.8) 541.44)
  (dl-line "REBAR_STIRRUP" (- xd1 2.0) 533.83  (- xd1 2.0) 541.44)
  (dl-line "REBAR_STIRRUP" (+ xd1 2.0) 508.63 (+ xd1 2.0) 541.44)

  (dl-line "REBAR_STIRRUP" (+ x1 4.0)   508.06 (+ x1 4.0)   516.12)
  (dl-line "REBAR_STIRRUP" (+ xc2 3.0)  508.06 (+ xc2 3.0)  516.12)
  (dl-line "REBAR_STIRRUP" (+ xd1 16.0) 508.06 (+ xd1 16.0) 516.12)

  ;; Bar-Mark Callouts & Leaders on BAR_LABELS
  (dl-bm  77.11 547.94 3.05 "d3")
  (dl-text "BAR_LABELS" 83.40 547.94 2.3 "+" 0.0 1 2 0.85)
  (dl-bm  89.68 547.94 3.05 "e3")
  (dl-poly "BAR_LABELS" (list (list 92.73 547.94) (list (+ xa3 0.2) 547.94) (list (+ xa3 0.2) 540.17) (list (- xa3 2.0) 540.17)) nil)
  (dl-dot-on "BAR_LABELS" (- xa3 2.0) 538.21 0.35)

  (dl-bm 101.58 547.94 3.05 "h1")
  (dl-poly "BAR_LABELS" (list (list 98.53 547.94) (list (+ xa3 1.5) 547.94) (list (+ xa3 1.5) 515.34)) nil)

  (dl-bm 111.50 547.94 3.05 "a3")
  (dl-poly "BAR_LABELS" (list (list 114.55 547.94) (list (+ xb3 2.0) 547.94) (list (+ xb3 2.0) 532.23) (list xb3 532.23)) nil)
  (dl-dot-on "BAR_LABELS" xb3 532.23 0.35)

  (dl-bm 122.00 547.94 3.05 "d2")
  (dl-text "BAR_LABELS" 128.00 547.94 2.3 "+" 0.0 1 2 0.85)
  (dl-bm 134.00 547.94 3.05 "e2")
  (dl-poly "BAR_LABELS" (list (list 137.05 547.94) (list (- xc2 1.8) 547.94) (list (- xc2 1.8) 540.17)) nil)
  (dl-dot-on "BAR_LABELS" (- xc2 1.8) 538.21 0.35)

  (dl-bm 146.50 547.94 3.05 "a2")
  (dl-poly "BAR_LABELS" (list (list 143.45 547.94) (list (+ xc2 1.8) 547.94) (list (+ xc2 1.8) 532.23)) nil)
  (dl-dot-on "BAR_LABELS" (+ xc2 1.8) 532.23 0.35)

  (dl-bm 157.50 547.94 3.05 "b1")
  (dl-poly "BAR_LABELS" (list (list 154.45 547.94) (list 152.50 547.94) (list 152.50 537.12)) nil)

  (dl-bm 169.00 547.94 3.05 "c1")
  (dl-poly "BAR_LABELS" (list (list 165.95 547.94) (list 164.00 547.94) (list 164.00 535.30)) nil)

  (dl-bm 180.50 547.94 3.05 "i1")
  (dl-poly "BAR_LABELS" (list (list 177.45 547.94) (list 175.00 547.94) (list 175.00 515.34)) nil)

  (dl-bm (- xd1 16.0) 547.94 3.05 "d1")
  (dl-text "BAR_LABELS" (- xd1 10.0) 547.94 2.3 "+" 0.0 1 2 0.85)
  (dl-bm (- xd1 4.0)  547.94 3.05 "e1")
  (dl-poly "BAR_LABELS" (list (list (- xd1 0.95) 547.94) (list (- xd1 2.0) 540.17)) nil)
  (dl-dot-on "BAR_LABELS" (- xd1 2.0) 538.21 0.35)

  (dl-bm (+ xd1 8.5) 547.94 3.05 "a1")
  (dl-poly "BAR_LABELS" (list (list (+ xd1 5.45) 547.94) (list (+ xd1 2.0) 547.94) (list (+ xd1 2.0) 532.23)) nil)
  (dl-dot-on "BAR_LABELS" (+ xd1 2.0) 532.23 0.35)

  ;; DECK SLAB note
  (dl-poly "TEXT_LABELS" (list (list (+ xd1 24.0) 547.94) (list (+ xd1 20.5) 547.94) (list (+ xd1 20.5) 541.71)) nil)
  (dl-text "TEXT_LABELS" (+ xd1 24.8) 546.84 3.0 "DECK SLAB" 0.0 0 0 0.88)

  ;; Mid-bulb j3, j2, j1 callouts
  (dl-bm (+ x1 10.5) 518.91 3.05 "j3")
  (dl-poly "BAR_LABELS" (list (list (+ x1 7.45) 518.91) (list (+ x1 4.0) 514.44)) nil)
  (dl-bm (+ xc2 9.5) 518.79 3.05 "j2")
  (dl-poly "BAR_LABELS" (list (list (+ xc2 6.45) 518.79) (list (+ xc2 3.0) 514.44)) nil)
  (dl-bm (+ xd1 22.5) 518.79 3.05 "j1")
  (dl-poly "BAR_LABELS" (list (list (+ xd1 19.45) 518.79) (list (+ xd1 16.0) 514.44)) nil)

  ;; Bottom row k1a, k1, g1 callouts
  (dl-bm  85.24 500.06 3.35 "k1a")
  (dl-poly "BAR_LABELS" (list '(88.59 500.06) '(90.8 500.06) (list 90.8 509.36)) nil)

  (dl-bm (- x2 14.0) 500.27 3.35 "k1")
  (dl-poly "BAR_LABELS" (list (list (- x2 10.65) 500.27) (list (- x2 3.0) 508.06)) nil)

  (dl-bm (+ x2 14.0) 500.27 3.35 "k1a")
  (dl-poly "BAR_LABELS" (list (list (+ x2 10.65) 500.27) (list (+ x2 3.0) 509.36)) nil)

  (dl-bm (+ xd1 4.0) 501.50 3.05 "g1")
  (dl-poly "BAR_LABELS" (list (list (+ xd1 0.95) 501.50) (list (- xd1 2.0) 501.50) (list (- xd1 2.0) 508.63)) nil)

  ;; Native Associative Horizontal & Vertical Dimensions (100% Parametric with span, girderD & slabT!)
  (dl-dim-v "GFC_DIM_LONG" yb ygtop  x0 x0 67.60 "")
  (dl-dim-v "GFC_DIM_LONG" yb ydslab x0 x0 62.40 "")

  (dl-dim-h "GFC_DIM_LONG" x0 x1 ydslab ygtop  556.74 "")
  (dl-dim-h "GFC_DIM_LONG" x1 x2 ygtop  ygtop  556.74 "")
  (dl-dim-h "GFC_DIM_LONG" x2 x3 ygtop  ygtop  556.74 "")
  (dl-dim-h "GFC_DIM_LONG" x3 xs ygtop  ydslab 556.74 "")

  (dl-dim-h "GFC_DIM_LONG" x0 x1 yb yb 493.80 "")
  (dl-dim-h "GFC_DIM_LONG" x1 x2 yb yb 493.80 "")
  (dl-dim-h "GFC_DIM_LONG" x2 xs yb yb 493.80 "")
  (dl-dim-h "GFC_DIM_LONG" x0 xs 493.80 493.80 489.20 "")

  ;; Section Cut Arrows A-A, B-B, C-C, D-D
  (dl-sec-cut-top xa3 561.14 569.74 "A")
  (dl-sec-cut-top xb3 561.14 569.74 "B")
  (dl-sec-cut-top xc2 561.14 569.74 "C")
  (dl-sec-cut-top (+ x3 (* 0.25 (- xs x3))) 561.14 569.74 "D")

  (dl-sec-cut-bot xa3 487.5 478.5 "A")
  (dl-sec-cut-bot xb3 487.5 478.5 "B")
  (dl-sec-cut-bot xc2 487.5 478.5 "C")
  (dl-sec-cut-bot (+ x3 (* 0.25 (- xs x3))) 487.5 478.5 "D")

  (dl-symmetry-mark xs 488.0 558.74 550.74)

  (dl-title-ul 205.0 469.5 3.6 "ELEVATION SHOWING REINF.DETAILS")
  (dl-title-ul 205.0 463.8 3.6 "OF LONGITUDINAL GIRDER")
  (dl-text "VIEW_TITLES" 205.0 458.8 2.4 "(SCALE 1:85)" 0.0 1 0 0.85)
)

;; ----------------------------------------------------------------------------
;; 4. VIEW 2: HALF PLAN SHOWING WEB REINF. DETAILS (SCALE 1:85)
;; ----------------------------------------------------------------------------
(defun dl-draw-web-plan ()
  (setq x0 73.58
        x1 (+ x0 (/ 2300.0 85.0))
        x2 (+ x1 (/ 2000.0 85.0))
        x3 (+ x2 (/ 600.0 85.0))
        xs (+ x0 (/ 22250.0 85.0))
        yc 418.72
        yb0 (- yc 5.29)
        yt0 (+ yc 5.29)
        yw0 (- yc 1.76)
        yw1 (+ yc 1.76))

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
  (dl-text "VIEW_TITLES" 205.0 381.3 2.4 "(SCALE 1:85)" 0.0 1 0 0.85)
)

;; ----------------------------------------------------------------------------
;; 5. VIEW 3: HALF PLAN SHOWING BOTTOM FLANGE REINF. (SCALE 1:85)
;; ----------------------------------------------------------------------------
(defun dl-draw-flange-plan ()
  (setq x0 73.58
        x1 (+ x0 (/ 2300.0 85.0))
        x2 (+ x1 (/ 2000.0 85.0))
        x3 (+ x2 (/ 1000.0 85.0))
        xs (+ x0 (/ 22250.0 85.0))
        xlap 6.59
        yc 356.24
        yb0 (- yc 5.29)
        yt0 (+ yc 5.29)
        yw0 (- yc 1.76)
        yw1 (+ yc 1.76))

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
  (dl-text "VIEW_TITLES" 205.0 296.0 2.4 "(SCALE 1:85)" 0.0 1 0 0.85)
)

;; ----------------------------------------------------------------------------
;; 6. VIEW 4: DETAIL OF 8 DIA MESH TYPE 'm1' (SCALE 1:10)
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
  (dl-dim-h "GFC_DIM_10" (+ xL (* 2 pitch)) (+ xL (* 3 pitch)) yT yT 250.27 "75 (TYP.)")
  (dl-dim-v "GFC_DIM_10" yB yT xL xL 83.27 "")
  (dl-dim-v "GFC_DIM_10" (+ yB (* 2 pitch)) (+ yB (* 3 pitch)) xL xL 91.19 "75 (TYP.)")

  (dl-title-ul 134.6 155.5 3.8 "DETAIL OF 8 %%c")
  (dl-title-ul 134.6 149.2 3.8 "MESH TYPE 'm1'")
  (dl-text "VIEW_TITLES" 134.6 143.8 2.4 "(SCALE-1:10)" 0.0 1 0 0.85)
  (dl-text "TEXT_LABELS" 134.6 139.8 2.3 "(IN TWO LAYERS ABOVE BEARING)" 0.0 1 0 0.85)
)

;; ----------------------------------------------------------------------------
;; 7. PARAMETRIC CROSS-SECTION GENERATOR AT SCALE 1:28 (SECTIONS A-A..D-D)
;; ----------------------------------------------------------------------------
(defun dl-draw-cross-section (cx yb mode sec-title d-mk e-mk a-mk j-mk)
  (setq hw-tf 17.86
        hw-b  16.07
        hw-w  5.36
        hw
          (cond
            ((= mode "AA") hw-b)
            ((= mode "BB") 10.71)
            (T              hw-w)
          )
        y-tf-top (+ yb 100.00)
        y-tf-lip (- y-tf-top 6.00)
        y-tf-web (- y-tf-lip 3.80)
        y-bulb-lip (+ yb 8.50)
        y-bulb-web (if (= mode "BB") (+ yb 13.00) (+ yb 16.00))
        cov-s 1.43)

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
  (foreach dx '(-16.43 -12.78 -9.13 -5.48 -1.83 1.83 5.48 9.13 12.78 16.43)
    (dl-dot (+ cx dx) (- y-tf-top (+ cov-s 0.45)) 0.42)
  )
  (foreach dx '(-16.43 -13.73 -11.04 -8.34 -5.65 5.65 8.34 11.04 13.73 16.43)
    (dl-dot (+ cx dx) (- y-tf-lip 0.4) 0.38)
  )
  (setq r 0)
  (setq web-span-y (- y-tf-web (+ yb 24.0)))
  (setq web-step (/ web-span-y (float (max 1 (1- 12)))))
  (while (< r 12)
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
  (while (< k 6)
    (setq yk (+ yb 9.2 (* k 2.1)))
    (setq xk (if (= mode "AA") (- hw-b (+ cov-s 0.4)) (if (= mode "BB") (- hw (+ cov-s 0.4)) (- hw-b (+ cov-s (* k 1.4))))))
    (dl-dot (- cx (max 2.0 xk)) yk 0.38)
    (dl-dot (+ cx (max 2.0 xk)) yk 0.38)
    (setq k (1+ k))
  )

  ;; g1 bottom bulb soffit bars + comb leader
  (foreach dx '(-14.64 -8.78 -2.93 2.93 8.78 14.64)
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

  (dl-bm (+ cx hw-b 6.5) (+ yb (* 0.42 100.00)) 3.20 a-mk)
  (dl-line "BAR_LABELS" (+ cx (if (or (= mode "AA") (= mode "BB")) (- hw cov-s) x-w-in)) (+ yb (* 0.42 100.00)) (+ cx hw-b 3.3) (+ yb (* 0.42 100.00)))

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
      (dl-bm (- cx hw-b 6.5) (+ yb (* 0.62 100.00)) 2.65 "h1")
      (dl-text "TEXT_LABELS" (- cx hw-b 5.8) (+ yb (* 0.67 100.00)) 2.0 "OUTER B/F" 90.0 0 0 0.84)
      (dl-bm (- cx hw-b 6.5) (+ yb (* 0.34 100.00)) 2.65 "i1")
      (dl-text "TEXT_LABELS" (- cx hw-b 5.8) (+ yb (* 0.39 100.00)) 2.0 "INNER B/F" 90.0 0 0 0.84)
    )
    (progn
      (dl-bm (- cx hw-b 5.5) (+ yb (* 0.46 100.00)) 2.65 "i1")
      (dl-text "TEXT_LABELS" (- cx hw-b 4.8) (+ yb (* 0.51 100.00)) 2.05 "BOTH FACE" 90.0 0 0 0.84)
    )
  )

  ;; Parametric Concrete Outer Width, Web & Depth Dimensions Across ALL Sections A-A..D-D (K-122 / K-125)
  (dl-dim-h "GFC_DIM_SEC" (- cx hw-b)  (+ cx hw-b)  yb       yb       (- yb 12.2)       "")
  (dl-dim-h "GFC_DIM_SEC" (- cx hw-tf) (+ cx hw-tf) y-tf-top y-tf-top (+ y-proj 15.8)   "")
  (if (or (= mode "CC") (= mode "DD"))
    (dl-dim-h "GFC_DIM_SEC" (- cx hw-w) (+ cx hw-w) (+ yb (* 0.50 100.00)) (+ yb (* 0.50 100.00)) (+ yb (* 0.56 100.00)) "")
  )
  (if (or (= mode "BB") (= mode "DD"))
    (dl-dim-v "GFC_DIM_SEC" yb y-tf-top (+ cx hw-tf) (+ cx hw-tf) (+ cx hw-tf 13.5) "")
  )

  (dl-title-ul cx (- yb 20.8) 3.9 sec-title)
  (dl-text "VIEW_TITLES" cx (- yb 25.8) 2.4 "(SCALE 1:28)" 0.0 1 0 0.85)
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
  (dl-text "SCHEDULE_TEXT"   706.5 551.6 2.0 "2L 12%%c STIRRUP" 0.0 0 2 0.84)
  (dl-text "SCHEDULE_TEXT"   706.5 548.2 2.0 "@ 150 C/C"         0.0 0 2 0.84)
  (dl-rect "SCHEDULE_SHAPES" 770.2 546.5 775.0 554.0)
  (dl-line "SCHEDULE_SHAPES" 775.0 554.0 773.8 552.8)

  (dl-bm 695.68 540.0 2.95 "a2")
  (dl-text "SCHEDULE_TEXT"   706.5 541.6 2.0 "2L 12%%c STIRRUP" 0.0 0 2 0.84)
  (dl-text "SCHEDULE_TEXT"   706.5 538.2 2.0 "@ 100 C/C"       0.0 0 2 0.84)
  (dl-rect "SCHEDULE_SHAPES" 770.2 536.3 775.0 543.8)
  (dl-text "SCHEDULE_TEXT"   780.5 541.5 1.85 "VARYING" 0.0 0 2 0.84)

  (dl-bm 695.68 528.6 2.95 "a3")
  (dl-text "SCHEDULE_TEXT"   706.5 530.2 2.0 "4L 12%%c STIRRUP" 0.0 0 2 0.84)
  (dl-text "SCHEDULE_TEXT"   706.5 526.8 2.0 "@ 100 C/C"                    0.0 0 2 0.84)
  (dl-rect "SCHEDULE_SHAPES" 767.6 524.2 775.0 532.2)
  (dl-rect "SCHEDULE_SHAPES" 769.8 524.2 772.8 532.2)
  (dl-text "SCHEDULE_TEXT"   775.6 528.2 1.80 "SIZE VARYING" 0.0 0 2 0.82)

  ;; b1 & c1
  (dl-bm 695.68 515.39 2.95 "b1")
  (dl-text "SCHEDULE_TEXT"   711.5 515.39 2.05 "12"      0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT"   735.5 515.39 2.05 "10 NOS"  0.0 1 2 0.85)
  (dl-line "SCHEDULE_SHAPES" 759.0 515.66 782.0 515.66)

  (dl-bm 695.68 502.22 2.95 "c1")
  (dl-text "SCHEDULE_TEXT"   711.5 502.8 2.05 "10"       0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT"   735.5 502.8 2.05 "2X5 NOS"        0.0 1 2 0.85)
  (dl-line "SCHEDULE_SHAPES" 759.0 503.68 782.0 503.68)

  ;; d1, d2, d3
  (foreach row '((490.9 "d1" "200 C/C") (479.0 "d2" "150 C/C") (467.4 "d3" "100 C/C"))
    (setq ym (car row) mk (cadr row) sp (caddr row))
    (dl-bm 695.68 ym 2.95 mk)
    (dl-text "SCHEDULE_TEXT" 711.5 ym 2.05 "10" 0.0 1 2 0.85)
    (dl-text "SCHEDULE_TEXT" 735.5 ym 2.05 sp                0.0 1 2 0.85)
    (dl-poly "SCHEDULE_SHAPES" (list (list 764.5 (- ym 1.3)) (list 761.2 (- ym 0.4)) (list 761.2 (+ ym 1.5)) (list 775.8 (+ ym 1.5)) (list 775.8 (- ym 0.4)) (list 772.5 (- ym 1.3))) nil)
  )

  ;; e1, e2, e3
  (foreach row '((456.0 "e1" "200 C/C") (444.0 "e2" "150 C/C") (432.0 "e3" "100 C/C"))
    (setq ym (car row) mk (cadr row) sp (caddr row))
    (dl-bm 695.68 ym 2.95 mk)
    (dl-text "SCHEDULE_TEXT" 711.5 ym 2.05 "12" 0.0 1 2 0.85)
    (dl-text "SCHEDULE_TEXT" 735.5 (+ ym 0.8) 2.05 sp        0.0 1 2 0.85)
    (dl-poly "SCHEDULE_SHAPES" (list (list 766.8 (- ym 4.8)) (list 766.8 (- ym 3.6)) (list 772.2 (- ym 1.2)) (list 772.2 (+ ym 4.2)) (list 764.4 (+ ym 4.2)) (list 764.4 (- ym 1.2)) (list 769.8 (- ym 3.6)) (list 769.8 (- ym 4.8))) nil)
    (dl-text "SCHEDULE_TEXT" 774.2 (- ym 3.8) 1.95 "150" 0.0 0 2 0.84)
  )

  ;; g1, h1, i1
  (dl-bm 695.68 421.87 2.95 "g1")
  (dl-text "SCHEDULE_TEXT"   711.5 421.87 2.05 "16"      0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT"   735.5 421.87 2.05 "6 NOS." 0.0 1 2 0.85)
  (dl-line "SCHEDULE_SHAPES" 758.0 422.40 781.0 422.40)

  (dl-bm 695.68 412.60 2.95 "h1")
  (dl-text "SCHEDULE_TEXT"   711.5 412.0 2.05 "12"       0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT"   735.5 414.3 1.95 "2X12 NOS"        0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT"   735.5 410.5 1.95 "(EQ. SPACE)"           0.0 1 2 0.82)
  (dl-poly "SCHEDULE_SHAPES" '((758.2 414.2) (757.0 414.2) (757.0 410.8) (765.0 410.8) (772.8 412.0) (781.6 412.0)) nil)

  (dl-bm 695.68 404.05 2.95 "i1")
  (dl-text "SCHEDULE_TEXT"   711.5 403.5 2.05 "10"       0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT"   735.5 405.5 1.95 "2X12 NOS"        0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT"   735.5 401.6 1.95 "(EQ. SPACE)"           0.0 1 2 0.82)
  (dl-line "SCHEDULE_SHAPES" 758.1 403.31 781.2 403.31)

  ;; j1, j2, j3
  (foreach row '((393.6 "j1" "200 C/C PLACED" "a1")
                 (382.6 "j2" "150 C/C PLACED" "a2")
                 (371.3 "j3" "100 C/C PLACED" "a3"))
    (setq ym (car row) mk (cadr row) sp (caddr row) amk (cadddr row))
    (dl-bm 695.68 (+ ym 1.2) 2.95 mk)
    (dl-text "SCHEDULE_TEXT" 711.5 ym 2.05 "10"        0.0 1 2 0.85)
    (dl-text "SCHEDULE_TEXT" 735.8 (+ ym 3.5) 1.80 sp               0.0 1 2 0.80)
    (dl-text "SCHEDULE_TEXT" 735.8 (+ ym 0.7) 1.80 "WITH ALT. BAR"  0.0 1 2 0.80)
    (dl-bm 733.2 (- ym 2.7) 1.85 amk)
    (dl-poly "SCHEDULE_SHAPES" (list (list 767.4 (+ ym 4.5)) (list 767.4 (+ ym 3.1)) (list 772.9 (+ ym 0.3)) (list 772.9 (- ym 4.2)) (list 765.0 (- ym 4.2)) (list 765.0 (+ ym 0.3)) (list 770.5 (+ ym 3.1)) (list 770.5 (+ ym 4.5))) nil)
    (dl-text "SCHEDULE_TEXT" 771.5 (+ ym 3.2) 1.95 "150" 0.0 0 2 0.84)
  )

  ;; k1 & k1a
  (dl-bm 695.68 359.52 2.95 "k1")
  (dl-text "SCHEDULE_TEXT"   711.5 359.52 2.05 "10"     0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT"   735.5 359.52 2.05 "2X6 NOS."     0.0 1 2 0.85)
  (dl-line "SCHEDULE_SHAPES" 760.4 359.28 781.5 359.28)

  (dl-bm 695.68 347.96 2.95 "k1a")
  (dl-text "SCHEDULE_TEXT"   711.5 347.96 2.05 "10"     0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT"   735.5 347.96 2.05 "2X6 NOS."     0.0 1 2 0.85)
  (dl-line "SCHEDULE_SHAPES" 760.4 347.73 781.5 347.73)

  ;; IS:2502 / LRPC Steel Summary Box (>100% Consultant-Exceeding!)
  (dl-rect "SCHEDULE_GRID" 676.0 313.5 833.0 338.8)
  (dl-line "SCHEDULE_GRID" 676.0 332.2 833.0 332.2)
  (dl-text "VIEW_TITLES"   754.5 335.4 2.15 "IS:2502 BBS & PRESTRESS QUANTITY SUMMARY" 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 678.5 328.2 1.90 "PT CABLES (PT1): 6 NOS x 19T15.2 LRPC = 5584.2 kg/GIRDER" 0.0 0 2 0.82)
  (dl-text "SCHEDULE_TEXT" 678.5 323.2 1.90 "HYSD REBAR (Fe500D): 6231.7 kg/GIRDER  |  SPIRAL PB1: 20%%c @ 60" 0.0 0 2 0.82)
  (dl-text "SCHEDULE_TEXT" 678.5 318.0 1.95 "TOTAL SPAN STEEL (3 GIRDERS, HYSD + PT): 35.45 MT (190.7 kg/cu.m)" 0.0 0 2 0.83)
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
      '(4.2  "a)  PSC GIRDER ----------------------------------- M50")
      '(4.2  "b)  DECK SLAB / CRASH BARRIER ------------------- M40")
      '(4.2  "c)  END & INTERMEDIATE DIAPHRAGM ---------------- M40")
      '(0.0  "4. ALL UNTENSIONED REINFORCEMENT BARS SHALL BE H.Y.S.D.")
      '(4.2  "GRADE Fe500D CONFORMING TO IS:1786 / IRC:112.")
      '(0.0  "5. CLEAR COVER TO OUTERMOST STEEL IS 40mm.")
      '(0.0  "6. COMPOSITE SHEAR LOOPS (a1..a3 & e1..e3) SHALL PROJECT")
      '(4.2  "INTO CAST-IN-SITU DECK SLAB AS PER CROSS-SECTIONS.")
      '(0.0  "7. LAP LENGTH SHALL BE 56 TIMES OF DIA OF BAR (560mm MIN).")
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
  (dl-text "TITLEBLOCK_TEXT" 116.5 28.5 2.2 "EXECUTIVE ENGINEER / PROJECT AUTHORI" 0.0 0 0 0.84)

  (dl-text "TITLEBLOCK_TEXT" 212.5 44.5 2.0  "PROJECT :" 0.0 0 0 0.84)
  (dl-text "TITLEBLOCK_TEXT" 214.8 33.2 2.15 "CONSTRUCTION OF 44.5 M SPAN PSC I-GIRDER" 0.0 0 0 0.80)
  (dl-text "TITLEBLOCK_TEXT" 214.8 27.6 2.15 " BRIDGE" 0.0 0 0 0.80)
  (dl-text "TITLEBLOCK_TEXT" 214.8 22.0 2.15 "" 0.0 0 0 0.80)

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
  (dl-text "TITLEBLOCK_TEXT" 661.2  9.6 2.05 "Consultant 3-Z" 0.0 1 2 0.82)

  (dl-line "TITLEBLOCK" 686.99 36.41 839.13 36.41)
  (dl-line "TITLEBLOCK" 686.99 19.64 839.13 19.64)
  (dl-text "TITLEBLOCK_TEXT" 689.5 42.5 2.5  "STATUS   :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 778.0 42.5 2.8  "GFC / SD"   0.0 1 2 0.88)

  (dl-text "TITLEBLOCK_TEXT" 689.5 28.0 2.5  "TITLE     :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 778.0 32.6 2.25 "REINFORCEMENT DETAILS OF 44.500m" 0.0 1 2 0.82)
  (dl-text "TITLEBLOCK_TEXT" 778.0 27.8 2.25 "PRECAST PSC L-GIRDER"                          0.0 1 2 0.82)
  (dl-text "TITLEBLOCK_TEXT" 778.0 22.8 2.15 "(GIRDER 44.500M | 3 GIRDERS)"               0.0 1 2 0.82)

  (dl-text "TITLEBLOCK_TEXT" 689.5 12.4 2.5  "DRG. NO. :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 778.0 12.4 2.5  "DLCSPL-GFC-PSCI-RF-01" 0.0 1 2 0.85)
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
  (setvar "LWDISPLAY"   1)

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
(princ "
[Design Line Smart Bridge] Loaded Precast PSC L-Girder Shop Drawing. Type LGIRDER or DLSD to draw.
")
(princ)
