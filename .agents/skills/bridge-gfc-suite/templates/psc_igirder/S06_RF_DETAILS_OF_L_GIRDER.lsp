;; ============================================================================
;; DESIGN LINE CONSULTANCY SERVICES — STANDALONE PARAMETRIC AUTOLISP GFC MODULE
;; FILE    : 01_Superstructure\S06_RF_DETAILS_OF_L_GIRDER.lsp
;; COMMANDS: LGIRDER  and  DLSD
;; ============================================================================

;; ----------------------------------------------------------------------------
;; 0. PARAMETRIC STRUCTURAL GEOMETRY & COMPLETE 20-MARK BAR REGISTER
;; ----------------------------------------------------------------------------
(setq *DL_PARAMS*
  '(("MODULE_ID"          . "S06_RF_DETAILS_OF_L_GIRDER")
    ("BRIDGE_SPAN_TOTAL"  . 45000)
    ("GIRDER_HALF_LEN"    . 19750)
    ("END_BLOCK_SOLID"    . 2300)
    ("WEB_TAPER_LEN"      . 2000)
    ("STIRRUP_TRANS_ZONE" . 1000)
    ("MID_WEB_HALF_LEN"   . 14450)
    ("SPLICE_STAGGER"     . 600)
    ("GIRDER_DEPTH"       . 2800)
    ("TOP_FLANGE_WIDTH"   . 1000)
    ("BOT_BULB_WIDTH"     . 900)
    ("END_WEB_WIDTH"      . 800)
    ("MID_WEB_WIDTH"      . 300)
    ("DECK_SLAB_THK"      . 220)
    ("CONCRETE_GRADE"     . "M50 / M40")
    ("STEEL_GRADE"        . "Fe-550D / Fe-415")
    ("CLEAR_COVER_MM"     . 40)
    ("MESH_M1_SIZE"       . 675)
    ("MESH_M1_PITCH"      . 75)))

(setq *DL_BARS*
  '(
    ;; Complete 21-Mark Longitudinal Girder Reinforcement Register (a1..k1a + m1)
    ;; Format: (mark dia_mm spacing nos role shape_code length_mm)
    ("a1"  12 "150 C/C"                        194 "2L closed vertical web shear stirrup in mid-span zone (Sec D-D)"          "STIRRUP_2L_CLOSED"    6240)
    ("a2"  12 "100 C/C"                        20  "2L varying-height vertical web shear stirrup in transition (Sec C-C)"     "STIRRUP_2L_VARYING"   6380)
    ("a3"  12 "100 C/C"                        86  "4L concentric vertical end-block & taper bursting/shear stirrup (A-A/B-B)" "STIRRUP_4L_VARYING"  11800)
    ("b1"  12 "FULL LENGTH"                    10  "Top flange upper layer longitudinal distribution bars (10 NOS)"           "STRAIGHT"            44420)
    ("c1"  10 "FULL LENGTH"                    10  "Top flange soffit haunch longitudinal bars (2X5 NOS)"                     "STRAIGHT"            44420)
    ("d1"  10 "200 C/C"                        145 "Top flange transverse hairpin bar in mid-span zone (Sec D-D)"             "HAIRPIN_FLANGE"       2180)
    ("d2"  10 "150 C/C"                        14  "Top flange transverse hairpin bar in transition zone (Sec C-C)"           "HAIRPIN_FLANGE"       2180)
    ("d3"  10 "100 C/C"                        86  "Top flange transverse hairpin bar in end-block & taper (A-A/B-B)"         "HAIRPIN_FLANGE"       2180)
    ("e1"  12 "200 C/C"                        145 "Composite interface horizontal-shear deck loop in mid-span (Sec D-D)"     "LOOP_SHEAR_150"       1640)
    ("e2"  12 "150 C/C"                        14  "Composite interface horizontal-shear deck loop in transition (Sec C-C)"   "LOOP_SHEAR_150"       1640)
    ("e3"  12 "100 C/C"                        86  "Composite interface horizontal-shear deck loop near support (A-A/B-B)"    "LOOP_SHEAR_150"       1640)
    ("f1"  16 "REF END/INT CROSS GIRDER S08"   0   "Reserved mark (omitted in consultant table; cross-girder dowels on S08)"  "DOWEL_REF_S08"           0)
    ("g1"  16 "FULL LENGTH"                    6   "Bottom bulb soffit main longitudinal reinforcement (6 NOS.)"              "STRAIGHT"            44420)
    ("h1"  12 "EQ. SPACE (2X12 NOS)"           24  "Cranked outer-face longitudinal bursting/skin bar in end-block & taper"   "CRANKED_HOOK_BAR"     4980)
    ("i1"  10 "EQ. SPACE (2X12 NOS)"           24  "Continuous inner/web side-face shrinkage & temperature skin bar"          "STRAIGHT"            44420)
    ("j1"  10 "200 C/C PLACED WITH ALT. BAR a1" 145 "Splayed bottom-bulb confinement link in mid-span zone (Sec D-D)"         "BULB_LINK_150"        2360)
    ("j2"  10 "150 C/C PLACED WITH ALT. BAR a2" 14  "Splayed bottom-bulb confinement link in transition zone (Sec C-C)"       "BULB_LINK_150"        2360)
    ("j3"  10 "100 C/C PLACED WITH ALT. BAR a3" 40  "Splayed bottom-bulb confinement link in taper zone (Sec B-B)"            "BULB_LINK_150"        2480)
    ("k1"  10 "STAGGERED 600 LAP (2X6 NOS.)"   12  "Lower web / upper bulb chamfer longitudinal bar in mid-span (2X6 NOS.)"   "STRAIGHT"            32100)
    ("k1a" 10 "END ZONE + 600 LAP (2X6 NOS.)"  12  "Lower end-block & taper outer-face longitudinal bar (2X6 NOS.)"           "STRAIGHT"             4900)
    ("m1"  8  "75 C/C BOTH WAYS (2 LAYERS)"    4   "675x675 serpentine bearing-seat bursting mesh in two layers above brg"    "MESH_675x675_75"     13800)
  )
)

;; ============================================================================
;; DESIGN LINE CONSULTANCY SERVICES
;; FILE    : REINFORCEMENT_DETAILS_45m_L_GIRDER.lsp
;; DRAWING : REINFORCEMENT DETAILS OF 45.000 L-GIRDER (SPAN 1x45.0m)
;; SHEET   : A1 LANDSCAPE (841 x 594 mm) - MULTI-SCALE COLOR-CODED GFC SHEET
;;           * Longitudinal Views (Elevation, Web Plan, Flange Plan) : 1:75
;;           * Cross Sections (A-A, B-B, C-C, D-D)                   : 1:25
;;           * Bearing Mesh Type 'm1' Detail                         : 1:10
;; USAGE   : Load in AutoCAD via APPLOAD -> Type Command: LGIRDER  (or DLSD)
;; STANDARD: 21 Proper Semantic AutoCAD Layers + Standard Structural ACI Colors
;;           + Native Associative AutoCAD Dimensions (GFC_DIM_75 & GFC_DIM_10)
;; ============================================================================

;; ----------------------------------------------------------------------------
;; 1. LINETYPES, TEXT STYLE, SEMANTIC COLORED LAYERS & NATIVE DIMSTYLES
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

;; Create or update layer color, linetype & lineweight (even if layer existed)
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

  ;; Clean Engineering SHX Text Style (zero fixed height so DIMSTYLE & TEXT scale freely)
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

  ;; 21 Semantic Structural Detailing Layers with Standard Indian CAD ACI Colors
  ;;   ACI 1=Red, 2=Yellow, 3=Green, 4=Cyan, 6=Magenta, 7=White, 8=Grey,
  ;;   30=Orange, 40=Gold, 92=SpringGreen, 140=AzureBlue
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

  ;; Self-contained Metric Dimension Styles (immune to imperial acad.dwt!)
  (setvar "DIMTXSTY" "DL_ROMANS")
  (setvar "DIMCLRD"  256)   ;; ByLayer (Cyan on DIMENSIONS)
  (setvar "DIMCLRE"  256)   ;; ByLayer
  (setvar "DIMCLRT"  256)   ;; ByLayer
  (setvar "DIMLWD"   -1)    ;; Lineweight ByLayer
  (setvar "DIMLWE"   -1)
  (setvar "DIMTXT"   2.15)  ;; 2.15 mm text height on A1 sheet
  (setvar "DIMASZ"   2.00)  ;; 2.00 mm closed-filled arrowheads
  (setvar "DIMEXE"   1.10)  ;; Extension above dim line
  (setvar "DIMEXO"   0.60)  ;; Offset from concrete/rebar origin
  (setvar "DIMGAP"   0.55)  ;; Text offset above dim line
  (setvar "DIMTAD"   1)     ;; Text above dimension line
  (setvar "DIMTIH"   0)     ;; Align inside text with dimension line
  (setvar "DIMTOH"   0)     ;; Align outside text with dimension line
  (setvar "DIMLUNIT" 2)     ;; Decimal (prevents architectural feet/inches!)
  (setvar "DIMDEC"   0)     ;; Integer mm
  (setvar "DIMZIN"   8)
  (setvar "DIMATFIT" 3)
  (setvar "DIMTMOVE" 0)
  (setvar "DIMSAH"   0)
  (setvar "DIMBLK"   "")

  ;; Save Scale 1:75 DimStyle
  (setvar "DIMLFAC" 75.0)
  (if (tblsearch "DIMSTYLE" "GFC_DIM_75")
    (command "_.DIMSTYLE" "_S" "GFC_DIM_75" "_Y")
    (command "_.DIMSTYLE" "_S" "GFC_DIM_75")
  )

  ;; Save Scale 1:25 DimStyle
  (setvar "DIMLFAC" 25.0)
  (if (tblsearch "DIMSTYLE" "GFC_DIM_25")
    (command "_.DIMSTYLE" "_S" "GFC_DIM_25" "_Y")
    (command "_.DIMSTYLE" "_S" "GFC_DIM_25")
  )

  ;; Save Scale 1:10 DimStyle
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
  (entmake
    (list
      '(0 . "LINE")
      (cons 8 lay)
      '(62 . 256)
      (list 10 (float x1) (float y1) 0.0)
      (list 11 (float x2) (float y2) 0.0)
    )
  )
)

(defun dl-ltype-line (lay ltype x1 y1 x2 y2)
  (entmake
    (list
      '(0 . "LINE")
      (cons 8 lay)
      (cons 6 ltype)
      '(62 . 256)
      (list 10 (float x1) (float y1) 0.0)
      (list 11 (float x2) (float y2) 0.0)
    )
  )
)

