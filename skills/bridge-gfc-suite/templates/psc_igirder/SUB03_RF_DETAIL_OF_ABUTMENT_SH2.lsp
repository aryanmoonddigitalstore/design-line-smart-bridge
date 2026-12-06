;; ============================================================================
;; DESIGN LINE CONSULTANCY SERVICES
;; FILE    : SUB03_RF_DETAIL_OF_ABUTMENT_SH2.lsp
;; DRAWING : REINFORCEMENT DETAIL OF ABUTMENT FOOTING, ABUTMENT SHAFT, ABUTMENT CAP,
;;           DIRT WALL, RETURN WALL AND BEARING PEDESTAL OF ABUTMENT (SHEET 2)
;; PROJECT : CONSTRUCTION OF 45 m SPAN PSC I-GIRDER DOUBLE LANE STANDALONE BRIDGE
;;           NEAR UPGRADATION OF ROAD OF KOTLI TO SHIKARI Km 6th RD 925-975
;; SHEET   : A1 LANDSCAPE (841 x 594 mm) - MULTI-SCALE COLOR-CODED GFC SHEET
;;           * Return Wall Elevation & Sections G-G, F-F, E-E       : 1:50
;;           * Longitudinal & Transverse Seismic Stoppers (I-I,H-H) : 1:25
;;           * 8 Dia Mesh 'm1' (1:20) & 8 Dia Mesh 'm2' (1:15)      : 1:20 / 1:15
;; USAGE   : Load in AutoCAD via APPLOAD -> Type Command: ABUTRF2  (or DLSD)
;; ============================================================================

;; ----------------------------------------------------------------------------
;; 0. COMPLETE IDENTIFIED BAR MANIFEST (*DL_BARS*) - RETURN WALL & STOPPERS SH-2
;; ----------------------------------------------------------------------------
(setq *DL_BARS*
  '(
    ;; Return Wall Reinforcement (r1..r11) - EARTH FACE vs OTHER FACE
    ("r1"  "RETURN_WALL"   "TOP_CROWN"         16 "4 NOS."                            "U_DN_300_700"      "Return wall top longitudinal cap bar")
    ("r2"  "RETURN_WALL"   "OTHER_FACE_VERT"   12 "100 C/C"                           "U_UP_300_500"      "Return wall lower vertical bar on OTHER FACE")
    ("r2a" "RETURN_WALL"   "OTHER_FACE_VERT"   12 "100 C/C"                           "U_UP_300_500"      "Return wall upper vertical bar on OTHER FACE")
    ("r3"  "RETURN_WALL"   "EARTH_FACE_VERT"   20 "100 C/C"                           "HOOK_300_LOOP"     "Return wall lower main vertical bar on EARTH FACE")
    ("r3a" "RETURN_WALL"   "EARTH_FACE_VERT"   25 "100 C/C"                           "HOOK_300_LOOP"     "Return wall heavy vertical bar on EARTH FACE")
    ("r4"  "RETURN_WALL"   "OTHER_FACE_HORZ"   12 "100 C/C"                           "C_300_500"         "Return wall horizontal bar on OTHER FACE")
    ("r5"  "RETURN_WALL"   "EARTH_FACE_HORZ"   20 "100 C/C"                           "Z_300_500"         "Return wall horizontal main bar on EARTH FACE")
    ("r6"  "RETURN_WALL"   "FREE_END_FACE"     16 "4 NOS. (LENGTH & SHAPE VARYING)"   "C_300_500"         "Return wall free vertical/end face U-bars")
    ("r7"  "RETURN_WALL"   "HAUNCH_SHAFT"      10 "2 NOS."                            "STRAIGHT"          "Vertical corner bars at Return Wall - Shaft haunch")
    ("r8"  "RETURN_WALL"   "HAUNCH_SHAFT_DIAG" 10 "100 C/C"                           "HAIRPIN_150_150"   "Diagonal corner hairpins at Return Wall - Shaft junction")
    ("r9"  "RETURN_WALL"   "HAUNCH_DIRTWALL"   10 "2 NOS."                            "STRAIGHT"          "Vertical corner bars at Return Wall - Dirt Wall haunch")
    ("r10" "RETURN_WALL"   "HAUNCH_DW_DIAG"    10 "100 C/C"                           "HAIRPIN_150_150"   "Diagonal corner hairpins at Return Wall - Dirt Wall junction")
    ("r11" "RETURN_WALL"   "CROSS_LINKS"       10 "200 C/C HORZ & 200 C/C VERT"       "VERT_C_LINK"       "Cross-ties connecting EARTH FACE & OTHER FACE")

    ;; Transverse Seismic Stopper Reinforcement (Ts1..Ts4)
    ("Ts1" "TRANS_STOPPER" "MAIN_VERT_LOOPS"   20 "5 NOS."                            "U_ANCHOR_500"      "Main vertical U/L-bars anchored 400mm into Abutment Cap")
    ("Ts2" "TRANS_STOPPER" "OUTER_STIRRUPS"    10 "2 LEGGED STIRRUPS @150 C/C VERT"   "CLOSED_2L"         "2-legged outer closed horizontal stirrups")
    ("Ts3" "TRANS_STOPPER" "INNER_STIRRUPS"    10 "4 LEGGED STIRRUPS @150 C/C VERT"   "CROSS_4L"          "4-legged orthogonal internal stirrups")
    ("Ts4" "TRANS_STOPPER" "SIDE_U_BARS"       16 "3 NOS."                            "U_DN_CAP"          "Transverse side U-bars")

    ;; Longitudinal Seismic Stopper Reinforcement (Ls1..Ls4)
    ("Ls1" "LONG_STOPPER"  "MAIN_VERT_BARS"    20 "9 NOS."                            "Z_300_300"         "Main vertical cranked bars anchored 600mm into Cap")
    ("Ls2" "LONG_STOPPER"  "END_U_BARS"        16 "2 NOS."                            "U_DN_CAP"          "Stopper end vertical U-bars")
    ("Ls3" "LONG_STOPPER"  "OUTER_STIRRUPS"    10 "2 LEGGED STIRRUPS @ 150 C/C"       "CLOSED_2L"         "2-legged outer horizontal stirrups")
    ("Ls4" "LONG_STOPPER"  "INNER_STIRRUPS"    10 "4 LEGGED STIRRUPS @ 150 C/C"       "DOUBLE_4L"         "4-legged internal horizontal stirrups")

    ;; Mild Steel S250 Bursting Meshes (m1 & m2)
    ("m1"  "BURST_MESH"    "PEDESTAL_TOP"       8 "75 C/C (550x550, 2 LAYERS)"        "GRID_550x550"      "MS S250 mesh at each bearing pedestal location in 2 layers")
    ("m2"  "BURST_MESH"    "JACK_PAD_TOP"       8 "75 C/C (450x450, 2 LAYERS)"        "GRID_450x450"      "MS S250 mesh at each jack location in cap (20mm & 100mm)")
  )
)

;; ============================================================================
;; 1. SHARED GOLD-STANDARD AUTOLISP FOUNDATION BLOCK
;; ============================================================================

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
  (setvar "DIMTXT"   1.85)
  (setvar "DIMASZ"   1.70)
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

;; K-139: consultant A2->A1 (1.478x) plot text parity - layer-wise text cap-height factor
(setq *DL_TXT_K* 1.6)
(defun dl-text-scale (lay)
  (cond ((or (= lay "SCHEDULE_TEXT") (= lay "NOTES")) 1.55)
        ((= lay "TEXT_LABELS") 1.28)
        (T 1.0)))
