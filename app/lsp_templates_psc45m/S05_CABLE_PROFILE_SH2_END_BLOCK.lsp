;; ============================================================================
;; DESIGN LINE CONSULTANCY SERVICES
;; FILE    : S05_CABLE_PROFILE_SH2_END_BLOCK.lsp
;; DRAWING : DETAILS OF END BLOCK (SPAN 1x45.0m) - CABLE PROFILE SH-2
;; SHEET   : A1 LANDSCAPE (841 x 594 mm) - MULTI-SCALE COLOR-CODED GFC SHEET
;;           * View at Support, Section A-A, B-B, C-C & Mesh M1      : 1:15 (GFC_DIM_10)
;;           * Typical Detail of Supporting Arrangement for Cables   : 1:20 (GFC_DIM_15)
;;           * Detail of 20 Dia Bursting Spiral (19T13 / 19T15)      : 1:7  (GFC_DIM_5)
;; USAGE   : Load in AutoCAD via APPLOAD -> Type Command: ENDBLOCK (or DLSD)
;; STANDARD: 26 Semantic AutoCAD Layers + ByLayer ACI Colors + Associative Dims
;; ============================================================================

;; ----------------------------------------------------------------------------
;; 0. PARAMETRIC & END-BLOCK REINFORCEMENT MANIFEST (*DL_PARAMS* & *DL_BARS*)
;; ----------------------------------------------------------------------------
(setq *DL_PARAMS*
  (list
    (cons "SHEET_CODE"            "S05_CABLE_PROFILE_SH2_END_BLOCK")
    (cons "SPAN_EXP_TO_EXP_MM"    45000.0)
    (cons "SPAN_CC_BEARING_MM"    43500.0)
    (cons "GIRDER_DEPTH_MM"       2800.0)
    (cons "TOP_FLANGE_WIDTH_MM"   1000.0)
    (cons "SUPPORT_WEB_WIDTH_MM"  800.0)
    (cons "END_BLOCK_WIDTH_MM"    900.0)
    (cons "END_BLOCK_ZONE_MM"     700.0)
    (cons "RECESS_DEPTH_MM"       150.0)
    (cons "BRG_OFFSET_FROM_END"   500.0)
    (cons "EXP_GAP_TO_BRG_MM"     750.0)
    (cons "MESH_M1_WIDTH_MM"      750.0)
    (cons "MESH_M1_LAYERS"        3)
    (cons "MESH_M1_SPACING_MM"    100.0)
    (cons "SPIRAL_DIA_MM"         280.0)
    (cons "SPIRAL_LENGTH_MM"      540.0)
    (cons "SPIRAL_PITCH_MM"       60.0)
    (cons "SPIRAL_TURNS"          9)
    (cons "STEEL_GRADE"           "Fe500D (IS:1786)")
  )
)

