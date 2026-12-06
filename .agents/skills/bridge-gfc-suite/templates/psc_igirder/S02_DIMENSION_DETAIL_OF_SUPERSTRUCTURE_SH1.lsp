;; ============================================================================
;; DESIGN LINE CONSULTANCY SERVICES
;; FILE    : S02_DIMENSION_DETAIL_OF_SUPERSTRUCTURE_SH1.lsp
;; DRAWING : DIMENSION DETAIL OF SUPERSTRUCTURE - SHEET 1 (SPAN 1x45.0m)
;; PROJECT : CONSTRUCTION OF 45 m SPAN PSC I-GIRDER DOUBLE LANE STANDALONE BRIDGE
;;           NEAR UPGRADATION OF ROAD OF KOTLI TO SHIKARI Km 6th RD 925-975
;; SHEET   : A1 LANDSCAPE (841 x 594 mm) - MULTI-SCALE COLOR-CODED GFC SHEET
;;           * Section 1-1 & Deck Plan with A1/A2 Axis Bubbles       : 1:100
;;           * Section A-A (Expansion Joint Recess & Slab Haunch)    : 1:30 (labelled 1:100)
;; USAGE   : Load in AutoCAD via APPLOAD -> Type Command: SUPERDIM1 (or DLSD)
;; ============================================================================

;; ----------------------------------------------------------------------------
;; 0. PARAMETRIC MASTER DIMENSIONS IN MILLIMETERS (*DL_PARAMS*) & A1 PLOT FACTOR
;; ----------------------------------------------------------------------------
(setq *DL_K* 1.47847)

(setq *DL_PARAMS*
  '(
    (SPAN_EXP_CC         . 45000.0)
    (BRG_CC              . 43500.0)
    (GIRDER_LEN          . 44500.0)
    (EXP_TO_BRG          . 750.0)
    (EXP_GAP             . 40.0)
    (END_TO_BRG          . 500.0)
    (END_BLK_FROM_BRG    . 1800.0)
    (TAPER_LEN           . 2000.0)
    (END_CG_THK          . 400.0)
    (INT_CG_THK          . 300.0)
    (GIRDER_H            . 2800.0)
    (DECK_SLAB_THK       . 230.0)
    (WEARING_COAT_THK    . 65.0)
    (DECK_WIDTH          . 8400.0)
    (CARRIAGEWAY_W       . 7500.0)
    (CRASH_BARRIER_W     . 450.0)
    (GIRDER_SPACING      . 3000.0)
    (JACK_OFFSET_Y       . 1500.0)
    (SPOUT_SPACING       . 5000.0)
    (TOP_FLANGE_W        . 1000.0)
    (BOT_FLANGE_W        . 900.0)
    (WEB_THK             . 300.0)
    (BOT_BULB_EDGE_H     . 250.0)
    (BOT_BULB_TAPER_H    . 200.0)
    (TOP_FLANGE_EDGE_D   . 150.0)
    (TOP_FLANGE_HAUNCH_D . 100.0)
    (RECESS_W            . 200.0)
    (RECESS_H            . 200.0)
    (SLAB_HAUNCH_L       . 400.0)
    (SLAB_END_THICK_L    . 530.0)
  )
)

(defun dl-param (k)
  (cdr (assoc k *DL_PARAMS*))
)

;; ============================================================================
;; SHARED GOLD-STANDARD AUTOLISP FOUNDATION BLOCK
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

