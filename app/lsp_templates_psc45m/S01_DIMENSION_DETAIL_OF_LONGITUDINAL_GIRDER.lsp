;; ============================================================================
;; DESIGN LINE CONSULTANCY SERVICES
;; FILE    : S01_DIMENSION_DETAIL_OF_LONGITUDINAL_GIRDER.lsp
;; DRAWING : DIMENSION DETAIL OF LONGITUDINAL GIRDER (SPAN 1x45.0m)
;; PROJECT : CONSTRUCTION OF 45 m SPAN PSC I-GIRDER DOUBLE LANE STANDALONE BRIDGE
;;           NEAR UPGRADATION OF ROAD OF KOTLI TO SHIKARI Km 6th RD 925-975
;; SHEET   : A1 LANDSCAPE (841 x 594 mm) - MULTI-SCALE COLOR-CODED GFC SHEET
;;           * Section 1-1 & Plan of Precast PSC Longitudinal Girder : 1:100
;;           * Cross Sections 2-2, 3-3 & 4-4                         : 1:25
;; USAGE   : Load in AutoCAD via APPLOAD -> Type Command: LGIRDERDIM (or DLSD)
;; ============================================================================

;; ----------------------------------------------------------------------------
;; 0. PARAMETRIC MASTER DIMENSIONS IN MILLIMETERS (*DL_PARAMS*) & A1 PLOT FACTOR
;; ----------------------------------------------------------------------------
;; Consultant A2-to-A1 full-sheet enlargement factor (*DL_K* = 1.47847):
;; View geometry scales by (* base_scale *DL_K*) while DIMLFAC scales by
;; (/ nominal_scale *DL_K*) so every _.DIMLINEAR auto-measures exact mm!
(setq *DL_K* 1.47847)

(setq *DL_PARAMS*
  '(
    (SPAN_EXP_CC         . 45000.0)
    (GIRDER_LEN          . 44500.0)
    (BRG_CC              . 43500.0)
    (HALF_BRG_CC         . 21750.0)
    (END_TO_BRG          . 500.0)
    (DECK_END_EXT        . 730.0)
    (END_BLK_FROM_BRG    . 1800.0)
    (END_BLK_FROM_END    . 2300.0)
    (TAPER_LEN           . 2000.0)
    (MID_WEB_LEN         . 35900.0)
    (END_CG_THK          . 400.0)
    (INT_CG_THK          . 300.0)
    (GIRDER_H            . 2800.0)
    (DECK_SLAB_THK       . 230.0)
    (WEARING_COAT_THK    . 65.0)
    (TOP_FLANGE_W        . 1000.0)
    (BOT_FLANGE_W        . 900.0)
    (WEB_THK             . 300.0)
    (TOP_FLANGE_OVH      . 350.0)
    (BOT_FLANGE_OVH      . 300.0)
    (TOP_FLANGE_EDGE_D   . 150.0)
    (TOP_FLANGE_HAUNCH_D . 100.0)
    (END_BLK_HAUNCH_D    . 14.5)
    (END_RECESS_W        . 50.0)
    (BOT_BULB_EDGE_H     . 250.0)
    (BOT_BULB_TAPER_H    . 200.0)
    (LIFT_HOLE_DIA       . 170.0)
    (BRG_PAD_W           . 625.0)
  )
)

(defun dl-param (k)
  (cdr (assoc k *DL_PARAMS*))
)