(setq *DL_BARS*
  '(
    ;; Complete End-Block Reinforcement Schedule + Bursting Mesh M1 + Spiral SP1 + Support SUP-1
    ;; Format: (mark dia_mm spacing_or_nos nos role shape_code length_mm)
    ("1"     16 "16 DIA 2 NOS."            2  "End-Block Outer Face Top/Bottom Framing U-Bars"             "U_BAR_800_800"        4340)
    ("1a"    16 "16 DIA 2 NOS."            2  "End-Block Outer Corner Vertical L-Bars"                     "L_BAR_800"            3540)
    ("2"     25 "25 DIA 6 NOS."            6  "Heavy Anchorage Zone Horizontal/Vertical U-Bars"            "U_BAR_1300_1300"      5340)
    ("2a"    25 "25 DIA 2 NOS."            2  "Heavy Bottom Inner Anchorage Framing U-Bars"                "U_BAR_1300_1300"      5340)
    ("3"     25 "25 DIA 2 NOS."            2  "Vertical Cranked Bar Behind Stepped Anchorage Recess"       "CRANKED_VERT_BAR"     2740)
    ("4"     25 "25 DIA 4 NOS."            4  "Lower Anchorage Pocket Vertical L-Bars Around Cables 1 & 2" "VERT_L_BAR"           1100)
    ("5"     25 "2L-25 DIA 7 NOS."         7  "Heavy Closed 2-Legged Shear/Bursting Stirrups in End Block" "CLOSED_STIRRUP_2L"    6920)
    ("M1"    12 "3 LAYERS @ 100 C/C"       3  "3-Layer End-Block Serpentine Bursting Mesh Type 'M1'"       "MESH_750x2520"       19800)
    ("SP1"   20 "6 NOS. (9x60=540, 19T13)" 6  "Helical Anchorage Bursting Spiral Around Trumpets 1..6"     "SPIRAL_280OD_540L"    8150)
    ("SUP-1" 10 "1000 C/C APPROX."         45 "Horizontal Cable Duct Support Bar Tied to Web Stirrups"     "SUPPORT_CRADLE_150"    300)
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
  (setvar "DIMEXE"   1.00)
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
  (dl-text "BAR_LABELS" cx cy (* r 0.78) lbl 0.0 1 2 0.82)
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
  (dl-text "TITLEBLOCK_TEXT" 776.0 32.2 3.15 t1 0.0 1 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 776.0 22.8 2.75 t2 0.0 1 2 0.84)
  (if (and t3 (> (strlen t3) 0))
    (dl-text "TITLEBLOCK_TEXT" 776.0 20.0 2.35 t3 0.0 1 2 0.82)
  )

  (dl-text "TITLEBLOCK_TEXT" 689.5 12.4 2.85 "DRG. NO. :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 776.0 12.4 3.00 drgno        0.0 1 2 0.84)
)

;; ----------------------------------------------------------------------------
;; 2. SPECIALIST END-BLOCK HELPERS (19-STRAND ANCHORAGE, INCLINED SPIRAL, CONES)
;; ----------------------------------------------------------------------------
;; End-of-cable Circle-in-Square mark [1..6] matching Consultant D08 cable tags
(defun s05-cable-sq (cx cy r lbl)
  (dl-rect "BAR_LABELS" (- cx r) (- cy r) (+ cx r) (+ cy r))
  (dl-circle "BAR_LABELS" cx cy (* r 0.90))
  (dl-text "BAR_LABELS" cx cy (* r 0.92) lbl 0.0 1 2 0.84)
)

;; Multi-strand 19T15 Anchorage Bearing Plate + 19-strand circle pattern (View at Support)
(defun s05-draw-19strand-face (cx cy / k ang r1 r2)
  ;; Outer bevelled bearing plate (280 x 280 mm -> 28 x 28 mm at 1:10) + inner collar
  (dl-rect "BEARING_STOPPER" (- cx 14.0) (- cy 14.0) (+ cx 14.0) (+ cy 14.0))
  (dl-rect "CONCRETE_HIDDEN" (- cx 15.8) (- cy 15.8) (+ cx 15.8) (+ cy 15.8))
  (dl-circle "PT_CABLES" cx cy 11.2)
  (dl-line "SECTION_CENTER" (- cx 16.5) cy (+ cx 16.5) cy)
  (dl-line "SECTION_CENTER" cx (- cy 16.5) cx (+ cy 16.5))

  ;; 1 center strand + 6 inner ring strands + 12 outer ring strands = 19 strands!
  (dl-dot cx cy 0.68)
  (setq r1 4.4 k 0)
  (while (< k 6)
    (setq ang (* pi (/ (float (* k 60)) 180.0)))
    (dl-dot (+ cx (* r1 (cos ang))) (+ cy (* r1 (sin ang))) 0.68)
    (setq k (1+ k))
  )
  (setq r2 8.6 k 0)
  (while (< k 12)
    (setq ang (* pi (/ (float (* k 30)) 180.0)))
    (dl-dot (+ cx (* r2 (cos ang))) (+ cy (* r2 (sin ang))) 0.68)
    (setq k (1+ k))
  )
)

;; Inclined Anchorage Trumpet + Bearing Plate + Bold Helical 20mm Bursting Spiral (9x60=540, 280 OD)
;; Drawn in longitudinal/plan section along emergence angle `ang-deg` (downward to right)
(defun s05-draw-inclined-trumpet-and-spiral (x0 y0 ang-deg len-duct / ar ux uy nx ny
                                             k s0 s1 sp-r xend yend nh)
  (setq ar (- 0.0 (* pi (/ (float ang-deg) 180.0)))
        ux (cos ar)
        uy (sin ar)
        nx (- uy)
        ny ux)

  ;; Bearing plate + wedge block inside recess (-3.6..0 mm) & hatched bearing collar
  (dl-poly "BEARING_STOPPER"
    (list
      (list (+ x0 (* -3.6 ux) (* -9.2 nx)) (+ y0 (* -3.6 uy) (* -9.2 ny)))
      (list (+ x0 (*  0.0 ux) (* -14.2 nx)) (+ y0 (*  0.0 uy) (* -14.2 ny)))
      (list (+ x0 (*  0.0 ux) (*  14.2 nx)) (+ y0 (*  0.0 uy) (*  14.2 ny)))
      (list (+ x0 (* -3.6 ux) (*  9.2 nx)) (+ y0 (* -3.6 uy) (*  9.2 ny)))
    )
    T
  )
  ;; Hatch strokes inside bearing plate collar
  (foreach nh '(-10.5 -7.5 -4.5 4.5 7.5 10.5)
    (dl-line "HATCH"
      (+ x0 (* -3.0 ux) (* nh nx))         (+ y0 (* -3.0 uy) (* nh ny))
      (+ x0 (*  0.0 ux) (* (+ nh 1.5) nx)) (+ y0 (*  0.0 uy) (* (+ nh 1.5) ny))
    )
  )
  ;; Protruding strand grip tails + wedge collars in recess
  (foreach noff '(-6.2 0.0 6.2)
    (dl-line "PT_CABLES"
      (+ x0 (* -9.2 ux) (* noff nx)) (+ y0 (* -9.2 uy) (* noff ny))
      (+ x0 (* -3.6 ux) (* noff nx)) (+ y0 (* -3.6 uy) (* noff ny))
    )
    (dl-poly "BEARING_STOPPER"
      (list
        (list (+ x0 (* -5.6 ux) (* (- noff 0.9) nx)) (+ y0 (* -5.6 uy) (* (- noff 0.9) ny)))
        (list (+ x0 (* -3.6 ux) (* (- noff 1.2) nx)) (+ y0 (* -3.6 uy) (* (- noff 1.2) ny)))
        (list (+ x0 (* -3.6 ux) (* (+ noff 1.2) nx)) (+ y0 (* -3.6 uy) (* (+ noff 1.2) ny)))
        (list (+ x0 (* -5.6 ux) (* (+ noff 0.9) nx)) (+ y0 (* -5.6 uy) (* (+ noff 0.9) ny)))
      )
      T
    )
  )
  ;; Stepped trumpet cone tapering into 12.4mm sheath duct
  (dl-line "BEARING_STOPPER"
    (+ x0 (* 0.0 ux) (*  11.8 nx)) (+ y0 (* 0.0 uy) (*  11.8 ny))
    (+ x0 (* 28.0 ux) (*  6.2 nx)) (+ y0 (* 28.0 uy) (*  6.2 ny))
  )
  (dl-line "BEARING_STOPPER"
    (+ x0 (* 0.0 ux) (* -11.8 nx)) (+ y0 (* 0.0 uy) (* -11.8 ny))
    (+ x0 (* 28.0 ux) (* -6.2 nx)) (+ y0 (* 28.0 uy) (* -6.2 ny))
  )
  ;; Sheath duct walls + cable centerline to right break line
  (dl-line "PT_DUCT"
    (+ x0 (* 28.0 ux) (*  6.2 nx)) (+ y0 (* 28.0 uy) (*  6.2 ny))
    (+ x0 (* len-duct ux) (*  6.2 nx)) (+ y0 (* len-duct uy) (*  6.2 ny))
  )
  (dl-line "PT_DUCT"
    (+ x0 (* 28.0 ux) (* -6.2 nx)) (+ y0 (* 28.0 uy) (* -6.2 ny))
    (+ x0 (* len-duct ux) (* -6.2 nx)) (+ y0 (* len-duct uy) (* -6.2 ny))
  )
  (setq xend (+ x0 (* (+ len-duct 3.0) ux))
        yend (+ y0 (* (+ len-duct 3.0) uy)))
  (dl-ltype-line "PT_CABLES" "CENTER"
    (+ x0 (* -10.5 ux)) (+ y0 (* -10.5 uy))
    xend yend
  )

  ;; Bold Double-Line 20mm Helical Bursting Spiral: 9 pitches x 6.0mm = 54.0mm long, r = +/-14.0mm (280 OD)
  (setq sp-r 14.0 k 0)
  (while (< k 9)
    (setq s0 (+ 2.0 (* k 6.0))
          s1 (+ s0 3.0))
    (dl-line "REBAR_STIRRUP"
      (+ x0 (* s0 ux) (* (- sp-r) nx))           (+ y0 (* s0 uy) (* (- sp-r) ny))
      (+ x0 (* s1 ux) (* sp-r nx))               (+ y0 (* s1 uy) (* sp-r ny))
    )
    (dl-line "REBAR_STIRRUP"
      (+ x0 (* (+ s0 1.15) ux) (* (- sp-r) nx))  (+ y0 (* (+ s0 1.15) uy) (* (- sp-r) ny))
      (+ x0 (* (+ s1 1.15) ux) (* sp-r nx))      (+ y0 (* (+ s1 1.15) uy) (* sp-r ny))
    )
    (dl-line "REBAR_STIRRUP"
      (+ x0 (* s1 ux) (* sp-r nx))               (+ y0 (* s1 uy) (* sp-r ny))
      (+ x0 (* (+ s0 6.0) ux) (* (- sp-r) nx))   (+ y0 (* (+ s0 6.0) uy) (* (- sp-r) ny))
    )
    (dl-dot (+ x0 (* (+ s0 0.58) ux) (* (- sp-r) nx)) (+ y0 (* (+ s0 0.58) uy) (* (- sp-r) ny)) 0.78)
    (dl-dot (+ x0 (* (+ s1 0.58) ux) (* sp-r nx))     (+ y0 (* (+ s1 0.58) uy) (* sp-r ny))     0.78)
    (setq k (1+ k))
  )
)

;; ----------------------------------------------------------------------------
;; 3. VIEW 1: VIEW AT SUPPORT (SCALE 1:15, GFC_DIM_10)
;; ----------------------------------------------------------------------------
(defun s05-draw-view-at-support ( / cx y0 hw-w hw-t ytop yc)
  (setq cx   86.0
        y0   278.0
        hw-w 40.0    ;; 800 support width
        hw-t 50.0    ;; 1000 top flange width
        ytop (+ y0 280.0))

  ;; Concrete End-Support Profile (800 bottom/web flaring to 1000 top flange)
  (dl-poly "CONCRETE"
    (list
      (list (- cx (- hw-w 2.5)) y0)
      (list (+ cx (- hw-w 2.5)) y0)
      (list (+ cx hw-w) (+ y0 2.5))
      (list (+ cx hw-w) (+ y0 258.0))
      (list (+ cx hw-t) (+ y0 264.0))
      (list (+ cx hw-t) ytop)
      (list (- cx hw-t) ytop)
      (list (- cx hw-t) (+ y0 264.0))
      (list (- cx hw-w) (+ y0 258.0))
      (list (- cx hw-w) (+ y0 2.5))
    )
    T
  )

  ;; T-shaped End Anchorage Recess Pocket Outline
  (dl-poly "CONCRETE"
    (list
      (list (- cx 36.5) (+ y0 6.5))
      (list (+ cx 36.5) (+ y0 6.5))
      (list (+ cx 36.5) (+ y0 44.0))
      (list (+ cx 18.5) (+ y0 44.0))
      (list (+ cx 18.5) (+ y0 228.5))
      (list (- cx 18.5) (+ y0 228.5))
      (list (- cx 18.5) (+ y0 44.0))
      (list (- cx 36.5) (+ y0 44.0))
    )
    T
  )
  ;; Inner bevelled recess step line
  (dl-poly "CONCRETE_HIDDEN"
    (list
      (list (- cx 34.0) (+ y0 9.0))
      (list (+ cx 34.0) (+ y0 9.0))
      (list (+ cx 34.0) (+ y0 41.5))
      (list (+ cx 16.2) (+ y0 41.5))
      (list (+ cx 16.2) (+ y0 226.0))
      (list (- cx 16.2) (+ y0 226.0))
      (list (- cx 16.2) (+ y0 41.5))
      (list (- cx 34.0) (+ y0 41.5))
    )
    T
  )

  ;; Vertical Centerline + Section A-A Cut Arrows
  (dl-ltype-line "SECTION_CENTER" "CENTER" cx (- y0 22.0) cx (+ ytop 20.0))
  (dl-line "SECTION_CENTER" cx (+ ytop 14.0) cx (+ ytop 23.0))
  (dl-solid3 "SECTION_CENTER" (- cx 4.8) (+ ytop 18.5) cx (+ ytop 23.0) cx (+ ytop 14.0))
  (dl-text "VIEW_TITLES" (- cx 8.2) (+ ytop 18.5) 3.8 "A" 0.0 1 2 0.88)

  (dl-line "SECTION_CENTER" cx (- y0 36.0) cx (- y0 26.5))
  (dl-solid3 "SECTION_CENTER" (- cx 4.8) (- y0 31.2) cx (- y0 26.5) cx (- y0 36.0))
  (dl-text "VIEW_TITLES" (- cx 8.2) (- y0 31.2) 3.8 "A" 0.0 1 2 0.88)

  ;; 6 Multi-Strand 19T15 Anchorage Plates & 19-Strand Patterns + Circle-in-Square Tags
  (s05-draw-19strand-face (- cx 20.0) (+ y0 25.0))
  (s05-draw-19strand-face (+ cx 20.0) (+ y0 25.0))
  (s05-cable-sq 29.5 (+ y0 25.0) 2.85 "1")
  (s05-cable-sq 29.5 (+ y0 17.0) 2.85 "2")
  (dl-ltype-line "SECTION_CENTER" "CENTER" 32.5 (+ y0 25.0) (+ cx 38.0) (+ y0 25.0))

  (foreach pair '((3 105.0) (4 140.0) (5 175.0) (6 210.0))
    (setq yc (+ y0 (cadr pair)))
    (s05-draw-19strand-face cx yc)
    (s05-cable-sq 29.5 yc 2.85 (itoa (car pair)))
    (dl-ltype-line "SECTION_CENTER" "CENTER" 32.5 yc (+ cx 40.0) yc)
  )

  ;; Associative Dimensions (GFC_DIM_10)
  (dl-dim-h "GFC_DIM_10" (- cx hw-t) (+ cx hw-t) ytop ytop (+ ytop 8.5) "")
  (dl-dim-h "GFC_DIM_10" (- cx hw-t) (- cx hw-w) (+ y0 258.0) (+ y0 258.0) (+ y0 251.0) "")
  (dl-dim-h "GFC_DIM_10" (+ cx hw-w) (+ cx hw-t) (+ y0 258.0) (+ y0 258.0) (+ y0 251.0) "")

  (dl-dim-h "GFC_DIM_10" (- cx hw-w) (- cx 20.0) y0 y0 (- y0 6.5) "")
  (dl-dim-h "GFC_DIM_10" (- cx 20.0) cx          y0 y0 (- y0 6.5) "")
  (dl-dim-h "GFC_DIM_10" cx (+ cx 20.0)          y0 y0 (- y0 6.5) "")
  (dl-dim-h "GFC_DIM_10" (+ cx 20.0) (+ cx hw-w) y0 y0 (- y0 6.5) "")
  (dl-dim-h "GFC_DIM_10" (- cx hw-w) (+ cx hw-w) y0 y0 (- y0 12.8) "")

  (dl-dim-v "GFC_DIM_10" y0          (+ y0 25.0)  (+ cx hw-w) (+ cx hw-w) (+ cx 51.5) "")
  (dl-dim-v "GFC_DIM_10" (+ y0 25.0) (+ y0 105.0) (+ cx hw-w) (+ cx hw-w) (+ cx 51.5) "")
  (dl-dim-v "GFC_DIM_10" (+ y0 105.0)(+ y0 140.0) (+ cx hw-w) (+ cx hw-w) (+ cx 51.5) "")
  (dl-dim-v "GFC_DIM_10" (+ y0 140.0)(+ y0 175.0) (+ cx hw-w) (+ cx hw-w) (+ cx 51.5) "")
  (dl-dim-v "GFC_DIM_10" (+ y0 175.0)(+ y0 210.0) (+ cx hw-w) (+ cx hw-w) (+ cx 51.5) "")
  (dl-dim-v "GFC_DIM_10" (+ y0 210.0) ytop        (+ cx hw-t) (+ cx hw-t) (+ cx 51.5) "")
  (dl-dim-v "GFC_DIM_10" y0           ytop        (+ cx hw-w) (+ cx hw-t) (+ cx 59.0) "")

  (dl-title-ul cx (- y0 20.5) 3.55 "VIEW AT SUPPORT" "(SCALE 1:15)")
)

;; ----------------------------------------------------------------------------
;; 4. VIEW 2: SECTION AT A-A (SHOWING ANCHORAGE REINF. DETAIL) (SCALE 1:15)
;; ----------------------------------------------------------------------------
(defun s05-draw-section-aa ( / xend y0 ytop ydk xexp xrec xbrg x700 xm1 xm2 xm3 xbrk
                             xv ym yc ang-txt)
  (setq xend 330.0
        y0   262.0
        ytop (+ y0 280.0)    ;; 542.0 Girder Top
        ydk  (+ ytop 24.0)   ;; 566.0 Deck Slab Top
        xexp (- xend 25.0)   ;; 305.0 C/L Exp Gap
        xrec (+ xend 15.0)   ;; 345.0 Anchorage Recess Face (150mm)
        xbrg (+ xend 50.0)   ;; 380.0 C/L Bearing (500mm from girder end)
        x700 (+ xend 70.0)   ;; 400.0 End of 700mm End-Block Zone / Layer-1 M1
        xm1  400.0
        xm2  410.0
        xm3  420.0
        xbrk 482.0)

  ;; Concrete Girder + Deck Slab + Stepped Anchorage Recess Outline
  (dl-line "CONCRETE" xend y0 xbrk y0)
  (dl-line "CONCRETE" xend y0 xend ytop)
  (dl-line "CONCRETE" xexp ytop xbrk ytop)
  (dl-line "CONCRETE" xexp ytop xexp ydk)
  (dl-line "CONCRETE" xexp ydk  xbrk ydk)
  ;; Expansion joint pocket at top-left of deck
  (dl-rect "CONCRETE" xexp (- ydk 16.0) (+ xexp 19.0) ydk)
  (dl-line "CONCRETE_HIDDEN" xexp (- ydk 16.0) (+ xexp 19.0) ydk)
  (dl-line "CONCRETE_HIDDEN" xexp ydk (+ xexp 19.0) (- ydk 16.0))
  ;; End diaphragm & flange lines extending right
  (dl-line "CONCRETE" x700 (+ y0 40.0) x700 (+ ytop -18.0))
  (dl-line "CONCRETE" x700 (+ ytop -18.0) xbrk (+ ytop -18.0))
  (dl-line "CONCRETE" x700 (+ ytop -22.0) xbrk (+ ytop -22.0))
  ;; Stepped recess back wall
  (dl-line "CONCRETE" xend (+ y0 8.0)   xrec (+ y0 8.0))
  (dl-line "CONCRETE" xrec (+ y0 8.0)   xrec (+ y0 232.0))
  (dl-line "CONCRETE" xend (+ y0 232.0) xrec (+ y0 232.0))
  ;; Right break line with zig-zag
  (dl-poly "CONCRETE"
    (list
      (list xbrk (- y0 4.0))
      (list xbrk (+ y0 140.0))
      (list (- xbrk 2.5) (+ y0 143.0))
      (list (+ xbrk 2.5) (+ y0 147.0))
      (list xbrk (+ y0 150.0))
      (list xbrk (+ ydk 4.0))
    )
    nil
  )

  ;; Centerlines: C/L Exp Gap & C/L Bearing
  (dl-ltype-line "SECTION_CENTER" "CENTER" xexp (- ytop 15.0) xexp (+ ydk 18.0))
  (dl-text "TEXT_LABELS" (- xexp 2.5) (+ ydk 19.2) 2.35 "C/L OF EXP. GAP" 0.0 0 0 0.84)
  (dl-ltype-line "SECTION_CENTER" "CENTER" xbrg (- y0 8.0) xbrg (+ ydk 18.0))
  (dl-text "TEXT_LABELS" (+ xbrg 2.0) (+ ydk 19.2) 2.35 "C/L OF BEARING" 0.0 0 0 0.84)
  (dl-dim-h "GFC_DIM_10" xexp xbrg ydk ydk (+ ydk 12.0) "")

  ;; End-Block Vertical Framing & Stirrup Bars (1, 1a, 2, 2a, 5) on REBAR_MAIN
  (foreach xv '(335.5 348.0 356.5 365.0 373.5 382.0 391.0 398.0)
    (dl-line "REBAR_MAIN" xv (+ y0 3.5) xv (+ ydk -6.0))
    (dl-dot xv (+ ydk -6.0) 0.78)
    (dl-dot xv (+ y0 3.5)   0.78)
  )
  ;; Outer L-bar 1a along end-face & top horizontal leg
  (dl-poly "REBAR_MAIN"
    (list (list 333.6 (+ y0 4.8)) (list 333.6 (+ ydk -6.0)) (list 413.5 (+ ydk -6.0)))
    nil
  )
  ;; Top & bottom horizontal U-bar legs (Bars 1, 2, 2a)
  (dl-line "REBAR_MAIN" 335.5 (+ y0 3.5)   482.0 (+ y0 3.5))
  (dl-line "REBAR_MAIN" 348.0 (+ y0 6.5)   482.0 (+ y0 6.5))
  ;; Cranked vertical bar 3 (25 dia 2 Nos.) behind stepped recess
  (dl-poly "REBAR_MAIN"
    (list (list 336.5 (+ y0 52.0)) (list 348.0 (+ y0 69.0)) (list 348.0 (+ y0 231.0)))
    nil
  )
  ;; Explicit Lower Anchorage Pocket L-bar 4 (25 dia 4 Nos.) around Cables 1 & 2
  (dl-poly "REBAR_MAIN"
    (list (list 342.0 (+ y0 58.0)) (list 342.0 (+ y0 5.0)) (list 370.0 (+ y0 5.0)))
    nil
  )

  ;; 3 Vertical Layers of 12mm MESH TYPE 'M1' at x = 400, 410, 420 (100 + 100 spacing)
  (foreach xm (list xm1 xm2 xm3)
    (dl-line "REBAR_MESH" xm (+ y0 3.5) xm (+ ytop -18.0))
    (setq ym (+ y0 10.0))
    (while (< ym (+ ytop -20.0))
      (dl-dot xm ym 0.72)
      (setq ym (+ ym 9.0))
    )
  )

  ;; 6 Angled Anchorage Trumpets + Bold Inclined 20mm Bursting Spirals (Cab 1/2, 3, 4, 5, 6)
  (s05-draw-inclined-trumpet-and-spiral xrec (+ y0 25.0)  0.380 137.0)
  (s05-draw-inclined-trumpet-and-spiral xrec (+ y0 105.0) 3.046 137.0)
  (s05-draw-inclined-trumpet-and-spiral xrec (+ y0 140.0) 3.547 137.0)
  (s05-draw-inclined-trumpet-and-spiral xrec (+ y0 175.0) 4.048 137.0)
  (s05-draw-inclined-trumpet-and-spiral xrec (+ y0 210.0) 4.547 137.0)

  ;; Left-side Cable Height Dimensions, Circle-in-Square Tags [1..6] & Emergence Angles
  (dl-dim-v "GFC_DIM_10" y0 ytop xend xend 193.0 "")
  (dl-dim-v "GFC_DIM_10" y0           (+ y0 25.0)  xrec xrec 218.0 "")
  (dl-dim-v "GFC_DIM_10" (+ y0 25.0)  (+ y0 105.0) xrec xrec 218.0 "")
  (dl-dim-v "GFC_DIM_10" (+ y0 105.0) (+ y0 140.0) xrec xrec 218.0 "")
  (dl-dim-v "GFC_DIM_10" (+ y0 140.0) (+ y0 175.0) xrec xrec 218.0 "")
  (dl-dim-v "GFC_DIM_10" (+ y0 175.0) (+ y0 210.0) xrec xrec 218.0 "")

  (s05-cable-sq 205.0 (+ y0 25.0) 2.85 "1")
  (s05-cable-sq 205.0 (+ y0 17.0) 2.85 "2")
  (dl-line "SECTION_CENTER" 208.0 (+ y0 25.0) xrec (+ y0 25.0))
  (dl-text "DIMENSIONS" 262.0 (+ y0 26.8) 2.25 "0.380%%d" 90.0 0 0 0.84)

  (foreach row '((3 105.0 "3.046%%d") (4 140.0 "3.547%%d") (5 175.0 "4.048%%d") (6 210.0 "4.547%%d"))
    (setq yc (+ y0 (cadr row))
          ang-txt (caddr row))
    (s05-cable-sq 205.0 yc 2.85 (itoa (car row)))
    (dl-line "SECTION_CENTER" 208.0 yc xrec yc)
    (dl-line "DIMENSIONS" 256.0 (+ yc 6.0) xrec yc)
    (dl-arc  "DIMENSIONS" xrec yc 82.0 175.5 180.0)
    (dl-text "DIMENSIONS" 252.0 (+ yc 2.0) 2.25 ang-txt 90.0 0 0 0.84)
  )

  ;; Section B-B (raised clear of Cable 6!) & Section C-C Cut Arrows across Section A-A
  (dl-line "SECTION_CENTER" 307.0 (+ y0 226.5) 318.0 (+ y0 226.5))
  (dl-solid3 "SECTION_CENTER" 312.5 (+ y0 222.0) 307.8 (+ y0 226.5) 317.2 (+ y0 226.5))
  (dl-text "VIEW_TITLES" 312.5 (+ y0 218.0) 3.4 "B" 0.0 1 2 0.88)

  (dl-line "SECTION_CENTER" 460.0 (+ y0 226.5) 471.0 (+ y0 226.5))
  (dl-solid3 "SECTION_CENTER" 465.5 (+ y0 222.0) 460.8 (+ y0 226.5) 470.2 (+ y0 226.5))
  (dl-text "VIEW_TITLES" 465.5 (+ y0 218.0) 3.4 "B" 0.0 1 2 0.88)

  (dl-line "SECTION_CENTER" 307.0 (+ y0 64.0) 318.0 (+ y0 64.0))
  (dl-solid3 "SECTION_CENTER" 312.5 (+ y0 59.5) 307.8 (+ y0 64.0) 317.2 (+ y0 64.0))
  (dl-text "VIEW_TITLES" 312.5 (+ y0 55.5) 3.4 "C" 0.0 1 2 0.88)

  (dl-line "SECTION_CENTER" 460.0 (+ y0 64.0) 471.0 (+ y0 64.0))
  (dl-solid3 "SECTION_CENTER" 465.5 (+ y0 59.5) 460.8 (+ y0 64.0) 470.2 (+ y0 64.0))
  (dl-text "VIEW_TITLES" 465.5 (+ y0 55.5) 3.4 "C" 0.0 1 2 0.88)

  ;; Bottom Dimensions on Section A-A (23 cover, 150, 350, 700, 100, 100)
  (dl-dim-v "GFC_DIM_10" y0 (+ y0 2.3) xend xend (- xend 8.5) "23")
  (dl-dim-h "GFC_DIM_10" xend xrec y0 y0 (- y0 15.0) "")
  (dl-dim-h "GFC_DIM_10" xrec xbrg y0 y0 (- y0 15.0) "")
  (dl-dim-h "GFC_DIM_10" xend x700 y0 y0 (- y0 21.8) "")
  (dl-dim-h "GFC_DIM_10" xm1  xm2  y0 y0 (- y0 18.2) "")
  (dl-dim-h "GFC_DIM_10" xm2  xm3  y0 y0 (- y0 18.2) "")

  ;; Yellow Bar-Mark Callout Bubbles (1, 1a, 2, 2a, 3, 4) + Spiral & Mesh Callouts
  (dl-bm 391.0 (+ ydk 12.5) 2.85 "1")
  (dl-text "TEXT_LABELS" 395.8 (+ ydk 12.5) 2.35 "+" 0.0 1 2 0.85)
  (dl-bm 401.2 (+ ydk 12.5) 2.85 "1a")
  (dl-line "BAR_LABELS" 391.0 (+ ydk 9.6) 391.0 (+ ydk -6.0))
  (dl-leader-bm 413.0 (+ ydk 12.5) 2.85 "2" 398.0 (+ ydk -6.0))

  (dl-leader-bm 315.0 (+ y0 85.0) 2.85 "1a" 333.6 (+ y0 78.0))
  (dl-leader-bm 315.0 (+ y0 73.0) 2.85 "3"  348.0 (+ y0 73.0))
  (dl-leader-bm 315.0 (+ y0 49.0) 2.85 "4"  342.0 (+ y0 49.0))

  (dl-leader-bm 371.5 (- y0 8.5)  2.85 "4"  364.0 (+ y0 5.0))
  (dl-leader-bm 386.0 (- y0 9.8)  2.85 "1"  382.0 (+ y0 3.5))
  (dl-leader-bm 396.8 (- y0 9.8)  2.85 "2a" 391.0 (+ y0 6.5))

  ;; Right callouts: 20 T SPIRAL (TYP.) & MESH TYPE 'M1' (IN 3 LAYERS)
  (dl-line "BAR_LABELS" 396.0 (+ y0 116.0) 462.0 (+ y0 116.0))
  (dl-text "TEXT_LABELS" 463.5 (+ y0 117.2) 2.35 "20 T SPIRAL" 0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" 463.5 (+ y0 113.0) 2.35 "(TYP.)"      0.0 0 0 0.84)

  (dl-line "BAR_LABELS" xm3 (+ y0 18.0) 450.0 (- y0 12.0))
  (dl-line "BAR_LABELS" 450.0 (- y0 12.0) 455.0 (- y0 12.0))
  (dl-text "TEXT_LABELS" 456.0 (- y0 11.0) 2.35 "MESH TYPE 'M1'" 0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" 456.0 (- y0 15.2) 2.35 "(IN 3 LAYERS)"  0.0 0 0 0.84)

  ;; Boxed Epoxy Mortar Recess Note at Bottom-Left of Section A-A (tight balanced width)
  (dl-rect "NOTES" 246.0 (- y0 24.5) 324.0 (- y0 2.5))
  (dl-line "BAR_LABELS" 324.0 (- y0 8.0) 338.0 (+ y0 14.0))
  (dl-text "NOTES" 248.2 (- y0 6.8)  2.02 "RECESS SHALL BE FILLED WITH"      0.0 0 0 0.80)
  (dl-text "NOTES" 248.2 (- y0 10.7) 2.02 "EPOXY MORTAR OR EQUIVALENT"       0.0 0 0 0.80)
  (dl-text "NOTES" 248.2 (- y0 14.6) 2.02 "MATERIAL VIZ. NITOBOND AFTER"     0.0 0 0 0.80)
  (dl-text "NOTES" 248.2 (- y0 18.5) 2.02 "STRESSING, GROUTING AND"          0.0 0 0 0.80)
  (dl-text "NOTES" 248.2 (- y0 22.4) 2.02 "CUTTING OF STRANDS."              0.0 0 0 0.80)

  (dl-title-ul 380.0 (- y0 28.0) 3.55 "SECTION AT A-A" "")
  (dl-text "VIEW_TITLES" 380.0 (- y0 33.2) 2.45 "(SHOWING ANCHORAGE REINF. DETAIL)" 0.0 1 0 0.84)
  (dl-text "VIEW_TITLES" 380.0 (- y0 37.5) 2.45 "(SCALE 1:15)" 0.0 1 0 0.84)
)

;; ----------------------------------------------------------------------------
;; 5. VIEW 3 & VIEW 4: SECTION AT B-B & SECTION AT C-C (SCALE 1:15, GFC_DIM_10)
;; ----------------------------------------------------------------------------
(defun s05-draw-plan-sections-bb-cc ( / x1 ycl hw xrec1 xbrg1 xm1a xm1b xm1c xbrk1 xv stp-xs
                                       x2 xrec2 xbrg2 xm2a xm2b xm2c xbrk2)
  ;; ---------------- A. SECTION AT B-B (SINGLE UPPER ANCHORAGE) ----------------
  (setq x1    82.0
        ycl   128.0
        hw    45.0     ;; 900mm width (450 + 450)
        xrec1 (+ x1 15.0)
        xbrg1 (+ x1 50.0)
        xm1a  (+ x1 70.0)
        xm1b  (+ x1 80.0)
        xm1c  (+ x1 90.0)
        xbrk1 (+ x1 138.0))

  ;; Concrete End-Block Plan Outline + Cross Diaphragm Nibs
  (dl-poly "CONCRETE"
    (list
      (list x1 (- ycl hw))
      (list xbrk1 (- ycl hw))
      (list xbrk1 (+ ycl hw))
      (list (+ xbrg1 18.0) (+ ycl hw))
      (list (+ xbrg1 18.0) (+ ycl hw 12.0))
      (list (- xbrg1 18.0) (+ ycl hw 12.0))
      (list (- xbrg1 18.0) (+ ycl hw))
      (list x1 (+ ycl hw))
    )
    nil
  )
  (dl-line "CONCRETE" x1 (- ycl hw) x1 (+ ycl hw))
  ;; Stepped single recess pocket in B-B
  (dl-poly "CONCRETE"
    (list
      (list x1    (- ycl 18.0))
      (list xrec1 (- ycl 16.0))
      (list xrec1 (+ ycl 16.0))
      (list x1    (+ ycl 18.0))
    )
    nil
  )
  ;; Right zig-zag break line
  (dl-poly "CONCRETE"
    (list
      (list xbrk1 (- ycl hw 3.5))
      (list xbrk1 (- ycl 2.0))
      (list (- xbrk1 2.2) (- ycl 1.0))
      (list (+ xbrk1 2.2) (+ ycl 1.0))
      (list xbrk1 (+ ycl 2.0))
      (list xbrk1 (+ ycl hw 3.5))
    )
    nil
  )

  ;; Centerlines
  (dl-ltype-line "SECTION_CENTER" "CENTER" (- x1 18.0) ycl (+ xbrk1 5.0) ycl)
  (dl-ltype-line "SECTION_CENTER" "CENTER" xbrg1 (- ycl hw 8.0) xbrg1 (+ ycl hw 18.0))
  (dl-text "TEXT_LABELS" (- xbrg1 8.0) (+ ycl hw 19.5) 2.35 "C/L OF BEARING" 0.0 0 0 0.84)

  ;; Closed 2L-25mm Stirrups (Bar 5, 7 Nos.) + Perimeter Rebar Dots (Bars 1, 1a, 3)
  (dl-rect "REBAR_MAIN" (+ x1 3.8) (- ycl (- hw 3.8)) (- xbrk1 4.0) (+ ycl (- hw 3.8)))
  (setq stp-xs nil xv (+ x1 16.0))
  (while (<= (length stp-xs) 6)
    (setq stp-xs (append stp-xs (list xv)))
    (dl-ltype-line "REBAR_STIRRUP" "DASHED" xv (- ycl (- hw 3.8)) xv (+ ycl (- hw 3.8)))
    (dl-dot xv (+ ycl (- hw 3.8)) 0.80)
    (dl-dot xv (- ycl (- hw 3.8)) 0.80)
    (setq xv (+ xv 9.0))
  )
  ;; Outer end corner dots & Girder Reinf dots
  (dl-dot (+ x1 6.0) (+ ycl (- hw 3.8)) 0.80)
  (dl-dot (+ x1 6.0) (- ycl (- hw 3.8)) 0.80)
  (dl-dot (+ x1 5.5) (+ ycl 21.0) 0.80)
  (dl-dot (+ x1 5.5) (- ycl 21.0) 0.80)
  (foreach gx (list (+ xm1a 5.0) (+ xm1b 5.0) (+ xm1c 5.0))
    (dl-dot gx (+ ycl (- hw 3.8)) 0.80)
    (dl-dot gx (- ycl (- hw 3.8)) 0.80)
  )

  ;; Inner Horizontal U-Bar '2' (25 dia 6 Nos.) flanking the 20 dia Spiral in B-B!
  (dl-poly "REBAR_MAIN"
    (list
      (list (+ xm1a -1.5) (+ ycl 15.8))
      (list (+ xrec1 1.5) (+ ycl 15.8))
      (list (+ xrec1 1.5) (- ycl 15.8))
      (list (+ xm1a -1.5) (- ycl 15.8))
    )
    nil
  )

  ;; 3 Layers of Mesh M1 in Plan Section
  (foreach xm (list xm1a xm1b xm1c)
    (dl-line "REBAR_MESH" xm (- ycl (- hw 3.8)) xm (+ ycl (- hw 3.8)))
    (foreach dy '(-36.0 -24.0 -12.0 12.0 24.0 36.0)
      (dl-dot xm (+ ycl dy) 0.72)
    )
  )

  ;; Single Central Trumpet + Bold 20mm Helical Bursting Spiral
  (s05-draw-inclined-trumpet-and-spiral xrec1 ycl 0.0 120.0)

  ;; Associative Dimensions on Section B-B (GFC_DIM_10)
  (dl-dim-v "GFC_DIM_10" (- ycl hw) ycl x1 x1 (- x1 16.0) "")
  (dl-dim-v "GFC_DIM_10" ycl (+ ycl hw) x1 x1 (- x1 16.0) "")
  (dl-dim-v "GFC_DIM_10" (- ycl hw) (+ ycl hw) xbrk1 xbrk1 (+ xbrk1 8.5) "")
  (dl-dim-h "GFC_DIM_10" x1 xrec1 (- ycl hw) (- ycl hw) (- ycl hw 8.5) "")
  (dl-dim-h "GFC_DIM_10" (- xbrg1 15.0) xbrg1 (- ycl hw) (- ycl hw) (- ycl hw 8.5) "")
  (dl-dim-h "GFC_DIM_10" xbrg1 (+ xbrg1 15.0) (- ycl hw) (- ycl hw) (- ycl hw 8.5) "")
  (dl-dim-h "GFC_DIM_10" xm1a xm1b (- ycl hw) (- ycl hw) (- ycl hw 8.5) "")
  (dl-dim-h "GFC_DIM_10" xm1b xm1c (- ycl hw) (- ycl hw) (- ycl hw 8.5) "")

  ;; Circle-in-Square Cable Tags [5]-[4]-[3] & Bar-Mark Bubbles on Section B-B
  (s05-cable-sq (- x1 35.5) ycl 2.65 "5")
  (s05-cable-sq (- x1 28.8) ycl 2.65 "4")
  (s05-cable-sq (- x1 22.1) ycl 2.65 "3")
  (dl-leader-bm (- x1 16.0) (+ ycl hw 10.5) 2.75 "1"  (+ x1 6.0) (+ ycl (- hw 3.8)))
  (dl-leader-bm (- x1 16.0) (+ ycl hw 3.0)  2.75 "1a" (+ x1 5.5) (+ ycl 21.0))
  (dl-leader-bm (+ x1 8.0)  (+ ycl hw 10.5) 2.75 "3"  (+ xrec1 2.5) (+ ycl 18.0))
  (dl-leader-bm (- x1 16.0) (- ycl hw 3.0)  2.75 "1a" (+ x1 5.5) (- ycl 21.0))
  (dl-leader-bm (- x1 16.0) (- ycl hw 10.5) 2.75 "1"  (+ x1 6.0) (- ycl (- hw 3.8)))
  ;; (2) pointing directly to inner U-bar '2' flanking spiral!
  (dl-leader-bm (+ xbrg1 16.0) (- ycl hw 12.5) 2.75 "2" (+ xbrg1 8.0) (- ycl 15.8))

  ;; 7-tick comb collector for 2L-25 dia STP. 7 NOS.
  (dl-text "TEXT_LABELS" (- x1 6.0) (+ ycl hw 21.5) 2.30 "2L-25%%c"    0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" (- x1 6.0) (+ ycl hw 17.2) 2.30 "STP. 7 NOS." 0.0 0 0 0.84)
  (dl-poly "BAR_LABELS" (list (list (+ x1 16.5) (+ ycl hw 21.5)) (list (+ x1 25.0) (+ ycl hw 21.5)) (list (+ x1 25.0) (+ ycl 26.5))) nil)
  (dl-line "BAR_LABELS" (car stp-xs) (+ ycl 26.5) (nth 6 stp-xs) (+ ycl 26.5))
  (foreach sx stp-xs
    (dl-arrow "BAR_LABELS" (+ sx 2.2) (+ ycl 26.5) sx (+ ycl 26.5) 1.5 0.50)
  )

  ;; Top-right & Bottom-right GIRDER REINF. + SPIRAL + MESH M1 callouts
  (dl-line "BAR_LABELS" (+ xrec1 32.0) (+ ycl 14.0) (+ xm1a 10.0) (+ ycl hw 19.5))
  (dl-line "BAR_LABELS" (+ xm1a 5.0) (+ ycl (- hw 3.8)) (+ xm1a 10.0) (+ ycl hw 14.2))
  (dl-line "BAR_LABELS" xm1b (+ ycl 24.0) (+ xm1a 10.0) (+ ycl hw 9.0))
  (dl-text "TEXT_LABELS" (+ xm1a 11.5) (+ ycl hw 19.0) 2.30 "20%%c SPIRAL (TYP.)" 0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" (+ xm1a 11.5) (+ ycl hw 13.8) 2.30 "GIRDER REINF."       0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" (+ xm1a 11.5) (+ ycl hw 8.6)  2.30 "MESH TYPE 'M1'"      0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" (+ xm1a 11.5) (+ ycl hw 4.4)  2.30 "(IN 3 LAYERS)"       0.0 0 0 0.84)

  ;; Bottom-right GIRDER REINF. leader (matching Consultant B-B!)
  (dl-poly "BAR_LABELS" (list (list (+ xm1a 5.0) (- ycl (- hw 3.8))) (list (+ xm1a 5.0) (- ycl hw 14.5)) (list (+ xm1a 10.5) (- ycl hw 14.5))) nil)
  (dl-arrow "BAR_LABELS" (+ xm1a 5.0) (- ycl hw 8.0) (+ xm1a 5.0) (- ycl (- hw 3.8)) 1.6 0.55)
  (dl-text "TEXT_LABELS" (+ xm1a 11.5) (- ycl hw 15.2) 2.30 "GIRDER REINF." 0.0 0 0 0.84)

  (dl-title-ul (+ x1 66.0) (- ycl hw 21.5) 3.55 "SECTION AT B-B" "(SCALE 1:15)")

  ;; ---------------- B. SECTION AT C-C (TWIN LOWER ANCHORAGES 1 & 2) ----------------
  (setq x2    338.0
        xrec2 (+ x2 15.0)
        xbrg2 (+ x2 50.0)
        xm2a  (+ x2 70.0)
        xm2b  (+ x2 80.0)
        xm2c  (+ x2 90.0)
        xbrk2 (+ x2 138.0))

  (dl-poly "CONCRETE"
    (list
      (list x2 (- ycl hw))
      (list xbrk2 (- ycl hw))
      (list xbrk2 (+ ycl hw))
      (list (+ xbrg2 18.0) (+ ycl hw))
      (list (+ xbrg2 18.0) (+ ycl hw 12.0))
      (list (- xbrg2 18.0) (+ ycl hw 12.0))
      (list (- xbrg2 18.0) (+ ycl hw))
      (list x2 (+ ycl hw))
    )
    nil
  )
  (dl-line "CONCRETE" x2 (- ycl hw) x2 (+ ycl hw))
  ;; Wide twin recess pocket in C-C
  (dl-poly "CONCRETE"
    (list
      (list x2    (- ycl 36.5))
      (list xrec2 (- ycl 34.5))
      (list xrec2 (+ ycl 34.5))
      (list x2    (+ ycl 36.5))
    )
    nil
  )
  (dl-poly "CONCRETE"
    (list
      (list xbrk2 (- ycl hw 3.5))
      (list xbrk2 (- ycl 2.0))
      (list (- xbrk2 2.2) (- ycl 1.0))
      (list (+ xbrk2 2.2) (+ ycl 1.0))
      (list xbrk2 (+ ycl 2.0))
      (list xbrk2 (+ ycl hw 3.5))
    )
    nil
  )

  (dl-ltype-line "SECTION_CENTER" "CENTER" (- x2 8.0) ycl (+ xbrk2 5.0) ycl)
  (dl-ltype-line "SECTION_CENTER" "CENTER" xbrg2 (- ycl hw 8.0) xbrg2 (+ ycl hw 18.0))
  (dl-text "TEXT_LABELS" (- xbrg2 8.0) (+ ycl hw 19.5) 2.35 "C/L OF BEARING" 0.0 0 0 0.84)

  ;; Stirrups (7 Nos.) & Perimeter Rebar Dots + 4 Nos. of Vertical L-Bar '4' (2 outer + 2 inner!)
  (dl-rect "REBAR_MAIN" (+ x2 3.8) (- ycl (- hw 3.8)) (- xbrk2 4.0) (+ ycl (- hw 3.8)))
  (setq stp-xs nil xv (+ x2 16.0))
  (while (<= (length stp-xs) 6)
    (setq stp-xs (append stp-xs (list xv)))
    (dl-ltype-line "REBAR_STIRRUP" "DASHED" xv (- ycl (- hw 3.8)) xv (+ ycl (- hw 3.8)))
    (dl-dot xv (+ ycl (- hw 3.8)) 0.80)
    (dl-dot xv (- ycl (- hw 3.8)) 0.80)
    (setq xv (+ xv 9.0))
  )
  (dl-dot (+ x2 6.0) (+ ycl (- hw 3.8)) 0.80)
  (dl-dot (+ x2 6.0) (- ycl (- hw 3.8)) 0.80)
  ;; 4 Vertical L-bars '4' (25 dia 4 Nos.): 2 outer at +/-35.5 and 2 inner at +/-4.5!
  (dl-dot (+ xrec2 3.5) (+ ycl 35.5) 0.85)
  (dl-dot (+ xrec2 3.5) (+ ycl 4.5)  0.85)
  (dl-dot (+ xrec2 3.5) (- ycl 4.5)  0.85)
  (dl-dot (+ xrec2 3.5) (- ycl 35.5) 0.85)
  (foreach gx (list (+ xm2a 5.0) (+ xm2b 5.0) (+ xm2c 5.0))
    (dl-dot gx (+ ycl (- hw 3.8)) 0.80)
    (dl-dot gx (- ycl (- hw 3.8)) 0.80)
  )

  (foreach xm (list xm2a xm2b xm2c)
    (dl-line "REBAR_MESH" xm (- ycl (- hw 3.8)) xm (+ ycl (- hw 3.8)))
    (foreach dy '(-38.0 -26.0 -10.0 0.0 10.0 26.0 38.0)
      (dl-dot xm (+ ycl dy) 0.72)
    )
  )

  ;; TWIN Trumpets & TWIN Bold 20mm Helical Bursting Spirals at ycl +/- 20.0 (400 c/c)
  (s05-draw-inclined-trumpet-and-spiral xrec2 (+ ycl 20.0) 0.0 120.0)
  (s05-draw-inclined-trumpet-and-spiral xrec2 (- ycl 20.0) 0.0 120.0)

  (s05-cable-sq (- x2 28.5) (+ ycl 20.0) 2.65 "1")
  (s05-cable-sq (- x2 28.5) (- ycl 20.0) 2.65 "2")
  (dl-line "SECTION_CENTER" (- x2 25.8) (+ ycl 20.0) xrec2 (+ ycl 20.0))
  (dl-line "SECTION_CENTER" (- x2 25.8) (- ycl 20.0) xrec2 (- ycl 20.0))

  ;; Associative Dimensions on Section C-C (GFC_DIM_10)
  (dl-dim-v "GFC_DIM_10" (+ ycl (- hw 2.6)) (+ ycl hw) x2 x2 (- x2 9.0) "26")
  (dl-dim-v "GFC_DIM_10" (- ycl hw) (- ycl (- hw 2.6)) x2 x2 (- x2 9.0) "26")
  (dl-dim-v "GFC_DIM_10" (+ ycl 20.0) (+ ycl hw) x2 x2 (- x2 18.0) "")
  (dl-dim-v "GFC_DIM_10" (- ycl 20.0) (+ ycl 20.0) x2 x2 (- x2 18.0) "")
  (dl-dim-v "GFC_DIM_10" (- ycl hw) (- ycl 20.0) x2 x2 (- x2 18.0) "")
  (dl-dim-v "GFC_DIM_10" (- ycl hw) (+ ycl hw) xbrk2 xbrk2 (+ xbrk2 8.5) "")

  (dl-dim-h "GFC_DIM_10" x2 xrec2 (- ycl hw) (- ycl hw) (- ycl hw 15.5) "")
  (dl-dim-h "GFC_DIM_10" (- xbrg2 15.0) xbrg2 (- ycl hw) (- ycl hw) (- ycl hw 8.5) "")
  (dl-dim-h "GFC_DIM_10" xbrg2 (+ xbrg2 15.0) (- ycl hw) (- ycl hw) (- ycl hw 8.5) "")
  (dl-dim-h "GFC_DIM_10" xm2a xm2b (- ycl hw) (- ycl hw) (- ycl hw 8.5) "")
  (dl-dim-h "GFC_DIM_10" xm2b xm2c (- ycl hw) (- ycl hw) (- ycl hw 8.5) "")

  ;; Yellow Bar-Mark Bubbles & Forked (4) Leader on Section C-C (All 4 Nos. of '4' Verified!)
  (dl-leader-bm (+ x2 18.5) (+ ycl hw 8.5)  2.75 "4"  (+ xrec2 3.5) (+ ycl 35.5))
  (dl-bm (- x2 11.5) (+ ycl 10.5) 2.75 "4")
  (dl-poly "BAR_LABELS" (list (list (- x2 8.7) (+ ycl 10.5)) (list (- x2 5.0) (+ ycl 10.5)) (list (- x2 5.0) (- ycl 4.5)) (list (+ xrec2 3.5) (- ycl 4.5))) nil)
  (dl-line "BAR_LABELS" (- x2 5.0) (+ ycl 4.5) (+ xrec2 3.5) (+ ycl 4.5))
  (dl-arrow "BAR_LABELS" (+ xrec2 0.0) (+ ycl 4.5) (+ xrec2 3.5) (+ ycl 4.5) 1.5 0.50)
  (dl-arrow "BAR_LABELS" (+ xrec2 0.0) (- ycl 4.5) (+ xrec2 3.5) (- ycl 4.5) 1.5 0.50)

  (dl-leader-bm (+ x2 6.0)  (- ycl hw 8.5)  2.75 "1"  (+ x2 6.0) (- ycl (- hw 3.8)))
  (dl-leader-bm (+ x2 18.5) (- ycl hw 8.5)  2.75 "4"  (+ xrec2 3.5) (- ycl 35.5))
  (dl-leader-bm (+ xbrg2 18.0) (- ycl hw 12.5) 2.75 "2a" (+ xbrg2 12.0) (- ycl (- hw 3.8)))

  ;; 7-tick comb collector for 2L-25 dia STP. 7 NOS. in C-C
  (dl-text "TEXT_LABELS" (- x2 4.0) (+ ycl hw 21.5) 2.30 "2L-25%%c"    0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" (- x2 4.0) (+ ycl hw 17.2) 2.30 "STP. 7 NOS." 0.0 0 0 0.84)
  (dl-poly "BAR_LABELS" (list (list (+ x2 18.5) (+ ycl hw 21.5)) (list (+ x2 34.0) (+ ycl hw 21.5)) (list (+ x2 34.0) ycl)) nil)
  (dl-line "BAR_LABELS" (car stp-xs) ycl (nth 6 stp-xs) ycl)
  (foreach sx stp-xs
    (dl-arrow "BAR_LABELS" (+ sx 2.2) ycl sx ycl 1.5 0.50)
  )

  ;; Top-right & Bottom-right GIRDER REINF. + SPIRAL + MESH M1 callouts
  (dl-line "BAR_LABELS" (+ xrec2 32.0) (+ ycl 34.0) (+ xm2a 10.0) (+ ycl hw 19.5))
  (dl-line "BAR_LABELS" (+ xm2a 5.0) (+ ycl (- hw 3.8)) (+ xm2a 10.0) (+ ycl hw 14.2))
  (dl-line "BAR_LABELS" xm2b (+ ycl 26.0) (+ xm2a 10.0) (+ ycl hw 9.0))
  (dl-text "TEXT_LABELS" (+ xm2a 11.5) (+ ycl hw 19.0) 2.30 "20%%c SPIRAL (TYP.)" 0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" (+ xm2a 11.5) (+ ycl hw 13.8) 2.30 "GIRDER REINF."       0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" (+ xm2a 11.5) (+ ycl hw 8.6)  2.30 "MESH TYPE 'M1'"      0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" (+ xm2a 11.5) (+ ycl hw 4.4)  2.30 "(IN 3 LAYERS)"       0.0 0 0 0.84)

  ;; Bottom-right GIRDER REINF. leader (matching Consultant C-C!)
  (dl-poly "BAR_LABELS" (list (list (+ xm2a 5.0) (- ycl (- hw 3.8))) (list (+ xm2a 5.0) (- ycl hw 14.5)) (list (+ xm2a 10.5) (- ycl hw 14.5))) nil)
  (dl-arrow "BAR_LABELS" (+ xm2a 5.0) (- ycl hw 8.0) (+ xm2a 5.0) (- ycl (- hw 3.8)) 1.6 0.55)
  (dl-text "TEXT_LABELS" (+ xm2a 11.5) (- ycl hw 15.2) 2.30 "GIRDER REINF." 0.0 0 0 0.84)

  (dl-title-ul (+ x2 66.0) (- ycl hw 21.5) 3.55 "SECTION AT C-C" "(SCALE 1:15)")
)

;; ----------------------------------------------------------------------------
;; 6. VIEW 5: DETAIL OF 12mm MESH TYPE 'M1' (IN 3 LAYERS) (SCALE 1:15, GFC_DIM_10)
;; ----------------------------------------------------------------------------
(defun s05-draw-mesh-m1 ( / cx y0 hw-w hw-t ytop xm-l xm-r xlist ycur dy side yc)
  (setq cx   596.0
        y0   278.0
        hw-w 40.0    ;; 800 support outline
        hw-t 50.0    ;; 1000 top flange outline
        ytop (+ y0 280.0)
        xm-l (- cx 37.5)   ;; 750mm mesh width (-37.5 .. +37.5)
        xm-r (+ cx 37.5))

  ;; Continuous Solid Concrete Girder End Profile Around Mesh M1 (matching Consultant!)
  (dl-poly "CONCRETE"
    (list
      (list (- cx hw-w) y0)
      (list (+ cx hw-w) y0)
      (list (+ cx hw-w) (+ y0 258.0))
      (list (+ cx hw-t) (+ y0 264.0))
      (list (+ cx hw-t) ytop)
      (list (- cx hw-t) ytop)
      (list (- cx hw-t) (+ y0 264.0))
      (list (- cx hw-w) (+ y0 258.0))
    )
    T
  )

  ;; Vertical Mesh Bars at 90 + 170 + 230 + 170 + 90 = 750 mm
  (setq xlist
    (list
      xm-l
      (+ xm-l 9.0)
      (+ xm-l 26.0)
      (+ xm-l 49.0)
      (+ xm-l 66.0)
      xm-r
    )
  )
  (foreach xv xlist
    (dl-line "REBAR_MESH" xv (+ y0 4.0) xv (+ y0 237.0))
  )
  ;; Top & bottom U-bend closures + top-corner D-hooks on vertical mesh loops
  (dl-arc "REBAR_MESH" (+ xm-l 4.5)  (+ y0 232.5) 4.5 0.0 180.0)
  (dl-arc "REBAR_MESH" (+ xm-l 17.5) (+ y0 228.5) 8.5 0.0 180.0)
  (dl-arc "REBAR_MESH" (+ xm-l 57.5) (+ y0 228.5) 8.5 0.0 180.0)
  (dl-arc "REBAR_MESH" (+ xm-l 70.5) (+ y0 232.5) 4.5 0.0 180.0)
  (dl-arc "REBAR_MESH" (+ xm-l 2.2)  (+ y0 234.8) 2.2 270.0 90.0)
  (dl-arc "REBAR_MESH" (- xm-r 2.2)  (+ y0 234.8) 2.2 90.0 270.0)
  (dl-arc "REBAR_MESH" (+ xm-l 17.5) (+ y0 12.5)  8.5 180.0 360.0)
  (dl-arc "REBAR_MESH" (+ xm-l 57.5) (+ y0 12.5)  8.5 180.0 360.0)

  ;; Horizontal Mesh Wires & Serpentine Side U-Loops (Exact Pitch Sequence)
  (setq ycur (+ y0 4.0)
        side 1)
  (dl-line "REBAR_MESH" xm-l ycur xm-r ycur)
  (foreach dy '(7.0 7.0 17.0 9.0 9.0 9.0 9.0 9.0 26.0 9.0 9.0 17.0 9.0 9.0 17.0 9.0 9.0 17.0 9.0 9.0)
    (if (= side 1)
      (dl-arc "REBAR_MESH" (- xm-r (* 0.5 dy)) (+ ycur (* 0.5 dy)) (* 0.5 dy) 270.0 90.0)
      (dl-arc "REBAR_MESH" (+ xm-l (* 0.5 dy)) (+ ycur (* 0.5 dy)) (* 0.5 dy) 90.0 270.0)
    )
    (dl-dim-v "GFC_DIM_10" ycur (+ ycur dy) xm-l xm-l (- cx 45.5) "")
    (setq ycur (+ ycur dy)
          side (- 0 side))
    (dl-line "REBAR_MESH" xm-l ycur xm-r ycur)
  )

  ;; 6 Circular Cable Duct Openings (1..6) Inside Mesh M1
  (dl-circle "BAR_LABELS" (- cx 20.0) (+ y0 25.0) 4.5)
  (dl-text   "SCHEDULE_TEXT" (- cx 20.0) (+ y0 25.0) 3.25 "1" 0.0 1 2 0.85)
  (dl-circle "BAR_LABELS" (+ cx 20.0) (+ y0 25.0) 4.5)
  (dl-text   "SCHEDULE_TEXT" (+ cx 20.0) (+ y0 25.0) 3.25 "2" 0.0 1 2 0.85)

  (foreach pair '((3 105.0) (4 140.0) (5 175.0) (6 210.0))
    (setq yc (+ y0 (cadr pair)))
    (dl-circle "BAR_LABELS" cx yc 4.5)
    (dl-text   "SCHEDULE_TEXT" cx yc 3.25 (itoa (car pair)) 0.0 1 2 0.85)
  )

  ;; Top Horizontal Pitch Dimensions (90+170+230+170+90 = 750) + Bottom 400 + Right Heights
  (dl-dim-h "GFC_DIM_10" (nth 0 xlist) (nth 1 xlist) ytop ytop (+ ytop 5.5) "")
  (dl-dim-h "GFC_DIM_10" (nth 1 xlist) (nth 2 xlist) ytop ytop (+ ytop 5.5) "")
  (dl-dim-h "GFC_DIM_10" (nth 2 xlist) (nth 3 xlist) ytop ytop (+ ytop 5.5) "")
  (dl-dim-h "GFC_DIM_10" (nth 3 xlist) (nth 4 xlist) ytop ytop (+ ytop 5.5) "")
  (dl-dim-h "GFC_DIM_10" (nth 4 xlist) (nth 5 xlist) ytop ytop (+ ytop 5.5) "")
  (dl-dim-h "GFC_DIM_10" xm-l xm-r ytop ytop (+ ytop 11.5) "")

  (dl-dim-h "GFC_DIM_10" (- cx 20.0) (+ cx 20.0) y0 y0 (- y0 6.8) "")

  (dl-dim-v "GFC_DIM_10" y0           (+ y0 25.0)  (+ cx hw-w) (+ cx hw-w) (+ cx 49.0) "")
  (dl-dim-v "GFC_DIM_10" (+ y0 25.0)  (+ y0 105.0) (+ cx hw-w) (+ cx hw-w) (+ cx 49.0) "")
  (dl-dim-v "GFC_DIM_10" (+ y0 105.0) (+ y0 140.0) (+ cx hw-w) (+ cx hw-w) (+ cx 49.0) "")
  (dl-dim-v "GFC_DIM_10" (+ y0 140.0) (+ y0 175.0) (+ cx hw-w) (+ cx hw-w) (+ cx 49.0) "")
  (dl-dim-v "GFC_DIM_10" (+ y0 175.0) (+ y0 210.0) (+ cx hw-w) (+ cx hw-w) (+ cx 49.0) "")

  (dl-title-ul cx (- y0 16.5) 3.45 "DETAIL OF 12%%c MESH TYPE 'M1'" "")
  (dl-text "VIEW_TITLES" cx (- y0 21.6) 2.45 "(IN 3 LAYERS)" 0.0 1 0 0.84)
  (dl-text "VIEW_TITLES" cx (- y0 25.8) 2.45 "(SCALE 1:15)"  0.0 1 0 0.84)
)

;; ----------------------------------------------------------------------------
;; 7. REINFORCEMENT SCHEDULE (WITH VECTOR BAR SHAPES), SPIRAL DETAIL & SUPPORT
;; ----------------------------------------------------------------------------
(defun s05-draw-schedule-spiral-and-support ( / sx0 sy1 sx1 c1 c2 ycur rh rows r mk spec yc
                                               sxc sy0 spx spy k xk ytk)
  ;; ---------------- A. REINFORCEMENT SCHEDULE TABLE ----------------
  (setq sx0 542.0
        sy1 245.0
        c1  563.0
        c2  612.0
        sx1 653.0)

  (dl-rect "SCHEDULE_GRID" sx0 86.0 sx1 sy1)
  (dl-line "SCHEDULE_GRID" sx0 (- sy1 8.0)  sx1 (- sy1 8.0))
  (dl-line "SCHEDULE_GRID" sx0 (- sy1 18.5) sx1 (- sy1 18.5))
  (dl-line "SCHEDULE_GRID" c1  86.0 c1 (- sy1 8.0))
  (dl-line "SCHEDULE_GRID" c2  86.0 c2 (- sy1 8.0))

  (dl-text "VIEW_TITLES" (* 0.5 (+ sx0 sx1)) (- sy1 4.0) 3.10 "REINFORCEMENT SCHEDULE" 0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ sx0 c1)) (- sy1 11.4) 2.35 "BAR"  0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ sx0 c1)) (- sy1 15.6) 2.35 "MKD." 0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ c1 c2))  (- sy1 11.4) 2.35 "BAR DIA &"    0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ c1 c2))  (- sy1 15.6) 2.35 "SPACING/NOS." 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ c2 sx1)) (- sy1 13.5) 2.35 "BAR SHAPE"    0.0 1 2 0.82)

  ;; 7 Bar Rows: 1, 1a, 2, 2a, 3, 4, 5
  (setq ycur (- sy1 18.5))
  (setq rows
    '(("1"  "16%%c 2 Nos."    22.0)
      ("1a" "16%%c 2 Nos."    19.0)
      ("2"  "25%%c 6 Nos."    22.0)
      ("2a" "25%%c 2 Nos."    22.0)
      ("3"  "25%%c 2 Nos."    18.8)
      ("4"  "25%%c 4 Nos."    18.0)
      ("5"  "2L-25%%c 7 Nos." 18.7))
  )

  (foreach r rows
    (setq mk   (nth 0 r)
          spec (nth 1 r)
          rh   (nth 2 r)
          yc   (- ycur (* 0.5 rh)))
    (if (> (- ycur rh) 86.5)
      (dl-line "SCHEDULE_GRID" sx0 (- ycur rh) sx1 (- ycur rh))
    )
    (dl-text "SCHEDULE_TEXT" (* 0.5 (+ sx0 c1)) yc 2.60 mk   0.0 1 2 0.85)
    (dl-text "SCHEDULE_TEXT" (* 0.5 (+ c1 c2))  yc 2.50 spec 0.0 1 2 0.82)

    ;; Vector Bar-Shape Sketches on SCHEDULE_SHAPES (Red ACI 1)
    (cond
      ((= mk "1")
       (dl-poly "SCHEDULE_SHAPES" (list (list 631.5 (+ yc 7.2)) (list 623.0 (+ yc 7.2)) (list 623.0 (- yc 7.2)) (list 631.5 (- yc 7.2))) nil)
       (dl-text "SCHEDULE_TEXT" 633.0 (+ yc 7.2) 2.15 "800" 0.0 0 2 0.82)
       (dl-text "SCHEDULE_TEXT" 633.0 (- yc 7.2) 2.15 "800" 0.0 0 2 0.82))
      ((= mk "1a")
       (dl-poly "SCHEDULE_SHAPES" (list (list 631.5 (+ yc 6.2)) (list 623.0 (+ yc 6.2)) (list 623.0 (- yc 6.5))) nil)
       (dl-text "SCHEDULE_TEXT" 633.0 (+ yc 6.2) 2.15 "800" 0.0 0 2 0.82))
      ((or (= mk "2") (= mk "2a"))
       (dl-poly "SCHEDULE_SHAPES" (list (list 633.0 (+ yc 6.8)) (list 623.0 (+ yc 6.8)) (list 623.0 (- yc 6.8)) (list 633.0 (- yc 6.8))) nil)
       (dl-text "SCHEDULE_TEXT" 634.2 (+ yc 6.8) 2.15 "1300" 0.0 0 2 0.82)
       (dl-text "SCHEDULE_TEXT" 634.2 (- yc 6.8) 2.15 "1300" 0.0 0 2 0.82))
      ((= mk "3")
       (dl-poly "SCHEDULE_SHAPES" (list (list 631.2 (+ yc 7.2)) (list 631.2 (+ yc 2.5)) (list 629.8 (- yc 2.5)) (list 629.8 (- yc 7.2))) nil))
      ((= mk "4")
       (dl-poly "SCHEDULE_SHAPES" (list (list 629.5 (+ yc 6.5)) (list 629.5 (- yc 6.2)) (list 634.2 (- yc 6.2))) nil))
      ((= mk "5")
       (dl-rect "SCHEDULE_SHAPES" 628.2 (- yc 6.5) 633.8 (+ yc 6.5))
       (dl-rect "SCHEDULE_SHAPES" 628.8 (- yc 5.9) 633.2 (+ yc 5.9))
       (dl-line "SCHEDULE_SHAPES" 628.8 (+ yc 5.9) 630.2 (+ yc 4.5)))
    )
    (setq ycur (- ycur rh))
  )

  ;; ---------------- B. TYPICAL DETAIL OF SUPPORTING ARRANGEMENT (SCALE 1:20, GFC_DIM_15) ----------------
  (setq sxc 739.5 sy0 199.0)
  (dl-line "CONCRETE" (- sxc 9.5) sy0 (- sxc 9.5) (+ sy0 51.0))
  (dl-line "CONCRETE" (+ sxc 9.5) sy0 (+ sxc 9.5) (+ sy0 51.0))
  (dl-poly "CONCRETE" (list (list (- sxc 13.0) (+ sy0 51.0)) (list (- sxc 1.2) (+ sy0 51.0)) (list (- sxc 0.6) (+ sy0 52.5)) (list (+ sxc 0.6) (+ sy0 49.5)) (list (+ sxc 1.2) (+ sy0 51.0)) (list (+ sxc 13.0) (+ sy0 51.0))) nil)
  (dl-poly "CONCRETE" (list (list (- sxc 13.0) sy0) (list (- sxc 1.2) sy0) (list (- sxc 0.6) (+ sy0 1.5)) (list (+ sxc 0.6) (- sy0 1.5)) (list (+ sxc 1.2) sy0) (list (+ sxc 13.0) sy0)) nil)
  (dl-ltype-line "SECTION_CENTER" "CENTER" sxc (- sy0 3.0) sxc (+ sy0 54.0))

  (dl-line "REBAR_STIRRUP" (- sxc 7.8) sy0 (- sxc 7.8) (+ sy0 51.0))
  (dl-line "REBAR_STIRRUP" (+ sxc 7.8) sy0 (+ sxc 7.8) (+ sy0 51.0))

  ;; 10mm Support bar + corrugated U-cradle (150mm = 10.0mm at GFC_DIM_15)
  (dl-line "REBAR_MAIN" (- sxc 7.8) (+ sy0 21.5) (+ sxc 7.8) (+ sy0 21.5))
  (dl-line "REBAR_MAIN" (- sxc 6.2) (+ sy0 21.5) (- sxc 6.2) (+ sy0 31.5))
  (dl-line "REBAR_MAIN" (+ sxc 6.2) (+ sy0 21.5) (+ sxc 6.2) (+ sy0 31.5))
  (setq ytk (+ sy0 22.8))
  (while (<= ytk (+ sy0 30.8))
    (dl-line "REBAR_MAIN" (- sxc 7.2) ytk (- sxc 5.2) ytk)
    (dl-line "REBAR_MAIN" (+ sxc 5.2) ytk (+ sxc 7.2) ytk)
    (setq ytk (+ ytk 1.5))
  )
  (dl-dim-v "GFC_DIM_15" (+ sy0 21.5) (+ sy0 31.5) (- sxc 7.8) (- sxc 7.8) (- sxc 14.5) "")

  (dl-circle "PT_CABLES" sxc (+ sy0 25.5) 3.6)
  (dl-dot-on "PT_CABLES" sxc (+ sy0 25.5) 2.9)

  (dl-line "BAR_LABELS" (+ sxc 7.8) (+ sy0 44.0) (+ sxc 21.0) (+ sy0 44.0))
  (dl-arrow "BAR_LABELS" (+ sxc 12.0) (+ sy0 44.0) (+ sxc 7.8) (+ sy0 44.0) 1.7 0.55)
  (dl-text "TEXT_LABELS" (+ sxc 22.0) (+ sy0 44.0) 2.50 "STIRRUPS" 0.0 0 2 0.84)

  (dl-line "BAR_LABELS" (+ sxc 3.6) (+ sy0 27.5) (+ sxc 13.0) (+ sy0 36.5))
  (dl-line "BAR_LABELS" (+ sxc 13.0) (+ sy0 36.5) (+ sxc 21.0) (+ sy0 36.5))
  (dl-text "TEXT_LABELS" (+ sxc 22.0) (+ sy0 36.5) 2.50 "CABLE" 0.0 0 2 0.84)

  (dl-line "BAR_LABELS" (+ sxc 4.0) (+ sy0 21.5) (+ sxc 13.0) (+ sy0 12.5))
  (dl-line "BAR_LABELS" (+ sxc 13.0) (+ sy0 12.5) (+ sxc 21.0) (+ sy0 12.5))
  (dl-text "TEXT_LABELS" (+ sxc 22.0) (+ sy0 13.2) 2.50 "10%%c @1000 C/C" 0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" (+ sxc 22.0) (+ sy0 8.6)  2.50 "APPROX."         0.0 0 0 0.84)

  (dl-title-ul (+ sxc 12.0) 187.5 3.25 "TYPICAL DETAIL OF SUPPORTING" "")
  (dl-title-ul (+ sxc 12.0) 181.0 3.25 "ARRANGEMENT FOR CABLES" "(SCALE 1:20)")

  ;; ---------------- C. DETAIL OF 20mm SPIRAL (SCALE 1:7, GFC_DIM_5) (19T13) ----------------
  ;; 540mm length / 5 = 108.0mm (9 pitches x 12.0mm = 108.0mm); 280mm dia / 5 = 56.0mm
  (setq spx 698.0 spy 82.0 k 0)
  (while (< k 9)
    (setq xk (+ spx (* k 12.0)))
    ;; Bold triple-stroke helical coil bars matching Consultant heavy spiral render
    (dl-line "REBAR_STIRRUP" xk          spy          (+ xk 6.0)  (+ spy 56.0))
    (dl-line "REBAR_STIRRUP" (+ xk 0.9)  spy          (+ xk 6.9)  (+ spy 56.0))
    (dl-line "REBAR_STIRRUP" (+ xk 1.8)  spy          (+ xk 7.8)  (+ spy 56.0))
    (dl-line "REBAR_STIRRUP" (+ xk 6.0)  (+ spy 56.0) (+ xk 12.0) spy)
    (dl-line "REBAR_STIRRUP" (+ xk 6.9)  (+ spy 56.0) (+ xk 12.9) spy)
    (dl-line "REBAR_STIRRUP" (+ xk 7.8)  (+ spy 56.0) (+ xk 13.8) spy)
    (dl-dot  (+ xk 0.90) spy          1.05)
    (dl-dot  (+ xk 6.90) (+ spy 56.0) 1.05)
    (dl-dim-h "GFC_DIM_5" xk (+ xk 12.0) (+ spy 56.0) (+ spy 56.0) (+ spy 62.5) "")
    (setq k (1+ k))
  )
  (dl-dim-h "GFC_DIM_5" spx (+ spx 108.0) (+ spy 56.0) (+ spy 56.0) (+ spy 69.8) "")
  (dl-dim-v "GFC_DIM_5" spy (+ spy 56.0)  spx spx (- spx 9.5) "")

  (dl-title-ul (+ spx 54.0) (- spy 11.5) 3.45 "DETAIL OF 20%%c SPIRAL" "")
  (dl-text "VIEW_TITLES" (+ spx 54.0) (- spy 16.5) 2.50 "(SCALE 1:7)" 0.0 1 0 0.84)
  (dl-text "VIEW_TITLES" (+ spx 54.0) (- spy 20.8) 2.50 "(19T13)"     0.0 1 0 0.84)
)

