;; ============================================================================
;; DESIGN LINE CONSULTANCY SERVICES
;; FILE    : S10_BEARING_FORCE_AND_LAYOUT.lsp
;; DRAWING : DETAIL OF SPHERICAL BEARING FORCE FOR BRIDGE (SPAN 1x45.0m)
;; SHEET   : A1 LANDSCAPE (841 x 594 mm) - COLOR-CODED GFC BEARING SHEET
;;           * Plan Showing Arrangement of Bearings : 1:100 (GFC_DIM_100)
;;           * Summary of Forces (SLS & ULS Tables) : Full Vector Tables
;;           * Directional Legend, General Data & Notes (IRC:83 Part-IV)
;; USAGE   : Load in AutoCAD via APPLOAD -> Type Command: BRGFORCE (or DLSD)
;; STANDARD: 26 Semantic AutoCAD Layers + ByLayer ACI Colors + Associative Dims
;; ============================================================================

;; ----------------------------------------------------------------------------
;; 0. PARAMETRIC & SPHERICAL BEARING SCHEDULE MANIFEST (*DL_PARAMS* & *DL_BARS*)
;; ----------------------------------------------------------------------------
(setq *DL_PARAMS*
  (list
    (cons "SHEET_CODE"            "S10_BEARING_FORCE_AND_LAYOUT")
    (cons "SPAN_EXP_TO_EXP_MM"    45000.0)
    (cons "SPAN_CC_BEARING_MM"    43500.0)
    (cons "EXP_JOINT_TO_BRG_MM"   750.0)
    (cons "DECK_WIDTH_MM"         8400.0)
    (cons "GIRDER_SPACING_MM"     3000.0)
    (cons "EDGE_TO_BRG_MM"        1200.0)
    (cons "NUM_BEARINGS_PER_SPAN" 6)
    (cons "DESIGN_CODE"           "IRC:83 (PART IV)-2014 & MORTH 5th Rev.")
    (cons "SEISMIC_ZONE"          "ZONE-V")
    (cons "GRADE_ABUTMENT_CAP"    "M35")
    (cons "GRADE_PEDESTAL"        "M45")
    (cons "GRADE_SUPERSTRUCTURE"  "M45")
    (cons "BEDDING_GROUT_MPA"     80.0)
  )
)