(defun dl-poly (lay pts closed)
  (entmake
    (append
      (list
        '(0 . "LWPOLYLINE")
        '(100 . "AcDbEntity")
        (cons 8 lay)
        '(62 . 256)
        '(100 . "AcDbPolyline")
        (cons 90 (length pts))
        (cons 70 (if closed 1 0))
        '(43 . 0.0)
      )
      (mapcar '(lambda (p) (list 10 (float (car p)) (float (cadr p)))) pts)
    )
  )
)

(defun dl-rect (lay x1 y1 x2 y2)
  (dl-poly lay (list (list x1 y1) (list x2 y1) (list x2 y2) (list x1 y2)) T)
)

(defun dl-circle (lay cx cy r)
  (entmake
    (list
      '(0 . "CIRCLE")
      (cons 8 lay)
      '(62 . 256)
      (list 10 (float cx) (float cy) 0.0)
      (cons 40 (float r))
    )
  )
)

;; Native AutoCAD solid-filled Donut on REBAR_DOT (Yellow ACI 2)
(defun dl-dot-on (lay cx cy r)
  (entmake
    (list
      '(0 . "LWPOLYLINE")
      '(100 . "AcDbEntity")
      (cons 8 lay)
      '(62 . 256)
      '(100 . "AcDbPolyline")
      '(90 . 2)
      '(70 . 1)
      (cons 43 (float r))
      (list 10 (float (- cx (* 0.5 r))) (float cy))
      '(42 . 1.0)
      (list 10 (float (+ cx (* 0.5 r))) (float cy))
      '(42 . 1.0)
    )
  )
)

(defun dl-dot (cx cy r)
  (dl-dot-on "REBAR_DOT" cx cy r)
)

(defun dl-arc (lay cx cy r ang1-deg ang2-deg)
  (entmake
    (list
      '(0 . "ARC")
      (cons 8 lay)
      '(62 . 256)
      (list 10 (float cx) (float cy) 0.0)
      (cons 40 (float r))
      (cons 50 (* pi (/ (float ang1-deg) 180.0)))
      (cons 51 (* pi (/ (float ang2-deg) 180.0)))
    )
  )
)

(defun dl-solid3 (lay x1 y1 x2 y2 x3 y3)
  (entmake
    (list
      '(0 . "SOLID")
      (cons 8 lay)
      '(62 . 256)
      (list 10 (float x1) (float y1) 0.0)
      (list 11 (float x2) (float y2) 0.0)
      (list 12 (float x3) (float y3) 0.0)
      (list 13 (float x3) (float y3) 0.0)
    )
  )
)

;; Universal ByLayer AutoCAD TEXT helper ( ALWAYS placed on the exact semantic layer! )
;; halign: 0=Left, 1=Center, 2=Right | valign: 0=Base, 2=Middle, 3=Top
(defun dl-text (lay x y h txt rot-deg halign valign wid)
  (setq pt (list (float x) (float y) 0.0))
  (setq rot-rad (* pi (/ (float rot-deg) 180.0)))
  (if (and (= halign 0) (= valign 0))
    (entmake
      (list
        '(0 . "TEXT")
        (cons 8 lay)
        '(62 . 256)
        '(7 . "DL_ROMANS")
        (cons 10 pt)
        (cons 40 (float h))
        (cons 41 (float wid))
        (cons 50 rot-rad)
        (cons 1 txt)
      )
    )
    (entmake
      (list
        '(0 . "TEXT")
        (cons 8 lay)
        '(62 . 256)
        '(7 . "DL_ROMANS")
        (cons 10 pt)
        (cons 11 pt)
        (cons 40 (float h))
        (cons 41 (float wid))
        (cons 50 rot-rad)
        (cons 72 halign)
        (cons 73 valign)
        (cons 1 txt)
      )
    )
  )
)

;; Underlined centered heading on VIEW_TITLES (or custom layer)
(defun dl-title-ul-on (lay cx y h txt)
  (dl-text lay cx y h txt 0.0 1 0 0.90)
  (setq halfw (* 0.43 h (strlen txt)))
  (dl-line lay (- cx halfw) (- y (* 0.32 h)) (+ cx halfw) (- y (* 0.32 h)))
)

(defun dl-title-ul (cx y h txt)
  (dl-title-ul-on "VIEW_TITLES" cx y h txt)
)

;; Filled arrowhead on exact semantic layer
(defun dl-arrow (lay xfrom yfrom xtip ytip alen awid)
  (setq dx (- xtip xfrom))
  (setq dy (- ytip yfrom))
  (setq L (sqrt (+ (* dx dx) (* dy dy))))
  (if (> L 0.001)
    (progn
      (setq ux (/ dx L))
      (setq uy (/ dy L))
      (setq px (- uy))
      (setq py ux)
      (setq bx (- xtip (* alen ux)))
      (setq by (- ytip (* alen uy)))
      (dl-solid3 lay
        xtip ytip
        (+ bx (* 0.5 awid px)) (+ by (* 0.5 awid py))
        (- bx (* 0.5 awid px)) (- by (* 0.5 awid py))
      )
    )
  )
)

;; Bar-mark circle + bar-mark text BOTH strictly on BAR_LABELS (Yellow ACI 2)!
(defun dl-bm (cx cy r lbl)
  (dl-circle "BAR_LABELS" cx cy r)
  (dl-text "BAR_LABELS" cx cy (* r 0.78) lbl 0.0 1 2 0.82)
)

;; Native Associative AutoCAD Horizontal Dimension on DIMENSIONS (Cyan ACI 4)
(defun dl-dim-h (dstyle x1 x2 yext1 yext2 ydim txt-ovr)
  (setvar "CLAYER" "DIMENSIONS")
  (command "_.DIMSTYLE" "_R" dstyle)
  (setq p1 (list (float x1) (float yext1) 0.0))
  (setq p2 (list (float x2) (float yext2) 0.0))
  (setq pd (list (float (* 0.5 (+ x1 x2))) (float ydim) 0.0))
  (if (and txt-ovr (> (strlen txt-ovr) 0))
    (command "_.DIMLINEAR" p1 p2 "_T" txt-ovr "_H" pd)
    (command "_.DIMLINEAR" p1 p2 "_H" pd)
  )
)

;; Native Associative AutoCAD Vertical Dimension on DIMENSIONS (Cyan ACI 4)
(defun dl-dim-v (dstyle y1 y2 xext1 xext2 xdim txt-ovr)
  (setvar "CLAYER" "DIMENSIONS")
  (command "_.DIMSTYLE" "_R" dstyle)
  (setq p1 (list (float xext1) (float y1) 0.0))
  (setq p2 (list (float xext2) (float y2) 0.0))
  (setq pd (list (float xdim) (float (* 0.5 (+ y1 y2))) 0.0))
  (if (and txt-ovr (> (strlen txt-ovr) 0))
    (command "_.DIMLINEAR" p1 p2 "_T" txt-ovr "_V" pd)
    (command "_.DIMLINEAR" p1 p2 "_V" pd)
  )
)

;; Vertical bar-range leader bracket (for BOTH OUTER FACE / BOTH INNER FACE) on TEXT_LABELS
(defun dl-range-v (lay y1 y2 xext xline)
  (dl-line lay (- xext 0.5) y1 (- xline 1.2) y1)
  (dl-line lay (- xext 0.5) y2 (- xline 1.2) y2)
  (dl-line lay xline y1 xline y2)
  (dl-arrow lay xline (+ y1 3.0) xline y1 2.1 0.70)
  (dl-arrow lay xline (- y2 3.0) xline y2 2.1 0.70)
)

;; Section cut marker (ALL parts strictly on SECTION_CENTER - Red ACI 1!)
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

;; C/L OF SYMMETRY symbol (ALL parts strictly on SECTION_CENTER - Red ACI 1!)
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

;; Zig-zag break line on CONCRETE_HIDDEN (Grey ACI 8)
(defun dl-break-h (x1 x2 y)
  (setq xm (* 0.5 (+ x1 x2)))
  (dl-poly "CONCRETE_HIDDEN"
    (list
      (list x1 y)
      (list (- xm 0.9) y)
      (list (- xm 0.45) (+ y 1.1))
      (list (+ xm 0.45) (- y 1.1))
      (list (+ xm 0.9) y)
      (list x2 y)
    )
    nil
  )
)


;; ----------------------------------------------------------------------------
;; 3. VIEW 1: ELEVATION SHOWING REINF. DETAILS OF LONGITUDINAL GIRDER (1:75)
;; ----------------------------------------------------------------------------
(defun dl-draw-elevation ()
  ;; Exact 1:75 stations so native AutoCAD DIMLINEAR measures 2300, 2000, 1000, 14450, 15450, 19750!
  (setq x0 73.41
        x1 (+ x0 (/ 2300.0 75.0))
        x2 (+ x1 (/ 2000.0 75.0))
        x3 (+ x2 (/ 1000.0 75.0))
        xs (+ x3 (/ 14450.0 75.0))
        yb 506.81
        ybulb1 510.16
        ybulb2 512.15
        ytf1   536.83
        ytf2   540.13
        ygtop  542.15
        ydslab 544.07)

  ;; Concrete outline on CONCRETE (Green ACI 3)
  (dl-line "CONCRETE" x0 yb xs yb)
  (dl-line "CONCRETE" x0 yb x0 ydslab)
  (dl-poly "CONCRETE" (list (list 70.32 537.89) (list 70.32 ydslab) (list xs ydslab)) nil)
  (dl-line "CONCRETE" 70.32 537.89 x0 537.89)
  (dl-line "CONCRETE" 72.98 543.22 xs 543.22)
  (dl-line "CONCRETE" x0 ygtop xs ygtop)
  (dl-line "CONCRETE" 82.72 ytf2 xs ytf2)
  (dl-line "CONCRETE" 82.72 ytf2 82.72 512.15)
  (dl-line "CONCRETE" x1 538.14 x2 ytf1)
  (dl-line "CONCRETE" x2 ytf1 xs ytf1)
  (dl-line "CONCRETE" x1 ybulb1 x1 538.14)
  (dl-line "CONCRETE" x2 ybulb2 x2 ytf1)
  (dl-line "CONCRETE" x1 ybulb1 xs ybulb1)
  (dl-line "CONCRETE" x0 ybulb2 82.72 ybulb2)
  (dl-line "CONCRETE" x2 ybulb2 xs ybulb2)
  (dl-line "CONCRETE" x1 ybulb1 x2 ybulb2)

  ;; End Cross-Girder dowel U-bars & dots
  (dl-rect "REBAR_HIDDEN" 77.39 512.15 82.72 542.15)
  (dl-rect "REBAR_MAIN"   78.06 513.16 82.08 541.50)
  (foreach dy '(514.2 517.8 521.4 525.0 528.6 532.2 535.8 539.4)
    (dl-dot 78.55 dy 0.42)
    (dl-dot 81.60 dy 0.42)
  )
  ;; Dowel bars annotation & leader strictly on TEXT_LABELS (Spring Green ACI 92)
  (dl-text "TEXT_LABELS" 43.2 524.5 2.25 "DOWEL BARS"     0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" 43.2 521.4 2.25 "FOR END CROSS"  0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" 43.2 518.3 2.25 "GIRDER"         0.0 0 0 0.84)
  (dl-line "TEXT_LABELS" 64.6 525.0 73.0 525.0)
  (dl-arrow "TEXT_LABELS" 70.0 525.0 78.0 528.2 1.8 0.60)
  (dl-arrow "TEXT_LABELS" 70.0 525.0 78.0 525.0 1.8 0.60)
  (dl-arrow "TEXT_LABELS" 70.0 525.0 78.0 521.0 1.8 0.60)

  ;; Intermediate Cross-Girder dashed dowels + vertical dowel rebar dots at C/L of symmetry
  (dl-ltype-line "REBAR_HIDDEN" "DASHED" 334.77 510.16 334.77 542.15)
  (dl-ltype-line "REBAR_HIDDEN" "DASHED" 336.45 510.62 336.45 542.15)
  (foreach dy '(513.8 517.4 521.0 524.6 528.2 531.8 535.4 539.0)
    (dl-dot 335.85 dy 0.42)
  )

  ;; Bearing Mesh 'm1' double layer at bottom-left + boxed callout on TEXT_LABELS
  (dl-ltype-line "REBAR_MESH" "DASHED" 76.75 507.55 83.48 507.55)
  (dl-ltype-line "REBAR_MESH" "DASHED" 76.75 509.35 83.48 509.35)
  (dl-rect "TEXT_LABELS" 43.0 503.8 66.4 511.4)
  (dl-text "TEXT_LABELS" 44.2 508.3 2.20 "MESH REINF." 0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" 44.2 505.0 2.20 "TYPE \"m1\"" 0.0 0 0 0.84)
  (dl-line "TEXT_LABELS" 66.4 505.2 71.2 505.2)
  (dl-arrow "TEXT_LABELS" 71.2 505.2 77.2 507.55 1.7 0.55)
  (dl-arrow "TEXT_LABELS" 71.2 505.2 78.4 509.35 1.7 0.55)

  ;; Longitudinal reinforcement lines (REBAR_MAIN Red & REBAR_WEB_SKIN Orange)
  (dl-line "REBAR_MAIN"     74.08 539.33 (- xs 0.08) 539.33)  ;; b1 top flange
  (dl-line "REBAR_MAIN"     74.08 537.38 (- xs 0.08) 537.38)  ;; c1 flange soffit
  (dl-line "REBAR_MAIN"     74.08 533.10 (+ x2 8.00) 533.10)  ;; h1 upper end-block/taper
  (dl-line "REBAR_MAIN"     74.08 527.77 (+ x2 8.00) 527.77)  ;; h1 mid end-block/taper
  (dl-line "REBAR_WEB_SKIN" 74.08 531.60 (- xs 0.08) 531.60)  ;; i1 upper web continuous (fixes i1 upper arrow!)
  (dl-line "REBAR_WEB_SKIN" 74.08 523.71 (- xs 0.08) 523.71)  ;; i1 mid-web continuous
  (dl-line "REBAR_WEB_SKIN" 74.08 515.96 (- xs 0.08) 515.96)  ;; i1 lower web continuous
  (dl-line "REBAR_MAIN"     74.08 508.76 (- xs 0.08) 508.76)  ;; g1 bottom bulb
  ;; k1a / k1 600+600 staggered splice lines around x2 (8.00 mm = 600 mm @ 1:75)
  (dl-line "REBAR_MAIN"     74.08 509.55 (+ x2 8.00) 509.55)
  (dl-line "REBAR_MAIN"     (- x2 8.00) 508.15 (- xs 0.08) 508.15)
  (dl-dim-h "GFC_DIM_75" (- x2 8.00) x2 yb yb 501.40 "")
  (dl-dim-h "GFC_DIM_75" x2 (+ x2 8.00) yb yb 501.40 "")

  ;; Representative vertical stirrups & bulb links on REBAR_STIRRUP (Magenta ACI 6)
  (dl-line "REBAR_STIRRUP" 92.67  535.8  92.67  543.4)
  (dl-line "REBAR_STIRRUP" 96.60  508.76 96.60  543.4)
  (dl-line "REBAR_STIRRUP" 111.59 508.76 111.59 543.4)
  (dl-line "REBAR_STIRRUP" 135.09 535.8  135.09 543.4)
  (dl-line "REBAR_STIRRUP" 138.98 508.76 138.98 543.4)
  (dl-line "REBAR_STIRRUP" 232.71 535.8  232.71 543.4)
  (dl-line "REBAR_STIRRUP" 236.77 508.76 236.77 543.4)

  (dl-line "REBAR_STIRRUP" 119.51 508.15 119.51 516.8)
  (dl-line "REBAR_STIRRUP" 140.21 508.15 140.21 516.8)
  (dl-line "REBAR_STIRRUP" 263.19 508.15 263.19 516.8)

  ;; Bar-Mark Callouts & Leaders (100% on BAR_LABELS - Yellow ACI 2!)
  (dl-bm  77.11 549.68 3.05 "d3")
  (dl-text "BAR_LABELS" 83.40 549.68 2.4 "+" 0.0 1 2 0.85)
  (dl-bm  89.68 549.68 3.05 "e3")
  (dl-poly "BAR_LABELS" '((92.73 549.68) (94.32 549.68) (94.32 542.46) (92.67 542.46)) nil)
  (dl-dot-on "BAR_LABELS" 92.67 540.5 0.35)

  (dl-bm 101.58 549.68 3.05 "h1")
  (dl-poly "BAR_LABELS" '((98.53 549.68) (96.60 549.68) (96.60 515.96)) nil)
  (dl-arrow "BAR_LABELS" 96.60 530.0 96.60 533.10 1.6 0.55)
  (dl-arrow "BAR_LABELS" 96.60 520.0 96.60 515.96 1.6 0.55)

  (dl-bm 109.37 549.68 3.05 "a3")
  (dl-poly "BAR_LABELS" '((112.42 549.68) (113.96 549.68) (113.96 534.08) (111.59 534.08)) nil)
  (dl-dot-on "BAR_LABELS" 111.59 534.08 0.35)

  (dl-bm 119.53 549.68 3.05 "d2")
  (dl-text "BAR_LABELS" 125.83 549.68 2.4 "+" 0.0 1 2 0.85)
  (dl-bm 132.14 549.68 3.05 "e2")
  (dl-poly "BAR_LABELS" '((135.19 549.68) (136.74 549.68) (136.74 542.46) (135.09 542.46)) nil)
  (dl-dot-on "BAR_LABELS" 135.09 540.5 0.35)

  (dl-bm 145.14 549.68 3.05 "a2")
  (dl-poly "BAR_LABELS" '((142.09 549.68) (140.50 549.68) (140.50 534.08) (138.98 534.08)) nil)
  (dl-dot-on "BAR_LABELS" 138.98 534.08 0.35)

  (dl-bm 154.88 549.63 3.05 "b1")
  (dl-poly "BAR_LABELS" '((151.83 549.63) (149.73 549.63) (149.73 539.33)) nil)
  (dl-arrow "BAR_LABELS" 149.73 542.5 149.73 539.33 1.6 0.55)

  (dl-bm 166.35 549.63 3.05 "c1")
  (dl-poly "BAR_LABELS" '((163.30 549.63) (161.67 549.63) (161.67 537.38)) nil)
  (dl-arrow "BAR_LABELS" 161.67 541.0 161.67 537.38 1.6 0.55)

  (dl-bm 177.40 549.63 3.05 "i1")
  (dl-poly "BAR_LABELS" '((174.35 549.63) (171.11 549.63) (171.11 515.96)) nil)
  (dl-arrow "BAR_LABELS" 171.11 528.5 171.11 531.60 1.6 0.55)
  (dl-arrow "BAR_LABELS" 171.11 519.5 171.11 515.96 1.6 0.55)

  (dl-bm 217.19 549.68 3.05 "d1")
  (dl-text "BAR_LABELS" 223.48 549.68 2.4 "+" 0.0 1 2 0.85)
  (dl-bm 229.76 549.68 3.05 "e1")
  (dl-poly "BAR_LABELS" '((232.81 549.68) (234.36 549.68) (234.36 542.46) (232.71 542.46)) nil)
  (dl-dot-on "BAR_LABELS" 232.71 540.5 0.35)

  (dl-bm 242.93 549.68 3.05 "a1")
  (dl-poly "BAR_LABELS" '((239.88 549.68) (238.29 549.68) (238.29 534.08) (236.77 534.08)) nil)
  (dl-dot-on "BAR_LABELS" 236.77 534.08 0.35)

  ;; DECK SLAB note & leader strictly on TEXT_LABELS (Spring Green ACI 92)
  (dl-poly "TEXT_LABELS" '((262.0 549.5) (258.5 549.5) (258.5 543.6)) nil)
  (dl-arrow "TEXT_LABELS" 258.5 546.5 258.5 543.6 1.6 0.55)
  (dl-text "TEXT_LABELS" 262.8 548.4 3.2 "DECK SLAB" 0.0 0 0 0.88)

  ;; Mid-bulb j3, j2, j1 callouts on BAR_LABELS
  (dl-bm 125.79 519.79 3.05 "j3")
  (dl-poly "BAR_LABELS" '((122.74 519.79) (121.2 519.79) (119.51 515.0)) nil)
  (dl-bm 147.09 519.66 3.05 "j2")
  (dl-poly "BAR_LABELS" '((144.04 519.66) (142.2 519.66) (140.21 515.0)) nil)
  (dl-bm 270.02 519.66 3.05 "j1")
  (dl-poly "BAR_LABELS" '((266.97 519.66) (265.0 519.66) (263.19 515.0)) nil)

  ;; Bottom row k1a, k1, g1 callouts on BAR_LABELS
  (dl-bm  85.24 500.06 3.35 "k1a")
  (dl-poly "BAR_LABELS" '((88.59 500.06) (90.8 500.06) (90.8 509.55)) nil)
  (dl-arrow "BAR_LABELS" 90.8 505.0 90.8 509.55 1.6 0.55)

  (dl-bm 114.11 500.27 3.35 "k1")
  (dl-poly "BAR_LABELS" '((117.46 500.27) (119.5 500.27) (121.0 509.55)) nil)
  (dl-arrow "BAR_LABELS" 120.2 505.0 121.0 509.55 1.6 0.55)

  (dl-bm 147.43 500.27 3.35 "k1a")
  (dl-poly "BAR_LABELS" '((144.08 500.27) (142.0 500.27) (137.5 509.55)) nil)

  (dl-bm 175.66 500.06 3.35 "k1")
  (dl-poly "BAR_LABELS" '((179.01 500.06) (181.5 500.06) (181.5 508.15)) nil)
  (dl-arrow "BAR_LABELS" 181.5 504.5 181.5 508.15 1.6 0.55)

  (dl-bm 281.62 501.50 3.05 "g1")
  (dl-poly "BAR_LABELS" '((278.57 501.50) (275.5 501.50) (275.5 508.76)) nil)
  (dl-arrow "BAR_LABELS" 275.5 504.5 275.5 508.76 1.6 0.55)

  ;; Native Associative AutoCAD Dimensions on DIMENSIONS (Cyan ACI 4)
  (dl-dim-h "GFC_DIM_75" x0 x1 ydslab ygtop  558.76 "")
  (dl-dim-h "GFC_DIM_75" x1 x2 ygtop  ygtop  558.76 "")
  (dl-dim-h "GFC_DIM_75" x2 x3 ygtop  ygtop  558.76 "")
  (dl-dim-h "GFC_DIM_75" x3 xs ygtop  ydslab 558.76 "")

  (dl-dim-h "GFC_DIM_75" x0 x1 yb yb 493.80 "")
  (dl-dim-h "GFC_DIM_75" x1 x2 yb yb 493.80 "")
  (dl-dim-h "GFC_DIM_75" x2 xs yb yb 493.80 "")
  (dl-dim-h "GFC_DIM_75" x0 xs 493.80 493.80 489.20 "")

  ;; Section Cut Arrows A-A, B-B, C-C, D-D on SECTION_CENTER (Red ACI 1)
  (dl-sec-cut-top  91.31 564.5 574.7 "A")
  (dl-sec-cut-top 118.75 564.5 574.7 "B")
  (dl-sec-cut-top 138.18 564.5 574.7 "C")
  (dl-sec-cut-top 181.06 564.5 574.7 "D")

  (dl-sec-cut-bot  91.31 487.5 478.5 "A")
  (dl-sec-cut-bot 118.75 487.5 478.5 "B")
  (dl-sec-cut-bot 138.18 487.5 478.5 "C")
  (dl-sec-cut-bot 181.06 487.5 478.5 "D")

  ;; Symmetry Mark on SECTION_CENTER (Red ACI 1)
  (dl-symmetry-mark xs 488.0 561.0 552.53)

  ;; View Title on VIEW_TITLES (Yellow ACI 2)
  (dl-title-ul 205.0 469.5 4.20 "ELEVATION SHOWING REINF.DETAILS")
  (dl-title-ul 205.0 462.8 4.20 "OF LONGITUDINAL GIRDER")
  (dl-text "VIEW_TITLES" 205.0 457.2 2.65 "(SCALE 1:75)" 0.0 1 0 0.85)
)


;; ----------------------------------------------------------------------------
;; 4. VIEW 2: HALF PLAN SHOWING WEB REINF. DETAILS (SCALE 1:75)
;; ----------------------------------------------------------------------------
(defun dl-draw-web-plan ()
  (setq x0 73.58
        x1 (+ x0 (/ 2300.0 75.0))
        x2 (+ x1 (/ 2000.0 75.0))
        x3 (+ x2 (/  600.0 75.0))
        xs (+ x0 (/ 19750.0 75.0)))

  ;; Cross-Girder concrete stubs + zig-zag breaks
  (dl-line "CONCRETE" 77.55 424.05 77.55 435.95)
  (dl-line "CONCRETE" 82.89 424.05 82.89 435.95)
  (dl-break-h 76.2 84.2 435.95)
  (dl-line "CONCRETE" 77.55 409.41 77.55 413.38)
  (dl-line "CONCRETE" 82.89 409.41 82.89 413.38)
  (dl-break-h 76.2 84.2 409.41)

  (dl-line "CONCRETE" (- xs 2.00) 420.71 (- xs 2.00) 436.67)
  (dl-line "CONCRETE" (- xs 2.00) 409.02 (- xs 2.00) 416.73)
  (dl-break-h (- xs 3.4) (+ xs 1.3) 436.67)
  (dl-break-h (- xs 3.4) (+ xs 1.3) 409.02)

  ;; Main concrete outline of Web Plan on CONCRETE (Green ACI 3)
  (dl-line "CONCRETE" x0 413.38 x0 424.05)
  (dl-line "CONCRETE" x0 424.05 77.55 424.05)
  (dl-line "CONCRETE" 82.89 424.05 x1 424.05)
  (dl-line "CONCRETE" x1 424.05 x2 420.71)
  (dl-line "CONCRETE" x2 420.71 (- xs 2.00) 420.71)
  (dl-line "CONCRETE" x0 413.38 77.55 413.38)
  (dl-line "CONCRETE" 82.89 413.38 x1 413.38)
  (dl-line "CONCRETE" x1 413.38 x2 416.73)
  (dl-line "CONCRETE" x2 416.73 (- xs 2.00) 416.73)

  ;; Dowel bars & cranked outer bars (h1) on REBAR_MAIN (Red ACI 1)
  (dl-line "REBAR_MAIN" 78.23 409.41 78.23 435.95)
  (dl-line "REBAR_MAIN" 82.25 409.41 82.25 435.95)
  (dl-line "REBAR_MAIN" (- xs 1.30) 409.02 (- xs 1.30) 436.67)

  (dl-poly "REBAR_MAIN" (list (list 74.55 422.4) (list 74.55 423.38) (list x1 423.38) (list x2 420.03) (list x3 420.03)) nil)
  (dl-poly "REBAR_MAIN" (list (list 74.55 415.0) (list 74.55 414.06) (list x1 414.06) (list x2 417.36) (list x3 417.36)) nil)

  ;; Continuous inner web bars (i1) on REBAR_WEB_SKIN (Orange ACI 30)
  (dl-line "REBAR_WEB_SKIN" 76.24 420.03 xs 420.03)
  (dl-line "REBAR_WEB_SKIN" 76.24 417.36 xs 417.36)

  ;; Callouts (h1) & (i1) strictly on BAR_LABELS (Yellow ACI 2)
  (dl-bm  95.36 428.77 3.05 "h1")
  (dl-poly "BAR_LABELS" '((92.31 428.77) (86.87 428.77) (86.87 414.06)) nil)
  (dl-arrow "BAR_LABELS" 86.87 425.5 86.87 423.38 1.5 0.52)
  (dl-arrow "BAR_LABELS" 86.87 416.5 86.87 414.06 1.5 0.52)

  (dl-bm 111.44 428.77 3.05 "i1")
  (dl-poly "BAR_LABELS" '((108.39 428.77) (102.66 428.77) (102.66 417.36)) nil)
  (dl-arrow "BAR_LABELS" 102.66 422.5 102.66 420.03 1.5 0.52)
  (dl-arrow "BAR_LABELS" 102.66 419.0 102.66 417.36 1.5 0.52)

  (dl-bm 151.07 412.09 3.05 "h1")
  (dl-poly "BAR_LABELS" '((148.02 412.09) (145.97 412.09) (145.97 419.0) (136.5 420.03)) nil)

  (dl-bm 166.77 409.98 3.05 "i1")
  (dl-poly "BAR_LABELS" '((163.72 409.98) (159.09 409.98) (159.09 420.03)) nil)
  (dl-arrow "BAR_LABELS" 159.09 415.0 159.09 417.36 1.5 0.52)
  (dl-arrow "BAR_LABELS" 159.09 418.0 159.09 420.03 1.5 0.52)

  ;; Dowel note & arrows strictly on TEXT_LABELS (Spring Green ACI 92)
  (dl-text "TEXT_LABELS" 133.5 438.6 2.20 "DOWEL BARS FOR END CROSS & INTERMEDIATE GIRDER SHALL BE LEFT IN" 0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" 133.5 435.6 2.20 "POSITION WHILE CASTING OF LONGITUDINAL GIRDER, FOR DETAIL SEPRATE" 0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" 133.5 432.6 2.20 "DRAWING NO.------------" 0.0 0 0 0.84)
  (dl-arrow "TEXT_LABELS" 131.5 434.34 82.25 434.34 2.0 0.65)
  (dl-line  "TEXT_LABELS" 131.5 434.34 82.25 434.34)
  (dl-arrow "TEXT_LABELS" 295.0 434.34 (- xs 2.00) 434.34 2.0 0.65)
  (dl-line  "TEXT_LABELS" 295.0 434.34 (- xs 2.00) 434.34)

  ;; Native Associative Dimensions: 2300 | 2000 | 600 on DIMENSIONS (Cyan ACI 4)
  (dl-dim-h "GFC_DIM_75" x0 x1 413.38 413.38 403.50 "")
  (dl-dim-h "GFC_DIM_75" x1 x2 413.38 416.73 403.50 "")
  (dl-dim-h "GFC_DIM_75" x2 x3 416.73 416.73 403.50 "")

  ;; Symmetry Mark on SECTION_CENTER
  (dl-symmetry-mark xs 402.0 450.0 445.13)

  ;; View Title on VIEW_TITLES
  (dl-title-ul 205.0 392.2 4.20 "HALF PLAN SHOWING WEB REINF.DETAILS")
  (dl-title-ul 205.0 385.5 4.20 "OF LONGITUDINAL GIRDER")
  (dl-text "VIEW_TITLES" 205.0 380.0 2.65 "(SCALE 1:75)" 0.0 1 0 0.85)
)


;; ----------------------------------------------------------------------------
;; 5. VIEW 3: HALF PLAN SHOWING BOTTOM FLANGE REINF. (SCALE 1:75)
;; ----------------------------------------------------------------------------
(defun dl-draw-flange-plan ()
  (setq x0 73.58
        x1 (+ x0 (/ 2300.0 75.0))
        x2 (+ x1 (/ 2000.0 75.0))
        x3 (+ x2 (/ 1000.0 75.0))
        xs (+ x3 (/ 14450.0 75.0)))

  (dl-rect "CONCRETE" x0 350.90 xs 361.57)
  (dl-line "CONCRETE" x1 361.57 x2 358.23)
  (dl-line "CONCRETE" x2 358.23 xs 358.23)
  (dl-line "CONCRETE" x1 350.90 x2 354.24)
  (dl-line "CONCRETE" x2 354.24 xs 354.24)

  ;; Longitudinal bars on REBAR_MAIN (Red ACI 1)
  (dl-line "REBAR_MAIN" 74.25 360.89 (+ x2 8.00) 360.89)
  (dl-line "REBAR_MAIN" (- x2 8.00) 360.45 xs 360.45)
  (dl-line "REBAR_MAIN" 74.25 357.38 xs 357.38)
  (dl-line "REBAR_MAIN" 74.25 355.10 xs 355.10)
  (dl-line "REBAR_MAIN" 74.25 351.58 (+ x2 8.00) 351.58)
  (dl-line "REBAR_MAIN" (- x2 8.00) 352.02 xs 352.02)

  ;; Representative transverse bulb links on REBAR_STIRRUP (Magenta ACI 6)
  (dl-line "REBAR_STIRRUP" 109.56 351.32 109.56 361.15)
  (dl-line "REBAR_STIRRUP" 137.58 351.32 137.58 361.15)
  (dl-line "REBAR_STIRRUP" 177.97 351.32 177.97 361.15)

  ;; Bar-Mark Callouts strictly on BAR_LABELS (Yellow ACI 2)
  (dl-bm  94.04 367.09 3.35 "k1a")
  (dl-poly "BAR_LABELS" '((90.69 367.09) (88.35 367.09) (88.35 351.58)) nil)
  (dl-arrow "BAR_LABELS" 88.35 358.0 88.35 360.89 1.5 0.50)
  (dl-arrow "BAR_LABELS" 88.35 354.0 88.35 351.58 1.5 0.50)

  (dl-bm 112.54 365.91 3.35 "k1")
  (dl-poly "BAR_LABELS" '((115.89 365.91) (118.5 365.91) (124.5 360.45)) nil)

  (dl-bm 129.98 366.59 3.05 "j2")
  (dl-poly "BAR_LABELS" '((133.03 366.59) (135.09 366.59) (135.09 356.87) (137.58 356.87)) nil)

  (dl-bm 149.33 365.91 3.35 "k1a")
  (dl-poly "BAR_LABELS" '((145.98 365.91) (143.5 365.91) (137.8 360.89)) nil)

  (dl-bm 170.41 366.54 3.05 "j1")
  (dl-poly "BAR_LABELS" '((173.46 366.54) (175.51 366.54) (175.51 356.79) (177.97 356.79)) nil)

  (dl-bm 191.07 366.59 3.05 "g1")
  (dl-poly "BAR_LABELS" '((188.02 366.59) (185.5 366.59) (185.5 355.10)) nil)
  (dl-arrow "BAR_LABELS" 185.5 359.2 185.5 357.38 1.5 0.50)
  (dl-arrow "BAR_LABELS" 185.5 353.3 185.5 355.10 1.5 0.50)

  (dl-bm 212.03 366.67 3.35 "k1")
  (dl-poly "BAR_LABELS" '((208.68 366.67) (205.15 366.67) (205.15 352.02)) nil)
  (dl-arrow "BAR_LABELS" 205.15 358.0 205.15 360.45 1.5 0.50)
  (dl-arrow "BAR_LABELS" 205.15 354.5 205.15 352.02 1.5 0.50)

  (dl-bm  94.72 345.04 3.35 "j3")
  (dl-poly "BAR_LABELS" '((98.07 345.04) (100.96 345.04) (100.96 355.85) (109.56 355.85)) nil)

  ;; Native Associative Dimensions on DIMENSIONS (Cyan ACI 4)
  (dl-dim-h "GFC_DIM_75" (- x2 8.00) x2 350.90 350.90 345.80 "")
  (dl-dim-h "GFC_DIM_75" x2 (+ x2 8.00) 350.90 350.90 345.80 "")

  (dl-dim-h "GFC_DIM_75" x0 x1 350.90 350.90 337.31 "")
  (dl-dim-h "GFC_DIM_75" x1 x2 350.90 350.90 337.31 "")
  (dl-dim-h "GFC_DIM_75" x2 x3 350.90 350.90 337.31 "")
  (dl-dim-h "GFC_DIM_75" x3 xs 350.90 350.90 337.31 "")
  (dl-dim-h "GFC_DIM_75" x0 xs 337.31 337.31 331.72 "")

  ;; Symmetry Mark
  (dl-symmetry-mark xs 330.0 379.0 374.31)

  ;; View Title + Subtitle
  (dl-title-ul 205.0 315.8 4.20 "HALF PLAN SHOWING BOTTOM FLANGE")
  (dl-title-ul 205.0 309.1 4.20 "REINF. OF LONGITUDINAL GIRDER")
  (dl-text "TEXT_LABELS" 158.0 300.8 2.35 "(BAR MARK" 0.0 0 2 0.85)
  (dl-bm 178.5 300.82 2.80 "a1")
  (dl-text "TEXT_LABELS" 183.2 300.8 2.35 "," 0.0 0 2 0.85)
  (dl-bm 190.0 300.82 2.80 "a2")
  (dl-text "TEXT_LABELS" 195.8 300.8 2.35 "&" 0.0 0 2 0.85)
  (dl-bm 203.2 300.82 2.80 "a3")
  (dl-text "TEXT_LABELS" 208.2 300.8 2.35 "NOT SHOWN FOR CLARITY)" 0.0 0 2 0.85)
  (dl-text "VIEW_TITLES" 205.0 294.8 2.65 "(SCALE 1:75)" 0.0 1 0 0.85)
)


;; ----------------------------------------------------------------------------
;; 6. VIEW 4: DETAIL OF 8 DIA MESH TYPE 'm1' (SCALE 1:10)
;; ----------------------------------------------------------------------------
(defun dl-draw-mesh-m1 ()
  ;; 675 x 675 mm @ 1:10 -> 67.50 x 67.50 mm on REBAR_MESH (Gold ACI 40)
  (setq xL 100.84 xR 168.34 yB 173.10 yT 240.60 pitch 7.50 rad 3.75)

  (dl-rect "REBAR_MESH" xL yB xR yT)

  ;; Horizontal serpentine bar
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
  (dl-arc  "REBAR_MESH" (+ xL 1.8) (+ yB 1.8) 1.8 90.0 270.0)
  (dl-line "REBAR_MESH" (+ xL 1.8) (+ yB 3.6) (+ xL 5.8) (+ yB 3.6))
  (dl-arc  "REBAR_MESH" (+ xL 2.2) (- yT 2.2) 2.2 90.0 270.0)
  (dl-line "REBAR_MESH" (+ xL 2.2) (- yT 4.4) (+ xL 6.5) (- yT 4.4))
  (dl-line "REBAR_MESH" (+ xL 4.4) (- yT 2.2) (+ xL 4.4) (- yT 6.2))
  (dl-arc  "REBAR_MESH" (+ xL 2.2) (- yT 2.2) 2.2 0.0 180.0)

  ;; Vertical serpentine bar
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
  (dl-arc  "REBAR_MESH" (- xR 2.2) (- yT 2.2) 2.2 0.0 180.0)
  (dl-line "REBAR_MESH" (- xR 4.4) (- yT 2.2) (- xR 4.4) (- yT 6.2))

  ;; Native Associative Dimensions: 675 & 75 (TYP.) on DIMENSIONS (Cyan ACI 4)
  ;; Both 75 (TYP.) placed symmetrically near top-left matching Consultant!
  (dl-dim-h "GFC_DIM_10" xL xR yT yT 258.19 "")
  (dl-dim-h "GFC_DIM_10" (+ xL (* 2 pitch)) (+ xL (* 3 pitch)) yT yT 250.27 "75 (TYP.)")

  (dl-dim-v "GFC_DIM_10" yB yT xL xL 83.27 "")
  (dl-dim-v "GFC_DIM_10" (+ yB (* 6 pitch)) (+ yB (* 7 pitch)) xL xL 91.19 "75 (TYP.)")

  ;; Title under Mesh Detail on VIEW_TITLES & TEXT_LABELS
  (dl-title-ul 134.6 155.8 4.25 "DETAIL OF 8 %%c")
  (dl-title-ul 134.6 148.8 4.25 "MESH TYPE 'm1'")
  (dl-text "VIEW_TITLES" 134.6 143.0 2.65 "(SCALE-1:10)" 0.0 1 0 0.85)
  (dl-text "TEXT_LABELS" 134.6 138.5 2.50 "(IN TWO LAYERS ABOVE BEARING)" 0.0 1 0 0.85)
)


;; ----------------------------------------------------------------------------
;; 7. CROSS-SECTION GENERATOR AT SCALE 1:25 (SECTIONS A-A, B-B, C-C, D-D)
;; ----------------------------------------------------------------------------
(defun dl-draw-cross-section (cx yb mode sec-title d-mk e-mk a-mk j-mk)
  (setq hw
    (cond
      ((= mode "AA") 16.00)  ;; 800 mm solid end-block
      ((= mode "BB") 11.00)  ;; 550 mm mid-taper web
      (T              6.00)  ;; 300 mm I-web
    )
  )
  (setq y-tf-top (+ yb 100.03)
        y-tf-lip (+ yb 94.02)
        y-tf-web (- y-tf-lip (* (- 20.00 hw) (/ 3.98 14.00)))
        y-bulb-lip (+ yb 10.03)
        y-bulb-web (if (= mode "BB") (+ yb 13.00) (+ yb 16.00)))

  ;; 1. Concrete Outline on CONCRETE (Green ACI 3)
  (if (= mode "AA")
    (dl-poly "CONCRETE"
      (list
        (list (- cx 16.00) yb)
        (list (+ cx 16.00) yb)
        (list (+ cx 16.00) y-tf-web)
        (list (+ cx 20.00) y-tf-lip)
        (list (+ cx 20.00) y-tf-top)
        (list (- cx 20.00) y-tf-top)
        (list (- cx 20.00) y-tf-lip)
        (list (- cx 16.00) y-tf-web)
      )
      T
    )
    (dl-poly "CONCRETE"
      (list
        (list (- cx 16.00) yb)
        (list (+ cx 16.00) yb)
        (list (+ cx 16.00) y-bulb-lip)
        (list (+ cx hw)    y-bulb-web)
        (list (+ cx hw)    y-tf-web)
        (list (+ cx 20.00) y-tf-lip)
        (list (+ cx 20.00) y-tf-top)
        (list (- cx 20.00) y-tf-top)
        (list (- cx 20.00) y-tf-lip)
        (list (- cx hw)    y-tf-web)
        (list (- cx hw)    y-bulb-web)
        (list (- cx 16.00) y-bulb-lip)
      )
      T
    )
  )

  ;; 2. Top Flange Hairpin (d) + Projecting Deck Shear Loop (e) on REBAR_STIRRUP (Magenta ACI 6)
  (setq y-proj (+ yb 109.22))
  (dl-poly "REBAR_STIRRUP"
    (list
      (list (- cx 2.6)  (- y-tf-web 2.8))
      (list (+ cx 18.0) (+ y-tf-lip 1.3))
      (list (+ cx 18.0) y-proj)
      (list (- cx 18.0) y-proj)
      (list (- cx 18.0) (+ y-tf-lip 1.3))
      (list (+ cx 2.6)  (- y-tf-web 2.8))
    )
    nil
  )
  (dl-poly "REBAR_STIRRUP"
    (list
      (list (- cx 13.0) (- y-tf-lip 1.6))
      (list (- cx 18.6) (+ y-tf-lip 0.4))
      (list (- cx 18.6) (- y-tf-top 1.4))
      (list (+ cx 18.6) (- y-tf-top 1.4))
      (list (+ cx 18.6) (+ y-tf-lip 0.4))
      (list (+ cx 13.0) (- y-tf-lip 1.6))
    )
    nil
  )

  ;; 3. Main Vertical Web Stirrups (a3 / a2 / a1) on REBAR_STIRRUP (Magenta ACI 6)
  (setq y-st-bot (+ yb 3.01))
  (if (or (= mode "AA") (= mode "BB"))
    (progn
      (setq x-out (if (= mode "AA") 14.01 9.01))
      (setq x-in  4.68)
      (dl-rect "REBAR_STIRRUP" (- cx x-out) y-st-bot (+ cx x-out) y-proj)
      (dl-rect "REBAR_STIRRUP" (- cx x-in)  y-st-bot (+ cx x-in)  y-proj)
      (dl-line "REBAR_STIRRUP" (+ cx x-out) y-proj (+ cx (- x-out 1.8)) (- y-proj 1.8))
      (dl-line "REBAR_STIRRUP" (+ cx x-in)  y-proj (+ cx (- x-in  1.8)) (- y-proj 1.8))
    )
    (progn
      (dl-rect "REBAR_STIRRUP" (- cx 4.00) y-st-bot (+ cx 4.00) y-proj)
      (dl-line "REBAR_STIRRUP" (+ cx 4.00) y-proj (+ cx 2.30) (- y-proj 1.7))
    )
  )

  ;; 4. Bottom Bulb Splayed Confinement Link (j3/j2/j1) on REBAR_STIRRUP
  (if (/= mode "AA")
    (dl-poly "REBAR_STIRRUP"
      (list
        (list (- cx 2.6)   (+ yb 25.5))
        (list (- cx 2.6)   (+ yb 20.5))
        (list (+ cx 13.98) (+ yb 8.30))
        (list (+ cx 13.98) y-st-bot)
        (list (- cx 13.98) y-st-bot)
        (list (- cx 13.98) (+ yb 8.30))
        (list (+ cx 2.6)   (+ yb 20.5))
        (list (+ cx 2.6)   (+ yb 25.5))
      )
      nil
    )
  )

  ;; 5. Longitudinal Rebar Dots on REBAR_DOT (Yellow ACI 2) — Exact 1:1 Schedule Parity!
  ;; b1 = EXACT 10 NOS (5 left + 5 right across 1000mm top flange)
  (foreach dx '(-17.55 -14.60 -11.50 -8.10 -4.80 4.80 8.10 11.50 14.60 17.55)
    (dl-dot (+ cx dx) (- y-tf-top 1.95) 0.45)
  )
  ;; c1 = EXACT 2X5 NOS (5 left + 5 right along top-flange haunch soffit)
  (foreach dx '(-17.45 -15.65 -13.50 -9.98 -6.22 6.22 9.98 13.50 15.65 17.45)
    (setq yc (+ (+ y-tf-lip 0.95) (* (- (abs dx) 20.00) (/ 3.98 14.00))))
    (dl-dot (+ cx dx) yc 0.44)
  )
  ;; h1 (2X12 NOS outer face in AA/BB) & i1 (2X12 NOS inner/web face in AA..DD)
  (setq r 0)
  (while (< r 12)
    (setq yw (+ yb 27.76 (* r 5.44)))
    (if (or (= mode "AA") (= mode "BB"))
      (progn
        (setq xo (- (if (= mode "AA") 14.01 9.01) 0.45))
        (dl-dot (- cx xo) yw 0.42)
        (dl-dot (+ cx xo) yw 0.42)
        (dl-dot (- cx 4.22) yw 0.42)
        (dl-dot (+ cx 4.22) yw 0.42)
      )
      (progn
        (dl-dot (- cx 3.52) yw 0.42)
        (dl-dot (+ cx 3.52) yw 0.42)
      )
    )
    (setq r (1+ r))
  )

  ;; Lower k1a / k1 longitudinal bars (EXACT 2X6 NOS = 6 left + 6 right!) + 6-tick comb leaders
  (if (= mode "AA")
    (progn
      (setq k 0)
      (while (< k 6)
        (setq yk (+ yb 11.30 (* k 2.09)))
        (dl-dot (- cx 13.55) yk 0.42)
        (dl-dot (+ cx 13.55) yk 0.42)
        (dl-line "BAR_LABELS" (- cx 23.33) yk (- cx 13.55) yk)
        (dl-line "BAR_LABELS" (+ cx 13.55) yk (+ cx 23.33) yk)
        (setq k (1+ k))
      )
      (dl-line "BAR_LABELS" (- cx 23.33) (+ yb 11.30) (- cx 23.33) (+ yb 21.75))
      (dl-line "BAR_LABELS" (- cx 24.69) (+ yb 16.53) (- cx 23.33) (+ yb 16.53))
      (dl-bm (- cx 28.22) (+ yb 16.53) 3.50 "k1a")

      (dl-line "BAR_LABELS" (+ cx 23.33) (+ yb 11.30) (+ cx 23.33) (+ yb 21.75))
      (dl-line "BAR_LABELS" (+ cx 23.33) (+ yb 16.53) (+ cx 24.69) (+ yb 16.53))
      (dl-bm (+ cx 28.22) (+ yb 16.53) 3.50 "k1a")
    )
    (if (= mode "BB")
      (progn
        (setq k 0)
        (while (< k 6)
          (setq yk (+ yb 11.30 (* k 2.09)))
          (dl-dot (- cx 8.55) yk 0.42)
          (dl-dot (+ cx 8.55) yk 0.42)
          (dl-line "BAR_LABELS" (+ cx 8.55) yk (+ cx 18.33) yk)
          (setq k (1+ k))
        )
        (dl-line "BAR_LABELS" (+ cx 18.33) (+ yb 11.30) (+ cx 18.33) (+ yb 21.75))
        (dl-line "BAR_LABELS" (+ cx 18.33) (+ yb 16.53) (+ cx 19.70) (+ yb 16.53))
        (dl-bm (+ cx 23.23) (+ yb 16.53) 3.50 "k1a")
        (dl-text "BAR_LABELS" (+ cx 27.5) (+ yb 16.53) 2.55 "B/F" 0.0 0 2 0.85)
      )
      (progn
        ;; Section C-C & D-D: EXACT 6 k1 bars per side (3 neck + 3 bulb slope) all connected to comb!
        (foreach kpt '((3.52 21.50) (3.52 19.00) (3.52 16.50) (6.20 13.80) (9.60 11.20) (13.00 8.60))
          (dl-dot (- cx (car kpt)) (+ yb (cadr kpt)) 0.42)
          (dl-dot (+ cx (car kpt)) (+ yb (cadr kpt)) 0.42)
          (dl-line "BAR_LABELS" (+ cx (car kpt)) (+ yb (cadr kpt)) (+ cx 15.20) (+ yb (cadr kpt)))
        )
        (dl-line "BAR_LABELS" (+ cx 15.20) (+ yb 8.60)  (+ cx 15.20) (+ yb 21.50))
        (dl-line "BAR_LABELS" (+ cx 15.20) (+ yb 15.50) (+ cx 16.80) (+ yb 15.50))
        (dl-bm (+ cx 20.30) (+ yb 15.50) 3.50 "k1")
        (dl-text "BAR_LABELS" (+ cx 24.6) (+ yb 15.50) 2.55 "B/F" 0.0 0 2 0.85)
      )
    )
  )

  ;; g1 (6 NOS 16 dia along bottom soffit) + bottom comb leader on BAR_LABELS
  (setq gx-list '(-13.20 -8.00 -3.05 3.10 8.50 13.00))
  (foreach dx gx-list
    (dl-dot (+ cx dx) (+ yb 3.45) 0.48)
    (dl-line "BAR_LABELS" (+ cx dx) (+ yb 3.45) (+ cx dx) (- yb 6.98))
  )
  (dl-line "BAR_LABELS" (- cx 13.20) (- yb 6.98) (+ cx 23.25) (- yb 6.98))
  (dl-bm (+ cx 26.80) (- yb 6.98) 3.50 "g1")

  ;; 6. Section Callout Bubbles & Mini Pullout Icons on BAR_LABELS (Yellow ACI 2)
  (dl-line "BAR_LABELS" (- cx 17.55) (- y-tf-top 1.4) (- cx 17.55) (+ yb 123.3))
  (dl-line "BAR_LABELS" (+ cx 17.55) (- y-tf-top 1.4) (+ cx 17.55) (+ yb 123.3))
  (dl-line "BAR_LABELS" (- cx 17.55) (+ yb 122.1) (+ cx 17.55) (+ yb 122.1))
  (dl-arrow "BAR_LABELS" (- cx 14.0) (+ yb 122.1) (- cx 17.55) (+ yb 122.1) 2.0 0.65)
  (dl-arrow "BAR_LABELS" (+ cx 14.0) (+ yb 122.1) (+ cx 17.55) (+ yb 122.1) 2.0 0.65)
  (dl-line "BAR_LABELS" cx (+ yb 122.1) cx (+ yb 125.8))
  (dl-bm cx (+ yb 128.6) 2.80 "b1")

  (dl-poly "BAR_LABELS" (list (list (- cx 11.7) (- y-tf-top 1.4)) (list (- cx 11.7) (+ yb 118.45)) (list (- cx 8.85) (+ yb 118.45))) nil)
  (dl-arrow "BAR_LABELS" (- cx 11.7) (+ yb 102.0) (- cx 11.7) (- y-tf-top 1.4) 1.8 0.58)
  (dl-bm (- cx 6.05) (+ yb 118.45) 2.80 d-mk)
  (dl-poly "BAR_LABELS"
    (list
      (list (- cx 0.2) (+ yb 117.6))
      (list (- cx 2.4) (+ yb 118.3))
      (list (- cx 2.4) (+ yb 118.9))
      (list (+ cx 6.1) (+ yb 118.9))
      (list (+ cx 6.1) (+ yb 118.3))
      (list (+ cx 3.9) (+ yb 117.6))
    )
    nil
  )

  (dl-line "BAR_LABELS" (+ cx 18.0) (+ yb 107.55) (+ cx 26.0) (+ yb 107.55))
  (dl-arrow "BAR_LABELS" (+ cx 22.0) (+ yb 107.55) (+ cx 18.0) (+ yb 107.55) 1.8 0.58)
  (dl-bm (+ cx 28.80) (+ yb 107.55) 2.80 e-mk)
  (dl-poly "BAR_LABELS"
    (list
      (list (+ cx 26.2) (+ yb 100.6))
      (list (+ cx 28.0) (+ yb 100.6))
      (list (+ cx 28.0) (+ yb 101.4))
      (list (+ cx 33.0) (+ yb 103.0))
      (list (+ cx 33.0) (+ yb 105.6))
      (list (+ cx 24.4) (+ yb 105.6))
      (list (+ cx 24.4) (+ yb 103.0))
      (list (+ cx 29.4) (+ yb 101.4))
      (list (+ cx 29.4) (+ yb 100.6))
      (list (+ cx 31.2) (+ yb 100.6))
    )
    nil
  )

  ;; 5-Tick Haunch Comb Leader connecting ALL 5 right-side 'c1' bars (2X5 NOS) to (c1)!
  (foreach dx '(6.22 9.98 13.50 15.65 17.45)
    (setq yc (+ (+ y-tf-lip 0.95) (* (- dx 20.00) (/ 3.98 14.00))))
    (dl-line "BAR_LABELS" (+ cx dx) yc (+ cx dx) (- yc 2.6))
  )
  (dl-poly "BAR_LABELS"
    (list
      (list (+ cx 6.22)  (- (+ (+ y-tf-lip 0.95) (* (- 6.22 20.00) (/ 3.98 14.00))) 2.6))
      (list (+ cx 17.45) (- (+ (+ y-tf-lip 0.95) (* (- 17.45 20.00) (/ 3.98 14.00))) 2.6))
      (list (+ cx 21.80) (+ yb 91.8))
    )
    nil
  )
  (dl-bm (+ cx 24.60) (+ yb 91.8) 2.80 "c1")
  (if (= mode "BB")
    (dl-text "BAR_LABELS" (+ cx 28.4) (+ yb 91.8) 2.50 "B/F" 0.0 0 2 0.85)
  )

  (if (or (= mode "AA") (= mode "BB"))
    (progn
      (setq xo-a (if (= mode "AA") 14.01 9.01))
      (dl-line "BAR_LABELS" (- cx xo-a) (+ yb 40.5) (+ cx xo-a) (+ yb 44.2))
      (dl-line "BAR_LABELS" (- cx 4.68) (+ yb 34.5) (+ cx 4.68) (+ yb 36.8))
      (dl-poly "BAR_LABELS" (list (list (+ cx 8.7) (+ yb 43.3)) (list (+ cx 8.7) (+ yb 30.1)) (list (+ cx 20.5) (+ yb 30.1))) nil)
      (dl-poly "BAR_LABELS" (list (list cx (+ yb 35.6)) (list cx (+ yb 30.1))) nil)
      (dl-bm (+ cx 24.05) (+ yb 30.1) 3.50 a-mk)
    )
    (progn
      (dl-line "BAR_LABELS" (- cx 4.00) (+ yb 46.2) (+ cx 4.00) (+ yb 47.1))
      (dl-poly "BAR_LABELS" (list (list cx (+ yb 46.65)) (list cx (+ yb 41.55)) (list (+ cx 17.85) (+ yb 41.55))) nil)
      (dl-bm (+ cx 21.38) (+ yb 41.55) 3.50 a-mk)
    )
  )

  (if (/= mode "AA")
    (progn
      (dl-line "BAR_LABELS" (- cx 13.98) (+ yb 5.67) (- cx 20.95) (+ yb 5.67))
      (dl-arrow "BAR_LABELS" (- cx 17.5) (+ yb 5.67) (- cx 13.98) (+ yb 5.67) 1.7 0.55)
      (dl-bm (- cx 24.48) (+ yb 5.67) 3.50 j-mk)
    )
  )

  ;; Left-side vertical range brackets on TEXT_LABELS + Bar-Mark bubbles on BAR_LABELS
  (if (or (= mode "AA") (= mode "BB"))
    (progn
      (setq xo-h (- (if (= mode "AA") 14.01 9.01) 0.45))
      (dl-line "TEXT_LABELS" (- cx 4.22) (+ yb 27.76) (- cx 22.0) (+ yb 27.76))
      (dl-line "TEXT_LABELS" (- cx 4.22) (+ yb 91.98) (- cx 22.0) (+ yb 91.98))
      (dl-range-v "TEXT_LABELS" (+ yb 27.76) (+ yb 91.98) (- cx 22.0) (- cx 23.8))
      (dl-bm (- cx 27.1) (+ yb 35.8) 2.80 "i1")
      (dl-text "TEXT_LABELS" (- cx 26.2) (+ yb 40.2) 2.45 "BOTH INNER FACE" 90.0 0 0 0.85)

      (dl-line "TEXT_LABELS" (- cx xo-h) (+ yb 27.76) (- cx 32.5) (+ yb 27.76))
      (dl-line "TEXT_LABELS" (- cx xo-h) (+ yb 91.98) (- cx 32.5) (+ yb 91.98))
      (dl-range-v "TEXT_LABELS" (+ yb 27.76) (+ yb 91.98) (- cx 32.5) (- cx 34.2))
      (dl-bm (- cx 37.5) (+ yb 35.8) 2.80 "h1")
      (dl-text "TEXT_LABELS" (- cx 36.6) (+ yb 40.2) 2.45 "BOTH OUTER FACE" 90.0 0 0 0.85)
    )
    (progn
      (dl-line "TEXT_LABELS" (- cx 3.52) (+ yb 27.76) (- cx 13.5) (+ yb 27.76))
      (dl-line "TEXT_LABELS" (- cx 3.52) (+ yb 87.58) (- cx 13.5) (+ yb 87.58))
      (dl-range-v "TEXT_LABELS" (+ yb 27.76) (+ yb 87.58) (- cx 13.5) (- cx 15.1))
      (dl-bm (- cx 18.1) (+ yb 42.1) 2.80 "i1")
      (dl-text "TEXT_LABELS" (- cx 17.2) (+ yb 46.5) 2.45 "BOTH FACE" 90.0 0 0 0.85)
    )
  )

  ;; Section Title & Scale on VIEW_TITLES (Yellow ACI 2)
  (dl-title-ul cx (- yb 20.8) 4.25 sec-title)
  (dl-text "VIEW_TITLES" cx (- yb 26.2) 2.65 "(SCALE 1:25)" 0.0 1 0 0.85)
)


;; ----------------------------------------------------------------------------
;; 8. SCHEDULE OF BEAM REINFORCEMENT (GRID=CYAN, TEXT=WHITE, SHAPES=RED, MARKS=YELLOW)
;; ----------------------------------------------------------------------------
(defun dl-draw-schedule ()
  (setq x0 689.65 x1 701.67 x2 721.66 x3 750.95 x4 796.71)
  (dl-title-ul-on "VIEW_TITLES" 743.0 568.5 3.45 "SCHEDULE OF BEAM REINFORCEMENT")

  ;; Grid on SCHEDULE_GRID (Cyan ACI 4)
  (dl-rect "SCHEDULE_GRID" x0 342.60 x4 564.81)
  (dl-line "SCHEDULE_GRID" x1 342.60 x1 564.81)
  (dl-line "SCHEDULE_GRID" x2 555.29 x2 564.81)
  (dl-line "SCHEDULE_GRID" x2 342.60 x2 521.76)
  (dl-line "SCHEDULE_GRID" x3 342.60 x3 564.81)

  (dl-line "SCHEDULE_GRID" x0 555.29 x4 555.29)
  (dl-text "SCHEDULE_TEXT" 695.66 561.2 2.15 "BAR"  0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 695.66 557.6 2.15 "MKD." 0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 711.66 561.4 2.10 "DIA OF BAR" 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 711.66 557.6 2.10 "(mm)"       0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 736.30 561.4 2.10 "SPACINGS/NOS." 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 736.30 557.6 2.10 "(mm)"          0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 773.83 559.8 2.25 "SHAPE" 0.0 1 2 0.85)

  (foreach yr '(545.13 534.97 521.76 508.59 497.04 484.80 473.20 461.52 450.51 437.35 426.64 417.28 407.97 399.03 388.20 376.98 365.72 354.16)
    (dl-line "SCHEDULE_GRID" x0 yr x4 yr)
  )

  ;; Row 1: a1 (2L closed stirrup)
  (dl-bm 695.68 550.2 3.05 "a1")
  (dl-text "SCHEDULE_TEXT"   706.5 551.7 2.20 "2L 12%%c STIRRUP" 0.0 0 2 0.84)
  (dl-text "SCHEDULE_TEXT"   706.5 548.1 2.20 "@ 150 C/C"        0.0 0 2 0.84)
  (dl-rect "SCHEDULE_SHAPES" 770.2 546.5 775.0 554.0)
  (dl-line "SCHEDULE_SHAPES" 775.0 554.0 773.8 552.8)

  ;; Row 2: a2 (clean closed 2L stirrup + underlined VARYING — zero spurious grid slash!)
  (dl-bm 695.68 540.0 3.05 "a2")
  (dl-text "SCHEDULE_TEXT"   706.5 541.7 2.20 "2L 12%%c STIRRUP" 0.0 0 2 0.84)
  (dl-text "SCHEDULE_TEXT"   706.5 538.1 2.20 "@ 100 C/C"        0.0 0 2 0.84)
  (dl-rect "SCHEDULE_SHAPES" 770.2 536.3 775.0 543.8)
  (dl-line "SCHEDULE_SHAPES" 775.0 543.8 773.8 542.6)
  (dl-text "SCHEDULE_TEXT"   780.0 541.2 2.05 "VARYING" 0.0 0 2 0.84)
  (dl-line "SCHEDULE_TEXT"   779.8 539.7 791.8 539.7)

  ;; Row 3: a3 (concentric 4L stirrup + SIZE VARYING)
  (dl-bm 695.68 528.6 3.05 "a3")
  (dl-text "SCHEDULE_TEXT"   706.5 530.3 2.20 "4L 12%%c STIRRUP" 0.0 0 2 0.84)
  (dl-text "SCHEDULE_TEXT"   706.5 526.7 2.20 "@ 100 C/C"        0.0 0 2 0.84)
  (dl-rect "SCHEDULE_SHAPES" 766.8 524.2 774.2 532.2)
  (dl-rect "SCHEDULE_SHAPES" 769.0 524.2 772.0 532.2)
  (dl-line "SCHEDULE_SHAPES" 774.2 532.2 773.2 531.2)
  (dl-line "SCHEDULE_SHAPES" 772.0 532.2 771.0 531.2)
  (dl-text "SCHEDULE_TEXT"   775.4 528.2 1.95 "SIZE VARYING" 0.0 0 2 0.80)

  ;; Row 4: b1
  (dl-bm 695.68 515.39 3.05 "b1")
  (dl-text "SCHEDULE_TEXT"   711.6 515.39 2.25 "12"     0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT"   735.5 515.39 2.25 "10 NOS" 0.0 1 2 0.85)
  (dl-line "SCHEDULE_SHAPES" 759.0 515.66 781.0 515.66)

  ;; Row 5: c1
  (dl-bm 695.68 502.8 3.05 "c1")
  (dl-text "SCHEDULE_TEXT"   711.6 502.8 2.25 "10"      0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT"   735.5 502.8 2.25 "2X5 NOS" 0.0 1 2 0.85)
  (dl-line "SCHEDULE_SHAPES" 759.0 503.68 781.0 503.68)

  ;; Rows 6..8: d1, d2, d3
  (foreach row '((490.9 "d1" "200 C/C") (479.0 "d2" "150 C/C") (467.4 "d3" "100 C/C"))
    (setq ym (car row) mk (cadr row) sp (caddr row))
    (dl-bm 695.68 ym 3.05 mk)
    (dl-text "SCHEDULE_TEXT" 711.6 ym 2.25 "10" 0.0 1 2 0.85)
    (dl-text "SCHEDULE_TEXT" 735.5 ym 2.25 sp   0.0 1 2 0.85)
    (dl-poly "SCHEDULE_SHAPES"
      (list
        (list 764.5 (- ym 1.4))
        (list 761.0 (- ym 0.4))
        (list 761.0 (+ ym 1.6))
        (list 776.2 (+ ym 1.6))
        (list 776.2 (- ym 0.4))
        (list 772.7 (- ym 1.4))
      )
      nil
    )
  )

  ;; Rows 9..11: e1, e2, e3 (WITH outward horizontal 150 bottom feet matching Consultant!)
  (foreach row '((456.0 "e1" "200 C/C") (444.0 "e2" "150 C/C") (432.0 "e3" "100 C/C"))
    (setq ym (car row) mk (cadr row) sp (caddr row))
    (dl-bm 695.68 ym 3.05 mk)
    (dl-text "SCHEDULE_TEXT" 711.6 ym 2.25 "12" 0.0 1 2 0.85)
    (dl-text "SCHEDULE_TEXT" 735.5 (+ ym 0.6) 2.25 sp 0.0 1 2 0.85)
    (dl-poly "SCHEDULE_SHAPES"
      (list
        (list 764.6 (- ym 4.8))
        (list 766.8 (- ym 4.8))
        (list 766.8 (- ym 3.6))
        (list 772.2 (- ym 1.2))
        (list 772.2 (+ ym 4.2))
        (list 764.4 (+ ym 4.2))
        (list 764.4 (- ym 1.2))
        (list 769.8 (- ym 3.6))
        (list 769.8 (- ym 4.8))
        (list 772.0 (- ym 4.8))
      )
      nil
    )
    (dl-text "SCHEDULE_TEXT" 774.2 (- ym 3.8) 2.10 "150" 0.0 0 2 0.84)
  )

  ;; Row 12: g1
  (dl-bm 695.68 421.87 3.05 "g1")
  (dl-text "SCHEDULE_TEXT"   711.6 421.87 2.25 "16"     0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT"   735.5 421.87 2.25 "6 NOS." 0.0 1 2 0.85)
  (dl-line "SCHEDULE_SHAPES" 757.5 422.20 779.5 422.20)

  ;; Row 13: h1
  (dl-bm 695.68 412.60 3.05 "h1")
  (dl-text "SCHEDULE_TEXT"   711.6 412.4 2.25 "12"          0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT"   735.8 414.4 2.10 "2X12 NOS"    0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT"   735.8 410.5 2.10 "(EQ. SPACE)" 0.0 1 2 0.82)
  (dl-poly "SCHEDULE_SHAPES" '((758.4 414.2) (757.0 414.2) (757.0 410.8) (765.0 410.8) (772.8 412.0) (781.6 412.0)) nil)

  ;; Row 14: i1
  (dl-bm 695.68 403.60 3.05 "i1")
  (dl-text "SCHEDULE_TEXT"   711.6 403.6 2.25 "10"          0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT"   735.8 405.5 2.10 "2X12 NOS"    0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT"   735.8 401.6 2.10 "(EQ. SPACE)" 0.0 1 2 0.82)
  (dl-line "SCHEDULE_SHAPES" 758.1 403.50 780.2 403.50)

  ;; Rows 15..17: j1, j2, j3 (WITH outward horizontal 150 top hooks matching Consultant!)
  (foreach row '((393.6 "j1" "200 C/C PLACED" "a1")
                 (382.6 "j2" "150 C/C PLACED" "a2")
                 (371.3 "j3" "100 C/C PLACED" "a3"))
    (setq ym (car row) mk (cadr row) sp (caddr row) amk (cadddr row))
    (dl-bm 695.68 (+ ym 0.8) 3.05 mk)
    (dl-text "SCHEDULE_TEXT" 711.6 ym 2.25 "10" 0.0 1 2 0.85)
    (dl-text "SCHEDULE_TEXT" 736.0 (+ ym 3.6) 1.98 sp              0.0 1 2 0.80)
    (dl-text "SCHEDULE_TEXT" 736.0 (+ ym 0.7) 1.98 "WITH ALT. BAR" 0.0 1 2 0.80)
    (dl-bm 733.5 (- ym 2.7) 2.00 amk)
    (dl-poly "SCHEDULE_SHAPES"
      (list
        (list 765.3 (+ ym 4.5))
        (list 767.4 (+ ym 4.5))
        (list 767.4 (+ ym 3.1))
        (list 772.9 (+ ym 0.3))
        (list 772.9 (- ym 4.2))
        (list 765.0 (- ym 4.2))
        (list 765.0 (+ ym 0.3))
        (list 770.5 (+ ym 3.1))
        (list 770.5 (+ ym 4.5))
        (list 772.6 (+ ym 4.5))
      )
      nil
    )
    (dl-text "SCHEDULE_TEXT" 773.8 (+ ym 3.4) 2.10 "150" 0.0 0 2 0.84)
  )

  ;; Row 18: k1
  (dl-bm 695.68 359.8 3.05 "k1")
  (dl-text "SCHEDULE_TEXT"   711.6 359.8 2.25 "10"       0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT"   735.5 359.8 2.25 "2X6 NOS." 0.0 1 2 0.85)
  (dl-line "SCHEDULE_SHAPES" 759.5 359.8 781.5 359.8)

  ;; Row 19: k1a
  (dl-bm 695.68 348.2 3.15 "k1a")
  (dl-text "SCHEDULE_TEXT"   711.6 348.2 2.25 "10"       0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT"   735.5 348.2 2.25 "2X6 NOS." 0.0 1 2 0.85)
  (dl-line "SCHEDULE_SHAPES" 759.5 348.2 781.5 348.2)
)


;; ----------------------------------------------------------------------------
;; 9. NOTES:- (100% ON NOTES LAYER - WHITE ACI 7)
;; ----------------------------------------------------------------------------
(defun dl-draw-notes ()
  (setq xn 674.0 yn 308.0)
  (dl-text "NOTES" xn yn 3.95 "NOTES:-" 0.0 0 0 0.90)
  (dl-line "NOTES" xn (- yn 1.1) (+ xn 29.0) (- yn 1.1))

  (setq notes-list
    (list
      '(0.0  "1. ALL DIMENSIONS ARE IN MILLIMETERS UNLESS OTHERWISE SPECIFIED.")
      '(0.0  "2. DIMENSIONS ARE NOT TO BE SCALED. ONLY WRITTEN DIMENSIONS")
      '(4.2  "SHALL BE FOLLOWED.")
      '(0.0  "3. GRADE OF CONCRETE IN VARIOUS COMPONENTS SHALL BE AS FOLLOWS.")
      '(4.2  "a)  PSC GIRDER ----------------------------------- M40")
      '(4.2  "b)  DECK SLAB/CRASH BARRIER-------------------- M40")
      '(4.2  "c)  END DIAPHRAGM--------------------------------- M40")
      '(0.0  "4. ALL REINFORCEMENT BARS SHALL BE H.Y.S.D. BARS")
      '(4.2  "GRADE DESIGNATION Fe-415 CONFORMING TO IS:1786.")
      '(0.0  "5. CLEAR COVER TO OUTERMOST STEEL IS 40mm.")
      '(0.0  "6. THE REINFORCEMENT OF CRASH BARRIER SHALL BE")
      '(4.2  "ANCHORED INTO THE DECK SLAB BEFORE CASTING IT.")
      '(0.0  "7. LAP LENGTH SHALL BE 56 TIMES OF DIA OF BAR.")
      '(0.0  "8. LAP LENGTH SHALL PROVIDED IN STAGGERED MANNER AND NOT")
      '(4.2  "MORE THAN 50% OF THE TOTAL AREA OF REINFORCEMENT")
      '(4.2  "SHALL BE LAPPED AT ANY LOCATION.")
      '(0.0  "9. ANCHORAGE LENGTH OF REINF. BARS SHALL BE 35xDIA OF BAR.")
      '(0.0  "10. THIS DRAWING SHALL BE READ IN CONJUNCTION")
      '(4.2  "WITH THE FOLLOWING DRAWINGS.")
      '(4.2  "i)  GENERAL ARRANGEMENT DRAWING")
      '(8.4  "DRG. No.--------------------")
      '(4.2  "ii) DIMENSION DETAILS OF SUPERSTRUCTURE")
      '(8.4  "DRG. No. -------------------")
      '(4.2  "iii) DETAILS OF END BLOCK AND ANCHORAGE")
      '(8.4  "DRG. No.--------------------")
      '(4.2  "iv) REINFORCEMENT DETAILS OF CROSS GIRDER.")
      '(8.4  "DRG. No.--------------------")
      '(4.2  "v) REINFORCEMENT DETAILS OF DECK SLAB.")
      '(8.4  "DRG. No.--------------------")
    )
  )
  (setq cur-y (- yn 6.2))
  (foreach item notes-list
    (dl-text "NOTES" (+ xn (car item)) cur-y 2.12 (cadr item) 0.0 0 0 0.81)
    (setq cur-y (- cur-y 3.60))
  )
)


;; ----------------------------------------------------------------------------
;; 10. A1 SHEET BORDER, REVISION TABLE & DESIGN LINE TITLE BLOCK
;; ----------------------------------------------------------------------------
(defun dl-draw-border-and-titleblock ()
  ;; Outer A1 sheet border on BORDER (White ACI 7, 0.35 mm)
  (dl-rect "BORDER" 0.55 5.21 839.13 590.50)
  (dl-line "BORDER" 0.55 49.23 839.13 49.23)

  ;; Internal grid on TITLEBLOCK (Grey ACI 8, 0.20 mm)
  (foreach xv '(10.08 31.33 112.48 209.93 310.60 436.08 597.32 635.42 686.99 717.42)
    (dl-line "TITLEBLOCK" xv 5.21 xv 49.23)
  )

  ;; 1. Revision Table
  (foreach yr '(10.12 15.71 21.29 26.88 32.47 38.06 43.65)
    (dl-line "TITLEBLOCK" 0.55 yr 112.48 yr)
  )
  (dl-text "TITLEBLOCK_TEXT"  5.31 7.66 2.2 "REV"  0.0 1 2 0.82)
  (dl-text "TITLEBLOCK_TEXT" 20.70 7.66 2.2 "DATE" 0.0 1 2 0.82)
  (dl-text "TITLEBLOCK_TEXT" 71.90 7.66 2.2 "DESCRIPTION OF REVISIONS" 0.0 1 2 0.82)

  ;; 2. CLIENT / AUTHORITY
  (dl-text "TITLEBLOCK_TEXT" 115.2 44.5 2.25 "CLIENT / AUTHORITY :"   0.0 0 0 0.84)
  (dl-text "TITLEBLOCK_TEXT" 149.0 31.2 2.85 "EXECUTIVE ENGINEER"     0.0 0 0 0.86)
  (dl-text "TITLEBLOCK_TEXT" 149.0 25.3 2.85 "PWD R&B DIVISION KATRA" 0.0 0 0 0.86)
  (dl-text "TITLEBLOCK_TEXT" 149.0 19.4 2.85 "JAMMU"                  0.0 0 0 0.86)

  ;; 3. PROJECT
  (dl-text "TITLEBLOCK_TEXT" 212.5 44.5 2.25 "PROJECT :" 0.0 0 0 0.84)
  (dl-text "TITLEBLOCK_TEXT" 214.8 33.4 2.50 "CONSTRUCTION OF 45 m SPAN PSC I-GIRDER"  0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 214.8 27.9 2.50 "DOUBLE LANE STANDALONE BRIDGE NEAR"      0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 214.8 22.5 2.50 "UPGRADATION OF ROAD OF KOTLI TO SHIKARI" 0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 214.8 17.1 2.50 "Km 6th RD 925-975"                       0.0 0 0 0.82)

  ;; 4. CONSULTANT + Vector Emblem on CONSULTANT_LOGO (Azure Blue ACI 140)
  (dl-text "TITLEBLOCK_TEXT" 313.5 44.5 2.25 "CONSULTANT :" 0.0 0 0 0.84)
  (dl-solid3 "CONSULTANT_LOGO" 331.0 36.2 327.2 28.5 330.3 29.5)
  (dl-solid3 "CONSULTANT_LOGO" 331.0 36.2 334.8 28.5 331.7 29.5)
  (dl-poly   "CONSULTANT_LOGO" '((324.5 30.2) (331.0 25.8) (337.5 30.2) (335.8 31.3) (331.0 28.0) (326.2 31.3)) T)
  (dl-text   "CONSULTANT_LOGO" 331.0 21.8 3.0  "DESIGN LINE"          0.0 1 0 0.85)
  (dl-text   "CONSULTANT_LOGO" 331.0 18.5 1.75 "CONSULTANCY SERVICES" 0.0 1 0 0.82)

  (dl-text "TITLEBLOCK_TEXT" 351.0 32.6 2.70 "DESIGN LINE CONSULTANCY SERVICES"         0.0 0 0 0.84)
  (dl-text "TITLEBLOCK_TEXT" 351.0 27.4 2.35 "SCO 752-754 , 7TH FLOOR ,SATYA THE HIVE," 0.0 0 0 0.80)
  (dl-text "TITLEBLOCK_TEXT" 351.0 22.7 2.35 "SECTOR 102, GURUGRAM-122505"              0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 351.0 18.0 2.35 "MB.   09818438983"                        0.0 0 0 0.82)

  ;; 5. DRAWN / DESIGNED / CHECKED / APPROVED / DATE
  (foreach yr '(14.01 22.82 31.62 40.43)
    (dl-line "TITLEBLOCK" 597.32 yr 686.99 yr)
  )
  (dl-text "TITLEBLOCK_TEXT" 601.5 44.8 2.45 "DRAWN BY"      0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 661.2 44.8 2.85 "ALI"           0.0 1 2 0.86)
  (dl-text "TITLEBLOCK_TEXT" 601.5 36.0 2.45 "DESIGNED BY"   0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 661.2 36.0 2.85 "HT"            0.0 1 2 0.86)
  (dl-text "TITLEBLOCK_TEXT" 601.5 27.2 2.45 "CHECKED BY"    0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 661.2 27.2 2.85 "AK"            0.0 1 2 0.86)
  (dl-text "TITLEBLOCK_TEXT" 601.5 18.4 2.45 "APPROVED BY"   0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 661.2 18.4 2.85 "AK"            0.0 1 2 0.86)
  (dl-text "TITLEBLOCK_TEXT" 601.5  9.6 2.45 "DATE:"         0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 661.2  9.6 2.65 "NOVEMBER 2026" 0.0 1 2 0.84)

  ;; 6. STATUS / TITLE / DRG. NO.
  (dl-line "TITLEBLOCK" 686.99 36.41 839.13 36.41)
  (dl-line "TITLEBLOCK" 686.99 19.64 839.13 19.64)

  (dl-text "TITLEBLOCK_TEXT" 689.5 42.5 2.85 "STATUS   :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 778.0 42.5 3.55 "REASI J&K"  0.0 1 2 0.88)

  (dl-text "TITLEBLOCK_TEXT" 689.5 28.0 2.85 "TITLE     :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 778.0 32.8 2.65 "REINFORCEMENT DETAILS OF 45.000"            0.0 1 2 0.82)
  (dl-text "TITLEBLOCK_TEXT" 778.0 27.6 2.65 "L-GIRDER FOR ------------------------------" 0.0 1 2 0.82)
  (dl-text "TITLEBLOCK_TEXT" 778.0 22.4 2.65 "(SPAN 1x45.0m)"                             0.0 1 2 0.84)

  (dl-text "TITLEBLOCK_TEXT" 689.5 12.4 2.85 "DRG. NO. :"      0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 778.0 12.4 3.00 "---------------" 0.0 1 2 0.85)
)


;; ----------------------------------------------------------------------------
;; 11. MASTER COMMANDS: LGIRDER  &  DLSD  (WITH SAFE ERROR HANDLER)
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
    (if (and msg (not (wcmatch (strcase msg) "*BREAK*,*CANCEL*,*EXIT*")))
      (princ (strcat "\n[Design Line Error]: " msg))
    )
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

  (princ "\n[Design Line] Setting up 21 colored layers & native metric DimStyles...")
  (dl-setup-layers-and-styles)

  (princ "\n[Design Line] Drawing 45.000m PSC L-Girder Reinforcement Details...")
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
  (princ "\n[Design Line] SUCCESS! 21 Colored Layers + Native Dimensions generated.")
  (princ)
)

(defun c:DLSD () (c:LGIRDER))

(princ "\n======================================================================")
(princ "\n DESIGN LINE AutoLISP Loaded (21 Colored Layers + Native Dimensions)")
(princ "\n Type  LGIRDER  (or  DLSD ) and press ENTER to generate the drawing.")

;;; --- Zero-Click AutoCAD Vector PDF Plotter (Type PDFNOW or PDFCOLOR) ---
(vl-load-com)
(setq *DL_ACTIVE_SHEET* "S06_RF_DETAILS_OF_L_GIRDER")
(defun dl:silent-plot-pdf (ctb_name suffix / old_fd old_cd old_ce old_bg *error* out_dir base_name out_pdf ts)
  (setq old_fd (getvar "FILEDIA")
        old_cd (getvar "CMDDIA")
        old_ce (getvar "CMDECHO")
        old_bg (getvar "BACKGROUNDPLOT"))
  (defun *error* (msg)
    (if old_fd (setvar "FILEDIA" old_fd))
    (if old_cd (setvar "CMDDIA" old_cd))
    (if old_ce (setvar "CMDECHO" old_ce))
    (if old_bg (setvar "BACKGROUNDPLOT" old_bg))
    (princ))
  (setvar "CMDECHO" 0)
  (setvar "FILEDIA" 0)
  (setvar "CMDDIA" 0)
  (setvar "BACKGROUNDPLOT" 0)
  (if (= (getvar "TILEMODE") 0) (setvar "TILEMODE" 1))
  (setq out_dir "C:/Users/LAPTOP PC/Downloads/PSC_45m_Complete_15_AutoLISP_Drawings/05_AutoCAD_Direct_PDFs")
  (vl-mkdir "C:/Users/LAPTOP PC/Downloads/PSC_45m_Complete_15_AutoLISP_Drawings")
  (vl-mkdir out_dir)
  (setq base_name (if (and (boundp '*DL_ACTIVE_SHEET*) *DL_ACTIVE_SHEET*) *DL_ACTIVE_SHEET* (vl-filename-base (getvar "DWGNAME"))))
  (setq out_pdf (strcat out_dir "/" base_name suffix ".pdf"))
  (if (findfile out_pdf)
    (if (not (vl-file-delete out_pdf))
      (progn
        (setq ts (rtos (* 1000000.0 (rem (getvar "CDATE") 1.0)) 2 0))
        (setq out_pdf (strcat out_dir "/" base_name suffix "_" ts ".pdf")))))
  (command "_.ZOOM" "_E")
  (command "_.-PLOT" "_Y" "Model" "DWG To PDF.pc3" "ISO full bleed A1 (841.00 x 594.00 MM)" "_M" "_L" "_N" "_E" "_F" "_C" "_Y" ctb_name "_Y" "_A" out_pdf "_N" "_Y")
  (setvar "FILEDIA" old_fd)
  (setvar "CMDDIA" old_cd)
  (setvar "BACKGROUNDPLOT" old_bg)
  (setvar "CMDECHO" old_ce)
  (princ (strcat "\n[PDF Saved]: " out_pdf "\n"))
  (princ))
(defun c:PDFNOW () (dl:silent-plot-pdf "monochrome.ctb" "_BW"))
(defun c:PDFCOLOR () (dl:silent-plot-pdf "acad.ctb" "_COLOR"))

(princ "\n======================================================================")
(princ)
