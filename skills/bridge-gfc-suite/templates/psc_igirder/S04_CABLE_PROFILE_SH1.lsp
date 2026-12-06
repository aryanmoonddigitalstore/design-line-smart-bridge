;; ============================================================================
;; DESIGN LINE CONSULTANCY SERVICES
;; FILE    : S04_CABLE_PROFILE_SH1.lsp
;; DRAWING : CABLE PROFILE FOR PSC BEAM SUPER STRUCTURE (SPAN 1x45.0m) - SH-1
;; SHEET   : A1 LANDSCAPE (841 x 594 mm) - MULTI-SCALE COLOR-CODED GFC SHEET
;;           * Cable Profile in Elevation & Plan (Half-Span to C/L)  : 1:50 (1:60 layout)
;;           * End View of Beam & Section at Mid Span                : 1:40
;;           * Typical Detail of Supporting Arrangement for Cables   : 1:30
;; USAGE   : Load in AutoCAD via APPLOAD -> Type Command: CABLEPROF1 (or DLSD)
;; STANDARD: 26 Semantic AutoCAD Layers + ByLayer ACI Colors + Associative Dims
;; ============================================================================

;; ----------------------------------------------------------------------------
;; 0. PARAMETRIC & TENDON / SUPPORT BAR MANIFEST (*DL_PARAMS* & *DL_BARS*)
;; ----------------------------------------------------------------------------
(setq *DL_PARAMS*
  (list
    (cons "SHEET_CODE"            "S04_CABLE_PROFILE_SH1")
    (cons "SPAN_EXP_TO_EXP_MM"    45000.0)
    (cons "SPAN_CC_BEARING_MM"    43500.0)
    (cons "GIRDER_TOTAL_LEN_MM"   44500.0)
    (cons "GIRDER_DEPTH_MM"       2800.0)
    (cons "END_BLOCK_WIDTH_MM"    900.0)
    (cons "TOP_FLANGE_WIDTH_MM"   1000.0)
    (cons "BOTTOM_BULB_WIDTH_MM"  900.0)
    (cons "WEB_THICKNESS_MM"      300.0)
    (cons "CONCRETE_GRADE_GIRDER" "M50")
    (cons "CONCRETE_GRADE_DECK"   "M40")
    (cons "ANCHORAGE_TYPE"        "19T15")
    (cons "STRAND_DIA_MM"         15.2)
    (cons "STRAND_AREA_MM2"       139.0)
    (cons "STRAND_UTS_MPA"        1860.0)
    (cons "SHEATH_ID_OD_MM"       "107(ID)/124(OD)")
    (cons "FRICTION_MU_PER_RAD"   0.17)
    (cons "WOBBLE_K_PER_M"        0.0020)
    (cons "SLIP_EACH_END_MM"      6.0)
  )
)

(setq *DL_BARS*
  '(
    ;; Prestressing Cables CAB-1 .. CAB-6 + Mild Steel / Fe500D Cable Support Bar SUP-1
    ;; Format: (mark dia_mm spacing_or_strands nos role shape_code length_mm)
    ("CAB-1" 15.2 "19T15 (19 Strands Class-2)" 1 "Stage-1 (Simultaneous Cab-1 & 2 @ 14d / 45MPa, z=+200, jack=307.704T, elong=134.987mm, ang=0.380d)" "PARABOLIC_SPLAY_Z+200" 46201)
    ("CAB-2" 15.2 "19T15 (19 Strands Class-2)" 1 "Stage-1 (Simultaneous Cab-1 & 2 @ 14d / 45MPa, z=-200, jack=307.704T, elong=134.987mm, ang=0.380d)" "PARABOLIC_SPLAY_Z-200" 46201)
    ("CAB-3" 15.2 "19T15 (19 Strands Class-2)" 1 "Stage-2 (After 28d / 50MPa, z=0, jack=384.630T, elong=168.609mm, ang=3.046d)"                      "PARABOLIC_WEB_Z0"      46247)
    ("CAB-4" 15.2 "19T15 (10 Strands Class-2)" 1 "Stage-1 (After 14d / 45MPa, z=0, jack=202.437T, elong=168.614mm, ang=3.547d)"                      "PARABOLIC_WEB_Z0"      46263)
    ("CAB-5" 15.2 "19T15 (12 Strands Class-2)" 1 "Stage-1 (After 14d / 45MPa, z=0, jack=242.924T, elong=168.629mm, ang=4.048d)"                      "PARABOLIC_WEB_Z0"      46282)
    ("CAB-6" 15.2 "19T15 (12+4 Dummy Strands)" 1 "Stage-1 (After 14d / 45MPa, z=0, jack=242.924T, elong=168.643mm, ang=4.547d)"                      "PARABOLIC_WEB_Z0"      46302)
    ("SUP-1" 10.0 "1000 C/C APPROX."           45 "Horizontal Cable Duct Support Bar (+16mm Cross Bar Tack Welded to Stirrups)"                      "SUPPORT_CRADLE_150"    300)
  )
)

;; ----------------------------------------------------------------------------
;; 1. SHARED GOLD-STANDARD AUTOLISP FOUNDATION BLOCK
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

(defun dl-save-dimstyle (sname lfac)
  (setvar "DIMLFAC" (float lfac))
  (if (tblsearch "DIMSTYLE" sname)
    (command "_.DIMSTYLE" "_S" sname "_Y")
    (command "_.DIMSTYLE" "_S" sname)
  )
)

(defun dl-setup-layers-and-styles (scales-list)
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

  ;; 26 Semantic Structural Detailing Layers (100% ByLayer ACI Color Standard)
  (dl-make-layer "BORDER"          7   "CONTINUOUS" 35)
  (dl-make-layer "TITLEBLOCK"      8   "CONTINUOUS" 20)
  (dl-make-layer "TITLEBLOCK_TEXT" 7   "CONTINUOUS" 18)
  (dl-make-layer "CONSULTANT_LOGO" 140 "CONTINUOUS" 25)

  (dl-make-layer "CONCRETE"        3   "CONTINUOUS" 30)
  (dl-make-layer "CONCRETE_HIDDEN" 8   "DASHED"     15)
  (dl-make-layer "HATCH"           252 "CONTINUOUS" 13)
  (dl-make-layer "EARTH_FILTER"    30  "CONTINUOUS" 15)
  (dl-make-layer "BEARING_STOPPER" 40  "CONTINUOUS" 20)

  (dl-make-layer "PT_CABLES"       6   "CONTINUOUS" 25)
  (dl-make-layer "PT_DUCT"         200 "DASHED"     18)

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
  (setvar "DIMTXT"   2.05)
  (setvar "DIMASZ"   1.75)
  (setvar "DIMEXE"   0.95)
  (setvar "DIMEXO"   0.50)
  (setvar "DIMGAP"   0.45)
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

  (foreach sc scales-list
    (dl-save-dimstyle (strcat "GFC_DIM_" (itoa sc)) sc)
  )
)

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