(defun dl-text (lay x y h txt rot-deg halign valign wid)
  (setq h (* (float h) (dl-text-scale lay)))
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

(defun dl-bm (cx cy r lbl)
  (dl-circle "BAR_LABELS" cx cy r)
  (dl-text "BAR_LABELS" cx cy (* r 0.72) lbl 0.0 1 2 0.80)
)

(defun dl-leader-bm (cx cy r lbl tx ty)
  (dl-bm cx cy r lbl)
  (setq dx (- tx cx) dy (- ty cy) d (sqrt (+ (* dx dx) (* dy dy))))
  (if (> d (+ r 0.2))
    (progn
      (setq sx (+ cx (* r (/ dx d))) sy (+ cy (* r (/ dy d))))
      (dl-line "BAR_LABELS" sx sy tx ty)
      (dl-arrow "BAR_LABELS" sx sy tx ty 1.50 0.52)
    )
  )
)

(defun dl-orth-bm (cx cy r lbl xk yk tx ty)
  (dl-bm cx cy r lbl)
  (setq sx (if (< xk cx) (- cx r) (if (> xk cx) (+ cx r) cx))
        sy (if (= xk cx) (if (< yk cy) (- cy r) (+ cy r)) cy))
  (dl-poly "BAR_LABELS" (list (list sx sy) (list xk yk) (list tx ty)) nil)
  (dl-arrow "BAR_LABELS" xk yk tx ty 1.50 0.52)
)

(defun dl-title-bubble (cx y h txt scale-txt)
  (setq halfw (* 0.44 h (strlen txt)))
  (setq bx (- cx halfw 4.6))
  (dl-circle "VIEW_TITLES" bx (+ y (* 0.35 h)) 3.0)
  (dl-line "VIEW_TITLES" (- bx 3.0) (+ y (* 0.35 h)) (+ bx 3.0) (+ y (* 0.35 h)))
  (dl-text "VIEW_TITLES" bx (+ y (* 0.35 h) 1.2) 1.5 "-" 0.0 1 2 0.85)
  (dl-text "VIEW_TITLES" bx (- (+ y (* 0.35 h)) 1.2) 1.5 "-" 0.0 1 2 0.85)
  (dl-text "VIEW_TITLES" cx y h txt 0.0 1 0 0.88)
  (dl-line "VIEW_TITLES" (- cx halfw) (- y (* 0.32 h)) (+ cx halfw) (- y (* 0.32 h)))
  (if (and scale-txt (> (strlen scale-txt) 0))
    (dl-text "VIEW_TITLES" cx (- y (* 1.28 h)) (* 0.72 h) scale-txt 0.0 1 0 0.85)
  )
)

(defun dl-face-banner (cx cy txt)
  ;; Hatched vertical face identification badge: EARTH FACE vs OTHER FACE
  (dl-rect "EARTH_FILTER" (- cx 3.2) (- cy 13.5) (+ cx 3.2) (+ cy 13.5))
  (dl-rect "CONCRETE"     (- cx 2.3) (- cy 12.6) (+ cx 2.3) (+ cy 12.6))
  (dl-text "TEXT_LABELS" cx cy 1.75 txt 90.0 1 2 0.82)
)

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

(defun dl-break-h (lay x1 x2 y)
  (setq xm (* 0.5 (+ x1 x2)))
  (dl-poly lay
    (list
      (list x1 y)
      (list (- xm 1.0) y)
      (list (- xm 0.5) (+ y 1.2))
      (list (+ xm 0.5) (- y 1.2))
      (list (+ xm 1.0) y)
      (list x2 y)
    )
    nil
  )
)

(defun dl-break-v (lay x y1 y2)
  (setq ym (* 0.5 (+ y1 y2)))
  (dl-poly lay
    (list
      (list x y1)
      (list x (- ym 1.0))
      (list (- x 1.2) (- ym 0.5))
      (list (+ x 1.2) (+ ym 0.5))
      (list x (+ ym 1.0))
      (list x y2)
    )
    nil
  )
)

(defun dl-sec-flag-circle (cx cy r lbl dir-ang)
  (dl-circle "SECTION_CENTER" cx cy r)
  (dl-line "SECTION_CENTER" (- cx r) cy (+ cx r) cy)
  (dl-text "SECTION_CENTER" cx (+ cy (* 0.42 r)) (* 0.70 r) lbl 0.0 1 2 0.86)
  (dl-text "SECTION_CENTER" cx (- cy (* 0.45 r)) (* 0.55 r) "-" 0.0 1 2 0.86)
  (setq rad (* pi (/ (float dir-ang) 180.0)))
  (setq tipx (+ cx (* (+ r 2.2) (cos rad)))
        tipy (+ cy (* (+ r 2.2) (sin rad)))
        p1x  (+ cx (* r (cos (+ rad 0.55))))
        p1y  (+ cy (* r (sin (+ rad 0.55))))
        p2x  (+ cx (* r (cos (- rad 0.55))))
        p2y  (+ cy (* r (sin (- rad 0.55)))))
  (dl-solid3 "SECTION_CENTER" tipx tipy p1x p1y p2x p2y)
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
  (dl-text "TITLEBLOCK_TEXT"  5.31 7.66 2.0 "REV"  0.0 1 2 0.82)
  (dl-text "TITLEBLOCK_TEXT" 20.70 7.66 2.0 "DATE" 0.0 1 2 0.82)
  (dl-text "TITLEBLOCK_TEXT" 71.90 7.66 2.0 "DESCRIPTION OF REVISIONS" 0.0 1 2 0.82)

  (dl-text "TITLEBLOCK_TEXT" 115.2 44.5 2.0 "CLIENT / AUTHORITY :"   0.0 0 0 0.84)
  (dl-text "TITLEBLOCK_TEXT" 149.0 30.8 2.5 "EXECUTIVE ENGINEER"     0.0 0 0 0.86)
  (dl-text "TITLEBLOCK_TEXT" 149.0 25.0 2.5 "PWD R&B DIVISION KATRA" 0.0 0 0 0.86)
  (dl-text "TITLEBLOCK_TEXT" 149.0 19.2 2.5 "JAMMU"                  0.0 0 0 0.86)

  (dl-text "TITLEBLOCK_TEXT" 212.5 44.5 2.0  "PROJECT :" 0.0 0 0 0.84)
  (dl-text "TITLEBLOCK_TEXT" 214.8 33.2 2.25 "CONSTRUCTION OF 45 m SPAN PSC I-GIRDER"  0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 214.8 28.0 2.25 "DOUBLE LANE STANDALONE BRIDGE NEAR"      0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 214.8 22.8 2.25 "UPGRADATION OF ROAD OF KOTLI TO SHIKARI" 0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 214.8 17.6 2.25 "Km 6th RD 925-975"                       0.0 0 0 0.82)

  (dl-text "TITLEBLOCK_TEXT" 313.5 44.5 2.0 "CONSULTANT :" 0.0 0 0 0.84)
  (dl-solid3 "CONSULTANT_LOGO" 331.0 36.2 327.2 28.5 330.3 29.5)
  (dl-solid3 "CONSULTANT_LOGO" 331.0 36.2 334.8 28.5 331.7 29.5)
  (dl-poly   "CONSULTANT_LOGO" '((324.5 30.2) (331.0 25.8) (337.5 30.2) (335.8 31.3) (331.0 28.0) (326.2 31.3)) T)
  (dl-text   "CONSULTANT_LOGO" 331.0 21.8 2.8  "DESIGN LINE"          0.0 1 0 0.85)
  (dl-text   "CONSULTANT_LOGO" 331.0 18.8 1.55 "CONSULTANCY SERVICES" 0.0 1 0 0.82)

  (dl-text "TITLEBLOCK_TEXT" 351.0 32.5 2.45 "DESIGN LINE CONSULTANCY SERVICES"         0.0 0 0 0.84)
  (dl-text "TITLEBLOCK_TEXT" 351.0 27.6 2.05 "SCO 752-754 , 7TH FLOOR ,SATYA THE HIVE," 0.0 0 0 0.80)
  (dl-text "TITLEBLOCK_TEXT" 351.0 23.2 2.05 "SECTOR 102, GURUGRAM-122505"              0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 351.0 18.8 2.05 "MB.   09818438983"                        0.0 0 0 0.82)

  (foreach yr '(14.01 22.82 31.62 40.43)
    (dl-line "TITLEBLOCK" 597.32 yr 686.99 yr)
  )
  (dl-text "TITLEBLOCK_TEXT" 601.5 44.8 2.2  "DRAWN BY"      0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 661.2 44.8 2.5  "ALI"           0.0 1 2 0.86)
  (dl-text "TITLEBLOCK_TEXT" 601.5 36.0 2.2  "DESIGNED BY"   0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 661.2 36.0 2.5  "HT"            0.0 1 2 0.86)
  (dl-text "TITLEBLOCK_TEXT" 601.5 27.2 2.2  "CHECKED BY"    0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 661.2 27.2 2.5  "AK"            0.0 1 2 0.86)
  (dl-text "TITLEBLOCK_TEXT" 601.5 18.4 2.2  "APPROVED BY"   0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 661.2 18.4 2.5  "AK"            0.0 1 2 0.86)
  (dl-text "TITLEBLOCK_TEXT" 601.5  9.6 2.2  "DATE:"         0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 661.2  9.6 2.35 "NOVEMBER 2026" 0.0 1 2 0.84)

  (dl-line "TITLEBLOCK" 686.99 36.41 839.13 36.41)
  (dl-line "TITLEBLOCK" 686.99 19.64 839.13 19.64)
  (dl-text "TITLEBLOCK_TEXT" 689.5 42.5 2.5  "STATUS   :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 778.0 42.5 3.1  "REASI J&K"  0.0 1 2 0.88)

  (dl-text "TITLEBLOCK_TEXT" 689.5 28.0 2.5  "TITLE     :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 764.5 32.8 1.80 t1 0.0 1 2 0.77)
  (dl-text "TITLEBLOCK_TEXT" 764.5 28.0 1.80 t2 0.0 1 2 0.77)
  (dl-text "TITLEBLOCK_TEXT" 764.5 23.2 1.80 t3 0.0 1 2 0.79)

  (dl-text "TITLEBLOCK_TEXT" 689.5 12.4 2.5  "DRG. NO. :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 776.0 12.4 2.5  drgno        0.0 1 2 0.84)
)

;; ============================================================================
;; 2. MODULAR RETURN WALL VIEWS: ELEVATION, SECTION G-G, SECTION F-F, SECTION E-E
;; ============================================================================

(defun dl-draw-return-wall-rf-elevation ()
  ;; Elevation of Return Wall + Dashed Footing/Shaft/Cap/Dirt-Wall (Scale 1:50)
  (setq x-toe 62.0
        x-s1  112.0
        x-s2  132.0
        x-dw1 143.0
        x-dw2 149.0
        x-hl  248.0
        yfb   352.0
        yfm   372.0
        yft   392.0
        ycb   472.0
        yct   484.0
        ydt   546.0)

  ;; Dashed reference outline of Footing, Shaft, Cap, Pedestal & Dirt Wall
  (dl-poly "CONCRETE_HIDDEN"
    (list
      (list x-toe yfb)
      (list x-hl  yfb)
      (list x-hl  yfm)
      (list x-s2  yft)
      (list x-s2  ycb)
      (list x-dw2 ycb)
      (list x-dw2 ydt)
      (list x-dw1 ydt)
      (list x-dw1 yct)
      (list (- x-s1 2.0) yct)
      (list (- x-s1 2.0) ycb)
      (list x-s1  ycb)
      (list x-s1  yft)
      (list x-toe yfm)
    )
    T
  )
  (dl-poly "CONCRETE_HIDDEN" (list (list 114.0 yct) (list 114.0 491.0) (list 132.0 491.0) (list 132.0 yct)) nil)
  ;; Top-left dirt-wall notch crosshatch (matching consultant sample)
  (dl-rect "CONCRETE" x-dw2 (- ydt 4.5) (+ x-dw2 3.8) ydt)
  (dl-line "HATCH" x-dw2 (- ydt 4.5) (+ x-dw2 3.8) ydt)
  (dl-line "HATCH" x-dw2 ydt (+ x-dw2 3.8) (- ydt 4.5))

  ;; Solid Return Wall elevation outline
  (dl-poly "CONCRETE"
    (list
      (list x-dw2 ydt)
      (list x-hl  ydt)
      (list x-hl  yfb)
    )
    nil
  )

  ;; Representative Return Wall reinforcement:
  ;; r1 top cap bar + r6 free end vertical bar + 45-deg corner hairpins
  (dl-line "REBAR_MAIN" (+ x-dw2 1.0) (- ydt 1.2) (- x-hl 1.2) (- ydt 1.2))
  (dl-line "REBAR_MAIN" (- x-hl 1.2)  (+ yfb 1.2) (- x-hl 1.2) (- ydt 1.2))
  (dl-line "REBAR_STIRRUP" (- x-hl 7.5) (- ydt 1.2) (- x-hl 1.2) (- ydt 7.5))
  (dl-line "REBAR_STIRRUP" (- x-hl 7.5) (+ yfb 1.2) (- x-hl 1.2) (+ yfb 7.5))

  ;; Vertical bars: r2a/r2 (solid near/other face) + r3a/r3 (dashed far/earth face) with end dots & mid-height lap ticks
  (dl-line "REBAR_MAIN" 176.0 (+ yfb 1.2) 176.0 (- ydt 1.2))
  (dl-dot 176.0 (- ydt 1.2) 0.58)
  (dl-dot 176.0 (+ yfb 1.2) 0.58)
  (dl-line "REBAR_MAIN" 174.6 490.0 177.4 490.0)

  (dl-ltype-line "REBAR_HIDDEN" "DASHED" 162.0 (+ yfb 1.2) 162.0 (- ydt 1.2))
  (dl-dot 162.0 (- ydt 1.2) 0.58)
  (dl-dot 162.0 (+ yfb 1.2) 0.58)

  (dl-line "REBAR_WEB_SKIN" 194.0 (+ yfb 1.2) 194.0 (- ydt 1.2))
  (dl-dot 194.0 (- ydt 1.2) 0.58)
  (dl-dot 194.0 (+ yfb 1.2) 0.58)
  (dl-line "REBAR_WEB_SKIN" 192.6 492.0 195.4 492.0)

  (dl-ltype-line "REBAR_HIDDEN" "DASHED" 218.0 (+ yfb 1.2) 218.0 (- ydt 1.2))
  (dl-dot 218.0 (- ydt 1.2) 0.58)
  (dl-dot 218.0 (+ yfb 1.2) 0.58)
  (dl-line "REBAR_HIDDEN" 216.6 492.0 219.4 492.0)

  ;; Horizontal bars: upper (Dirt-wall zone) & lower (Shaft zone) -> r4 solid (other), r5 dashed (earth) with end dots
  (dl-ltype-line "REBAR_HIDDEN" "DASHED" (+ x-dw1 1.5) 516.0 (- x-hl 1.2) 516.0)
  (dl-dot (+ x-dw1 1.5) 516.0 0.58)
  (dl-dot (- x-hl 1.2)  516.0 0.58)

  (dl-line "REBAR_MAIN" (+ x-dw1 1.5) 504.0 (- x-hl 1.2) 504.0)
  (dl-dot (+ x-dw1 1.5) 504.0 0.58)
  (dl-dot (- x-hl 1.2)  504.0 0.58)

  (dl-line "REBAR_MAIN" (+ x-s1 1.5) 456.0 (- x-hl 1.2) 456.0)
  (dl-dot (+ x-s1 1.5) 456.0 0.58)
  (dl-dot (- x-hl 1.2) 456.0 0.58)

  (dl-ltype-line "REBAR_HIDDEN" "DASHED" (+ x-s1 1.5) 442.0 (- x-hl 1.2) 442.0)
  (dl-dot (+ x-s1 1.5) 442.0 0.58)
  (dl-dot (- x-hl 1.2) 442.0 0.58)

  ;; Section Flags G (top), F (upper right), E (lower right) + matching left/bottom section-cut L-ticks
  (dl-sec-flag-circle 198.0 (+ ydt 22.0) 4.8 "G" 180.0)
  (dl-line "SECTION_CENTER" 198.0 (+ ydt 17.2) 198.0 (+ ydt 4.0))
  (dl-line "SECTION_CENTER" 198.0 (- yfb 7.5) 198.0 (- yfb 2.0))
  (dl-line "SECTION_CENTER" 198.0 (- yfb 7.5) 202.0 (- yfb 7.5))

  (dl-sec-flag-circle (+ x-hl 18.0) 510.0 4.8 "F" 90.0)
  (dl-line "SECTION_CENTER" (+ x-hl 4.0) 510.0 (+ x-hl 13.2) 510.0)
  (dl-line "SECTION_CENTER" 132.0 510.0 137.5 510.0)
  (dl-line "SECTION_CENTER" 132.0 510.0 132.0 514.0)

  (dl-sec-flag-circle (+ x-hl 18.0) 434.0 4.8 "E" 90.0)
  (dl-line "SECTION_CENTER" (+ x-hl 4.0) 434.0 (+ x-hl 13.2) 434.0)
  (dl-line "SECTION_CENTER" 96.0 434.0 102.0 434.0)
  (dl-line "SECTION_CENTER" 96.0 434.0 96.0 438.0)

  ;; Bar-Mark Callouts (r1, r2a, r3a, r6, r2, r3, r4, r5)
  (dl-orth-bm 162.0 (+ ydt 10.0) 2.7 "r1"  168.0 (+ ydt 10.0) 168.0 (- ydt 1.2))
  (dl-orth-bm 184.0 (+ ydt 10.0) 2.9 "r2a" 176.0 (+ ydt 10.0) 176.0 (- ydt 5.0))
  (dl-orth-bm 212.0 (+ ydt 10.0) 2.9 "r3a" 218.0 (+ ydt 10.0) 218.0 (- ydt 5.0))
  (dl-orth-bm 238.0 (+ ydt 10.0) 2.7 "r6"  244.0 (+ ydt 10.0) (- x-hl 4.0) (- ydt 4.0))
  (dl-leader-bm (+ x-hl 12.0) 534.0 2.7 "r1" (- x-hl 1.2) (- ydt 1.2))

  (dl-orth-bm (+ x-hl 12.0) 462.0 2.7 "r2" 194.0 462.0 194.0 456.0)
  (dl-orth-bm (+ x-hl 12.0) 448.0 2.7 "r3" 218.0 448.0 218.0 442.0)
  (dl-orth-bm (+ x-hl 12.0) 420.0 2.7 "r4" 236.0 420.0 236.0 456.0)
  (dl-orth-bm (+ x-hl 12.0) 406.0 2.7 "r5" 228.0 406.0 228.0 442.0)
  (dl-orth-bm (+ x-hl 12.0) 378.0 2.7 "r6" (+ x-hl 5.0) 378.0 (- x-hl 1.2) 378.0)
  (dl-orth-bm 232.0 (- yfb 8.0) 2.7 "r6" 240.0 (- yfb 8.0) (- x-hl 4.0) (+ yfb 4.0))

  ;; Left reference labels
  (dl-text "TEXT_LABELS" 74.0 494.0 1.85 "BEARING PEDESTAL"   0.0 0 0 0.80)
  (dl-text "TEXT_LABELS" 74.0 491.0 1.85 "REINF. REFER"       0.0 0 0 0.80)
  (dl-text "TEXT_LABELS" 74.0 488.0 1.85 "SEPARATE DETAIL"    0.0 0 0 0.80)
  (dl-line "TEXT_LABELS" 104.0 491.0 114.0 491.0)

  (dl-text "TEXT_LABELS" 62.0 412.0 1.85 "ABUTMENT"     0.0 0 0 0.80)
  (dl-text "TEXT_LABELS" 62.0 409.0 1.85 "SHAFT REINF." 0.0 0 0 0.80)
  (dl-line "TEXT_LABELS" 88.0 411.0 x-s1 411.0)

  (dl-text "TEXT_LABELS" 54.0 386.0 1.85 "FOOTING REINF." 0.0 0 0 0.80)
  (dl-poly "TEXT_LABELS" (list (list 82.0 387.0) (list 92.0 387.0) (list 92.0 374.0)) nil)

  (dl-title-bubble 156.0 332.0 2.85 "ELEVATION SHOWING REINFORCEMENT" "")
  (dl-text "VIEW_TITLES" 156.0 327.0 2.85 "DETAIL OF RETURN WALL" 0.0 1 0 0.86)
  (dl-line "VIEW_TITLES" 102.0 326.0 210.0 326.0)
  (dl-text "VIEW_TITLES" 118.0 322.5 2.00 "(SCALE-1:50)" 0.0 0 0 0.84)

  ;; LEGEND Table under Elevation (x = 92..196, y = 278..312)
  (dl-text "VIEW_TITLES" 92.0 314.5 2.55 "LEGEND" 0.0 0 0 0.86)
  (dl-line "VIEW_TITLES" 92.0 313.6 112.0 313.6)
  (dl-rect "SCHEDULE_GRID" 92.0 278.0 196.0 311.5)
  (dl-line "SCHEDULE_GRID" 92.0 300.5 196.0 300.5)
  (dl-line "SCHEDULE_GRID" 92.0 285.5 196.0 285.5)
  (dl-line "SCHEDULE_GRID" 148.0 278.0 148.0 311.5)

  (dl-text "SCHEDULE_TEXT" 94.0 307.2 1.60 "REINFORCEMENT AT" 0.0 0 2 0.78)
  (dl-text "SCHEDULE_TEXT" 94.0 303.2 1.60 "NEAR/OTHER FACE"  0.0 0 2 0.78)
  (dl-line "REBAR_MAIN" 152.0 305.5 192.0 305.5)

  (dl-text "SCHEDULE_TEXT" 94.0 296.8 1.55 "REINFORCEMENT AT FAR" 0.0 0 2 0.78)
  (dl-text "SCHEDULE_TEXT" 94.0 293.0 1.55 "FACE/EARTH FACE/"     0.0 0 2 0.78)
  (dl-text "SCHEDULE_TEXT" 94.0 289.2 1.55 "OTHERWISE MENTIONED"  0.0 0 2 0.78)
  (dl-ltype-line "REBAR_HIDDEN" "DASHED" 152.0 293.0 192.0 293.0)

  (dl-text "SCHEDULE_TEXT" 94.0  281.8 1.70 "B/F"       0.0 0 2 0.82)
  (dl-text "SCHEDULE_TEXT" 152.0 281.8 1.70 "BOTH FACE" 0.0 0 2 0.82)
)

(defun dl-draw-return-wall-rf-sec-gg ()
  ;; SECTION G-G (Scale 1:50): Junction between Return Wall & Footing (EARTH FACE vs OTHER FACE)
  (setq x-cut 346.0
        x-out 438.0
        x-top (- x-out (/ 450.0 50.0))
        x-bas (- x-out (/ 850.0 50.0))
        yfb   392.0
        yft   416.0
        ytop  568.0)

  (dl-poly "CONCRETE"
    (list
      (list x-cut yfb)
      (list x-out yfb)
      (list x-out ytop)
      (list x-top ytop)
      (list x-bas yft)
      (list x-cut yft)
    )
    nil
  )
  (dl-break-v "CONCRETE_HIDDEN" x-cut (- yfb 2.0) (+ yft 2.0))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" x-cut (- yft 1.5) (- x-out 1.2) (- yft 1.5))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" x-cut (+ yfb 1.5) (- x-out 1.2) (+ yfb 1.5))

  ;; EARTH FACE (left) & OTHER FACE (right) hatched banners
  (dl-face-banner 368.0 512.0 "EARTH FACE")
  (dl-face-banner 456.0 512.0 "OTHER FACE")

  ;; r3 & r3a battered earth-face main vertical bars + r2/r2a vertical other-face bars + r1 4 top dots
  (dl-poly "REBAR_MAIN"
    (list
      (list (- x-bas 9.0) (+ yfb 2.2))
      (list (- x-out 2.5) (+ yfb 2.2))
      (list (+ x-bas 1.5) yft)
      (list (+ x-top 1.5) (- ytop 1.4))
      (list (- x-out 1.2) (- ytop 1.4))
    )
    nil
  )
  (dl-poly "REBAR_MAIN"
    (list
      (list (- x-out 10.0) (+ yfb 1.5))
      (list (- x-out 1.2)  (+ yfb 1.5))
      (list (- x-out 1.2)  (- ytop 1.4))
    )
    nil
  )

  ;; Top r1 4 dots + horizontal r5 (earth) & r4 (other) dots + hooked r11 cross-link
  (dl-dot (+ x-top 2.2) (- ytop 2.2) 0.48)
  (dl-dot (- x-out 2.0) (- ytop 2.2) 0.48)
  (dl-dot (+ x-top 2.4) (- ytop 8.0) 0.48)
  (dl-dot (- x-out 2.0) (- ytop 8.0) 0.48)

  (setq yg 424.0 idx 0)
  (while (< yg 554.0)
    (setq tf (/ (- yg yft) (- ytop yft))
          xe (+ x-bas 2.1 (* tf (- x-top x-bas))))
    (dl-dot xe yg 0.38)
    (dl-dot (- x-out 1.8) yg 0.38)
    (if (= idx 4)
      (dl-poly "REBAR_STIRRUP"
        (list (list (+ xe 1.2) (- yg 1.0)) (list (- xe 0.4) yg) (list (- x-out 1.4) yg) (list (- x-out 2.8) (- yg 1.0)))
        nil)
    )
    (setq yg (+ yg 11.0) idx (1+ idx))
  )

  ;; Bar-Mark Callouts (100% parity: "r2" on right lower OTHER FACE instead of orphan "s1", and zero leader crossing between r3 & r5!)
  (dl-orth-bm 424.0 (+ ytop 8.0) 2.7 "r1"  433.0 (+ ytop 8.0) 433.0 (- ytop 2.2))
  (dl-orth-bm 382.0 546.0 2.9 "r3a" 392.0 546.0 (+ x-top 1.8) 546.0)
  (dl-orth-bm 468.0 546.0 2.9 "r2a" 452.0 546.0 (- x-out 1.2) 546.0)
  (dl-orth-bm 468.0 498.0 2.7 "r2"  452.0 498.0 (- x-out 1.2) 498.0)
  (dl-orth-bm 382.0 492.0 2.7 "r3"  394.0 492.0 426.3 492.0)
  (dl-orth-bm 406.0 479.0 2.7 "r5"  416.0 479.0 426.5 479.0)
  (dl-orth-bm 456.0 484.0 2.7 "r4"  446.0 484.0 (- x-out 1.8) 479.0)
  (dl-orth-bm 414.0 468.0 2.7 "r11" 422.0 468.0 431.0 468.0)
  (dl-leader-bm 388.0 378.0 2.7 "r5" 398.0 (+ yfb 2.2))
  (dl-leader-bm 442.0 378.0 2.7 "r4" 432.0 (+ yfb 1.5))

  (dl-text "TEXT_LABELS" 346.0 426.0 1.85 "FOOTING. REINF." 0.0 0 0 0.82)
  (dl-line "TEXT_LABELS" 382.0 426.0 382.0 414.5)

  (dl-title-bubble 416.0 364.0 2.95 "SECTION G-G" "(SCALE-1:50)")
  (dl-text "TEXT_LABELS" 396.0 355.5 1.80 "(JUNCTION BETWEEN RETURN" 0.0 0 0 0.80)
  (dl-text "TEXT_LABELS" 396.0 352.5 1.80 "WALL AND FOOTING)"        0.0 0 0 0.80)
)

(defun dl-draw-return-wall-rf-sec-ff ()
  ;; SECTION F-F (Scale 1:50): Junction between Return Wall & Dirt Wall (Bottom-Left)
  (setq x-dw1 46.0
        x-dw2 52.0
        x-end 156.0
        y-rw1 98.0
        y-rw2 108.0
        y-top 246.0
        ch    (/ 500.0 50.0))

  ;; L-shaped concrete outline (Dirt Wall vertical + Return Wall horizontal + 500x500 inner haunch)
  (dl-poly "CONCRETE"
    (list
      (list x-dw1 y-top)
      (list x-dw1 y-rw1)
      (list x-end y-rw1)
      (list x-end y-rw2)
      (list (+ x-dw2 ch) y-rw2)
      (list x-dw2 (+ y-rw2 ch))
      (list x-dw2 y-top)
    )
    T
  )
  (dl-break-h "CONCRETE_HIDDEN" (- x-dw1 2.0) (+ x-dw2 2.0) 186.0)
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (+ x-dw1 1.2) 110.0 (+ x-dw1 1.2) (- y-top 1.5))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (- x-dw2 1.2) 120.0 (- x-dw2 1.2) (- y-top 1.5))

  (dl-face-banner 32.0 176.0 "OTHER FACE")
  (dl-face-banner 70.0 176.0 "EARTH FACE")

  ;; Return wall horizontal bars r5 (earth), r4 (other), r6 end U-bar, r10 haunch hairpins, r9 corner dots, hooked r11 link
  (dl-poly "REBAR_MAIN" (list (list (+ x-dw1 1.5) (+ y-rw2 8.0)) (list (+ x-dw1 1.5) (- y-rw2 1.2)) (list (- x-end 1.2) (- y-rw2 1.2)) (list (- x-end 1.2) (+ y-rw1 1.2)) (list (+ x-dw1 1.5) (+ y-rw1 1.2)) (list (+ x-dw1 1.5) (+ y-rw1 9.0))) nil)
  ;; Diagonal hairpin r10 across 500x500 haunch
  (dl-poly "REBAR_STIRRUP" (list (list (+ x-dw1 2.0) (+ y-rw2 ch 5.0)) (list (+ x-dw1 2.0) (+ y-rw2 ch)) (list (+ x-dw2 ch 3.0) (+ y-rw1 1.5))) nil)
  (dl-dot (+ x-dw2 2.2) (+ y-rw2 6.0) 0.46)
  (dl-dot (+ x-dw2 5.2) (+ y-rw2 3.0) 0.46)

  ;; Vertical bar dots r3a (earth) & r2a (other) + hooked r11 cross-link + end dots
  (foreach xd '(78.0 98.0 118.0 138.0)
    (dl-dot xd (- y-rw2 1.8) 0.40)
    (dl-dot xd (+ y-rw1 1.8) 0.40)
  )
  (dl-poly "REBAR_STIRRUP"
    (list (list 119.0 (- y-rw2 2.8)) (list 118.0 (- y-rw2 1.4)) (list 118.0 (+ y-rw1 1.4)) (list 119.0 (+ y-rw1 2.8)))
    nil)
  (foreach yd '(100.2 103.0 105.8)
    (dl-dot (- x-end 2.0) yd 0.42)
  )

  ;; 500mm haunch vertical dim + Callouts (100% parity: free-end U-bar is "r6", ZERO orphan "r1a"!)
  (dl-dim-v "GFC_DIM_50" y-rw2 (+ y-rw2 ch) x-dw1 x-dw2 (- x-dw1 8.5) "")
  (dl-orth-bm 32.0  134.0 2.9 "r10" 41.0  134.0 (+ x-dw1 2.0) 121.0)
  (dl-orth-bm 32.0  100.0 2.9 "r2a" 41.0  100.0 78.0 (+ y-rw1 1.8))
  (dl-orth-bm 74.0  129.0 2.9 "r3a" 66.0  129.0 78.0 (- y-rw2 1.8))
  (dl-orth-bm 74.0  120.5 2.9 "r10" 64.0  120.5 58.0 112.0)
  (dl-orth-bm 74.0  112.0 2.7 "r9"  64.0  112.0 (+ x-dw2 5.2) (+ y-rw2 3.0))
  (dl-bm 104.0 136.0 2.7 "r5")
  (dl-line "BAR_LABELS" 104.0 133.3 104.0 (- y-rw2 1.2))
  (dl-orth-bm 98.0  116.0 2.7 "r11" 110.0 116.0 118.0 104.0)
  (dl-orth-bm 124.0 116.0 2.9 "r3a" 134.0 116.0 138.0 (- y-rw2 1.8))
  (dl-leader-bm 170.0 103.0 2.7 "r6" (- x-end 1.2) 103.0)

  (dl-orth-bm 76.0  86.0 2.9 "r10" 66.0  86.0 62.0  (+ y-rw1 1.5))
  (dl-orth-bm 98.0  86.0 2.7 "r4"  98.0  92.0 98.0  (+ y-rw1 1.2))
  (dl-orth-bm 122.0 86.0 2.9 "r2a" 134.0 86.0 138.0 (+ y-rw1 1.8))

  (dl-text "TEXT_LABELS" 64.0 212.0 1.85 "DIRT WALL" 0.0 0 0 0.80)
  (dl-text "TEXT_LABELS" 64.0 209.0 1.85 "REINF."    0.0 0 0 0.80)
  (dl-line "TEXT_LABELS" 46.0 211.0 62.0 211.0)

  (dl-title-bubble 112.0 73.5 2.85 "SECTION F-F" "(SCALE-1:50)")
  (dl-text "TEXT_LABELS" 88.0 65.5 1.75 "(JUNCTION BETWEEN RETURN" 0.0 0 0 0.80)
  (dl-text "TEXT_LABELS" 88.0 62.5 1.75 "WALL AND DIRT WALL)"      0.0 0 0 0.80)
)

(defun dl-draw-return-wall-rf-sec-ee ()
  ;; SECTION E-E (Scale 1:50): Junction between Return Wall & 1000mm Abutment Shaft
  (setq x-s1  214.0
        x-s2  234.0
        x-end 344.0
        y-rw1 98.0
        y-rw2 112.0
        y-top 246.0
        ch    (/ 500.0 50.0))

  (dl-poly "CONCRETE"
    (list
      (list x-s1  y-top)
      (list x-s1  y-rw1)
      (list x-end y-rw1)
      (list x-end y-rw2)
      (list (+ x-s2 ch) y-rw2)
      (list x-s2 (+ y-rw2 ch))
      (list x-s2 y-top)
    )
    T
  )
  (dl-break-h "CONCRETE_HIDDEN" (- x-s1 2.0) (+ x-s2 2.0) 174.0)
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (+ x-s1 1.5) 110.0 (+ x-s1 1.5) (- y-top 1.5))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (- x-s2 1.5) 124.0 (- x-s2 1.5) (- y-top 1.5))

  (dl-face-banner 198.0 194.0 "OTHER FACE")
  (dl-face-banner 256.0 194.0 "EARTH FACE")

  ;; Return wall horizontal bars r5 (earth), r4 (other), r8 diagonal hairpins, r7 2 corner dots, hooked r11 link, r6 end U-bar
  (dl-poly "REBAR_MAIN" (list (list (+ x-s1 1.8) (+ y-rw2 10.0)) (list (+ x-s1 1.8) (- y-rw2 1.4)) (list (- x-end 1.4) (- y-rw2 1.4)) (list (- x-end 1.4) (+ y-rw1 1.4)) (list (+ x-s1 1.8) (+ y-rw1 1.4)) (list (+ x-s1 1.8) (+ y-rw1 10.0))) nil)
  (dl-poly "REBAR_STIRRUP" (list (list (- x-s2 1.8) (+ y-rw2 ch 6.0)) (list (- x-s2 1.8) (+ y-rw2 ch)) (list (+ x-s2 ch 4.0) (+ y-rw1 1.6))) nil)
  (dl-dot (+ x-s2 2.4) (+ y-rw2 6.2) 0.46)
  (dl-dot (+ x-s2 5.4) (+ y-rw2 3.2) 0.46)

  (foreach xd '(264.0 286.0 308.0 328.0)
    (dl-dot xd (- y-rw2 2.0) 0.40)
    (dl-dot xd (+ y-rw1 2.0) 0.40)
  )
  (dl-poly "REBAR_STIRRUP"
    (list (list 299.0 (- y-rw2 3.0)) (list 298.0 (- y-rw2 1.5)) (list 298.0 (+ y-rw1 1.5)) (list 299.0 (+ y-rw1 3.0)))
    nil)
  (foreach yd '(101.0 105.0 109.0)
    (dl-dot (- x-end 2.2) yd 0.42)
  )

  ;; 500mm haunch vertical dim placed cleanly OUTSIDE shaft at x-s1-5.5 + Callouts
  (dl-dim-v "GFC_DIM_50" y-rw2 (+ y-rw2 ch) x-s1 x-s2 (- x-s1 5.5) "")
  (dl-orth-bm 198.0 134.0 2.7 "r8" 206.0 134.0 (- x-s2 1.8) 124.0)
  (dl-orth-bm 198.0 104.0 2.7 "r2" 206.0 104.0 264.0 (+ y-rw1 2.0))
  (dl-orth-bm 248.0 139.0 2.7 "r8" 240.0 139.0 236.0 120.0)
  (dl-orth-bm 250.0 130.0 2.7 "r3" 242.0 130.0 264.0 (- y-rw2 2.0))
  (dl-orth-bm 250.0 121.0 2.7 "r7" 242.0 121.0 (+ x-s2 5.4) (+ y-rw2 3.2))

  (dl-bm 294.0 136.0 2.7 "r5")
  (dl-line "BAR_LABELS" 294.0 133.3 294.0 (- y-rw2 1.4))
  (dl-orth-bm 286.0 120.0 2.7 "r11" 298.0 120.0 298.0 106.0)
  (dl-orth-bm 316.0 120.0 2.7 "r3"  328.0 120.0 328.0 (- y-rw2 2.0))
  (dl-leader-bm 356.0 105.0 2.7 "r6" (- x-end 1.4) 105.0)

  (dl-orth-bm 262.0 86.0 2.7 "r8" 252.0 86.0 246.0 (+ y-rw1 1.6))
  (dl-orth-bm 294.0 80.0 2.7 "r4" 294.0 92.0 294.0 (+ y-rw1 1.4))
  (dl-orth-bm 314.0 86.0 2.7 "r2" 328.0 86.0 328.0 (+ y-rw1 2.0))
  (dl-text "TEXT_LABELS" 332.0 84.5 1.80 "100" 0.0 0 0 0.82)

  (dl-text "TEXT_LABELS" 244.0 232.0 1.85 "ABUTMENT"     0.0 0 0 0.80)
  (dl-text "TEXT_LABELS" 244.0 229.0 1.85 "SHAFT REINF." 0.0 0 0 0.80)
  (dl-line "TEXT_LABELS" 214.0 231.0 242.0 231.0)

  (dl-title-bubble 294.0 70.5 2.85 "SECTION E-E" "(SCALE-1:50)")
  (dl-text "TEXT_LABELS" 274.0 62.5 1.75 "(JUNCTION BETWEEN RETURN" 0.0 0 0 0.80)
  (dl-text "TEXT_LABELS" 274.0 59.5 1.75 "WALL AND ABUTMENT SHAFT)" 0.0 0 0 0.80)
)

