;; ============================================================================
;; DESIGN LINE CONSULTANCY SERVICES
;; FILE    : SUB02_RF_DETAIL_OF_ABUTMENT_SH1.lsp
;; DRAWING : REINFORCEMENT DETAIL OF ABUTMENT FOOTING, ABUTMENT SHAFT, ABUTMENT CAP,
;;           DIRT WALL, RETURN WALL AND BEARING PEDESTAL OF ABUTMENT (SHEET 1)
;; PROJECT : CONSTRUCTION OF 45 m SPAN PSC I-GIRDER DOUBLE LANE STANDALONE BRIDGE
;;           NEAR UPGRADATION OF ROAD OF KOTLI TO SHIKARI Km 6th RD 925-975
;; SHEET   : A1 LANDSCAPE (841 x 594 mm) - MULTI-SCALE COLOR-CODED GFC SHEET
;;           * Section A-A & Plan of Abutment Raft Footing          : 1:75
;;           * Section H-H (Cap) & Section B-B (Shaft)              : 1:50
;;           * Cap Plan, Detail-'1' (Cap+Dirt Wall), Pedestal & I-I : 1:25
;; USAGE   : Load in AutoCAD via APPLOAD -> Type Command: ABUTRF1  (or DLSD)
;; ============================================================================

;; ----------------------------------------------------------------------------
;; 0. COMPLETE IDENTIFIED BAR MANIFEST (*DL_BARS*) - SUBSTRUCTURE + RAFT SH-1
;; ----------------------------------------------------------------------------
(setq *DL_BARS*
  '(
    ;; Abutment Raft / Open Footing Reinforcement (f1..f7)
    ("f1"  "RAFT_FOOTING" "BOTTOM_RAFT_MAT"  12 "125 C/C"                        "U_UP_300_300"      "Bottom longitudinal distribution bar")
    ("f2"  "RAFT_FOOTING" "BOTTOM_RAFT_MAT"  32 "290 C/C (ALTERNATE WITH f2a)"   "U_UP_300_300"      "Bottom transverse main bar (full width)")
    ("f2a" "RAFT_FOOTING" "BOTTOM_RAFT_MAT"  20 "290 C/C (ALTERNATE WITH f2)"    "L_RIGHT_300"       "Bottom transverse alternate curtailed bar")
    ("f3"  "RAFT_FOOTING" "TOP_RAFT_MAT"     16 "125 C/C"                        "U_DN_300_300"      "Top longitudinal distribution bar")
    ("f4"  "RAFT_FOOTING" "TOP_RAFT_MAT"     32 "145 C/C (ALTERNATE WITH f4a)"   "SLOPED_U_300_300"  "Top transverse main sloped haunch bar")
    ("f4a" "RAFT_FOOTING" "TOP_RAFT_MAT"     25 "145 C/C (ALTERNATE WITH f4)"    "SLOPED_L_300"      "Top transverse alternate curtailed haunch bar")
    ("f5"  "RAFT_FOOTING" "SIDE_FACE_TOE_HL" 12 "2x3 NOS."                       "U_DN_300_300"      "Toe and heel vertical side-face longitudinal bars")
    ("f6"  "RAFT_FOOTING" "END_FACE_TRANS"   12 "2x3 NOS."                       "U_DN_300_300"      "Transverse end-face side bars")
    ("f7"  "RAFT_FOOTING" "SHEAR_LINKS"      10 "290x290 C/C TIED"               "VERT_C_LINK"       "Vertical shear links tied longitudinally & transversely")

    ;; Abutment Wall Shaft Reinforcement (s1..s4)
    ("s1"  "ABUT_SHAFT"   "EARTH_FACE_L1"    20 "100 C/C (IN FIRST LAYER)"       "Z_400_400"         "Earth face vertical main stem bar (1st layer)")
    ("s1a" "ABUT_SHAFT"   "EARTH_FACE_L2"    20 "100 C/C (IN SECOND LAYER)"      "L_BOT_400"         "Earth face curtailed vertical stem bar (2nd layer)")
    ("s1b" "ABUT_SHAFT"   "OTHER_FACE"       20 "100 C/C"                        "Z_300_300"         "Front / Other face vertical stem bar")
    ("s2"  "ABUT_SHAFT"   "END_FACES"        16 "2x10 NOS."                      "C_300_300"         "Shaft transverse end-face vertical U/channel bars")
    ("s3"  "ABUT_SHAFT"   "EARTH_FACE_HORZ"  20 "100 C/C"                        "U_DN_600_600"      "Earth face horizontal binder U-bar")
    ("s3a" "ABUT_SHAFT"   "OTHER_FACE_HORZ"  12 "100 C/C"                        "U_UP_600_600"      "Front / Other face horizontal binder U-bar")
    ("s4"  "ABUT_SHAFT"   "CROSS_LINKS"      10 "200 TRANS x 200 VERT C/C"       "HORZ_C_LINK"       "Horizontal cross-links across 1000mm shaft")

    ;; Abutment Cap Reinforcement (c1..c5)
    ("c1"  "ABUT_CAP"     "CAP_TOP_FACE"     16 "13 NOS."                        "U_DN_350_350"      "Cap top longitudinal main bars")
    ("c2"  "ABUT_CAP"     "CAP_BOT_FACE"     16 "13 NOS."                        "U_UP_350_350"      "Cap bottom longitudinal main bars")
    ("c3"  "ABUT_CAP"     "CAP_FRONT_FACE"   16 "3 NOS."                         "U_DN_SIDE"         "Cap front vertical face skin bars")
    ("c4"  "ABUT_CAP"     "CAP_REAR_FACE"    16 "3 NOS."                         "U_DN_SIDE"         "Cap rear vertical face skin bars")
    ("c5"  "ABUT_CAP"     "CAP_SHEAR_CAGE"   12 "8 LEGGED STIRRUPS @ 150 C/C"    "STIRRUP_8L"        "8-legged closed transverse shear stirrups")

    ;; Dirt Wall & Approach Bracket Reinforcement (d1..d8)
    ("d1"  "DIRT_WALL"    "EARTH_FACE_VERT"  16 "100 C/C"                        "C_100_300"         "Dirt wall earth/rear face vertical main bar")
    ("d2"  "DIRT_WALL"    "OTHER_FACE_VERT"  12 "100 C/C"                        "Z_100_100"         "Dirt wall front/other face vertical bar")
    ("d3"  "DIRT_WALL"    "EARTH_FACE_HORZ"  10 "150 C/C"                        "U_UP_100_100"      "Dirt wall earth face horizontal distribution bar")
    ("d4"  "DIRT_WALL"    "OTHER_FACE_HORZ"  10 "150 C/C"                        "U_UP_100_100"      "Dirt wall front face horizontal distribution bar")
    ("d5"  "DIRT_WALL"    "TOP_CROWN"        16 "3 NOS."                         "U_DN_300_300"      "Dirt wall top longitudinal bars")
    ("d6"  "DIRT_WALL"    "HORZ_STIRRUP"     10 "2L STIRRUP @ 500 C/C (3 LAYERS)" "RECT_500_250"     "2-legged horizontal closed stirrups in 3 staggered layers")
    ("d7"  "DIRT_WALL"    "CORBEL_BRACKET"   12 "5 NOS."                         "STRAIGHT"          "Approach-slab bracket longitudinal bars")
    ("d8"  "DIRT_WALL"    "CORBEL_HAUNCH"    12 "100 C/C"                        "BENT_150_150"      "Corbel bracket inclined diagonal loop bar")

    ;; Bearing Pedestal & Bursting Mesh (p1, p2, p3, m1)
    ("p1"  "BRG_PEDESTAL" "L_L_AXIS_U"       32 "100 C/C (PARALLEL TO L-L)"      "U_PED_500"         "Vertical inverted U-bars parallel to L-L axis")
    ("p2"  "BRG_PEDESTAL" "T_T_AXIS_U"       32 "100 C/C (PARALLEL TO T-T)"      "U_PED_500"         "Vertical inverted U-bars parallel to T-T axis")
    ("p3"  "BRG_PEDESTAL" "HORZ_BINDER"      10 "150 C/C BINDER BARS"            "CLOSED_RING"       "Horizontal closed binder stirrups")
    ("m1"  "BRG_PEDESTAL" "TOP_BURST_MESH"    8 "75 C/C MESH (2 LAYERS)"         "MESH_550x550"      "MS S250 bursting mesh in 2 layers at 20mm & 100mm")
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
  (setvar "DIMTXT"   1.90)
  (setvar "DIMASZ"   1.75)
  (setvar "DIMEXE"   1.00)
  (setvar "DIMEXO"   0.55)
  (setvar "DIMGAP"   0.50)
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
      (dl-arrow "BAR_LABELS" sx sy tx ty 1.55 0.54)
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
  (setq bx (- cx halfw 4.8))
  (dl-circle "VIEW_TITLES" bx (+ y (* 0.35 h)) 3.1)
  (dl-line "VIEW_TITLES" (- bx 3.1) (+ y (* 0.35 h)) (+ bx 3.1) (+ y (* 0.35 h)))
  (dl-text "VIEW_TITLES" bx (+ y (* 0.35 h) 1.2) 1.5 "-" 0.0 1 2 0.85)
  (dl-text "VIEW_TITLES" bx (- (+ y (* 0.35 h)) 1.2) 1.5 "-" 0.0 1 2 0.85)
  (dl-text "VIEW_TITLES" cx y h txt 0.0 1 0 0.88)
  (dl-line "VIEW_TITLES" (- cx halfw) (- y (* 0.32 h)) (+ cx halfw) (- y (* 0.32 h)))
  (if (and scale-txt (> (strlen scale-txt) 0))
    (dl-text "VIEW_TITLES" cx (- y (* 1.28 h)) (* 0.72 h) scale-txt 0.0 1 0 0.85)
  )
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

(defun dl-hatch-rect-45 (lay x1 y1 x2 y2 step)
  (setq w (- x2 x1) h (- y2 y1) s (- 0.0 h))
  (while (< s w)
    (setq xa (max x1 (+ x1 s))
          ya (max y1 (- y1 s))
          xb (min x2 (+ x1 s h))
          yb (min y2 (+ y1 (- w s))))
    (if (and (< xa xb) (< ya yb))
      (dl-line lay xa ya xb yb)
    )
    (setq s (+ s step))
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
;; 2. MODULAR RAFT FOOTING + SHAFT REINFORCEMENT: SECTION A-A (SCALE 1:75)
;; ============================================================================

(defun dl-draw-raft-footing-rf-sec-aa (x0 yfb)
  ;; Scale 1:75 -> 12500/75 = 166.67mm (2500 toe + 1000 shaft + 9000 heel), depth 1000+1000=2000
  (setq x-toe x0
        x-s1  (+ x0 (/ 2500.0 75.0))
        x-s2  (+ x-s1 (/ 1000.0 75.0))
        x-hl  (+ x-s2 (/ 9000.0 75.0))
        y-fm  (+ yfb (/ 1000.0 75.0))
        y-ft  (+ y-fm (/ 1000.0 75.0))
        cov   1.05)

  ;; Concrete outline
  (dl-poly "CONCRETE"
    (list
      (list x-toe yfb)
      (list x-hl  yfb)
      (list x-hl  y-fm)
      (list x-s2  y-ft)
      (list x-s1  y-ft)
      (list x-toe y-fm)
    )
    T
  )

  ;; Bottom transverse mat f2 (full U-bar) + f2a (curtailed 500mm past shaft)
  (setq yb1 (+ yfb cov) yb2 (+ yb1 0.85)
        x-curt (+ x-s2 (/ 500.0 75.0)))
  (dl-poly "REBAR_MAIN"
    (list
      (list (+ x-toe cov) (+ yb1 4.2))
      (list (+ x-toe cov) yb1)
      (list (- x-hl cov)  yb1)
      (list (- x-hl cov)  (+ yb1 4.2))
    )
    nil
  )
  (dl-poly "REBAR_WEB_SKIN"
    (list
      (list (+ x-toe cov 0.8) (+ yb2 3.8))
      (list (+ x-toe cov 0.8) yb2)
      (list x-curt yb2)
      (list (+ x-curt 1.2) (+ yb2 1.8))
    )
    nil
  )
  (dl-dim-h "GFC_DIM_75" x-s2 x-curt yb2 yb2 (- yfb 3.8) "")

  ;; Top transverse mat f4 (sloped full haunch U-bar) + f4a (300 toe hook + sloped haunch + curtailed on heel)
  (setq x-tcurt (- x-s1 (/ 500.0 75.0)))
  (dl-poly "REBAR_MAIN"
    (list
      (list (+ x-toe cov) (- y-fm 4.2))
      (list (+ x-toe cov) (- y-fm cov))
      (list x-s1 (- y-ft cov))
      (list x-s2 (- y-ft cov))
      (list (- x-hl cov) (- y-fm cov))
      (list (- x-hl cov) (- y-fm 4.2))
    )
    nil
  )
  (dl-poly "REBAR_WEB_SKIN"
    (list
      (list (+ x-toe cov 0.85) (- y-fm 3.8))
      (list (+ x-toe cov 0.85) (- y-fm cov 0.75))
      (list x-s1 (- y-ft cov 0.75))
      (list x-s2 (- y-ft cov 0.75))
      (list (+ x-s2 54.0) (- y-ft 8.2))
      (list (+ x-s2 52.8) (- y-ft 9.8))
    )
    nil
  )
  ;; Clean 500 step tick on toe slope without hitting shaft or Section-B flag
  (dl-line "REBAR_STIRRUP" x-tcurt (- y-ft 3.4) (- x-tcurt 1.1) (- y-ft 4.9))
  (dl-dim-h "GFC_DIM_75" x-tcurt x-s1 (- y-ft 3.4) y-ft (+ y-ft 3.6) "")

  ;; Bottom f1 & Top f3 longitudinal distribution dots + Side face f5 dots (3 each end)
  (setq xd (+ x-toe 3.5))
  (while (< xd (- x-hl 2.5))
    (dl-dot xd (+ yb1 0.55) 0.36)
    (setq xd (+ xd 6.8))
  )
  (foreach xf (list (+ x-toe 6.0) (+ x-toe 18.0) (+ x-toe 29.0) (+ x-s2 12.0) (+ x-s2 35.0) (+ x-s2 62.0) (+ x-s2 90.0) (- x-hl 8.0))
    (setq yt-loc (if (< xf x-s1)
                   (+ (- y-fm cov) (* (/ (- xf x-toe) (- x-s1 x-toe)) (- y-ft y-fm)))
                   (+ (- y-ft cov) (* (/ (- xf x-s2) (- x-hl x-s2)) (- y-fm y-ft)))))
    (dl-dot xf (- yt-loc 0.65) 0.36)
  )
  (foreach dy '(3.2 6.4 9.6)
    (dl-dot (+ x-toe cov 0.6) (+ yfb dy) 0.38)
    (dl-dot (- x-hl  cov 0.6) (+ yfb dy) 0.38)
  )

  ;; Representative vertical shear links f7 (with top & bottom hooks)
  (foreach xl (list (+ x-toe 16.0) (+ x-s2 26.0) (+ x-s2 58.0) (+ x-s2 88.0))
    (setq ytop-l (if (< xl x-s1)
                   (+ (- y-fm cov) (* (/ (- xl x-toe) (- x-s1 x-toe)) (- y-ft y-fm)))
                   (+ (- y-ft cov) (* (/ (- xl x-s2) (- x-hl x-s2)) (- y-fm y-ft)))))
    (dl-poly "REBAR_STIRRUP"
      (list (list (+ xl 1.4) (- ytop-l 1.2)) (list (+ xl 0.6) ytop-l) (list xl ytop-l)
            (list xl yb1) (list (+ xl 0.6) yb1) (list (+ xl 1.4) (+ yb1 1.2)))
      nil
    )
  )

  ;; Footing Bar-Mark Callouts (f1..f7) â€” Zero overlap
  (dl-leader-bm (- x-toe 12.0) (+ yfb 6.5)  2.7 "f5"  (+ x-toe cov 0.6) (+ yfb 6.4))
  (dl-leader-bm (+ x-hl  11.0) (+ yfb 6.5)  2.7 "f5"  (- x-hl  cov 0.6) (+ yfb 6.4))
  (dl-leader-bm (+ x-toe 10.0) (+ y-fm 9.5) 2.7 "f4"  (+ x-toe 14.0) (- y-fm 0.1))
  (dl-leader-bm (+ x-toe 19.5) (+ y-fm 4.0) 2.9 "f4a" (+ x-toe 21.0) (+ y-fm 4.2))
  (dl-leader-bm (- x-s1  11.5) (+ y-ft 9.5) 2.7 "f3"  (+ x-toe 29.0) (- y-ft 3.0))

  (dl-bm (+ x-s2 52.0) (+ y-ft 3.5) 2.7 "f4")
  (dl-text "BAR_LABELS" (+ x-s2 56.5) (+ y-ft 3.5) 2.0 "+" 0.0 1 2 0.85)
  (dl-leader-bm (+ x-s2 61.5) (+ y-ft 3.5) 2.9 "f4a" (+ x-s2 42.0) (- y-ft 6.8))

  (dl-bm (+ x-toe 22.0) (- yfb 9.5) 2.7 "f2")
  (dl-text "BAR_LABELS" (+ x-toe 26.5) (- yfb 9.5) 2.0 "+" 0.0 1 2 0.85)
  (dl-leader-bm (+ x-toe 31.5) (- yfb 9.5) 2.9 "f2a" (+ x-toe 31.5) yb2)

  (dl-leader-bm (+ x-s1 11.0) (- yfb 12.5) 2.7 "f1"  (+ x-s1 11.0) (+ yb1 0.55))
  (dl-leader-bm (+ x-s2 20.0) (- yfb  8.5) 2.9 "f2a" (+ x-s2 4.0)  yb2)
  (dl-leader-bm (+ x-s2 36.0) (- yfb  8.5) 2.7 "f7"  (+ x-s2 26.0) (+ yb1 3.0))
  (dl-leader-bm (+ x-s2 54.0) (- yfb  8.5) 2.7 "f2"  (+ x-s2 54.0) yb1)
)

(defun dl-draw-abut-shaft-rf-sec-aa (x-s1 x-s2 y-ft)
  (setq y-cb 524.0
        y-ct 532.0
        y-dt 568.0)

  ;; Shaft solid walls + Cap/Dirt-wall dashed upper reference outline (Detail-'1')
  (dl-line "CONCRETE" x-s1 y-ft x-s1 y-cb)
  (dl-line "CONCRETE" x-s2 y-ft x-s2 y-cb)
  (dl-poly "CONCRETE_HIDDEN"
    (list
      (list x-s1 y-cb)
      (list (- x-s1 1.4) y-cb)
      (list (- x-s1 1.4) y-ct)
      (list (+ x-s2 6.0) y-ct)
      (list (+ x-s2 6.0) y-dt)
      (list (+ x-s2 10.0) y-dt)
      (list (+ x-s2 10.0) (- y-dt 4.0))
      (list (+ x-s2 14.0) (- y-dt 4.0))
      (list (+ x-s2 14.0) (- y-dt 9.0))
      (list (+ x-s2 10.0) (- y-dt 13.0))
      (list (+ x-s2 10.0) y-cb)
      (list x-s2 y-cb)
    )
    nil
  )
  ;; Detail-'1' dashed box + callout bubble
  (dl-rect "CONCRETE_HIDDEN" (- x-s1 4.0) (- y-cb 4.0) (+ x-s2 16.5) (+ y-dt 2.5))
  (dl-circle "VIEW_TITLES" (- x-s1 16.0) (- y-cb 2.0) 4.6)
  (dl-line "VIEW_TITLES" (- x-s1 20.6) (- y-cb 2.0) (- x-s1 11.4) (- y-cb 2.0))
  (dl-text "VIEW_TITLES" (- x-s1 16.0) (- y-cb 0.2) 2.3 "'1'" 0.0 1 2 0.85)
  (dl-text "VIEW_TITLES" (- x-s1 16.0) (- y-cb 3.8) 2.0 "-"   0.0 1 2 0.85)
  (dl-line "VIEW_TITLES" (- x-s1 11.4) (- y-cb 2.0) (- x-s1 4.0) (- y-cb 4.0))

  ;; Vertical shaft bars: s1b (front face), s2 (center/end), s1 (earth 1st layer), s1a (earth 2nd layer curtailed)
  (setq xs-f  (+ x-s1 1.2)
        xs-m  (* 0.5 (+ x-s1 x-s2))
        xs-e2 (- x-s2 2.4)
        xs-e1 (- x-s2 1.1)
        yb-s  (- y-ft 24.5))

  ;; s1b front bar
  (dl-poly "REBAR_MAIN" (list (list (- xs-f 4.0) yb-s) (list xs-f yb-s) (list xs-f (+ y-cb 6.2)) (list (+ xs-f 4.0) (+ y-cb 6.2))) nil)
  ;; s2 end vertical bar
  (dl-poly "REBAR_WEB_SKIN" (list (list (+ xs-m 3.5) (+ yb-s 1.0)) (list xs-m (+ yb-s 1.0)) (list xs-m (+ y-cb 5.2)) (list (+ xs-m 3.5) (+ y-cb 5.2))) nil)
  ;; s1 earth 1st layer
  (dl-poly "REBAR_MAIN" (list (list (- xs-e1 5.0) yb-s) (list xs-e1 yb-s) (list xs-e1 (+ y-cb 6.2)) (list (+ xs-e1 5.0) (+ y-cb 6.2))) nil)
  ;; s1a earth 2nd layer curtailed at mid-height
  (dl-poly "REBAR_WEB_SKIN" (list (list (- xs-e2 4.8) (+ yb-s 0.8)) (list xs-e2 (+ yb-s 0.8)) (list xs-e2 (+ y-ft 64.0)) (list (- xs-e2 1.6) (+ y-ft 66.2))) nil)

  ;; Horizontal binders s3a / s3 dots + s4 cross links + 32 dia @1000 spacers
  (setq ys (+ y-ft 5.0) k 0)
  (while (< ys (- y-cb 3.0))
    (dl-dot xs-f  ys 0.34)
    (dl-dot xs-e1 ys 0.34)
    (if (= (rem k 3) 0)
      (dl-line "REBAR_STIRRUP" xs-f ys xs-e1 ys)
    )
    (setq ys (+ ys 7.2) k (1+ k))
  )
  (foreach ysp (list (+ y-ft 28.0) (+ y-ft 58.0))
    (dl-circle "BAR_LABELS" xs-m ysp 0.90)
  )

  ;; Section B-B cut marker placed cleanly at y-ft+34 (clear of f3 & 500 dim!) + right L-tick
  (setq y-secb (+ y-ft 34.0))
  (dl-sec-flag-circle (- x-s1 16.0) y-secb 4.6 "B" 90.0)
  (dl-ltype-line "SECTION_CENTER" "CENTER" (- x-s1 11.4) y-secb (+ x-s2 6.5) y-secb)
  (dl-solid3 "SECTION_CENTER" (+ x-s2 6.5) (+ y-secb 3.2) (+ x-s2 5.4) y-secb (+ x-s2 6.5) y-secb)
  (dl-line "SECTION_CENTER" (+ x-s2 4.0) y-secb (+ x-s2 6.5) y-secb)

  ;; Shaft Bar-Mark Callouts (s1, s1a, s1b, s2, s3, s3a, s4, spacer)
  (dl-orth-bm (+ x-s2 14.5) 510.0 2.7 "s1"  (+ x-s2 6.0) 510.0 xs-e1 510.0)
  (dl-orth-bm (+ x-s2 14.5) 500.0 2.9 "s1a" (+ x-s2 6.0) 500.0 xs-e2 500.0)
  (dl-orth-bm (+ x-s2 14.5) 490.0 2.7 "s2"  (+ x-s2 6.0) 490.0 xs-m  490.0)
  (dl-orth-bm (- x-s1 12.5) 494.0 2.9 "s1b" (- x-s1 5.0) 494.0 xs-f  494.0)
  (dl-orth-bm (- x-s1 12.5) 476.0 2.7 "s4"  (- x-s1 5.0) 476.0 xs-m  476.0)
  (dl-orth-bm (- x-s1 12.5) 460.0 2.9 "s3a" (- x-s1 5.0) 460.0 xs-f  460.0)

  (dl-poly "TEXT_LABELS" (list (list xs-m (+ y-ft 58.0)) (list (+ x-s2 18.0) (+ y-ft 58.0))) nil)
  (dl-text "TEXT_LABELS" (+ x-s2 19.0) (+ y-ft 58.5) 1.85 "32%%c @1000" 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" (+ x-s2 19.0) (+ y-ft 55.6) 1.85 "C/C SPACER"  0.0 0 0 0.82)

  (dl-bm (+ x-s2 14.5) 468.0 2.7 "s1")
  (dl-text "BAR_LABELS" (+ x-s2 14.5) 463.5 1.9 "+" 0.0 1 2 0.85)
  (dl-bm (+ x-s2 14.5) 459.0 2.9 "s1a")
  (dl-line "BAR_LABELS" (+ x-s2 11.6) 468.0 xs-e1 468.0)
  (dl-orth-bm (+ x-s2 14.5) 446.0 2.7 "s3" (+ x-s2 6.0) 446.0 xs-e1 446.0)

  (dl-title-bubble 136.0 356.0 3.1 "SECTION A-A" "(SCALE-1:75)")
)

;; ============================================================================
;; 3. PLAN OF ABUTMENT FOOTING REINFORCEMENT (SCALE 1:75)
;; ============================================================================

(defun dl-draw-raft-footing-rf-plan ()
  (setq x0   58.0
        x-s1 (+ x0 (/ 2500.0 75.0))
        x-s2 (+ x-s1 (/ 1000.0 75.0))
        x1   (+ x-s2 (/ 9000.0 75.0))
        y0   102.0
        y1   318.0
        ym   (* 0.5 (+ y0 y1))
        cov  1.3)

  ;; Concrete outline + Central horizontal break band + Hidden shaft/return wall lines
  (dl-rect "CONCRETE" x0 y0 x1 y1)
  (dl-break-h "CONCRETE_HIDDEN" (- x0 2.0) (+ x1 2.0) (+ ym 3.0))
  (dl-break-h "CONCRETE_HIDDEN" (- x0 2.0) (+ x1 2.0) (- ym 3.0))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" x-s1 y0 x-s1 y1)
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" x-s2 y0 x-s2 y1)
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" x-s2 (- y1 6.7) x1 (- y1 6.7))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" x-s2 (+ y0 6.7) x1 (+ y0 6.7))
  ;; 300x300 inner return-wall haunch dashed ticks
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" x-s2 (- y1 10.7) (+ x-s2 4.0) (- y1 6.7))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" x-s2 (+ y0 10.7) (+ x-s2 4.0) (+ y0 6.7))

  ;; Traffic direction header + Section A flag
  (dl-text "VIEW_TITLES" 140.0 (+ y1 20.0) 2.6 "TRAFFIC DIRECTION" 0.0 1 2 0.88)
  (dl-arrow "VIEW_TITLES" 112.0 (+ y1 20.0) 103.0 (+ y1 20.0) 3.6 1.8)
  (dl-arrow "VIEW_TITLES" 168.0 (+ y1 20.0) 177.0 (+ y1 20.0) 3.6 1.8)
  (dl-sec-flag-circle (- x0 16.0) (+ y0 24.0) 4.8 "A" 90.0)

  ;; Representative transverse bars: f2 (full solid), f2a (curtailed solid), f4 (full dashed), f4a (curtailed dashed)
  (setq x-curt2 (+ x-s2 (/ 500.0 75.0))
        x-curt4 (- x-s1 (/ 500.0 75.0)))
  (dl-line "REBAR_MAIN" (+ x0 cov) (- y1 34.0) (- x1 cov) (- y1 34.0))
  (dl-dot (+ x0 cov) (- y1 34.0) 0.55)
  (dl-dot (- x1 cov) (- y1 34.0) 0.55)

  (dl-line "REBAR_WEB_SKIN" (+ x0 cov) (- y1 52.0) x-curt2 (- y1 52.0))
  (dl-dot (+ x0 cov) (- y1 52.0) 0.55)
  (dl-line "REBAR_WEB_SKIN" x-curt2 (- y1 52.0) (- x-curt2 1.4) (- y1 50.4))

  (dl-ltype-line "REBAR_HIDDEN" "DASHED" (+ x0 cov) (- y1 70.0) (- x1 cov) (- y1 70.0))
  (dl-dot (+ x0 cov) (- y1 70.0) 0.55)
  (dl-dot (- x1 cov) (- y1 70.0) 0.55)

  (dl-ltype-line "REBAR_HIDDEN" "DASHED" x-curt4 (- y1 88.0) (- x1 32.0) (- y1 88.0))
  (dl-line "REBAR_HIDDEN" x-curt4 (- y1 88.0) (+ x-curt4 1.4) (- y1 86.4))

  ;; Curtailed 500 (TYP.) dimensions (cleanly offset from longitudinal bars)
  (dl-dim-h "GFC_DIM_75" x-s2 x-curt2 (- y1 52.0) (- y1 52.0) (- y1 44.5) "")
  (dl-text "TEXT_LABELS" (+ x-curt2 2.2) (- y1 45.0) 1.85 "(TYP.)" 0.0 0 0 0.82)
  (dl-dim-h "GFC_DIM_75" x-curt4 x-s1 (- y1 88.0) (- y1 88.0) (- y1 80.5) "")
  (dl-text "TEXT_LABELS" (- x-curt4 12.5) (- y1 81.0) 1.85 "(TYP.)" 0.0 0 0 0.82)

  ;; Representative longitudinal bars: f1 (solid) & f3 (dashed) with bar-end dots + perimeter U-bars f5 & f6
  (foreach xln (list (+ x0 15.0) (+ x-s2 30.0) (+ x-s2 68.0) (+ x-s2 98.0))
    (dl-line "REBAR_MAIN" xln (+ y0 cov) xln (- ym 3.0))
    (dl-line "REBAR_MAIN" xln (+ ym 3.0) xln (- y1 cov))
    (dl-dot xln (+ y0 cov) 0.52)
    (dl-dot xln (- y1 cov) 0.52)
  )
  (foreach xds (list (+ x0 8.0) (+ x-s1 6.7) (+ x-s2 48.0) (+ x-s2 84.0))
    (dl-ltype-line "REBAR_HIDDEN" "DASHED" xds (+ y0 cov) xds (- ym 3.0))
    (dl-ltype-line "REBAR_HIDDEN" "DASHED" xds (+ ym 3.0) xds (- y1 cov))
    (dl-dot xds (+ y0 cov) 0.52)
    (dl-dot xds (- y1 cov) 0.52)
  )
  ;; Perimeter side/end bars f5, f6 + 45-deg corner diagonal hairpins for f6
  (dl-rect "REBAR_STIRRUP" (+ x0 2.6) (+ y0 2.6) (- x1 2.6) (- y1 2.6))
  (dl-line "REBAR_STIRRUP" (+ x0 2.6) (- y1 10.5) (+ x0 10.5) (- y1 2.6))
  (dl-line "REBAR_STIRRUP" (- x1 10.5) (- y1 2.6) (- x1 2.6) (- y1 10.5))
  (dl-line "REBAR_STIRRUP" (+ x0 2.6) (+ y0 10.5) (+ x0 10.5) (+ y0 2.6))
  (dl-line "REBAR_STIRRUP" (- x1 10.5) (+ y0 2.6) (- x1 2.6) (+ y0 10.5))

  ;; Plan Bar-Mark Bubbles around perimeter (f1, f2, f2a, f3, f4, f4a, f5, f6)
  (dl-orth-bm (+ x0 4.0)    (+ y1 11.0) 2.7 "f5"  (+ x0 4.0)    (- y1 2.6)  (+ x0 2.6)  (- y1 8.0))
  (dl-orth-bm (+ x0 24.0)   (+ y1 11.0) 2.9 "f2a" (+ x0 24.0)   (- y1 52.0) (+ x0 28.0) (- y1 52.0))
  (dl-orth-bm (+ x0 58.0)   (+ y1 11.0) 2.7 "f6"  (+ x0 58.0)   (- y1 2.6)  (+ x0 62.0) (- y1 2.6))
  (dl-orth-bm (+ x-s2 18.0) (+ y1 11.0) 2.9 "f4a" (+ x-s2 18.0) (- y1 88.0) (+ x-s2 22.0) (- y1 88.0))
  (dl-orth-bm (+ x-s2 32.0) (+ y1 11.0) 2.7 "f4"  (+ x-s2 32.0) (- y1 70.0) (+ x-s2 36.0) (- y1 70.0))
  (dl-orth-bm (+ x-s2 48.0) (+ y1 11.0) 2.7 "f2"  (+ x-s2 48.0) (- y1 34.0) (+ x-s2 52.0) (- y1 34.0))
  (dl-orth-bm (- x1 6.0)    (+ y1 11.0) 2.7 "f5"  (- x1 6.0)    (- y1 2.6)  (- x1 2.6)  (- y1 8.0))

  (dl-leader-bm (- x0 10.0) (- y1 14.0) 2.7 "f6" (+ x0 6.5) (- y1 6.5))
  (dl-leader-bm (+ x1 10.0) (- y1 14.0) 2.7 "f6" (- x1 6.5) (- y1 6.5))
  (dl-leader-bm (- x0 10.0) (+ ym 28.0) 2.7 "f5" (+ x0 2.6) (+ ym 28.0))
  (dl-leader-bm (+ x1 10.0) (+ ym 28.0) 2.7 "f5" (- x1 2.6) (+ ym 28.0))

  (dl-leader-bm (+ x1 10.0) (- ym 24.0) 2.7 "f3" (+ x-s2 84.0) (- ym 24.0))
  (dl-leader-bm (+ x1 10.0) (- ym 44.0) 2.7 "f1" (+ x-s2 98.0) (- ym 44.0))
  (dl-leader-bm (- x0 10.0) (+ y0 14.0) 2.7 "f6" (+ x0 6.5) (+ y0 6.5))
  (dl-leader-bm (+ x1 10.0) (+ y0 14.0) 2.7 "f6" (- x1 6.5) (+ y0 6.5))
  (dl-leader-bm (+ x0 16.0) (- y0 8.5)  2.7 "f5" (+ x0 2.6) (+ y0 8.0))
  (dl-leader-bm (+ x0 82.0) (- y0 8.5)  2.7 "f6" (+ x0 82.0) (+ y0 2.6))
  (dl-leader-bm (- x1 16.0) (- y0 8.5)  2.7 "f5" (- x1 2.6) (+ y0 8.0))

  (dl-title-bubble 140.0 82.5 2.95 "PLAN OF ABUTMENT FOOTING" "")
  (dl-text "TEXT_LABELS" 95.0 78.0 1.85 "(SHOWING FOOTING REINFORCEMENT)" 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" 95.0 74.8 1.85 "(SHEAR LINKS ARE NOT SHOWN FOR CLARITY)" 0.0 0 0 0.82)
  (dl-text "VIEW_TITLES" 108.0 71.2 2.10 "(SCALE-1:75)" 0.0 0 0 0.84)
)

;; ============================================================================
;; 4. SECTION H-H (CAP 1:50), SECTION B-B (SHAFT 1:50), CAP PLAN & DETAIL-'1' (1:25)
;; ============================================================================

(defun dl-draw-abut-cap-rf-sec-hh ()
  ;; Longitudinal elevation of Abutment Cap cage (Scale 1:50, 600mm -> 12.0mm)
  (setq x0 250.0 x1 464.0 xm 360.0 y0 532.0 y1 544.0)
  (dl-rect "CONCRETE" x0 y0 x1 y1)
  (dl-break-v "CONCRETE_HIDDEN" xm (- y0 2.0) (+ y1 2.0))

  ;; End stirrup verticals + Top c1, Bottom c2, Intermediate 3 rows c3/c4 + end dots
  (dl-rect "REBAR_STIRRUP" (+ x0 1.0) (+ y0 1.0) (- x1 1.0) (- y1 1.0))
  (foreach xv-st '(252.8 255.6 458.4 461.2)
    (dl-line "REBAR_STIRRUP" xv-st (+ y0 1.0) xv-st (- y1 1.0))
  )
  (dl-poly "REBAR_MAIN" (list (list (+ x0 1.2) (- y1 6.0)) (list (+ x0 1.2) (- y1 1.3)) (list (- x1 1.2) (- y1 1.3)) (list (- x1 1.2) (- y1 6.0))) nil)
  (dl-poly "REBAR_MAIN" (list (list (+ x0 1.8) (+ y0 6.0)) (list (+ x0 1.8) (+ y0 1.3)) (list (- x1 1.8) (+ y0 1.3)) (list (- x1 1.8) (+ y0 6.0))) nil)
  (foreach ym3 '(534.6 536.8 539.2 541.4)
    (dl-line "REBAR_MAIN" (+ x0 1.2) ym3 (- x1 1.2) ym3)
    (dl-dot (+ x0 2.0) ym3 0.38)
    (dl-dot (- x1 2.0) ym3 0.38)
  )

  ;; c5 stirrup spacing line across top + callouts
  (dl-line "BAR_LABELS" (+ x0 2.0) (+ y1 24.0) (- x1 2.0) (+ y1 24.0))
  (dl-arrow "BAR_LABELS" (+ x0 8.0) (+ y1 24.0) (+ x0 2.0) (+ y1 24.0) 1.6 0.55)
  (dl-arrow "BAR_LABELS" (- x1 8.0) (+ y1 24.0) (- x1 2.0) (+ y1 24.0) 1.6 0.55)
  (dl-line "BAR_LABELS" (+ x0 2.0) y1 (+ x0 2.0) (+ y1 25.5))
  (dl-line "BAR_LABELS" (- x1 2.0) y1 (- x1 2.0) (+ y1 25.5))
  (dl-bm 372.0 (+ y1 29.0) 2.7 "c5")

  (dl-bm 322.0 (+ y1 12.0) 2.7 "c3")
  (dl-text "BAR_LABELS" 327.0 (+ y1 12.0) 2.2 "/" 0.0 1 2 0.85)
  (dl-bm 332.0 (+ y1 12.0) 2.7 "c4")
  (dl-poly "BAR_LABELS" (list (list 319.3 (+ y1 12.0)) (list 312.0 (+ y1 12.0)) (list 312.0 534.6)) nil)
  (foreach ym3 '(534.6 536.8 539.2)
    (dl-dot-on "BAR_LABELS" 312.0 ym3 0.42)
  )

  (dl-orth-bm 420.0 (+ y1 12.0) 2.7 "c1" 412.0 (+ y1 12.0) 412.0 (- y1 1.3))
  (dl-orth-bm 352.0 (- y0 8.5)  2.7 "c2" 344.0 (- y0 8.5)  344.0 (+ y0 1.3))

  (dl-title-bubble 395.0 518.0 3.0 "SECTION H-H" "(SCALE-1:50)")
)

(defun dl-draw-abut-shaft-rf-sec-bb ()
  ;; Horizontal cross-section of 1000mm Shaft (Scale 1:50: 1000/50 = 20.0mm), clean vertical buffer above Cap Plan
  (setq x0 278.0 x1 298.0 y0 380.0 y1 480.0)
  (dl-rect "CONCRETE" x0 y0 x1 y1)
  (dl-rect "REBAR_MAIN" (+ x0 1.1) (+ y0 1.1) (- x1 1.1) (- y1 1.1))

  ;; Vertical bars as dots: left s1b (1 row), right s1 (1st layer) + s1a (2nd layer), ends s2 + hooked s4 cross-links
  (setq yd (+ y0 2.4) row 0)
  (while (<= yd (- y1 2.2))
    (dl-dot (+ x0 1.8) yd 0.42)
    (dl-dot (- x1 1.8) yd 0.42)
    (dl-dot (- x1 3.4) yd 0.38)
    (if (= (rem row 2) 0)
      (dl-poly "REBAR_STIRRUP"
        (list (list (+ x0 2.5) (- yd 0.6)) (list (+ x0 1.5) yd) (list (- x1 1.5) yd) (list (- x1 2.5) (- yd 0.6)))
        nil)
    )
    (setq yd (+ yd 4.0) row (1+ row))
  )
  (foreach xd '(282.0 286.0 290.0 294.0)
    (dl-dot xd (+ y0 1.8) 0.38)
    (dl-dot xd (- y1 1.8) 0.38)
  )
  ;; Centerline spacers (32 dia @1000) with crosshair ticks
  (foreach ysp '(400.0 424.0 448.0 468.0)
    (dl-circle "BAR_LABELS" 288.0 ysp 0.90)
    (dl-line "BAR_LABELS" 286.7 ysp 289.3 ysp)
    (dl-line "BAR_LABELS" 288.0 (- ysp 1.3) 288.0 (+ ysp 1.3))
  )

  ;; 200mm (4.0mm @ 1:50) s2 channel spacing at top & bottom
  (dl-dim-h "GFC_DIM_50" 286.0 290.0 y1 y1 (+ y1 6.5) "")
  (dl-bm 288.0 (+ y1 14.5) 2.7 "s2")
  (dl-dim-h "GFC_DIM_50" 286.0 290.0 y0 y0 (- y0 6.5) "")
  (dl-bm 288.0 (- y0 13.5) 2.7 "s2")

  ;; Left & right bar callouts
  (dl-orth-bm 262.0 438.0 2.9 "s3a" 269.0 438.0 (+ x0 1.1) 438.0)
  (dl-orth-bm 262.0 422.0 2.9 "s1b" 269.0 422.0 (+ x0 1.8) 422.0)
  (dl-orth-bm 262.0 408.0 2.7 "s4"  269.0 408.0 286.0      408.0)

  (dl-orth-bm 308.0 438.0 2.7 "s3"  303.0 438.0 (- x1 1.1) 438.0)
  (dl-text "TEXT_LABELS" 301.5 426.0 1.80 "32%%c @1000" 0.0 0 0 0.80)
  (dl-text "TEXT_LABELS" 301.5 423.2 1.80 "C/C SPACER"  0.0 0 0 0.80)

  ;; Right range line for 1st LAYER (s1) & 2nd LAYER (s1a)
  (dl-line "BAR_LABELS" 326.0 (+ y0 2.0) 326.0 (- y1 2.0))
  (dl-line "BAR_LABELS" x1 y1 327.5 y1)
  (dl-line "BAR_LABELS" x1 y0 327.5 y0)
  (dl-text "TEXT_LABELS" 330.0 444.0 1.85 "1st LAYER" 0.0 0 0 0.82)
  (dl-bm 336.0 438.0 2.7 "s1")
  (dl-bm 336.0 429.0 2.9 "s1a")
  (dl-text "TEXT_LABELS" 330.0 422.5 1.85 "2nd LAYER" 0.0 0 0 0.82)

  (dl-title-bubble 288.0 354.0 3.0 "SECTION B-B" "(SCALE-1:50)")
)

(defun dl-draw-abut-cap-rf-plan ()
  ;; Plan of Abutment Cap (Scale 1:25)
  (setq x0 250.0 x1 316.0 y0 96.0 y1 304.0 ym 202.0)
  (dl-rect "CONCRETE" x0 y0 x1 y1)
  (dl-break-h "CONCRETE_HIDDEN" (- x0 2.0) (+ x1 2.0) (+ ym 2.5))
  (dl-break-h "CONCRETE_HIDDEN" (- x0 2.0) (+ x1 2.0) (- ym 2.5))

  ;; Longitudinal bars c1 (solid), c2 (dashed), side bars c3, c4, transverse stirrups c5
  (dl-rect "REBAR_STIRRUP" (+ x0 2.0) (+ y0 2.0) (- x1 2.0) (- y1 2.0))
  (foreach xl '(268.0 283.0 298.0)
    (dl-line "REBAR_MAIN" xl (+ y0 2.0) xl (- ym 2.5))
    (dl-line "REBAR_MAIN" xl (+ ym 2.5) xl (- y1 2.0))
    (dl-dot xl (+ y0 2.0) 0.50)
    (dl-dot xl (- y1 2.0) 0.50)
  )
  (foreach xds '(275.5 290.5)
    (dl-ltype-line "REBAR_HIDDEN" "DASHED" xds (+ y0 2.0) xds (- ym 2.5))
    (dl-ltype-line "REBAR_HIDDEN" "DASHED" xds (+ ym 2.5) xds (- y1 2.0))
    (dl-dot xds (+ y0 2.0) 0.50)
    (dl-dot xds (- y1 2.0) 0.50)
  )
  (foreach yt '(135.0 165.0 235.0 265.0)
    (dl-line "REBAR_STIRRUP" (+ x0 2.0) yt (- x1 2.0) yt)
    (dl-dot (+ x0 2.0) yt 0.48)
    (dl-dot (- x1 2.0) yt 0.48)
  )

  ;; 200mm (8.0mm @ 1:25) stirrup/bar pitch at top & bottom + Section H flag
  (dl-dim-h "GFC_DIM_25" 283.0 291.0 y1 y1 (+ y1 5.5) "")
  (dl-dim-h "GFC_DIM_25" 283.0 291.0 y0 y0 (- y0 5.5) "")
  (dl-sec-flag-circle 302.0 (+ y1 14.0) 4.4 "H" 180.0)

  ;; Bar-Mark Callouts (c1..c5)
  (dl-orth-bm 254.0 (+ y1 11.0) 2.7 "c5" 260.0 (+ y1 11.0) 260.0 (- y1 2.0))
  (dl-orth-bm (+ x1 9.0) 280.0 2.7 "c4" (+ x1 4.5) 280.0 (- x1 2.0) 280.0)
  (dl-orth-bm (- x0 7.8) 220.0 2.7 "c2" (- x0 3.8) 220.0 275.5 220.0)
  (dl-orth-bm (- x0 7.8) 178.0 2.7 "c3" (- x0 3.8) 178.0 (+ x0 2.0) 178.0)
  (dl-orth-bm (- x0 7.8) 142.0 2.7 "c1" (- x0 3.8) 142.0 283.0 142.0)

  (dl-title-bubble 288.0 81.5 2.85 "PLAN SHOWING REINF." "")
  (dl-text "VIEW_TITLES" 288.0 76.5 2.85 "DETAIL OF ABUTMENT CAP" 0.0 1 0 0.86)
  (dl-line "VIEW_TITLES" 250.0 75.5 326.0 75.5)
  (dl-text "VIEW_TITLES" 268.0 72.0 2.05 "(SCALE-1:25)" 0.0 0 0 0.84)
)

(defun dl-draw-abut-cap-and-dirt-wall-detail1 ()
  ;; DETAIL-'1' (Scale 1:25): High-detail cross-section of Cap + Dirt Wall + Approach Corbel Bracket
  (setq x-cf  392.0
        x-s1  396.0
        x-s2  436.0
        x-dw1 452.0
        x-dw2 464.0
        x-br  476.0
        y-sb  102.0
        y-cb  136.0
        y-ct  160.0
        y-b3  228.0
        y-b2  240.0
        y-b1  252.0
        y-dt  264.0)

  ;; Dashed Shaft below + Dashed Pedestal above + Solid Cap, Dirt Wall & Approach Bracket
  (dl-line "CONCRETE" x-s1 y-sb x-s1 y-cb)
  (dl-line "CONCRETE" x-s2 y-sb x-s2 y-cb)
  (dl-break-h "CONCRETE_HIDDEN" (- x-s1 3.0) (+ x-s2 3.0) y-sb)
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (+ x-s1 2.2) y-sb (+ x-s1 2.2) (+ y-cb 18.0))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (- x-s2 2.2) y-sb (- x-s2 2.2) (+ y-cb 18.0))

  ;; Dashed Bearing Pedestal cage on top of cap
  (dl-poly "CONCRETE_HIDDEN" (list (list 404.0 y-ct) (list 404.0 182.0) (list 440.0 182.0) (list 440.0 y-ct)) nil)
  (dl-poly "REBAR_HIDDEN" (list (list 406.0 (- y-ct 10.0)) (list 406.0 180.0) (list 438.0 180.0) (list 438.0 (- y-ct 10.0))) nil)

  ;; Concrete outline of Cap + Dirt Wall + Corbel Bracket
  (dl-poly "CONCRETE"
    (list
      (list x-cf  y-cb)
      (list x-dw2 y-cb)
      (list x-dw2 y-b3)
      (list x-br  y-b2)
      (list x-br  y-b1)
      (list x-dw2 y-b1)
      (list x-dw2 y-dt)
      (list x-dw1 y-dt)
      (list x-dw1 y-ct)
      (list x-cf  y-ct)
    )
    T
  )

  ;; Cap cage: 8-legged stirrups c5 (4 closed 2-leg loops across width) + c1(13), c2(13), c3(3), c4(3)
  (dl-rect "REBAR_STIRRUP" (+ x-cf 1.8) (+ y-cb 1.8) (- x-dw2 1.8) (- y-ct 1.8))
  (foreach xs '(409.0 425.0 441.0 451.0)
    (dl-line "REBAR_STIRRUP" xs (+ y-cb 1.8) xs (- y-ct 1.8))
  )
  (setq xc-dot (+ x-cf 2.8))
  (while (<= xc-dot (- x-dw2 2.5))
    (dl-dot xc-dot (- y-ct 2.5) 0.48)
    (dl-dot xc-dot (+ y-cb 2.5) 0.48)
    (setq xc-dot (+ xc-dot 5.6))
  )
  (foreach yc-s '(142.0 148.0 154.0)
    (dl-dot (+ x-cf 2.6)  yc-s 0.48)
    (dl-dot (- x-dw2 2.6) yc-s 0.48)
  )

  ;; Dirt Wall & Approach Corbel cage (d1..d8 â€” 100% 1:1 parity with DIRT WALL schedule!)
  (dl-poly "REBAR_MAIN" (list (list (- x-dw2 8.0) (+ y-cb 3.2)) (list (- x-dw2 1.8) (+ y-cb 3.2)) (list (- x-dw2 1.8) (- y-dt 1.8)) (list (+ x-dw1 1.8) (- y-dt 1.8))) nil)
  (dl-poly "REBAR_MAIN" (list (list (+ x-dw1 6.0) (+ y-ct 1.8)) (list (+ x-dw1 1.8) (+ y-ct 1.8)) (list (+ x-dw1 1.8) (- y-dt 1.8))) nil)

  ;; d6 horizontal closed stirrups in bracket + d8 diagonal haunch loop + d7 5 bracket dots + d5 3 crown dots
  (foreach yb-st '(235.0 242.5 249.5)
    (dl-line "REBAR_STIRRUP" (+ x-dw1 1.8) yb-st (- x-br 1.8) yb-st)
  )
  (dl-poly "REBAR_MAIN"
    (list
      (list (+ x-dw1 1.8) 216.0)
      (list (- x-br 1.8)  (- y-b2 0.8))
      (list (- x-br 1.8)  (- y-b1 1.8))
      (list (+ x-dw1 1.8) (- y-b1 1.8))
    )
    nil
  )
  ;; d5 3 top dots
  (foreach xd5 (list (+ x-dw1 2.8) (* 0.5 (+ x-dw1 x-dw2)) (- x-dw2 2.8))
    (dl-dot xd5 (- y-dt 2.6) 0.48)
  )
  ;; d7 5 bracket dots (all strictly inside corbel concrete cover)
  (dl-dot (- x-br 2.8) (- y-b1 2.8) 0.48)
  (dl-dot (- x-br 2.8) (+ y-b2 1.4) 0.48)
  (dl-dot (- x-dw2 1.0) (- y-b1 2.8) 0.48)
  (dl-dot (+ x-dw2 4.0) (+ y-b3 6.2) 0.48)
  (dl-dot (- x-dw2 1.0) (+ y-b3 2.0) 0.48)

  ;; d3 & d4 horizontal dots along dirt wall faces
  (setq yd-w 166.0)
  (while (< yd-w 258.0)
    (dl-dot (+ x-dw1 2.5) yd-w 0.38)
    (dl-dot (- x-dw2 2.5) yd-w 0.38)
    (setq yd-w (+ yd-w 7.5))
  )

  ;; All Detail-'1' Bar-Mark Callouts (c1..c5, d1..d8 â€” ZERO orphan "8b"!)
  (dl-orth-bm 444.0 272.0 2.7 "d5" 458.0 272.0 458.0 (- y-dt 2.6))
  (dl-orth-bm 438.0 256.0 2.7 "d6" 456.0 256.0 456.0 242.5)
  (dl-leader-bm 488.0 245.0 2.7 "d7" (- x-br 2.8) (- y-b1 2.8))
  (dl-leader-bm 488.0 220.0 2.7 "d8" (- x-br 5.0) (- y-b2 4.5))
  (dl-orth-bm 502.0 212.0 2.7 "d3" 494.0 212.0 (- x-dw2 2.5) 212.0)
  (dl-orth-bm 488.0 196.0 2.7 "d1" 476.0 196.0 (- x-dw2 1.8) 196.0)
  (dl-orth-bm 424.0 232.0 2.7 "d4" 434.0 232.0 (+ x-dw1 2.5) 232.0)
  (dl-orth-bm 438.0 210.0 2.7 "d8" 448.0 210.0 (+ x-dw1 1.8) 216.0)
  (dl-orth-bm 438.0 196.0 2.7 "d2" 448.0 196.0 (+ x-dw1 1.8) 196.0)

  (dl-orth-bm 368.0 170.0 2.7 "c1" 398.0 170.0 398.0 (- y-ct 2.5))
  (dl-orth-bm 378.0 148.0 2.7 "c3" 386.0 148.0 (+ x-cf 2.6) 148.0)
  (dl-orth-bm 478.0 148.0 2.7 "c4" 470.0 148.0 (- x-dw2 2.6) 148.0)
  (dl-orth-bm 412.0 124.0 2.7 "c5" 418.0 124.0 425.0 140.0)
  (dl-orth-bm 472.0 116.0 2.7 "c2" 454.0 116.0 454.0 (+ y-cb 2.5))

  (dl-text "TEXT_LABELS" 366.0 196.5 1.85 "BEARING PEDESTAL REINF." 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" 366.0 193.5 1.85 "REFER SEPARATE DETAIL"   0.0 0 0 0.82)
  (dl-poly "TEXT_LABELS" (list (list 418.0 195.5) (list 426.0 195.5) (list 426.0 182.0)) nil)
  (dl-arrow "TEXT_LABELS" 426.0 186.0 426.0 182.0 1.5 0.52)

  (dl-text "TEXT_LABELS" 368.0 108.0 1.85 "ABUTMENT"     0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" 368.0 105.0 1.85 "SHAFT REINF." 0.0 0 0 0.82)
  (dl-line "TEXT_LABELS" 392.0 108.0 (+ x-s1 2.2) 108.0)
  (dl-arrow "TEXT_LABELS" 395.0 108.0 (+ x-s1 2.2) 108.0 1.5 0.52)

  (dl-title-bubble 432.0 82.5 3.0 "DETAIL-'1'" "(SCALE-1:25)")
)

;; ============================================================================
;; 5. DIRT WALL SCHEDULE, BEARING PEDESTAL DETAILS & MAIN SCHEDULE (SH-1)
;; ============================================================================

(defun dl-draw-dirt-wall-schedule ()
  ;; DIRT WALL:- Schedule (Top-Mid-Right: x = 516..664, y = 428..578) with full 4-column header
  (setq x0 516.0 x1 664.0 ytop 578.0)
  (dl-rect "SCHEDULE_GRID" x0 428.0 x1 ytop)
  (dl-line "SCHEDULE_GRID" x0 568.5 x1 568.5)
  (dl-line "SCHEDULE_GRID" x0 561.5 x1 561.5)
  (dl-text "VIEW_TITLES" (+ x0 2.5) 565.0 2.05 "DIRT WALL:-" 0.0 0 2 0.85)

  ;; Column headers: BAR MKD. | BAR DIA. | SPACING/NOS. | SHAPE
  (foreach xc '(531.0 546.0 618.0)
    (dl-line "SCHEDULE_GRID" xc 568.5 xc ytop)
  )
  (dl-line "SCHEDULE_GRID" 531.0 428.0 531.0 561.5)
  (dl-line "SCHEDULE_GRID" 546.0 493.0 546.0 561.5)
  (dl-line "SCHEDULE_GRID" 546.0 428.0 546.0 467.0)
  (dl-line "SCHEDULE_GRID" 618.0 428.0 618.0 561.5)

  (dl-text "SCHEDULE_TEXT" 523.5 575.0 1.70 "BAR"  0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 523.5 571.2 1.70 "MKD." 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 538.5 575.0 1.70 "BAR"  0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 538.5 571.2 1.70 "DIA." 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 582.0 573.2 1.85 "SPACING/NOS." 0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 641.0 573.2 1.85 "SHAPE"        0.0 1 2 0.82)

  (setq rows
    '(
      (545.5 16.0 "d1" "16" "100 C/C"       "D1")
      (529.5 16.0 "d2" "12" "100 C/C"       "D2")
      (517.5 12.0 "d3" "10" "150 C/C"       "U100")
      (505.5 12.0 "d4" "10" "150 C/C"       "U100")
      (493.0 12.5 "d5" "16" "3 NOS."        "UD300")
      (467.0 26.0 "d6" "10" "2L STIRRUP"    "D6")
      (454.5 12.5 "d7" "12" "5 NOS."        "STR")
      (428.0 26.5 "d8" "12" "100 C/C"       "D8")
    )
  )
  (foreach r rows
    (setq yb (car r) rh (cadr r) mk (caddr r) dia (cadddr r)
          sp (nth 4 r) shp (nth 5 r) ym (+ yb (* 0.5 rh)))
    (dl-line "SCHEDULE_GRID" x0 yb x1 yb)
    (dl-text "SCHEDULE_TEXT" 523.5 ym 1.90 mk  0.0 1 2 0.84)
    (if (/= mk "d6")
      (progn
        (dl-text "SCHEDULE_TEXT" 538.5 ym 1.90 dia 0.0 1 2 0.84)
        (dl-text "SCHEDULE_TEXT" 550.0 ym 1.90 sp  0.0 0 2 0.82)
      )
      (progn
        (dl-text "SCHEDULE_TEXT" 533.0 (+ yb 20.0) 1.70 "10%%c 2 LEGGED STIRRUP @ 500 C/C" 0.0 0 2 0.78)
        (dl-text "SCHEDULE_TEXT" 533.0 (+ yb 13.0) 1.70 "HORIZONTALLY"                     0.0 0 2 0.78)
        (dl-text "SCHEDULE_TEXT" 533.0 (+ yb  6.0) 1.70 "(3 LAYERS IN STAGGERED MANNER)"   0.0 0 2 0.78)
      )
    )
    ;; Vector bar shapes in column 618..664
    (cond
      ((= shp "D1")
       (dl-poly "SCHEDULE_SHAPES" (list (list 634.0 (- ym 5.0)) (list 644.0 (- ym 5.0)) (list 644.0 (+ ym 5.5)) (list 638.0 (+ ym 5.5))) nil)
       (dl-text "SCHEDULE_TEXT" 638.0 (+ ym 3.0) 1.60 "100" 0.0 1 0 0.80)
       (dl-text "SCHEDULE_TEXT" 638.0 (- ym 4.2) 1.60 "300" 0.0 1 0 0.80))
      ((= shp "D2")
       (dl-poly "SCHEDULE_SHAPES" (list (list 634.0 (- ym 5.0)) (list 641.0 (- ym 5.0)) (list 641.0 (+ ym 5.5)) (list 648.0 (+ ym 5.5))) nil)
       (dl-text "SCHEDULE_TEXT" 645.0 (+ ym 2.5) 1.60 "100" 0.0 1 0 0.80)
       (dl-text "SCHEDULE_TEXT" 636.5 (- ym 4.2) 1.60 "100" 0.0 1 0 0.80))
      ((= shp "U100")
       (dl-poly "SCHEDULE_SHAPES" (list (list 629.0 (+ ym 2.8)) (list 629.0 (- ym 2.2)) (list 653.0 (- ym 2.2)) (list 653.0 (+ ym 2.8))) nil)
       (dl-text "SCHEDULE_TEXT" 624.5 ym 1.60 "100" 0.0 1 2 0.80)
       (dl-text "SCHEDULE_TEXT" 657.5 ym 1.60 "100" 0.0 1 2 0.80))
      ((= shp "UD300")
       (dl-poly "SCHEDULE_SHAPES" (list (list 629.0 (- ym 2.8)) (list 629.0 (+ ym 2.2)) (list 653.0 (+ ym 2.2)) (list 653.0 (- ym 2.8))) nil)
       (dl-text "SCHEDULE_TEXT" 624.5 ym 1.60 "300" 0.0 1 2 0.80)
       (dl-text "SCHEDULE_TEXT" 657.5 ym 1.60 "300" 0.0 1 2 0.80))
      ((= shp "D6")
       (dl-rect "SCHEDULE_SHAPES" 631.0 (+ yb 14.5) 653.0 (+ yb 21.5))
       (dl-line "SCHEDULE_SHAPES" 653.0 (+ yb 21.5) 650.5 (+ yb 19.5))
       (dl-rect "SCHEDULE_SHAPES" 631.0 (+ yb  5.0) 653.0 (+ yb 12.0))
       (dl-line "SCHEDULE_SHAPES" 653.0 (+ yb 12.0) 650.5 (+ yb 10.0))
       (dl-text "SCHEDULE_TEXT" 625.5 ym 1.60 "500" 90.0 1 2 0.80)
       (dl-text "SCHEDULE_TEXT" 658.5 ym 1.60 "250" 90.0 1 2 0.80))
      ((= shp "STR")
       (dl-line "SCHEDULE_SHAPES" 629.0 ym 653.0 ym))
      ((= shp "D8")
       ;; Exact approach-corbel loop bar shape (150 top, vertical right leg, 45-deg sloped base, 150 hook)
       (dl-poly "SCHEDULE_SHAPES"
         (list (list 637.0 (+ ym 4.2)) (list 637.0 (+ ym 6.5)) (list 649.0 (+ ym 6.5))
               (list 649.0 (+ ym 1.5)) (list 639.0 (- ym 6.5)) (list 642.0 (- ym 6.5)))
         nil)
       (dl-text "SCHEDULE_TEXT" 632.0 (+ ym 5.2) 1.60 "150" 0.0 1 2 0.80)
       (dl-text "SCHEDULE_TEXT" 633.5 (- ym 5.2) 1.60 "150" 0.0 1 2 0.80))
    )
  )
)

(defun dl-draw-pedestal-rf-details ()
  ;; 1. PLAN SHOWING TYPICAL REINF. DETAIL OF BEARING PEDESTAL (Scale 1:25) â€” with circular bar marks p1, p2, p3!
  (setq x0 560.0 x1 598.0 y0 324.0 y1 362.0)
  (dl-rect "CONCRETE" x0 y0 x1 y1)
  (dl-rect "REBAR_STIRRUP" (+ x0 1.8) (+ y0 1.8) (- x1 1.8) (- y1 1.8))

  ;; Perimeter 32 dia U-bar legs (dots) + internal grid lines
  (foreach xp '(563.5 570.0 576.5 583.0 589.5 595.0)
    (dl-dot xp (+ y0 2.5) 0.48)
    (dl-dot xp (- y1 2.5) 0.48)
  )
  (foreach yp '(330.0 336.5 343.0 349.5 356.0)
    (dl-dot (+ x0 2.5) yp 0.48)
    (dl-dot (- x1 2.5) yp 0.48)
  )
  (foreach g '(8.0 16.0 24.0 30.0)
    (dl-line "REBAR_MAIN" (+ x0 g) (+ y0 2.5) (+ x0 g) (- y1 2.5))
    (dl-line "REBAR_MAIN" (+ x0 2.5) (+ y0 g) (- x1 2.5) (+ y0 g))
  )

  ;; Dimensions (b0+300, l0+300), Section I marker, bar marks p1, p2, p3 & L-L / T-T axes
  (dl-sec-flag-circle 566.0 (+ y1 25.0) 4.2 "I" 180.0)
  (dl-dim-h "GFC_DIM_25" x0 x1 y1 y1 (+ y1 12.5) "b0+300")
  (dl-text "TEXT_LABELS" 579.0 (+ y1 6.2) 1.80 "32%%c @ 100 C/C" 0.0 1 0 0.82)
  (dl-dim-v "GFC_DIM_25" y0 y1 x0 x0 (- x0 10.5) "l0+300")
  (dl-text "TEXT_LABELS" (- x0 4.5) 343.0 1.80 "32%%c @ 100 C/C" 90.0 1 0 0.82)

  ;; Explicit circular bar marks p1, p2, p3 on Pedestal Plan
  (dl-orth-bm 612.0 364.0 2.5 "p1" 604.0 364.0 584.0 (- y1 6.0))
  (dl-orth-bm 612.0 346.0 2.5 "p2" 604.0 346.0 (- x1 6.0) 346.0)
  (dl-leader-bm 608.0 355.0 2.5 "p3" (- x1 1.8) 355.0)
  (dl-text "TEXT_LABELS" 612.0 355.0 1.75 "10%%c @ 150 C/C" 0.0 0 2 0.80)

  ;; Orthogonal L-L and T-T axis arrows
  (dl-poly "SECTION_CENTER" (list (list (+ x1 6.0) (+ y0 18.0)) (list (+ x1 6.0) (+ y0 2.0)) (list (+ x1 22.0) (+ y0 2.0))) nil)
  (dl-arrow "SECTION_CENTER" (+ x1 6.0) (+ y0 10.0) (+ x1 6.0) (+ y0 18.0) 2.0 0.7)
  (dl-arrow "SECTION_CENTER" (+ x1 14.0) (+ y0 2.0) (+ x1 22.0) (+ y0 2.0) 2.0 0.7)
  (dl-text "TEXT_LABELS" (+ x1 4.2) (+ y0 10.0) 1.85 "T-T AXIS" 90.0 1 0 0.84)
  (dl-text "TEXT_LABELS" (+ x1 15.0) (+ y0 3.5) 1.85 "L-L AXIS"  0.0 1 0 0.84)

  (dl-title-bubble 582.0 305.0 2.7 "PLAN SHOWING TYPICAL" "")
  (dl-text "VIEW_TITLES" 582.0 300.2 2.7 "REINF. DETAIL OF" 0.0 1 0 0.86)
  (dl-text "VIEW_TITLES" 582.0 295.4 2.7 "BEARING PEDESTAL" 0.0 1 0 0.86)
  (dl-line "VIEW_TITLES" 552.0 294.5 612.0 294.5)
  (dl-text "VIEW_TITLES" 566.0 291.0 1.95 "(SCALE-1:25)" 0.0 0 0 0.84)

  ;; 2. SECTION I-I (Scale 1:25: Enlarged crisp clarity, zero 20/100 overlap, circular bar marks p1, p2, p3, m1)
  (setq sx0 572.0 sx1 612.0 sy-cap 218.0 sy-top 234.0 sy-bot 198.0)
  (dl-poly "CONCRETE" (list (list (- sx0 9.0) sy-cap) (list sx0 sy-cap) (list sx0 sy-top) (list sx1 sy-top) (list sx1 sy-cap) (list (+ sx1 9.0) sy-cap)) nil)

  ;; Vertical U-bars extending 500mm (20.0mm) below cap top + 2 layers of Mesh m1 at 20mm & 100mm
  (dl-poly "REBAR_MAIN" (list (list (+ sx0 1.8) sy-bot) (list (+ sx0 1.8) (- sy-top 1.4)) (list (- sx1 1.8) (- sy-top 1.4)) (list (- sx1 1.8) sy-bot)) nil)
  (foreach xv '(579.0 585.5 592.0 598.5 605.0)
    (dl-ltype-line "REBAR_MAIN" "DASHED" xv (- sy-top 1.4) xv sy-bot)
  )
  (dl-line "REBAR_MESH" (+ sx0 1.2) (- sy-top 0.8) (- sx1 1.2) (- sy-top 0.8))
  (dl-line "REBAR_MESH" (+ sx0 1.2) (- sy-top 4.0) (- sx1 1.2) (- sy-top 4.0))
  (foreach xv '(574.5 578.5 582.5 586.5 590.5 594.5 598.5 602.5 606.5 609.5)
    (dl-dot xv (- sy-top 1.2) 0.42)
    (dl-dot xv (- sy-top 4.4) 0.42)
  )
  (foreach yh '(204.0 211.0 218.0 225.0)
    (dl-line "REBAR_STIRRUP" (+ sx0 1.5) yh (- sx1 1.5) yh)
  )

  ;; Clean non-overlapping 20 & 100 mesh depth ticks on left + t & 500 on right
  (dl-line "DIMENSIONS" (- sx0 0.5) sy-top (- sx0 10.5) sy-top)
  (dl-line "DIMENSIONS" (- sx0 0.5) (- sy-top 0.8) (- sx0 5.5) (- sy-top 0.8))
  (dl-line "DIMENSIONS" (- sx0 0.5) (- sy-top 4.0) (- sx0 10.5) (- sy-top 4.0))
  (dl-line "DIMENSIONS" (- sx0 4.2) (- sy-top 2.6) (- sx0 4.2) (+ sy-top 3.2))
  (dl-arrow "DIMENSIONS" (- sx0 4.2) (+ sy-top 2.6) (- sx0 4.2) sy-top 1.2 0.4)
  (dl-arrow "DIMENSIONS" (- sx0 4.2) (- sy-top 2.4) (- sx0 4.2) (- sy-top 0.8) 1.2 0.4)
  (dl-text "DIMENSIONS" (- sx0 4.2) (+ sy-top 3.8) 1.70 "20" 0.0 1 0 0.82)

  (dl-line "DIMENSIONS" (- sx0 9.0) (- sy-top 6.5) (- sx0 9.0) (+ sy-top 2.5))
  (dl-arrow "DIMENSIONS" (- sx0 9.0) (+ sy-top 2.2) (- sx0 9.0) sy-top 1.2 0.4)
  (dl-arrow "DIMENSIONS" (- sx0 9.0) (- sy-top 6.2) (- sx0 9.0) (- sy-top 4.0) 1.2 0.4)
  (dl-text "DIMENSIONS" (- sx0 10.5) (- sy-top 2.0) 1.70 "100" 90.0 1 0 0.82)

  (dl-dim-v "GFC_DIM_25" sy-cap sy-top sx1 sx1 (+ sx1 5.5) "t")
  (dl-dim-v "GFC_DIM_25" sy-bot sy-cap sx1 sx1 (+ sx1 5.5) "")

  ;; Circular bar-mark m1 + note
  (dl-orth-bm 588.0 (+ sy-top 9.0) 2.5 "m1" 592.0 (+ sy-top 9.0) 592.0 (- sy-top 0.8))
  (dl-text "TEXT_LABELS" 596.0 (+ sy-top 9.5) 1.80 "8%%c MESH TYPE 'm1'" 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" 596.0 (+ sy-top 6.5) 1.80 "IN 2 LAYERS"         0.0 0 0 0.82)

  (dl-text "TEXT_LABELS" (+ sx1 12.5) (+ sy-cap 2.8) 1.75 "ABUTMENT CAP" 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" (+ sx1 12.5) (+ sy-cap 0.0) 1.75 "TOP LEVEL"    0.0 0 0 0.82)

  ;; Left bar-shape legends for Section I-I with explicit p1, p3, p2 circular marks
  (dl-bm 515.0 220.0 2.3 "p1")
  (dl-poly "SCHEDULE_SHAPES" '((519.0 217.0) (519.0 223.0) (524.0 223.0) (524.0 217.0)) nil)
  (dl-text "TEXT_LABELS" 526.0 223.0 1.65 "32%%c @ 100 C/C"        0.0 0 0 0.80)
  (dl-text "TEXT_LABELS" 526.0 220.2 1.65 "ON FACES PARALLEL"      0.0 0 0 0.80)
  (dl-text "TEXT_LABELS" 526.0 217.4 1.65 "TO L-L AXIS"            0.0 0 0 0.80)

  (dl-bm 515.0 209.5 2.3 "p3")
  (dl-rect "SCHEDULE_SHAPES" 519.0 207.0 524.0 212.0)
  (dl-text "TEXT_LABELS" 526.0 210.5 1.65 "10%%c @ 150 C/C"        0.0 0 0 0.80)
  (dl-text "TEXT_LABELS" 526.0 207.7 1.65 "BINDER BARS"            0.0 0 0 0.80)

  (dl-bm 515.0 198.5 2.3 "p2")
  (dl-poly "SCHEDULE_SHAPES" '((519.0 195.5) (519.0 201.5) (524.0 201.5) (524.0 195.5)) nil)
  (dl-text "TEXT_LABELS" 526.0 201.5 1.65 "32%%c @ 100 C/C"        0.0 0 0 0.80)
  (dl-text "TEXT_LABELS" 526.0 198.7 1.65 "ON FACES PARALLEL"      0.0 0 0 0.80)
  (dl-text "TEXT_LABELS" 526.0 195.9 1.65 "TO T-T AXIS"            0.0 0 0 0.80)

  (dl-title-bubble 590.0 184.0 2.75 "SECTION I-I" "(SCALE-1:25)")

  ;; 3. Pedestal Size, Height & Carriageway Applicability Boxes (y = 66..169)
  (dl-rect "SCHEDULE_GRID" 522.0 144.0 646.0 169.0)
  (dl-rect "SCHEDULE_GRID" 523.2 145.2 644.8 167.8)
  (dl-text "NOTES" 525.5 163.5 1.75 "PLAN SIZE OF BEARING PEDESTAL SHALL BE"       0.0 0 0 0.80)
  (dl-text "NOTES" 525.5 160.2 1.75 "(b0+300) x (l0+300) WHERE \"b0\" AND \"l0\"" 0.0 0 0 0.80)
  (dl-text "NOTES" 525.5 156.9 1.75 "ARE DIMENSIONS OF ELASTOMERIC BEARING IN"     0.0 0 0 0.80)
  (dl-text "NOTES" 525.5 153.6 1.75 "LONGITUDINAL AND TRANSVERSE DIRECTION"        0.0 0 0 0.80)
  (dl-text "NOTES" 525.5 150.3 1.75 "RESPECTIVELY"                                 0.0 0 0 0.80)

  (dl-rect "SCHEDULE_GRID" 532.0 116.0 636.0 135.5)
  (dl-rect "SCHEDULE_GRID" 533.2 117.2 634.8 134.3)
  (dl-text "NOTES" 536.0 129.8 1.80 "t = HEIGHT OF PEDESTAL"          0.0 0 0 0.82)
  (dl-text "NOTES" 536.0 125.6 1.80 "  = H-BEARING HEIGHT"            0.0 0 0 0.82)
  (dl-text "NOTES" 536.0 121.4 1.80 "H = HEIGHT OF BEARING+PEDESTAL"  0.0 0 0 0.82)

  ;; Hatched banner box: THIS DRAWING IS APPLICABLE FOR A1&A2 CARRIAGEWAY
  (dl-rect "BORDER" 512.0 82.0 656.0 104.0)
  (dl-rect "BORDER" 515.0 85.0 653.0 101.0)
  (dl-hatch-rect-45 "HATCH" 512.0 101.0 656.0 104.0 2.5)
  (dl-hatch-rect-45 "HATCH" 512.0 82.0  656.0 85.0  2.5)
  (dl-text "VIEW_TITLES" 584.0 95.2 2.45 "THIS DRAWING IS APPLICABLE FOR" 0.0 1 2 0.84)
  (dl-text "VIEW_TITLES" 584.0 89.6 2.45 "A1&A2 CARRIAGEWAY"              0.0 1 2 0.84)
)

(defun dl-draw-sub02-main-schedule-and-notes ()
  ;; Full Right-Column REINFORCEMENT SCHEDULE:- (f1..f7, s1..s4, c1..c5, p1..p3, m1) + LEGEND + NOTES:-
  (setq x0 672.0 x1 834.0 ytop 578.0)
  (dl-text "VIEW_TITLES" x0 581.5 2.85 "REINFORCEMENT SCHEDULE:-" 0.0 0 0 0.86)
  (dl-line "VIEW_TITLES" x0 580.6 742.0 580.6)

  (dl-rect "SCHEDULE_GRID" x0 164.0 x1 ytop)
  (dl-line "SCHEDULE_GRID" x0 566.0 x1 566.0)
  ;; Segmented column lines so section banners (FOOTING / SHAFT / CAP / PEDESTAL) span cleanly
  (foreach xc '(688.0 703.0 778.0)
    (dl-line "SCHEDULE_GRID" xc 566.0 xc ytop)
    (dl-line "SCHEDULE_GRID" xc 426.5 xc 558.5)
    (dl-line "SCHEDULE_GRID" xc 299.0 xc 419.0)
    (dl-line "SCHEDULE_GRID" xc 218.0 xc 291.5)
    (dl-line "SCHEDULE_GRID" xc 164.0 xc 210.5)
  )

  ;; Column headers
  (dl-text "SCHEDULE_TEXT" 680.0 573.8 1.85 "BAR"  0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 680.0 569.5 1.85 "MKD." 0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 695.5 573.8 1.85 "BAR"  0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 695.5 569.5 1.85 "DIA." 0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 740.5 571.8 1.95 "SPACING/NOS." 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 806.0 571.8 1.95 "SHAPE"        0.0 1 2 0.84)

  ;; Section 1 Banner: ABUTMENT FOOTING:-
  (dl-line "SCHEDULE_GRID" x0 558.5 x1 558.5)
  (dl-text "VIEW_TITLES" (+ x0 2.5) 562.2 2.05 "ABUTMENT FOOTING:-" 0.0 0 2 0.84)

  (setq f-rows
    '(
      (546.5 12.0 "f1"  "12" "125 C/C"                      ""                        "UU300")
      (531.5 15.0 "f2"  "32" "290 C/C"                      "(ALTERNATE WITH f2a)"    "UU300")
      (516.5 15.0 "f2a" "20" "290 C/C"                      "(ALTERNATE WITH f2)"     "LR300")
      (504.5 12.0 "f3"  "16" "125 C/C"                      ""                        "UD300")
      (489.5 15.0 "f4"  "32" "145 C/C"                      "(ALTERNATE WITH f4a)"    "SLU300")
      (474.5 15.0 "f4a" "25" "145 C/C"                      "(ALTERNATE WITH f4)"     "SLL300")
      (462.5 12.0 "f5"  "12" "2x3 NOS."                     ""                        "UD300")
      (450.5 12.0 "f6"  "12" "2x3 NOS."                     ""                        "UD300")
      (426.5 24.0 "f7"  "10" "10%%c LINKS TIED 290 C/C"     "LONG. & 290 C/C TRANS."  "CLINK_V")
    )
  )

  ;; Section 2 Banner: ABUTMENT SHAFT:-
  (setq s-rows
    '(
      (402.0 17.0 "s1"  "20" "100 C/C"                      "(IN FIRST LAYER)"        "Z400")
      (385.0 17.0 "s1a" "20" "100 C/C"                      "(IN SECOND LAYER)"       "L400")
      (368.0 17.0 "s1b" "20" "100 C/C"                      ""                        "Z300")
      (351.0 17.0 "s2"  "16" "2x10 NOS."                    ""                        "C300")
      (337.0 14.0 "s3"  "20" "100 C/C"                      ""                        "UD600")
      (323.0 14.0 "s3a" "12" "100 C/C"                      ""                        "UU600")
      (299.0 24.0 "s4"  "10" "10%%c LINKS @ 200 IN TRANS."  "& 200 C/C VERTICALLY"    "CLINK_H")
    )
  )

  ;; Section 3 Banner: ABUTMENT CAP:-
  (setq c-rows
    '(
      (279.0 12.5 "c1"  "16" "13 NOS."                      ""                        "UD350")
      (266.5 12.5 "c2"  "16" "13 NOS."                      ""                        "UU350")
      (254.0 12.5 "c3"  "16" "3 NOS."                       ""                        "UDSIDE")
      (241.5 12.5 "c4"  "16" "3 NOS."                       ""                        "UDSIDE")
      (218.0 23.5 "c5"  "12" "12%%c 8 LEGGED STIRRUPS"      "@ 150 C/C"               "ST8L")
    )
  )

  ;; Section 4 Banner: BEARING PEDESTAL:- (p1, p2, p3, m1 â€” 100% 1:1 parity!)
  (setq p-rows
    '(
      (199.0 11.5 "p1"  "32" "100 C/C (PARALLEL L-L)"       ""                        "UPED")
      (187.5 11.5 "p2"  "32" "100 C/C (PARALLEL T-T)"       ""                        "UPED")
      (176.0 11.5 "p3"  "10" "150 C/C BINDER BARS"          ""                        "RING")
      (164.0 12.0 "m1"  "8"  "75 C/C MESH (2 LAYERS)"       ""                        "MESH_M1")
    )
  )

  ;; Sub-banners for Shaft, Cap & Bearing Pedestal
  (dl-line "SCHEDULE_GRID" x0 419.0 x1 419.0)
  (dl-text "VIEW_TITLES" (+ x0 2.5) 422.8 2.05 "ABUTMENT SHAFT:-"    0.0 0 2 0.84)
  (dl-line "SCHEDULE_GRID" x0 291.5 x1 291.5)
  (dl-text "VIEW_TITLES" (+ x0 2.5) 295.2 2.05 "ABUTMENT CAP:-"      0.0 0 2 0.84)
  (dl-line "SCHEDULE_GRID" x0 210.5 x1 210.5)
  (dl-text "VIEW_TITLES" (+ x0 2.5) 214.2 2.00 "BEARING PEDESTAL:-"  0.0 0 2 0.84)

  (foreach r (append f-rows s-rows c-rows p-rows)
    (setq yb (car r) rh (cadr r) mk (caddr r) dia (cadddr r)
          sp1 (nth 4 r) sp2 (nth 5 r) shp (nth 6 r) ym (+ yb (* 0.5 rh)))
    (dl-line "SCHEDULE_GRID" x0 yb x1 yb)
    (dl-text "SCHEDULE_TEXT" 680.0 ym 1.85 mk  0.0 1 2 0.84)
    (dl-text "SCHEDULE_TEXT" 695.5 ym 1.85 dia 0.0 1 2 0.84)
    (if (> (strlen sp2) 0)
      (progn
        (dl-text "SCHEDULE_TEXT" 740.5 (+ ym 2.4) 1.65 sp1 0.0 1 2 0.78)
        (dl-text "SCHEDULE_TEXT" 740.5 (- ym 2.4) 1.60 sp2 0.0 1 2 0.78)
      )
      (dl-text "SCHEDULE_TEXT" 740.5 ym 1.75 sp1 0.0 1 2 0.80)
    )

    ;; Vector Bar Shapes in x = 780..832
    (cond
      ((= shp "UU300")
       (dl-poly "SCHEDULE_SHAPES" (list (list 792.0 (+ ym 2.8)) (list 792.0 (- ym 2.2)) (list 819.0 (- ym 2.2)) (list 819.0 (+ ym 2.8))) nil)
       (dl-text "SCHEDULE_TEXT" 786.0 ym 1.55 "300" 0.0 1 2 0.80)
       (dl-text "SCHEDULE_TEXT" 825.5 ym 1.55 "300" 0.0 1 2 0.80))
      ((= shp "LR300")
       (dl-poly "SCHEDULE_SHAPES" (list (list 792.0 (- ym 2.2)) (list 819.0 (- ym 2.2)) (list 819.0 (+ ym 2.8))) nil)
       (dl-text "SCHEDULE_TEXT" 825.5 ym 1.55 "300" 0.0 1 2 0.80))
      ((= shp "UD300")
       (dl-poly "SCHEDULE_SHAPES" (list (list 792.0 (- ym 2.8)) (list 792.0 (+ ym 2.2)) (list 819.0 (+ ym 2.2)) (list 819.0 (- ym 2.8))) nil)
       (dl-text "SCHEDULE_TEXT" 786.0 ym 1.55 "300" 0.0 1 2 0.80)
       (dl-text "SCHEDULE_TEXT" 825.5 ym 1.55 "300" 0.0 1 2 0.80))
      ((= shp "SLU300")
       (dl-poly "SCHEDULE_SHAPES" (list (list 792.0 (- ym 3.0)) (list 792.0 (+ ym 1.0)) (list 805.5 (+ ym 3.2)) (list 819.0 (+ ym 1.0)) (list 819.0 (- ym 3.0))) nil)
       (dl-text "SCHEDULE_TEXT" 786.0 ym 1.55 "300" 0.0 1 2 0.80)
       (dl-text "SCHEDULE_TEXT" 825.5 ym 1.55 "300" 0.0 1 2 0.80))
      ((= shp "SLL300")
       (dl-poly "SCHEDULE_SHAPES" (list (list 792.0 (- ym 3.0)) (list 792.0 (+ ym 1.0)) (list 805.5 (+ ym 3.2)) (list 815.0 (+ ym 1.8))) nil)
       (dl-text "SCHEDULE_TEXT" 786.0 ym 1.55 "300" 0.0 1 2 0.80))
      ((= shp "CLINK_V")
       ;; Hooked vertical tie link matching consultant schedule
       (dl-poly "SCHEDULE_SHAPES"
         (list (list 807.5 (+ ym 5.5)) (list 807.5 (+ ym 8.5)) (list 804.0 (+ ym 8.5))
               (list 804.0 (- ym 8.5)) (list 807.5 (- ym 8.5)) (list 807.5 (- ym 5.5)))
         nil))
      ((= shp "Z400")
       (dl-poly "SCHEDULE_SHAPES" (list (list 797.0 (- ym 5.5)) (list 806.0 (- ym 5.5)) (list 806.0 (+ ym 5.5)) (list 815.0 (+ ym 5.5))) nil)
       (dl-text "SCHEDULE_TEXT" 801.0 (- ym 3.2) 1.55 "400" 0.0 1 2 0.80)
       (dl-text "SCHEDULE_TEXT" 811.0 (+ ym 3.2) 1.55 "400" 0.0 1 2 0.80))
      ((= shp "L400")
       (dl-poly "SCHEDULE_SHAPES" (list (list 797.0 (- ym 5.5)) (list 806.0 (- ym 5.5)) (list 806.0 (+ ym 5.5))) nil)
       (dl-text "SCHEDULE_TEXT" 801.0 (- ym 3.2) 1.55 "400" 0.0 1 2 0.80))
      ((= shp "Z300")
       (dl-poly "SCHEDULE_SHAPES" (list (list 797.0 (- ym 5.5)) (list 806.0 (- ym 5.5)) (list 806.0 (+ ym 5.5)) (list 815.0 (+ ym 5.5))) nil)
       (dl-text "SCHEDULE_TEXT" 801.0 (- ym 3.2) 1.55 "300" 0.0 1 2 0.80)
       (dl-text "SCHEDULE_TEXT" 811.0 (+ ym 3.2) 1.55 "300" 0.0 1 2 0.80))
      ((= shp "C300")
       (dl-poly "SCHEDULE_SHAPES" (list (list 812.0 (- ym 5.5)) (list 803.0 (- ym 5.5)) (list 803.0 (+ ym 5.5)) (list 812.0 (+ ym 5.5))) nil)
       (dl-text "SCHEDULE_TEXT" 808.0 (- ym 3.0) 1.55 "300" 0.0 1 2 0.80)
       (dl-text "SCHEDULE_TEXT" 808.0 (+ ym 3.0) 1.55 "300" 0.0 1 2 0.80))
      ((= shp "UD600")
       (dl-poly "SCHEDULE_SHAPES" (list (list 792.0 (- ym 2.8)) (list 792.0 (+ ym 2.2)) (list 819.0 (+ ym 2.2)) (list 819.0 (- ym 2.8))) nil)
       (dl-text "SCHEDULE_TEXT" 786.0 ym 1.55 "600" 0.0 1 2 0.80)
       (dl-text "SCHEDULE_TEXT" 825.5 ym 1.55 "600" 0.0 1 2 0.80))
      ((= shp "UU600")
       (dl-poly "SCHEDULE_SHAPES" (list (list 792.0 (+ ym 2.8)) (list 792.0 (- ym 2.2)) (list 819.0 (- ym 2.2)) (list 819.0 (+ ym 2.8))) nil)
       (dl-text "SCHEDULE_TEXT" 786.0 ym 1.55 "600" 0.0 1 2 0.80)
       (dl-text "SCHEDULE_TEXT" 825.5 ym 1.55 "600" 0.0 1 2 0.80))
      ((= shp "CLINK_H")
       (dl-poly "SCHEDULE_SHAPES" (list (list 795.0 (- ym 1.5)) (list 792.0 (+ ym 2.0)) (list 820.0 (+ ym 2.0)) (list 817.0 (- ym 1.5))) nil))
      ((= shp "UD350")
       (dl-poly "SCHEDULE_SHAPES" (list (list 792.0 (- ym 2.8)) (list 792.0 (+ ym 2.2)) (list 819.0 (+ ym 2.2)) (list 819.0 (- ym 2.8))) nil)
       (dl-text "SCHEDULE_TEXT" 786.0 ym 1.55 "350" 0.0 1 2 0.80)
       (dl-text "SCHEDULE_TEXT" 825.5 ym 1.55 "350" 0.0 1 2 0.80))
      ((= shp "UU350")
       (dl-poly "SCHEDULE_SHAPES" (list (list 792.0 (+ ym 2.8)) (list 792.0 (- ym 2.2)) (list 819.0 (- ym 2.2)) (list 819.0 (+ ym 2.8))) nil)
       (dl-text "SCHEDULE_TEXT" 786.0 ym 1.55 "350" 0.0 1 2 0.80)
       (dl-text "SCHEDULE_TEXT" 825.5 ym 1.55 "350" 0.0 1 2 0.80))
      ((= shp "UDSIDE")
       (dl-poly "SCHEDULE_SHAPES" (list (list 794.0 (- ym 2.8)) (list 794.0 (+ ym 2.2)) (list 817.0 (+ ym 2.2)) (list 817.0 (- ym 2.8))) nil))
      ((= shp "ST8L")
       (dl-rect "SCHEDULE_SHAPES" 791.0 (- ym 6.5) 821.0 (+ ym 6.5))
       (foreach xs8 '(798.5 806.0 813.5)
         (dl-line "SCHEDULE_SHAPES" xs8 (- ym 6.5) xs8 (+ ym 6.5))
       )
       (dl-line "SCHEDULE_SHAPES" 806.0 (+ ym 6.5) 804.0 (+ ym 4.2))
       (dl-line "SCHEDULE_SHAPES" 813.5 (+ ym 6.5) 811.5 (+ ym 4.2))
       (dl-line "SCHEDULE_SHAPES" 821.0 (+ ym 6.5) 818.8 (+ ym 4.2)))
      ((= shp "UPED")
       (dl-poly "SCHEDULE_SHAPES" (list (list 799.0 (- ym 3.8)) (list 799.0 (+ ym 3.5)) (list 813.0 (+ ym 3.5)) (list 813.0 (- ym 3.8))) nil)
       (dl-text "SCHEDULE_TEXT" 821.0 ym 1.45 "t+500" 0.0 1 2 0.78))
      ((= shp "RING")
       (dl-rect "SCHEDULE_SHAPES" 798.0 (- ym 3.5) 814.0 (+ ym 3.5))
       (dl-line "SCHEDULE_SHAPES" 814.0 (+ ym 3.5) 811.8 (+ ym 1.6)))
      ((= shp "MESH_M1")
       (dl-rect "SCHEDULE_SHAPES" 799.0 (- ym 3.8) 813.0 (+ ym 3.8))
       (foreach dm '(2.8 5.6 8.4 11.2)
         (dl-line "SCHEDULE_SHAPES" (+ 799.0 dm) (- ym 3.8) (+ 799.0 dm) (+ ym 3.8))
         (dl-line "SCHEDULE_SHAPES" 799.0 (+ (- ym 3.8) (* 0.54 dm)) 813.0 (+ (- ym 3.8) (* 0.54 dm)))
       )
       (dl-text "SCHEDULE_TEXT" 822.0 ym 1.40 "550x550" 0.0 1 2 0.78))
    )
  )

  ;; LEGEND Table (x = 696..828, y = 123..155)
  (dl-text "VIEW_TITLES" 696.0 157.8 2.65 "LEGEND" 0.0 0 0 0.86)
  (dl-line "VIEW_TITLES" 696.0 156.9 718.0 156.9)
  (dl-rect "SCHEDULE_GRID" 696.0 123.0 828.0 154.5)
  (dl-line "SCHEDULE_GRID" 696.0 145.0 828.0 145.0)
  (dl-line "SCHEDULE_GRID" 696.0 131.0 828.0 131.0)
  (dl-line "SCHEDULE_GRID" 772.0 123.0 772.0 154.5)

  (dl-text "SCHEDULE_TEXT" 698.0 149.8 1.70 "REINFORCEMENT AT TOP FACE" 0.0 0 2 0.78)
  (dl-line "REBAR_MAIN" 776.0 149.8 824.0 149.8)
  (dl-text "SCHEDULE_TEXT" 698.0 140.2 1.65 "REINFORCEMENT AT BOTTOM"    0.0 0 2 0.78)
  (dl-text "SCHEDULE_TEXT" 698.0 135.6 1.65 "FACE/OTHERWISE MENTIONED"   0.0 0 2 0.78)
  (dl-ltype-line "REBAR_HIDDEN" "DASHED" 776.0 138.0 824.0 138.0)
  (dl-text "SCHEDULE_TEXT" 698.0 127.0 1.75 "B/F"       0.0 0 2 0.82)
  (dl-text "SCHEDULE_TEXT" 776.0 127.0 1.75 "BOTH FACE" 0.0 0 2 0.82)

  ;; NOTES:- (1..4) (x = 672..834, y = 58..114)
  (dl-text "VIEW_TITLES" 672.0 112.5 2.75 "NOTES:-" 0.0 0 0 0.86)
  (dl-line "VIEW_TITLES" 672.0 111.6 695.0 111.6)
  (setq yn 106.0)
  (foreach nl
    '(
      "1. ALL DIMENSIONS ARE IN MILLIMETERS UNLESS OTHERWISE"
      "   MENTIONED."
      "2. DIMENSIONS ARE NOT TO BE SCALED, ONLY WRITTEN DIMENSIONS"
      "   SHALL BE FOLLOWED."
      "3. REINFORCING STEEL SHALL BE HYSD (TMT) BARS (GRADE DESIGNATION"
      "   Fe 550D) CONFORMING TO TABLE 18.1 OF IRC: 112-2011."
      "4. BARS SHOWN IN THE DRAWING ARE NOT TO BE COUNTED, ONLY"
      "   WRITTEN DATA SHALL BE FOLLOWED."
    )
    (dl-text "NOTES" 672.0 yn 1.85 nl 0.0 0 0 0.79)
    (setq yn (- yn 4.5))
  )
)

;; ============================================================================
;; 6. MASTER COMMANDS: ABUTRF1  &  DLSD
;; ============================================================================
(defun c:ABUTRF1 ( / *error* old-cmd old-osm old-fil old-lay old-col old-lt old-lts)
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

  (princ "\n[Design Line] Setting up 26 semantic layers & multi-scale DimStyles (1:75, 1:50, 1:25)...")
  (dl-setup-layers-and-styles '(75 50 25))

  (princ "\n[Design Line] Generating SUB-02 Abutment & Raft Footing Reinforcement Sheet 1...")
  (dl-draw-raft-footing-rf-sec-aa 58.0 374.0)
  (dl-draw-abut-shaft-rf-sec-aa (+ 58.0 (/ 2500.0 75.0)) (+ 58.0 (/ 3500.0 75.0)) (+ 374.0 (/ 2000.0 75.0)))
  (dl-draw-raft-footing-rf-plan)
  (dl-draw-abut-cap-rf-sec-hh)
  (dl-draw-abut-shaft-rf-sec-bb)
  (dl-draw-abut-cap-rf-plan)
  (dl-draw-abut-cap-and-dirt-wall-detail1)
  (dl-draw-dirt-wall-schedule)
  (dl-draw-pedestal-rf-details)
  (dl-draw-sub02-main-schedule-and-notes)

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
  (princ "\n[Design Line] SUCCESS! SUB02_RF_DETAIL_OF_ABUTMENT_SH1 generated on A1 (841x594mm).")
  (princ)
)

(defun c:DLSD () (c:ABUTRF1))

(princ "\n======================================================================")
(princ "\n DESIGN LINE AutoLISP: SUB02_RF_DETAIL_OF_ABUTMENT_SH1.lsp Loaded")
(princ "\n Type  ABUTRF1  (or  DLSD ) and press ENTER to generate the drawing.")

;;; --- Zero-Click AutoCAD Vector PDF Plotter (Type PDFNOW or PDFCOLOR) ---
(vl-load-com)
(setq *DL_ACTIVE_SHEET* "SUB02_RF_DETAIL_OF_ABUTMENT_SH1")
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