(defun dl-text (lay x y h txt rot-deg halign valign wid / pt rot-rad)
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

(defun dl-title-ul (cx y h txt scale-txt / halfw)
  (dl-text "VIEW_TITLES" cx y h txt 0.0 1 0 0.88)
  (setq halfw (* 0.43 h (strlen txt)))
  (dl-line "VIEW_TITLES" (- cx halfw) (- y (* 0.32 h)) (+ cx halfw) (- y (* 0.32 h)))
  (if (and scale-txt (> (strlen scale-txt) 0))
    (dl-text "VIEW_TITLES" cx (- y (* 1.35 h)) (* 0.72 h) scale-txt 0.0 1 0 0.85)
  )
)

(defun dl-arrow (lay xfrom yfrom xtip ytip alen awid / dx dy L ux uy px py bx by)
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

(defun dl-bm (cx cy r lbl)
  (dl-circle "BAR_LABELS" cx cy r)
  (dl-text "BAR_LABELS" cx cy (* r 0.82) lbl 0.0 1 2 0.82)
)

(defun dl-leader-bm (cx cy r lbl tx ty / dx dy d sx sy)
  (dl-bm cx cy r lbl)
  (setq dx (- tx cx) dy (- ty cy) d (sqrt (+ (* dx dx) (* dy dy))))
  (if (> d (+ r 0.2))
    (progn
      (setq sx (+ cx (* r (/ dx d))) sy (+ cy (* r (/ dy d))))
      (dl-line "BAR_LABELS" sx sy tx ty)
      (dl-arrow "BAR_LABELS" sx sy tx ty 1.45 0.52)
    )
  )
)

(defun dl-dim-h (dstyle x1 x2 yext1 yext2 ydim txt-ovr / p1 p2 pd)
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

(defun dl-dim-v (dstyle y1 y2 xext1 xext2 xdim txt-ovr / p1 p2 pd)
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

(defun dl-draw-a1-border-and-titleblock (t1 t2 t3 drgno)
  (dl-rect "BORDER" 0.0 0.0 841.0 594.0)
  (dl-rect "BORDER" 1.87 5.21 839.13 588.87)
  (dl-line "TITLEBLOCK" 1.87 49.24 839.13 49.24)

  (foreach xv '(112.95 210.42 311.50 436.20 597.32 642.16 686.99)
    (dl-line "TITLEBLOCK" xv 5.21 xv 49.24)
  )

  (dl-line "TITLEBLOCK" 8.75 5.21 8.75 49.24)
  (dl-line "TITLEBLOCK" 32.65 5.21 32.65 49.24)
  (foreach yr '(10.10 16.62 23.15 29.67 36.19 42.72)
    (dl-line "TITLEBLOCK" 1.87 yr 112.95 yr)
  )
  (dl-text "TITLEBLOCK_TEXT"  5.31 7.66 2.2 "REV"  0.0 1 2 0.82)
  (dl-text "TITLEBLOCK_TEXT" 20.70 7.66 2.2 "DATE" 0.0 1 2 0.82)
  (dl-text "TITLEBLOCK_TEXT" 71.90 7.66 2.2 "DESCRIPTION OF REVISIONS" 0.0 1 2 0.82)

  (dl-text "TITLEBLOCK_TEXT" 115.2 44.5 2.25 "CLIENT / AUTHORITY :"   0.0 0 0 0.84)
  (dl-text "TITLEBLOCK_TEXT" 149.0 31.2 2.85 "EXECUTIVE ENGINEER"     0.0 0 0 0.86)
  (dl-text "TITLEBLOCK_TEXT" 149.0 25.3 2.85 "PWD R&B DIVISION KATRA" 0.0 0 0 0.86)
  (dl-text "TITLEBLOCK_TEXT" 149.0 19.4 2.85 "JAMMU"                  0.0 0 0 0.86)

  (dl-text "TITLEBLOCK_TEXT" 212.5 44.5 2.25 "PROJECT :" 0.0 0 0 0.84)
  (dl-text "TITLEBLOCK_TEXT" 214.8 33.6 2.50 "CONSTRUCTION OF 45 m SPAN PSC I-GIRDER"  0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 214.8 27.6 2.50 "DOUBLE LANE STANDALONE BRIDGE NEAR"      0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 214.8 21.6 2.50 "UPGRADATION OF ROAD OF KOTLI TO SHIKARI" 0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 214.8 15.8 2.50 "Km 6th RD 925-975"                       0.0 0 0 0.82)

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

  (dl-line "TITLEBLOCK" 686.99 36.41 839.13 36.41)
  (dl-line "TITLEBLOCK" 686.99 19.64 839.13 19.64)
  (dl-text "TITLEBLOCK_TEXT" 689.5 42.5 2.85 "STATUS   :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 778.0 42.5 3.55 "REASI J&K"  0.0 1 2 0.88)

  (dl-text "TITLEBLOCK_TEXT" 689.5 28.0 2.85 "TITLE     :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 776.0 32.4 2.65 t1 0.0 1 2 0.78)
  (dl-text "TITLEBLOCK_TEXT" 776.0 26.5 2.75 t2 0.0 1 2 0.82)
  (if (and t3 (> (strlen t3) 0))
    (dl-text "TITLEBLOCK_TEXT" 776.0 21.8 2.45 t3 0.0 1 2 0.82)
  )

  (dl-text "TITLEBLOCK_TEXT" 689.5 12.4 2.85 "DRG. NO. :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 776.0 12.4 3.00 drgno        0.0 1 2 0.84)
)

;; ----------------------------------------------------------------------------
;; 2. CABLE PROFILE SYMBOLS & COORDINATE DATA TABLES
;; ----------------------------------------------------------------------------
;; End-of-cable symbol: Square with inscribed Circle + label
(defun s04-sym-end-cable (cx cy r lbl)
  (dl-rect "BAR_LABELS" (- cx r) (- cy r) (+ cx r) (+ cy r))
  (dl-circle "BAR_LABELS" cx cy (* r 0.92))
  (if (and lbl (> (strlen lbl) 0))
    (dl-text "BAR_LABELS" cx cy (* r 0.86) lbl 0.0 1 2 0.84)
  )
)

;; Start-of-curve in Plan: Square
(defun s04-sym-start-plan (cx cy r lbl)
  (dl-rect "BAR_LABELS" (- cx r) (- cy r) (+ cx r) (+ cy r))
  (if (and lbl (> (strlen lbl) 0))
    (dl-text "BAR_LABELS" cx cy (* r 0.86) lbl 0.0 1 2 0.84)
  )
)

;; End-of-curve in Plan: Diamond
(defun s04-sym-end-plan (cx cy r lbl / d)
  (setq d (* r 1.25))
  (dl-poly "BAR_LABELS"
    (list (list cx (+ cy d)) (list (+ cx d) cy) (list cx (- cy d)) (list (- cx d) cy))
    T
  )
  (if (and lbl (> (strlen lbl) 0))
    (dl-text "BAR_LABELS" cx cy (* r 0.82) lbl 0.0 1 2 0.84)
  )
)

;; Start-of-curve in Elevation: Hexagon
(defun s04-sym-start-elev (cx cy r lbl / pts k ang)
  (setq pts nil k 0)
  (while (< k 6)
    (setq ang (* pi (/ (float (* k 60)) 180.0)))
    (setq pts (append pts (list (list (+ cx (* r (cos ang))) (+ cy (* r (sin ang)))))))
    (setq k (1+ k))
  )
  (dl-poly "BAR_LABELS" pts T)
  (if (and lbl (> (strlen lbl) 0))
    (dl-text "BAR_LABELS" cx cy (* r 0.84) lbl 0.0 1 2 0.84)
  )
)

;; End-of-curve in Elevation: Inverted Triangle
(defun s04-sym-end-elev (cx cy r lbl)
  (dl-poly "BAR_LABELS"
    (list
      (list (- cx (* r 1.15)) (+ cy (* r 0.85)))
      (list (+ cx (* r 1.15)) (+ cy (* r 0.85)))
      (list cx (- cy (* r 1.25)))
    )
    T
  )
  (if (and lbl (> (strlen lbl) 0))
    (dl-text "BAR_LABELS" cx (+ cy (* r 0.15)) (* r 0.80) lbl 0.0 1 2 0.84)
  )
)

;; Symmetry butterfly flag at C/L of Symmetry
(defun s04-sym-flag (x ytop)
  (dl-line "SECTION_CENTER" (- x 6.5) ytop (+ x 6.5) ytop)
  (dl-solid3 "SECTION_CENTER" (- x 6.2) ytop x ytop (- x 1.2) (- ytop 1.5))
  (dl-solid3 "SECTION_CENTER" (+ x 6.2) ytop x ytop (+ x 1.2) (- ytop 1.5))
  (dl-line "SECTION_CENTER" (- x 0.7) (- ytop 4.0) (+ x 0.7) ytop)
  (dl-line "SECTION_CENTER" (+ x 0.7) (- ytop 4.0) (- x 0.7) ytop)
  (dl-text "TEXT_LABELS" (- x 0.5) (+ ytop 2.2) 2.15 "C/L OF SYMMETRY" 0.0 0 0 0.84)
)

;; Exact 21 Ordinate Stations (mm from C/L of Symmetry x = 0)
(defun s04-stations ()
  '(22100.0 21100.0 19950.0 18950.0 17950.0 16950.0 15950.0 14950.0 13950.0 12950.0
    11950.0 10950.0  9950.0  8950.0  7950.0  6950.0  5950.0  4950.0  3950.0  2950.0 0.0)
)

(defun s04-station-strs ()
  '("22100" "21100" "19950" "18950" "17950" "16950" "15950" "14950" "13950" "12950"
    "11950" "10950" "9950" "8950" "7950" "6950" "5950" "4950" "3950" "2950" "0")
)

(defun s04-cab-y-nums (cno)
  (cond
    ((or (= cno 1) (= cno 2))
     '(250.00 243.37 235.75 229.13 222.50 215.87 209.25 202.62 195.99 189.37
       182.74 176.11 169.49 162.86 156.23 149.61 144.20 141.00 140.0  140.0  140.0))
    ((= cno 3)
     '(1050.00 996.78 935.58 882.37 829.15 775.94 722.72 669.50 616.29 563.07
       509.85  456.64 403.42 350.20 296.99 243.79 197.89 165.29 146.0  140.0  140.0))
    ((= cno 4)
     '(1400.00 1338.01 1266.73 1204.74 1142.75 1080.76 1018.77 956.78 894.80 832.81
       770.82  708.83  646.84  584.85  522.87  460.90  407.43  369.46 347.0  340.0  340.0))
    ((= cno 5)
     '(1750.00 1679.24 1597.87 1527.11 1456.35 1385.58 1314.82 1244.06 1173.30 1102.54
       1031.78 961.02  890.26  819.50  748.74  678.00  616.97  573.63  548.0   540.0   540.0))
    ((= cno 6)
     '(2100.00 2020.47 1929.01 1849.47 1769.94 1690.41 1610.88 1531.35 1451.81 1372.28
       1292.75 1213.22 1133.68 1054.15 974.64  902.39  843.41  797.68  765.2   746.0   740.0))
  )
)

(defun s04-cab-y-strs (cno)
  (cond
    ((or (= cno 1) (= cno 2))
     '("250.00" "243.37" "235.75" "229.13" "222.50" "215.87" "209.25" "202.62" "195.99" "189.37"
       "182.74" "176.11" "169.49" "162.86" "156.23" "149.61" "144.20" "141.00" "140" "140" "140"))
    ((= cno 3)
     '("1050.00" "996.78" "935.58" "882.37" "829.15" "775.94" "722.72" "669.50" "616.29" "563.07"
       "509.85" "456.64" "403.42" "350.20" "296.99" "243.79" "197.89" "165.29" "146.0" "140" "140"))
    ((= cno 4)
     '("1400.00" "1338.01" "1266.73" "1204.74" "1142.75" "1080.76" "1018.77" "956.78" "894.80" "832.81"
       "770.82" "708.83" "646.84" "584.85" "522.87" "460.90" "407.43" "369.46" "347.0" "340" "340"))
    ((= cno 5)
     '("1750.00" "1679.24" "1597.87" "1527.11" "1456.35" "1385.58" "1314.82" "1244.06" "1173.30" "1102.54"
       "1031.78" "961.02" "890.26" "819.50" "748.74" "678.00" "616.97" "573.63" "548.0" "540" "540"))
    ((= cno 6)
     '("2100.00" "2020.47" "1929.01" "1849.47" "1769.94" "1690.41" "1610.88" "1531.35" "1451.81" "1372.28"
       "1292.75" "1213.22" "1133.68" "1054.15" "974.64" "902.39" "843.41" "797.68" "765.2" "746.0" "740"))
  )
)

(defun s04-cab-z-strs (cno)
  (cond
    ((= cno 1)
     '("200.00" "200.00" "200.00" "200.00" "200.00" "200.00" "200.00" "200.00" "200.00" "200.00"
       "200.00" "200.00" "200.00" "200.00" "200.00" "200.00" "200.00" "200.00" "200" "200" "200"))
    ((= cno 2)
     '("-200.00" "-200.00" "-200.00" "-200.00" "-200.00" "-200.00" "-200.00" "-200.00" "-200.00" "-200.00"
       "-200.00" "-200.00" "-200.00" "-200.00" "-200.00" "-200.00" "-200.00" "-200.00" "-200" "-200" "-200"))
    ((= cno 4)
     '("0.00" "0.00" "0.00" "0.00" "0.00" "0.00" "0.00" "0.00" "0.00" "0.00"
       "0.00" "0.00" "0.00" "0.00" "0.00" "0.00" "0.00" "0.00" "0.0" "0" "0"))
    (T
     '("0.00" "0.00" "0.00" "0.00" "0.00" "0.00" "0.00" "0.00" "0.00" "0.00"
       "0.00" "0.00" "0.00" "0.00" "0.00" "0.00" "0.00" "0.00" "0" "0" "0"))
  )
)