;; ----------------------------------------------------------------------------
;; 8. NOTES, FAVOURABLE / UNFAVOURABLE BOND CONDITION TABLES & REF DRAWINGS
;; ----------------------------------------------------------------------------
(defun s05-draw-bond-table (bx0 by1 title rows / bx1 c1 c2 c3 c4 c5 rh i yr row)
  (setq bx1 (+ bx0 124.0)
        c1  (+ bx0 26.0)
        c2  (+ bx0 70.0)
        c3  (+ bx0 83.5)
        c4  (+ bx0 97.0)
        c5  (+ bx0 110.5)
        rh  6.0)

  (dl-rect "SCHEDULE_GRID" bx0 (- by1 48.0) bx1 by1)
  (dl-line "SCHEDULE_GRID" bx0 (- by1 7.0)  bx1 (- by1 7.0))
  (dl-line "SCHEDULE_GRID" bx0 (- by1 18.0) bx1 (- by1 18.0))
  (dl-line "SCHEDULE_GRID" c1  (- by1 48.0) c1  (- by1 7.0))
  (dl-line "SCHEDULE_GRID" c2  (- by1 48.0) c2  (- by1 7.0))
  (dl-line "SCHEDULE_GRID" c3  (- by1 48.0) c3  (- by1 7.0))
  (dl-line "SCHEDULE_GRID" c4  (- by1 48.0) c4  (- by1 7.0))
  (dl-line "SCHEDULE_GRID" c5  (- by1 48.0) c5  (- by1 7.0))

  (dl-text "VIEW_TITLES" (* 0.5 (+ bx0 bx1)) (- by1 3.5) 2.60 title 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ bx0 c1)) (- by1 10.6) 2.00 "GRADE OF"   0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ bx0 c1)) (- by1 14.8) 2.00 "CONCRETE"   0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ c1 c2))  (- by1 10.6) 2.00 "PERCENTAGE OF" 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ c1 c2))  (- by1 14.8) 2.00 "LAPPED BARS"   0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ c2 c3))  (- by1 12.5) 2.05 "<25%" 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ c3 c4))  (- by1 12.5) 2.05 "33%"  0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ c4 c5))  (- by1 12.5) 2.05 "50%"  0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ c5 bx1)) (- by1 12.5) 2.05 ">50%" 0.0 1 2 0.80)

  ;; Merged "X" in Percentage column
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ c1 c2)) (- by1 33.0) 2.55 "X" 0.0 1 2 0.85)

  (setq i 0)
  (while (< i 5)
    (setq yr  (- by1 18.0 (* (+ i 0.5) rh))
          row (nth i rows))
    (if (< i 4)
      (dl-line "SCHEDULE_GRID" bx0 (- by1 18.0 (* (1+ i) rh)) c1 (- by1 18.0 (* (1+ i) rh)))
    )
    (if (< i 4)
      (dl-line "SCHEDULE_GRID" c2  (- by1 18.0 (* (1+ i) rh)) bx1 (- by1 18.0 (* (1+ i) rh)))
    )
    (dl-text "SCHEDULE_TEXT" (* 0.5 (+ bx0 c1)) yr 2.20 (nth 0 row) 0.0 1 2 0.82)
    (dl-text "SCHEDULE_TEXT" (* 0.5 (+ c2 c3))  yr 2.20 (nth 1 row) 0.0 1 2 0.82)
    (dl-text "SCHEDULE_TEXT" (* 0.5 (+ c3 c4))  yr 2.20 (nth 2 row) 0.0 1 2 0.82)
    (dl-text "SCHEDULE_TEXT" (* 0.5 (+ c4 c5))  yr 2.20 (nth 3 row) 0.0 1 2 0.82)
    (dl-text "SCHEDULE_TEXT" (* 0.5 (+ c5 bx1)) yr 2.20 (nth 4 row) 0.0 1 2 0.82)
    (setq i (1+ i))
  )
)