(setq *DL_BARS*
  (list
    ;; Spherical Bearing Schedule & Governing SLS / ULS Capacities per Span
    (list "B1-FX" "BEARING_STOPPER" "Fixed Spherical Bearing (FX)"             1 "A1 Center Girder"
          "SLS Vmax=287t, Vmin=106t, HL=104.3t, HT=174t | ULS Vmax=431t, HL=155t, HT=261t")
    (list "B2-LG" "BEARING_STOPPER" "Longitudinal Guided Spherical Bearing (LG)" 1 "A2 Center Girder"
          "SLS Vmax=287t, HT=174t, Long=+/-50mm | ULS Vmax=411t, HT=261t, Long=+/-50mm")
    (list "B3-TG" "BEARING_STOPPER" "Transverse Guided Spherical Bearing (TG)"   2 "A1 Outer Girders"
          "SLS Vmax=287t, HL=104.3t, Trans=+/-25mm | ULS Vmax=427t, HL=155t, Trans=+/-25mm")
    (list "B4-FR" "BEARING_STOPPER" "Free Sliding Spherical Bearing (FR)"        2 "A2 Outer Girders"
          "SLS Vmax=287t, Long=+/-50mm, Trans=+/-25mm | ULS Vmax=427t, Long=+/-50mm, Trans=+/-25mm")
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

(defun dl-setup-layers-and-styles (style-pairs)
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
        '(42 . 2.5)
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
  (setvar "DIMTXT"   2.80)
  (setvar "DIMASZ"   2.40)
  (setvar "DIMEXE"   1.25)
  (setvar "DIMEXO"   0.65)
  (setvar "DIMGAP"   0.65)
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

  (foreach sp style-pairs
    (dl-save-dimstyle (car sp) (cadr sp))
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

(defun dl-oval (lay cx cy rx ry / k pts ang)
  (setq k 0 pts nil)
  (while (< k 36)
    (setq ang (* 2.0 pi (/ (float k) 36.0)))
    (setq pts (append pts (list (list (+ cx (* rx (cos ang))) (+ cy (* ry (sin ang)))))))
    (setq k (1+ k))
  )
  (dl-poly lay pts T)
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

(defun dl-cl-symbol (lay x y h rot-deg)
  (if (= (fix rot-deg) 90)
    (progn
      (dl-text lay x y h "C" 90.0 0 0 0.85)
      (dl-text lay (+ x (* 0.38 h)) (+ y (* 0.34 h)) h "L" 90.0 0 0 0.85)
    )
    (progn
      (dl-text lay x y h "C" 0.0 0 0 0.85)
      (dl-text lay (+ x (* 0.35 h)) (- y (* 0.38 h)) h "L" 0.0 0 0 0.85)
    )
  )
)

(defun dl-title-ul (cx y h txt scale-txt / halfw)
  (dl-text "VIEW_TITLES" cx y h txt 0.0 1 0 0.88)
  (setq halfw (* 0.31 h (strlen txt)))
  (dl-line "VIEW_TITLES" (- cx halfw) (- y (* 0.22 h)) (+ cx halfw) (- y (* 0.22 h)))
  (if (and scale-txt (> (strlen scale-txt) 0))
    (dl-text "VIEW_TITLES" cx (- y (* 1.25 h)) (* 0.62 h) scale-txt 0.0 1 0 0.85)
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
  (dl-rect "BORDER" 1.52 2.03 838.18 585.60)
  (dl-line "TITLEBLOCK" 1.52 45.93 838.18 45.93)

  (foreach xv '(113.20 210.43 310.85 436.02 596.93 634.94 686.37)
    (dl-line "TITLEBLOCK" xv 2.03 xv 45.93)
  )

  (dl-line "TITLEBLOCK" 11.01 2.03 11.01 45.93)
  (dl-line "TITLEBLOCK" 32.21 2.03 32.21 45.93)
  (foreach yr '(6.90 12.49 18.07 23.62 29.21 34.79 40.38)
    (dl-line "TITLEBLOCK" 1.52 yr 113.20 yr)
  )
  (dl-text "TITLEBLOCK_TEXT"  6.10 4.45 2.25 "REV"  0.0 1 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 21.60 4.45 2.25 "DATE" 0.0 1 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 64.50 4.45 2.25 "DESCRIPTION OF REVISIONS" 0.0 1 2 0.84)

  (dl-text "TITLEBLOCK_TEXT" 115.8 41.5 2.35 "CLIENT / AUTHORITY :"   0.0 0 0 0.85)
  (dl-text "TITLEBLOCK_TEXT" 149.5 29.0 2.85 "EXECUTIVE ENGINEER"     0.0 0 0 0.86)
  (dl-text "TITLEBLOCK_TEXT" 149.5 23.1 2.85 "PWD R&B DIVISION KATRA" 0.0 0 0 0.86)
  (dl-text "TITLEBLOCK_TEXT" 149.5 17.2 2.85 "JAMMU"                  0.0 0 0 0.86)

  (dl-text "TITLEBLOCK_TEXT" 212.0 41.5 2.35 "PROJECT :" 0.0 0 0 0.85)
  (dl-text "TITLEBLOCK_TEXT" 214.6 32.2 2.75 "CONSTRUCTION OF 45 m SPAN PSC I-GIRDER"  0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 214.6 24.8 2.75 "DOUBLE LANE STANDALONE BRIDGE NEAR"      0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 214.6 17.2 2.75 "UPGRADATION OF ROAD OF KOTLI TO SHIKARI" 0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 214.6  9.4 2.75 "Km 6th RD 925-975"                       0.0 0 0 0.82)

  (dl-text "TITLEBLOCK_TEXT" 314.0 41.5 2.35 "CONSULTANT :" 0.0 0 0 0.85)
  (dl-solid3 "CONSULTANT_LOGO" 331.0 34.0 327.0 26.0 330.2 27.1)
  (dl-solid3 "CONSULTANT_LOGO" 331.0 34.0 335.0 26.0 331.8 27.1)
  (dl-poly   "CONSULTANT_LOGO" '((324.2 27.8) (331.0 23.2) (337.8 27.8) (336.0 28.9) (331.0 25.5) (326.0 28.9)) T)
  (dl-text   "CONSULTANT_LOGO" 331.0 19.2 3.00 "DESIGN LINE"          0.0 1 0 0.86)
  (dl-text   "CONSULTANT_LOGO" 331.0 16.0 1.70 "CONSULTANCY SERVICES" 0.0 1 0 0.82)

  (dl-text "TITLEBLOCK_TEXT" 351.2 30.2 2.95 "DESIGN LINE CONSULTANCY SERVICES"         0.0 0 0 0.84)
  (dl-text "TITLEBLOCK_TEXT" 351.2 25.0 2.55 "SCO 752-754 , 7TH FLOOR ,SATYA THE HIVE," 0.0 0 0 0.80)
  (dl-text "TITLEBLOCK_TEXT" 351.2 20.3 2.55 "SECTOR 102, GURUGRAM-122505"              0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 351.2 15.6 2.55 "MB.   09818438983"                        0.0 0 0 0.82)

  (foreach yr '(10.79 19.60 28.36 37.16)
    (dl-line "TITLEBLOCK" 596.93 yr 686.37 yr)
  )
  (dl-text "TITLEBLOCK_TEXT" 602.1 41.5 2.75 "DRAWN BY"      0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 658.5 41.5 3.10 "ALI"           0.0 1 2 0.86)
  (dl-text "TITLEBLOCK_TEXT" 602.1 32.8 2.75 "DESIGNED BY"   0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 658.5 32.8 3.10 "HT"            0.0 1 2 0.86)
  (dl-text "TITLEBLOCK_TEXT" 602.1 24.0 2.75 "CHECKED BY"    0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 658.5 24.0 3.10 "AK"            0.0 1 2 0.86)
  (dl-text "TITLEBLOCK_TEXT" 602.1 15.2 2.75 "APPROVED BY"   0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 658.5 15.2 3.10 "AK"            0.0 1 2 0.86)
  (dl-text "TITLEBLOCK_TEXT" 602.1  6.4 2.75 "DATE:"         0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 659.5  6.4 2.85 "NOVEMBER 2026" 0.0 1 2 0.82)

  (dl-line "TITLEBLOCK" 686.37 33.14 838.18 33.14)
  (dl-line "TITLEBLOCK" 686.37 16.42 838.18 16.42)
  (dl-text "TITLEBLOCK_TEXT" 689.8 39.4 3.20 "STATUS   :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 781.0 39.2 3.85 "REASI J&K"  0.0 1 2 0.88)

  (dl-text "TITLEBLOCK_TEXT" 689.8 24.6 3.10 "TITLE     :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 775.5 27.6 2.85 t1 0.0 1 2 0.80)
  (dl-text "TITLEBLOCK_TEXT" 775.5 21.6 2.95 t2 0.0 1 2 0.84)
  (if (and t3 (> (strlen t3) 0))
    (dl-text "TITLEBLOCK_TEXT" 775.5 18.8 2.65 t3 0.0 1 2 0.82)
  )

  (dl-text "TITLEBLOCK_TEXT" 689.8  9.2 3.10 "DRG. NO. :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 775.5  9.2 3.60 drgno        0.0 1 2 0.86)
)

;; ----------------------------------------------------------------------------
;; 2. DIRECTIONAL SPHERICAL BEARING SYMBOL HELPER (FX, TG, LG, FR)
;; ----------------------------------------------------------------------------
(defun s10-bearing-symbol (cx cy r btype / ext aw al)
  (setq ext (* r 2.32)
        al  (* r 0.92)
        aw  (* r 0.72))
  (dl-circle "BEARING_STOPPER" cx cy r)
  (dl-line "SECTION_CENTER" (- cx (* r 1.25)) cy (+ cx (* r 1.25)) cy)
  (dl-line "SECTION_CENTER" cx (- cy (* r 1.25)) cx (+ cy (* r 1.25)))

  ;; Transverse Guided (TG) or Free (FR): Up & Down Vertical Movement Arrows
  (if (or (= btype "TG") (= btype "FR"))
    (progn
      (dl-line  "BAR_LABELS" cx (+ cy r) cx (+ cy ext))
      (dl-arrow "BAR_LABELS" cx (+ cy r) cx (+ cy ext) al aw)
      (dl-line  "BAR_LABELS" cx (- cy r) cx (- cy ext))
      (dl-arrow "BAR_LABELS" cx (- cy r) cx (- cy ext) al aw)
    )
  )
  ;; Longitudinal Guided (LG) or Free (FR): Left & Right Horizontal Movement Arrows
  (if (or (= btype "LG") (= btype "FR"))
    (progn
      (dl-line  "BAR_LABELS" (+ cx r) cy (+ cx ext) cy)
      (dl-arrow "BAR_LABELS" (+ cx r) cy (+ cx ext) cy al aw)
      (dl-line  "BAR_LABELS" (- cx r) cy (- cx ext) cy)
      (dl-arrow "BAR_LABELS" (- cx r) cy (- cx ext) cy al aw)
    )
  )
)

;; ----------------------------------------------------------------------------
;; 3. PLAN SHOWING ARRANGEMENT OF BEARINGS (SCALE 1:100, GFC_DIM_100 = 67.859)
;; ----------------------------------------------------------------------------
(defun s10-draw-bearing-plan ( / sc x1 x2 y1 y2 xb1 xb2 yg-bot yg-mid yg-top)
  (setq sc     67.859
        x1     38.65
        x2     (+ x1 (/ 45000.0 sc))    ;; 701.79 (45000 Exp Joint to Exp Joint)
        y1     359.96
        y2     (+ y1 (/ 8400.0 sc))     ;; 483.75 (8400 Deck Width)
        xb1    (+ x1 (/ 750.0 sc))      ;; 49.70  A1 Bearing Line
        xb2    (- x2 (/ 750.0 sc))      ;; 690.74 A2 Bearing Line
        yg-bot (+ y1 (/ 1200.0 sc))     ;; 377.64 Outer Girder South
        yg-mid (+ y1 (/ 4200.0 sc))     ;; 421.85 Central Girder / C/L of Deck
        yg-top (- y2 (/ 1200.0 sc)))    ;; 466.06 Outer Girder North

  ;; Deck Plan Concrete Rectangle
  (dl-rect "CONCRETE" x1 y1 x2 y2)

  ;; A1 & A2 Axis Centerlines + Consultant Elliptical/Oval Axis Bubbles
  (dl-ltype-line "SECTION_CENTER" "CENTER" x1 (- y1 11.0) x1 563.2)
  (dl-oval "SECTION_CENTER" x1 571.78 14.03 8.57)
  (dl-text "VIEW_TITLES"    x1 571.78 7.5 "A1" 0.0 1 2 0.88)

  (dl-ltype-line "SECTION_CENTER" "CENTER" x2 (- y1 11.0) x2 563.2)
  (dl-oval "SECTION_CENTER" x2 571.78 14.03 8.57)
  (dl-text "VIEW_TITLES"    x2 571.78 7.5 "A2" 0.0 1 2 0.88)

  ;; C/L of Exp. Joint Callouts on A1 & A2 (using true C/L symbol)
  (dl-line  "BAR_LABELS" (+ x1 18.0) 535.5 x1 535.5)
  (dl-arrow "BAR_LABELS" (+ x1 18.0) 535.5 x1 535.5 2.8 0.95)
  (dl-cl-symbol "TEXT_LABELS" (+ x1 20.5) 534.8 3.2 0.0)
  (dl-text  "TEXT_LABELS" (+ x1 25.8) 535.5 3.2 "OF EXP. JOINT" 0.0 0 2 0.85)

  (dl-line  "BAR_LABELS" (- x2 18.0) 535.5 x2 535.5)
  (dl-arrow "BAR_LABELS" (- x2 18.0) 535.5 x2 535.5 2.8 0.95)
  (dl-cl-symbol "TEXT_LABELS" (- x2 63.5) 534.8 3.2 0.0)
  (dl-text  "TEXT_LABELS" (- x2 58.2) 535.5 3.2 "OF EXP. JOINT" 0.0 0 2 0.85)

  ;; A1 & A2 Bearing Centerlines + C/L of Brg Callouts
  (dl-ltype-line "SECTION_CENTER" "CENTER" xb1 (- y1 11.0) xb1 527.5)
  (dl-line  "BAR_LABELS" (+ xb1 12.0) 505.8 xb1 505.8)
  (dl-arrow "BAR_LABELS" (+ xb1 12.0) 505.8 xb1 505.8 2.8 0.95)
  (dl-cl-symbol "TEXT_LABELS" (+ xb1 14.5) 505.1 3.2 0.0)
  (dl-text  "TEXT_LABELS" (+ xb1 19.8) 505.8 3.2 "OF BRG." 0.0 0 2 0.85)

  (dl-ltype-line "SECTION_CENTER" "CENTER" xb2 (- y1 11.0) xb2 527.5)
  (dl-line  "BAR_LABELS" (- xb2 12.0) 505.8 xb2 505.8)
  (dl-arrow "BAR_LABELS" (- xb2 12.0) 505.8 xb2 505.8 2.8 0.95)
  (dl-cl-symbol "TEXT_LABELS" (- xb2 40.5) 505.1 3.2 0.0)
  (dl-text  "TEXT_LABELS" (- xb2 35.2) 505.8 3.2 "OF BRG." 0.0 0 2 0.85)

  ;; 3 Longitudinal Girder / Bearing Alignment Centerlines
  (dl-ltype-line "SECTION_CENTER" "CENTER" (- x1 5.0)  yg-top (+ x2 30.0) yg-top)
  (dl-ltype-line "SECTION_CENTER" "CENTER" (- x1 10.5) yg-mid (+ x2 30.0) yg-mid)
  (dl-ltype-line "SECTION_CENTER" "CENTER" (- x1 5.0)  yg-bot (+ x2 30.0) yg-bot)

  ;; C/L OF DECK (vertical on left) & C/L OF BEARING (vertical on right)
  (dl-cl-symbol "TEXT_LABELS" (- x1 4.2) (- yg-mid 1.5) 3.1 90.0)
  (dl-text "TEXT_LABELS" (- x1 3.4) (+ yg-mid 4.2) 3.1 "OF DECK" 90.0 0 0 0.85)

  (foreach yg (list yg-top yg-mid yg-bot)
    (dl-cl-symbol "TEXT_LABELS" (+ x2 31.8) (- yg 4.5) 2.8 90.0)
    (dl-text "TEXT_LABELS" (+ x2 32.5) (+ yg 1.0)  2.8 "OF"      90.0 0 0 0.84)
    (dl-text "TEXT_LABELS" (+ x2 36.8) (- yg 10.5) 2.8 "BEARING" 90.0 0 0 0.84)
  )

  ;; 6 Directional Spherical Bearings: TG / FX / TG on A1, FR / LG / FR on A2
  (s10-bearing-symbol xb1 yg-top 4.1 "TG")
  (dl-text "VIEW_TITLES" 60.6 (+ yg-top 6.8) 6.6 "TG" 0.0 0 0 0.86)

  (s10-bearing-symbol xb1 yg-mid 4.1 "FX")
  (dl-text "VIEW_TITLES" 61.8 (+ yg-mid 3.8) 6.6 "FX" 0.0 0 0 0.86)

  (s10-bearing-symbol xb1 yg-bot 4.1 "TG")
  (dl-text "VIEW_TITLES" 60.6 (+ yg-bot 6.8) 6.6 "TG" 0.0 0 0 0.86)

  (s10-bearing-symbol xb2 yg-top 4.1 "FR")
  (dl-text "VIEW_TITLES" 676.6 (+ yg-top 6.8) 6.6 "FR" 0.0 2 0 0.86)

  (s10-bearing-symbol xb2 yg-mid 4.1 "LG")
  (dl-text "VIEW_TITLES" 676.6 (+ yg-mid 4.5) 6.6 "LG" 0.0 2 0 0.86)

  (s10-bearing-symbol xb2 yg-bot 4.1 "FR")
  (dl-text "VIEW_TITLES" 676.6 (+ yg-bot 6.8) 6.6 "FR" 0.0 2 0 0.86)

  ;; Associative Dimensions on Bearing Plan (GFC_DIM_100 -> exact 45000, 43500, 8400, 1200, 3000)
  (dl-dim-h "GFC_DIM_100" x1  x2  y2 y2 549.0 "")
  (dl-text  "DIMENSIONS" (* 0.5 (+ x1 x2)) 544.4 3.3 "EXP. JOINT TO EXP. JOINT" 0.0 1 0 0.85)
  (dl-dim-h "GFC_DIM_100" xb1 xb2 y2 y2 523.5 "43500 (C/C OF BEARING)")

  (dl-dim-v "GFC_DIM_100" y1 y2 x1 x1 16.64 "")
  (dl-text  "DIMENSIONS" 21.2 (* 0.5 (+ y1 y2)) 3.15 "DECK WIDTH" 90.0 1 0 0.85)

  ;; Right Transverse Bearing Spacing Chain: 1200, 3000, 3000 (matching Original)
  (dl-dim-v "GFC_DIM_100" yg-top y2     x2 x2 720.96 "")
  (dl-dim-v "GFC_DIM_100" yg-mid yg-top x2 x2 720.96 "")
  (dl-dim-v "GFC_DIM_100" yg-bot yg-mid x2 x2 720.96 "")

  (dl-title-ul 320.0 328.5 7.2 "PLAN SHOWING ARRANGEMENT OF BEARINGS" "(SCALE 1:100)")
)

;; ----------------------------------------------------------------------------
;; 4. COMPLETE SLS & ULS BEARING FORCE TABLES (ALL 4 BEARINGS B1..B4, LC-1..LC-5)
;; ----------------------------------------------------------------------------
(defun s10-draw-force-table (tx0 ty1 title blocks tot-rows / wcols xedges xcens xcur rh
                             ty0 rcur b btitle brows r k yc txt subx)
  ;; 12 Exact Columns (Total Width = 307.0 mm):
  ;; 0:LC | 1:Load Case | 2:VMax | 3:VMin | 4:HL | 5:HT | 6:TL-Irr | 7:TL-Rev | 8:TT-Irr | 9:TT-Rev | 10:Rot-Irr | 11:Rot-Rev
  (setq wcols '(14.0 95.0 17.5 17.5 17.5 17.5 21.0 21.0 21.0 21.0 22.0 22.0)
        rh    5.03)

  (setq xedges (list tx0)
        xcens  nil
        xcur   tx0)
  (foreach cw wcols
    (setq xcens  (append xcens (list (+ xcur (* 0.5 cw))))
          xcur   (+ xcur cw)
          xedges (append xedges (list xcur)))
  )
  (setq ty0 (- ty1 (* tot-rows rh)))

  ;; Outer Table Frame
  (dl-rect "SCHEDULE_GRID" tx0 ty0 xcur ty1)

  ;; Top 5 Header Rows (Rows 0..4)
  (dl-line "SCHEDULE_GRID" tx0 (- ty1 (* 1.0 rh)) xcur (- ty1 (* 1.0 rh)))
  (dl-line "SCHEDULE_GRID" tx0 (- ty1 (* 2.0 rh)) xcur (- ty1 (* 2.0 rh)))
  (dl-line "SCHEDULE_GRID" tx0 (- ty1 (* 3.0 rh)) xcur (- ty1 (* 3.0 rh)))
  (dl-line "SCHEDULE_GRID" tx0 (- ty1 (* 4.0 rh)) xcur (- ty1 (* 4.0 rh)))
  (dl-line "SCHEDULE_GRID" tx0 (- ty1 (* 5.0 rh)) xcur (- ty1 (* 5.0 rh)))

  ;; Full-height Column Dividers matching Consultant Excel Grid
  (dl-line "SCHEDULE_GRID" (nth 2 xedges)  ty0 (nth 2 xedges)  ty1)
  (dl-line "SCHEDULE_GRID" (nth 4 xedges)  ty0 (nth 4 xedges)  ty1)
  (dl-line "SCHEDULE_GRID" (nth 6 xedges)  ty0 (nth 6 xedges)  ty1)
  (dl-line "SCHEDULE_GRID" (nth 8 xedges)  ty0 (nth 8 xedges)  ty1)
  (dl-line "SCHEDULE_GRID" (nth 10 xedges) ty0 (nth 10 xedges) ty1)

  (dl-line "SCHEDULE_GRID" (nth 3 xedges)  ty0 (nth 3 xedges)  (- ty1 (* 3.0 rh)))
  (dl-line "SCHEDULE_GRID" (nth 5 xedges)  ty0 (nth 5 xedges)  (- ty1 (* 3.0 rh)))
  (dl-line "SCHEDULE_GRID" (nth 7 xedges)  ty0 (nth 7 xedges)  (- ty1 (* 2.0 rh)))
  (dl-line "SCHEDULE_GRID" (nth 9 xedges)  ty0 (nth 9 xedges)  (- ty1 (* 2.0 rh)))
  (dl-line "SCHEDULE_GRID" (nth 11 xedges) ty0 (nth 11 xedges) (- ty1 (* 2.0 rh)))

  ;; Top-row sub-ticks in cols 3,5,7,9,11 (Row 0) & Bearing-Name sub-columns in Rows 1..4
  (foreach ci '(3 5 7 9 11)
    (dl-line "SCHEDULE_GRID" (nth ci xedges) (- ty1 (* 1.0 rh)) (nth ci xedges) ty1)
  )
  (foreach dxsub '(14.0 31.0 58.0 75.5 93.0)
    (setq subx (+ tx0 dxsub))
    (dl-line "SCHEDULE_GRID" subx (- ty1 (* 5.0 rh)) subx (- ty1 (* 1.0 rh)))
  )

  ;; Header Text (upscaled bold readable CAD proportions)
  (dl-text "VIEW_TITLES"   (+ tx0 1.5) (- ty1 (* 0.5 rh)) 2.55 title 0.0 0 2 0.80)
  (dl-text "SCHEDULE_TEXT" (+ tx0 1.5) (- ty1 (* 2.5 rh)) 2.40 "Bearing Name" 0.0 0 2 0.82)

  (dl-text "SCHEDULE_TEXT" (+ (nth 2 xedges) 1.2)  (- ty1 (* 1.5 rh)) 2.40 "Vertical"   0.0 0 2 0.82)
  (dl-text "SCHEDULE_TEXT" (+ (nth 4 xedges) 1.2)  (- ty1 (* 1.5 rh)) 2.40 "Horizontal" 0.0 0 2 0.82)
  (dl-text "SCHEDULE_TEXT" (+ (nth 6 xedges) 1.0)  (- ty1 (* 1.5 rh)) 2.32 "Translation Long"  0.0 0 2 0.78)
  (dl-text "SCHEDULE_TEXT" (+ (nth 8 xedges) 1.0)  (- ty1 (* 1.5 rh)) 2.32 "Translation Trans" 0.0 0 2 0.78)
  (dl-text "SCHEDULE_TEXT" (+ (nth 10 xedges) 0.9) (- ty1 (* 1.5 rh)) 2.25 "Rotation (Long &Trans)" 0.0 0 2 0.75)

  (dl-text "SCHEDULE_TEXT" (nth 6 xcens)  (- ty1 (* 2.5 rh)) 2.20 "Irreversib" 0.0 1 2 0.75)
  (dl-text "SCHEDULE_TEXT" (nth 7 xcens)  (- ty1 (* 2.5 rh)) 2.20 "Reversible" 0.0 1 2 0.75)
  (dl-text "SCHEDULE_TEXT" (nth 8 xcens)  (- ty1 (* 2.5 rh)) 2.20 "Irreversib" 0.0 1 2 0.75)
  (dl-text "SCHEDULE_TEXT" (nth 9 xcens)  (- ty1 (* 2.5 rh)) 2.20 "Reversible" 0.0 1 2 0.75)
  (dl-text "SCHEDULE_TEXT" (nth 10 xcens) (- ty1 (* 2.5 rh)) 2.20 "Irreversib" 0.0 1 2 0.75)
  (dl-text "SCHEDULE_TEXT" (nth 11 xcens) (- ty1 (* 2.5 rh)) 2.20 "Reversible" 0.0 1 2 0.75)

  (dl-text "SCHEDULE_TEXT" (+ (nth 2 xedges) 1.2) (- ty1 (* 3.5 rh)) 2.35 "Max" 0.0 0 2 0.82)
  (dl-text "SCHEDULE_TEXT" (+ (nth 3 xedges) 1.2) (- ty1 (* 3.5 rh)) 2.35 "Min" 0.0 0 2 0.82)
  (dl-text "SCHEDULE_TEXT" (+ (nth 4 xedges) 1.2) (- ty1 (* 3.5 rh)) 2.35 "HL"  0.0 0 2 0.82)
  (dl-text "SCHEDULE_TEXT" (+ (nth 5 xedges) 1.2) (- ty1 (* 3.5 rh)) 2.35 "HT"  0.0 0 2 0.82)

  (dl-text "SCHEDULE_TEXT" (+ (nth 2 xedges) 1.2)  (- ty1 (* 4.5 rh)) 2.30 "t"      0.0 0 2 0.82)
  (dl-text "SCHEDULE_TEXT" (+ (nth 3 xedges) 1.2)  (- ty1 (* 4.5 rh)) 2.30 "t"      0.0 0 2 0.82)
  (dl-text "SCHEDULE_TEXT" (+ (nth 4 xedges) 1.2)  (- ty1 (* 4.5 rh)) 2.30 "t"      0.0 0 2 0.82)
  (dl-text "SCHEDULE_TEXT" (+ (nth 5 xedges) 1.2)  (- ty1 (* 4.5 rh)) 2.30 "t"      0.0 0 2 0.82)
  (dl-text "SCHEDULE_TEXT" (+ (nth 6 xedges) 1.2)  (- ty1 (* 4.5 rh)) 2.30 "mm"     0.0 0 2 0.80)
  (dl-text "SCHEDULE_TEXT" (+ (nth 7 xedges) 1.2)  (- ty1 (* 4.5 rh)) 2.30 "mm"     0.0 0 2 0.80)
  (dl-text "SCHEDULE_TEXT" (+ (nth 8 xedges) 1.2)  (- ty1 (* 4.5 rh)) 2.30 "mm"     0.0 0 2 0.80)
  (dl-text "SCHEDULE_TEXT" (+ (nth 9 xedges) 1.2)  (- ty1 (* 4.5 rh)) 2.30 "mm"     0.0 0 2 0.80)
  (dl-text "SCHEDULE_TEXT" (+ (nth 10 xedges) 1.0) (- ty1 (* 4.5 rh)) 2.30 "radian" 0.0 0 2 0.78)
  (dl-text "SCHEDULE_TEXT" (+ (nth 11 xedges) 1.0) (- ty1 (* 4.5 rh)) 2.30 "radian" 0.0 0 2 0.78)

  ;; Row 5 starts directly with FIXED SPHERICAL BEARING (B1) (matching Original!)
  (setq rcur 5)

  (foreach b blocks
    (setq btitle (car b)
          brows  (cadr b))
    ;; Bearing Subheader Row
    (setq yc (- ty1 (* (+ rcur 0.5) rh)))
    (dl-text "VIEW_TITLES" (+ tx0 1.4) yc 2.38 btitle 0.0 0 2 0.78)
    (setq rcur (1+ rcur))
    (dl-line "SCHEDULE_GRID" tx0 (- ty1 (* rcur rh)) xcur (- ty1 (* rcur rh)))

    ;; 5 Load Case Rows (LC-1 .. LC-5)
    (foreach r brows
      (setq yc (- ty1 (* (+ rcur 0.5) rh)))
      (dl-line "SCHEDULE_GRID" (nth 1 xedges) (- ty1 (* (1+ rcur) rh)) (nth 1 xedges) (- ty1 (* rcur rh)))
      (dl-text "SCHEDULE_TEXT" (+ tx0 1.2) yc 2.35 (nth 0 r) 0.0 0 2 0.80)
      (dl-text "SCHEDULE_TEXT" (+ (nth 1 xedges) 1.2) yc 2.32 (nth 1 r) 0.0 0 2 0.75)

      (setq k 2)
      (while (< k 12)
        (setq txt (nth k r))
        (if (> (strlen txt) 0)
          (dl-text "SCHEDULE_TEXT" (- (nth (1+ k) xedges) 1.2) yc 2.38 txt 0.0 2 2 0.80)
        )
        (setq k (1+ k))
      )
      (setq rcur (1+ rcur))
      (if (< rcur tot-rows)
        (dl-line "SCHEDULE_GRID" tx0 (- ty1 (* rcur rh)) xcur (- ty1 (* rcur rh)))
      )
    )

    ;; Blank separator row between bearing blocks
    (if (< rcur tot-rows)
      (progn
        (foreach dxsub '(14.0 31.0 58.0 75.5 93.0)
          (setq subx (+ tx0 dxsub))
          (dl-line "SCHEDULE_GRID" subx (- ty1 (* (1+ rcur) rh)) subx (- ty1 (* rcur rh)))
        )
        (setq rcur (1+ rcur))
        (if (< rcur tot-rows)
          (dl-line "SCHEDULE_GRID" tx0 (- ty1 (* rcur rh)) xcur (- ty1 (* rcur rh)))
        )
      )
    )
  )
)

(defun s10-draw-both-force-tables ()
  ;; 1. LEFT TABLE: Serviceability Load Factors (SLS) - 34 rows (includes bottom grid row)
  (s10-draw-force-table 17.02 298.50 "Summary of Forces For Serviceability Load Factors :"
    (list
      (list "FIXED POT SPHERICAL BEARING (B1)"
        '(("LC-1" "Non Seismic, Without Live Load"                      "158" "158" "7.1"   "0"   "" "" "" "" ""      "")
          ("LC-2" "Non Seismic, Service conditions"                     "287" "154" "15.1"  "0"   "" "" "" "" "0.012" "-0.008")
          ("LC-3" "Seismic Sx=1, Sz=0.3, Sy =%%p0.3, Service conditions"   "209" "134" "104.3" "52"  "" "" "" "" ""      "")
          ("LC-4" "Seismic Sx=0.3, Sz=1, Sy =%%p0.3, Service conditions"   "237" "106" "32.2"  "174" "" "" "" "" ""      "")
          ("LC-5" "Seismic Sx=0.3, Sz=0.3, Sy =%%p1, Service conditions"   "240" "108" "32.2"  "52"  "" "" "" "" ""      ""))
      )
      (list "LONGITUDINAL GUIDED SPHERICAL BEARING (B2)"
        '(("LC-1" "Non Seismic, Without Live Load"                      "158" "158" "0" "0"   ""    ""   "" "" ""      "")
          ("LC-2" "Non Seismic, Service conditions"                     "287" "154" "0" "0"   "-50" "50" "" "" "0.012" "-0.008")
          ("LC-3" "Seismic Sx=1, Sz=0.3, Sy =%%p0.3, Service conditions"   "209" "134" "0" "52"  ""    ""   "" "" ""      "")
          ("LC-4" "Seismic Sx=0.3, Sz=1, Sy =%%p0.3, Service conditions"   "237" "106" "0" "174" ""    ""   "" "" ""      "")
          ("LC-5" "Seismic Sx=0.3, Sz=0.3, Sy =%%p1, Service conditions"   "240" "108" "0" "52"  ""    ""   "" "" ""      ""))
      )
      (list "TRANSVERSE GUIDED SPHERICAL BEARING (B3)"
        '(("LC-1" "Non Seismic, Without Live Load"                      "158" "158" "7.1"   "0" "" "" ""    ""   ""      "")
          ("LC-2" "Non Seismic, Service conditions"                     "287" "154" "15.1"  "0" "" "" "-25" "25" "0.012" "-0.008")
          ("LC-3" "Seismic Sx=1, Sz=0.3, Sy =%%p0.3, Service conditions"   "209" "134" "104.3" "0" "" "" ""    ""   ""      "")
          ("LC-4" "Seismic Sx=0.3, Sz=1, Sy =%%p0.3, Service conditions"   "237" "106" "32.2"  "0" "" "" ""    ""   ""      "")
          ("LC-5" "Seismic Sx=0.3, Sz=0.3, Sy =%%p1, Service conditions"   "240" "108" "32.2"  "0" "" "" ""    ""   ""      ""))
      )
      (list "FREE SLIDING SPHERICAL BEARING (B4)"
        '(("LC-1" "Non Seismic, Without Live Load"                      "158" "158" "0" "0" ""    ""   ""    ""   ""      "")
          ("LC-2" "Non Seismic, Service conditions"                     "287" "154" "0" "0" "-50" "50" "-25" "25" "0.012" "-0.008")
          ("LC-3" "Seismic Sx=1, Sz=0.3, Sy =%%p0.3, Service conditions"   "209" "134" "0" "0" ""    ""   ""    ""   ""      "")
          ("LC-4" "Seismic Sx=0.3, Sz=1, Sy =%%p0.3, Service conditions"   "237" "106" "0" "0" ""    ""   ""    ""   ""      "")
          ("LC-5" "Seismic Sx=0.3, Sz=0.3, Sy =%%p1, Service conditions"   "240" "108" "0" "0" ""    ""   ""    ""   ""      ""))
      )
    )
    32
  )

  ;; 2. RIGHT TABLE: Ultimate Load Factors (ULS) - 32 rows
  (s10-draw-force-table 344.25 298.50 "Summary of Forces For Ultimate Load Factors :"
    (list
      (list "FIXED SPHERICAL BEARING (B1)"
        '(("LC-1" "Non Seismic, Without Live Load"                      "218" "218" "10"  "0"   "" "" "" "" ""  "")
          ("LC-2" "Non Seismic, Service conditions"                     "411" "213" "23"  "0"   "" "" "" "" "0" "0")
          ("LC-3" "Seismic Sx=1, Sz=0.3, Sy =%%p0.3, Service conditions"   "385" "180" "155" "78"  "" "" "" "" ""  "")
          ("LC-4" "Seismic Sx=0.3, Sz=1, Sy =%%p0.3, Service conditions"   "427" "138" "47"  "261" "" "" "" "" ""  "")
          ("LC-5" "Seismic Sx=0.3, Sz=0.3, Sy =%%p1, Service conditions"   "431" "141" "47"  "78"  "" "" "" "" ""  ""))
      )
      (list "LONGITUDINAL GUIDED SPHERICAL BEARING (B2)"
        '(("LC-1" "Non Seismic, Without Live Load"                      "218" "218" "0" "0"   ""    ""   "" "" ""  "")
          ("LC-2" "Non Seismic, Service conditions"                     "411" "213" "0" "0"   "-50" "50" "" "" "0" "0")
          ("LC-3" "Seismic Sx=1, Sz=0.3, Sy =%%p0.3, Service conditions"   "282" "183" "0" "78"  ""    ""   "" "" ""  "")
          ("LC-4" "Seismic Sx=0.3, Sz=1, Sy =%%p0.3, Service conditions"   "324" "141" "0" "261" ""    ""   "" "" ""  "")
          ("LC-5" "Seismic Sx=0.3, Sz=0.3, Sy =%%p1, Service conditions"   "328" "144" "0" "78"  ""    ""   "" "" ""  ""))
      )
      (list "TRANSVERSE GUIDED SPHERICAL BEARING (B3)"
        '(("LC-1" "Non Seismic, Without Live Load"                      "218" "218" "10"  "0" "" "" ""    ""   ""  "")
          ("LC-2" "Non Seismic, Service conditions"                     "411" "213" "23"  "0" "" "" "-25" "25" "0" "0")
          ("LC-3" "Seismic Sx=1, Sz=0.3, Sy =%%p0.3, Service conditions"   "385" "180" "155" "0" "" "" ""    ""   ""  "")
          ("LC-4" "Seismic Sx=0.3, Sz=1, Sy =%%p0.3, Service conditions"   "427" "138" "47"  "0" "" "" ""    ""   ""  "")
          ("LC-5" "Seismic Sx=0.3, Sz=0.3, Sy =%%p1, Service conditions"   "385" "180" "47"  "0" "" "" ""    ""   ""  ""))
      )
      (list "FREE SLIDING SPHERICAL BEARING (B4)"
        '(("LC-1" "Non Seismic, Without Live Load"                      "218" "218" "0" "0" ""    ""   ""    ""   ""  "")
          ("LC-2" "Non Seismic, Service conditions"                     "411" "213" "0" "0" "-50" "50" "-25" "25" "0" "0")
          ("LC-3" "Seismic Sx=1, Sz=0.3, Sy =%%p0.3, Service conditions"   "385" "180" "0" "0" ""    ""   ""    ""   ""  "")
          ("LC-4" "Seismic Sx=0.3, Sz=1, Sy =%%p0.3, Service conditions"   "427" "138" "0" "0" ""    ""   ""    ""   ""  "")
          ("LC-5" "Seismic Sx=0.3, Sz=0.3, Sy =%%p1, Service conditions"   "385" "180" "0" "0" ""    ""   ""    ""   ""  ""))
      )
    )
    32
  )
)

;; ----------------------------------------------------------------------------
;; 5. NOTES (1..12), GENERAL DATA BOX & DIRECTIONAL LEGEND TABLE
;; ----------------------------------------------------------------------------
(defun s10-draw-notes-data-and-legend ( / xn yn lx0 ly1 lx1 c1 c2 c3 row)
  ;; ---------------- A. NOTES:- (1..12) ----------------
  (setq xn 689.76 yn 330.50)
  (dl-text "VIEW_TITLES" xn yn 4.40 "NOTES:-" 0.0 0 0 0.88)
  (dl-line "VIEW_TITLES" xn (- yn 0.9) (+ xn 26.0) (- yn 0.9))
  (setq yn (- yn 6.2))

  (foreach row
    '(("1."  "ALL DIMENSIONS ARE IN MILLIMETRES UNLESS OTHERWISE SPECIFIED.")
      ("2."  "MATERIAL SPECIFICATIONS, DESIGN OF BEARINGS, ACCEPTANCE")
      (""    "CRITERIA AND INSTALLATION SHALL BE IN ACCORDANCE WITH IRC:83")
      (""    "(PART IV)-2014 AND MORTH SPECIFICATIONS (FIFTH REVISION)")
      ("3."  "BEARINGS SHALL BE ONLY OBTAINED FROM MANUFACTURER")
      (""    "APPROVED BY MORTH.")
      ("4."  "INSTALLATION OF BEARINGS SHALL BE ONLY UNDER THE")
      (""    "SUPERVISION OF REPRESENTATIVE OF THE MANUFACTURER.")
      ("5."  "FOR DESIGN LOADS, MOVEMENT AND ROTATIONS REFER TABLE GIVEN")
      (""    "IN THIS DRAWING.")
      ("6."  "FOR BEARINGS, DETAILED SHOP DRAWINGS SHALL BE PREPARED BY")
      (""    "THE SUPPLIER AND BE DULY APPROVED BEFORE MANUFACTURING")
      (""    "AND INSTALLATION.")
      ("7."  "CERTIFICATE FOR ACCEPTANCE TEST ON BEARINGS SHALL BE")
      (""    "FURNISHED.")
      ("8."  "SUITABLE ERECTION CLAMPS FOR SAFE TRANSPORTATION AND")
      (""    "HANDLING")
      (""    "ALONG WITH TEMPLATE FOR ALIGNMENT SHALL BE PROVIDED BY THE")
      (""    "MANUFACTURER. THESE SHALL BE REMOVED AFTER INSTALLATION AT")
      (""    "AN APPROPRIATE TIME.")
      ("9."  "THE GROUT/BEDDING MORTAR SHALL BE HIGH STRENGTH FREE")
      (""    "FLOWING NON SHRINK GROUT (80 MPa STRENGTH)")
      ("10." "ALL BEARING SHALL BE PLACED IN TRULY HORIZONTAL PLAN ONLY.")
      ("11." "BEARING SHOULD CONFORM TO LATEST M.O.R.T.H. SPECIFICATIONS.")
      ("12." "THE CONTRACTOR AND SUPPLIER OF BEARING SHALL FURNISH A")
      (""    "MINIMUM TROUBLE FREE WARRANTY OF 10 YEARS FROM OPENING")
      (""    "OF BRIDGE."))
    (if (> (strlen (car row)) 0)
      (dl-text "NOTES" xn yn 2.15 (car row) 0.0 0 0 0.80)
    )
    (dl-text "NOTES" (+ xn 6.8) yn 2.15 (cadr row) 0.0 0 0 0.78)
    (setq yn (- yn 4.95))
  )

  ;; ---------------- B. GENERAL DATA BOX ----------------
  (dl-rect "SCHEDULE_GRID" 689.21 143.83 795.55 181.50)
  (dl-text "VIEW_TITLES" 693.0 175.0 3.80 "GENERAL DATA:" 0.0 0 0 0.86)
  (dl-line "VIEW_TITLES" 693.0 174.0 737.5 174.0)

  (dl-text "NOTES" 693.0 168.4 2.40 "1.  STRUCTURE IS LOCATED IN SEISMIC ZONE-V" 0.0 0 0 0.80)
  (dl-text "NOTES" 693.0 163.0 2.40 "2.  GRADE OF CONCRETE"                      0.0 0 0 0.80)
  (dl-text "NOTES" 701.5 157.8 2.40 "ABUTMENT CAP"   0.0 0 0 0.80)
  (dl-text "NOTES" 768.0 157.8 2.40 "-   M35"        0.0 0 0 0.82)
  (dl-text "NOTES" 701.5 152.6 2.40 "PEDESTAL"       0.0 0 0 0.80)
  (dl-text "NOTES" 768.0 152.6 2.40 "-   M45"        0.0 0 0 0.82)
  (dl-text "NOTES" 701.5 147.4 2.40 "SUPERSTRUCTURE" 0.0 0 0 0.80)
  (dl-text "NOTES" 768.0 147.4 2.40 "-   M45"        0.0 0 0 0.82)

  ;; ---------------- C. LEGEND:- TABLE ----------------
  (setq lx0 708.39
        ly1 124.82
        c1  717.74
        c2  732.43
        c3  773.66
        lx1 812.99)

  (dl-text "VIEW_TITLES" lx0 127.4 3.70 "LEGEND:-" 0.0 0 0 0.86)
  (dl-line "VIEW_TITLES" lx0 126.5 732.8 126.5)
  (dl-rect "SCHEDULE_GRID" lx0 54.09 lx1 ly1)
  (dl-line "SCHEDULE_GRID" c1  54.09 c1  ly1)
  (dl-line "SCHEDULE_GRID" c2  54.09 c2  ly1)
  (dl-line "SCHEDULE_GRID" c3  54.09 c3  ly1)

  (dl-line "SCHEDULE_GRID" lx0 104.68 lx1 104.68)
  (dl-line "SCHEDULE_GRID" lx0  88.30 lx1  88.30)
  (dl-line "SCHEDULE_GRID" lx0  71.96 lx1  71.96)

  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ c3 lx1)) 120.4 1.95 "NO. OF BEARING/SPAN" 0.0 1 2 0.78)

  ;; Row 1: FX
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ lx0 c1)) 112.2 2.75 "FX" 0.0 1 2 0.86)
  (s10-bearing-symbol (* 0.5 (+ c1 c2)) 112.2 2.45 "FX")
  (dl-text "SCHEDULE_TEXT" (+ c2 1.8) 113.8 2.00 "SPHERICAL TYPE FIXED" 0.0 0 2 0.78)
  (dl-text "SCHEDULE_TEXT" (+ c2 1.8) 110.2 2.00 "BEARING"              0.0 0 2 0.78)
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ c3 lx1)) 111.5 2.55 "1" 0.0 1 2 0.86)

  ;; Row 2: TG
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ lx0 c1)) 96.2 2.75 "TG" 0.0 1 2 0.86)
  (s10-bearing-symbol (* 0.5 (+ c1 c2)) 96.2 2.45 "TG")
  (dl-text "SCHEDULE_TEXT" (+ c2 1.8) 99.6  1.95 "SPHERICAL TYPE"      0.0 0 2 0.78)
  (dl-text "SCHEDULE_TEXT" (+ c2 1.8) 96.2  1.95 "TRANSVERSE GUIDED"   0.0 0 2 0.78)
  (dl-text "SCHEDULE_TEXT" (+ c2 1.8) 92.8  1.95 "BEARING"             0.0 0 2 0.78)
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ c3 lx1)) 96.2 2.55 "2" 0.0 1 2 0.86)

  ;; Row 3: LG
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ lx0 c1)) 79.8 2.75 "LG" 0.0 1 2 0.86)
  (s10-bearing-symbol (* 0.5 (+ c1 c2)) 79.8 2.45 "LG")
  (dl-text "SCHEDULE_TEXT" (+ c2 1.8) 83.2  1.95 "SPHERICAL TYPE"      0.0 0 2 0.78)
  (dl-text "SCHEDULE_TEXT" (+ c2 1.8) 79.8  1.95 "LONGITUDINAL GUIDED" 0.0 0 2 0.78)
  (dl-text "SCHEDULE_TEXT" (+ c2 1.8) 76.4  1.95 "BEARING"             0.0 0 2 0.78)
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ c3 lx1)) 79.8 2.55 "1" 0.0 1 2 0.86)

  ;; Row 4: FR
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ lx0 c1)) 63.0 2.75 "FR" 0.0 1 2 0.86)
  (s10-bearing-symbol (* 0.5 (+ c1 c2)) 63.0 2.45 "FR")
  (dl-text "SCHEDULE_TEXT" (+ c2 1.8) 64.8  2.00 "SPHERICAL TYPE FREE" 0.0 0 2 0.78)
  (dl-text "SCHEDULE_TEXT" (+ c2 1.8) 61.2  2.00 "BEARING"             0.0 0 2 0.78)
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ c3 lx1)) 63.0 2.55 "2" 0.0 1 2 0.86)
)