;; ----------------------------------------------------------------------------
;; 3. CABLE PROFILE IN ELEVATION (HALF-SPAN TO C/L OF SYMMETRY)
;; ----------------------------------------------------------------------------
(defun s04-draw-elevation ( / xsym ysof sc x-exp x-end x-rec x-anch x-brg x-21550 x-21100
                             x-19950 x-17950 ytop ydk1 ydk2 xs ys pts i cno xst yv
                             ord-list yd st-x yanch ang-txt yc-end yc-mid x3950 x2950)
  (setq xsym 452.16
        ysof 463.93
        sc   60.0)

  (setq x-exp   (- xsym (/ 22500.0 sc))   ;; 77.16 C/L Exp Gap
        x-end   (- xsym (/ 22250.0 sc))   ;; 81.33 Girder End Face (500 from C/L Brg)
        x-anch  (- xsym (/ 22100.0 sc))   ;; 83.83 Anchorage Face (150 recess)
        x-rec   (- xsym (/ 21950.0 sc))   ;; 86.33 Diaphragm Left Face (300 from Girder End)
        x-brg   (- xsym (/ 21750.0 sc))   ;; 89.66 C/L of Bearing (500 from Girder End)
        x-21550 (- xsym (/ 21550.0 sc))   ;; 93.00 Diaphragm Right Face (200 right of C/L Brg)
        x-21100 (- xsym (/ 21100.0 sc))   ;; 100.49 End of Curve in Elevation
        x-19950 (- xsym (/ 19950.0 sc))   ;; 119.66 End of Solid End-Block
        x-17950 (- xsym (/ 17950.0 sc))   ;; 152.99 End of 2000mm Web/Bulb Flare
        ytop    (+ ysof (/ 2800.0 sc))    ;; 510.60 Top of PSC Girder
        ydk1    (+ ytop (/ 230.0 sc))     ;; 514.43 Deck Slab Top
        ydk2    (+ ytop (/ 295.0 sc)))    ;; 515.51 Wearing Coat Top

  ;; PSC Girder Outer & End-Block Anchorage Recess Concrete Outline
  (dl-line "CONCRETE" x-end ysof xsym ysof)
  (dl-line "CONCRETE" x-end ysof x-end ytop)
  ;; Internal 150mm anchorage recess step on left end face (y = +150..+2250)
  (dl-line "CONCRETE" x-end (+ ysof (/ 150.0 sc))  x-anch (+ ysof (/ 150.0 sc)))
  (dl-line "CONCRETE" x-anch (+ ysof (/ 150.0 sc)) x-anch (+ ysof (/ 2250.0 sc)))
  (dl-line "CONCRETE" x-end (+ ysof (/ 2250.0 sc)) x-anch (+ ysof (/ 2250.0 sc)))

  ;; End-Diaphragm U-Pocket straddling C/L BRG. down to yb1 = +250mm
  (dl-line "CONCRETE" x-rec   (+ ysof (/ 250.0 sc)) x-rec   ytop)
  (dl-line "CONCRETE" x-21550 (+ ysof (/ 250.0 sc)) x-21550 ytop)
  (dl-line "CONCRETE" x-rec   (+ ysof (/ 250.0 sc)) x-21550 (+ ysof (/ 250.0 sc)))

  ;; Deck slab & expansion joint pocket
  (dl-line "CONCRETE" x-exp ytop xsym ytop)
  (dl-line "CONCRETE" x-exp ytop x-exp ydk2)
  (dl-line "CONCRETE" x-exp ydk2 xsym ydk2)
  (dl-line "CONCRETE" (+ x-exp 3.35) ydk1 xsym ydk1)
  (dl-rect "CONCRETE" x-exp (+ ytop 1.7) (+ x-exp 3.35) ydk2)
  (dl-line "CONCRETE_HIDDEN" x-exp (+ ytop 1.7) (+ x-exp 3.35) ydk2)
  (dl-line "CONCRETE_HIDDEN" x-exp ydk2 (+ x-exp 3.35) (+ ytop 1.7))

  ;; 2000mm End-Block to I-Section Web & Bulb Transition (x=19950 to x=17950)
  ;; Top flange lip (+2650 continuous) + end-block chamfer (+2620 -> +2550 sloped)
  (dl-line "CONCRETE" x-21550 (+ ysof (/ 2650.0 sc)) xsym    (+ ysof (/ 2650.0 sc)))
  (dl-line "CONCRETE" x-21550 (+ ysof (/ 2620.0 sc)) x-19950 (+ ysof (/ 2620.0 sc)))
  (dl-line "CONCRETE" x-19950 (+ ysof (/ 2620.0 sc)) x-17950 (+ ysof (/ 2550.0 sc)))
  (dl-line "CONCRETE" x-17950 (+ ysof (/ 2550.0 sc)) xsym    (+ ysof (/ 2550.0 sc)))
  ;; Vertical transition edges at x=19950 and x=17950 + bottom bulb yb1=+250 -> +400 taper
  (dl-line "CONCRETE" x-19950 (+ ysof (/ 250.0 sc))  x-19950 (+ ysof (/ 2620.0 sc)))
  (dl-line "CONCRETE" x-17950 (+ ysof (/ 400.0 sc))  x-17950 (+ ysof (/ 2550.0 sc)))
  (dl-line "CONCRETE" x-19950 (+ ysof (/ 250.0 sc))  x-17950 (+ ysof (/ 400.0 sc)))
  (dl-line "CONCRETE" x-19950 (+ ysof (/ 250.0 sc))  xsym    (+ ysof (/ 250.0 sc)))
  (dl-line "CONCRETE" x-17950 (+ ysof (/ 400.0 sc))  xsym    (+ ysof (/ 400.0 sc)))

  ;; Bearing plate block under C/L Brg
  (dl-rect "BEARING_STOPPER" (- x-brg 2.4) (- ysof 1.5) (+ x-brg 2.4) ysof)

  ;; Centerlines: C/L Brg, X=21100, and C/L of Symmetry
  (dl-ltype-line "SECTION_CENTER" "CENTER" x-brg (- ysof 6.5) x-brg (+ ydk2 14.0))
  (dl-text "TEXT_LABELS" (- x-brg 1.2) (+ ydk2 9.5) 2.25 "C/L BRG." 0.0 0 0 0.84)
  (dl-ltype-line "SECTION_CENTER" "CENTER" x-21100 (- ysof 9.0) x-21100 (+ ysof (/ 2150.0 sc)))
  (dl-ltype-line "SECTION_CENTER" "CENTER" xsym (- ysof 8.5) xsym (+ ydk2 44.5))
  (s04-sym-flag xsym (+ ydk2 42.5))
  (dl-text "TEXT_LABELS" (+ xsym 2.2) (- ysof 5.8) 2.05 "MID SPAN" 0.0 0 0 0.84)

  ;; Plot all 6 parabolic PT cables through exact 21 table ordinates
  (setq xs (s04-stations))
  (foreach cno '(1 3 4 5 6)
    (setq ys (s04-cab-y-nums cno)
          pts nil
          i 0)
    (while (< i (length xs))
      (setq xst (- xsym (/ (nth i xs) sc))
            yv  (+ ysof (/ (nth i ys) sc))
            pts (append pts (list (list xst yv)))
            i   (1+ i))
    )
    (dl-poly "PT_CABLES" pts nil)
  )

  ;; Stacked Ordinate Station Lines & Associative Top Dimensions (GFC_DIM_60)
  (dl-dim-h "GFC_DIM_60" x-brg x-21550 ydk2 ydk2 (+ ydk2 42.0) "")
  (setq ord-list
    (list
      (list 21550.0 (+ ydk2 38.6))
      (list 18950.0 (+ ydk2 34.8))
      (list 16950.0 (+ ydk2 31.1))
      (list 14950.0 (+ ydk2 27.4))
      (list 12950.0 (+ ydk2 23.7))
      (list 10950.0 (+ ydk2 20.0))
      (list  8950.0 (+ ydk2 16.3))
      (list  6950.0 (+ ydk2 12.6))
      (list  4950.0 (+ ydk2  8.9))
      (list  2950.0 (+ ydk2  5.2))
    )
  )
  (foreach pair ord-list
    (setq st-x (- xsym (/ (car pair) sc))
          yd   (cadr pair))
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" st-x ysof st-x ytop)
    (dl-dim-h "GFC_DIM_60" st-x xsym ydk2 ydk2 yd "")
  )

  ;; Left-end Girder Depth & Anchorage Vertical Spacing Dimensions (GFC_DIM_60)
  (dl-dim-v "GFC_DIM_60" ysof ytop x-end x-end 36.5 "")
  (dl-dim-v "GFC_DIM_60" ysof (+ ysof (/ 250.0 sc))  x-anch x-anch 53.5 "")
  (dl-dim-v "GFC_DIM_60" (+ ysof (/ 250.0 sc))  (+ ysof (/ 1050.0 sc)) x-anch x-anch 53.5 "")
  (dl-dim-v "GFC_DIM_60" (+ ysof (/ 1050.0 sc)) (+ ysof (/ 1400.0 sc)) x-anch x-anch 53.5 "")
  (dl-dim-v "GFC_DIM_60" (+ ysof (/ 1400.0 sc)) (+ ysof (/ 1750.0 sc)) x-anch x-anch 53.5 "")
  (dl-dim-v "GFC_DIM_60" (+ ysof (/ 1750.0 sc)) (+ ysof (/ 2100.0 sc)) x-anch x-anch 53.5 "")

  ;; Left-end End-of-Cable Square+Circle Symbols & Emergence Angle Callouts
  (s04-sym-end-cable 42.5 (+ ysof (/ 250.0 sc))  2.35 "1")
  (s04-sym-end-cable 42.5 (- (+ ysof (/ 250.0 sc)) 5.2) 2.35 "2")
  (dl-line "BAR_LABELS" 44.9 (+ ysof (/ 250.0 sc)) x-anch (+ ysof (/ 250.0 sc)))

  (foreach row
    (list
      (list "3" 1050.0 "3.046%%d")
      (list "4" 1400.0 "3.547%%d")
      (list "5" 1750.0 "4.048%%d")
      (list "6" 2100.0 "4.547%%d")
    )
    (setq yc-end (+ ysof (/ (cadr row) sc))
          ang-txt (caddr row))
    (s04-sym-end-cable 42.5 yc-end 2.35 (car row))
    (dl-line "BAR_LABELS" 44.9 yc-end x-anch yc-end)
    ;; Horizontal datum + angular arc indicator on DIMENSIONS
    (dl-line "DIMENSIONS" (- x-anch 15.5) yc-end x-anch yc-end)
    (dl-arc  "DIMENSIONS" x-anch yc-end 12.0 174.0 180.0)
    (dl-text "DIMENSIONS" (- x-anch 13.8) (+ yc-end 1.2) 2.05 ang-txt 0.0 1 0 0.84)
  )
  (dl-line "DIMENSIONS" (- x-anch 15.5) (+ ysof (/ 250.0 sc)) x-anch (+ ysof (/ 250.0 sc)))
  (dl-text "DIMENSIONS" (- x-anch 13.8) (+ ysof (/ 250.0 sc) 1.2) 2.05 "0.380%%d" 0.0 1 0 0.84)

  ;; Bottom-left 300 & 500 dimensions + X=21100 End-of-Curve Inverted Triangles
  (dl-dim-h "GFC_DIM_60" x-end x-rec ysof ysof (- ysof 6.5) "")
  (dl-dim-h "GFC_DIM_60" x-end x-brg ysof ysof (- ysof 11.8) "")
  (dl-line "BAR_LABELS" x-21100 (- ysof 9.0) (+ x-21100 5.5) (- ysof 13.5))
  (dl-line "BAR_LABELS" (+ x-21100 5.5) (- ysof 13.5) (+ x-21100 20.5) (- ysof 13.5))
  (dl-text "TEXT_LABELS" (+ x-21100 6.2) (- ysof 12.6) 2.15 "X=21100" 0.0 0 0 0.84)
  (s04-sym-end-elev (- x-21100 2.9) (- ysof 16.8) 2.35 "1")
  (s04-sym-end-elev (+ x-21100 2.9) (- ysof 16.8) 2.35 "2")
  (s04-sym-end-elev (- x-21100 2.9) (- ysof 22.0) 2.35 "3")
  (s04-sym-end-elev (+ x-21100 2.9) (- ysof 22.0) 2.35 "4")
  (s04-sym-end-elev (- x-21100 2.9) (- ysof 27.2) 2.35 "5")
  (s04-sym-end-elev (+ x-21100 2.9) (- ysof 27.2) 2.35 "6")

  ;; Near-Midspan Start-of-Curve Hexagons at X=3950 (1,2) & X=2950 (3,4,5,6)
  (setq x3950 (- xsym (/ 3950.0 sc))
        x2950 (- xsym (/ 2950.0 sc)))
  (dl-ltype-line "SECTION_CENTER" "CENTER" x3950 (- ysof 12.0) x3950 (+ ysof (/ 400.0 sc)))
  (dl-ltype-line "SECTION_CENTER" "CENTER" x2950 (- ysof 12.0) x2950 (+ ysof (/ 800.0 sc)))
  (dl-text "TEXT_LABELS" (+ x3950 0.9) (- ysof 11.2) 1.95 "X=3950" 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" (+ x2950 0.9) (- ysof 11.2) 1.95 "X=2950" 0.0 0 0 0.82)
  (s04-sym-start-elev x3950 (- ysof 15.6) 2.35 "1")
  (s04-sym-start-elev x3950 (- ysof 21.0) 2.35 "2")
  (s04-sym-start-elev x2950 (- ysof 15.6) 2.35 "3")
  (s04-sym-start-elev x2950 (- ysof 21.0) 2.35 "4")
  (s04-sym-start-elev (+ x2950 5.4) (- ysof 15.6) 2.35 "5")
  (s04-sym-start-elev (+ x2950 5.4) (- ysof 21.0) 2.35 "6")

  ;; Right of C/L of Symmetry: Crisp Mid-Span VerticalOrdinate Callouts (140, 200, 200, 200) + Cable Bubbles
  (dl-line "DIMENSIONS" xsym ysof (+ xsym 10.5) ysof)
  (dl-line "DIMENSIONS" xsym (+ ysof (/ 140.0 sc)) (+ xsym 15.0) (+ ysof (/ 140.0 sc)))
  (dl-line "DIMENSIONS" xsym (+ ysof (/ 340.0 sc)) (+ xsym 19.0) (+ ysof (/ 340.0 sc)))
  (dl-line "DIMENSIONS" xsym (+ ysof (/ 540.0 sc)) (+ xsym 19.0) (+ ysof (/ 540.0 sc)))
  (dl-line "DIMENSIONS" xsym (+ ysof (/ 740.0 sc)) (+ xsym 19.0) (+ ysof (/ 740.0 sc)))
  (dl-line "DIMENSIONS" (+ xsym 3.2) (- ysof 1.5) (+ xsym 3.2) (+ ysof (/ 740.0 sc) 1.5))
  (foreach ytk (list ysof (+ ysof (/ 140.0 sc)) (+ ysof (/ 340.0 sc)) (+ ysof (/ 540.0 sc)) (+ ysof (/ 740.0 sc)))
    (dl-line "DIMENSIONS" (+ xsym 2.4) (- ytk 0.8) (+ xsym 4.0) (+ ytk 0.8))
  )
  (dl-text "DIMENSIONS" (+ xsym 8.2) (+ ysof (/ 40.0 sc))  1.85 "140" 0.0 1 0 0.82)
  (dl-text "DIMENSIONS" (+ xsym 8.2) (+ ysof (/ 210.0 sc)) 1.85 "200" 0.0 1 0 0.82)
  (dl-text "DIMENSIONS" (+ xsym 8.2) (+ ysof (/ 410.0 sc)) 1.85 "200" 0.0 1 0 0.82)
  (dl-text "DIMENSIONS" (+ xsym 8.2) (+ ysof (/ 610.0 sc)) 1.85 "200" 0.0 1 0 0.82)

  (setq yc-mid (+ ysof (/ 140.0 sc)))
  (dl-bm (+ xsym 17.2) yc-mid 2.05 "1")
  (dl-bm (+ xsym 21.6) yc-mid 2.05 "2")
  (dl-bm (+ xsym 26.0) yc-mid 2.05 "3")
  (dl-bm (+ xsym 21.6) (+ ysof (/ 340.0 sc)) 2.05 "4")
  (dl-bm (+ xsym 21.6) (+ ysof (/ 540.0 sc)) 2.05 "5")
  (dl-bm (+ xsym 23.8) (+ ysof (/ 740.0 sc) 2.0) 2.05 "6")
  (dl-line "BAR_LABELS" (+ xsym 19.0) (+ ysof (/ 740.0 sc)) (+ xsym 21.8) (+ ysof (/ 740.0 sc) 1.6))

  ;; X-Y Coordinate Datum Icon (Origin Circle + Crosshairs + Bold X-Left & Y-Up Arrows)
  (dl-line "BAR_LABELS" (+ xsym 46.5) ysof (+ xsym 31.5) ysof)
  (dl-arrow "BAR_LABELS" (+ xsym 43.0) ysof (+ xsym 31.5) ysof 3.4 1.15)
  (dl-text "TEXT_LABELS" (+ xsym 36.0) (+ ysof 1.6) 2.65 "X" 0.0 1 0 0.88)
  (dl-line "BAR_LABELS" (+ xsym 43.5) (- ysof 3.2) (+ xsym 43.5) (+ ysof 11.5))
  (dl-arrow "BAR_LABELS" (+ xsym 43.5) ysof (+ xsym 43.5) (+ ysof 11.5) 3.4 1.15)
  (dl-text "TEXT_LABELS" (+ xsym 46.0) (+ ysof 7.8) 2.65 "Y" 0.0 0 0 0.88)
  (dl-circle "BAR_LABELS" (+ xsym 43.5) ysof 1.85)

  (dl-title-ul 284.0 435.5 3.65 "CABLE PROFILE IN ELEVATION" "(SCALE 1:50)")
)

;; ----------------------------------------------------------------------------
;; 4. CABLE PROFILE IN PLAN (SPLAYED CABLES 1 & 2 z=+/-200, STRAIGHT 3..6 z=0)
;; ----------------------------------------------------------------------------
(defun s04-draw-plan ( / xsym ycl sc x-exp x-end x-anch x-brg x-19950 x-17950
                        hw-top hw-bulb hw-chf hw-web yc1 yc2 xm-d)
  (setq xsym    452.16
        ycl     402.55
        sc      60.0
        x-exp   (- xsym (/ 22500.0 sc))
        x-end   (- xsym (/ 22250.0 sc))
        x-anch  (- xsym (/ 22100.0 sc))
        x-brg   (- xsym (/ 21750.0 sc))
        x-19950 (- xsym (/ 19950.0 sc))
        x-17950 (- xsym (/ 17950.0 sc))
        hw-top  (/ 500.0 sc)   ;; +/-500 (1000 flange)
        hw-bulb (/ 450.0 sc)   ;; +/-450 (900 bulb/end-block)
        hw-chf  (/ 400.0 sc)   ;; +/-400 (800 support web / chamfer)
        hw-web  (/ 150.0 sc)   ;; +/-150 (300 web)
        yc1     (+ ycl (/ 200.0 sc))
        yc2     (- ycl (/ 200.0 sc))
        xm-d    (* 0.5 (+ x-end (+ x-brg 3.33))))

  ;; Top Flange Plan Outline & End Diaphragm Projection + Zig-Zag Break Lines
  (dl-line "CONCRETE" x-end (+ ycl hw-top) xsym (+ ycl hw-top))
  (dl-line "CONCRETE" x-end (- ycl hw-top) xsym (- ycl hw-top))
  (dl-line "CONCRETE" x-end (- ycl (+ hw-top 9.0)) x-end (+ ycl (+ hw-top 9.0)))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (+ x-brg 3.33) (+ ycl hw-top) (+ x-brg 3.33) (+ ycl (+ hw-top 9.0)))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (+ x-brg 3.33) (- ycl hw-top) (+ x-brg 3.33) (- ycl (+ hw-top 9.0)))
  (dl-poly "CONCRETE"
    (list
      (list (- x-end 2.2) (+ ycl (+ hw-top 9.0)))
      (list (- xm-d 1.0)  (+ ycl (+ hw-top 9.0)))
      (list (- xm-d 0.5)  (+ ycl (+ hw-top 10.3)))
      (list (+ xm-d 0.5)  (+ ycl (+ hw-top 7.7)))
      (list (+ xm-d 1.0)  (+ ycl (+ hw-top 9.0)))
      (list (+ x-brg 5.5) (+ ycl (+ hw-top 9.0)))
    )
    nil
  )
  (dl-poly "CONCRETE"
    (list
      (list (- x-end 2.2) (- ycl (+ hw-top 9.0)))
      (list (- xm-d 1.0)  (- ycl (+ hw-top 9.0)))
      (list (- xm-d 0.5)  (- ycl (+ hw-top 10.3)))
      (list (+ xm-d 0.5)  (- ycl (+ hw-top 7.7)))
      (list (+ xm-d 1.0)  (- ycl (+ hw-top 9.0)))
      (list (+ x-brg 5.5) (- ycl (+ hw-top 9.0)))
    )
    nil
  )

  ;; Hidden Double-Dashed Bottom Bulb, Flange Lip & 2000mm Web Taper Plan Lines
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" x-end   (+ ycl hw-bulb) xsym (+ ycl hw-bulb))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" x-end   (- ycl hw-bulb) xsym (- ycl hw-bulb))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" x-end   (+ ycl hw-chf)  xsym (+ ycl hw-chf))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" x-end   (- ycl hw-chf)  xsym (- ycl hw-chf))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" x-19950 (+ ycl hw-bulb) x-17950 (+ ycl hw-web))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" x-19950 (- ycl hw-bulb) x-17950 (- ycl hw-web))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" x-17950 (+ ycl hw-web)  xsym (+ ycl hw-web))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" x-17950 (- ycl hw-web)  xsym (- ycl hw-web))

  ;; Centerlines: C/L Exp Gap, C/L Brg, C/L Girder, C/L Symmetry
  (dl-ltype-line "SECTION_CENTER" "CENTER" x-exp (- ycl 22.0) x-exp (+ ycl 26.5))
  (dl-text "TEXT_LABELS" (- x-exp 1.5) (+ ycl 27.6) 2.10 "C/L OF EXP.GAP." 0.0 0 0 0.84)
  (dl-ltype-line "SECTION_CENTER" "CENTER" x-brg (- ycl 20.0) x-brg (+ ycl 21.5))
  (dl-text "TEXT_LABELS" (- x-brg 0.8) (+ ycl 22.6) 2.10 "C/L OF BRG." 0.0 0 0 0.84)
  (dl-ltype-line "SECTION_CENTER" "CENTER" 34.0 ycl (+ xsym 12.0) ycl)
  (dl-text "TEXT_LABELS" 32.5 (+ ycl 1.5) 2.10 "C/L OF GIRDER" 90.0 0 0 0.84)
  (dl-ltype-line "SECTION_CENTER" "CENTER" xsym (- ycl 22.0) xsym (+ ycl 23.0))
  (s04-sym-flag xsym (+ ycl 21.5))

  ;; PT Cables in Plan: Cable 1 (z=+200), Cable 2 (z=-200), Cables 3..6 (z=0)
  (dl-line "PT_CABLES" x-anch yc1 xsym yc1)
  (dl-line "PT_CABLES" x-anch yc2 xsym yc2)
  (dl-line "PT_CABLES" x-anch ycl xsym ycl)

  ;; Left-end Cable Identification Symbols & Transverse +/-200 Dimensions
  (s04-sym-end-cable 66.2 yc1 2.25 "1")
  (s04-sym-end-cable 66.2 yc2 2.25 "2")
  (s04-sym-end-cable 38.8 ycl 2.25 "3")
  (s04-sym-end-cable 44.0 ycl 2.25 "4")
  (s04-sym-end-cable 49.2 ycl 2.25 "5")
  (s04-sym-end-cable 54.4 ycl 2.25 "6")
  (dl-dim-v "GFC_DIM_60" ycl yc1 x-anch x-anch 73.5 "")
  (dl-dim-v "GFC_DIM_60" yc2 ycl x-anch x-anch 73.5 "")
  (dl-text "TEXT_LABELS" 70.0 (+ yc1 5.0) 1.95 "(+) Z" 0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" 70.0 (- yc2 6.8) 1.95 "(-) Z" 0.0 0 0 0.84)

  ;; Right-end Mid-Span Transverse +/-200 Dimensions, Cable Bubbles & (+/-)Z Axis
  (dl-dim-v "GFC_DIM_60" ycl yc1 xsym xsym (+ xsym 6.2) "")
  (dl-dim-v "GFC_DIM_60" yc2 ycl xsym xsym (+ xsym 6.2) "")
  (dl-bm (+ xsym 16.5) yc1 2.05 "1")
  (dl-bm (+ xsym 16.5) yc2 2.05 "2")
  (dl-bm (+ xsym 21.5) ycl 2.05 "3")
  (dl-bm (+ xsym 26.0) ycl 2.05 "4")
  (dl-bm (+ xsym 30.5) ycl 2.05 "5")
  (dl-bm (+ xsym 35.0) ycl 2.05 "6")
  (dl-line "BAR_LABELS" (+ xsym 37.1) ycl (+ xsym 53.0) ycl)

  ;; (+/-)Z Coordinate Datum Icon
  (dl-line "BAR_LABELS" (+ xsym 49.5) (- ycl 9.8) (+ xsym 49.5) (+ ycl 9.8))
  (dl-arrow "BAR_LABELS" (+ xsym 49.5) ycl (+ xsym 49.5) (+ ycl 9.8) 3.1 1.05)
  (dl-arrow "BAR_LABELS" (+ xsym 49.5) ycl (+ xsym 49.5) (- ycl 9.8) 3.1 1.05)
  (dl-circle "BAR_LABELS" (+ xsym 49.5) ycl 1.65)
  (dl-text "TEXT_LABELS" (+ xsym 49.5) (+ ycl 11.5) 2.55 "(+)Z" 0.0 1 0 0.86)
  (dl-text "TEXT_LABELS" (+ xsym 49.5) (- ycl 15.0) 2.55 "(-)Z" 0.0 1 0 0.86)

  (dl-title-ul 284.0 377.5 3.65 "CABLE PROFILE IN PLAN" "(SCALE 1:50)")
)