(defun s05-draw-notes-and-bond-tables ( / xn yn)
  (setq xn 676.0 yn 581.0)
  (dl-text "VIEW_TITLES" xn yn 3.75 "NOTES:-" 0.0 0 0 0.88)
  (dl-line "VIEW_TITLES" xn (- yn 1.0) (+ xn 26.0) (- yn 1.0))
  (setq yn (- yn 5.8))

  (foreach nline
    '("1. ALL DIMENSION ARE IN MILLIMETERS, UNLESS OTHERWISE"
      "   MENTIONED. ONLY WRITTEN DIMENSION TO BE FOLLOWED."
      "2. REINFORCING STEEL SHALL ONLY BE TMT BARS (GRADE"
      "   DESIGNATION Fe:500D) CONFORMING TO IS:1786."
      "3. LAPPING SHALL BE STAGGERED, BARS SHALL BE LAPPED"
      "   IN SUCH A WAY THAT NOT MORE THEN 50% OF THE BARS"
      "   ARE LAPPED AT ANY SECTION. LAP LENGTH (Lp) SHALL BE"
      "   PROVIDED AS \"X*D\" MENTIONED IN THE TABLE BELOW."
      "   WHERE 'D' IS THE DIA OF THE SMALLER BAR UNLESS"
      "   OTHERWISE SPECIFIED..")
    (dl-text "NOTES" xn yn 2.02 nline 0.0 0 0 0.80)
    (setq yn (- yn 3.65))
  )

  ;; Favourable & Unfavourable Bond Condition Tables
  (s05-draw-bond-table 689.0 524.0 "FAVOURABLE  BOND  CONDITION"
    '(("M30" "40" "46" "56" "60")
      ("M35" "36" "41" "50" "54")
      ("M40" "34" "39" "48" "51")
      ("M45" "32" "37" "45" "48")
      ("M50" "29" "33" "41" "44"))
  )

  (s05-draw-bond-table 689.0 473.5 "UNFAVOURABLE  BOND  CONDITION"
    '(("M30" "58" "67" "81" "87")
      ("M35" "53" "61" "74" "80")
      ("M40" "50" "58" "70" "75")
      ("M45" "47" "54" "66" "71")
      ("M50" "42" "48" "59" "63"))
  )

  (setq yn 414.5)
  (foreach nline
    '("FAVORABLE ZONE :-"
      "a. RAFT/SLAB BOTTOM MAIN BAR."
      "UNFAVOURABLE ZONE :-"
      "a. RAFT/SLAB TOP MAIN BAR."
      "B. WALL/COLUMN MAIN BAR."
      ""
      "   4. BARS SHOWN IN THE DRAWING ARE NOT TO BE COUNTED,"
      "      ONLY WRITTEN DATA SHALL BE FOLLOWED.")
    (if (> (strlen nline) 0)
      (dl-text "NOTES" xn yn 2.00 nline 0.0 0 0 0.80)
    )
    (setq yn (- yn 3.55))
  )

  (setq yn 378.0)
  (dl-text "VIEW_TITLES" xn yn 3.25 "REFERENCE DRAWINGS:-" 0.0 0 0 0.86)
  (dl-line "VIEW_TITLES" xn (- yn 0.9) (+ xn 64.0) (- yn 0.9))
  (setq yn (- yn 5.6))

  (foreach nline
    '("1.  GENERAL ARRANGEMENT DRAWING FOR VIADUCT"
      "    AT PROP.-----------------"
      "2.  DIMENSIONAL DETAILS OF SUPERSTRUCTURE FOR VIADUCT AT"
      "    PROP. CH."
      "3.  DIMENSIONAL DETAILS OF LONGITUDINAL GIRDER FOR"
      "    VIADUCT AT PROP. CH."
      "4.  REINFORCEMENT DETAILS OF LONGITUDINAL GIRDER FOR"
      "    VIADUCT AT PROP. CH."
      "5.  PRESTRESSING DETAILS OF LONGITUDINAL GIRDER FOR"
      "    VIADUCT AT PROP. CH.----")
    (dl-text "NOTES" xn yn 2.00 nline 0.0 0 0 0.80)
    (setq yn (- yn 4.35))
  )
)