;; ----------------------------------------------------------------------------
;; 6. MASTER COMMANDS: BRGFORCE  &  DLSD
;; ----------------------------------------------------------------------------
(defun c:BRGFORCE ( / *error* old-cmd old-osm old-fil old-lay old-col old-lt old-lts)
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

  (princ "\n[Design Line] Setting up 26 semantic layers & DimStyle (GFC_DIM_100)...")
  (dl-setup-layers-and-styles '(("GFC_DIM_100" 67.859)))

  (princ "\n[Design Line] Generating S10 Spherical Bearing Force & Layout (45m PSC Bridge)...")
  (s10-draw-bearing-plan)
  (s10-draw-both-force-tables)
  (s10-draw-notes-data-and-legend)
  (dl-draw-a1-border-and-titleblock
    "DETAIL OF SPHERICAL BEARING FORCE FOR BRIDGE"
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
  (princ "\n[Design Line] SUCCESS! S10 Bearing Force & Layout generated.")
  (princ)
)

(defun c:DLSD () (c:BRGFORCE))

(princ "\n======================================================================")
(princ "\n DESIGN LINE AutoLISP: S10_BEARING_FORCE_AND_LAYOUT.lsp Loaded")
(princ "\n Type  BRGFORCE  (or  DLSD ) and press ENTER to generate drawing.")

;;; --- Zero-Click AutoCAD Vector PDF Plotter (Type PDFNOW or PDFCOLOR) ---
(vl-load-com)
(setq *DL_ACTIVE_SHEET* "S10_BEARING_FORCE_AND_LAYOUT")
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