;; ----------------------------------------------------------------------------
;; 5. END VIEW OF BEAM (1:40), SECTION AT MID SPAN (1:40) & CABLE SUPPORT (1:30)
;; ----------------------------------------------------------------------------
(defun s04-draw-sections-and-support ( / sc cx1 cx2 y0 hw-b hw-t hw-w yc rduct
                                        sxc sy0 scs ytk)
  (setq sc    40.0
        cx1   548.5
        cx2   614.5
        y0    499.83
        hw-b  (/ 450.0 sc)   ;; 11.25 (900 bottom/end block)
        hw-t  (/ 500.0 sc)   ;; 12.50 (1000 top flange)
        hw-w  (/ 150.0 sc)   ;; 3.75  (300 web)
        rduct (/ 58.0 sc))   ;; crisp duct dot radius

  ;; ---------------- A. END VIEW OF BEAM (SCALE 1:40) ----------------
  (dl-poly "CONCRETE"
    (list
      (list (- cx1 hw-b) y0)
      (list (+ cx1 hw-b) y0)
      (list (+ cx1 hw-b) (+ y0 (/ 2600.0 sc)))
      (list (+ cx1 hw-t) (+ y0 (/ 2650.0 sc)))
      (list (+ cx1 hw-t) (+ y0 (/ 2800.0 sc)))
      (list (- cx1 hw-t) (+ y0 (/ 2800.0 sc)))
      (list (- cx1 hw-t) (+ y0 (/ 2650.0 sc)))
      (list (- cx1 hw-b) (+ y0 (/ 2600.0 sc)))
    )
    T
  )
  ;; Hidden anchorage recess pockets & plate outlines
  (dl-rect "CONCRETE_HIDDEN" (- cx1 (/ 360.0 sc)) (+ y0 (/ 90.0 sc))  (+ cx1 (/ 360.0 sc)) (+ y0 (/ 420.0 sc)))
  (dl-rect "CONCRETE_HIDDEN" (- cx1 (/ 180.0 sc)) (+ y0 (/ 880.0 sc)) (+ cx1 (/ 180.0 sc)) (+ y0 (/ 2270.0 sc)))
  (foreach yp '(1225.0 1575.0 1925.0)
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (- cx1 (/ 180.0 sc)) (+ y0 (/ yp sc)) (+ cx1 (/ 180.0 sc)) (+ y0 (/ yp sc)))
  )
  (dl-ltype-line "SECTION_CENTER" "CENTER" cx1 (- y0 4.0) cx1 (+ y0 (/ 2800.0 sc) 4.0))
  (dl-ltype-line "SECTION_CENTER" "CENTER" (- cx1 (/ 200.0 sc)) (- y0 2.5) (- cx1 (/ 200.0 sc)) (+ y0 (/ 460.0 sc)))
  (dl-ltype-line "SECTION_CENTER" "CENTER" (+ cx1 (/ 200.0 sc)) (- y0 2.5) (+ cx1 (/ 200.0 sc)) (+ y0 (/ 460.0 sc)))

  ;; Anchorage Cones 1 & 2 at y=250 (x = +/-200) + coupled (1)-(2) horizontal leader
  (dl-dot-on "PT_CABLES" (- cx1 (/ 200.0 sc)) (+ y0 (/ 250.0 sc)) rduct)
  (dl-dot-on "PT_CABLES" (+ cx1 (/ 200.0 sc)) (+ y0 (/ 250.0 sc)) rduct)
  (dl-bm (- cx1 23.2) (+ y0 (/ 250.0 sc)) 2.35 "1")
  (dl-bm (- cx1 17.6) (+ y0 (/ 250.0 sc)) 2.35 "2")
  (dl-line "BAR_LABELS" (- cx1 15.2) (+ y0 (/ 250.0 sc)) (+ cx1 hw-b) (+ y0 (/ 250.0 sc)))

  (foreach pair '((3 1050.0) (4 1400.0) (5 1750.0) (6 2100.0))
    (setq yc (+ y0 (/ (cadr pair) sc)))
    (dl-dot-on "PT_CABLES" cx1 yc rduct)
    (dl-bm (- cx1 17.8) yc 2.35 (itoa (car pair)))
    (dl-line "BAR_LABELS" (- cx1 15.4) yc (+ cx1 hw-b) yc)
  )

  ;; Associative Dimensions on End View (GFC_DIM_40)
  (dl-dim-h "GFC_DIM_40" (- cx1 hw-b) (- cx1 (/ 200.0 sc)) y0 y0 (- y0 5.8) "")
  (dl-dim-h "GFC_DIM_40" (- cx1 (/ 200.0 sc)) cx1          y0 y0 (- y0 5.8) "")
  (dl-dim-h "GFC_DIM_40" cx1 (+ cx1 (/ 200.0 sc))          y0 y0 (- y0 5.8) "")
  (dl-dim-h "GFC_DIM_40" (+ cx1 (/ 200.0 sc)) (+ cx1 hw-b) y0 y0 (- y0 5.8) "")
  (dl-dim-h "GFC_DIM_40" (- cx1 hw-b) (+ cx1 hw-b)         y0 y0 (- y0 11.8) "")

  (dl-dim-v "GFC_DIM_40" y0 (+ y0 (/ 250.0 sc))                     (+ cx1 hw-b) (+ cx1 hw-b) (+ cx1 17.2) "")
  (dl-dim-v "GFC_DIM_40" (+ y0 (/ 250.0 sc))  (+ y0 (/ 1050.0 sc))  (+ cx1 hw-b) (+ cx1 hw-b) (+ cx1 17.2) "")
  (dl-dim-v "GFC_DIM_40" (+ y0 (/ 1050.0 sc)) (+ y0 (/ 1400.0 sc))  (+ cx1 hw-b) (+ cx1 hw-b) (+ cx1 17.2) "")
  (dl-dim-v "GFC_DIM_40" (+ y0 (/ 1400.0 sc)) (+ y0 (/ 1750.0 sc))  (+ cx1 hw-b) (+ cx1 hw-b) (+ cx1 17.2) "")
  (dl-dim-v "GFC_DIM_40" (+ y0 (/ 1750.0 sc)) (+ y0 (/ 2100.0 sc))  (+ cx1 hw-b) (+ cx1 hw-b) (+ cx1 17.2) "")

  (dl-title-ul cx1 468.5 3.45 "END VIEW OF BEAM" "(SCALE 1:40)")

  ;; ---------------- B. SECTION AT MID SPAN (SCALE 1:40) ----------------
  (dl-poly "CONCRETE"
    (list
      (list (- cx2 hw-b) y0)
      (list (+ cx2 hw-b) y0)
      (list (+ cx2 hw-b) (+ y0 (/ 250.0 sc)))
      (list (+ cx2 hw-w) (+ y0 (/ 400.0 sc)))
      (list (+ cx2 hw-w) (+ y0 (/ 2550.0 sc)))
      (list (+ cx2 hw-t) (+ y0 (/ 2650.0 sc)))
      (list (+ cx2 hw-t) (+ y0 (/ 2800.0 sc)))
      (list (- cx2 hw-t) (+ y0 (/ 2800.0 sc)))
      (list (- cx2 hw-t) (+ y0 (/ 2650.0 sc)))
      (list (- cx2 hw-w) (+ y0 (/ 2550.0 sc)))
      (list (- cx2 hw-w) (+ y0 (/ 400.0 sc)))
      (list (- cx2 hw-b) (+ y0 (/ 250.0 sc)))
    )
    T
  )
  (dl-ltype-line "SECTION_CENTER" "CENTER" cx2 (- y0 4.0) cx2 (+ y0 (/ 2800.0 sc) 4.0))
  (dl-ltype-line "SECTION_CENTER" "CENTER" (- cx2 (/ 200.0 sc)) (- y0 2.5) (- cx2 (/ 200.0 sc)) (+ y0 (/ 300.0 sc)))
  (dl-ltype-line "SECTION_CENTER" "CENTER" (+ cx2 (/ 200.0 sc)) (- y0 2.5) (+ cx2 (/ 200.0 sc)) (+ y0 (/ 300.0 sc)))
  (foreach yp '(140.0 340.0 540.0 740.0)
    (dl-ltype-line "SECTION_CENTER" "CENTER" (- cx2 hw-b) (+ y0 (/ yp sc)) (+ cx2 hw-b) (+ y0 (/ yp sc)))
  )

  ;; Exact 6 Mid-Span Ducts: 1 (-200, 140), 3 (0, 140), 2 (+200, 140), 4 (340), 5 (540), 6 (740)
  (dl-dot-on "PT_CABLES" (- cx2 (/ 200.0 sc)) (+ y0 (/ 140.0 sc)) rduct)
  (dl-dot-on "PT_CABLES" cx2                  (+ y0 (/ 140.0 sc)) rduct)
  (dl-dot-on "PT_CABLES" (+ cx2 (/ 200.0 sc)) (+ y0 (/ 140.0 sc)) rduct)
  (dl-dot-on "PT_CABLES" cx2                  (+ y0 (/ 340.0 sc)) rduct)
  (dl-dot-on "PT_CABLES" cx2                  (+ y0 (/ 540.0 sc)) rduct)
  (dl-dot-on "PT_CABLES" cx2                  (+ y0 (/ 740.0 sc)) rduct)

  (dl-leader-bm (- cx2 11.2) (- y0 15.2) 2.35 "1" (- cx2 (/ 200.0 sc)) (+ y0 (/ 140.0 sc)))
  (dl-leader-bm cx2          (- y0 19.8) 2.35 "3" cx2                  (+ y0 (/ 140.0 sc)))
  (dl-leader-bm (+ cx2 11.2) (- y0 15.2) 2.35 "2" (+ cx2 (/ 200.0 sc)) (+ y0 (/ 140.0 sc)))
  (dl-leader-bm (- cx2 13.8) (+ y0 (/ 340.0 sc) 3.5) 2.35 "4" cx2 (+ y0 (/ 340.0 sc)))
  (dl-leader-bm (- cx2 20.5) (+ y0 (/ 540.0 sc) 5.5) 2.35 "5" cx2 (+ y0 (/ 540.0 sc)))
  (dl-leader-bm (- cx2 14.8) (+ y0 (/ 740.0 sc) 6.5) 2.35 "6" cx2 (+ y0 (/ 740.0 sc)))

  (dl-dim-h "GFC_DIM_40" (- cx2 hw-b) (- cx2 (/ 200.0 sc)) y0 y0 (- y0 5.8) "")
  (dl-dim-h "GFC_DIM_40" (- cx2 (/ 200.0 sc)) cx2          y0 y0 (- y0 5.8) "")
  (dl-dim-h "GFC_DIM_40" cx2 (+ cx2 (/ 200.0 sc))          y0 y0 (- y0 5.8) "")
  (dl-dim-h "GFC_DIM_40" (+ cx2 (/ 200.0 sc)) (+ cx2 hw-b) y0 y0 (- y0 5.8) "")

  (dl-dim-v "GFC_DIM_40" y0 (+ y0 (/ 140.0 sc))                  (+ cx2 hw-b) (+ cx2 hw-b) (+ cx2 16.5) "")
  (dl-dim-v "GFC_DIM_40" (+ y0 (/ 140.0 sc)) (+ y0 (/ 340.0 sc)) (+ cx2 hw-b) (+ cx2 hw-b) (+ cx2 20.5) "")
  (dl-dim-v "GFC_DIM_40" (+ y0 (/ 340.0 sc)) (+ y0 (/ 540.0 sc)) (+ cx2 hw-b) (+ cx2 hw-b) (+ cx2 16.5) "")
  (dl-dim-v "GFC_DIM_40" (+ y0 (/ 540.0 sc)) (+ y0 (/ 740.0 sc)) (+ cx2 hw-b) (+ cx2 hw-b) (+ cx2 20.5) "")

  (dl-title-ul cx2 468.5 3.45 "SECTION AT MID SPAN" "(SCALE 1:40)")

  ;; ---------------- C. TYPICAL DETAIL OF SUPPORTING ARRANGEMENT (1:30) ----------------
  (setq sxc 584.2
        sy0 409.0
        scs 30.0)

  ;; Web faces + zig-zag break lines
  (dl-line "CONCRETE" (- sxc 5.0) sy0 (- sxc 5.0) (+ sy0 31.0))
  (dl-line "CONCRETE" (+ sxc 5.0) sy0 (+ sxc 5.0) (+ sy0 31.0))
  (dl-poly "CONCRETE" (list (list (- sxc 7.5) (+ sy0 31.0)) (list (- sxc 0.8) (+ sy0 31.0)) (list (- sxc 0.4) (+ sy0 32.0)) (list (+ sxc 0.4) (+ sy0 30.0)) (list (+ sxc 0.8) (+ sy0 31.0)) (list (+ sxc 7.5) (+ sy0 31.0))) nil)
  (dl-poly "CONCRETE" (list (list (- sxc 7.5) sy0) (list (- sxc 0.8) sy0) (list (- sxc 0.4) (+ sy0 1.0)) (list (+ sxc 0.4) (- sy0 1.0)) (list (+ sxc 0.8) sy0) (list (+ sxc 7.5) sy0)) nil)
  (dl-ltype-line "SECTION_CENTER" "CENTER" sxc (- sy0 2.0) sxc (+ sy0 33.0))

  ;; Inner web stirrup legs
  (dl-line "REBAR_STIRRUP" (- sxc 3.7) sy0 (- sxc 3.7) (+ sy0 31.0))
  (dl-line "REBAR_STIRRUP" (+ sxc 3.7) sy0 (+ sxc 3.7) (+ sy0 31.0))
  ;; 10 dia @ 1000 C/C support bar + U-cradle with corrugated/tack-weld ticks
  (dl-line "REBAR_MAIN" (- sxc 3.7) (+ sy0 11.3) (+ sxc 3.7) (+ sy0 11.3))
  (dl-line "REBAR_MAIN" (- sxc 3.0) (+ sy0 11.3) (- sxc 3.0) (+ sy0 16.3))
  (dl-line "REBAR_MAIN" (+ sxc 3.0) (+ sy0 11.3) (+ sxc 3.0) (+ sy0 16.3))
  (setq ytk (+ sy0 12.0))
  (while (<= ytk (+ sy0 16.0))
    (dl-line "REBAR_MAIN" (- sxc 3.6) ytk (- sxc 2.4) ytk)
    (dl-line "REBAR_MAIN" (+ sxc 2.4) ytk (+ sxc 3.6) ytk)
    (setq ytk (+ ytk 0.9))
  )
  ;; Bold Sheath Duct + Cable Core sitting on support bar
  (dl-circle "PT_CABLES" sxc (+ sy0 13.5) 2.05)
  (dl-dot-on "PT_CABLES" sxc (+ sy0 13.5) 1.55)

  ;; 150 Vertical Dimension (150 / 30 = 5.0 mm -> GFC_DIM_30)
  (dl-dim-v "GFC_DIM_30" (+ sy0 11.3) (+ sy0 16.3) (- sxc 3.7) (- sxc 3.7) (- sxc 8.8) "")

  ;; Callout Leaders
  (dl-line "BAR_LABELS" (+ sxc 3.7) (+ sy0 26.5) (+ sxc 13.5) (+ sy0 26.5))
  (dl-arrow "BAR_LABELS" (+ sxc 7.0) (+ sy0 26.5) (+ sxc 3.7) (+ sy0 26.5) 1.6 0.55)
  (dl-text "TEXT_LABELS" (+ sxc 14.2) (+ sy0 26.5) 2.15 "STIRRUPS" 0.0 0 2 0.84)

  (dl-line "BAR_LABELS" (+ sxc 1.9) (+ sy0 14.8) (+ sxc 8.5) (+ sy0 21.5))
  (dl-line "BAR_LABELS" (+ sxc 8.5) (+ sy0 21.5) (+ sxc 13.5) (+ sy0 21.5))
  (dl-text "TEXT_LABELS" (+ sxc 14.2) (+ sy0 21.5) 2.15 "CABLE" 0.0 0 2 0.84)

  (dl-line "BAR_LABELS" (+ sxc 2.0) (+ sy0 11.3) (+ sxc 8.5) (+ sy0 7.0))
  (dl-line "BAR_LABELS" (+ sxc 8.5) (+ sy0 7.0) (+ sxc 13.5) (+ sy0 7.0))
  (dl-text "TEXT_LABELS" (+ sxc 14.2) (+ sy0 7.6) 2.15 "10%%c @ 1000 C/C" 0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" (+ sxc 14.2) (+ sy0 4.2) 2.15 "APPROX." 0.0 0 0 0.84)

  (dl-title-ul (+ sxc 5.0) 397.8 2.80 "TYPICAL DETAIL OF SUPPORTING" "")
  (dl-title-ul (+ sxc 5.0) 392.4 2.80 "ARRANGEMENT FOR CABLES" "")
)