;; ============================================================================
;; 3. LONGITUDINAL & TRANSVERSE SEISMIC STOPPERS (1:25) + MESHES m1/m2
;; ============================================================================

(defun dl-draw-stopper-longitudinal-rf ()
  ;; 1. SECTION AT I-I (Scale 1:25: 300 top clearance, 600 cap anchorage — clean 600 dim clear of rebar!)
  (setq x-cb  402.0
        x-s1  418.0
        x-dw1 440.0
        x-dw2 452.0
        y-bot 236.0
        y-ct  262.0
        y-st  296.0
        y-dt  308.0)

  (dl-poly "CONCRETE"
    (list
      (list x-cb  y-bot)
      (list x-dw2 y-bot)
      (list x-dw2 (+ y-dt 8.0))
      (list x-dw1 (+ y-dt 8.0))
      (list x-dw1 y-st)
      (list x-s1  y-st)
      (list x-s1  y-ct)
      (list x-cb  y-ct)
    )
    nil
  )
  (dl-break-v "CONCRETE_HIDDEN" x-cb (- y-bot 1.5) (+ y-ct 1.5))

  ;; Ls1 cranked vertical bars + Ls2 end U-bar + Ls3/Ls4 horizontal stirrups with intersection dots
  (dl-poly "REBAR_MAIN" (list (list (+ x-s1 1.6) (+ y-bot 2.0)) (list (+ x-s1 1.6) (- y-st 1.6)) (list (- x-dw1 1.2) (- y-st 1.6)) (list (- x-dw1 1.2) (+ y-bot 2.0))) nil)
  (dl-line "REBAR_WEB_SKIN" 427.5 (+ y-bot 2.0) 427.5 (- y-st 1.6))
  (foreach yh '(266.0 273.5 281.0 288.5)
    (dl-line "REBAR_STIRRUP" (+ x-s1 1.6) yh (- x-dw1 1.2) yh)
    (dl-dot (+ x-s1 2.2) yh 0.38)
    (dl-dot (- x-dw1 1.8) yh 0.38)
  )
  (dl-dim-v "GFC_DIM_25" y-st y-dt x-dw1 x-dw2 (+ x-dw2 5.5) "")
  (dl-dim-v "GFC_DIM_25" (+ y-bot 2.0) y-ct (- x-dw1 1.2) (- x-dw1 1.2) (- x-dw1 5.6) "600")

  ;; Callouts Ls1..Ls4
  (dl-bm 406.0 286.0 2.6 "Ls3")
  (dl-text "BAR_LABELS" 406.0 282.0 1.8 "+" 0.0 1 2 0.85)
  (dl-bm 406.0 278.0 2.6 "Ls4")
  (dl-line "BAR_LABELS" 408.6 281.0 424.0 281.0)
  (dl-orth-bm 406.0 268.0 2.6 "Ls1" 413.0 268.0 (+ x-s1 1.6) 268.0)
  (dl-orth-bm 406.0 250.0 2.6 "Ls2" 414.0 250.0 427.5 250.0)

  (dl-text "TEXT_LABELS" 384.0 264.0 1.80 "ABUT. CAP" 0.0 0 0 0.80)
  (dl-text "TEXT_LABELS" 384.0 261.2 1.80 "TOP LEVEL" 0.0 0 0 0.80)
  (dl-text "TEXT_LABELS" 416.0 318.0 1.80 "DIRT WALL"        0.0 0 0 0.80)
  (dl-text "TEXT_LABELS" 416.0 315.2 1.80 "REINF. SEPARATE." 0.0 0 0 0.80)

  (dl-text "VIEW_TITLES" 432.0 225.0 2.65 "SECTION AT I-I" 0.0 1 0 0.86)
  (dl-line "VIEW_TITLES" 412.0 224.1 452.0 224.1)
  (dl-text "VIEW_TITLES" 432.0 220.5 1.95 "(SCALE 1:25)" 0.0 1 0 0.84)

  ;; 2. PLAN SHOWING TYPICAL REINF. DETAILS OF LONGITUDINAL SEISMIC STOPPER (1:25)
  (setq px1 416.0 px2 440.0 px3 452.0 py1 104.0 py2 182.0)
  (dl-rect "CONCRETE" 402.0 (- py1 10.0) px3 (+ py2 10.0))
  (dl-line "CONCRETE" px2 (- py1 10.0) px2 (+ py2 10.0))
  (dl-rect "CONCRETE" px1 py1 px2 py2)
  (dl-rect "REBAR_STIRRUP" (+ px1 1.6) (+ py1 1.6) (- px2 1.6) (- py2 1.6))
  (dl-rect "REBAR_STIRRUP" (+ px1 3.2) (+ py1 18.0) (- px2 3.2) (- py2 18.0))

  (foreach yd '(108.0 120.0 132.0 144.0 156.0 168.0 178.0)
    (dl-dot (+ px1 2.2) yd 0.42)
    (dl-dot (- px2 2.2) yd 0.42)
  )
  (dl-dot 428.0 (+ py1 2.2) 0.42)
  (dl-dot 428.0 (- py2 2.2) 0.42)

  ;; Traffic direction + Section I-I flags + Callouts
  (dl-text "VIEW_TITLES" 430.0 198.0 2.35 "TRAFFIC DIRECTION" 0.0 1 2 0.86)
  (dl-arrow "VIEW_TITLES" 404.0 198.0 396.0 198.0 3.0 1.5)
  (dl-arrow "VIEW_TITLES" 456.0 198.0 464.0 198.0 3.0 1.5)
  (dl-sec-flag-circle 392.0 136.0 3.4 "I" 90.0)
  (dl-sec-flag-circle 462.0 136.0 3.4 "I" 90.0)

  (dl-orth-bm 422.0 189.0 2.6 "Ls2" 428.0 189.0 428.0 (- py2 2.2))
  (dl-orth-bm 398.0 148.0 2.6 "Ls1" 408.0 148.0 (+ px1 2.2) 148.0)
  (dl-orth-bm 406.0 160.0 2.6 "Ls4" 412.0 160.0 (+ px1 3.2) 160.0)
  (dl-orth-bm 406.0 122.0 2.6 "Ls3" 412.0 122.0 (+ px1 1.6) 122.0)
  (dl-orth-bm 422.0  96.0 2.6 "Ls2" 428.0  96.0 428.0 (+ py1 2.2))

  (dl-text "TEXT_LABELS" (+ px3 3.0) 178.0 1.75 "DIRT WALL"        0.0 0 0 0.80)
  (dl-text "TEXT_LABELS" (+ px3 3.0) 175.2 1.75 "REINF. SEPARATE." 0.0 0 0 0.80)

  (dl-text "VIEW_TITLES" 432.0 81.5 2.45 "PLAN SHOWING TYPICAL REINF. DETAILS OF" 0.0 1 0 0.84)
  (dl-text "VIEW_TITLES" 432.0 77.0 2.45 "LONGITUDINAL SEISMIC STOPPER"           0.0 1 0 0.84)
  (dl-line "VIEW_TITLES" 388.0 76.1 476.0 76.1)
  (dl-text "VIEW_TITLES" 432.0 72.5 1.95 "(SCALE 1:25)" 0.0 1 0 0.84)
)

