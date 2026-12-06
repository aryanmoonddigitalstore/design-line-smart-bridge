;; ============================================================================
;; DESIGN LINE CONSULTANCY SERVICES
;; FILE    : SUB01_DIMENSION_DETAIL_OF_ABUTMENT.lsp
;; DRAWING : DIMENSION DETAIL OF ABUTMENT FOOTING, ABUTMENT SHAFT, ABUTMENT CAP,
;;           DIRT WALL, RETURN WALL AND BEARING PEDESTAL OF ABUTMENT
;; PROJECT : CONSTRUCTION OF 45 m SPAN PSC I-GIRDER DOUBLE LANE STANDALONE BRIDGE
;;           NEAR UPGRADATION OF ROAD OF KOTLI TO SHIKARI Km 6th RD 925-975
;; SHEET   : A1 LANDSCAPE (841 x 594 mm) - MULTI-SCALE COLOR-CODED GFC SHEET
;;           * Section A-A (Wall Abutment + Raft Footing)         : 1:60
;;           * Section B-B, Section C-C, Abutment Cap, Raft Plan  : 1:75
;;           * Longitudinal & Transverse Seismic Stoppers (X-X/Y-Y): 1:40
;;           * Detail of Elastomer Pad                            : 1:5
;; USAGE   : Load in AutoCAD via APPLOAD -> Type Command: ABUTDIM  (or DLSD)
;; ============================================================================