;; ----------------------------------------------------------------------------
;; 6. COMPLETE CABLE COORDINATE TABLE (x = 22100..0) & CABLE SUMMARY TABLE
;; ----------------------------------------------------------------------------
(defun s04-draw-tables ( / tx0 ty1 wcol0 wcol1 wcol tx1 rh nst i xc yc cno
                          st-strs ys zs ytop-c ymid-c ybot-c
                          sx0 sy1 srh scols sxlist cx-list rdata row k xcur)
  ;; ---------------- TABLE 1: Cable No. 1..6 (x, y, z) Ordinate Table ----------------
  (setq tx0   14.8
        ty1   316.0
        wcol0 25.5
        wcol1 12.0
        wcol  28.45
        rh    7.15
        nst   21
        tx1   (+ tx0 wcol0 wcol1 (* nst wcol)))

  ;; Outer rectangle & header row
  (dl-rect "SCHEDULE_GRID" tx0 (- ty1 (* 13.0 rh)) tx1 ty1)
  (dl-line "SCHEDULE_GRID" tx0 (- ty1 rh) tx1 (- ty1 rh))
  (dl-line "SCHEDULE_GRID" (+ tx0 wcol0) (- ty1 (* 13.0 rh)) (+ tx0 wcol0) ty1)
  (dl-line "SCHEDULE_GRID" (+ tx0 wcol0 wcol1) (- ty1 (* 13.0 rh)) (+ tx0 wcol0 wcol1) ty1)

  (dl-text "SCHEDULE_TEXT" (+ tx0 (* 0.5 wcol0)) (- ty1 (* 0.5 rh)) 2.45 "Cable No." 0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" (+ tx0 wcol0 (* 0.5 wcol1)) (- ty1 (* 0.5 rh)) 2.45 "x" 0.0 1 2 0.85)

  (setq st-strs (s04-station-strs)
        i 0)
  (while (< i nst)
    (setq xcur (+ tx0 wcol0 wcol1 (* i wcol)))
    (if (> i 0)
      (dl-line "SCHEDULE_GRID" xcur (- ty1 (* 13.0 rh)) xcur ty1)
    )
    (dl-text "SCHEDULE_TEXT" (+ xcur (* 0.5 wcol)) (- ty1 (* 0.5 rh)) 2.40 (nth i st-strs) 0.0 1 2 0.82)
    (setq i (1+ i))
  )

  ;; 6 Cable Blocks (each has y-row and z-row)
  (setq cno 1)
  (while (<= cno 6)
    (setq ytop-c (- ty1 (* (+ 1 (* 2 (1- cno))) rh))
          ymid-c (- ytop-c rh)
          ybot-c (- ymid-c rh))
    ;; Sub-divider between y and z (from col1 to right edge) & full cable divider
    (dl-line "SCHEDULE_GRID" (+ tx0 wcol0) ymid-c tx1 ymid-c)
    (if (< cno 6)
      (dl-line "SCHEDULE_GRID" tx0 ybot-c tx1 ybot-c)
    )
    (dl-text "SCHEDULE_TEXT" (+ tx0 (* 0.5 wcol0)) (- ytop-c (* 0.5 rh)) 2.40 (strcat "Cable-" (itoa cno)) 0.0 1 2 0.82)
    (dl-text "SCHEDULE_TEXT" (+ tx0 wcol0 (* 0.5 wcol1)) (- ytop-c (* 0.5 rh)) 2.35 "y" 0.0 1 2 0.85)
    (dl-text "SCHEDULE_TEXT" (+ tx0 wcol0 (* 0.5 wcol1)) (- ymid-c (* 0.5 rh)) 2.35 "z" 0.0 1 2 0.85)

    (setq ys (s04-cab-y-strs cno)
          zs (s04-cab-z-strs cno)
          i  0)
    (while (< i nst)
      (setq xc (+ tx0 wcol0 wcol1 (* (+ i 0.5) wcol)))
      (dl-text "SCHEDULE_TEXT" xc (- ytop-c (* 0.5 rh)) 2.32 (nth i ys) 0.0 1 2 0.80)
      (dl-text "SCHEDULE_TEXT" xc (- ymid-c (* 0.5 rh)) 2.32 (nth i zs) 0.0 1 2 0.80)
      (setq i (1+ i))
    )
    (setq cno (1+ cno))
  )

  ;; ---------------- TABLE 2: Cable Length / Elongation / Angle / Strands / Force / UTS ----------------
  (setq sx0   14.8
        sy1   202.5
        srh   7.4
        scols '(24.0 54.0 74.0 48.0 44.0 46.0 44.0))

  (setq sxlist (list sx0)
        cx-list nil
        xcur sx0)
  (foreach cw scols
    (setq cx-list (append cx-list (list (+ xcur (* 0.5 cw)))))
    (setq xcur (+ xcur cw))
    (setq sxlist (append sxlist (list xcur)))
  )

  ;; Outer box (header height = 12.2, 6 rows * 7.4 = 44.4 -> total 56.6)
  (dl-rect "SCHEDULE_GRID" sx0 (- sy1 56.6) xcur sy1)
  (dl-line "SCHEDULE_GRID" sx0 (- sy1 12.2) xcur (- sy1 12.2))
  (foreach xv (cdr sxlist)
    (dl-line "SCHEDULE_GRID" xv (- sy1 56.6) xv sy1)
  )

  ;; Header labels
  (dl-text "SCHEDULE_TEXT" (nth 0 cx-list) (- sy1 6.10) 2.25 "Cable No." 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" (nth 1 cx-list) (- sy1 4.10) 2.15 "Total Length of Cable" 0.0 1 2 0.78)
  (dl-text "SCHEDULE_TEXT" (nth 1 cx-list) (- sy1 8.60) 2.20 "(m)" 0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" (nth 2 cx-list) (- sy1 4.10) 2.10 "Theoretical Elongation at Each End" 0.0 1 2 0.76)
  (dl-text "SCHEDULE_TEXT" (nth 2 cx-list) (- sy1 8.60) 2.20 "(mm)" 0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" (nth 3 cx-list) (- sy1 4.10) 2.15 "Emergence Angle of" 0.0 1 2 0.78)
  (dl-text "SCHEDULE_TEXT" (nth 3 cx-list) (- sy1 8.60) 2.20 "Cable" 0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" (nth 4 cx-list) (- sy1 6.10) 2.25 "No. of Strands" 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" (nth 5 cx-list) (- sy1 6.10) 2.25 "Jacking Force (T)" 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" (nth 6 cx-list) (- sy1 6.10) 2.25 "U.T.S (N/mm2)" 0.0 1 2 0.80)

  (setq rdata
    '(("1" "46.201" "134.987" "0.380" "19"           "307.704" "1860")
      ("2" "46.201" "134.987" "0.380" "19"           "307.704" "1860")
      ("3" "46.247" "168.609" "3.046" "19"           "384.630" "1860")
      ("4" "46.263" "168.614" "3.547" "10"           "202.437" "1860")
      ("5" "46.282" "168.629" "4.048" "12"           "242.924" "1860")
      ("6" "46.302" "168.643" "4.547" "12 + 4 Dummy" "242.924" "1860"))
  )

  (setq i 0)
  (while (< i 6)
    (setq yc (- sy1 12.2 (* (+ i 0.5) srh))
          row (nth i rdata))
    (if (< i 5)
      (dl-line "SCHEDULE_GRID" sx0 (- sy1 12.2 (* (1+ i) srh)) xcur (- sy1 12.2 (* (1+ i) srh)))
    )
    (setq k 0)
    (while (< k 7)
      (dl-text "SCHEDULE_TEXT" (nth k cx-list) yc 2.32 (nth k row) 0.0 1 2 0.82)
      (setq k (1+ k))
    )
    (setq i (1+ i))
  )
)

;; ----------------------------------------------------------------------------
;; 7. STRESSING SEQUENCE, LEGEND, REFERENCE DRAWINGS & FULL PRESTRESSING NOTES
;; ----------------------------------------------------------------------------
(defun s04-draw-notes-and-legend ( / xseq yseq xl yl xr yr xn yn lh)
  ;; ---------------- A. STRESSING SEQUENCE :- ----------------
  (setq xseq 14.8 yseq 135.5)
  (dl-text "VIEW_TITLES" xseq yseq 3.05 "STRESSING SEQUENCE :-" 0.0 0 0 0.86)
  (dl-line "VIEW_TITLES" xseq (- yseq 0.9) (+ xseq 54.0) (- yseq 0.9))

  (dl-text "NOTES" xseq (- yseq 6.2)  2.05 "1. STRESSING OF CABLE (4) (5) AND (6) SHALL BE DONE AFTER 14 DAYS OF CASTING OF GIRDER OR WHEN" 0.0 0 0 0.82)
  (dl-text "NOTES" (+ xseq 4.8) (- yseq 9.9)  2.05 "CUBE STRENGTH IS 45Mpa, WHICHEVER IS LATER." 0.0 0 0 0.82)
  (dl-text "NOTES" xseq (- yseq 14.6) 2.05 "2. STRESSING OF CABLE 3 SHALL BE DONE AFTER 28 DAYS AFTER CASTING OF CONCRETE OR WHEN" 0.0 0 0 0.82)
  (dl-text "NOTES" (+ xseq 4.8) (- yseq 18.3) 2.05 "CUBE STRENGTH IS 50Mpa. WHICHEVER IS LATER." 0.0 0 0 0.82)
  (dl-text "NOTES" xseq (- yseq 23.0) 2.05 "3. STRESSING OF CABLE (1) & (2) SHALL BE DONE SIMULTANEOUSLY." 0.0 0 0 0.82)

  ;; ---------------- B. LEGEND :- ----------------
  (setq xl 382.0 yl 200.5)
  (dl-text "VIEW_TITLES" xl yl 3.35 "LEGEND:-" 0.0 0 0 0.86)
  (dl-line "VIEW_TITLES" xl (- yl 0.9) (+ xl 25.0) (- yl 0.9))

  (dl-circle "BAR_LABELS" (+ xl 3.5) (- yl 9.0) 3.1)
  (dl-text "NOTES" (+ xl 9.8) (- yl 9.0) 2.15 "- INDICATES CABLE NUMBER" 0.0 0 2 0.82)

  (s04-sym-end-cable (+ xl 3.5) (- yl 20.5) 3.0 "")
  (dl-text "NOTES" (+ xl 9.8) (- yl 20.5) 2.15 "- INDICATES END OF CABLE" 0.0 0 2 0.82)

  (s04-sym-start-plan (+ xl 3.5) (- yl 32.0) 3.0 "")
  (dl-text "NOTES" (+ xl 9.8) (- yl 32.0) 2.15 "- INDICATES START OF CURVE IN PLAN" 0.0 0 2 0.82)

  (s04-sym-end-plan (+ xl 3.5) (- yl 43.5) 2.8 "")
  (dl-text "NOTES" (+ xl 9.8) (- yl 43.5) 2.15 "- INDICATES END OF CURVE IN PLAN" 0.0 0 2 0.82)

  (s04-sym-start-elev (+ xl 3.5) (- yl 55.0) 3.0 "")
  (dl-text "NOTES" (+ xl 9.8) (- yl 55.0) 2.15 "- INDICATES START OF CURVE IN ELEVATION" 0.0 0 2 0.82)

  (s04-sym-end-elev (+ xl 3.5) (- yl 66.5) 3.0 "")
  (dl-text "NOTES" (+ xl 9.8) (- yl 66.5) 2.15 "- INDICATES END OF CURVE IN ELEVATION" 0.0 0 2 0.82)

  ;; ---------------- C. REFERENCE DRAWINGS ----------------
  (setq xr 506.0 yr 188.0)
  (dl-text "VIEW_TITLES" xr yr 2.95 "REFERENCE DRAWINGS" 0.0 0 0 0.85)
  (dl-line "VIEW_TITLES" xr (- yr 0.9) (+ xr 51.0) (- yr 0.9))

  (setq yn (- yr 6.0) lh 3.55)
  (foreach line-txt
    '(("i) GA DRAWING FOR ROB AT ALWAR IN LIEU OF LC NO.113")
      ("   DRG. NO. VAYAM/IRCON/RUIDP/ROB/ALWAR/GAD-05")
      ("ii) GA FOR PSC BEAM SUPERSTRUCTRE FOR VIADUCT SPAN")
      ("   DRG. No. VAYAM/IRCON/RUIDP/ALWAR/ST-521")
      ("iii) DETAILS OF END BLOCK AND ANCHORAGE")
      ("   DRG. No. VAYAM/IRCON/RUIDP/ROB/ALWAR/ST-553")
      ("iv) REINFORCEMENT DETAILS OF LONGITUDINAL GIRDERS")
      ("   DRG. No. VAYAM/IRCON/RUIDP/ROB/ALWAR/ST-523")
      ("v) REINFORCEMENT DETAILS OF CROSS GIRDERS.")
      ("   DRG. No. VAYAM/IRCON/RUIDP/ROB/ALWAR/ST-524")
      ("vi) REINFORCEMENT DETAILS OF DECK SLAB.")
      ("   DRG. No. VAYAM/IRCON/RUIDP/ROB/ALWAR/ST-535 (2 sheets)"))
    (dl-text "NOTES" xr yn 1.92 (car line-txt) 0.0 0 0 0.80)
    (setq yn (- yn lh))
  )

  ;; ---------------- D. RIGHT COLUMN PRESTRESSING NOTES ----------------
  (setq xn 661.5 yn 580.0 lh 3.05)
  (dl-text "VIEW_TITLES" xn yn 3.65 "NOTES :-" 0.0 0 0 0.88)
  (dl-line "VIEW_TITLES" xn (- yn 1.0) (+ xn 25.0) (- yn 1.0))
  (setq yn (- yn 5.6))

  (foreach nline
    '("1.  ALL DIMENSIONS ARE IN MILLIMETERS AND LEVELS IN METERS"
      "    UNLESS OTHERWISE SPECIFIED."
      "2.  DIMENSIONS ARE NOT TO BE SCALED, ONLY WRITTEN DIMENSION ARE"
      "    TO BE FOLLOWED."
      "3.  GRADE OF CONCRETE IN VARIOUS COMPONENTS SHALL BE AS FOLLOWS."
      "    a)  PSC GIRDER --------------------------- M50"
      "    b)  DECK SLAB/CRASH BARRIER--------------- M40"
      "    c)  END DIAPHRAGM/INTERMEDIATE CROSS GIRDER---- M40")
    (dl-text "NOTES" xn yn 1.82 nline 0.0 0 0 0.80)
    (setq yn (- yn lh))
  )

  (setq yn (- yn 1.6))
  (dl-text "VIEW_TITLES" xn yn 2.65 "4.  PRE STRESSING SYSTEM" 0.0 0 0 0.85)
  (dl-line "VIEW_TITLES" (+ xn 5.5) (- yn 0.8) (+ xn 58.0) (- yn 0.8))
  (setq yn (- yn 4.2))

  (foreach nline
    '("    a) ALL PRE STRESSING STRANDS SHALL BE 15.2mm NOMINAL DIA. 7"
      "       PLY HIGH TENSILE STRANDS CONFORMING TO CLASS 2 OF"
      "       IS 14268-1995."
      "    b) HDPE SHEATHING SHALL BE USED FOR ALL CABLES"
      "    c) THE PARAMETERS ADOPTED FOR DESIGN ARE AS FOLLOWS:-"
      "        i)  ANCHORAGE TYPE --------------      19T15"
      "       ii)  SLIP AT EACH END ------------      6mm"
      "      iii)  MINIMUM SHEATH DIAMETER -----      107(ID)/124(OD)"
      "       iv)  COEFFICIENT OF FRICTION -----      mu = 0.17/RADIANS"
      "        v)  WOBBLE COEFFICIENT ----------      k = 0.0020/m"
      "       vi)  NOMINAL AREA OF EACH STRAND--      139 mm2"
      "      vii)  NOMINAL ULTIMATE BREAKING LOAD"
      "            OF EACH STRAND --------------      258.5 kN"
      "     viii)  MODULUS OF ELASTICITY OF HIGH"
      "            TENSILE STEEL ---------------      1.95*10^5 MPa")
    (dl-text "NOTES" xn yn 1.80 nline 0.0 0 0 0.80)
    (setq yn (- yn 2.95))
  )

  (setq yn (- yn 1.8))
  (dl-text "VIEW_TITLES" xn yn 2.65 "5.  PRE STRESSING OPERATION" 0.0 0 0 0.85)
  (dl-line "VIEW_TITLES" (+ xn 5.5) (- yn 0.8) (+ xn 64.0) (- yn 0.8))
  (setq yn (- yn 4.2))

  (foreach nline
    '("    a) ALL CABLES SHALL BE LAID IN SMOOTH CURVES PASSING"
      "       THROUGH THE GIVEN ORDINATES AND SHALL BE SUPPORTED"
      "       AT A SPACING NOT EXCEEDING 1000mm BY 16mm DIA"
      "       CROSS BAR TACK WELDED/ SECURELY HELD IN POSITION"
      "       WITH VERTICAL WEB REINFORCEMENT."
      "    b) MINIMUM RADIUS OF CURVES SHALL BE 10.6m"
      "    c) CABLE LENGTHS MENTIONED IN THE DRAWING ARE INCLUSIVE"
      "       OF 1000mm EXTRA AT EACH ANCHORAGE. TOTAL LENGTH OF"
      "       CABLE SHALL BE VERIFIED AT SITE."
      "    d) SEQUENCE OF PRE STRESSING WILL BE AS PER NOTES"
      "       WRITTEN BELOW TABLE-1"
      "    e) IN CASE OF ANY SHORTFALL OF EXTENSION"
      "       BALANCE STRANDS OF CABLE NO. (6) MAY BE STRESSED."
      "    f) GROUTING OF CABLES SHALL BE DONE IN SAME SEQUENCE AS STRESSING"
      "       AND SHALL CONFORM TO IRC:18-2000 AND ALSO TO MOST SPECIFICATION."
      "    g) THE BEARING SURFACE AFTER ALL THE PRE STRESSING OPERATION ARE"
      "       COMPLETED AND STRANDS ARE CUT, SHALL BE PAINTED WITH TWO COAT"
      "       OF EPOXY HAVING A DRY FILM THICKNESS OF 80 MICRONS PER COAT."
      "       THE ENTIRE RECESS SHALL THEN BE FILLED WITH CONCRETE OR NON"
      "       SHRINK/ PREPACKAGED MORTAR OR EPOXY CONCRETE."
      "    h) EXTENSIONS SHALL BE RECHECKED 24 HOURS AFTER ANCHORING TO"
      "       OBSERVE SLOW SLIPPAGE. THE MATTER SHALL BE REPORTED FOR"
      "       EXCESSIVE SLIPPAGE IF ANY."
      "    i) EXTENSIONS ARE GIVEN FOR HALF CABLE LENGTHS INCLUSIVE OF"
      "       600mm GRIP LENGTH AT EACH END. LOSS UPTO 6mm DUE TO SLIP"
      "       OF ANCHORAGE ARE NOT TO BE COMPENSATED DURING SITE OPERATIONS."
      "       JACK PRESSURE AND EXTENSIONS OF CABLES AT EACH END GIVEN"
      "       IN THE DRAWING SHALL BE VERIFIED AT SITE."
      "    j) INITIAL SLACKNESS IN THE PRE STRESSING CABLES SHALL BE REMOVED BY"
      "       APPLYING SMALL TENSION. THE INITIAL TENSION REQUIRED TO REMOVE"
      "       THE INITIAL SLACKNESS SHALL BE TAKEN AS THE STARTING POINT FOR"
      "       MEASURING ELONGATION AND CORRECTION SHALL BE APPLIED AS PER"
      "       CLAUSE 12.2.1.3 OF IS : 1343-1980"
      "    k) IN CASE THE CALCULATED ELONGATION AND THE JACK PRESSURE ARE"
      "       NOT ACHIEVED SIMULTANEOUSLY DURING PRE STRESSING OPERATION,"
      "       STRESSING SHALL BE CONTINUED/ AS PER NOTE NO. 8 GIVEN BELOW."
      "6.     THE EXTENSION GIVEN IN TABLE NO.1 SHALL BE MODIFIED AT SITE IN"
      "       CASE ACTUAL VALUE OF STRAND AREA 'A' AND MODULUS OF ELASTICITY 'E'"
      "       VARIES FROM THOSE ASSUMED IN DESIGN, REVISED EXTENSION SHALL"
      "       BE CALCULATED AS UNDER.")
    (dl-text "NOTES" xn yn 1.72 nline 0.0 0 0 0.77)
    (setq yn (- yn 2.75))
  )

  ;; Revised Extension Formula Box
  (setq yn (- yn 1.8))
  (dl-text "NOTES" (+ xn 6.5) (- yn 1.2) 1.80 "REVISED EXTENSION =" 0.0 0 2 0.80)
  (dl-text "NOTES" (+ xn 55.0) (+ yn 1.3) 1.78 "(139mm2 x 1.95x10^5)" 0.0 1 2 0.80)
  (dl-line "NOTES" (+ xn 33.0) (- yn 0.8) (+ xn 77.0) (- yn 0.8))
  (dl-text "NOTES" (+ xn 55.0) (- yn 2.9) 1.78 "(NEW AREA x NEW MODULUS)" 0.0 1 2 0.80)
  (setq yn (- yn 6.4))

  (foreach nline
    '("7.     THE EXTENSION OF CABLES SHALL BE VERIFIED FOR A FEW CABLES AT"
      "       SITE. IN CASE THE VALUE OF mu AND k ARE DIFFERENT THAN THOSE"
      "       CONSIDERED, EXTENSION SHALL BE SUITABLY MODIFIED AFTER APPROVAL"
      "       OF ENGINEER-IN-CHARGE."
      "8.     THE GRIP LENGTH FROM ANCHORAGE FACE TO GRIPPING POINT JACK"
      "       ASSUMED IN EXTENSION CALCULATION IS 600mm AND THE ADDITIONAL"
      "       LENGTH TAKEN FOR CUTTING IS 400mm. IF GRIP LENGTH VARIES THAN"
      "       THOSE CONSIDERED THE EXTENSIONS SHALL BE MODIFIED AS UNDER."
      "       NEW EXTENSION = EX+EX(GRIP-600)/(LENGTH OF CABLE-800)"
      "       WHERE EX IS EXTENSION SHOWN IN THE DRAWING.")
    (dl-text "NOTES" xn yn 1.72 nline 0.0 0 0 0.77)
    (setq yn (- yn 2.75))
  )

  (setq yn (- yn 1.6))
  (dl-text "VIEW_TITLES" (+ xn 3.0) yn 2.60 "SPECIAL NOTE FOR PRE STRESSING" 0.0 0 0 0.84)
  (dl-line "VIEW_TITLES" (+ xn 3.0) (- yn 0.8) (+ xn 73.0) (- yn 0.8))
  (setq yn (- yn 4.0))

  (foreach nline
    '("9.  * IF THE CALCULATED ELONGATION IS REACHED BEFORE THE CALCULATED"
      "      GAUGE PRESSURE IS OBTAINED CONTINUE TENSIONING TILL ATTAINING"
      "      THE CALCULATED GAUGE PRESSURE PROVIDED THE ELONGATION DOES"
      "      NOT EXCEED 1.05 TIMES THE CALCULATED ELONGATION, IF THIS"
      "      ELONGATION IS ACHIEVED BEFORE THE CALCULATED GAUGE PRESSURE"
      "      IS ATTAINED STOP STRESSING AND INFORM TO THE ENGINEER-IN-CHARGE."
      "    * IF THE CALCULATED ELONGATION HAS NOT BEEN REACHED CONTINUE"
      "      TENSIONING BY INTERVALS OF 5kg/sq cm UNTIL THE CALCULATED"
      "      ELONGATION IS REACHED PROVIDED THE GAUGE PRESSURE DOES NOT"
      "      EXCEED 1.05 TIMES THE CALCULATED GAUGE PRESSURE."
      "    * IF THE ELONGATION AT 1.05 TIMES THE CALCULATED GAUGE PRESSURE"
      "      IS LESS THAN 0.95 TIMES THE CALCULATED ELONGATION, THE"
      "      FOLLOWING MEASURES MUST BE TAKEN IN SUCCESSION TO DEFINE THE"
      "      CAUSE OF THIS LACK OF ELONGATION."
      "    i)  RECALIBRATE THE PRESSURE GAUGE."
      "   ii)  CHECK THE CORRECT FUNCTIONING OF THE JACK PUMP AND LEADS."
      "  iii)  DE-TENSION THE CABLE. SLIDE IT IN ITS DUCT TO CHECK THAT IT IS"
      "        NOT BLOCKED BY MORTAR WHICH HAS ENTERED THROUGH HOLES IN"
      "        THE SHEATH, RE TENSION THE CABLE IF FOUND FREE."
      "    * IF THE REQUIRED ELONGATION IS NOT OBTAINED FURTHER FINISHING"
      "      OPERATIONS SUCH AS CUTTING OR SEALING SHOULD NOT BE"
      "      UNDERTAKEN WITHOUT THE APPROVAL OF ENGINEER-IN-CHARGE.")
    (dl-text "NOTES" xn yn 1.68 nline 0.0 0 0 0.77)
    (setq yn (- yn 2.65))
  )
)