(defun dl-fill-rect (lay x1 y1 x2 y2)
  (dl-solid3 lay x1 y1 x2 y1 x2 y2)
  (dl-solid3 lay x1 y1 x2 y2 x1 y2)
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
      (setq xs (- x (* 0.49 h (strlen suffix)) (* 0.95 h)))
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

;; Consultant Oval Axis Bubble (A1 / A2) + Vertical Centerline
(defun dl-axis-oval (cx cy rx ry lbl yline1 yline2 / pts i ang)
  (setq pts nil i 0)
  (while (< i 24)
    (setq ang (* 2.0 pi (/ (float i) 24.0))
          pts (cons (list (+ cx (* rx (cos ang))) (+ cy (* ry (sin ang)))) pts)
          i   (1+ i))
  )
  (dl-poly "SECTION_CENTER" (reverse pts) T)
  (dl-text "SECTION_CENTER" cx cy (* ry 0.72) lbl 0.0 1 2 0.86)
  (dl-ltype-line "SECTION_CENTER" "CENTER" cx yline1 cx yline2)
)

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

;; Bold Consultant Section Cut Flags (8.8 x 8.8 mm)
(defun dl-sec-v-top (x ybot ytop lbl)
  (dl-line "SECTION_CENTER" x ybot x ytop)
  (dl-solid3 "SECTION_CENTER" (+ x 8.8) (- ytop 4.4) x ytop x (- ytop 8.8))
  (dl-text "SECTION_CENTER" (+ x 10.2) (- ytop 4.4) 5.0 lbl 0.0 0 2 0.88)
)

(defun dl-sec-v-bot (x ytop ybot lbl)
  (dl-line "SECTION_CENTER" x ytop x ybot)
  (dl-solid3 "SECTION_CENTER" (+ x 8.8) (+ ybot 4.4) x ybot x (+ ybot 8.8))
  (dl-text "SECTION_CENTER" (+ x 10.2) (+ ybot 4.4) 5.0 lbl 0.0 0 2 0.88)
)

(defun dl-sec-h-up (x1 x2 y xtri lbl lbl-left)
  (dl-line "SECTION_CENTER" x1 y x2 y)
  (dl-solid3 "SECTION_CENTER" xtri (+ y 8.8) (- xtri 4.4) y (+ xtri 4.4) y)
  (if lbl-left
    (dl-text "SECTION_CENTER" (- xtri 5.5) (+ y 4.6) 5.0 lbl 0.0 2 2 0.88)
    (dl-text "SECTION_CENTER" (+ xtri 5.5) (+ y 4.6) 5.0 lbl 0.0 0 2 0.88)
  )
)

;; Jack symbol (circle with 45-deg X cross)
(defun s02-jack-mark (cx cy r / d)
  (dl-circle "BEARING_STOPPER" cx cy r)
  (setq d (* 0.7071 r))
  (dl-line "BEARING_STOPPER" (- cx d) (- cy d) (+ cx d) (+ cy d))
  (dl-line "BEARING_STOPPER" (- cx d) (+ cy d) (+ cx d) (- cy d))
)

;; Drainage spout plan symbol (6.7 x 5.2 mm chamber with diagonal throat & central grate)
(defun s02-drain-spout (cx yedge dir-y / y2 ymin ymax ym)
  (setq y2   (+ yedge (* dir-y 5.2))
        ymin (min yedge y2)
        ymax (max yedge y2)
        ym   (* 0.5 (+ ymin ymax)))
  (dl-rect "CONCRETE" (- cx 3.35) ymin (+ cx 3.35) ymax)
  (dl-fill-rect "BEARING_STOPPER" (- cx 0.95) (- ym 0.85) (+ cx 0.95) (+ ym 0.85))
  (dl-line "HATCH" (- cx 3.35) ymin (- cx 0.95) (- ym 0.85))
  (dl-line "HATCH" (+ cx 3.35) ymin (+ cx 0.95) (- ym 0.85))
  (dl-line "HATCH" (- cx 3.35) ymax (- cx 0.95) (+ ym 0.85))
  (dl-line "HATCH" (+ cx 3.35) ymax (+ cx 0.95) (+ ym 0.85))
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
;; 1. SECTION 1-1 (SCALE 1:100) - SUPERSTRUCTURE LONGITUDINAL SECTION
;; ============================================================================
(defun s02-draw-section-1-1 ( / s xmid xexpL xexpR xbrgL xbrgR xdkL xdkR xgL xgR
                                xebL xtpL xtpR xebR ecg2 icg2 rcw yb yb1 yb2 ygtop ytf2 yeh ytf1 ydtop ywc ydbotE
                                fx xcur ybcur ytcur)
  (setq s      (* 0.01 *DL_K*)
        xmid   409.06
        xexpL  (- xmid (* 0.5 (dl-param 'SPAN_EXP_CC) s))
        xexpR  (+ xmid (* 0.5 (dl-param 'SPAN_EXP_CC) s))
        xbrgL  (+ xexpL (* (dl-param 'EXP_TO_BRG) s))
        xbrgR  (- xexpR (* (dl-param 'EXP_TO_BRG) s))
        xdkL   (+ xexpL (* 0.5 (dl-param 'EXP_GAP) s))
        xdkR   (- xexpR (* 0.5 (dl-param 'EXP_GAP) s))
        xgL    (- xbrgL (* (dl-param 'END_TO_BRG) s))
        xgR    (+ xbrgR (* (dl-param 'END_TO_BRG) s))
        xebL   (+ xbrgL (* (dl-param 'END_BLK_FROM_BRG) s))
        xtpL   (+ xebL  (* (dl-param 'TAPER_LEN) s))
        xebR   (- xbrgR (* (dl-param 'END_BLK_FROM_BRG) s))
        xtpR   (- xebR  (* (dl-param 'TAPER_LEN) s))
        ecg2   (* 0.5 (dl-param 'END_CG_THK) s)
        icg2   (* 0.5 (dl-param 'INT_CG_THK) s)
        rcw    (* (dl-param 'RECESS_W) s)
        yb     464.67
        yb1    (+ yb (* (dl-param 'BOT_BULB_EDGE_H) s))
        yb2    (+ yb1 (* (dl-param 'BOT_BULB_TAPER_H) s))
        ygtop  (+ yb (* (dl-param 'GIRDER_H) s))
        ytf2   (- ygtop (* (dl-param 'TOP_FLANGE_EDGE_D) s))
        yeh    (- ytf2 0.42)
        ytf1   (- ytf2  (* (dl-param 'TOP_FLANGE_HAUNCH_D) s))
        ydtop  (+ ygtop (* (dl-param 'DECK_SLAB_THK) s))
        ywc    (+ ydtop (* (dl-param 'WEARING_COAT_THK) s))
        ydbotE (- ydtop (* 400.0 s)))

  ;; Axis Ovals A1 & A2 + Vertical Centerlines
  (dl-axis-oval xexpL 573.5 11.2 7.8 "A1" (- yb 4.5) 565.7)
  (dl-axis-oval xexpR 573.5 11.2 7.8 "A2" (- yb 4.5) 565.7)
  (dl-ltype-line "SECTION_CENTER" "CENTER" xbrgL (- yb 4.5) xbrgL 546.0)
  (dl-ltype-line "SECTION_CENTER" "CENTER" xbrgR (- yb 4.5) xbrgR 546.0)
  (dl-ltype-line "SECTION_CENTER" "CENTER" xmid  (- yb 4.5) xmid  (+ ywc 2.0))

  ;; Girder Soffit, Vertical Ends & Top Precast Surface
  (dl-line "CONCRETE" xgL yb xgR yb)
  (dl-line "CONCRETE" xgL yb xgL ydbotE)
  (dl-line "CONCRETE" xgR yb xgR ydbotE)
  (dl-line "CONCRETE" (+ xbrgL ecg2) ygtop (- xbrgR ecg2) ygtop)

  ;; Top Flange Lip (-150 mm) & End-Block 14.5 mm Chamfer Line
  (dl-line "CONCRETE" (+ xbrgL ecg2) ytf2 (- xmid icg2) ytf2)
  (dl-line "CONCRETE" (+ xmid icg2)  ytf2 (- xbrgR ecg2) ytf2)
  (dl-line "CONCRETE" (+ xbrgL ecg2) yeh xebL yeh)
  (dl-line "CONCRETE" xebR yeh (- xbrgR ecg2) yeh)

  ;; Deck Slab & Wearing Coat with 400 mm Thickened End Overhangs outside End Cross Girders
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

  ;; Outer Dirt-Wall / Abutment Expansion Gap Reference Line (40 mm gap)
  (dl-line "CONCRETE_HIDDEN" (- xexpL (* 0.5 (dl-param 'EXP_GAP) s)) ydbotE (- xexpL (* 0.5 (dl-param 'EXP_GAP) s)) (+ ywc 9.5))
  (dl-line "CONCRETE_HIDDEN" (+ xexpR (* 0.5 (dl-param 'EXP_GAP) s)) ydbotE (+ xexpR (* 0.5 (dl-param 'EXP_GAP) s)) (+ ywc 9.5))

  ;; Expansion Joint 200x200 Recesses (crossed boxes)
  (dl-rect "BEARING_STOPPER" xdkL (- ywc rcw) (+ xdkL rcw) ywc)
  (dl-line "BEARING_STOPPER" xdkL (- ywc rcw) (+ xdkL rcw) ywc)
  (dl-line "BEARING_STOPPER" xdkL ywc (+ xdkL rcw) (- ywc rcw))

  (dl-rect "BEARING_STOPPER" (- xdkR rcw) (- ywc rcw) xdkR ywc)
  (dl-line "BEARING_STOPPER" (- xdkR rcw) (- ywc rcw) xdkR ywc)
  (dl-line "BEARING_STOPPER" (- xdkR rcw) ywc xdkR (- ywc rcw))

  ;; End Cross Girders (400 mm down to yb2) & Intermediate Cross Girder (300 mm down to yb1)
  (dl-poly "CONCRETE"
    (list (list (- xbrgL ecg2) ydbotE) (list (- xbrgL ecg2) yb2) (list (+ xbrgL ecg2) yb2) (list (+ xbrgL ecg2) ygtop))
    nil
  )
  (dl-poly "CONCRETE"
    (list (list (- xbrgR ecg2) ygtop) (list (- xbrgR ecg2) yb2) (list (+ xbrgR ecg2) yb2) (list (+ xbrgR ecg2) ydbotE))
    nil
  )
  (dl-rect "CONCRETE" (- xmid icg2) yb1 (+ xmid icg2) ygtop)

  ;; Exact S01 Physical 2000 mm Web/Bulb Tapers (yb1 = +250 mm, yb2 = +450 mm, zero stub below yb2)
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

  ;; Exact 9 Graduated Vertical Shading Lines (mirrored (1 - f) on Right End)
  (foreach fx '(0.249 0.387 0.513 0.625 0.725 0.812 0.888 0.937 0.976)
    (setq xcur  (+ xebL (* fx (- xtpL xebL)))
          ybcur (+ yb1  (* fx (- yb2 yb1)))
          ytcur (+ ytf2 (* fx (- ytf1 ytf2))))
    (dl-line "CONCRETE" xcur ybcur xcur ytcur)

    (setq xcur (+ xtpR (* (- 1.0 fx) (- xebR xtpR))))
    (dl-line "CONCRETE" xcur ybcur xcur ytcur)
  )

  ;; Left & Right End Callouts: ℄ OF EXP. JOINT, ℄ OF BRG., 40mm EXP. JOINT
  (dl-line  "TEXT_LABELS" xexpL 535.6 (+ xexpL 15.0) 535.6)
  (dl-arrow "TEXT_LABELS" (+ xexpL 15.0) 535.6 xexpL 535.6 3.2 1.10)
  (dl-cl-label "TEXT_LABELS" (+ xexpL 16.5) 535.6 2.65 " OF EXP. JOINT" 0)

  (dl-line  "TEXT_LABELS" xbrgL 528.8 (+ xbrgL 9.0) 528.8)
  (dl-arrow "TEXT_LABELS" (+ xbrgL 9.0) 528.8 xbrgL 528.8 3.2 1.10)
  (dl-cl-label "TEXT_LABELS" (+ xbrgL 10.5) 528.8 2.65 " OF BRG." 0)

  (dl-line  "TEXT_LABELS" (- xexpL 6.5) 518.0 (+ xexpL 24.0) 518.0)
  (dl-arrow "TEXT_LABELS" (- xexpL 6.5) 518.0 (- xexpL (* 0.5 (dl-param 'EXP_GAP) s)) 518.0 2.8 0.95)
  (dl-arrow "TEXT_LABELS" (+ xexpL 6.5) 518.0 xdkL 518.0 2.8 0.95)
  (dl-text  "TEXT_LABELS" (+ xexpL 12.5) 519.8 2.55 "40mm"       0.0 1 0 0.84)
  (dl-text  "TEXT_LABELS" (+ xexpL 12.5) 514.2 2.55 "EXP. JOINT" 0.0 1 0 0.84)

  (dl-line  "TEXT_LABELS" xexpR 535.6 (- xexpR 15.0) 535.6)
  (dl-arrow "TEXT_LABELS" (- xexpR 15.0) 535.6 xexpR 535.6 3.2 1.10)
  (dl-cl-label "TEXT_LABELS" (- xexpR 16.5) 535.6 2.65 " OF EXP. JOINT" 2)

  (dl-line  "TEXT_LABELS" xbrgR 528.8 (- xbrgR 9.0) 528.8)
  (dl-arrow "TEXT_LABELS" (- xbrgR 9.0) 528.8 xbrgR 528.8 3.2 1.10)
  (dl-cl-label "TEXT_LABELS" (- xbrgR 10.5) 528.8 2.65 " OF BRG." 2)

  (dl-line  "TEXT_LABELS" (- xexpR 24.0) 518.0 (+ xexpR 6.5) 518.0)
  (dl-arrow "TEXT_LABELS" (- xexpR 6.5) 518.0 xdkR 518.0 2.8 0.95)
  (dl-arrow "TEXT_LABELS" (+ xexpR 6.5) 518.0 (+ xexpR (* 0.5 (dl-param 'EXP_GAP) s)) 518.0 2.8 0.95)
  (dl-text  "TEXT_LABELS" (- xexpR 12.5) 519.8 2.55 "40mm"       0.0 1 0 0.84)
  (dl-text  "TEXT_LABELS" (- xexpR 12.5) 514.2 2.55 "EXP. JOINT" 0.0 1 0 0.84)

  ;; Midspan & Girder Callouts
  (dl-text "TEXT_LABELS" 268.0 487.8 2.75 "PRE CAST PSC"        0.0 0 0 0.85)
  (dl-text "TEXT_LABELS" 268.0 483.6 2.75 "LONGITUDINAL GIRDER" 0.0 0 0 0.85)
  (dl-leader-note xmid 468.8 xmid 456.5 (+ xmid 6.0) '("INTERMEDIATE CROSS GIRDER") 2.65)

  ;; Native Associative Dimensions (GFC_DIM_100)
  (dl-dim-h "GFC_DIM_100" xexpL xbrgL 538.0 538.0 541.8 "")
  (dl-dim-h "GFC_DIM_100" xbrgL xbrgR 538.0 538.0 541.8 "43500 C/C OF BRG.")
  (dl-dim-h "GFC_DIM_100" xbrgR xexpR 538.0 538.0 541.8 "")
  (dl-dim-h "GFC_DIM_100" xexpL xexpR 543.5 543.5 553.2 "45000 C/C OF EXP. GAP")

  (dl-dim-h "GFC_DIM_100" (- xbrgL ecg2) (+ xbrgL ecg2) 492.0 492.0 492.0 "")
  (dl-dim-h "GFC_DIM_100" (- xbrgR ecg2) (+ xbrgR ecg2) 496.5 496.5 496.5 "")
  (dl-dim-h "GFC_DIM_100" (- xmid icg2)  (+ xmid icg2)  486.0 486.0 486.0 "")

  ;; Title
  (dl-title-ul xmid 443.5 3.8 "SECTION 1-1" "(SCALE 1:100)")
)

;; ============================================================================
;; 2. PLAN (SCALE 1:100) - SUPERSTRUCTURE DECK, GIRDERS, SPOUTS & JACKS
;; ============================================================================
(defun s02-draw-plan ( / s xmid xexpL xexpR xbrgL xbrgR xdkL xdkR xgL xgR xebL xtpL xtpR xebR
                         yc hdk hcw yg1 yg2 yg3 yj1 yj2 htf hbf hweb ecg2 icg2 yg ygpair ys yj dxmm spx xcol)
  (setq s     (* 0.01 *DL_K*)
        xmid  409.06
        xexpL (- xmid (* 0.5 (dl-param 'SPAN_EXP_CC) s))
        xexpR (+ xmid (* 0.5 (dl-param 'SPAN_EXP_CC) s))
        xbrgL (+ xexpL (* (dl-param 'EXP_TO_BRG) s))
        xbrgR (- xexpR (* (dl-param 'EXP_TO_BRG) s))
        xdkL  (+ xexpL (* 0.5 (dl-param 'EXP_GAP) s))
        xdkR  (- xexpR (* 0.5 (dl-param 'EXP_GAP) s))
        xgL   (- xbrgL (* (dl-param 'END_TO_BRG) s))
        xgR   (+ xbrgR (* (dl-param 'END_TO_BRG) s))
        xebL  (+ xbrgL (* (dl-param 'END_BLK_FROM_BRG) s))
        xtpL  (+ xebL  (* (dl-param 'TAPER_LEN) s))
        xebR  (- xbrgR (* (dl-param 'END_BLK_FROM_BRG) s))
        xtpR  (- xebR  (* (dl-param 'TAPER_LEN) s))
        yc    306.59
        hdk   (* 0.5 (dl-param 'DECK_WIDTH) s)
        hcw   (* 0.5 (dl-param 'CARRIAGEWAY_W) s)
        yg1   (- yc (* (dl-param 'GIRDER_SPACING) s))
        yg2   yc
        yg3   (+ yc (* (dl-param 'GIRDER_SPACING) s))
        yj1   (- yc (* (dl-param 'JACK_OFFSET_Y) s))
        yj2   (+ yc (* (dl-param 'JACK_OFFSET_Y) s))
        htf   (* 0.5 (dl-param 'TOP_FLANGE_W) s)
        hbf   (* 0.5 (dl-param 'BOT_FLANGE_W) s)
        hweb  (* 0.5 (dl-param 'WEB_THK) s)
        ecg2  (* 0.5 (dl-param 'END_CG_THK) s)
        icg2  (* 0.5 (dl-param 'INT_CG_THK) s))

  ;; Axis Ovals A1 & A2 above Plan + Centerlines
  (dl-axis-oval xexpL 420.0 11.2 7.8 "A1" (- yc hdk 8.5) 412.2)
  (dl-axis-oval xexpR 420.0 11.2 7.8 "A2" (- yc hdk 8.5) 412.2)
  (dl-ltype-line "SECTION_CENTER" "CENTER" xbrgL (- yc hdk 7.0) xbrgL 384.0)
  (dl-ltype-line "SECTION_CENTER" "CENTER" xbrgR (- yc hdk 7.0) xbrgR 384.0)
  (dl-ltype-line "SECTION_CENTER" "CENTER" xmid  (- yc hdk 10.0) xmid (+ yc hdk 10.0))

  ;; Outer Deck Slab & Crash Barrier Edges (8400 Deck Width, 7500 Carriageway, 450 Crash Barriers + inner kerb top line)
  (dl-rect "CONCRETE" xdkL (- yc hdk) xdkR (+ yc hdk))
  (dl-line "CONCRETE" xdkL (+ (- yc hdk) 2.2) xdkR (+ (- yc hdk) 2.2))
  (dl-line "CONCRETE" xdkL (- (+ yc hdk) 2.2) xdkR (- (+ yc hdk) 2.2))
  (dl-line "CONCRETE" xdkL (- yc hcw) xdkR (- yc hcw))
  (dl-line "CONCRETE" xdkL (+ yc hcw) xdkR (+ yc hcw))

  ;; 3 Precast PSC Longitudinal Girders (Hidden Under Deck Slab) + Bearing Pedestals & Solid Cores
  (foreach yg (list yg1 yg2 yg3)
    (dl-ltype-line "SECTION_CENTER" "CENTER" (- xdkL 4.0) yg (+ xdkR 15.0) yg)
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" xgL (- yg htf) xgR (- yg htf))
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" xgL (+ yg htf) xgR (+ yg htf))
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" xgL (- yg htf) xgL (+ yg htf))
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" xgR (- yg htf) xgR (+ yg htf))

    ;; Web & bulb taper lines (900 -> 300 -> 900)
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" xgL  (- yg hbf) xebL (- yg hbf))
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" xgL  (+ yg hbf) xebL (+ yg hbf))
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" xebL (- yg hbf) xtpL (- yg hweb))
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" xebL (+ yg hbf) xtpL (+ yg hweb))
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" xtpL (- yg hweb) (- xmid icg2) (- yg hweb))
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" xtpL (+ yg hweb) (- xmid icg2) (+ yg hweb))
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (+ xmid icg2) (- yg hweb) xtpR (- yg hweb))
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (+ xmid icg2) (+ yg hweb) xtpR (+ yg hweb))
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" xtpR (- yg hweb) xebR (- yg hbf))
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" xtpR (+ yg hweb) xebR (+ yg hbf))
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" xebR (- yg hbf) xgR  (- yg hbf))
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" xebR (+ yg hbf) xgR  (+ yg hbf))

    ;; Double-Square Bearing Pedestals with Solid Grey Inner Bearing Core at A1 & A2
    (dl-rect      "CONCRETE" (- xbrgL 5.0) (- yg 5.0) (+ xbrgL 5.0) (+ yg 5.0))
    (dl-fill-rect "HATCH"    (- xbrgL 3.3) (- yg 3.3) (+ xbrgL 3.3) (+ yg 3.3))
    (dl-rect      "CONCRETE" (- xbrgR 5.0) (- yg 5.0) (+ xbrgR 5.0) (+ yg 5.0))
    (dl-fill-rect "HATCH"    (- xbrgR 3.3) (- yg 3.3) (+ xbrgR 3.3) (+ yg 3.3))
  )

  ;; Cast-in-Situ RCC End Cross Girders (400 mm) & Intermediate Cross Girder (300 mm) between Girders
  (foreach ygpair (list (list (+ yg1 htf) (- yg2 htf)) (list (+ yg2 htf) (- yg3 htf)))
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (- xbrgL ecg2) (car ygpair) (- xbrgL ecg2) (cadr ygpair))
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (+ xbrgL ecg2) (car ygpair) (+ xbrgL ecg2) (cadr ygpair))
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (- xbrgR ecg2) (car ygpair) (- xbrgR ecg2) (cadr ygpair))
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (+ xbrgR ecg2) (car ygpair) (+ xbrgR ecg2) (cadr ygpair))

    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (- xmid icg2) (car ygpair) (- xmid icg2) (cadr ygpair))
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (+ xmid icg2) (car ygpair) (+ xmid icg2) (cadr ygpair))
  )

  ;; Outer End Cap Verticals on Deck
  (dl-line "CONCRETE" (+ xdkL 24.5) (- yc hdk) (+ xdkL 24.5) (+ yc hdk))
  (dl-line "CONCRETE" (- xdkR 24.5) (- yc hdk) (- xdkR 24.5) (+ yc hdk))

  ;; Seismic Stopper / Shear Key Solid Blocks at Deck Ends + Jacking Locations (⊗) + ℄ OF JACK
  (dl-fill-rect "BEARING_STOPPER" (+ xdkL 6.0) (- yc hcw 6.6) (+ xdkL 13.5) (+ (- yc hcw) 1.5))
  (dl-fill-rect "BEARING_STOPPER" (+ xdkL 6.0) (- (+ yc hcw) 1.5) (+ xdkL 13.5) (+ yc hcw 6.6))
  (dl-fill-rect "BEARING_STOPPER" xdkL (- yj1 5.2) (+ xdkL 6.0) (+ yj1 5.2))
  (dl-fill-rect "BEARING_STOPPER" xdkL (- yj2 5.2) (+ xdkL 6.0) (+ yj2 5.2))

  (dl-fill-rect "BEARING_STOPPER" (- xdkR 13.5) (- yc hcw 6.6) (- xdkR 6.0) (+ (- yc hcw) 1.5))
  (dl-fill-rect "BEARING_STOPPER" (- xdkR 13.5) (- (+ yc hcw) 1.5) (- xdkR 6.0) (+ yc hcw 6.6))
  (dl-fill-rect "BEARING_STOPPER" (- xdkR 6.0) (- yj1 5.2) xdkR (+ yj1 5.2))
  (dl-fill-rect "BEARING_STOPPER" (- xdkR 6.0) (- yj2 5.2) xdkR (+ yj2 5.2))

  (foreach yj (list yj1 yj2)
    (s02-jack-mark xbrgL yj 2.85)
    (dl-line "TEXT_LABELS" (+ xbrgL 2.85) yj (+ xbrgL 13.5) yj)
    (dl-cl-label "TEXT_LABELS" (+ xbrgL 15.0) yj 2.55 " OF JACK" 0)

    (s02-jack-mark xbrgR yj 2.85)
    (dl-line "TEXT_LABELS" (- xbrgR 2.85) yj (- xbrgR 13.5) yj)
    (dl-cl-label "TEXT_LABELS" (- xbrgR 15.0) yj 2.55 " OF JACK" 2)
  )

  ;; Exact 16 Drainage Spouts at ±3500, ±8500, ±13500, ±18500 mm from Midspan (5000 mm TYP. spacing)
  (foreach dxmm '(-18500.0 -13500.0 -8500.0 -3500.0 3500.0 8500.0 13500.0 18500.0)
    (setq spx (+ xmid (* dxmm s)))
    (s02-drain-spout spx (- yc hcw)  1.0)
    (s02-drain-spout spx (+ yc hcw) -1.0)
  )
  ;; 5000 (TYP.) Spout Spacing Dimension
  (dl-dim-h "GFC_DIM_100" (- xmid (* 18500.0 s)) (- xmid (* 13500.0 s)) (+ (- yc hcw) 2.6) (+ (- yc hcw) 2.6) (+ (- yc hcw) 20.5) "")
  (dl-text "DIMENSIONS" (- xmid (* 16000.0 s)) (+ (- yc hcw) 16.8) 2.55 "(TYP.)" 0.0 1 0 0.84)

  ;; Callouts in Plan: CRASH BARRIER, INTERMEDIATE CROSS GIRDER, PRE CAST PSC LONGITUDINAL GIRDER
  (dl-leader-note 186.5 (+ yc hdk) 193.5 377.5 198.5 '("CRASH BARRIER") 2.65)
  (dl-leader-note 186.5 (- yc hdk) 193.5 233.5 198.5 '("CRASH BARRIER") 2.65)

  (dl-leader-note (+ xmid icg2) 326.5 (+ xmid 12.0) 326.5 (+ xmid 16.5)
    '("CAST IN SITU RCC" "INTERMEDIATE CROSS GIRDER") 2.55)

  ;; 3-Girder Collector Leader (x = 581.4 down to y = 221.2)
  (setq xcol 581.4)
  (dl-dot-on "TEXT_LABELS" xcol yg3 1.25)
  (dl-dot-on "TEXT_LABELS" xcol yg2 1.25)
  (dl-dot-on "TEXT_LABELS" xcol yg1 1.25)
  (dl-line "TEXT_LABELS" xcol yg3 xcol 221.2)
  (dl-line "TEXT_LABELS" xcol 221.2 (+ xcol 6.5) 221.2)
  (dl-text "TEXT_LABELS" (+ xcol 8.0) 221.2 2.65 "PRE CAST PSC"        0.0 0 2 0.84)
  (dl-text "TEXT_LABELS" (+ xcol 8.0) 217.2 2.65 "LONGITUDINAL GIRDER" 0.0 0 2 0.84)

  ;; ℄ OF EXP. JOINT & ℄ OF BRG. Callouts above Plan
  (dl-line  "TEXT_LABELS" xexpL 387.5 (+ xexpL 15.0) 387.5)
  (dl-arrow "TEXT_LABELS" (+ xexpL 15.0) 387.5 xexpL 387.5 3.2 1.10)
  (dl-cl-label "TEXT_LABELS" (+ xexpL 16.5) 387.5 2.60 " OF EXP. JOINT" 0)

  (dl-line  "TEXT_LABELS" xbrgL 379.3 (+ xbrgL 9.0) 379.3)
  (dl-arrow "TEXT_LABELS" (+ xbrgL 9.0) 379.3 xbrgL 379.3 3.2 1.10)
  (dl-cl-label "TEXT_LABELS" (+ xbrgL 10.5) 379.3 2.60 " OF BRG." 0)

  (dl-line  "TEXT_LABELS" xexpR 387.5 (- xexpR 15.0) 387.5)
  (dl-arrow "TEXT_LABELS" (- xexpR 15.0) 387.5 xexpR 387.5 3.2 1.10)
  (dl-cl-label "TEXT_LABELS" (- xexpR 16.5) 387.5 2.60 " OF EXP. JOINT" 2)

  (dl-line  "TEXT_LABELS" xbrgR 379.3 (- xbrgR 9.0) 379.3)
  (dl-arrow "TEXT_LABELS" (- xbrgR 9.0) 379.3 xbrgR 379.3 3.2 1.10)
  (dl-cl-label "TEXT_LABELS" (- xbrgR 10.5) 379.3 2.60 " OF BRG." 2)

  ;; Top Span Dimension (45000 EXP. JOINT TO EXP. JOINT)
  (dl-dim-h "GFC_DIM_100" xexpL xexpR 391.0 391.0 399.7 "")
  (dl-text "DIMENSIONS" xmid 396.2 2.60 "EXP. JOINT TO EXP. JOINT" 0.0 1 0 0.84)

  ;; Left Vertical Dimensions: 8400 DECK WIDTH, 7500 CARRIAGEWAY, 450 + 450
  (dl-dim-v "GFC_DIM_100" (- yc hdk) (- yc hcw) xdkL xdkL 63.3 "")
  (dl-dim-v "GFC_DIM_100" (+ yc hcw) (+ yc hdk) xdkL xdkL 63.3 "")
  (dl-dim-v "GFC_DIM_100" (- yc hcw) (+ yc hcw) xdkL xdkL 56.6 "")
  (dl-text  "DIMENSIONS"  60.2 yc 2.55 "CARRIAGEWAY" 90.0 1 0 0.84)

  (dl-dim-v "GFC_DIM_100" (- yc hdk) (+ yc hdk) xdkL xdkL 50.0 "")
  (dl-text  "DIMENSIONS"  53.6 yc 2.55 "DECK WIDTH" 90.0 1 0 0.84)

  ;; Right Vertical Dimensions: 3000 + 3000 + ℄ OF GIRDER/BEARING
  (dl-dim-v "GFC_DIM_100" yg1 yg2 (+ xgR 5.0) (+ xgR 5.0) 750.7 "")
  (dl-dim-v "GFC_DIM_100" yg2 yg3 (+ xgR 5.0) (+ xgR 5.0) 750.7 "")
  (foreach yg (list yg1 yg2 yg3)
    (dl-text "TEXT_LABELS" 757.5 (+ yg 2.8) 2.35 "C/L OF GIRDER/" 90.0 0 0 0.80)
    (dl-text "TEXT_LABELS" 761.5 (+ yg 2.8) 2.35 "BEARING"        90.0 0 0 0.80)
  )

  ;; Bold Section Cut Markers: 1-1, 2-2, 3-3, A-A
  (dl-sec-h-up 18.0 42.0 yc 24.5 "1" nil)
  (dl-sec-h-up 768.0 792.0 yc 784.5 "1" T)

  (dl-sec-v-top 382.7 372.5 390.8 "3")
  (dl-sec-v-bot 382.7 238.0 220.0 "3")

  (dl-sec-v-top 510.8 372.5 394.0 "2")
  (dl-sec-v-bot 510.8 238.0 220.0 "2")

  (dl-sec-h-up 640.0 662.0 (+ yc hdk 1.0) 646.0 "A" nil)
  (dl-sec-h-up 752.0 774.0 (+ yc hdk 1.0) 768.0 "A" T)

  ;; Title
  (dl-title-ul xmid 206.0 5.4 "PLAN" "(SCALE 1:100)")
)

;; ============================================================================
;; 3. SECTION A-A (EXPANSION JOINT RECESS & SLAB HAUNCH DETAIL)
;; ============================================================================
(defun s02-draw-section-aa ( / s xexp xedge xs1 xs0 xbrk ywct yslabt yslabb yendb rcx1 rcy1 ym)
  ;; Drawn at 1:30 enlarged by *DL_K* (GFC_DIM_30) matching exact A1 visual scale on consultant sheet
  (setq s      (/ *DL_K* 30.0)
        xexp   191.24
        xedge  (- xexp (* 0.5 (dl-param 'EXP_GAP) s))
        xs1    (- xedge (* (dl-param 'SLAB_END_THICK_L) s))
        xs0    (- xs1   (* (dl-param 'SLAB_HAUNCH_L) s))
        xbrk   81.02
        ywct   127.45
        yslabt (- ywct   (* (dl-param 'WEARING_COAT_THK) s))
        yslabb (- yslabt (* (dl-param 'DECK_SLAB_THK) s))
        yendb  104.51
        rcx1   (- xedge  (* (dl-param 'RECESS_W) s))
        rcy1   (- ywct   (* (dl-param 'RECESS_H) s))
        ym     (* 0.5 (+ yslabb ywct)))

  ;; Wearing Coat Solid Strip (from break line to 200x200 recess)
  (dl-fill-rect "BEARING_STOPPER" xbrk yslabt rcx1 ywct)
  (dl-rect      "CONCRETE"        xbrk yslabt rcx1 ywct)

  ;; RCC Cast-in-Situ Deck Slab Haunched End Outline
  (dl-poly "CONCRETE"
    (list
      (list xbrk  yslabt)
      (list rcx1  yslabt)
      (list rcx1  rcy1)
      (list xedge rcy1)
      (list xedge yendb)
      (list xs1   yendb)
      (list xs0   yslabb)
      (list xbrk  yslabb)
    )
    nil
  )

  ;; 200 x 200 Recess for Expansion Joint (crossed box)
  (dl-rect "BEARING_STOPPER" rcx1 rcy1 xedge ywct)
  (dl-line "BEARING_STOPPER" rcx1 rcy1 xedge ywct)
  (dl-line "BEARING_STOPPER" rcx1 ywct xedge rcy1)

  ;; Left Break Line with Crisp CAD Zig-Zag
  (dl-poly "CONCRETE_HIDDEN"
    (list
      (list xbrk (- yslabb 3.2))
      (list xbrk (- ym 1.8))
      (list (- xbrk 2.4) (- ym 0.8))
      (list (+ xbrk 2.4) (+ ym 0.8))
      (list xbrk (+ ym 1.8))
      (list xbrk (+ ywct 3.2))
    )
    nil
  )

  ;; C/L of Expansion Joint + Right Dirt-Wall Edge (40 mm Expansion Gap)
  (dl-ltype-line "SECTION_CENTER" "CENTER" xexp (- yendb 4.0) xexp (+ ywct 19.5))
  (dl-line "CONCRETE_HIDDEN" (+ xexp (* 0.5 (dl-param 'EXP_GAP) s)) (+ ywct 0.8) (+ xexp (* 0.5 (dl-param 'EXP_GAP) s)) (+ ywct 8.5))

  ;; 40mm EXP. GAP Callout + Pinched Arrows
  (dl-line  "DIMENSIONS" (- xedge 7.5) (+ ywct 5.9) (+ xexp 25.5) (+ ywct 5.9))
  (dl-arrow "DIMENSIONS" (- xedge 7.5) (+ ywct 5.9) xedge (+ ywct 5.9) 2.8 0.95)
  (dl-arrow "DIMENSIONS" (+ xexp 8.5)  (+ ywct 5.9) (+ xexp (* 0.5 (dl-param 'EXP_GAP) s)) (+ ywct 5.9) 2.8 0.95)
  (dl-text  "DIMENSIONS" (+ xexp 16.5) (+ ywct 7.6) 2.55 "40mm"     0.0 1 0 0.84)
  (dl-text  "DIMENSIONS" (+ xexp 16.5) (+ ywct 2.2) 2.55 "EXP. GAP" 0.0 1 0 0.84)

  ;; Bottom Dimensions (GFC_DIM_30: 400 + 530)
  (dl-dim-h "GFC_DIM_30" xs0 xs1   yslabb yendb 96.9 "")
  (dl-dim-h "GFC_DIM_30" xs1 xedge yendb  yendb 96.9 "")

  ;; Component Callouts
  (dl-cl-label "TEXT_LABELS" (- xexp 2.0) (+ ywct 22.0) 2.65 " OF EXP. JOINT" 0)

  (dl-leader-note 150.8 ywct 150.8 153.5 145.0
    '("65mm THICK" "WEARING COAT") 2.65)

  (dl-leader-note 115.6 (- yslabt 2.0) 115.6 140.2 110.0
    '("RCC CAST-IN-SITU" "DECK SLAB") 2.65)

  (dl-leader-note (- xedge 2.0) (- ywct 5.5) (+ xexp 5.5) 117.2 (+ xexp 10.5)
    '("RECESS FOR" "EXPANSION JOINT" "SIZE 200X200") 2.55)

  ;; Title
  (dl-title-ul 134.0 71.5 5.2 "SECTION A-A" "(SCALE 1:100)")
)

;; ============================================================================
;; 4. BOXED NOTES:- (1..3) AT BOTTOM RIGHT
;; ============================================================================
(defun s02-draw-notes ( / x1 y1 x2 y2 xn yn)
  (setq x1 602.0 y1 122.0 x2 754.0 y2 161.5)
  (dl-rect "NOTES" x1 y1 x2 y2)

  (setq xn (+ x1 5.0) yn (- y2 7.2))
  (dl-text "NOTES" xn yn 3.6 "NOTES:-" 0.0 0 0 0.88)
  (dl-line "NOTES" xn (- yn 1.1) (+ xn 26.0) (- yn 1.1))

  (dl-text "NOTES" xn        (- yn  7.8) 2.35 "1. ALL DIMENSIONS ARE IN MILLIMETERS UNLESS OTHERWISE" 0.0 0 0 0.82)
  (dl-text "NOTES" (+ xn 6.0) (- yn 12.0) 2.35 "MENTIONED."                                           0.0 0 0 0.82)
  (dl-text "NOTES" xn        (- yn 17.2) 2.35 "2. DIMENSIONS ARE NOT TO BE SCALED, ONLY WRITTEN"      0.0 0 0 0.82)
  (dl-text "NOTES" (+ xn 6.0) (- yn 21.4) 2.35 "DIMENSIONS SHALL BE FOLLOWED."                        0.0 0 0 0.82)
  (dl-text "NOTES" xn        (- yn 27.2) 2.35 "3."                                                    0.0 0 0 0.82)
  (s02-jack-mark (+ xn 7.8) (- yn 26.1) 1.55)
  (dl-text "NOTES" (+ xn 11.0) (- yn 27.2) 2.35 "SHOWN JACK LOCATION IN PLAN."                        0.0 0 0 0.82)
)

;; ============================================================================
;; 5. MASTER COMMANDS: SUPERDIM1 & DLSD
;; ============================================================================
(defun c:SUPERDIM1 ( / *error* old-cmd old-osm old-fil old-lay old-col old-lt old-lts)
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

  (dl-setup-layers-and-styles '(100 30))

  (s02-draw-section-1-1)
  (s02-draw-plan)
  (s02-draw-section-aa)
  (s02-draw-notes)

  (dl-draw-a1-border-and-titleblock
    "DIMENSION DETAIL OF SUPERSTRUCTURE"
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
  (princ "\n[Design Line] SUCCESS! S02 Superstructure Dimension Detail Sh-1 generated.")
  (princ)
)

(defun c:DLSD () (c:SUPERDIM1))

(princ "\n======================================================================")
(princ "\n DESIGN LINE AutoLISP: S02 Dimension Detail of Superstructure (Sh-1)")
(princ "\n Type  SUPERDIM1  (or  DLSD ) and press ENTER to generate drawing.")

;;; --- Zero-Click AutoCAD Vector PDF Plotter (Type PDFNOW or PDFCOLOR) ---
(vl-load-com)
(setq *DL_ACTIVE_SHEET* "S02_DIMENSION_DETAIL_OF_SUPERSTRUCTURE_SH1")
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