(defun dl-draw-stopper-schedules ()
  ;; Transverse, Longitudinal & Bursting Mesh Schedules (Top-Mid-Right: x = 516..660, y = 358..578)
  (setq x0 516.0 x1 660.0)
  ;; Table A: TRANSVERSE SEISMIC STOPPER (y = 492..578)
  (dl-rect "SCHEDULE_GRID" x0 492.0 x1 578.0)
  (dl-line "SCHEDULE_GRID" x0 571.0 x1 571.0)
  (dl-line "SCHEDULE_GRID" x0 564.0 x1 564.0)
  (dl-line "SCHEDULE_GRID" x0 554.0 x1 554.0)
  (dl-text "VIEW_TITLES" 588.0 574.5 2.10 "SCHEDULE OF REINFORCEMENT"  0.0 1 2 0.84)
  (dl-text "VIEW_TITLES" 588.0 567.5 2.05 "TRANSVERSE SEISMIC STOPPER" 0.0 1 2 0.84)

  (dl-line "SCHEDULE_GRID" 533.0 492.0 533.0 564.0)
  (dl-line "SCHEDULE_GRID" 548.0 539.5 548.0 564.0)
  (dl-line "SCHEDULE_GRID" 548.0 492.0 548.0 504.5)
  (dl-line "SCHEDULE_GRID" 622.0 492.0 622.0 564.0)

  (dl-text "SCHEDULE_TEXT" 524.5 560.8 1.65 "BAR"  0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 524.5 556.8 1.65 "MKD." 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 540.5 560.8 1.65 "BAR"  0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 540.5 556.8 1.65 "DIA." 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 585.0 559.0 1.75 "SPACING/NOS." 0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 641.0 559.0 1.75 "SHAPE"        0.0 1 2 0.82)

  ;; Ts1..Ts4 rows
  (dl-line "SCHEDULE_GRID" x0 539.5 x1 539.5)
  (dl-text "SCHEDULE_TEXT" 524.5 546.8 1.80 "Ts1" 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 540.5 546.8 1.80 "20"  0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 585.0 546.8 1.80 "5 NOS." 0.0 1 2 0.84)
  (dl-poly "SCHEDULE_SHAPES" '((636.0 542.0) (636.0 551.8) (644.0 551.8) (644.0 542.0) (648.0 542.0)) nil)

  (dl-line "SCHEDULE_GRID" x0 522.0 x1 522.0)
  (dl-text "SCHEDULE_TEXT" 524.5 530.8 1.80 "Ts2" 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 535.5 533.2 1.60 "2 LEGGED 10%%c STIRRUPS @150" 0.0 0 2 0.78)
  (dl-text "SCHEDULE_TEXT" 535.5 528.2 1.60 "C/C VERTICALLY"               0.0 0 2 0.78)
  (dl-rect "SCHEDULE_SHAPES" 635.0 525.0 647.0 536.5)
  (dl-line "SCHEDULE_SHAPES" 647.0 536.5 644.8 534.2)

  (dl-line "SCHEDULE_GRID" x0 504.5 x1 504.5)
  (dl-text "SCHEDULE_TEXT" 524.5 513.2 1.80 "Ts3" 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 535.5 515.6 1.60 "4 LEGGED 10%%c STIRRUPS @150" 0.0 0 2 0.78)
  (dl-text "SCHEDULE_TEXT" 535.5 510.6 1.60 "C/C VERTICALLY"               0.0 0 2 0.78)
  (dl-rect "SCHEDULE_SHAPES" 637.0 507.0 645.0 519.5)
  (dl-rect "SCHEDULE_SHAPES" 633.0 510.5 649.0 516.0)

  (dl-text "SCHEDULE_TEXT" 524.5 498.2 1.80 "Ts4" 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 540.5 498.2 1.80 "16"  0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 585.0 498.2 1.80 "3 NOS." 0.0 1 2 0.84)
  (dl-poly "SCHEDULE_SHAPES" '((634.0 495.0) (634.0 501.5) (648.0 501.5) (648.0 495.0)) nil)

  ;; Table B: LONGITUDINAL SEISMIC STOPPER-LS:- (y = 404..489) — with full 4-column header!
  (dl-rect "SCHEDULE_GRID" x0 404.0 x1 489.0)
  (dl-line "SCHEDULE_GRID" x0 482.5 x1 482.5)
  (dl-line "SCHEDULE_GRID" x0 475.5 x1 475.5)
  (dl-line "SCHEDULE_GRID" x0 466.0 x1 466.0)
  (dl-text "VIEW_TITLES" 588.0 485.8 2.05 "SCHEDULE OF REINFORCEMENT"        0.0 1 2 0.84)
  (dl-text "VIEW_TITLES" 588.0 479.0 1.95 "LONGITUDINAL SEISMIC STOPPER-LS:-" 0.0 1 2 0.80)

  (dl-line "SCHEDULE_GRID" 533.0 404.0 533.0 475.5)
  (dl-line "SCHEDULE_GRID" 548.0 404.0 548.0 475.5)
  (dl-line "SCHEDULE_GRID" 614.0 404.0 614.0 475.5)

  (dl-text "SCHEDULE_TEXT" 524.5 472.5 1.55 "BAR"  0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 524.5 468.8 1.55 "MKD." 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 540.5 472.5 1.55 "BAR"  0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 540.5 468.8 1.55 "DIA." 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 581.0 470.8 1.65 "SPACING/NOS." 0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 637.0 470.8 1.65 "SHAPE"        0.0 1 2 0.82)

  (dl-line "SCHEDULE_GRID" x0 450.5 x1 450.5)
  (dl-text "SCHEDULE_TEXT" 524.5 458.2 1.80 "Ls1" 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 540.5 458.2 1.80 "20"  0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 581.0 458.2 1.80 "9 NOS." 0.0 1 2 0.82)
  (dl-poly "SCHEDULE_SHAPES" '((624.0 463.5) (635.0 463.5) (635.0 453.0) (646.0 453.0)) nil)
  (dl-text "SCHEDULE_TEXT" 628.5 460.8 1.45 "300" 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 641.5 455.8 1.45 "300" 0.0 1 2 0.80)

  (dl-line "SCHEDULE_GRID" x0 436.0 x1 436.0)
  (dl-text "SCHEDULE_TEXT" 524.5 443.2 1.80 "Ls2" 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 540.5 443.2 1.80 "16"  0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 581.0 443.2 1.80 "2 NOS." 0.0 1 2 0.82)
  (dl-poly "SCHEDULE_SHAPES" '((626.0 439.0) (626.0 447.5) (646.0 447.5) (646.0 439.0)) nil)

  (dl-line "SCHEDULE_GRID" x0 420.0 x1 420.0)
  (dl-text "SCHEDULE_TEXT" 524.5 428.0 1.80 "Ls3" 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 540.5 428.0 1.80 "10"  0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 581.0 430.5 1.55 "2 LEGGED STIRRUPS" 0.0 1 2 0.78)
  (dl-text "SCHEDULE_TEXT" 581.0 425.5 1.55 "@ 150 C/C"         0.0 1 2 0.78)
  (dl-rect "SCHEDULE_SHAPES" 628.0 423.0 644.0 433.0)

  (dl-text "SCHEDULE_TEXT" 524.5 412.0 1.80 "Ls4" 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 540.5 412.0 1.80 "10"  0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 581.0 414.5 1.55 "4 LEGGED STIRRUPS" 0.0 1 2 0.78)
  (dl-text "SCHEDULE_TEXT" 581.0 409.5 1.55 "@ 150 C/C"         0.0 1 2 0.78)
  (dl-rect "SCHEDULE_SHAPES" 628.0 413.0 644.0 417.5)
  (dl-rect "SCHEDULE_SHAPES" 628.0 406.5 644.0 411.0)

  ;; Table C: BURSTING MESH SCHEDULE (m1, m2 — 100% 1:1 parity!) (y = 364..401)
  (dl-rect "SCHEDULE_GRID" x0 364.0 x1 401.0)
  (dl-line "SCHEDULE_GRID" x0 394.5 x1 394.5)
  (dl-line "SCHEDULE_GRID" x0 382.0 x1 382.0)
  (dl-text "VIEW_TITLES" 588.0 397.8 1.85 "BURSTING MESH SCHEDULE (m1 & m2):-" 0.0 1 2 0.82)
  (dl-line "SCHEDULE_GRID" 533.0 364.0 533.0 394.5)
  (dl-line "SCHEDULE_GRID" 548.0 364.0 548.0 394.5)
  (dl-line "SCHEDULE_GRID" 614.0 364.0 614.0 394.5)

  (dl-text "SCHEDULE_TEXT" 524.5 388.2 1.75 "m1" 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 540.5 388.2 1.75 "8"  0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 581.0 390.2 1.50 "75 C/C (550x550)" 0.0 1 2 0.78)
  (dl-text "SCHEDULE_TEXT" 581.0 386.0 1.45 "2 LAYERS @ PEDESTAL" 0.0 1 2 0.76)
  (dl-rect "SCHEDULE_SHAPES" 630.0 384.0 642.0 392.5)
  (foreach dm1 '(3.0 6.0 9.0)
    (dl-line "SCHEDULE_SHAPES" (+ 630.0 dm1) 384.0 (+ 630.0 dm1) 392.5)
    (dl-line "SCHEDULE_SHAPES" 630.0 (+ 384.0 (* 0.7 dm1)) 642.0 (+ 384.0 (* 0.7 dm1)))
  )

  (dl-text "SCHEDULE_TEXT" 524.5 373.0 1.75 "m2" 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 540.5 373.0 1.75 "8"  0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 581.0 375.2 1.50 "75 C/C (450x450)" 0.0 1 2 0.78)
  (dl-text "SCHEDULE_TEXT" 581.0 370.8 1.45 "2 LAYERS @ JACK LOC." 0.0 1 2 0.76)
  (dl-rect "SCHEDULE_SHAPES" 630.5 368.8 641.5 377.2)
  (foreach dm2 '(2.75 5.5 8.25)
    (dl-line "SCHEDULE_SHAPES" (+ 630.5 dm2) 368.8 (+ 630.5 dm2) 377.2)
    (dl-line "SCHEDULE_SHAPES" 630.5 (+ 368.8 (* 0.75 dm2)) 641.5 (+ 368.8 (* 0.75 dm2)))
  )
)

(defun dl-draw-bursting-meshes-m1-m2 ()
  ;; 1. 8 Dia MESH 'm1' (Scale 1:20 -> 550/20 = 27.5mm, 37.5 + 6x75 + 37.5) with perimeter U-loop arcs & circular mark (m1)
  (setq mx0 530.0 mx1 557.5 my0 304.0 my1 331.5)
  (dl-rect "REBAR_MESH" mx0 my0 mx1 my1)
  (foreach step '(1.875 5.625 9.375 13.125 16.875 20.625 24.375)
    (dl-line "REBAR_MESH" (+ mx0 step) my0 (+ mx0 step) my1)
    (dl-line "REBAR_MESH" mx0 (+ my0 step) mx1 (+ my0 step))
  )
  ;; Continuous U-loop hairpin arcs along perimeter matching Consultant sample
  (foreach lp '(3.75 11.25 18.75)
    (dl-arc "REBAR_MESH" (+ mx0 lp) (- my1 0.2) 1.875 0.0 180.0)
    (dl-arc "REBAR_MESH" (+ mx0 lp 3.75) (+ my0 0.2) 1.875 180.0 360.0)
    (dl-arc "REBAR_MESH" (+ mx0 0.2) (+ my0 lp) 1.875 90.0 270.0)
    (dl-arc "REBAR_MESH" (- mx1 0.2) (+ my0 lp 3.75) 1.875 270.0 90.0)
  )

  (dl-dim-h "GFC_DIM_20" mx0 mx1 my1 my1 (+ my1 13.5) "")
  (dl-dim-h "GFC_DIM_20" (+ mx0 9.375) (+ mx0 13.125) my1 my1 (+ my1 6.5) "")
  (dl-text "TEXT_LABELS" (+ mx0 11.25) (+ my1 3.8) 1.50 "(TYP.)" 0.0 1 0 0.80)
  (dl-text "DIMENSIONS" (+ mx0 0.9) (+ my1 7.0) 1.50 "37.5" 0.0 1 0 0.80)
  (dl-text "DIMENSIONS" (- mx1 0.9) (+ my1 7.0) 1.50 "37.5" 0.0 1 0 0.80)

  (dl-dim-v "GFC_DIM_20" my0 my1 mx0 mx0 (- mx0 12.5) "")
  (dl-dim-v "GFC_DIM_20" (+ my0 9.375) (+ my0 13.125) mx0 mx0 (- mx0 5.5) "")
  (dl-text "DIMENSIONS" (- mx0 6.2) (+ my0 1.2) 1.50 "37.5" 90.0 1 0 0.80)
  (dl-text "DIMENSIONS" (- mx0 6.2) (- my1 1.2) 1.50 "37.5" 90.0 1 0 0.80)

  ;; Explicit circular bar-mark callout (m1)
  (dl-leader-bm 568.0 326.0 2.5 "m1" mx1 322.0)

  (dl-title-bubble 545.0 293.5 2.45 "8 %%c MESH 'm1'" "(SCALE-1:20)")
  (dl-text "TEXT_LABELS" 523.0 285.5 1.60 "(AT EACH BEARING PEDESTAL" 0.0 0 0 0.80)
  (dl-text "TEXT_LABELS" 523.0 282.8 1.60 "LOCATIONS IN TWO LAYERS)"  0.0 0 0 0.80)

  ;; 2. 8 Dia MESH 'm2' (Scale 1:15 -> 450/15 = 30.0mm = 6 x 75mm bays) — Clean tick dims & U-loop arcs + circular mark (m2)
  (setq jx0 612.0 jx1 642.0 jy0 306.0 jy1 336.0)
  (dl-rect "REBAR_MESH" jx0 jy0 jx1 jy1)
  (foreach step '(5.0 10.0 15.0 20.0 25.0)
    (dl-line "REBAR_MESH" (+ jx0 step) jy0 (+ jx0 step) jy1)
    (dl-line "REBAR_MESH" jx0 (+ jy0 step) jx1 (+ jy0 step))
  )
  (foreach lp2 '(2.5 12.5 22.5)
    (dl-arc "REBAR_MESH" (+ jx0 lp2) (- jy1 0.2) 2.5 0.0 180.0)
    (dl-arc "REBAR_MESH" (+ jx0 lp2 5.0) (+ jy0 0.2) 2.5 180.0 360.0)
    (dl-arc "REBAR_MESH" (+ jx0 0.2) (+ jy0 lp2) 2.5 90.0 270.0)
    (dl-arc "REBAR_MESH" (- jx1 0.2) (+ jy0 lp2 5.0) 2.5 270.0 90.0)
  )

  ;; Overall 450 dims + clean non-colliding 6x75 bay tick chains
  (dl-dim-h "GFC_DIM_15" jx0 jx1 jy1 jy1 (+ jy1 12.5) "")
  (dl-line "DIMENSIONS" jx0 (+ jy1 5.8) jx1 (+ jy1 5.8))
  (foreach b '(0 1 2 3 4 5 6)
    (setq xb (+ jx0 (* b 5.0)))
    (dl-line "DIMENSIONS" xb (+ jy1 0.6) xb (+ jy1 6.8))
    (dl-line "DIMENSIONS" (- xb 0.6) (+ jy1 5.2) (+ xb 0.6) (+ jy1 6.4))
  )
  (foreach b '(0 1 2 3 4 5)
    (dl-text "DIMENSIONS" (+ jx0 2.5 (* b 5.0)) (+ jy1 6.4) 1.55 "75" 0.0 1 0 0.80)
  )

  (dl-dim-v "GFC_DIM_15" jy0 jy1 jx0 jx0 (- jx0 11.5) "")
  (dl-line "DIMENSIONS" (- jx0 5.2) jy0 (- jx0 5.2) jy1)
  (foreach b '(0 1 2 3 4 5 6)
    (setq yb2 (+ jy0 (* b 5.0)))
    (dl-line "DIMENSIONS" (- jx0 0.6) yb2 (- jx0 6.2) yb2)
    (dl-line "DIMENSIONS" (- jx0 5.8) (- yb2 0.6) (- jx0 4.6) (+ yb2 0.6))
  )
  (foreach b '(0 1 2 3 4 5)
    (dl-text "DIMENSIONS" (- jx0 5.8) (+ jy0 2.5 (* b 5.0)) 1.55 "75" 90.0 1 0 0.80)
  )

  ;; Explicit circular bar-mark callout (m2)
  (dl-leader-bm 652.0 328.0 2.5 "m2" jx1 323.5)

  (dl-title-bubble 627.0 295.0 2.45 "8 %%c MESH 'm2'" "(SCALE-1:15)")
  (dl-text "TEXT_LABELS" 606.0 287.0 1.60 "(AT EACH JACK LOCATIONS IN" 0.0 0 0 0.80)
  (dl-text "TEXT_LABELS" 606.0 284.3 1.60 "TWO LAYERS)"                0.0 0 0 0.80)
)

(defun dl-draw-stopper-transverse-rf ()
  ;; 1. SECTION AT H-H (Scale 1:25: 400mm vertical embedment, 500mm bottom leg — clean 400 dim!)
  (setq sx0 562.0 sx1 590.0 sy-bot 192.0 sy-cap 208.0 sy-top 244.0)
  (dl-poly "CONCRETE" (list (list (- sx0 8.0) sy-cap) (list sx0 sy-cap) (list sx0 sy-top) (list sx1 sy-top) (list sx1 sy-cap) (list (+ sx1 8.0) sy-cap)) nil)
  (dl-line "CONCRETE" (- sx0 8.0) sy-bot (+ sx1 8.0) sy-bot)

  ;; Ts1 vertical U/L loops + Ts2/Ts3 horizontal stirrups + intersection dots
  (dl-poly "REBAR_MAIN" (list (list (- sx0 4.0) (+ sy-bot 2.0)) (list (+ sx0 1.8) (+ sy-bot 2.0)) (list (+ sx0 1.8) (- sy-top 1.8)) (list (- sx1 1.8) (- sy-top 1.8)) (list (- sx1 1.8) (+ sy-bot 2.0))) nil)
  (foreach xv '(570.0 576.0 582.0)
    (dl-line "REBAR_MAIN" xv (+ sy-bot 2.0) xv (- sy-top 1.8))
  )
  (foreach yh '(214.0 222.0 230.0 238.0)
    (dl-line "REBAR_STIRRUP" (+ sx0 1.8) yh (- sx1 1.8) yh)
    (dl-dot (+ sx0 1.8) yh 0.38)
    (dl-dot (- sx1 1.8) yh 0.38)
  )

  (dl-dim-v "GFC_DIM_25" (+ sy-bot 2.0) sy-cap (- sx0 4.0) sx0 (- sx0 5.5) "400")
  (dl-dim-h "GFC_DIM_25" (- sx0 4.0) (+ sx0 16.0) sy-bot sy-bot (- sy-bot 5.0) "500")
  (dl-text "TEXT_LABELS" (+ sx0 6.0) (- sy-bot 8.0) 1.70 "TYP." 0.0 1 0 0.82)

  (dl-orth-bm 548.0 236.0 2.6 "Ts1" 555.0 236.0 (+ sx0 1.8) 236.0)
  (dl-orth-bm 548.0 228.0 2.6 "Ts2" 555.0 228.0 570.0 230.0)
  (dl-orth-bm 548.0 220.0 2.6 "Ts3" 555.0 220.0 576.0 222.0)
  (dl-orth-bm 602.0 234.0 2.6 "Ts4" 596.0 234.0 (- sx1 1.8) 234.0)
  (dl-text "TEXT_LABELS" (+ sx1 4.0) (+ sy-cap 3.5) 1.80 "ABUT. CAP" 0.0 0 0 0.80)
  (dl-text "TEXT_LABELS" (+ sx1 4.0) (+ sy-cap 0.8) 1.80 "TOP LEVEL" 0.0 0 0 0.80)

  (dl-text "VIEW_TITLES" 576.0 176.5 2.65 "SECTION AT H-H" 0.0 1 0 0.86)
  (dl-line "VIEW_TITLES" 556.0 175.6 596.0 175.6)
  (dl-text "VIEW_TITLES" 576.0 172.0 1.95 "(SCALE 1:25)" 0.0 1 0 0.84)

  ;; 2. PLAN SHOWING TYPICAL REINF. DETAILS OF TRANSVERSE SEISMIC STOPPER (1:25)
  (setq tx0 558.0 tx1 594.0 ty0 104.0 ty1 140.0)
  (dl-rect "CONCRETE" tx0 ty0 tx1 ty1)
  (dl-rect "REBAR_STIRRUP" (+ tx0 1.8) (+ ty0 1.8) (- tx1 1.8) (- ty1 1.8))
  ;; 4-legged orthogonal internal stirrups Ts3
  (dl-rect "REBAR_STIRRUP" (+ tx0 11.0) (+ ty0 1.8) (- tx1 11.0) (- ty1 1.8))
  (dl-rect "REBAR_STIRRUP" (+ tx0 1.8) (+ ty0 11.0) (- tx1 1.8) (- ty1 11.0))

  (foreach xp '(561.0 569.0 576.0 583.0 591.0)
    (dl-dot xp (+ ty0 2.4) 0.44)
    (dl-dot xp (- ty1 2.4) 0.44)
  )
  (foreach yp '(115.0 122.0 129.0)
    (dl-dot (+ tx0 2.4) yp 0.44)
    (dl-dot (- tx1 2.4) yp 0.44)
  )

  ;; Section H-H flags + Vertical Traffic Direction arrow + Callouts
  (dl-sec-flag-circle 536.0 122.0 3.4 "H" 0.0)
  (dl-sec-flag-circle 616.0 122.0 3.4 "H" 180.0)
  (dl-text "VIEW_TITLES" 628.0 122.0 2.35 "TRAFFIC DIRECTION" 90.0 1 2 0.86)
  (dl-arrow "VIEW_TITLES" 628.0 148.0 628.0 156.0 3.0 1.5)
  (dl-arrow "VIEW_TITLES" 628.0  96.0 628.0  88.0 3.0 1.5)

  (dl-orth-bm 554.0 148.0 2.6 "Ts4" 562.0 148.0 569.0 (- ty1 2.4))
  (dl-orth-bm 546.0 122.0 2.6 "Ts1" 552.0 122.0 (+ tx0 2.4) 122.0)
  (dl-orth-bm 552.0 132.0 2.6 "Ts2" 556.0 132.0 (+ tx0 1.8) 132.0)
  (dl-leader-bm 598.0 132.0 2.6 "Ts3" (- tx1 11.0) 128.0)
  (dl-orth-bm 606.0 122.0 2.6 "Ts1" 598.0 122.0 (- tx1 2.4) 122.0)
  (dl-orth-bm 554.0  96.0 2.6 "Ts4" 562.0  96.0 569.0 (+ ty0 2.4))

  (dl-text "VIEW_TITLES" 576.0 81.5 2.45 "PLAN SHOWING TYPICAL REINF. DETAILS OF" 0.0 1 0 0.84)
  (dl-text "VIEW_TITLES" 576.0 77.0 2.45 "TRANSVERSE SEISMIC STOPPER"             0.0 1 0 0.84)
  (dl-line "VIEW_TITLES" 536.0 76.1 616.0 76.1)
  (dl-text "VIEW_TITLES" 576.0 72.5 1.95 "(SCALE 1:25)" 0.0 1 0 0.84)
)

;; ============================================================================
;; 4. RETURN WALL SCHEDULE (r1..r11) + NOTES (1..10) + K-VALUE & LAP TABLES
;; ============================================================================

(defun dl-draw-sub03-return-wall-schedule-and-tables ()
  ;; 1. REINFORCEMENT SCHEDULE:- (RETURN WALL:- r1..r11) (x = 674..834, y = 352..578)
  (setq x0 674.0 x1 834.0 ytop 578.0)
  (dl-text "VIEW_TITLES" x0 581.5 2.75 "REINFORCEMENT SCHEDULE:-" 0.0 0 0 0.86)
  (dl-line "VIEW_TITLES" x0 580.6 742.0 580.6)

  (dl-rect "SCHEDULE_GRID" x0 352.0 x1 ytop)
  (dl-line "SCHEDULE_GRID" x0 566.5 x1 566.5)
  (dl-line "SCHEDULE_GRID" x0 559.0 x1 559.0)
  (dl-text "VIEW_TITLES" (+ x0 2.5) 562.8 2.00 "RETURN WALL:-" 0.0 0 2 0.84)

  (foreach xc '(690.0 706.0 780.0)
    (dl-line "SCHEDULE_GRID" xc 566.5 xc ytop)
    (dl-line "SCHEDULE_GRID" xc 352.0 xc 559.0)
  )

  (dl-text "SCHEDULE_TEXT" 682.0 574.0 1.80 "BAR"  0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 682.0 569.8 1.80 "MKD." 0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 698.0 574.0 1.80 "BAR"  0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 698.0 569.8 1.80 "DIA." 0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 743.0 572.0 1.90 "SPACING/NOS." 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 807.0 572.0 1.90 "SHAPE"        0.0 1 2 0.84)

  (setq r-rows
    '(
      (546.0 13.0 "r1"  "16" "4 NOS."                 ""                      "R1")
      (532.0 14.0 "r2"  "12" "100 C/C"                ""                      "R2")
      (518.0 14.0 "r2a" "12" "100 C/C"                ""                      "R2")
      (503.0 15.0 "r3"  "20" "100 C/C"                ""                      "R3")
      (488.0 15.0 "r3a" "25" "100 C/C"                ""                      "R3")
      (470.0 18.0 "r4"  "12" "100 C/C"                ""                      "R4")
      (452.0 18.0 "r5"  "20" "100 C/C"                ""                      "R5")
      (431.0 21.0 "r6"  "16" "4 NOS. (LENGTH AND"     "SHAPE VARYING)"        "R4")
      (419.0 12.0 "r7"  "10" "2 NOS."                 ""                      "STR")
      (401.0 18.0 "r8"  "10" "100 C/C"                ""                      "HP150")
      (389.0 12.0 "r9"  "10" "2 NOS."                 ""                      "STR")
      (371.0 18.0 "r10" "10" "100 C/C"                ""                      "HP150")
      (352.0 19.0 "r11" "10" "200 C/C IN HORIZONTAL"  "200 C/C IN VERTICALLY" "CLINK")
    )
  )

  (foreach r r-rows
    (setq yb (car r) rh (cadr r) mk (caddr r) dia (cadddr r)
          sp1 (nth 4 r) sp2 (nth 5 r) shp (nth 6 r) ym (+ yb (* 0.5 rh)))
    (dl-line "SCHEDULE_GRID" x0 yb x1 yb)
    (dl-text "SCHEDULE_TEXT" 682.0 ym 1.85 mk  0.0 1 2 0.84)
    (dl-text "SCHEDULE_TEXT" 698.0 ym 1.85 dia 0.0 1 2 0.84)
    (if (> (strlen sp2) 0)
      (progn
        (dl-text "SCHEDULE_TEXT" 743.0 (+ ym 2.3) 1.60 sp1 0.0 1 2 0.78)
        (dl-text "SCHEDULE_TEXT" 743.0 (- ym 2.3) 1.60 sp2 0.0 1 2 0.78)
      )
      (dl-text "SCHEDULE_TEXT" 743.0 ym 1.80 sp1 0.0 1 2 0.82)
    )

    ;; Vector Bar Shapes in x = 782..832
    (cond
      ((= shp "R1")
       (dl-poly "SCHEDULE_SHAPES" (list (list 793.0 (- ym 1.5)) (list 793.0 (+ ym 2.8)) (list 819.0 (+ ym 2.8)) (list 819.0 (- ym 3.5))) nil)
       (dl-text "SCHEDULE_TEXT" 787.0 (+ ym 1.0) 1.55 "300" 0.0 1 2 0.80)
       (dl-text "SCHEDULE_TEXT" 825.5 (- ym 0.5) 1.55 "700" 0.0 1 2 0.80))
      ((= shp "R2")
       (dl-poly "SCHEDULE_SHAPES" (list (list 793.0 (+ ym 2.0)) (list 793.0 (- ym 2.8)) (list 819.0 (- ym 2.8)) (list 819.0 (+ ym 3.8))) nil)
       (dl-text "SCHEDULE_TEXT" 787.0 ym 1.55 "300" 0.0 1 2 0.80)
       (dl-text "SCHEDULE_TEXT" 825.5 ym 1.55 "500" 0.0 1 2 0.80))
      ((= shp "R3")
       (dl-poly "SCHEDULE_SHAPES" (list (list 793.0 (- ym 3.2)) (list 793.0 (- ym 0.4)) (list 823.0 (- ym 0.4)) (list 823.0 (- ym 3.0)) (list 817.5 (- ym 3.0)) (list 817.5 (+ ym 4.8))) nil)
       (dl-text "SCHEDULE_TEXT" 787.0 (- ym 1.8) 1.55 "300" 0.0 1 2 0.80))
      ((= shp "R4")
       (dl-poly "SCHEDULE_SHAPES" (list (list 813.0 (+ ym 5.2)) (list 801.0 (+ ym 5.2)) (list 801.0 (- ym 5.2)) (list 815.0 (- ym 5.2))) nil)
       (dl-text "SCHEDULE_TEXT" 807.0 (+ ym 6.8) 1.50 "300" 0.0 1 2 0.80)
       (dl-text "SCHEDULE_TEXT" 808.0 (- ym 3.2) 1.50 "500" 0.0 1 2 0.80))
      ((= shp "R5")
       (dl-poly "SCHEDULE_SHAPES" (list (list 796.0 (+ ym 5.2)) (list 805.0 (+ ym 5.2)) (list 805.0 (- ym 5.2)) (list 818.0 (- ym 5.2))) nil)
       (dl-text "SCHEDULE_TEXT" 800.0 (+ ym 6.8) 1.50 "300" 0.0 1 2 0.80)
       (dl-text "SCHEDULE_TEXT" 812.0 (- ym 3.2) 1.50 "500" 0.0 1 2 0.80))
      ((= shp "STR")
       (dl-line "SCHEDULE_SHAPES" 794.0 ym 820.0 ym))
      ((= shp "HP150")
       (dl-poly "SCHEDULE_SHAPES" (list (list 798.0 (- ym 4.0)) (list 803.0 (- ym 4.0)) (list 811.0 (+ ym 1.5)) (list 811.0 (+ ym 5.5))) nil)
       (dl-text "SCHEDULE_TEXT" 817.5 (+ ym 3.5) 1.55 "150" 0.0 1 2 0.80)
       (dl-text "SCHEDULE_TEXT" 800.5 (- ym 6.2) 1.55 "150" 0.0 1 2 0.80))
      ((= shp "CLINK")
       (dl-poly "SCHEDULE_SHAPES"
         (list (list 807.5 (+ ym 4.8)) (list 807.5 (+ ym 7.2)) (list 804.0 (+ ym 7.2))
               (list 804.0 (- ym 7.2)) (list 807.5 (- ym 7.2)) (list 807.5 (- ym 4.8)))
         nil))
    )
  )

  ;; 2. NOTES (1..8) + K-VALUE TABLE + NOTES (9..10) + 2 LAP LENGTH TABLES balanced cleanly across y = 58..347
  (dl-poly "BORDER" '((668.0 53.0) (668.0 347.0) (836.0 347.0)) nil)
  (dl-text "VIEW_TITLES" 671.0 342.5 2.65 "NOTES:-" 0.0 0 0 0.86)
  (dl-line "VIEW_TITLES" 671.0 341.6 693.0 341.6)

  (setq yn 337.0)
  (foreach nl
    '(
      "1. ALL DIMENSIONS ARE IN MILLIMETERS UNLESS OTHERWISE MENTIONED."
      "2. DIMENSIONS ARE NOT TO BE SCALED, ONLY WRITTEN DIMENSIONS"
      "   SHALL BE FOLLOWED."
      "3. REINFORCING STEEL SHALL BE HYSD (TMT) BARS (GRADE DESIGNATION"
      "   Fe 550D) CONFORMING TO TABLE 18.1 OF IRC: 112-2011."
      "4. MESH TYPE 'm1' SHALL BE PROVIDED IN BEARING PEDESTAL AT"
      "   BEARING LOCATION AND 'm2' SHALL BE PROVIDED IN ABUTMENT"
      "   CAP AT JACK LOCATION IN TWO LAYERS AT 20mm AND AT 100mm"
      "   FROM OUTER FACE OF CONCRETE."
      "5. MESH REINFORCEMENT SHALL BE MS BARS (GRADE DESIGNATION"
      "   S250) CONFORMING TO IS: 432 (PART-I) MILD STEEL."
      "6. BARS SHOWN IN THE DRAWING ARE NOT TO BE COUNTED, ONLY"
      "   WRITTEN DATA SHALL BE FOLLOWED."
      "7. L-L AND T-T REPRESENTS LONGITUDINAL AND TRANSVERSE AXIS."
      "8. ANCHORAGE LENGTH FOR ALL THE REINFORCEMENT SHALL BE"
      "   PROVIDED AS \"K*D\", MENTIONED IN THE TABLE BELOW, WHERE"
      "   'D' IS THE DIA OF BAR."
    )
    (dl-text "NOTES" 671.0 yn 1.65 nl 0.0 0 0 0.77)
    (setq yn (- yn 3.55))
  )

  ;; Table 1: K VALUE FOR ANCHORAGE LENGTH (x = 678..804, y = 224..272)
  (dl-rect "SCHEDULE_GRID" 678.0 224.0 804.0 272.0)
  (dl-line "SCHEDULE_GRID" 678.0 266.0 804.0 266.0)
  (dl-line "SCHEDULE_GRID" 678.0 257.6 804.0 257.6)
  (dl-line "SCHEDULE_GRID" 716.0 224.0 716.0 266.0)
  (dl-line "SCHEDULE_GRID" 760.0 224.0 760.0 266.0)

  (dl-text "VIEW_TITLES" 741.0 269.0 1.75 "K VALUE FOR ANCHORAGE LENGTH" 0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 697.0 263.5 1.55 "GRADE OF"     0.0 1 2 0.78)
  (dl-text "SCHEDULE_TEXT" 697.0 260.0 1.55 "CONCRETE"     0.0 1 2 0.78)
  (dl-text "SCHEDULE_TEXT" 738.0 263.5 1.55 "FAVOURABLE"   0.0 1 2 0.78)
  (dl-text "SCHEDULE_TEXT" 738.0 260.0 1.55 "CONDITION"    0.0 1 2 0.78)
  (dl-text "SCHEDULE_TEXT" 782.0 263.5 1.55 "UNFAVOURABLE" 0.0 1 2 0.76)
  (dl-text "SCHEDULE_TEXT" 782.0 260.0 1.55 "CONDITION"    0.0 1 2 0.78)

  (setq yk 254.8)
  (foreach kr
    '(
      ("M30" "44" "63")
      ("M35" "40" "58")
      ("M40" "37" "53")
      ("M45" "35" "51")
      ("M50" "32" "46")
      ("M55" "30" "43")
    )
    (if (> (- yk 2.8) 224.5)
      (dl-line "SCHEDULE_GRID" 678.0 (- yk 2.8) 804.0 (- yk 2.8))
    )
    (dl-text "SCHEDULE_TEXT" 697.0 yk 1.75 (car kr)   0.0 1 2 0.82)
    (dl-text "SCHEDULE_TEXT" 738.0 yk 1.75 (cadr kr)  0.0 1 2 0.82)
    (dl-text "SCHEDULE_TEXT" 782.0 yk 1.75 (caddr kr) 0.0 1 2 0.82)
    (setq yk (- yk 5.60))
  )

  ;; Notes 9 & 10 (y = 191..218)
  (setq yn2 218.5)
  (foreach nl2
    '(
      "9. SPLICING OF REINFORCEMENT SHALL BE DONE EITHER BY"
      "   OVERLAPPING OR BY USING MECHANICAL COUPLER."
      "10. LAPPING SHALL BE STAGGERED, BARS SHALL BE LAPPED IN"
      "    SUCH A WAY THAT NOT MORE THAN 50% OF THE BARS ARE"
      "    LAPPED AT ANY SECTION. LAP LENGTH SHALL BE PROVIDED AS"
      "    \"X*D\", MENTIONED IN THE TABLE BELOW, WHERE 'D' IS THE DIA"
      "    OF THE SMALLER BAR UNLESS OTHERWISE SPECIFIED."
    )
    (dl-text "NOTES" 671.0 yn2 1.65 nl2 0.0 0 0 0.77)
    (setq yn2 (- yn2 3.65))
  )

  ;; Helper for Lap Length Tables (Favourable & Unfavourable) balanced down to y = 62
  (foreach tbl
    (list
      (list 130.0 "LAP LENGTH FOR FAVOURABLE CONDITION"
        '(("M30" "44" "51" "62" "66")
          ("M35" "40" "46" "56" "60")
          ("M40" "37" "43" "52" "56")
          ("M45" "35" "41" "49" "53")
          ("M50" "32" "37" "45" "48")
          ("M55" "30" "35" "42" "45")))
      (list 64.0 "LAP LENGTH FOR UNFAVOURABLE CONDITION"
        '(("M30" "63" "73" "89" "95")
          ("M35" "58" "67" "82" "87")
          ("M40" "53" "61" "75" "80")
          ("M45" "51" "59" "72" "77")
          ("M50" "46" "53" "65" "69")
          ("M55" "43" "50" "61" "65")))
    )
    (setq ytb (car tbl) ttl (cadr tbl) trows (caddr tbl) ytt (+ ytb 56.0))
    (dl-rect "SCHEDULE_GRID" 678.0 ytb 826.0 ytt)
    (dl-line "SCHEDULE_GRID" 678.0 (- ytt 6.2) 826.0 (- ytt 6.2))
    (dl-line "SCHEDULE_GRID" 678.0 (- ytt 15.2) 826.0 (- ytt 15.2))
    (foreach xcol '(710.0 754.0 772.0 790.0 808.0)
      (dl-line "SCHEDULE_GRID" xcol ytb xcol (- ytt 6.2))
    )
    (dl-text "VIEW_TITLES" 752.0 (- ytt 3.1) 1.70 ttl 0.0 1 2 0.82)
    (dl-text "SCHEDULE_TEXT" 694.0 (- ytt 8.8)  1.50 "GRADE OF"      0.0 1 2 0.76)
    (dl-text "SCHEDULE_TEXT" 694.0 (- ytt 12.5) 1.50 "CONCRETE"      0.0 1 2 0.76)
    (dl-text "SCHEDULE_TEXT" 732.0 (- ytt 8.8)  1.45 "PERCENTAGE OF" 0.0 1 2 0.74)
    (dl-text "SCHEDULE_TEXT" 732.0 (- ytt 12.5) 1.45 "LAPPED BARS"   0.0 1 2 0.74)
    (dl-text "SCHEDULE_TEXT" 763.0 (- ytt 10.7) 1.55 "<25%" 0.0 1 2 0.78)
    (dl-text "SCHEDULE_TEXT" 781.0 (- ytt 10.7) 1.55 "33%"  0.0 1 2 0.78)
    (dl-text "SCHEDULE_TEXT" 799.0 (- ytt 10.7) 1.55 "50%"  0.0 1 2 0.78)
    (dl-text "SCHEDULE_TEXT" 817.0 (- ytt 10.7) 1.55 ">50%" 0.0 1 2 0.78)

    (setq yr (- ytt 18.6))
    (foreach tr trows
      (if (> (- yr 3.4) (+ ytb 0.5))
        (dl-line "SCHEDULE_GRID" 678.0 (- yr 3.4) 826.0 (- yr 3.4))
      )
      (dl-text "SCHEDULE_TEXT" 694.0 yr 1.75 (nth 0 tr) 0.0 1 2 0.82)
      (dl-text "SCHEDULE_TEXT" 732.0 yr 1.75 "X"        0.0 1 2 0.82)
      (dl-text "SCHEDULE_TEXT" 763.0 yr 1.75 (nth 1 tr) 0.0 1 2 0.82)
      (dl-text "SCHEDULE_TEXT" 781.0 yr 1.75 (nth 2 tr) 0.0 1 2 0.82)
      (dl-text "SCHEDULE_TEXT" 799.0 yr 1.75 (nth 3 tr) 0.0 1 2 0.82)
      (dl-text "SCHEDULE_TEXT" 817.0 yr 1.75 (nth 4 tr) 0.0 1 2 0.82)
      (setq yr (- yr 6.80))
    )
  )
)