;; ----------------------------------------------------------------------------
;; 8. MASTER COMMANDS: CABLEPROF1  &  DLSD
;; ----------------------------------------------------------------------------
(defun c:CABLEPROF1 ( / *error* old-cmd old-osm old-fil old-lay old-col old-lt old-lts)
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

  (princ "\n[Design Line] Setting up 26 semantic layers & DimStyles (60, 40, 30)...")
  (dl-setup-layers-and-styles '(60 40 30))

  (princ "\n[Design Line] Generating S04 Cable Profile Sheet-1 (45m PSC I-Girder)...")
  (s04-draw-elevation)
  (s04-draw-plan)
  (s04-draw-sections-and-support)
  (s04-draw-tables)
  (s04-draw-notes-and-legend)
  (dl-draw-a1-border-and-titleblock
    "CABLE PROFILE FOR PSC BEAM SUPER STRUCTURE"
    "(SPAN 1x45.0m)"
    ""
    "---------------"
  )

  (setvar "CLAYER"   "0")
  (setvar "OSMODE"   old-osm)
  (setvar "FILLMODE" old-fil)
  (setvar "CECOLOR"  old-col)
  (setvar "CELTYPE"  old-lt)
  (command "_.REGEN")
  (command "_.ZOOM" "_.E")
  (setvar "CMDECHO"  old-cmd)
  (princ "\n[Design Line] SUCCESS! S04 Cable Profile Sheet-1 generated.")
  (princ)
)

(defun c:DLSD () (c:CABLEPROF1))

(princ "\n======================================================================")
(princ "\n DESIGN LINE AutoLISP: S04_CABLE_PROFILE_SH1.lsp Loaded")
(princ "\n Type  CABLEPROF1  (or  DLSD ) and press ENTER to generate drawing.")

;;; --- Zero-Click AutoCAD Vector PDF Plotter (Type PDFNOW or PDFCOLOR) ---
(vl-load-com)
(setq *DL_ACTIVE_SHEET* "S04_CABLE_PROFILE_SH1")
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