;; ----------------------------------------------------------------------------
;; 9. MASTER COMMANDS: ENDBLOCK  &  DLSD
;; ----------------------------------------------------------------------------
(defun c:ENDBLOCK ( / *error* old-cmd old-osm old-fil old-lay old-col old-lt old-lts)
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

  (princ "\n[Design Line] Setting up 26 semantic layers & DimStyles (10, 15, 5)...")
  (dl-setup-layers-and-styles '(10 15 5))

  (princ "\n[Design Line] Generating S05 Details of End Block (45m PSC I-Girder)...")
  (s05-draw-view-at-support)
  (s05-draw-section-aa)
  (s05-draw-plan-sections-bb-cc)
  (s05-draw-mesh-m1)
  (s05-draw-schedule-spiral-and-support)
  (s05-draw-notes-and-bond-tables)
  (dl-draw-a1-border-and-titleblock
    "DETAILS OF END BLOCK"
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
  (princ "\n[Design Line] SUCCESS! S05 Details of End Block generated.")
  (princ)
)

(defun c:DLSD () (c:ENDBLOCK))

(princ "\n======================================================================")
(princ "\n DESIGN LINE AutoLISP: S05_CABLE_PROFILE_SH2_END_BLOCK.lsp Loaded")
(princ "\n Type  ENDBLOCK  (or  DLSD ) and press ENTER to generate drawing.")

;;; --- Zero-Click AutoCAD Vector PDF Plotter (Type PDFNOW or PDFCOLOR) ---
(vl-load-com)
(setq *DL_ACTIVE_SHEET* "S05_CABLE_PROFILE_SH2_END_BLOCK")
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