;; ============================================================================
;; 5. MASTER COMMANDS: ABUTRF2  &  DLSD
;; ============================================================================
(defun c:ABUTRF2 ( / *error* old-cmd old-osm old-fil old-lay old-col old-lt old-lts)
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

  (princ "\n[Design Line] Setting up 26 semantic layers & multi-scale DimStyles (1:50, 1:25, 1:20, 1:15)...")
  (dl-setup-layers-and-styles '(50 25 20 15))

  (princ "\n[Design Line] Generating SUB-03 Return Wall, Seismic Stoppers & Meshes Sheet 2...")
  (dl-draw-return-wall-rf-elevation)
  (dl-draw-return-wall-rf-sec-gg)
  (dl-draw-return-wall-rf-sec-ff)
  (dl-draw-return-wall-rf-sec-ee)
  (dl-draw-stopper-longitudinal-rf)
  (dl-draw-stopper-schedules)
  (dl-draw-bursting-meshes-m1-m2)
  (dl-draw-stopper-transverse-rf)
  (dl-draw-sub03-return-wall-schedule-and-tables)

  (dl-draw-a1-border-and-titleblock
    "REINFORCEMENT DETAIL OF ABUTMENT FOOTING, ABUTMENT"
    "SHAFT, ABUTMENT CAP, DIRT WALL, RETURN WALL AND"
    "BEARING PEDESTAL OF ABUTMENT"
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
  (princ "\n[Design Line] SUCCESS! SUB03_RF_DETAIL_OF_ABUTMENT_SH2 generated on A1 (841x594mm).")
  (princ)
)

(defun c:DLSD () (c:ABUTRF2))

(princ "\n======================================================================")
(princ "\n DESIGN LINE AutoLISP: SUB03_RF_DETAIL_OF_ABUTMENT_SH2.lsp Loaded")
(princ "\n Type  ABUTRF2  (or  DLSD ) and press ENTER to generate the drawing.")

;;; --- Zero-Click AutoCAD Vector PDF Plotter (Type PDFNOW or PDFCOLOR) ---
(vl-load-com)
(setq *DL_ACTIVE_SHEET* "SUB03_RF_DETAIL_OF_ABUTMENT_SH2")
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