;; ----------------------------------------------------------------------------
;; 0. MODULAR SUBSTRUCTURE + RAFT COMPONENT & ZONE MANIFEST (*DL_BARS*)
;; ----------------------------------------------------------------------------
(setq *DL_BARS*
  '(
    ;; Structural Substructure & Open/Raft Foundation Geometry Zones (Sheet SUB-01)
    ("RAFT_FOOTING"  "M35" "12500x8400x2000->1000" "TOE=2500, SHAFT=1000, HEEL=9000, PCC=100mm M15, COVER=75mm")
    ("ABUT_SHAFT"    "M35" "1000x8400x3643"        "CONCENTRIC WALL SHAFT, WEEP HOLES 1000 C/C STAGGERED, COVER=50mm")
    ("ABUT_CAP"      "M35" "2000x8400x600"         "CANTILEVER CORBEL CAP (100 FRONT, 1000 SHAFT, 570+300 REAR), COVER=45mm")
    ("DIRT_WALL"     "M35" "300x8400x2522"         "INTEGRAL APPROACH BRACKET 300x300, EXP GAP 40/80mm, COVER=45mm")
    ("RETURN_WALL"   "M35" "450_TOP->850_BASE"     "RCC SOLID CANTILEVER RETURN WALL, 600 FILTER MEDIA, EARTH COVER=75mm, OTHER=50mm")
    ("BRG_PEDESTAL"  "M40" "900x900 (h1=350,h2=425,h3=350)" "3 NOS @ 3000 C/C GIRDER + JACK PADS @ 1500, COVER=45mm")
    ("LONG_STOPPER"  "M40" "520x750x1200_MIN"      "2 NOS OUTER SEISMIC STOPPERS WITH 14mm ELASTOMER PAD, COVER=45mm")
    ("TRANS_STOPPER" "M40" "800x700x550_MIN"       "2 NOS INNER SEISMIC STOPPERS WITH 14mm ELASTOMER PAD, COVER=45mm")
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
  (setvar "DIMTXT"   1.95)
  (setvar "DIMASZ"   1.80)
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

(defun dl-solid4 (lay x1 y1 x2 y2 x3 y3 x4 y4)
  (entmake
    (list
      '(0 . "SOLID")
      (cons 8 lay)
      '(62 . 256)
      (list 10 (float x1) (float y1) 0.0)
      (list 11 (float x2) (float y2) 0.0)
      (list 12 (float x4) (float y4) 0.0)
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

(defun dl-title-bubble (cx y h txt scale-txt)
  ;; Standard consultant circular section-index bubble + underlined title + scale
  (setq halfw (* 0.44 h (strlen txt)))
  (setq bx (- cx halfw 4.8))
  (dl-circle "VIEW_TITLES" bx (+ y (* 0.35 h)) 3.2)
  (dl-line "VIEW_TITLES" (- bx 3.2) (+ y (* 0.35 h)) (+ bx 3.2) (+ y (* 0.35 h)))
  (dl-text "VIEW_TITLES" bx (+ y (* 0.35 h) 1.3) 1.6 "-" 0.0 1 2 0.85)
  (dl-text "VIEW_TITLES" bx (- (+ y (* 0.35 h)) 1.3) 1.6 "-" 0.0 1 2 0.85)
  (dl-text "VIEW_TITLES" cx y h txt 0.0 1 0 0.88)
  (dl-line "VIEW_TITLES" (- cx halfw) (- y (* 0.32 h)) (+ cx halfw) (- y (* 0.32 h)))
  (if (and scale-txt (> (strlen scale-txt) 0))
    (dl-text "VIEW_TITLES" cx (- y (* 1.28 h)) (* 0.72 h) scale-txt 0.0 1 0 0.85)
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

(defun dl-leader-txt (lay xtip ytip xkink ykink xend txt1 txt2)
  (dl-poly lay (list (list xtip ytip) (list xkink ykink) (list xend ykink)) nil)
  (dl-arrow lay xkink ykink xtip ytip 1.65 0.58)
  (if (< xend xkink)
    (progn
      (dl-text lay (+ xend 0.3) (+ ykink 0.65) 1.80 txt1 0.0 0 0 0.82)
      (if (and txt2 (> (strlen txt2) 0))
        (dl-text lay (+ xend 0.3) (- ykink 2.05) 1.80 txt2 0.0 0 0 0.82)
      )
    )
    (progn
      (dl-text lay (+ xkink 0.8) (+ ykink 0.65) 1.80 txt1 0.0 0 0 0.82)
      (if (and txt2 (> (strlen txt2) 0))
        (dl-text lay (+ xkink 0.8) (- ykink 2.05) 1.80 txt2 0.0 0 0 0.82)
      )
    )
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

(defun dl-crosshatch-rect (lay x1 y1 x2 y2 step)
  (dl-hatch-rect-45 lay x1 y1 x2 y2 step)
  (setq w (- x2 x1) h (- y2 y1) s 0.0)
  (while (< s (+ w h))
    (setq xa (max x1 (- (+ x1 s) h))
          ya (min y2 (+ y1 s))
          xb (min x2 (+ x1 s))
          yb (max y1 (- (+ y1 s) w)))
    (if (and (< xa xb) (> ya yb))
      (dl-line lay xa ya xb yb)
    )
    (setq s (+ s step))
  )
)

(defun dl-pcc-stipple (x1 y1 x2 y2 step)
  (dl-rect "CONCRETE_HIDDEN" x1 y1 x2 y2)
  (setq xp (+ x1 (* 0.5 step)) row 0)
  (while (< xp (- x2 0.4))
    (setq yp (if (= (rem row 2) 0) (+ y1 (* 0.32 (- y2 y1))) (+ y1 (* 0.68 (- y2 y1)))))
    (dl-dot-on "HATCH" xp yp 0.16)
    (setq xp (+ xp step) row (1+ row))
  )
)

(defun dl-break-h (lay x1 x2 y)
  (setq xm (* 0.5 (+ x1 x2)))
  (dl-poly lay
    (list
      (list x1 y)
      (list (- xm 1.1) y)
      (list (- xm 0.55) (+ y 1.3))
      (list (+ xm 0.55) (- y 1.3))
      (list (+ xm 1.1) y)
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
      (list x (- ym 1.1))
      (list (- x 1.3) (- ym 0.55))
      (list (+ x 1.3) (+ ym 0.55))
      (list x (+ ym 1.1))
      (list x y2)
    )
    nil
  )
)

(defun dl-gl-symbol (x y side)
  ;; Ground level symbol with triple diagonal earth ticks
  (setq x2 (+ x (* side 8.5)))
  (dl-line "EARTH_FILTER" x y x2 y)
  (dl-text "TEXT_LABELS" (+ (* 0.5 (+ x x2)) -1.5) (+ y 0.8) 1.75 "G.L." 0.0 0 0 0.84)
  (setq xm (+ (min x x2) 1.5))
  (foreach dx '(0.0 1.4 2.8)
    (dl-line "EARTH_FILTER" (+ xm dx) y (+ xm dx -1.3) (- y 1.8))
  )
  (foreach dx '(2.2 3.6 5.0)
    (dl-line "EARTH_FILTER" (+ xm dx -0.8) (- y 0.7) (+ xm dx 0.5) (- y 1.9))
  )
)

(defun dl-level-mark (lay x y txt)
  (dl-solid3 lay x y (- x 2.2) (+ y 3.6) (+ x 2.2) (+ y 3.6))
  (dl-line lay (- x 4.0) y (+ x 18.0) y)
  (dl-text lay (+ x 2.8) (+ y 4.2) 2.0 txt 0.0 0 0 0.84)
)

(defun dl-axis-bubble (cx cy r lbl yline1 yline2)
  (dl-circle "SECTION_CENTER" cx cy r)
  (dl-text "SECTION_CENTER" cx cy (* r 0.62) lbl 0.0 1 2 0.85)
  (dl-ltype-line "SECTION_CENTER" "CENTER" cx yline1 cx yline2)
)

(defun dl-sec-flag-circle (cx cy r lbl dir-ang)
  ;; Consultant circular section flag with black directional triangle
  (dl-circle "SECTION_CENTER" cx cy r)
  (dl-line "SECTION_CENTER" (- cx r) cy (+ cx r) cy)
  (dl-text "SECTION_CENTER" cx (+ cy (* 0.42 r)) (* 0.70 r) lbl 0.0 1 2 0.86)
  (dl-text "SECTION_CENTER" cx (- cy (* 0.45 r)) (* 0.55 r) "-" 0.0 1 2 0.86)
  (setq rad (* pi (/ (float dir-ang) 180.0)))
  (setq tipx (+ cx (* (+ r 2.3) (cos rad)))
        tipy (+ cy (* (+ r 2.3) (sin rad)))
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

  ;; 1. Revision Grid
  (dl-line "TITLEBLOCK" 8.75 5.21 8.75 49.24)
  (dl-line "TITLEBLOCK" 32.65 5.21 32.65 49.24)
  (foreach yr '(10.10 16.62 23.15 29.67 36.19 42.72)
    (dl-line "TITLEBLOCK" 1.87 yr 112.95 yr)
  )
  (dl-text "TITLEBLOCK_TEXT"  5.31 7.66 2.0 "REV"  0.0 1 2 0.82)
  (dl-text "TITLEBLOCK_TEXT" 20.70 7.66 2.0 "DATE" 0.0 1 2 0.82)
  (dl-text "TITLEBLOCK_TEXT" 71.90 7.66 2.0 "DESCRIPTION OF REVISIONS" 0.0 1 2 0.82)

  ;; 2. CLIENT / AUTHORITY
  (dl-text "TITLEBLOCK_TEXT" 115.2 44.5 2.0 "CLIENT / AUTHORITY :"   0.0 0 0 0.84)
  (dl-text "TITLEBLOCK_TEXT" 149.0 30.8 2.5 "EXECUTIVE ENGINEER"     0.0 0 0 0.86)
  (dl-text "TITLEBLOCK_TEXT" 149.0 25.0 2.5 "PWD R&B DIVISION KATRA" 0.0 0 0 0.86)
  (dl-text "TITLEBLOCK_TEXT" 149.0 19.2 2.5 "JAMMU"                  0.0 0 0 0.86)

  ;; 3. PROJECT
  (dl-text "TITLEBLOCK_TEXT" 212.5 44.5 2.0  "PROJECT :" 0.0 0 0 0.84)
  (dl-text "TITLEBLOCK_TEXT" 214.8 33.2 2.25 "CONSTRUCTION OF 45 m SPAN PSC I-GIRDER"  0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 214.8 28.0 2.25 "DOUBLE LANE STANDALONE BRIDGE NEAR"      0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 214.8 22.8 2.25 "UPGRADATION OF ROAD OF KOTLI TO SHIKARI" 0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 214.8 17.6 2.25 "Km 6th RD 925-975"                       0.0 0 0 0.82)

  ;; 4. CONSULTANT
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

  ;; 5. DRAWN / DESIGNED / CHECKED / APPROVED / DATE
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

  ;; 6. STATUS / TITLE / DRG. NO.
  (dl-line "TITLEBLOCK" 686.99 36.41 839.13 36.41)
  (dl-line "TITLEBLOCK" 686.99 19.64 839.13 19.64)
  (dl-text "TITLEBLOCK_TEXT" 689.5 42.5 2.5  "STATUS   :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 778.0 42.5 3.1  "REASI J&K"  0.0 1 2 0.88)

  (dl-text "TITLEBLOCK_TEXT" 689.5 28.0 2.5  "TITLE     :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 764.5 32.8 1.85 t1 0.0 1 2 0.78)
  (dl-text "TITLEBLOCK_TEXT" 764.5 28.0 1.85 t2 0.0 1 2 0.78)
  (dl-text "TITLEBLOCK_TEXT" 764.5 23.2 1.85 t3 0.0 1 2 0.80)

  (dl-text "TITLEBLOCK_TEXT" 689.5 12.4 2.5  "DRG. NO. :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 776.0 12.4 2.5  drgno        0.0 1 2 0.84)
)

;; ============================================================================
;; 2. MODULAR RAFT FOOTING + ABUTMENT VIEWS FOR SECTION A-A (SCALE 1:60)
;; ============================================================================

(defun dl-draw-raft-footing-sec-aa (x0 yfb)
  ;; Exact 1:60 raft footing: 12500 = 2500 toe + 1000 shaft + 9000 heel; depth 1000 + 1000 = 2000
  (setq x-toe x0
        x-s1  (+ x0 (/ 2500.0 60.0))
        x-s2  (+ x-s1 (/ 1000.0 60.0))
        x-hl  (+ x-s2 (/ 9000.0 60.0))
        y-pcc (- yfb (/ 100.0 60.0))
        y-fm  (+ yfb (/ 1000.0 60.0))
        y-ft  (+ y-fm (/ 1000.0 60.0)))

  ;; 100mm thick PCC M-15 leveling course
  (dl-pcc-stipple (- x-toe 2.5) y-pcc (+ x-hl 2.5) yfb 3.2)

  ;; Tapered Open/Raft Footing polygon + horizontal stepped contour lines in haunch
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
  (dl-line "CONCRETE" x-toe y-fm x-hl y-fm)
  (dl-hatch-rect-45 "HATCH" x-toe yfb x-hl y-fm 2.2)

  ;; Horizontal taper shading lines across 1000mm haunch zone
  (foreach frac '(0.16 0.32 0.48 0.64 0.80)
    (setq yh (+ y-fm (* frac (- y-ft y-fm)))
          xl (+ x-toe (* frac (- x-s1 x-toe)))
          xr (- x-hl  (* frac (- x-hl x-s2))))
    (dl-line "HATCH" xl yh xr yh)
  )

  ;; Native 1:60 Raft Footing dimensions
  (dl-dim-v "GFC_DIM_60" yfb  y-fm x-toe x-toe (- x-toe 8.5) "")
  (dl-dim-v "GFC_DIM_60" y-fm y-ft x-toe x-s1  (- x-toe 8.5) "")
  (dl-dim-v "GFC_DIM_60" yfb  y-ft (- x-toe 8.5) (- x-toe 8.5) (- x-toe 15.5) "")

  (dl-dim-h "GFC_DIM_60" x-toe x-s1 y-fm y-ft (+ y-ft 6.5) "")
  (dl-dim-h "GFC_DIM_60" x-s2  x-hl y-ft y-fm (+ y-ft 6.5) "")
  (dl-dim-h "GFC_DIM_60" x-toe x-hl y-pcc y-pcc (- y-pcc 11.5) " ")
  (dl-text "DIMENSIONS" (- (* 0.5 (+ x-toe x-hl)) 22.0) (- y-pcc 10.9) 1.95 "12500" 0.0 1 0 0.85)

  ;; PCC callout (cleanly to the right of 12500 text, zero overlap)
  (dl-poly "TEXT_LABELS" (list (list 168.0 y-pcc) (list 168.0 (- y-pcc 6.2)) (list 218.0 (- y-pcc 6.2))) nil)
  (dl-arrow "TEXT_LABELS" 168.0 (- y-pcc 3.8) 168.0 y-pcc 1.55 0.55)
  (dl-text "TEXT_LABELS" 169.5 (- y-pcc 5.2) 1.90 "100mm THK PCC LEVELING" 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" 169.5 (- y-pcc 8.2) 1.90 "COURSE M-15" 0.0 0 0 0.82)
)

(defun dl-draw-abut-shaft-sec-aa (x-s1 x-s2 y-ft y-cb)
  ;; Concentric 1000mm wall abutment shaft + construction joints (strictly below 1890 cap dim)
  (dl-line "CONCRETE" x-s1 y-ft x-s1 y-cb)
  (dl-line "CONCRETE" x-s2 y-ft x-s2 y-cb)

  ;; Construction joints across shaft (y-ft+15 & y-ft+31 -> well below cap underside dims)
  (foreach yc (list (+ y-ft 15.0) (+ y-ft 31.0))
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" x-s1 yc x-s2 yc)
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" x-s1 (+ yc 1.4) x-s2 (+ yc 1.4))
  )

  ;; Centerline of bearing / shaft
  (setq x-cl (* 0.5 (+ x-s1 x-s2)))
  (dl-ltype-line "SECTION_CENTER" "CENTER" x-cl (- y-ft 5.0) x-cl (+ y-cb 62.0))

  ;; Callout for shaft
  (dl-leader-txt "TEXT_LABELS" x-s2 (+ y-ft 23.0) (+ x-s2 6.0) (+ y-ft 23.0) (+ x-s2 36.0)
                 "RCC WALL TYPE" "ABUTMENT SHAFT")
)

(defun dl-draw-abut-cap-sec-aa (x-s1 x-s2 y-cb)
  ;; 600mm deep abutment cap with 100mm front overhang + rear flush with Dirt Wall rear face
  (setq x-cl (* 0.5 (+ x-s1 x-s2))
        x-cf (- x-s1 (/ 100.0 60.0))
        x-ej (+ x-cl (/ 770.0 60.0))
        x-cr (+ x-ej (/ 320.0 60.0))
        y-ct (+ y-cb (/ 600.0 60.0)))

  (dl-rect "CONCRETE" x-cf y-cb x-cr y-ct)
  (dl-hatch-rect-45 "HATCH" x-cf y-cb x-cr y-ct 1.5)
  ;; Rear haunch triangle (570 x 600) beneath cap flush with x-cr
  (dl-poly "CONCRETE" (list (list x-s2 (- y-cb (/ 600.0 60.0))) (list x-cr y-cb) (list x-s2 y-cb)) T)

  ;; Pedestal + POT-PTFE bearing + Girder end outline + Longitudinal seismic stopper
  (setq x-p1 (- x-cl (/ 450.0 60.0))
        x-p2 (+ x-cl (/ 450.0 60.0))
        y-pt (+ y-ct (/ 230.0 60.0))
        y-bt (+ y-pt (/ 120.0 60.0)))
  (dl-rect "CONCRETE" x-p1 y-ct x-p2 y-pt)
  (dl-rect "BEARING_STOPPER" (- x-cl (/ 280.0 60.0)) y-pt (+ x-cl (/ 280.0 60.0)) y-bt)
  (dl-hatch-rect-45 "BEARING_STOPPER" (- x-cl (/ 280.0 60.0)) y-pt (+ x-cl (/ 280.0 60.0)) y-bt 0.6)

  ;; Dashed girder / cross-girder outline resting on bearing
  (setq x-ge (- x-ej (/ 20.0 60.0)))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (- x-cl 4.0) y-bt x-ge y-bt)
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" x-ge y-bt x-ge (+ y-ct 42.0))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (- x-cl 4.0) (+ y-ct 42.0) x-ge (+ y-ct 42.0))

  ;; Hatched Longitudinal Seismic Stopper (520 wide x 750 above cap)
  (setq x-st1 (- x-ej (/ 540.0 60.0))
        x-st2 (- x-ej (/ 20.0 60.0))
        y-stt (+ y-ct (/ 950.0 60.0)))
  (dl-rect "BEARING_STOPPER" x-st1 y-ct x-st2 y-stt)
  (dl-hatch-rect-45 "HATCH" x-st1 y-ct x-st2 y-stt 1.6)

  ;; Dimensions around Cap & Pedestal (1:60)
  (dl-dim-v "GFC_DIM_60" y-cb y-ct x-cf x-cf (- x-cf 5.5) "")
  (dl-dim-v "GFC_DIM_60" y-ct y-bt x-p1 x-p1 (- x-cf 5.5) "350")
  (dl-text "TEXT_LABELS" (- x-cf 16.5) (+ y-ct 2.2) 1.80 "(MIN.)" 0.0 0 0 0.82)

  (dl-dim-h "GFC_DIM_60" x-cf x-s1 y-cb y-cb (- y-cb 11.5) " ")
  (dl-text "DIMENSIONS" (- x-cf 2.5) (- y-cb 10.9) 1.85 "100" 0.0 2 0 0.82)
  (dl-dim-h "GFC_DIM_60" x-s1 x-s2 y-cb y-cb (- y-cb 11.5) "")
  (dl-dim-h "GFC_DIM_60" x-s2 x-cr y-cb y-cb (- y-cb 11.5) "570")
  (dl-dim-h "GFC_DIM_60" x-cf x-cr (- y-cb 11.5) (- y-cb 11.5) (- y-cb 18.0) "1890")
  (dl-dim-v "GFC_DIM_60" (- y-cb (/ 600.0 60.0)) y-cb x-cr x-cr (+ x-cr 7.2) "")

  ;; Callouts
  (dl-leader-txt "TEXT_LABELS" (- x-cl 1.5) (+ y-pt 0.8) (- x-cf 6.0) (+ y-ct 34.0) (- x-cf 28.0)
                 "POT-PTFE/SPHERICAL" "BEARING (TYP.)")
  (dl-leader-txt "TEXT_LABELS" x-p1 (+ y-ct 2.0) (- x-cf 6.0) (+ y-ct 23.0) (- x-cf 28.0)
                 "BEARING" "PEDESTAL")
  (dl-leader-txt "TEXT_LABELS" (+ x-st1 3.5) (+ y-ct 5.0) (+ x-cr 10.0) (+ y-ct 9.5) (+ x-cr 43.0)
                 "LONGITUDINAL SEISMIC" "STOPPER")
  (dl-leader-txt "TEXT_LABELS" (- x-cr 2.5) (+ y-cb 4.0) (+ x-cr 10.0) (+ y-cb 4.0) (+ x-cr 40.0)
                 "ABUTMENT CAP" "")
)

(defun dl-draw-dirt-wall-sec-aa (x-cl y-ct)
  ;; Dirt wall (300mm stem + 300x300 approach bracket + 40mm exp joint), rear flush with cap x-cr
  (setq x-ej  (+ x-cl (/ 770.0 60.0))
        x-ge  (- x-ej (/ 20.0 60.0))
        x-dw1 (+ x-ej (/ 20.0 60.0))
        x-dw2 (+ x-dw1 (/ 300.0 60.0))
        x-dw3 (+ x-dw2 (/ 300.0 60.0))
        y-dwt (+ y-ct (/ 2520.0 60.0))
        y-b1  (- y-dwt (/ 300.0 60.0))
        y-b2  (- y-b1  (/ 300.0 60.0))
        y-b3  (- y-b2  (/ 300.0 60.0)))

  (dl-poly "CONCRETE"
    (list
      (list x-dw1 y-ct)
      (list x-dw1 y-dwt)
      (list x-dw2 y-dwt)
      (list x-dw2 y-b1)
      (list x-dw3 y-b1)
      (list x-dw3 y-b2)
      (list x-dw2 y-b3)
      (list x-dw2 y-ct)
    )
    T
  )

  ;; Expansion joint centerline + A1/A2 grid bubble
  (dl-axis-bubble x-ej (+ y-dwt 23.0) 5.2 "A1/A2" y-ct (+ y-dwt 17.8))

  ;; Top dimensions: 600, 770, 40 EXP. JOINT (with extension lines & arrows), 300+300
  (setq x-cf (- x-cl (/ 600.0 60.0)))
  (dl-dim-h "GFC_DIM_60" x-cf x-cl (+ y-ct 10.0) (+ y-dwt 9.5) (+ y-dwt 9.0) "")
  (dl-dim-h "GFC_DIM_60" x-cl x-ej (+ y-dwt 9.5) (+ y-dwt 9.5) (+ y-dwt 9.0) "")
  (dl-text "TEXT_LABELS" (- x-cl 22.0) (+ y-dwt 12.2) 1.80 "C/L OF BEARING" 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" (- x-ej 26.0) (+ y-dwt 15.6) 1.80 "C/L OF EXPANSION JOINT" 0.0 0 0 0.82)

  ;; Explicit 40 EXP. JOINT arrows & extension lines
  (dl-line "DIMENSIONS" x-ge  (+ y-ct 42.5) x-ge  (+ y-dwt 14.2))
  (dl-line "DIMENSIONS" x-dw1 (+ y-dwt 0.6) x-dw1 (+ y-dwt 14.2))
  (dl-line "DIMENSIONS" (- x-ge 3.5) (+ y-dwt 13.0) (+ x-dw1 14.0) (+ y-dwt 13.0))
  (dl-arrow "DIMENSIONS" (- x-ge 3.0) (+ y-dwt 13.0) x-ge  (+ y-dwt 13.0) 1.45 0.48)
  (dl-arrow "DIMENSIONS" (+ x-dw1 3.0) (+ y-dwt 13.0) x-dw1 (+ y-dwt 13.0) 1.45 0.48)
  (dl-text "DIMENSIONS" (+ x-dw1 9.0) (+ y-dwt 13.6) 1.80 "40" 0.0 1 0 0.82)
  (dl-text "TEXT_LABELS" (+ x-dw1 9.0) (+ y-dwt 10.2) 1.75 "EXP. JOINT" 0.0 1 0 0.82)

  ;; Clean non-colliding 300+300 horizontal & 300/300/300 vertical approach-bracket dimensions
  (dl-line "DIMENSIONS" x-dw1 (+ y-dwt 0.6) x-dw1 (+ y-dwt 5.6))
  (dl-line "DIMENSIONS" x-dw2 (+ y-dwt 0.6) x-dw2 (+ y-dwt 5.6))
  (dl-line "DIMENSIONS" x-dw3 (+ y-b1  0.6) x-dw3 (+ y-dwt 5.6))
  (dl-line "DIMENSIONS" x-dw1 (+ y-dwt 4.5) x-dw3 (+ y-dwt 4.5))
  (dl-line "DIMENSIONS" (- x-dw1 0.8) (+ y-dwt 3.7) (+ x-dw1 0.8) (+ y-dwt 5.3))
  (dl-line "DIMENSIONS" (- x-dw2 0.8) (+ y-dwt 3.7) (+ x-dw2 0.8) (+ y-dwt 5.3))
  (dl-line "DIMENSIONS" (- x-dw3 0.8) (+ y-dwt 3.7) (+ x-dw3 0.8) (+ y-dwt 5.3))
  (dl-text "DIMENSIONS" (* 0.5 (+ x-dw1 x-dw2)) (+ y-dwt 5.1) 1.65 "300" 0.0 1 0 0.80)
  (dl-text "DIMENSIONS" (* 0.5 (+ x-dw2 x-dw3)) (+ y-dwt 5.1) 1.65 "300" 0.0 1 0 0.80)

  (setq xv3 (+ x-dw3 3.6))
  (dl-line "DIMENSIONS" (+ x-dw2 0.6) y-dwt (+ xv3 1.0) y-dwt)
  (dl-line "DIMENSIONS" (+ x-dw3 0.6) y-b1  (+ xv3 1.0) y-b1)
  (dl-line "DIMENSIONS" (+ x-dw3 0.6) y-b2  (+ xv3 1.0) y-b2)
  (dl-line "DIMENSIONS" (+ x-dw2 0.6) y-b3  (+ xv3 1.0) y-b3)
  (dl-line "DIMENSIONS" xv3 y-b3 xv3 y-dwt)
  (foreach yt3 (list y-dwt y-b1 y-b2 y-b3)
    (dl-line "DIMENSIONS" (- xv3 0.7) (- yt3 0.7) (+ xv3 0.7) (+ yt3 0.7))
  )
  (dl-text "DIMENSIONS" (+ xv3 1.4) (* 0.5 (+ y-b1 y-dwt)) 1.65 "300" 0.0 0 2 0.82)
  (dl-text "DIMENSIONS" (+ xv3 1.4) (* 0.5 (+ y-b2 y-b1))  1.65 "300" 0.0 0 2 0.82)
  (dl-text "DIMENSIONS" (+ xv3 1.4) (* 0.5 (+ y-b3 y-b2))  1.65 "300" 0.0 0 2 0.82)

  (dl-leader-txt "TEXT_LABELS" (+ x-dw1 2.5) (+ y-ct 16.5) (+ x-dw3 4.0) (+ y-ct 16.5) (+ x-dw3 26.0)
                 "DIRT WALL" "")
)

(defun dl-draw-return-wall-sec-aa (x-dw2 x-hl y-fm y-dwt)
  ;; Solid Return Wall elevation outline behind Dirt Wall + staggered 1000 C/C weep holes strictly above 9000 dim
  (dl-poly "CONCRETE"
    (list
      (list x-dw2 y-dwt)
      (list x-hl  y-dwt)
      (list x-hl  y-fm)
    )
    nil
  )

  ;; Staggered grid of 100mm dia weep holes @ 1000mm C/C (16.667 mm @ 1:60), strictly above y-ft + 9000 dim
  (setq y-ft-loc (+ y-fm (/ 1000.0 60.0))
        rwh 0.82)
  (foreach row '(0 1 2 3 4)
    (setq yw (+ y-ft-loc 16.0 (* row 16.667)))
    (if (< yw (- y-dwt 2.0))
      (progn
        (setq xstart (if (= (rem row 2) 0) (+ x-dw2 32.0) (+ x-dw2 40.333)))
        (setq xw xstart)
        (while (< xw (- x-hl 12.0))
          (dl-circle "CONCRETE" xw yw rwh)
          (setq xw (+ xw 16.667))
        )
      )
    )
  )

  ;; 1000 (TYP.) horizontal & vertical weep-hole spacing dimensions (zero overlap with 9000 dim)
  (setq xw1 (+ x-dw2 48.667) xw2 (+ xw1 16.667) yw1 (+ y-ft-loc 32.667))
  (dl-dim-h "GFC_DIM_60" xw1 xw2 yw1 yw1 (- yw1 5.0) "")
  (dl-text "TEXT_LABELS" (* 0.5 (+ xw1 xw2)) (- yw1 7.8) 1.80 "(TYP.)" 0.0 1 0 0.82)

  (setq yv1 (+ y-ft-loc 49.334) yv2 (+ yv1 16.667) xv1 (+ x-dw2 65.334))
  (dl-dim-v "GFC_DIM_60" yv1 yv2 xv1 xv1 (- xv1 5.2) "")
  (dl-text "TEXT_LABELS" (- xv1 2.2) (* 0.5 (+ yv1 yv2)) 1.80 "(TYP.)" 90.0 1 0 0.82)

  ;; Return wall & Weep hole callouts + Section C marker (with bottom L-tick)
  (dl-leader-txt "TEXT_LABELS" x-hl (- y-dwt 52.0) (+ x-hl 5.0) (- y-dwt 52.0) (+ x-hl 32.0)
                 "RCC SOLID" "RETURN WALL")
  (setq xwh-a (+ x-dw2 82.001) ywh-a (+ y-ft-loc 32.667)
        xwh-b (+ x-dw2 73.667) ywh-b (+ y-ft-loc 16.0))
  (dl-poly "TEXT_LABELS" (list (list xwh-a ywh-a) (list (+ x-hl 5.5) (+ y-ft-loc 22.0)) (list (+ x-hl 31.0) (+ y-ft-loc 22.0))) nil)
  (dl-arrow "TEXT_LABELS" (+ x-hl 5.5) (+ y-ft-loc 22.0) xwh-a ywh-a 1.6 0.55)
  (dl-line "TEXT_LABELS" (+ x-hl 5.5) (+ y-ft-loc 22.0) xwh-b ywh-b)
  (dl-arrow "TEXT_LABELS" (+ x-hl 5.5) (+ y-ft-loc 22.0) xwh-b ywh-b 1.6 0.55)
  (dl-text "TEXT_LABELS" (+ x-hl 6.5) (+ y-ft-loc 22.8) 1.85 "WEEP HOLES" 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" (+ x-hl 6.5) (+ y-ft-loc 19.8) 1.85 "(TYP.)" 0.0 0 0 0.82)

  (dl-sec-flag-circle 218.0 (+ y-dwt 19.5) 5.2 "C" 180.0)
  (dl-line "SECTION_CENTER" 218.0 (+ y-dwt 3.0) 218.0 (+ y-dwt 14.3))
  ;; Matching bottom Section-C cut L-bar below footing
  (dl-solid4 "SECTION_CENTER" 217.4 369.5 218.6 369.5 218.6 375.0 217.4 375.0)
  (dl-solid4 "SECTION_CENTER" 213.8 369.5 218.6 369.5 218.6 370.7 213.8 370.7)
)

(defun dl-draw-section-aa ()
  (setq x0 56.0 yfb 394.0)
  (dl-draw-raft-footing-sec-aa x0 yfb)
  (setq x-s1 (+ x0 (/ 2500.0 60.0))
        x-s2 (+ x-s1 (/ 1000.0 60.0))
        x-hl (+ x-s2 (/ 9000.0 60.0))
        y-fm (+ yfb (/ 1000.0 60.0))
        y-ft (+ y-fm (/ 1000.0 60.0))
        y-cb 488.05
        y-ct (+ y-cb (/ 600.0 60.0))
        x-cl (* 0.5 (+ x-s1 x-s2))
        x-dw2 (+ x-cl (/ 770.0 60.0) (/ 320.0 60.0))
        y-dwt (+ y-ct (/ 2520.0 60.0)))
  (dl-draw-abut-shaft-sec-aa x-s1 x-s2 y-ft y-cb)
  (dl-draw-abut-cap-sec-aa x-s1 x-s2 y-cb)
  (dl-draw-dirt-wall-sec-aa x-cl y-ct)
  (dl-draw-return-wall-sec-aa x-dw2 x-hl y-fm y-dwt)
  (dl-title-bubble 160.0 368.0 3.2 "SECTION A-A" "(SCALE-1:60)")
)

;; ============================================================================
;; 3. SECTION B-B, SECTION C-C & ABUTMENT CAP PLAN (SCALE 1:75)
;; ============================================================================

(defun dl-hatch-battered-wall (lay xb1 xb2 xt1 xt2 y1 y2 step)
  ;; Clipped horizontal-band / diagonal hatch strictly inside trapezoid (xb1..xb2 at y1, xt1..xt2 at y2)
  (setq hh (- y2 y1) sy (+ y1 0.8))
  (while (< sy (- y2 0.4))
    (setq tf (/ (- sy y1) hh)
          xl (+ xb1 (* tf (- xt1 xb1)))
          xr (+ xb2 (* tf (- xt2 xb2)))
          ty (min (- y2 0.2) (+ sy (* 0.85 (- xr xl))))
          tf2 (/ (- ty y1) hh)
          xr2 (+ xb2 (* tf2 (- xt2 xb2))))
    (dl-line lay xl sy xr2 ty)
    (setq sy (+ sy step))
  )
)

(defun dl-draw-section-bb ()
  ;; Front elevation of Wall Abutment + Raft Footing (Scale 1:75: 8400 -> 112.0 mm)
  (setq x0 388.0
        x1 (+ x0 (/ 8400.0 75.0))
        xc (* 0.5 (+ x0 x1))
        yfb 392.0
        ypcc (- yfb (/ 100.0 75.0))
        yfm (+ yfb (/ 1000.0 75.0))
        yft (+ yfm (/ 1000.0 75.0))
        ycb 486.0
        yct (+ ycb (/ 600.0 75.0))
        ydt 550.0)

  ;; PCC + 8400x2000 Raft Footing (with clear text gaps so lines do not strike through text)
  (dl-pcc-stipple (- x0 1.8) ypcc (+ x1 1.8) yfb 3.0)
  (dl-rect "CONCRETE" x0 yfb x1 yft)
  (dl-line "CONCRETE" x0 yfm x1 yfm)
  (dl-hatch-rect-45 "HATCH" x0 yfb x1 yfm 2.1)
  (foreach frac '(0.16 0.32 0.48 0.64 0.80)
    (setq yh (+ yfm (* frac (- yft yfm))))
    (if (and (> yh (+ yfm 2.8)) (< yh (+ yfm 9.8)))
      (progn
        (dl-line "HATCH" x0 yh (- xc 24.0) yh)
        (dl-line "HATCH" (+ xc 24.0) yh x1 yh)
      )
      (dl-line "HATCH" x0 yh x1 yh)
    )
  )
  (dl-text "TEXT_LABELS" xc (+ yfm 8.2) 1.95 "8400" 0.0 1 2 0.85)
  (dl-text "TEXT_LABELS" xc (+ yfm 4.6) 1.95 "RCC WALL TYPE ABUTMENT" 0.0 1 2 0.84)

  ;; Left & Right battered Return Walls (450 top -> 850 base) — Strictly clipped trapezoid hatch!
  (setq wt (/ 450.0 75.0) wb (/ 850.0 75.0))
  (dl-poly "CONCRETE" (list (list x0 yft) (list (+ x0 wb) yft) (list (+ x0 wt) ydt) (list x0 ydt)) T)
  (dl-poly "CONCRETE" (list (list (- x1 wb) yft) (list x1 yft) (list x1 ydt) (list (- x1 wt) ydt)) T)
  (dl-hatch-battered-wall "HATCH" x0 (+ x0 wb) x0 (+ x0 wt) yft ydt 1.9)
  (dl-hatch-battered-wall "HATCH" (- x1 wb) x1 (- x1 wt) x1 yft ydt 1.9)

  ;; Full-width Abutment Cap (8400 x 600)
  (dl-rect "CONCRETE" x0 ycb x1 yct)
  (dl-hatch-rect-45 "HATCH" x0 ycb x1 yct 1.5)

  ;; Deck / Dirt-wall background dashed lines at top + camber crown
  (dl-poly "CONCRETE" (list (list (+ x0 wt) ydt) (list xc (+ ydt 1.8)) (list (- x1 wt) ydt)) nil)
  (foreach dy '(4.2 8.2 12.2)
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (+ x0 wt) (- ydt dy) (- x1 wt) (- ydt dy))
  )

  ;; 3 Bearing Pedestals (H1, H2, H3 @ 3000 C/C) with true vertical H1/H2/H3 dimension callouts
  (setq xg1 (- xc (/ 3000.0 75.0))
        xg2 xc
        xg3 (+ xc (/ 3000.0 75.0))
        pw  (/ 900.0 75.0))
  (foreach gp (list (list xg1 4.67 "H1") (list xg2 5.67 "H2") (list xg3 4.67 "H3"))
    (setq gx (car gp) gh (cadr gp) glbl (caddr gp))
    (dl-rect "CONCRETE" (- gx (* 0.5 pw)) yct (+ gx (* 0.5 pw)) (+ yct (- gh 1.1)))
    (dl-rect "BEARING_STOPPER" (- gx 3.2) (+ yct (- gh 1.1)) (+ gx 3.2) (+ yct gh))
    (dl-solid4 "BEARING_STOPPER" (- gx 3.2) (+ yct (- gh 1.1)) (+ gx 3.2) (+ yct (- gh 1.1)) (+ gx 3.2) (+ yct gh) (- gx 3.2) (+ yct gh))
    (dl-ltype-line "SECTION_CENTER" "CENTER" gx (- ycb 18.0) gx (+ yct 12.0))
    ;; True vertical dimension line for H1, H2, H3 on left of pedestal
    (dl-line "DIMENSIONS" (- gx 3.2) (+ yct gh) (- gx 9.2) (+ yct gh))
    (dl-line "DIMENSIONS" (- gx 8.0) yct (- gx 8.0) (+ yct gh))
    (dl-arrow "DIMENSIONS" (- gx 8.0) (+ yct 2.2) (- gx 8.0) yct 1.25 0.42)
    (dl-arrow "DIMENSIONS" (- gx 8.0) (+ yct gh -2.2) (- gx 8.0) (+ yct gh) 1.25 0.42)
    (dl-text "DIMENSIONS" (- gx 9.2) (+ yct (* 0.5 gh)) 1.75 glbl 90.0 1 0 0.82)
  )

  ;; 2 Inner Transverse Stoppers (800mm high) at mid-bays + Bold upward Jack arrows
  (foreach xs (list (- xc (/ 1500.0 75.0)) (+ xc (/ 1500.0 75.0)))
    (dl-rect "BEARING_STOPPER" (- xs 5.33) yct (+ xs 5.33) (+ yct (/ 800.0 75.0)))
    (dl-crosshatch-rect "HATCH" (- xs 5.33) yct (+ xs 5.33) (+ yct (/ 800.0 75.0)) 1.5)
    ;; Bold upward jacking / seismic direction arrow inside stopper block
    (dl-solid4 "SECTION_CENTER" (- xs 0.7) (+ yct 1.2) (+ xs 0.7) (+ yct 1.2) (+ xs 0.7) (+ yct 6.8) (- xs 0.7) (+ yct 6.8))
    (dl-solid3 "SECTION_CENTER" xs (+ yct 9.4) (- xs 2.1) (+ yct 6.5) (+ xs 2.1) (+ yct 6.5))
    (dl-ltype-line "SECTION_CENTER" "CENTER" xs (- ycb 6.0) xs (+ yct 14.0))
  )
  ;; 2 Outer Longitudinal-cum-Transverse Stoppers
  (dl-rect "BEARING_STOPPER" x0 yct (+ x0 8.0) (+ yct (/ 950.0 75.0)))
  (dl-crosshatch-rect "HATCH" x0 yct (+ x0 8.0) (+ yct (/ 950.0 75.0)) 1.5)
  (dl-rect "BEARING_STOPPER" (- x1 8.0) yct x1 (+ yct (/ 950.0 75.0)))
  (dl-crosshatch-rect "HATCH" (- x1 8.0) yct x1 (+ yct (/ 950.0 75.0)) 1.5)

  ;; Centerline of Carriageway + G.L. + Weep holes
  (dl-ltype-line "SECTION_CENTER" "CENTER" xc (- yfb 3.0) xc (+ ydt 18.0))
  (dl-text "TEXT_LABELS" (+ xc 1.2) (+ ydt 15.0) 1.90 "C/L OF CARRIAGEWAY" 0.0 0 0 0.84)
  (dl-gl-symbol (- x0 9.5) 451.0 1.0)
  (dl-gl-symbol x1 451.0 1.0)
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (+ x0 wb) 451.0 (- x1 wb) 451.0)

  (foreach xw '(408.0 422.0 436.0 450.0 464.0 478.0)
    (dl-circle "CONCRETE" xw 440.0 0.72)
  )
  (foreach xw '(415.0 429.0 443.0 457.0 471.0)
    (dl-circle "CONCRETE" xw 427.0 0.72)
  )

  ;; Native 1:75 Dimensions
  (dl-dim-h "GFC_DIM_75" x0 x1 ydt ydt (+ ydt 26.0) "")
  (dl-text "TEXT_LABELS" xc (+ ydt 23.2) 1.90 "DECK WIDTH" 0.0 1 0 0.84)
  (dl-dim-h "GFC_DIM_75" x0 (+ x0 wt) ydt ydt (+ ydt 16.5) "")
  (dl-dim-h "GFC_DIM_75" (- x1 wt) x1 ydt ydt (+ ydt 16.5) "")

  (dl-dim-h "GFC_DIM_75" xg1 xg2 ycb ycb (- ycb 18.0) "")
  (dl-dim-h "GFC_DIM_75" xg2 xg3 ycb ycb (- ycb 18.0) "")
  (dl-text "TEXT_LABELS" (* 0.5 (+ xg1 xg2)) (- ycb 21.0) 1.80 "C/C GIRDER" 0.0 1 0 0.82)
  (dl-text "TEXT_LABELS" (* 0.5 (+ xg2 xg3)) (- ycb 21.0) 1.80 "C/C GIRDER" 0.0 1 0 0.82)
  (dl-dim-h "GFC_DIM_75" (+ xc (/ 1500.0 75.0)) xg3 ycb ycb (- ycb 9.0) "")
  (dl-text "TEXT_LABELS" (+ xc 30.0) (- ycb 12.0) 1.75 "(TYP.)" 0.0 1 0 0.82)
  (dl-text "TEXT_LABELS" (- xc 24.0) (- ycb 5.5) 1.80 "C/L OF JACK" 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" (- xg1 2.0) (- ycb 12.0) 1.80 "C/L OF BRG." 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" (+ xc 1.0)  (- ycb 26.0) 1.80 "C/L OF LONGITUDINAL GIRDER (TYP.)" 0.0 0 0 0.80)

  ;; Clean 850 base width dimensions outside/below return wall hatch so text is 100% crisp
  (dl-dim-h "GFC_DIM_75" x0 (+ x0 wb) yft yft (+ yft 6.5) "")
  (dl-dim-h "GFC_DIM_75" (- x1 wb) x1 yft yft (+ yft 6.5) "")
  (dl-dim-h "GFC_DIM_75" x0 x1 yfb yfb (+ yfb 4.2) "")

  (dl-dim-v "GFC_DIM_75" yfb yfm x1 x1 (+ x1 6.5) "")
  (dl-dim-v "GFC_DIM_75" yfm yft x1 x1 (+ x1 6.5) "")
  (dl-dim-v "GFC_DIM_75" yfb yft (+ x1 6.5) (+ x1 6.5) (+ x1 13.0) "")
  (dl-dim-v "GFC_DIM_75" ycb yct x1 x1 (+ x1 5.5) "")

  ;; Left annotations
  (dl-leader-txt "TEXT_LABELS" (+ x0 1.5) (+ yct 4.0) (- x0 12.0) (+ ycb 4.0) (- x0 52.0)
                 "LONGITUDINAL CUM" "TRANSVERSE SEISMIC STOPPER (TYP.)")
  (dl-text "TEXT_LABELS" (- x0 29.0) (+ yfb 1.5) 1.80 "FOUNDING LVL." 0.0 0 0 0.82)
  (dl-poly "TEXT_LABELS" (list (list (+ x0 12.0) ypcc) (list (+ x0 12.0) (- ypcc 5.2)) (list (+ x0 58.0) (- ypcc 5.2))) nil)
  (dl-arrow "TEXT_LABELS" (+ x0 12.0) (- ypcc 3.2) (+ x0 12.0) ypcc 1.5 0.52)
  (dl-text "TEXT_LABELS" (+ x0 13.2) (- ypcc 4.5) 1.80 "100mm THK PCC LEVELING" 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" (+ x0 13.2) (- ypcc 7.2) 1.80 "COURSE M-15" 0.0 0 0 0.82)

  (dl-title-bubble 444.0 366.0 3.2 "SECTION B-B" "(SCALE-1:75)")
)

(defun dl-draw-section-cc ()
  ;; Return Wall Cross-Section (Scale 1:75: 450 top, 850 base, 600 filter media, 100 PCC)
  (setq x-out 642.0
        x-top (- x-out (/ 450.0 75.0))
        x-bas (- x-out (/ 850.0 75.0))
        x-cut 586.0
        yfb   393.0
        ypcc  (- yfb (/ 100.0 75.0))
        yft   416.0
        ytop  571.0
        w-fil (/ 600.0 75.0))

  ;; PCC + Footing base with left break line
  (dl-pcc-stipple x-cut ypcc (+ x-out 2.0) yfb 3.0)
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
  (dl-break-v "CONCRETE_HIDDEN" x-cut (- ypcc 2.0) (+ yft 3.0))

  ;; 600mm thick Filter Media band along battered earth face (packed cobble circles up to ytop-3.5)
  (setq x-f1 (- x-bas w-fil)
        y-ft2 (- ytop 3.5)
        tf-top (/ (- y-ft2 yft) (- ytop yft))
        x-top2 (+ x-bas (* tf-top (- x-top x-bas)))
        x-f2 (- x-top2 w-fil))
  (dl-poly "EARTH_FILTER" (list (list x-f1 yft) (list x-bas yft) (list x-top2 y-ft2) (list x-f2 y-ft2)) T)
  (setq yf (+ yft 1.1) rstep 2.05)
  (while (< yf (- y-ft2 0.8))
    (setq tf (/ (- yf yft) (- ytop yft))
          x-in (+ x-bas (* tf (- x-top x-bas)))
          x-ou (- x-in w-fil))
    (foreach cf '(0.17 0.50 0.83)
      (dl-circle "EARTH_FILTER" (+ x-ou (* cf w-fil)) yf 0.88)
    )
    (setq yf (+ yf rstep))
  )

  ;; 4 sloped Weep Holes across Return Wall stem (Slope 1 in 20)
  (foreach yw '(455.0 488.0 521.0 554.0)
    (setq tf (/ (- yw yft) (- ytop yft))
          xw (+ x-bas (* tf (- x-top x-bas))))
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" xw (+ yw 0.5) x-out (+ yw 0.1))
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" xw (- yw 0.9) x-out (- yw 1.3))
  )

  ;; G.L. & Founding Level markers (inverted triangle seated directly on yfb dashed datum!)
  (dl-gl-symbol x-out 456.0 1.0)
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (+ x-out 2.5) yfb (+ x-out 36.0) yfb)
  (dl-solid3 "TEXT_LABELS" (+ x-out 10.0) yfb (+ x-out 8.0) (+ yfb 3.5) (+ x-out 12.0) (+ yfb 3.5))
  (dl-text "TEXT_LABELS" (+ x-out 13.5) (+ yfb 3.8) 1.90 "FOUNDING LEVEL" 0.0 0 0 0.84)

  ;; Dimensions (1:75)
  (dl-dim-h "GFC_DIM_75" x-top x-out ytop ytop (+ ytop 4.8) "")
  (dl-dim-h "GFC_DIM_75" x-bas x-out yft  yft  (- yft 7.0) "")
  (dl-dim-v "GFC_DIM_75" yfb yft x-cut x-cut (- x-cut 6.5) "VARIES")

  ;; Callouts
  (dl-leader-txt "TEXT_LABELS" (- x-bas 4.0) 462.0 (- x-bas 12.0) 462.0 (- x-bas 42.0)
                 "600 THICK" "FILTER MEDIA")
  (dl-poly "TEXT_LABELS" (list (list x-out 538.0) (list (+ x-out 12.0) 530.0) (list (+ x-out 38.0) 530.0)) nil)
  (dl-arrow "TEXT_LABELS" (+ x-out 12.0) 530.0 x-out 538.0 1.55 0.52)
  (dl-line "TEXT_LABELS" (+ x-out 12.0) 530.0 x-out 521.0)
  (dl-arrow "TEXT_LABELS" (+ x-out 12.0) 530.0 x-out 521.0 1.55 0.52)
  (dl-text "TEXT_LABELS" (+ x-out 13.0) 531.0 1.85 "WEEP HOLES" 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" (+ x-out 13.0) 528.2 1.85 "SLOPE 1 IN 20" 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" (+ x-out 13.0) 525.4 1.85 "(TYP.)" 0.0 0 0 0.82)

  (dl-leader-txt "TEXT_LABELS" x-out 434.0 (+ x-out 6.5) 434.0 (+ x-out 32.0)
                 "RCC SOLID" "RETURN WALL")
  (dl-leader-txt "TEXT_LABELS" (+ x-out 1.0) ypcc (+ x-out 6.5) (- ypcc 6.0) (+ x-out 42.0)
                 "100 THICK PCC M15" "LEVELLING COURSE")

  (dl-title-bubble 616.0 375.0 3.1 "SECTION C-C" "(SCALE-1:75)")
)

(defun dl-draw-abut-cap-plan ()
  ;; Vertical Plan of Abutment Cap A1/A2 (Scale 1:75: 2000 x 8400 -> 26.67 x 112.0 mm)
  (setq x0 756.0
        w-cap (/ 2000.0 75.0)
        x1 (+ x0 w-cap)
        x-brg (+ x0 (/ 650.0 75.0))
        x-ej  (+ x-brg (/ 900.0 75.0))
        x-dw  (+ x-ej (/ 80.0 75.0))
        y0 398.0
        y1 (+ y0 (/ 8400.0 75.0))
        yc (* 0.5 (+ y0 y1))
        yg1 (- yc (/ 3000.0 75.0))
        yg2 yc
        yg3 (+ yc (/ 3000.0 75.0))
        pw (/ 900.0 75.0)
        bw (/ 560.0 75.0))

  (dl-rect "CONCRETE" x0 y0 x1 y1)
  (dl-line "CONCRETE" x-ej y0 x-ej y1)
  (dl-line "CONCRETE" x-dw y0 x-dw y1)
  (dl-hatch-rect-45 "HATCH" x0 y0 x-ej y1 2.4)

  ;; Centerlines
  (dl-ltype-line "SECTION_CENTER" "CENTER" x-brg (- y0 4.0) x-brg (+ y1 28.0))
  (dl-ltype-line "SECTION_CENTER" "CENTER" x-ej  (- y0 6.0) x-ej  (+ y1 38.0))
  (dl-ltype-line "SECTION_CENTER" "CENTER" (- x0 23.0) yc (+ x1 4.0) yc)

  ;; 3 Bearing Pedestals (900x900 outer + 560x560 inner crosshatched bearing pad)
  (foreach gy (list yg1 yg2 yg3)
    (dl-rect "CONCRETE" (- x-brg (* 0.5 pw)) (- gy (* 0.5 pw)) (+ x-brg (* 0.5 pw)) (+ gy (* 0.5 pw)))
    (dl-rect "BEARING_STOPPER" (- x-brg (* 0.5 bw)) (- gy (* 0.5 bw)) (+ x-brg (* 0.5 bw)) (+ gy (* 0.5 bw)))
    (dl-crosshatch-rect "BEARING_STOPPER" (- x-brg (* 0.5 bw)) (- gy (* 0.5 bw)) (+ x-brg (* 0.5 bw)) (+ gy (* 0.5 bw)) 1.15)
    (dl-ltype-line "SECTION_CENTER" "CENTER" (- x0 10.5) gy (+ x1 2.0) gy)
  )

  ;; 2 Outer Longitudinal Stoppers + 2 Inner Transverse Stoppers (clear right of jack circles!) + 2 Jack dots
  (foreach sy (list (+ y0 4.8) (- y1 4.8))
    (dl-rect "BEARING_STOPPER" (- x-ej 7.0) (- sy 3.6) (- x-ej 0.3) (+ sy 3.6))
    (dl-crosshatch-rect "BEARING_STOPPER" (- x-ej 7.0) (- sy 3.6) (- x-ej 0.3) (+ sy 3.6) 1.25)
  )
  (foreach jy (list (- yc (/ 1500.0 75.0)) (+ yc (/ 1500.0 75.0)))
    (dl-dot-on "SECTION_CENTER" x-brg jy 1.45)
    (dl-ltype-line "SECTION_CENTER" "CENTER" (- x0 5.5) jy (+ x-brg 2.0) jy)
    (dl-rect "BEARING_STOPPER" (+ x-brg 2.8) (- jy 4.4) (- x-ej 0.4) (+ jy 4.4))
    (dl-crosshatch-rect "BEARING_STOPPER" (+ x-brg 2.8) (- jy 4.4) (- x-ej 0.4) (+ jy 4.4) 1.25)
  )

  ;; Section B flag at top + bottom cut L-tail
  (dl-sec-flag-circle x-ej (+ y1 46.0) 4.8 "B" 180.0)
  (dl-solid4 "SECTION_CENTER" (- x-ej 0.5) (- y0 6.5) (+ x-ej 0.5) (- y0 6.5) (+ x-ej 0.5) (- y0 1.5) (- x-ej 0.5) (- y0 1.5))
  (dl-solid4 "SECTION_CENTER" (- x-ej 4.2) (- y0 6.5) (+ x-ej 0.5) (- y0 6.5) (+ x-ej 0.5) (- y0 5.3) (- x-ej 4.2) (- y0 5.3))

  ;; Top & Bottom Horizontal Dimensions (1:75) + 80 EXP. GAP arrows
  (dl-dim-h "GFC_DIM_75" x0    x-brg y1 y1 (+ y1 14.5) "")
  (dl-dim-h "GFC_DIM_75" x-brg x-ej  y1 y1 (+ y1 14.5) "")
  (dl-dim-h "GFC_DIM_75" x-dw  x1    y1 y1 (+ y1 14.5) "350")
  (dl-line "DIMENSIONS" x-ej (+ y1 0.5) x-ej (+ y1 10.5))
  (dl-line "DIMENSIONS" x-dw (+ y1 0.5) x-dw (+ y1 10.5))
  (dl-line "DIMENSIONS" (- x-ej 3.0) (+ y1 9.2) (+ x-dw 16.0) (+ y1 9.2))
  (dl-arrow "DIMENSIONS" (- x-ej 2.6) (+ y1 9.2) x-ej (+ y1 9.2) 1.25 0.42)
  (dl-arrow "DIMENSIONS" (+ x-dw 2.6) (+ y1 9.2) x-dw (+ y1 9.2) 1.25 0.42)
  (dl-text "TEXT_LABELS" (+ x1 2.0) (+ y1 9.8) 1.70 "80 EXP. GAP" 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" (- x-brg 16.5) (+ y1 21.8) 1.80 "C/L OF BEARING" 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" (- x-ej  22.5) (+ y1 29.5) 1.80 "C/L OF EXPANSION JOINT" 0.0 0 0 0.82)
  (dl-dim-h "GFC_DIM_75" x0 x1 y0 y0 (- y0 8.5) "")

  ;; Left Vertical Dimensions (1:75) — Clean 4-tier non-overlapping separation
  (dl-dim-v "GFC_DIM_75" yg2 (+ yc (/ 1500.0 75.0)) x0 x0 (- x0 4.5) "")
  (dl-dim-v "GFC_DIM_75" yg1 yg2 x0 x0 (- x0 11.2) "3000 C/C GIRDER")
  (dl-dim-v "GFC_DIM_75" yg2 yg3 x0 x0 (- x0 11.2) "3000 C/C GIRDER")
  (dl-dim-v "GFC_DIM_75" y0  y1  (- x0 11.2) (- x0 11.2) (- x0 19.2) "8400 (LENGTH OF ABUTMENT CAP)")
  (dl-text "TEXT_LABELS" (- x0 25.5) (+ yc 3.0) 1.80 "C/L OF CARRIAGEWAY" 90.0 0 0 0.82)

  (dl-leader-txt "TEXT_LABELS" (+ x-dw 2.2) (- y1 16.0) (+ x1 5.0) (- y1 16.0) (+ x1 23.0)
                 "DIRT WALL" "")
  (dl-title-bubble 775.0 374.0 3.1 "ABUTMENT CAP (A1/A2)" "(SCALE-1:75)")
)

;; ============================================================================
;; 4. PLAN OF ABUTMENT RHS CARRIAGEWAY FOOTING (SCALE 1:75)
;; ============================================================================

(defun dl-draw-raft-footing-plan ()
  ;; Plan at Bottom-Left: X true 1:75 (2500 + 1000 + 9000 = 12500 -> 166.67 mm)
  (setq x0 72.0
        x-s1 (+ x0 (/ 2500.0 75.0))
        x-s2 (+ x-s1 (/ 1000.0 75.0))
        x1   (+ x-s2 (/ 9000.0 75.0))
        y0   112.0
        y1   326.0
        yc   (* 0.5 (+ y0 y1))
        w-rw (/ 500.0 75.0)
        ch   (/ 300.0 75.0))

  ;; Outer PCC border + Main Footing outline
  (dl-rect "CONCRETE_HIDDEN" (- x0 2.0) (- y0 2.0) (+ x1 2.0) (+ y1 2.0))
  (dl-rect "CONCRETE" x0 y0 x1 y1)

  ;; Shaft strip (1000mm) + Return wall strips (500mm top & bottom) + 300x300 inner haunches
  (dl-line "CONCRETE" x-s1 y0 x-s1 y1)
  (dl-poly "CONCRETE"
    (list
      (list x1 (- y1 w-rw))
      (list (+ x-s2 ch) (- y1 w-rw))
      (list x-s2 (- y1 w-rw ch))
      (list x-s2 (+ y0 w-rw ch))
      (list (+ x-s2 ch) (+ y0 w-rw))
      (list x1 (+ y0 w-rw))
    )
    nil
  )
  ;; Hidden footing step lines & subtle concrete stipple dots inside shaft & return wall strips
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (- x-s1 1.5) y0 (- x-s1 1.5) y1)
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (+ x-s2 1.5) (+ y0 w-rw) (+ x-s2 1.5) (- y1 w-rw))
  (setq ys-st (+ y0 4.0) r-st 0)
  (while (< ys-st (- y1 3.0))
    (dl-dot-on "HATCH" (+ x-s1 (if (= (rem r-st 2) 0) 3.8 9.2)) ys-st 0.16)
    (setq ys-st (+ ys-st 7.5) r-st (1+ r-st))
  )
  (setq xs-st (+ x-s2 6.0))
  (while (< xs-st (- x1 4.0))
    (dl-dot-on "HATCH" xs-st (+ y0 3.2) 0.16)
    (dl-dot-on "HATCH" xs-st (- y1 3.2) 0.16)
    (setq xs-st (+ xs-st 8.5))
  )

  ;; Centerlines + Section A-A marker + Right Section-A cut L-tail + Traffic Direction arrow
  (setq x-cl (* 0.5 (+ x-s1 x-s2)))
  (dl-ltype-line "SECTION_CENTER" "CENTER" x-cl (- y0 5.0) x-cl (+ y1 10.0))
  (dl-text "TEXT_LABELS" (+ x-cl 1.5) (+ y1 6.8) 1.90 "C/L OF ABUTMENT SHAFT" 0.0 0 0 0.84)

  (dl-ltype-line "SECTION_CENTER" "CENTER" (- x0 18.0) yc (+ x1 12.0) yc)
  (dl-sec-flag-circle (- x0 24.0) yc 5.0 "A" 90.0)
  (dl-solid4 "SECTION_CENTER" (+ x1 9.5) yc (+ x1 13.5) yc (+ x1 13.5) (+ yc 1.1) (+ x1 9.5) (+ yc 1.1))
  (dl-solid4 "SECTION_CENTER" (+ x1 12.3) yc (+ x1 13.5) yc (+ x1 13.5) (+ yc 4.2) (+ x1 12.3) (+ yc 4.2))
  (dl-text "TEXT_LABELS" (+ x1 5.2) (+ yc 4.0) 1.85 "C/L OF RHS CARRIAGEWAY" 90.0 0 0 0.82)

  ;; Bold TRAFFIC DIRECTION double arrow
  (dl-text "VIEW_TITLES" 114.0 (+ y1 14.5) 2.65 "TRAFFIC DIRECTION" 0.0 1 2 0.88)
  (dl-arrow "VIEW_TITLES" 88.0  (+ y1 14.5) 80.0  (+ y1 14.5) 3.8 2.0)
  (dl-line  "VIEW_TITLES" 88.0  (+ y1 14.5) 83.5  (+ y1 14.5))
  (dl-arrow "VIEW_TITLES" 140.0 (+ y1 14.5) 148.0 (+ y1 14.5) 3.8 2.0)

  ;; Native 1:75 Dimensions
  (dl-dim-h "GFC_DIM_75" x0   x-s1 y0 y0 (- y0 9.0) "")
  (dl-dim-h "GFC_DIM_75" x-s1 x-s2 y0 y0 (- y0 9.0) "")
  (dl-dim-h "GFC_DIM_75" x-s2 x1   y0 y0 (- y0 9.0) "")
  (dl-dim-h "GFC_DIM_75" x0   x1   (- y0 9.0) (- y0 9.0) (- y0 16.0) "")

  (dl-dim-v "GFC_DIM_75" (- y1 w-rw) y1 x1 x1 (+ x1 5.8) "")
  (dl-dim-v "GFC_DIM_75" y0 (+ y0 w-rw) x1 x1 (+ x1 5.8) "")
  (dl-dim-v "GFC_DIM_75" y0 y1 x0 x0 (- x0 8.5) "8400 (TOTAL LENGTH OF ABUTMENT)")

  ;; Callouts on right (with crisp endpoint dots inside concrete areas)
  (dl-leader-txt "TEXT_LABELS" (+ x-s2 1.8) (- y1 w-rw 1.5) (+ x1 6.0) (- y1 20.0) (+ x1 28.0)
                 "HAUNCH" "300x300")
  (dl-dot-on "TEXT_LABELS" x-cl (+ yc 56.0) 0.65)
  (dl-poly "TEXT_LABELS" (list (list x-cl (+ yc 56.0)) (list (+ x1 6.0) (+ yc 56.0)) (list (+ x1 28.0) (+ yc 56.0))) nil)
  (dl-text "TEXT_LABELS" (+ x1 6.8) (+ yc 56.7) 1.85 "ABUTMENT" 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" (+ x1 6.8) (+ yc 53.9) 1.85 "SHAFT"    0.0 0 0 0.82)

  (dl-dot-on "TEXT_LABELS" (+ x-s2 38.0) (- yc 18.0) 0.65)
  (dl-poly "TEXT_LABELS" (list (list (+ x-s2 38.0) (- yc 18.0)) (list (+ x1 6.0) (- yc 14.0)) (list (+ x1 28.0) (- yc 14.0))) nil)
  (dl-text "TEXT_LABELS" (+ x1 6.8) (- yc 13.3) 1.85 "ABUTMENT" 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" (+ x1 6.8) (- yc 16.1) 1.85 "FOOTING"  0.0 0 0 0.82)

  (dl-leader-txt "TEXT_LABELS" (+ x1 2.0) (- yc 56.0) (+ x1 6.0) (- yc 56.0) (+ x1 28.0)
                 "PCC" "LEVELING COURSE")

  (dl-title-bubble 160.0 80.5 2.95 "PLAN SHOWING DIMENSION DETAIL OF" "")
  (dl-text "VIEW_TITLES" 160.0 75.2 2.95 "ABUTMENT RHS CARRIAGEWAY FOOTING" 0.0 1 0 0.86)
  (dl-line "VIEW_TITLES" 92.0 74.2 228.0 74.2)
  (dl-text "VIEW_TITLES" 112.0 70.6 2.15 "(SCALE-1:75)" 0.0 1 0 0.84)
)

;; ============================================================================
;; 5. LONGITUDINAL & TRANSVERSE SEISMIC STOPPERS (1:40) + ELASTOMER PAD (1:5)
;; ============================================================================

(defun dl-draw-stopper-longitudinal ()
  ;; A. Plan: TYPICAL DETAIL OF LONGITUDINAL SEISMIC STOPPER (Scale 1:40)
  (setq x-ge  344.0
        x-st1 (+ x-ge (/ 20.0 40.0))
        x-st2 (+ x-st1 (/ 520.0 40.0))
        x-dw1 (+ x-st2 1.0)
        x-dw2 (+ x-dw1 (/ 300.0 40.0))
        y0    266.0
        y-s1  274.0
        y-s2  (+ y-s1 (/ 750.0 40.0))
        y1    336.0)

  ;; End Cross Girder (left, stippled), Stopper (520x750 hatched), Dirt Wall (right)
  (dl-rect "CONCRETE" (- x-ge 14.0) y0 x-ge y1)
  (setq ys-g (+ y0 4.0) rg 0)
  (while (< ys-g (- y1 3.0))
    (dl-dot-on "HATCH" (- x-ge (if (= (rem rg 2) 0) 4.0 9.5)) ys-g 0.16)
    (setq ys-g (+ ys-g 6.5) rg (1+ rg))
  )
  (dl-break-h "CONCRETE_HIDDEN" (- x-ge 16.0) (+ x-dw2 3.0) y0)
  (dl-break-h "CONCRETE_HIDDEN" (- x-ge 16.0) (+ x-dw2 3.0) y1)
  (dl-rect "BEARING_STOPPER" x-st1 y-s1 x-st2 y-s2)
  (dl-hatch-rect-45 "HATCH" x-st1 y-s1 x-st2 y-s2 1.5)
  (dl-line "CONCRETE" x-dw1 y0 x-dw1 y1)
  (dl-line "CONCRETE" x-dw2 y0 x-dw2 y1)
  (dl-ltype-line "SECTION_CENTER" "CENTER" x-st2 (- y0 2.0) x-st2 (+ y1 10.0))
  (dl-text "TEXT_LABELS" (- x-st2 32.0) (+ y1 11.2) 1.80 "C/L OF EXPANSION GAP." 0.0 0 0 0.82)

  ;; Native 1:40 dims
  (dl-dim-h "GFC_DIM_40" x-ge  x-st1 y-s2 y-s2 (+ y-s2 16.0) " ")
  (dl-text "DIMENSIONS" (- x-ge 2.2) (+ y-s2 16.6) 1.85 "20" 0.0 2 0 0.82)
  (dl-dim-h "GFC_DIM_40" x-st1 x-st2 y-s2 y-s2 (+ y-s2 8.0) "")
  (dl-dim-v "GFC_DIM_40" y-s1  y-s2  x-st2 x-st2 (- x-st2 2.4) "")

  ;; Section X-X cut markers + callouts
  (dl-sec-flag-circle 314.0 284.0 3.6 "X" 90.0)
  (dl-sec-flag-circle 382.0 284.0 3.6 "X" 90.0)
  (dl-leader-txt "TEXT_LABELS" (- x-ge 4.0) 308.0 318.0 308.0 295.0 "END CROSS" "GIRDER")
  (dl-leader-txt "TEXT_LABELS" (+ x-st1 3.0) 277.0 318.0 272.0 295.0 "LONGITUDINAL" "SEISMIC STOPPER (TYP.)")
  (dl-text "TEXT_LABELS" (+ x-dw2 1.8) 276.0 1.80 "DIRT" 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" (+ x-dw2 1.8) 273.2 1.80 "WALL" 0.0 0 0 0.82)

  (dl-text "VIEW_TITLES" 348.0 253.0 2.65 "TYPICAL DETAIL OF" 0.0 1 0 0.86)
  (dl-line "VIEW_TITLES" 325.0 252.1 371.0 252.1)
  (dl-text "VIEW_TITLES" 348.0 248.2 2.65 "LONGITUDINAL" 0.0 1 0 0.86)
  (dl-line "VIEW_TITLES" 330.0 247.3 366.0 247.3)
  (dl-text "VIEW_TITLES" 348.0 243.4 2.65 "SEISMIC STOPPER" 0.0 1 0 0.86)
  (dl-line "VIEW_TITLES" 326.0 242.5 370.0 242.5)
  (dl-text "VIEW_TITLES" 348.0 239.2 1.95 "(SCALE 1:40)" 0.0 1 0 0.84)

  ;; B. SECTION X-X (Scale 1:40) — Clean non-overlapping 350(MIN.), 250, 120 dimensions
  (setq x-brg 504.0
        x-ej  (+ x-brg (/ 750.0 40.0))
        x-s1  (- x-ej (/ 520.0 40.0))
        x-ge2 (- x-s1 (/ 120.0 40.0))
        y-cb  248.0
        y-ct  258.0
        y-sb  256.0
        y-st  (+ y-sb (/ 1200.0 40.0))
        y-gb  (+ y-ct (/ 350.0 40.0))
        y-gt  306.0)

  ;; Cap + Pedestal + Bearing + End Cross Girder + Stopper (520 x 1200 MIN)
  (dl-rect "CONCRETE" 466.0 y-cb 542.0 y-ct)
  (dl-break-h "CONCRETE_HIDDEN" 466.0 542.0 y-cb)
  (dl-rect "CONCRETE" (- x-brg 11.25) y-ct (+ x-brg 11.25) (- y-gb 2.5))
  (dl-rect "BEARING_STOPPER" (- x-brg 7.5) (- y-gb 2.5) (+ x-brg 7.5) y-gb)
  (dl-hatch-rect-45 "BEARING_STOPPER" (- x-brg 7.5) (- y-gb 2.5) (+ x-brg 7.5) y-gb 0.65)

  ;; End Cross Girder resting directly on bearing + stepped 250mm nib clearance
  (dl-poly "CONCRETE"
    (list
      (list 478.0 y-gb)
      (list (+ x-brg 4.5) y-gb)
      (list (+ x-brg 4.5) (+ y-gb (/ 250.0 40.0)))
      (list x-ge2 (+ y-gb (/ 250.0 40.0)))
      (list x-ge2 y-gt)
      (list 478.0 y-gt)
    )
    nil
  )
  (dl-break-v "CONCRETE_HIDDEN" 478.0 (- y-gb 1.0) (+ y-gt 1.0))
  (dl-rect "BEARING_STOPPER" x-s1 y-sb x-ej y-st)
  (dl-hatch-rect-45 "HATCH" x-s1 y-sb x-ej y-st 1.5)

  ;; Centerlines + Native 1:40 dims (zero collisions!)
  (dl-ltype-line "SECTION_CENTER" "CENTER" x-brg (- y-ct 4.0) x-brg (+ y-gt 12.0))
  (dl-ltype-line "SECTION_CENTER" "CENTER" x-ej  (- y-sb 2.0) x-ej  (+ y-gt 18.0))
  (dl-text "TEXT_LABELS" (- x-brg 28.0) (+ y-gt 13.0) 1.80 "C/L OF GIRDER/BEARING" 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" (- x-ej  24.0) (+ y-gt 19.5) 1.80 "C/L OF EXPANSION GAP." 0.0 0 0 0.82)

  (dl-dim-h "GFC_DIM_40" x-brg x-ej y-gt y-gt (+ y-gt 7.0) "")
  (dl-dim-h "GFC_DIM_40" x-s1  x-ej y-st y-st (+ y-st 6.0) "")
  ;; 120 horizontal gap between girder end (x-ge2) and stopper (x-s1)
  (dl-dim-h "GFC_DIM_40" x-ge2 x-s1 (+ y-gb (/ 250.0 40.0)) (+ y-gb (/ 250.0 40.0)) (+ y-gb 12.5) " ")
  (dl-text "DIMENSIONS" (- x-ge2 3.2) (+ y-gb 13.1) 1.75 "120" 0.0 2 0 0.82)

  (dl-dim-v "GFC_DIM_40" y-sb  y-st x-ej x-ej (+ x-ej 7.5) "")
  (dl-text "TEXT_LABELS" (+ x-ej 10.5) (* 0.5 (+ y-sb y-st)) 1.70 "(MIN.)" 90.0 1 0 0.82)
  (dl-dim-v "GFC_DIM_40" y-ct  y-gb (- x-brg 11.25) (- x-brg 7.5) (- x-brg 17.5) "")
  (dl-text "TEXT_LABELS" (- x-brg 14.5) (* 0.5 (+ y-ct y-gb)) 1.65 "(MIN.)" 90.0 1 0 0.82)
  (dl-dim-v "GFC_DIM_40" y-gb  (+ y-gb (/ 250.0 40.0)) (- x-brg 6.0) (- x-brg 6.0) (- x-brg 10.0) "")

  ;; Callouts
  (dl-leader-txt "TEXT_LABELS" (- x-brg 6.0) 294.0 458.0 294.0 436.0 "END CROSS" "GIRDER")
  (dl-leader-txt "TEXT_LABELS" x-s1 276.0 458.0 276.0 436.0 "LONGITUDINAL" "SEISMIC STOPPER")
  (dl-leader-txt "TEXT_LABELS" (- x-brg 11.25) 261.0 458.0 258.0 436.0 "BEARING" "PEDESTAL")
  (dl-leader-txt "TEXT_LABELS" 466.0 251.0 458.0 251.0 436.0 "ABUTMENT" "CAP")

  (dl-text "VIEW_TITLES" 502.0 238.5 2.75 "SECTION X-X" 0.0 1 0 0.86)
  (dl-text "VIEW_TITLES" 502.0 234.5 1.95 "(SCALE 1:40)" 0.0 1 0 0.84)
)

(defun dl-draw-stopper-transverse ()
  ;; A. Plan: TRANSVERSE SEISMIC STOPPER (Scale 1:40)
  (setq x-brg 346.0
        x-ej  (+ x-brg (/ 900.0 40.0))
        pw    (/ 900.0 40.0)
        sw    (/ 800.0 40.0)
        sl    (/ 700.0 40.0)
        y-brg 116.0
        y-st1 140.0
        y-st2 (+ y-st1 sl))

  ;; Cap frame + Dirt wall
  (dl-rect "CONCRETE" 312.0 92.0 (+ x-ej 9.0) 178.0)
  (dl-line "CONCRETE" (+ x-ej 1.5) 92.0 (+ x-ej 1.5) 178.0)

  ;; 900x900 Pedestal + POT/PTFE Bearing + 800x700 Transverse Stopper
  (dl-rect "CONCRETE" (- x-brg (* 0.5 pw)) (- y-brg (* 0.5 pw)) (+ x-brg (* 0.5 pw)) (+ y-brg (* 0.5 pw)))
  (dl-pcc-stipple (- x-brg 6.2) (- y-brg 6.2) (+ x-brg 6.2) (+ y-brg 6.2) 2.0)
  (dl-rect "BEARING_STOPPER" (- x-brg (* 0.5 sw)) y-st1 (+ x-brg (* 0.5 sw)) y-st2)
  (dl-hatch-rect-45 "HATCH" (- x-brg (* 0.5 sw)) y-st1 (+ x-brg (* 0.5 sw)) y-st2 1.5)

  ;; Centerlines + Section Y-Y markers
  (dl-ltype-line "SECTION_CENTER" "CENTER" x-brg 86.0 x-brg 186.0)
  (dl-ltype-line "SECTION_CENTER" "CENTER" x-ej  90.0 x-ej  198.0)
  (dl-ltype-line "SECTION_CENTER" "CENTER" 316.0 y-brg (+ x-ej 14.0) y-brg)
  (dl-text "TEXT_LABELS" (+ x-ej 13.0) (+ y-brg 2.0) 1.80 "C/L OF GIRDER/BEARING" 90.0 0 0 0.82)
  (dl-text "TEXT_LABELS" (- x-ej 24.0) 200.5 1.80 "C/L OF EXPANSION GAP." 0.0 0 0 0.82)

  (dl-sec-flag-circle x-brg 192.5 3.6 "Y" 0.0)
  (dl-sec-flag-circle x-brg  80.5 3.6 "Y" 0.0)

  ;; Native 1:40 dims
  (dl-dim-h "GFC_DIM_40" (- x-brg (* 0.5 pw)) (+ x-brg (* 0.5 pw)) (- y-brg (* 0.5 pw)) (- y-brg (* 0.5 pw)) 97.5 "")
  (dl-dim-v "GFC_DIM_40" (- y-brg (* 0.5 pw)) (+ y-brg (* 0.5 pw)) (+ x-brg (* 0.5 pw)) (+ x-brg (* 0.5 pw)) (+ x-brg 16.0) "")
  (dl-dim-h "GFC_DIM_40" (- x-brg (* 0.5 sw)) (+ x-brg (* 0.5 sw)) y-st2 y-st2 (+ y-st2 6.0) "")
  (dl-dim-v "GFC_DIM_40" y-st1 y-st2 (+ x-brg (* 0.5 sw)) (+ x-brg (* 0.5 sw)) (+ x-brg 14.5) "")
  (dl-dim-h "GFC_DIM_40" x-brg x-ej 178.0 178.0 184.5 "")

  ;; Callouts
  (dl-text "TEXT_LABELS" 314.0 171.5 1.80 "TRANSVERSE" 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" 314.0 168.7 1.80 "SEISMIC STOPPER" 0.0 0 0 0.82)
  (dl-leader-txt "TEXT_LABELS" (- x-brg 4.0) (- y-brg 4.0) 326.0 102.0 314.0 "POT/PTFE/" "SPHERICAL BEARING")
  (dl-leader-txt "TEXT_LABELS" (+ x-ej 4.0) 166.0 (+ x-ej 11.0) 166.0 (+ x-ej 30.0) "DIRT WALL" "")

  (dl-text "VIEW_TITLES" 382.0 83.5 2.65 "TRANSVERSE" 0.0 1 0 0.86)
  (dl-text "VIEW_TITLES" 382.0 79.2 2.65 "SEISMIC STOPPER" 0.0 1 0 0.86)
  (dl-line "VIEW_TITLES" 360.0 78.2 404.0 78.2)
  (dl-text "VIEW_TITLES" 382.0 74.8 1.95 "(SCALE 1:40)" 0.0 1 0 0.84)

  ;; B. SECTION Y-Y (Scale 1:40) — Clean 200 vertical dim clear of girder edge!
  (setq x-cb  490.0
        y-cb  92.0
        y-ct  106.0
        pw2   (/ 900.0 40.0)
        gw2   (/ 800.0 40.0)
        x-s1  (+ x-cb (* 0.5 pw2) (/ 150.0 40.0))
        x-s2  (+ x-s1 (/ 700.0 40.0))
        y-st  (+ y-ct (/ 550.0 40.0))
        y-gb  116.5
        y-gt  144.0)

  (dl-rect "CONCRETE" 466.0 y-cb 552.0 y-ct)
  (dl-break-h "CONCRETE_HIDDEN" 466.0 552.0 y-cb)
  (dl-rect "CONCRETE" (- x-cb (* 0.5 pw2)) y-ct (+ x-cb (* 0.5 pw2)) (- y-gb 2.8))
  (dl-rect "BEARING_STOPPER" (- x-cb 6.8) (- y-gb 2.8) (+ x-cb 6.8) y-gb)
  (dl-hatch-rect-45 "BEARING_STOPPER" (- x-cb 6.8) (- y-gb 2.8) (+ x-cb 6.8) y-gb 0.65)
  (dl-rect "CONCRETE" (- x-cb (* 0.5 gw2)) y-gb (+ x-cb (* 0.5 gw2)) y-gt)
  (dl-break-h "CONCRETE_HIDDEN" (- x-cb 12.0) (+ x-cb 12.0) y-gt)

  ;; Transverse Seismic Stopper (700 x 550 MIN)
  (dl-rect "BEARING_STOPPER" x-s1 y-ct x-s2 y-st)
  (dl-hatch-rect-45 "HATCH" x-s1 y-ct x-s2 y-st 1.5)
  (dl-ltype-line "SECTION_CENTER" "CENTER" x-cb (- y-ct 3.0) x-cb (+ y-gt 6.0))
  (dl-text "TEXT_LABELS" (+ x-cb 26.0) (+ y-gt 5.5) 1.80 "C/L OF GIRDER/BEARING" 0.0 0 0 0.82)

  ;; Native 1:40 dims (200 placed cleanly inside girder at x-cb+5.5 so it never hits girder right face x-cb+10.0)
  (dl-dim-h "GFC_DIM_40" (- x-cb (* 0.5 gw2)) (+ x-cb (* 0.5 gw2)) (+ y-gb 9.5) (+ y-gb 9.5) (+ y-gb 11.2) "")
  (dl-dim-h "GFC_DIM_40" (+ x-cb (* 0.5 gw2)) x-s1 y-st y-st (+ y-st 9.5) "125")
  (dl-dim-h "GFC_DIM_40" x-s1 x-s2 y-st y-st (+ y-st 5.0) "")
  (dl-dim-h "GFC_DIM_40" (+ x-cb (* 0.5 pw2)) x-s1 y-ct y-ct (- y-ct 6.0) "")
  (dl-dim-v "GFC_DIM_40" y-gb (+ y-gb (/ 200.0 40.0)) (+ x-cb 8.5) (+ x-cb 8.5) (+ x-cb 5.5) "")
  (dl-dim-v "GFC_DIM_40" y-ct y-st x-s2 x-s2 (+ x-s2 6.5) "")
  (dl-text "TEXT_LABELS" (+ x-s2 9.5) (* 0.5 (+ y-ct y-st)) 1.70 "(MIN.)" 90.0 1 0 0.82)

  (dl-leader-txt "TEXT_LABELS" (- x-cb 6.8) (- y-gb 1.4) 458.0 116.0 442.0 "POT-PTFE/" "SPHERICAL")
  (dl-leader-txt "TEXT_LABELS" (- x-s2 2.0) y-st 528.0 132.0 558.0 "TRANSVERSE" "SEISMIC STOPPER")
  (dl-text "TEXT_LABELS" 472.0 84.0 1.85 "ABUT. CAP" 0.0 0 0 0.82)

  (dl-title-bubble 518.0 80.5 2.75 "SECTION Y-Y" "(SCALE 1:40)")
)

(defun dl-draw-stopper-elastomer-pad ()
  ;; DETAIL OF ELASTOMER PAD (Scale 1:5: 138 x 14, 25, 8, 6, 6)
  (setq x-p1 638.0
        x-p2 (+ x-p1 (/ 14.0 5.0))
        x-s1 (- x-p2 (/ 8.0 5.0))
        x-s2 (+ x-p2 (/ 6.0 5.0))
        x-end 664.0
        y0   302.0
        y-p1 (+ y0 (/ 6.0 5.0))
        y-p2 (+ y-p1 (/ 138.0 5.0))
        y-p3 (+ y-p2 (/ 6.0 5.0))
        y-top (+ y-p3 (/ 25.0 5.0)))

  ;; Solid black/gold 14mm Elastomer Pad + Stopper concrete profile
  (dl-solid4 "BEARING_STOPPER" x-p1 y-p1 x-p2 y-p1 x-p2 y-p2 x-p1 y-p2)
  (dl-rect "BEARING_STOPPER" x-p1 y-p1 x-p2 y-p2)
  (dl-poly "CONCRETE"
    (list
      (list x-end y0)
      (list x-p2 y0)
      (list x-p2 y-p3)
      (list x-s1 y-p3)
      (list x-s1 y-top)
      (list x-end y-top)
    )
    nil
  )
  (dl-break-v "CONCRETE_HIDDEN" x-end (- y0 1.5) (+ y-top 1.5))

  ;; Native 1:5 Dimensions
  (dl-dim-h "GFC_DIM_5" x-p1 x-p2 y-p1 y0 (- y0 4.0) "")
  (dl-dim-h "GFC_DIM_5" x-s1 x-p2 y-top y-top (+ y-top 3.8) "")
  (dl-dim-h "GFC_DIM_5" x-p2 x-s2 y-top y-top (+ y-top 8.2) "")
  (dl-dim-v "GFC_DIM_5" y-p3 y-top x-p2 x-end (- x-end 6.5) "")
  (dl-dim-v "GFC_DIM_5" y-p2 y-p3  x-p2 x-end (- x-end 13.5) "")
  (dl-dim-v "GFC_DIM_5" y-p1 y-p2  x-p2 x-end (- x-end 6.5) "")
  (dl-dim-v "GFC_DIM_5" y0   y-p1  x-p2 x-end (- x-end 13.5) "")

  ;; Callouts
  (dl-leader-txt "TEXT_LABELS" x-p1 (* 0.5 (+ y-p1 y-p2)) 628.0 321.0 604.0 "14 THICK" "ELASTOMER PAD")
  (dl-leader-txt "TEXT_LABELS" (- x-end 5.0) 325.0 668.0 325.0 698.0 "TRANSVERSE/" "LONGITUDINAL SEISMIC STOPPER")

  (dl-title-bubble 654.0 282.5 2.85 "DETAIL OF ELASTOMER PAD" "(SCALE-1:5)")
)

;; ============================================================================
;; 6. LEGENDS, PEDESTAL DETAILS, LEVELS & GENERAL NOTES
;; ============================================================================

(defun dl-draw-sub01-tables-and-notes ()
  ;; 1. LEGENDS:- Table (x = 588..678, y = 228..256)
  (dl-text "VIEW_TITLES" 590.0 258.5 2.85 "LEGENDS:-" 0.0 0 0 0.86)
  (dl-line "VIEW_TITLES" 590.0 257.6 619.0 257.6)
  (dl-rect "SCHEDULE_GRID" 588.0 228.0 678.0 255.0)
  (dl-line "SCHEDULE_GRID" 588.0 241.5 678.0 241.5)
  (dl-line "SCHEDULE_GRID" 606.0 228.0 606.0 255.0)
  (dl-text "SCHEDULE_TEXT" 597.0 248.2 2.15 "FRL" 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 609.0 248.2 2.10 "FINISHED ROAD LEVEL" 0.0 0 2 0.84)
  (dl-text "SCHEDULE_TEXT" 597.0 234.8 2.15 "GL"  0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 609.0 234.8 2.10 "GROUND LEVEL" 0.0 0 2 0.84)

  ;; 2. PEDESTAL DETAILS:- Table (x = 688..832, y = 216..260)
  (dl-text "VIEW_TITLES" 688.0 262.5 2.85 "PEDESTAL DETAILS:-" 0.0 0 0 0.86)
  (dl-line "VIEW_TITLES" 688.0 261.6 744.0 261.6)
  (dl-rect "SCHEDULE_GRID" 688.0 216.0 832.0 259.0)
  (foreach yp '(225.5 235.0 244.5)
    (dl-line "SCHEDULE_GRID" 688.0 yp 832.0 yp)
  )
  (dl-line "SCHEDULE_GRID" 724.0 216.0 724.0 259.0)
  (dl-line "SCHEDULE_GRID" 784.0 216.0 784.0 259.0)

  (dl-text "SCHEDULE_TEXT" 706.0 253.8 1.90 "PEDESTAL"    0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 706.0 249.2 1.90 "DESIGNATION" 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 754.0 253.8 1.85 "**HEIGHT OF PEDESTAL" 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 754.0 249.2 1.85 "+ BEARING (mm)"       0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 808.0 251.5 1.90 "*PEDESTAL SIZE"       0.0 1 2 0.80)

  (dl-text "SCHEDULE_TEXT" 706.0 239.8 2.15 "h1"  0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 754.0 239.8 2.15 "350" 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 808.0 239.8 2.15 "900x900" 0.0 1 2 0.84)

  (dl-text "SCHEDULE_TEXT" 706.0 230.2 2.15 "h2"  0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 754.0 230.2 2.15 "425" 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 808.0 230.2 2.15 "900X900" 0.0 1 2 0.84)

  (dl-text "SCHEDULE_TEXT" 706.0 220.8 2.15 "h3"  0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 754.0 220.8 2.15 "350" 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 808.0 220.8 2.15 "900X900" 0.0 1 2 0.84)

  ;; 3. LEVELS:- Table (x = 586..832, y = 179..206) + Site Verification Box
  (dl-text "VIEW_TITLES" 586.0 208.5 2.85 "LEVELS:-" 0.0 0 0 0.86)
  (dl-line "VIEW_TITLES" 586.0 207.6 612.0 207.6)
  (dl-rect "SCHEDULE_GRID" 586.0 179.0 832.0 205.5)
  (dl-line "SCHEDULE_GRID" 586.0 190.5 832.0 190.5)
  (foreach xl '(634.0 680.0 728.0 784.0)
    (dl-line "SCHEDULE_GRID" xl 179.0 xl 205.5)
  )
  (dl-text "SCHEDULE_TEXT" 610.0 200.2 1.95 "ABUTMENT"    0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 610.0 195.5 1.95 "DESIGNATION" 0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 657.0 198.0 2.15 "FRL"         0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 704.0 200.2 1.95 "GROUND"      0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 704.0 195.5 1.95 "LEVEL"       0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 756.0 200.2 1.95 "ABUTMENT CAP" 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 756.0 195.5 1.95 "TOP LEVEL"   0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 808.0 200.2 1.95 "FOUNDING"    0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 808.0 195.5 1.95 "LEVEL"       0.0 1 2 0.82)

  (dl-text "SCHEDULE_TEXT" 610.0 184.8 2.20 "A1/A2"     0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 657.0 184.8 2.20 "1552.568m" 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 704.0 184.8 2.20 "1546.803m" 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 756.0 184.8 2.20 "1549.046m" 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 808.0 184.8 2.20 "1542.803m" 0.0 1 2 0.84)

  ;; Double-boxed site verification note
  (dl-rect "SCHEDULE_GRID" 586.0 166.5 726.0 175.8)
  (dl-rect "SCHEDULE_GRID" 587.2 167.7 724.8 174.6)
  (dl-text "SCHEDULE_TEXT" 656.0 171.2 1.95 "* CAP TOP LEVEL SHALL BE VERIFIED AT SITE" 0.0 1 2 0.82)

  ;; 4. NOTES:- (x = 636..836, y = 55..162)
  (dl-poly "BORDER" '((636.0 54.0) (636.0 162.0) (836.0 162.0)) nil)
  (dl-text "VIEW_TITLES" 638.5 157.2 2.95 "NOTES:-" 0.0 0 0 0.86)
  (dl-line "VIEW_TITLES" 638.5 156.2 662.0 156.2)

  (setq yn 152.0 dy 4.35)
  (foreach nl
    '(
      "1. ALL DIMENSIONS ARE IN MILLIMETERS UNLESS OTHERWISE"
      "   MENTIONED."
      "2. DIMENSIONS ARE NOT TO BE SCALED, ONLY WRITTEN DIMENSIONS"
      "   SHALL BE FOLLOWED."
      "3. GRADE OF CONCRETE SHALL BE AS BELOW:-"
      "   a) ABUTMENT CAP, ABUTMENT SHAFT, RETURN WALL ........M35"
      "   b) DIRT WALL                                 ........M35"
      "   c) BEARING PEDESTAL                          ........M40"
      "   d) SEISMIC STOPPER                           ........M40"
      "   e) FOUNDATION                                ........M35"
      "4. CLEAR COVER TO OUTERMOST STEEL SHALL BE AS BELOW:-"
      "   a) ABUTMENT CAP AND DIRT WALL                ........45mm"
      "   b) FOUNDATION AND RETURN WALL (EARTH FACE)   ........75mm"
      "   c) BEARING PEDESTAL                          ........45mm"
      "   d) SEISMIC STOPPER                           ........45mm"
      "   e) ABUTMENT SHAFT AND RETURN WALL (OTHER FACE) ....50mm"
      "5. REINFORCING STEEL SHALL BE HYSD (TMT) BARS (GRADE DESIGNATION"
      "   Fe 550D) CONFORMING TO TABLE 18.1 OF IRC: 112-2020."
      "6. L-L AND T-T REPRESENTS LONGITUDINAL AND TRANSVERSE AXIS"
      "   RESPECTIVELY."
    )
    (dl-text "NOTES" 638.5 yn 1.95 nl 0.0 0 0 0.80)
    (setq yn (- yn dy))
  )
)

;; ============================================================================
;; 7. MASTER COMMANDS: ABUTDIM  &  DLSD
;; ============================================================================
(defun c:ABUTDIM ( / *error* old-cmd old-osm old-fil old-lay old-col old-lt old-lts)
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

  (princ "\n[Design Line] Setting up 26 semantic layers & multi-scale DimStyles (1:60, 1:75, 1:40, 1:5)...")
  (dl-setup-layers-and-styles '(60 75 40 5))

  (princ "\n[Design Line] Generating SUB-01 Abutment & Raft Footing Dimension Details...")
  (dl-draw-section-aa)
  (dl-draw-section-bb)
  (dl-draw-section-cc)
  (dl-draw-abut-cap-plan)
  (dl-draw-raft-footing-plan)
  (dl-draw-stopper-longitudinal)
  (dl-draw-stopper-transverse)
  (dl-draw-stopper-elastomer-pad)
  (dl-draw-sub01-tables-and-notes)

  (dl-draw-a1-border-and-titleblock
    "DIMENSION DETAIL OF ABUTMENT FOOTING, ABUTMENT"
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
  (princ "\n[Design Line] SUCCESS! SUB01_DIMENSION_DETAIL_OF_ABUTMENT generated on A1 (841x594mm).")
  (princ)
)

(defun c:DLSD () (c:ABUTDIM))

(princ "\n======================================================================")
(princ "\n DESIGN LINE AutoLISP: SUB01_DIMENSION_DETAIL_OF_ABUTMENT.lsp Loaded")
(princ "\n Type  ABUTDIM  (or  DLSD ) and press ENTER to generate the drawing.")

;;; --- Zero-Click AutoCAD Vector PDF Plotter (Type PDFNOW or PDFCOLOR) ---
(vl-load-com)
(setq *DL_ACTIVE_SHEET* "SUB01_DIMENSION_DETAIL_OF_ABUTMENT")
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