;; ============================================================================
;; SHARED GOLD-STANDARD AUTOLISP FOUNDATION BLOCK
;; 26 Semantic Colored AutoCAD Layers + Self-Contained Metric DimStyles +
;; Pure ByLayer CAD Helpers + Exact A1 Landscape Border & Consultant Title Block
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
        '(42 . 2.65)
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
  (setvar "DIMTXT"   2.65)
  (setvar "DIMASZ"   3.20)
  (setvar "DIMEXE"   1.35)
  (setvar "DIMEXO"   0.75)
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

  (foreach sc scales-list
    (dl-save-dimstyle (strcat "GFC_DIM_" (itoa sc)) (/ (float sc) *DL_K*))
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

(defun dl-ltype-rect (lay ltype x1 y1 x2 y2)
  (dl-ltype-line lay ltype x1 y1 x2 y1)
  (dl-ltype-line lay ltype x2 y1 x2 y2)
  (dl-ltype-line lay ltype x2 y2 x1 y2)
  (dl-ltype-line lay ltype x1 y2 x1 y1)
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

;; CAD Centerline Monogram Symbol (overlapping C & L = ℄) + label text
(defun dl-cl-label (lay x y h suffix ha / xs)
  (if (= ha 2)
    (progn
      (dl-text lay x y h suffix 0.0 2 2 0.84)
      (setq xs (- x (* 0.55 h (strlen suffix)) (* 1.05 h)))
      (dl-text lay xs (+ y (* 0.14 h)) (* 0.96 h) "C" 0.0 0 2 0.84)
      (dl-text lay (+ xs (* 0.26 h)) (- y (* 0.24 h)) (* 0.92 h) "L" 0.0 0 2 0.84)
    )
    (progn
      (dl-text lay x (+ y (* 0.14 h)) (* 0.96 h) "C" 0.0 0 2 0.84)
      (dl-text lay (+ x (* 0.26 h)) (- y (* 0.24 h)) (* 0.92 h) "L" 0.0 0 2 0.84)
      (dl-text lay (+ x (* 1.05 h)) y h suffix 0.0 0 2 0.84)
    )
  )
)

(defun dl-title-ul (cx y h txt scale-txt)
  (dl-text "VIEW_TITLES" cx y h txt 0.0 1 0 0.88)
  (setq halfw (* 0.41 h (strlen txt)))
  (dl-line "VIEW_TITLES" (- cx halfw) (- y (* 0.28 h)) (+ cx halfw) (- y (* 0.28 h)))
  (if (and scale-txt (> (strlen scale-txt) 0))
    (dl-text "VIEW_TITLES" cx (- y (* 1.25 h)) (* 0.66 h) scale-txt 0.0 1 0 0.85)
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

;; Liang-Barsky exact parametric segment clipper against convex trapezoid
;; x in [x1, x2], y >= yb1 + m_b*(x - x1), y <= yt1 + m_t*(x - x1)
(defun s01-clip-draw-trap (lay xa ya xb yb x1 x2 yb1 yt1 yb2 yt2
                           / dx dy mb mt t0 t1 p1 q1 p2 q2 p3 q3 p4 q4 pq p q r ok cx1 cy1 cx2 cy2)
  (setq dx (- xb xa)
        dy (- yb ya)
        mb (/ (- yb2 yb1) (- x2 x1))
        mt (/ (- yt2 yt1) (- x2 x1))
        t0 0.0
        t1 1.0
        ok T)
  (setq p1 (- dx)                 q1 (- xa x1)
        p2 dx                     q2 (- x2 xa)
        p3 (- (* mb dx) dy)       q3 (- ya (+ yb1 (* mb (- xa x1))))
        p4 (- dy (* mt dx))       q4 (- (+ yt1 (* mt (- xa x1))) ya))
  (foreach pq (list (list p1 q1) (list p2 q2) (list p3 q3) (list p4 q4))
    (if ok
      (progn
        (setq p (car pq) q (cadr pq))
        (if (< (abs p) 0.000001)
          (if (< q -0.0001) (setq ok nil))
          (progn
            (setq r (/ q p))
            (if (< p 0.0)
              (if (> r t1) (setq ok nil) (if (> r t0) (setq t0 r)))
              (if (< r t0) (setq ok nil) (if (< r t1) (setq t1 r)))
            )
          )
        )
      )
    )
  )
  (if (and ok (< (+ t0 0.01) t1))
    (progn
      (setq cx1 (+ xa (* t0 dx))
            cy1 (+ ya (* t0 dy))
            cx2 (+ xa (* t1 dx))
            cy2 (+ ya (* t1 dy)))
      (dl-line lay cx1 cy1 cx2 cy2)
    )
  )
)

;; Consultant ANSI37 / AR-HBONE Staggered Herringbone Weave Hatch clipped to Trapezoid
(defun s01-hatch-herringbone (lay x1 x2 yb1 yt1 yb2 yt2 u / ymin ymax ix0 ix1 iy0 iy1 ix iy bx by)
  (setq ymin (min yb1 yb2)
        ymax (max yt1 yt2)
        ix0  (- (fix (/ (- x1 (* 8.0 u)) (* 4.0 u))) 1)
        ix1  (+ (fix (/ (+ x2 (* 8.0 u)) (* 4.0 u))) 1)
        iy0  (- (fix (/ (- ymin (* 8.0 u)) (* 2.0 u))) 1)
        iy1  (+ (fix (/ (+ ymax (* 8.0 u)) (* 2.0 u))) 1)
        iy   iy0)
  (while (<= iy iy1)
    (setq ix ix0)
    (while (<= ix ix1)
      (setq bx (* 4.0 u ix)
            by (* 2.0 u iy))
      ;; +45 deg brick segment (length 3u x 3u)
      (s01-clip-draw-trap lay
        bx by
        (+ bx (* 3.0 u)) (+ by (* 3.0 u))
        x1 x2 yb1 yt1 yb2 yt2
      )
      ;; -45 deg staggered brick segment (length 3u x 3u)
      (s01-clip-draw-trap lay
        (+ bx (* 5.0 u)) (+ by (* 1.0 u))
        (+ bx (* 2.0 u)) (+ by (* 4.0 u))
        x1 x2 yb1 yt1 yb2 yt2
      )
      (setq ix (1+ ix))
    )
    (setq iy (1+ iy))
  )
)

;; Leader with crisp CAD arrowhead + multi-line label on TEXT_LABELS
(defun dl-leader-note (xtip ytip xelbow yelbow xtxt lines-list hgt / ha tx cy)
  (dl-line "TEXT_LABELS" xtip ytip xelbow yelbow)
  (dl-line "TEXT_LABELS" xelbow yelbow xtxt yelbow)
  (dl-arrow "TEXT_LABELS" xelbow yelbow xtip ytip 3.2 1.10)
  (setq ha (if (>= xtxt xelbow) 0 2))
  (setq tx (if (>= xtxt xelbow) (+ xtxt 1.1) (- xtxt 1.1)))
  (setq cy yelbow)
  (foreach ln lines-list
    (dl-text "TEXT_LABELS" tx cy hgt ln 0.0 ha 2 0.84)
    (setq cy (- cy (* 1.42 hgt)))
  )
)

;; Bold Consultant Section Cut Flags (8.8 x 8.8 mm) on SECTION_CENTER
(defun dl-sec-v-top (x ybot ytop lbl)
  (dl-line "SECTION_CENTER" x ybot x ytop)
  (dl-solid3 "SECTION_CENTER" (+ x 8.8) (- ytop 4.4) x ytop x (- ytop 8.8))
  (dl-text "SECTION_CENTER" (+ x 10.2) (- ytop 4.4) 5.2 lbl 0.0 0 2 0.88)
)

(defun dl-sec-v-bot (x ytop ybot lbl)
  (dl-line "SECTION_CENTER" x ytop x ybot)
  (dl-solid3 "SECTION_CENTER" (+ x 8.8) (+ ybot 4.4) x ybot x (+ ybot 8.8))
  (dl-text "SECTION_CENTER" (+ x 10.2) (+ ybot 4.4) 5.2 lbl 0.0 0 2 0.88)
)

(defun dl-sec-h-up (x1 x2 y xtri lbl lbl-left)
  (dl-line "SECTION_CENTER" x1 y x2 y)
  (dl-solid3 "SECTION_CENTER" xtri (+ y 8.8) (- xtri 4.4) y (+ xtri 4.4) y)
  (if lbl-left
    (dl-text "SECTION_CENTER" (- xtri 5.6) (+ y 4.6) 5.2 lbl 0.0 2 2 0.88)
    (dl-text "SECTION_CENTER" (+ xtri 5.6) (+ y 4.6) 5.2 lbl 0.0 0 2 0.88)
  )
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
  (dl-text "TITLEBLOCK_TEXT" 764.0 32.6 2.20 t1 0.0 1 2 0.78)
  (dl-text "TITLEBLOCK_TEXT" 764.0 27.4 2.25 t2 0.0 1 2 0.82)
  (dl-text "TITLEBLOCK_TEXT" 764.0 22.4 2.25 t3 0.0 1 2 0.82)

  (dl-text "TITLEBLOCK_TEXT" 689.5 12.4 2.5  "DRG. NO. :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 764.0 12.4 2.5  drgno        0.0 1 2 0.84)
)

;; ============================================================================
;; 1. SECTION 1-1 (SCALE 1:100) - PRECAST PSC LONGITUDINAL GIRDER + DECK SLAB
;; ============================================================================
(defun s01-draw-section-1-1 ( / s xmid xgL xgR xbrgL xbrgR xdkL xdkR xebL xtpL xtpR xebR
                                yb yb1 yb2 ytf1 ytf2 yeh ygtop ydtop ywc ydbotE ecg2 icg2 rcw fx xcur ytcur ybcur)
  (setq s      (* 0.01 *DL_K*)
        xmid   375.19
        xgL    (- xmid (* 0.5 (dl-param 'GIRDER_LEN) s))
        xgR    (+ xmid (* 0.5 (dl-param 'GIRDER_LEN) s))
        xbrgL  (+ xgL (* (dl-param 'END_TO_BRG) s))
        xbrgR  (- xgR (* (dl-param 'END_TO_BRG) s))
        xdkL   (- xbrgL (* (dl-param 'DECK_END_EXT) s))
        xdkR   (+ xbrgR (* (dl-param 'DECK_END_EXT) s))
        xebL   (+ xbrgL (* (dl-param 'END_BLK_FROM_BRG) s))
        xtpL   (+ xebL  (* (dl-param 'TAPER_LEN) s))
        xebR   (- xbrgR (* (dl-param 'END_BLK_FROM_BRG) s))
        xtpR   (- xebR  (* (dl-param 'TAPER_LEN) s))
        ecg2   (* 0.5 (dl-param 'END_CG_THK) s)
        icg2   (* 0.5 (dl-param 'INT_CG_THK) s)
        rcw    (* 200.0 s)
        yb     506.07
        yb1    (+ yb (* (dl-param 'BOT_BULB_EDGE_H) s))
        yb2    (+ yb1 (* (dl-param 'BOT_BULB_TAPER_H) s))
        ygtop  (+ yb (* (dl-param 'GIRDER_H) s))
        ytf2   (- ygtop (* (dl-param 'TOP_FLANGE_EDGE_D) s))
        yeh    (- ytf2 0.42)
        ytf1   (- ytf2  (* (dl-param 'TOP_FLANGE_HAUNCH_D) s))
        ydtop  (+ ygtop (* (dl-param 'DECK_SLAB_THK) s))
        ywc    (+ ydtop (* (dl-param 'WEARING_COAT_THK) s))
        ydbotE (- ydtop (* 400.0 s)))

  ;; Girder Bottom Soffit & Top Precast Surface (between End Cross Girders)
  (dl-line "CONCRETE" xgL yb xgR yb)
  (dl-line "CONCRETE" xgL yb xgL ydbotE)
  (dl-line "CONCRETE" xgR yb xgR ydbotE)
  (dl-line "CONCRETE" (+ xbrgL ecg2) ygtop (- xbrgR ecg2) ygtop)

  ;; Top Flange Lip Line (-150 mm) continuous across taper & midspan (broken only at 300 mm Int CG)
  (dl-line "CONCRETE" (+ xbrgL ecg2) ytf2 (- xmid icg2) ytf2)
  (dl-line "CONCRETE" (+ xmid icg2)  ytf2 (- xbrgR ecg2) ytf2)

  ;; End-Block 14.5 mm Top Chamfer Line (only in 1800 mm End-Block zone before 2000 mm taper)
  (dl-line "CONCRETE" (+ xbrgL ecg2) yeh xebL yeh)
  (dl-line "CONCRETE" xebR yeh (- xbrgR ecg2) yeh)

  ;; Deck Slab & Wearing Coat above girder (with 400 mm thickened end overhang outside End Cross Girder)
  (dl-poly "CONCRETE"
    (list
      (list (- xbrgL ecg2) ydbotE)
      (list xdkL ydbotE)
      (list xdkL (- ywc rcw))
      (list (+ xdkL rcw) (- ywc rcw))
      (list (+ xdkL rcw) ywc)
      (list (- xdkR rcw) ywc)
      (list (- xdkR rcw) (- ywc rcw))
      (list xdkR (- ywc rcw))
      (list xdkR ydbotE)
      (list (+ xbrgR ecg2) ydbotE)
    )
    nil
  )
  (dl-line "CONCRETE" (+ xdkL rcw) ydtop (- xdkR rcw) ydtop)

  ;; Expansion joint 200x200 end recesses (crisp crossed boxes at top corners)
  (dl-rect "BEARING_STOPPER" xdkL (- ywc rcw) (+ xdkL rcw) ywc)
  (dl-line "BEARING_STOPPER" xdkL (- ywc rcw) (+ xdkL rcw) ywc)
  (dl-line "BEARING_STOPPER" xdkL ywc (+ xdkL rcw) (- ywc rcw))

  (dl-rect "BEARING_STOPPER" (- xdkR rcw) (- ywc rcw) xdkR ywc)
  (dl-line "BEARING_STOPPER" (- xdkR rcw) (- ywc rcw) xdkR ywc)
  (dl-line "BEARING_STOPPER" (- xdkR rcw) ywc xdkR (- ywc rcw))

  ;; End Cross Girder Diaphragms (400 mm wide centered on C/L Brg, down to yb2)
  (dl-poly "CONCRETE"
    (list
      (list (- xbrgL ecg2) ydbotE)
      (list (- xbrgL ecg2) yb2)
      (list (+ xbrgL ecg2) yb2)
      (list (+ xbrgL ecg2) ygtop)
    )
    nil
  )
  (dl-poly "CONCRETE"
    (list
      (list (- xbrgR ecg2) ygtop)
      (list (- xbrgR ecg2) yb2)
      (list (+ xbrgR ecg2) yb2)
      (list (+ xbrgR ecg2) ydbotE)
    )
    nil
  )

  ;; Intermediate Cross Girder Diaphragm (300 mm wide at midspan, down to yb1)
  (dl-rect "CONCRETE" (- xmid icg2) yb1 (+ xmid icg2) ygtop)

  ;; Exact 2000 mm End-Block-to-Web Taper Zones (yb1 = +250 mm, yb2 = +450 mm, zero stub below yb2)
  (dl-line "CONCRETE" xebL yb1  xebL ytf2)
  (dl-line "CONCRETE" xtpL yb2  xtpL ytf1)
  (dl-line "CONCRETE" xebL yb1  xtpL yb2)
  (dl-line "CONCRETE" xebL ytf2 xtpL ytf1)

  (dl-line "CONCRETE" xebR yb1  xebR ytf2)
  (dl-line "CONCRETE" xtpR yb2  xtpR ytf1)
  (dl-line "CONCRETE" xtpR yb2  xebR yb1)
  (dl-line "CONCRETE" xtpR ytf1 xebR ytf2)

  ;; Continuous Bottom Bulb (+250 mm yb1 from xebL, +450 mm yb2 from xtpL) & Midspan Haunch (-250 mm ytf1)
  (dl-line "CONCRETE" xtpL ytf1 (- xmid icg2) ytf1)
  (dl-line "CONCRETE" (+ xmid icg2) ytf1 xtpR ytf1)
  (dl-line "CONCRETE" xtpL yb2  (- xmid icg2) yb2)
  (dl-line "CONCRETE" (+ xmid icg2) yb2  xtpR yb2)
  (dl-line "CONCRETE" xebL yb1  (- xmid icg2) yb1)
  (dl-line "CONCRETE" (+ xmid icg2) yb1  xebR yb1)

  ;; Exact 9 Graduated Vertical Shading Lines inside 2000 mm Taper Zones
  (foreach fx '(0.249 0.387 0.513 0.625 0.725 0.812 0.888 0.937 0.976)
    (setq xcur  (+ xebL (* fx (- xtpL xebL)))
          ybcur (+ yb1  (* fx (- yb2 yb1)))
          ytcur (+ ytf2 (* fx (- ytf1 ytf2))))
    (dl-line "CONCRETE" xcur ybcur xcur ytcur)

    (setq xcur (- xebR (* fx (- xebR xtpR))))
    (dl-line "CONCRETE" xcur ybcur xcur ytcur)
  )

  ;; Vertical Centerlines at C/L of Bearing / End Cross Girder + Midspan
  (dl-ltype-line "SECTION_CENTER" "CENTER" xbrgL (- yb 4.0) xbrgL 578.5)
  (dl-ltype-line "SECTION_CENTER" "CENTER" xbrgR (- yb 4.0) xbrgR 578.5)
  (dl-ltype-line "SECTION_CENTER" "CENTER" xmid  (- yb 4.0) xmid  (+ ywc 2.0))

  ;; Horizontal Leader Arrows (<- / ->) to ℄ OF BRG/END CROSS GIRDER
  (dl-line  "TEXT_LABELS" xbrgL 574.2 (+ xbrgL 9.2) 574.2)
  (dl-arrow "TEXT_LABELS" (+ xbrgL 9.2) 574.2 xbrgL 574.2 3.2 1.10)
  (dl-cl-label "TEXT_LABELS" (+ xbrgL 10.6) 574.2 2.75 " OF BRG/END CROSS GIRDER" 0)

  (dl-line  "TEXT_LABELS" xbrgR 574.2 (- xbrgR 9.2) 574.2)
  (dl-arrow "TEXT_LABELS" (- xbrgR 9.2) 574.2 xbrgR 574.2 3.2 1.10)
  (dl-cl-label "TEXT_LABELS" (- xbrgR 10.6) 574.2 2.75 " OF BRG/END CROSS GIRDER" 2)

  ;; Component Callouts
  (dl-leader-note 287.5 ywc 287.5 559.0 293.0 '("DECK SLAB") 2.70)
  (dl-text "TEXT_LABELS" 210.0 529.0 2.75 "PRE CAST PSC"        0.0 0 0 0.85)
  (dl-text "TEXT_LABELS" 210.0 524.8 2.75 "LONGITUDINAL GIRDER" 0.0 0 0 0.85)
  (dl-leader-note xmid 512.0 xmid 498.5 (+ xmid 5.5) '("INTERMEDIATE CROSS GIRDER") 2.65)

  ;; Native Associative Dimensions (GFC_DIM_100)
  ;; Top Dimensions: 730 + 43500 C/C OF BRG. + 730
  (dl-dim-h "GFC_DIM_100" xdkL  xbrgL ywc ywc 564.7 "")
  (dl-dim-h "GFC_DIM_100" xbrgL xbrgR ywc ywc 564.7 "43500 C/C OF BRG.")
  (dl-dim-h "GFC_DIM_100" xbrgR xdkR  ywc ywc 564.7 "")

  ;; Left & Right End-Bearing Offset 500 + Diaphragm Widths (400 End CG & 300 Int CG) + 2800 Girder Height
  (dl-dim-h "GFC_DIM_100" xgL xbrgL 515.4 515.4 515.4 "")
  (dl-dim-h "GFC_DIM_100" (- xbrgL ecg2) (+ xbrgL ecg2) 533.5 533.5 533.5 "")
  (dl-dim-h "GFC_DIM_100" (- xbrgR ecg2) (+ xbrgR ecg2) 533.5 533.5 533.5 "")
  (dl-dim-h "GFC_DIM_100" (- xmid icg2)  (+ xmid icg2)  529.5 529.5 529.5 "")
  (dl-dim-v "GFC_DIM_100" yb ygtop (+ xtpL 35.0) (+ xtpL 35.0) (+ xtpL 35.0) "")

  ;; Bottom Chain Dimensions: 1800 + 2000 + 35900 + 2000 + 1800 + 500 & Overall 44500
  (dl-dim-h "GFC_DIM_100" xbrgL xebL  yb  yb1 493.9 "")
  (dl-dim-h "GFC_DIM_100" xebL  xtpL  yb1 yb2 493.9 "")
  (dl-dim-h "GFC_DIM_100" xtpL  xtpR  yb2 yb2 493.9 "")
  (dl-dim-h "GFC_DIM_100" xtpR  xebR  yb2 yb1 493.9 "")
  (dl-dim-h "GFC_DIM_100" xebR  xbrgR yb1 yb  493.9 "")
  (dl-dim-h "GFC_DIM_100" xbrgR xgR   yb  yb  493.9 "")
  (dl-dim-h "GFC_DIM_100" xgL   xgR   yb  yb  485.7 "44500 (LENGTH OF LONGITUDINAL GIRDER)")

  ;; View Title
  (dl-title-ul xmid 472.5 3.8 "SECTION 1-1" "(SCALE 1:100)")
)

;; ============================================================================
;; 2. PLAN (SCALE 1:100) - PRECAST PSC LONGITUDINAL GIRDER
;; ============================================================================
(defun s01-draw-plan ( / s xmid xgL xgR xbrgL xbrgR xebL xtpL xtpR xebR xs4
                         yc htf hbf hweb ecg2 icg2 hpad rhole)
  (setq s     (* 0.01 *DL_K*)
        xmid  375.11
        xgL   (- xmid (* 0.5 (dl-param 'GIRDER_LEN) s))
        xgR   (+ xmid (* 0.5 (dl-param 'GIRDER_LEN) s))
        xbrgL (+ xgL (* (dl-param 'END_TO_BRG) s))
        xbrgR (- xgR (* (dl-param 'END_TO_BRG) s))
        xebL  (+ xgL (* (dl-param 'END_BLK_FROM_END) s))
        xtpL  (+ xebL (* (dl-param 'TAPER_LEN) s))
        xebR  (- xgR (* (dl-param 'END_BLK_FROM_END) s))
        xtpR  (- xebR (* (dl-param 'TAPER_LEN) s))
        xs4   515.48
        yc    396.64
        htf   (* 0.5 (dl-param 'TOP_FLANGE_W) s)
        hbf   (* 0.5 (dl-param 'BOT_FLANGE_W) s)
        hweb  (* 0.5 (dl-param 'WEB_THK) s)
        ecg2  (* 0.5 (dl-param 'END_CG_THK) s)
        icg2  (* 0.5 (dl-param 'INT_CG_THK) s)
        hpad  (* 0.5 (dl-param 'BRG_PAD_W) s)
        rhole (* 0.5 (dl-param 'LIFT_HOLE_DIA) s))

  ;; Outer 1000 mm Top Flange Outline (CONCRETE)
  (dl-rect "CONCRETE" xgL (- yc htf) xgR (+ yc htf))

  ;; Hidden Bottom Flange (900 mm) & Web Taper (900 -> 300 mm) Lines (broken cleanly across 400 mm End CG)
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" xgL (- yc hbf) (- xbrgL ecg2) (- yc hbf))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" xgL (+ yc hbf) (- xbrgL ecg2) (+ yc hbf))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (+ xbrgL ecg2) (- yc hbf) xebL (- yc hbf))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (+ xbrgL ecg2) (+ yc hbf) xebL (+ yc hbf))

  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" xebL (- yc hbf) xtpL (- yc hweb))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" xebL (+ yc hbf) xtpL (+ yc hweb))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" xtpL (- yc hweb) (- xmid icg2) (- yc hweb))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" xtpL (+ yc hweb) (- xmid icg2) (+ yc hweb))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (+ xmid icg2) (- yc hweb) xtpR (- yc hweb))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (+ xmid icg2) (+ yc hweb) xtpR (+ yc hweb))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" xtpR (- yc hweb) xebR (- yc hbf))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" xtpR (+ yc hweb) xebR (+ yc hbf))

  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" xebR (- yc hbf) (- xbrgR ecg2) (- yc hbf))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" xebR (+ yc hbf) (- xbrgR ecg2) (+ yc hbf))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (+ xbrgR ecg2) (- yc hbf) xgR (- yc hbf))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (+ xbrgR ecg2) (+ yc hbf) xgR (+ yc hbf))

  ;; End Cross Girder Precast Nibs (hidden ticks at 400 mm diaphragm) + Intermediate Cross Girder Nibs
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (- xbrgL ecg2) (- yc htf) (- xbrgL ecg2) (- yc hbf))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (+ xbrgL ecg2) (- yc htf) (+ xbrgL ecg2) (- yc hbf))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (- xbrgL ecg2) (+ yc hbf) (- xbrgL ecg2) (+ yc htf))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (+ xbrgL ecg2) (+ yc hbf) (+ xbrgL ecg2) (+ yc htf))

  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (- xbrgR ecg2) (- yc htf) (- xbrgR ecg2) (- yc hbf))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (+ xbrgR ecg2) (- yc htf) (+ xbrgR ecg2) (- yc hbf))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (- xbrgR ecg2) (+ yc hbf) (- xbrgR ecg2) (+ yc htf))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (+ xbrgR ecg2) (+ yc hbf) (+ xbrgR ecg2) (+ yc htf))

  (dl-line "CONCRETE" (- xmid icg2) (- yc htf) (- xmid icg2) (- yc hweb))
  (dl-line "CONCRETE" (+ xmid icg2) (- yc htf) (+ xmid icg2) (- yc hweb))
  (dl-line "CONCRETE" (- xmid icg2) (+ yc hweb) (- xmid icg2) (+ yc htf))
  (dl-line "CONCRETE" (+ xmid icg2) (+ yc hweb) (+ xmid icg2) (+ yc htf))

  ;; Dashed Bearing Pad Square (625x625 mm) + Sleeve Circle at both ends of Plan
  (dl-ltype-rect "CONCRETE_HIDDEN" "DASHED" (- xbrgL hpad) (- yc hpad) (+ xbrgL hpad) (+ yc hpad))
  (dl-circle     "CONCRETE" xbrgL yc rhole)

  (dl-ltype-rect "CONCRETE_HIDDEN" "DASHED" (- xbrgR hpad) (- yc hpad) (+ xbrgR hpad) (+ yc hpad))
  (dl-circle     "CONCRETE" xbrgR yc rhole)

  ;; Centerlines
  (dl-ltype-line "SECTION_CENTER" "CENTER" (- xgL 8.5) yc (+ xgR 8.5) yc)
  (dl-ltype-line "SECTION_CENTER" "CENTER" xbrgL (- yc 12.0) xbrgL 434.5)
  (dl-ltype-line "SECTION_CENTER" "CENTER" xbrgR (- yc 12.0) xbrgR 434.5)
  (dl-ltype-line "SECTION_CENTER" "CENTER" xmid  (- yc 16.5) xmid  417.0)

  ;; Horizontal Leader Arrows (<- / ->) to ℄ OF BRG. & ℄ OF INTERMEDIATE GIRDER
  (dl-line  "TEXT_LABELS" xbrgL 430.5 (+ xbrgL 9.2) 430.5)
  (dl-arrow "TEXT_LABELS" (+ xbrgL 9.2) 430.5 xbrgL 430.5 3.2 1.10)
  (dl-cl-label "TEXT_LABELS" (+ xbrgL 10.6) 430.5 2.75 " OF BRG." 0)

  (dl-line  "TEXT_LABELS" xbrgR 430.5 (- xbrgR 9.2) 430.5)
  (dl-arrow "TEXT_LABELS" (- xbrgR 9.2) 430.5 xbrgR 430.5 3.2 1.10)
  (dl-cl-label "TEXT_LABELS" (- xbrgR 10.6) 430.5 2.75 " OF BRG." 2)

  (dl-cl-label "TEXT_LABELS" (- xmid 1.2) 381.0 2.65 " OF INTERMEDIATE GIRDER" 0)

  ;; Bold Filled Section Cut Markers: 1-1, 2-2, 3-3, 4-4
  (dl-sec-h-up 12.0 34.0 yc 19.1 "1" nil)
  (dl-sec-h-up 716.0 738.0 yc 731.1 "1" T)

  (dl-sec-v-top xbrgL 435.5 451.7 "2")
  (dl-sec-v-bot xbrgL 353.0 336.3 "2")

  (dl-sec-v-top xmid  435.5 451.7 "3")
  (dl-sec-v-bot xmid  353.0 336.3 "3")

  (dl-sec-v-top xs4   435.5 451.7 "4")
  (dl-sec-v-bot xs4   353.0 336.3 "4")

  ;; Top Dimensions (GFC_DIM_100): 500 + 21750 + 21750 + 500, and 43500 (C/C OF BEARING)
  (dl-dim-h "GFC_DIM_100" xgL   xbrgL (+ yc htf) (+ yc htf) 411.8 "")
  (dl-dim-h "GFC_DIM_100" xbrgL xmid  (+ yc htf) (+ yc htf) 411.8 "")
  (dl-dim-h "GFC_DIM_100" xmid  xbrgR (+ yc htf) (+ yc htf) 411.8 "")
  (dl-dim-h "GFC_DIM_100" xbrgR xgR   (+ yc htf) (+ yc htf) 411.8 "")
  (dl-dim-h "GFC_DIM_100" xbrgL xbrgR 411.8 411.8 419.5 "43500 (C/C OF BEARING)")

  ;; Bottom Dimensions (GFC_DIM_100): 2300 + 2000 + 35900 + 2000 + 2300, and 44500
  (dl-dim-h "GFC_DIM_100" xgL  xebL (- yc htf) (- yc htf) 367.6 "")
  (dl-dim-h "GFC_DIM_100" xebL xtpL (- yc htf) (- yc htf) 367.6 "")
  (dl-dim-h "GFC_DIM_100" xtpL xtpR (- yc htf) (- yc htf) 367.6 "")
  (dl-dim-h "GFC_DIM_100" xtpR xebR (- yc htf) (- yc htf) 367.6 "")
  (dl-dim-h "GFC_DIM_100" xebR xgR  (- yc htf) (- yc htf) 367.6 "")
  (dl-dim-h "GFC_DIM_100" xgL  xgR  367.6 367.6 359.2 "44500 (LENGTH OF LONGITUDINAL GIRDER)")

  ;; View Title
  (dl-title-ul xmid 326.0 5.4 "PLAN" "(SCALE 1:100)")
)

;; ============================================================================
;; 3. CROSS-SECTIONS 2-2, 3-3 & 4-4 (SCALE 1:25)
;; ============================================================================
(defun s01-draw-roughened-top-joint (cx ytop htf / lip x1 x2 step xk)
  ;; Outer 62.5 mm (3.68 mm paper) horizontal lips ONLY — NO solid line across central joint!
  (setq lip  (* 62.5 0.04 *DL_K*)
        x1   (+ (- cx htf) lip)
        x2   (- (+ cx htf) lip)
        step (/ (- x2 x1) 8.0)
        xk   (+ x1 step))
  (dl-line "CONCRETE" (- cx htf) ytop x1 ytop)
  (dl-line "CONCRETE" x2 ytop (+ cx htf) ytop)
  ;; Crisp slanted roughened keyway ticks across central construction joint
  (while (< xk (- x2 0.5))
    (dl-line "CONCRETE_HIDDEN" (- xk 0.55) (- ytop 0.50) (+ xk 0.55) (+ ytop 0.50))
    (setq xk (+ xk step))
  )
)

(defun s01-draw-cross-section (cx yb mode sec-title / s ytop htf hbf hweb ybulb1 ybulb2 ytf2 ytf1 yeh)
  (setq s      (* 0.04 *DL_K*)
        ytop   (+ yb (* (dl-param 'GIRDER_H) s))
        htf    (* 0.5 (dl-param 'TOP_FLANGE_W) s)
        hbf    (* 0.5 (dl-param 'BOT_FLANGE_W) s)
        hweb   (* 0.5 (dl-param 'WEB_THK) s)
        ybulb1 (+ yb (* (dl-param 'BOT_BULB_EDGE_H) s))
        ybulb2 (+ ybulb1 (* (dl-param 'BOT_BULB_TAPER_H) s))
        ytf2   (- ytop (* (dl-param 'TOP_FLANGE_EDGE_D) s))
        ytf1   (- ytf2 (* (dl-param 'TOP_FLANGE_HAUNCH_D) s))
        yeh    (- ytf2 (* (dl-param 'END_BLK_HAUNCH_D) s)))

  ;; Open Top Flange Construction Joint with Outer Lips + Roughened Keyway Ticks
  (s01-draw-roughened-top-joint cx ytop htf)

  (cond
    ;; ---- SECTION 2-2: AT SUPPORT / END CROSS GIRDER ----
    ((= mode "S22")
      ;; Main 900 mm End Block with 1000 mm Top Flange (OPEN across central top surface)
      (dl-poly "CONCRETE"
        (list
          (list (- cx htf) ytop)
          (list (- cx htf) ytf2)
          (list (- cx hbf) yeh)
          (list (- cx hbf) yb)
          (list (+ cx hbf) yb)
          (list (+ cx hbf) yeh)
          (list (+ cx htf) ytf2)
          (list (+ cx htf) ytop)
        )
        nil
      )
      ;; Precast End Cross Girder 50 mm side shear-key strips (from +250 up to top flange lip)
      (dl-poly "CONCRETE"
        (list
          (list (- cx hbf) ybulb1)
          (list (- cx htf) ybulb1)
          (list (- cx htf) ytf2)
        )
        nil
      )
      (dl-poly "CONCRETE"
        (list
          (list (+ cx hbf) ybulb1)
          (list (+ cx htf) ybulb1)
          (list (+ cx htf) ytf2)
        )
        nil
      )
      (s01-hatch-herringbone "HATCH" (- cx htf) (- cx hbf) ybulb1 ytf2 ybulb1 yeh 1.65)
      (s01-hatch-herringbone "HATCH" (+ cx hbf) (+ cx htf) ybulb1 yeh  ybulb1 ytf2 1.65)

      ;; Dimensions (GFC_DIM_25)
      (dl-dim-h "GFC_DIM_25" (- cx htf) (+ cx htf) ytop ytop (+ ytop 12.4) "")
      (dl-dim-h "GFC_DIM_25" (- cx htf) (- cx hbf) ybulb1 yb (- yb 4.2) "")
      (dl-dim-h "GFC_DIM_25" (+ cx hbf) (+ cx htf) yb ybulb1 (- yb 4.2) "")
      (dl-dim-h "GFC_DIM_25" (- cx hbf) (+ cx hbf) yb   yb   (- yb 11.2) "")
      (dl-dim-v "GFC_DIM_25" yb ytop (- cx htf) (- cx htf) (- cx 52.4) "")
      (dl-dim-v "GFC_DIM_25" ytf2 ytop (+ cx htf) (+ cx htf) (+ cx 43.0) "")
      (dl-dim-v "GFC_DIM_25" yeh  ytf2 (+ cx hbf) (+ cx htf) (+ cx 35.5) "14.5")

      ;; Angled Leader Arrow from Top Center + Side Callouts
      (dl-leader-note cx ytop (+ cx 31.5) (- ytop 31.5) (+ cx 37.5)
        '("TOP SURFACE SHALL BE" "ROUGHENED FOR CONSTRUCTION" "JOINT BEFORE INITIAL SETTING") 2.65)
      (dl-leader-note (+ cx htf) (+ yb 62.0) (+ cx 34.0) (+ yb 62.0) (+ cx 37.5)
        '("PRE-CAST PORTION OF" "END CROSS GIRDER") 2.65)
      (dl-leader-note (+ cx 12.0) (+ yb 34.0) (+ cx 34.0) (+ yb 34.0) (+ cx 37.5)
        '("PRE CAST PSC" "LONGITUDINAL GIRDER") 2.65)
    )

    ;; ---- SECTION 3-3: AT INTERMEDIATE CROSS GIRDER ----
    ((= mode "S33")
      ;; Main I-Girder Concrete Outline (OPEN across central top surface)
      (dl-poly "CONCRETE"
        (list
          (list (- cx htf)  ytop)
          (list (- cx htf)  ytf2)
          (list (- cx hweb) ytf1)
          (list (- cx hweb) ybulb2)
          (list (- cx hbf)  ybulb1)
          (list (- cx hbf)  yb)
          (list (+ cx hbf)  yb)
          (list (+ cx hbf)  ybulb1)
          (list (+ cx hweb) ybulb2)
          (list (+ cx hweb) ytf1)
          (list (+ cx htf)  ytf2)
          (list (+ cx htf)  ytop)
        )
        nil
      )
      ;; Precast Portion of Intermediate Cross Girder on Both Sides of Web (Exact Herringbone Hatch)
      (dl-line "CONCRETE" (- cx hbf) ybulb1 (- cx htf) ytf2)
      (dl-line "CONCRETE" (+ cx hbf) ybulb1 (+ cx htf) ytf2)
      (s01-hatch-herringbone "HATCH" (- cx hbf)  (- cx hweb) ybulb1 ytf2 ybulb2 ytf1 2.12)
      (s01-hatch-herringbone "HATCH" (+ cx hweb) (+ cx hbf)  ybulb2 ytf1 ybulb1 ytf2 2.12)

      ;; Dimensions (GFC_DIM_25):
      ;; 1000 above top flange; 350 | 300 | 350 INSIDE upper cross-girder/web; 300 | 300 INSIDE lower cheeks!
      (dl-dim-h "GFC_DIM_25" (- cx htf)  (+ cx htf)  ytop ytop (+ ytop 12.4) "")
      (dl-dim-h "GFC_DIM_25" (- cx htf)  (- cx hweb) ytf2 ytf1 (- ytf1 6.5)  "")
      (dl-dim-h "GFC_DIM_25" (- cx hweb) (+ cx hweb) ytf1 ytf1 (- ytf1 6.5)  "")
      (dl-dim-h "GFC_DIM_25" (+ cx hweb) (+ cx htf)  ytf1 ytf2 (- ytf1 6.5)  "")
      (dl-dim-h "GFC_DIM_25" (- cx hbf)  (- cx hweb) ybulb1 ybulb2 (+ ybulb2 8.0) "")
      (dl-dim-h "GFC_DIM_25" (+ cx hweb) (+ cx hbf)  ybulb2 ybulb1 (+ ybulb2 8.0) "")
      (dl-dim-h "GFC_DIM_25" (- cx hbf)  (+ cx hbf)  yb yb (- yb 10.7) "")

      (dl-dim-v "GFC_DIM_25" yb ytop (- cx htf) (- cx htf) (- cx 43.6) "")
      (dl-dim-v "GFC_DIM_25" ytf2 ytop (+ cx htf)  (+ cx htf) (+ cx 43.0) "")
      (dl-dim-v "GFC_DIM_25" ytf1 ytf2 (+ cx hweb) (+ cx htf) (+ cx 35.5) "")
      (dl-dim-v "GFC_DIM_25" yb     ybulb1 (+ cx hbf) (+ cx hbf)  (+ cx 35.5) "")
      (dl-dim-v "GFC_DIM_25" ybulb1 ybulb2 (+ cx hbf) (+ cx hweb) (+ cx 35.5) "")

      ;; Angled Leader Arrow from Top Center + Side Callouts
      (dl-leader-note cx ytop (+ cx 31.5) (- ytop 31.5) (+ cx 37.5)
        '("TOP SURFACE SHALL BE" "ROUGHENED FOR CONSTRUCTION" "JOINT BEFORE INITIAL SETTING") 2.65)
      (dl-leader-note (+ cx 22.0) (+ yb 96.0) (+ cx 34.0) (+ yb 96.0) (+ cx 37.5)
        '("PRE-CAST PORTION OF" "INTERMEDIATE CROSS GIRDER") 2.65)
      (dl-leader-note (+ cx 3.0) (+ yb 52.0) (+ cx 34.0) (+ yb 52.0) (+ cx 37.5)
        '("PRE CAST PSC" "LONGITUDINAL GIRDER") 2.65)
    )

    ;; ---- SECTION 4-4: TYPICAL MIDSPAN I-SECTION ----
    (T
      (dl-poly "CONCRETE"
        (list
          (list (- cx htf)  ytop)
          (list (- cx htf)  ytf2)
          (list (- cx hweb) ytf1)
          (list (- cx hweb) ybulb2)
          (list (- cx hbf)  ybulb1)
          (list (- cx hbf)  yb)
          (list (+ cx hbf)  yb)
          (list (+ cx hbf)  ybulb1)
          (list (+ cx hweb) ybulb2)
          (list (+ cx hweb) ytf1)
          (list (+ cx htf)  ytf2)
          (list (+ cx htf)  ytop)
        )
        nil
      )

      ;; Dimensions (GFC_DIM_25)
      (dl-dim-h "GFC_DIM_25" (- cx htf)  (+ cx htf)  ytop ytop (+ ytop 12.4) "")
      (dl-dim-h "GFC_DIM_25" (- cx htf)  (- cx hweb) ytf2 ytf1 (- ytf1 8.5)  "")
      (dl-dim-h "GFC_DIM_25" (- cx hweb) (+ cx hweb) ytf1 ytf1 (- ytf1 8.5)  "")
      (dl-dim-h "GFC_DIM_25" (+ cx hweb) (+ cx htf)  ytf1 ytf2 (- ytf1 8.5)  "")
      (dl-dim-h "GFC_DIM_25" (- cx hbf)  (- cx hweb) ybulb1 ybulb2 (+ ybulb2 8.0) "")
      (dl-dim-h "GFC_DIM_25" (+ cx hweb) (+ cx hbf)  ybulb2 ybulb1 (+ ybulb2 8.0) "")
      (dl-dim-h "GFC_DIM_25" (- cx hbf)  (+ cx hbf)  yb yb (- yb 10.7) "")

      (dl-dim-v "GFC_DIM_25" yb ytop (- cx htf) (- cx htf) (- cx 43.6) "")
      (dl-dim-v "GFC_DIM_25" ytf2 ytop (+ cx htf)  (+ cx htf) (+ cx 43.0) "")
      (dl-dim-v "GFC_DIM_25" ytf1 ytf2 (+ cx hweb) (+ cx htf) (+ cx 35.5) "")
      (dl-dim-v "GFC_DIM_25" yb     ybulb1 (+ cx hbf) (+ cx hbf)  (+ cx 35.5) "")
      (dl-dim-v "GFC_DIM_25" ybulb1 ybulb2 (+ cx hbf) (+ cx hweb) (+ cx 35.5) "")

      ;; Angled Leader Arrow from Top Center + Side Callouts
      (dl-leader-note cx ytop (+ cx 31.5) (- ytop 31.5) (+ cx 37.5)
        '("TOP SURFACE SHALL BE" "ROUGHENED FOR CONSTRUCTION" "JOINT BEFORE INITIAL SETTING") 2.65)
      (dl-leader-note (+ cx 3.0) (+ yb 52.0) (+ cx 34.0) (+ yb 52.0) (+ cx 37.5)
        '("PRE CAST PSC" "LONGITUDINAL GIRDER") 2.65)
    )
  )

  ;; Section Title & Scale
  (dl-title-ul cx (- yb 25.0) 5.0 sec-title "(SCALE 1:25)")
)

;; ============================================================================
;; 4. NOTES:- (1..7) ON NOTES LAYER
;; ============================================================================
(defun s01-draw-notes ( / xn yn notes-list cur-y)
  (setq xn 626.0 yn 325.0)
  (dl-text "NOTES" xn yn 4.8 "NOTES:-" 0.0 0 0 0.88)
  (dl-line "NOTES" xn (- yn 1.4) (+ xn 34.5) (- yn 1.4))

  (setq notes-list
    (list
      '(0.0 "1. ALL DIMENSIONS ARE IN MILLIMETERS UNLESS OTHERWISE")
      '(5.8 "MENTIONED.")
      '(0.0 "2. DIMENSIONS ARE NOT TO BE SCALED, ONLY WRITTEN")
      '(5.8 "DIMENSIONS SHALL BE FOLLOWED.")
      '(0.0 "3. GRADE OF CONCRETE SHALL BE AS BELOW:-")
      '(5.8 "a) PRECAST PSC GIRDER ........................ M50")
      '(0.0 "4. CLEAR COVER TO OUTERMOST STEEL SHALL BE AS BELOW:-")
      '(5.8 "a) PRECAST PSC GIRDER ........................ 40mm")
      '(0.0 "5. REINFORCING STEEL SHALL BE HYSD (TMT) BARS (GRADE")
      '(5.8 "DESIGNATION Fe 500D) CONFORMING TO TABLE 18.1 OF")
      '(5.8 "IRC: 112-2020.")
      '(0.0 "6. 19 T 13 TYPE HT CABLES SHALL BE USED FOR PRESTRESSING.")
      '(0.0 "7. LIFTING STRAP HAS BEEN USED FOR LIFTING OF GIRDER.")
    )
  )
  (setq cur-y (- yn 7.4))
  (foreach item notes-list
    (dl-text "NOTES" (+ xn (car item)) cur-y 2.95 (cadr item) 0.0 0 0 0.80)
    (setq cur-y (- cur-y 5.15))
  )
)

;; ============================================================================
;; 5. MASTER COMMANDS: LGIRDERDIM & DLSD
;; ============================================================================
(defun c:LGIRDERDIM ( / *error* old-cmd old-osm old-fil old-lay old-col old-lt old-lts)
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

  (dl-setup-layers-and-styles '(100 25))

  (s01-draw-section-1-1)
  (s01-draw-plan)
  (s01-draw-cross-section  72.83 103.41 "S22" "SECTION 2-2")
  (s01-draw-cross-section 312.56 103.41 "S33" "SECTION 3-3")
  (s01-draw-cross-section 536.41 103.41 "S44" "SECTION 4-4")
  (s01-draw-notes)

  (dl-draw-a1-border-and-titleblock
    "DIMENSION DETAIL OF LONGITUDINAL GIRDER"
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
  (princ "\n[Design Line] SUCCESS! S01 Longitudinal Girder Dimension Detail generated.")
  (princ)
)

(defun c:DLSD () (c:LGIRDERDIM))

(princ "\n======================================================================")
(princ "\n DESIGN LINE AutoLISP: S01 Dimension Detail of Longitudinal Girder")
(princ "\n Type  LGIRDERDIM  (or  DLSD ) and press ENTER to generate drawing.")

;;; --- Zero-Click AutoCAD Vector PDF Plotter (Type PDFNOW or PDFCOLOR) ---
(vl-load-com)
(setq *DL_ACTIVE_SHEET* "S01_DIMENSION_DETAIL_OF_LONGITUDINAL_GIRDER")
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
