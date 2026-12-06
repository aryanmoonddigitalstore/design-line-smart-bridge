;; ============================================================================
;; DESIGN LINE CONSULTANCY SERVICES
;; FILE    : S03_DIMENSION_DETAIL_OF_SUPERSTRUCTURE_SH2.lsp
;; DRAWING : DIMENSION DETAIL OF SUPERSTRUCTURE - SHEET 2 (SPAN 1x45.0m)
;; PROJECT : CONSTRUCTION OF 45 m SPAN PSC I-GIRDER DOUBLE LANE STANDALONE BRIDGE
;;           NEAR UPGRADATION OF ROAD OF KOTLI TO SHIKARI Km 6th RD 925-975
;; SHEET   : A1 LANDSCAPE (841 x 594 mm) - 1:50 COLOR-CODED GFC SHEET
;;           * Section 1-1 (Midspan Deck Cross-Section)              : 1:50
;;           * Section 2-2 (Support Cross-Section at End Cross Girder): 1:50
;;           * Detail "X" (Girder End Elevation & Bearing)           : 1:50
;;           * Detail "E" (Horizontal Section E-E at End Block/Taper): 1:50
;; USAGE   : Load in AutoCAD via APPLOAD -> Type Command: SUPERDIM2 (or DLSD)
;; ============================================================================

;; ----------------------------------------------------------------------------
;; 0. PARAMETRIC MASTER DIMENSIONS IN MILLIMETERS (*DL_PARAMS*) & A1 PLOT FACTOR
;; ----------------------------------------------------------------------------
(setq *DL_K* 1.47847)

(setq *DL_PARAMS*
  '(
    (DECK_WIDTH          . 8400.0)
    (CARRIAGEWAY_W       . 7500.0)
    (CRASH_BARRIER_W     . 450.0)
    (CRASH_BARRIER_H     . 1000.0)
    (GIRDER_SPACING      . 3000.0)
    (JACK_OFFSET_Y       . 1500.0)
    (DETAIL_E_JACK_OFF   . 900.0)
    (CAMBER_SLOPE_PCT    . 2.5)
    (GIRDER_H            . 2800.0)
    (OVERALL_END_H       . 3020.0)
    (DECK_SLAB_THK       . 230.0)
    (END_DECK_SLAB_THK   . 220.0)
    (WEARING_COAT_THK    . 65.0)
    (TOP_FLANGE_W        . 1000.0)
    (BOT_FLANGE_W        . 900.0)
    (WEB_THK             . 300.0)
    (BOT_BULB_EDGE_H     . 250.0)
    (BOT_BULB_TAPER_H    . 200.0)
    (TOP_FLANGE_EDGE_D   . 150.0)
    (TOP_FLANGE_HAUNCH_D . 100.0)
    (EXP_GAP             . 40.0)
    (EXP_TO_BRG          . 750.0)
    (END_TO_BRG          . 500.0)
    (END_BLK_FROM_BRG    . 1800.0)
    (TAPER_LEN           . 2000.0)
    (END_CG_THK          . 400.0)
    (RECESS_W            . 200.0)
    (RECESS_H            . 200.0)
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

;; Herringbone / Cross-Diagonal Precast Cheek Strip Hatch for Detail "E"
(defun s03-hatch-herring-rect (lay x1 y1 x2 y2 step / xs xm)
  (setq xs x1)
  (while (< xs (- x2 0.2))
    (setq xm (min x2 (+ xs step)))
    (dl-line lay xs y1 xm y2)
    (dl-line lay xs y2 xm y1)
    (setq xs (+ xs step))
  )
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

(defun s03-jack-mark (cx cy r / d)
  (dl-circle "BEARING_STOPPER" cx cy r)
  (setq d (* 0.7071 r))
  (dl-line "BEARING_STOPPER" (- cx d) (- cy d) (+ cx d) (+ cy d))
  (dl-line "BEARING_STOPPER" (- cx d) (+ cy d) (+ cx d) (- cy d))
)

;; Sharp CAD Zig-Zag Break Lines (Vertical & Horizontal)
(defun s03-break-v (x y1 y2 / ym)
  (setq ym (* 0.5 (+ y1 y2)))
  (dl-poly "CONCRETE_HIDDEN"
    (list
      (list x y1)
      (list x (- ym 2.4))
      (list (- x 4.2) (- ym 1.0))
      (list (+ x 4.2) (+ ym 1.0))
      (list x (+ ym 2.4))
      (list x y2)
    )
    nil
  )
)

(defun s03-break-h (x1 x2 y / xm)
  (setq xm (* 0.5 (+ x1 x2)))
  (dl-poly "CONCRETE_HIDDEN"
    (list
      (list x1 y)
      (list (- xm 2.2) y)
      (list (- xm 0.9) (+ y 3.8))
      (list (+ xm 0.9) (- y 3.8))
      (list (+ xm 2.2) y)
      (list x2 y)
    )
    nil
  )
)

;; Spherical Bearing + RCC Pedestal helper at 1:50 (*DL_K*)
(defun s03-draw-bearing-pedestal (cx ygbot / s)
  (setq s (* 0.02 *DL_K*))
  ;; Top bearing plate (480x40 mm)
  (dl-fill-rect "BEARING_STOPPER" (- cx (* 240.0 s)) (- ygbot (* 40.0 s)) (+ cx (* 240.0 s)) ygbot)
  ;; Spherical pot core (320x95 mm)
  (dl-fill-rect "BEARING_STOPPER" (- cx (* 160.0 s)) (- ygbot (* 135.0 s)) (+ cx (* 160.0 s)) (- ygbot (* 40.0 s)))
  ;; Bottom bearing plate (520x45 mm)
  (dl-fill-rect "BEARING_STOPPER" (- cx (* 260.0 s)) (- ygbot (* 180.0 s)) (+ cx (* 260.0 s)) (- ygbot (* 135.0 s)))
  ;; RCC Pedestal (900x260 mm)
  (dl-rect "CONCRETE" (- cx (* 450.0 s)) (- ygbot (* 440.0 s)) (+ cx (* 450.0 s)) (- ygbot (* 180.0 s)))
)

;; Single Precast PSC Girder Cross-Section at 1:50 (*DL_K*)
(defun s03-draw-girder-xs (cx yb mode / s ytop htf hbf hweb yb1 yb2 ytf2 ytf1)
  (setq s    (* 0.02 *DL_K*)
        ytop (+ yb (* (dl-param 'GIRDER_H) s))
        htf  (* 0.5 (dl-param 'TOP_FLANGE_W) s)
        hbf  (* 0.5 (dl-param 'BOT_FLANGE_W) s)
        hweb (* 0.5 (dl-param 'WEB_THK) s)
        yb1  (+ yb (* (dl-param 'BOT_BULB_EDGE_H) s))
        yb2  (+ yb1 (* (dl-param 'BOT_BULB_TAPER_H) s))
        ytf2 (- ytop (* (dl-param 'TOP_FLANGE_EDGE_D) s))
        ytf1 (- ytf2 (* (dl-param 'TOP_FLANGE_HAUNCH_D) s)))

  ;; Thin 25 mm soffit bedding pad under 1000 mm top flange
  (dl-fill-rect "HATCH" (- cx htf) ytop (+ cx htf) (+ ytop (* 24.0 s)))
  (dl-rect      "CONCRETE" (- cx htf) ytop (+ cx htf) (+ ytop (* 24.0 s)))

  (if (= mode "MID")
    (progn
      ;; Solid dark shaded precast cross-girder nib pockets on both sides of web (matching Consultant Section 1-1)
      (dl-solid3 "BEARING_STOPPER" (- cx hbf) yb1 (- cx hweb) yb2 (- cx hweb) ytf1)
      (dl-solid3 "BEARING_STOPPER" (- cx hbf) yb1 (- cx hweb) ytf1 (- cx htf) ytf2)
      (dl-solid3 "BEARING_STOPPER" (+ cx hweb) yb2 (+ cx hbf) yb1 (+ cx htf) ytf2)
      (dl-solid3 "BEARING_STOPPER" (+ cx hweb) yb2 (+ cx htf) ytf2 (+ cx hweb) ytf1)

      ;; Main I-Girder Concrete Outline
      (dl-poly "CONCRETE"
        (list
          (list (- cx hbf)  yb)
          (list (+ cx hbf)  yb)
          (list (+ cx hbf)  yb1)
          (list (+ cx hweb) yb2)
          (list (+ cx hweb) ytf1)
          (list (+ cx htf)  ytf2)
          (list (+ cx htf)  ytop)
          (list (- cx htf)  ytop)
          (list (- cx htf)  ytf2)
          (list (- cx hweb) ytf1)
          (list (- cx hweb) yb2)
          (list (- cx hbf)  yb1)
        )
        T
      )
      (dl-line "CONCRETE" (- cx hbf) yb1 (- cx htf) ytf2)
      (dl-line "CONCRETE" (+ cx hbf) yb1 (+ cx htf) ytf2)
    )
    (progn
      ;; Support Section (900 mm End Block + 1000 mm Top Flange + Bearing & Pedestal)
      (dl-poly "CONCRETE"
        (list
          (list (- cx hbf) yb)
          (list (+ cx hbf) yb)
          (list (+ cx hbf) ytf2)
          (list (+ cx htf) ytf2)
          (list (+ cx htf) ytop)
          (list (- cx htf) ytop)
          (list (- cx htf) ytf2)
          (list (- cx hbf) ytf2)
        )
        T
      )
      (s03-draw-bearing-pedestal cx yb)
    )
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
;; 1 & 2. DECK CROSS-SECTION GENERATOR (SCALE 1:50): SECTION 1-1 & SECTION 2-2
;; ============================================================================
(defun s03-draw-deck-cross-section (xcl ybo mode sec-title / s hdk hcw cbw gsp joff
                                    xg1 xg2 xg3 xdkL xdkR xcwL xcwR ybc ygto ygtc yhaunchO yhaunchC
                                    ydtc ydte ydtk ywcc ywce ycbtop htf hbf ycgbo ycgbc ycgmid ygmid xg)
  (setq s        (* 0.02 *DL_K*)
        hdk      (* 0.5 (dl-param 'DECK_WIDTH) s)
        hcw      (* 0.5 (dl-param 'CARRIAGEWAY_W) s)
        cbw      (* (dl-param 'CRASH_BARRIER_W) s)
        gsp      (* (dl-param 'GIRDER_SPACING) s)
        joff     (* (dl-param 'JACK_OFFSET_Y) s)
        xg1      (- xcl gsp)
        xg2      xcl
        xg3      (+ xcl gsp)
        xdkL     (- xcl hdk)
        xdkR     (+ xcl hdk)
        xcwL     (- xcl hcw)
        xcwR     (+ xcl hcw)
        ybc      (+ ybo (* 0.025 gsp))
        ygto     (+ ybo (* (dl-param 'GIRDER_H) s))
        ygtc     (+ ybc (* (dl-param 'GIRDER_H) s))
        yhaunchO (+ ygto (* 24.0 s))
        yhaunchC (+ ygtc (* 24.0 s))
        ydtc     (+ yhaunchC (* (dl-param 'DECK_SLAB_THK) s))
        ydte     (- ydtc (* 0.025 hcw))
        ydtk     (- ydtc (* 0.025 hdk))
        ywcc     (+ ydtc (* (dl-param 'WEARING_COAT_THK) s))
        ywce     (+ ydte (* (dl-param 'WEARING_COAT_THK) s))
        ycbtop   (+ ydtk (* (dl-param 'CRASH_BARRIER_H) s))
        htf      (* 0.5 (dl-param 'TOP_FLANGE_W) s)
        hbf      (* 0.5 (dl-param 'BOT_FLANGE_W) s)
        ycgbo    (+ ybo (* (dl-param 'BOT_BULB_EDGE_H) s))
        ycgbc    (+ ybc (* (dl-param 'BOT_BULB_EDGE_H) s)))

  ;; 3 Precast PSC Longitudinal Girders
  (s03-draw-girder-xs xg1 ybo mode)
  (s03-draw-girder-xs xg2 ybc mode)
  (s03-draw-girder-xs xg3 ybo mode)

  ;; Cast-in-Situ RCC Cross Girder (Intermediate or End) Bottom Soffit aligned at +250 mm (ybulb1)
  (dl-line "CONCRETE" (+ xg1 hbf) ycgbo (- xg2 hbf) ycgbc)
  (dl-line "CONCRETE" (+ xg2 hbf) ycgbc (- xg3 hbf) ycgbo)

  ;; Cast-in-Situ RCC Deck Slab (230 mm thick, 2.5% bilateral camber, sloped cantilever drip-course nose)
  (dl-poly "CONCRETE"
    (list
      (list xdkL ydtk)
      (list xcwL ydte)
      (list xcl  ydtc)
      (list xcwR ydte)
      (list xdkR ydtk)
      (list xdkR (- ydtk (* 280.0 s)))
      (list (- xdkR (* 100.0 s)) (- ydtk (* 228.0 s)))
      (list (+ xg3 htf) yhaunchO)
      (list (- xg3 htf) yhaunchO)
      (list (+ xg2 htf) yhaunchC)
      (list (- xg2 htf) yhaunchC)
      (list (+ xg1 htf) yhaunchO)
      (list (- xg1 htf) yhaunchO)
      (list (+ xdkL (* 100.0 s)) (- ydtk (* 228.0 s)))
      (list xdkL (- ydtk (* 280.0 s)))
    )
    T
  )

  ;; 65 mm Thick RCC Wearing Coat over 7500 mm Carriageway
  (dl-poly "CONCRETE"
    (list
      (list xcwL ydte)
      (list xcl  ydtc)
      (list xcwR ydte)
      (list xcwR ywce)
      (list xcl  ywcc)
      (list xcwL ywce)
    )
    T
  )

  ;; Exact IRC New-Jersey RCC Crash Barriers (450 mm base, 1000 mm height, 50 mm outer batter, 3-slope inner face)
  (dl-poly "CONCRETE"
    (list
      (list xdkL ydtk)
      (list xcwL ydte)
      (list xcwL (+ ydte (* 150.0 s)))
      (list (- xcwL (* 182.0 s)) (+ ydtk (* 492.0 s)))
      (list (+ xdkL (* 225.0 s)) ycbtop)
      (list (+ xdkL (* 50.0 s))  ycbtop)
      (list xdkL ydtk)
    )
    nil
  )
  (dl-poly "CONCRETE"
    (list
      (list xdkR ydtk)
      (list xcwR ydte)
      (list xcwR (+ ydte (* 150.0 s)))
      (list (+ xcwR (* 182.0 s)) (+ ydtk (* 492.0 s)))
      (list (- xdkR (* 225.0 s)) ycbtop)
      (list (- xdkR (* 50.0 s))  ycbtop)
      (list xdkR ydtk)
    )
    nil
  )

  ;; Recessed Grated Drainage Spout Chambers + Inclined 100 mm GI Spout Pipes (Left & Right)
  (dl-rect "BEARING_STOPPER" (+ xcwL 0.9) (- ywce (* 125.0 s)) (+ xcwL (* 230.0 s)) ywce)
  (dl-line "BEARING_STOPPER" (+ xcwL 2.2) ywce (+ xcwL 2.2) (- ywce (* 45.0 s)))
  (dl-line "BEARING_STOPPER" (+ xcwL 3.8) ywce (+ xcwL 3.8) (- ywce (* 45.0 s)))
  (dl-line "BEARING_STOPPER" (+ xcwL 5.4) ywce (+ xcwL 5.4) (- ywce (* 45.0 s)))
  (dl-poly "BEARING_STOPPER"
    (list
      (list (+ xcwL (* 80.0 s))  (- ywce (* 125.0 s)))
      (list (- xcwL (* 100.0 s)) (- ydtk (* 470.0 s)))
      (list (- xcwL (* 45.0 s))  (- ydtk (* 495.0 s)))
      (list (+ xcwL (* 140.0 s)) (- ywce (* 125.0 s)))
    )
    T
  )

  (dl-rect "BEARING_STOPPER" (- xcwR (* 230.0 s)) (- ywce (* 125.0 s)) (- xcwR 0.9) ywce)
  (dl-line "BEARING_STOPPER" (- xcwR 2.2) ywce (- xcwR 2.2) (- ywce (* 45.0 s)))
  (dl-line "BEARING_STOPPER" (- xcwR 3.8) ywce (- xcwR 3.8) (- ywce (* 45.0 s)))
  (dl-line "BEARING_STOPPER" (- xcwR 5.4) ywce (- xcwR 5.4) (- ywce (* 45.0 s)))
  (dl-poly "BEARING_STOPPER"
    (list
      (list (- xcwR (* 80.0 s))  (- ywce (* 125.0 s)))
      (list (+ xcwR (* 100.0 s)) (- ydtk (* 470.0 s)))
      (list (+ xcwR (* 45.0 s))  (- ydtk (* 495.0 s)))
      (list (- xcwR (* 140.0 s)) (- ywce (* 125.0 s)))
    )
    T
  )

  ;; Centerlines of Structure & 3 Girders
  (dl-ltype-line "SECTION_CENTER" "CENTER" xg1 (- ybo 18.5) xg1 (+ ygto 4.0))
  (dl-ltype-line "SECTION_CENTER" "CENTER" xg2 (- ybo 18.5) xg2 (+ ywcc 16.5))
  (dl-ltype-line "SECTION_CENTER" "CENTER" xg3 (- ybo 18.5) xg3 (+ ygto 4.0))

  (dl-cl-label "TEXT_LABELS" (- xcl 1.2) (+ ywcc 18.2) 2.65 " OF STRUCTURE" 0)
  (foreach xg (list xg1 xg2 xg3)
    (dl-cl-label "TEXT_LABELS" (- xg 1.2) (- ybo 21.0) 2.45 " OF"          0)
    (dl-text     "TEXT_LABELS" (+ xg 1.2) (- ybo 25.0) 2.45 "LONGITUDINAL" 0.0 0 2 0.82)
    (dl-text     "TEXT_LABELS" (+ xg 1.2) (- ybo 28.8) 2.45 "GIRDER"       0.0 0 2 0.82)
  )

  ;; SLOPE 2.5% Camber Arrows
  (dl-line  "TEXT_LABELS" (- xcl 34.0) (+ ywcc 6.2) (- xcl 84.0) (+ ywcc 4.9))
  (dl-arrow "TEXT_LABELS" (- xcl 34.0) (+ ywcc 6.2) (- xcl 84.0) (+ ywcc 4.9) 3.2 1.10)
  (dl-text  "TEXT_LABELS" (- xcl 59.0) (+ ywcc 7.5) 2.55 "SLOPE 2.5%" 0.0 1 0 0.84)

  (dl-line  "TEXT_LABELS" (+ xcl 34.0) (+ ywcc 6.2) (+ xcl 84.0) (+ ywcc 4.9))
  (dl-arrow "TEXT_LABELS" (+ xcl 34.0) (+ ywcc 6.2) (+ xcl 84.0) (+ ywcc 4.9) 3.2 1.10)
  (dl-text  "TEXT_LABELS" (+ xcl 59.0) (+ ywcc 7.5) 2.55 "SLOPE 2.5%" 0.0 1 0 0.84)

  ;; Top & Side Component Callouts
  (dl-leader-note (- xcl 28.5) ywcc (- xcl 28.5) (+ ywcc 31.5) (- xcl 22.5)
    '("65mm THICK RCC" "WEARING COAT") 2.55)

  (dl-leader-note (- xcl 90.5) (- ydtc 2.2) (- xcl 90.5) (+ ywcc 22.0) (- xcl 84.5)
    '("230mm THICK" "CAST-IN-SITU" "RCC DECK SLAB") 2.55)

  (dl-leader-note (- xdkR 3.2) (- ycbtop 2.0) (+ xdkR 9.0) (+ ycbtop 11.5) (+ xdkR 15.5)
    '("RCC CRASH BARRIER (TYP.)") 2.55)

  (dl-leader-note xdkL (- ydtk (* 250.0 s)) (- xdkL 21.0) (+ ydtk 8.0) (- xdkL 27.5)
    '("DRIP COURSE (TYP.)") 2.55)

  (dl-leader-note (- xcwL (* 90.0 s)) (- ydtk (* 475.0 s)) (- xdkL 21.0) (- ydtk (* 475.0 s)) (- xdkL 27.5)
    '("DRAINAGE SPOUT (TYP.)") 2.55)

  ;; 2-Dot Collector for Cross Girder (Intermediate vs End)
  (setq ycgmid (+ ybo 46.5))
  (dl-dot-on "TEXT_LABELS" (- xcl 42.0) ycgmid 1.35)
  (dl-dot-on "TEXT_LABELS" (+ xcl 42.0) ycgmid 1.35)
  (dl-line   "TEXT_LABELS" (- xcl 42.0) ycgmid (+ xdkR 15.5) ycgmid)
  (if (= mode "MID")
    (progn
      (dl-text "TEXT_LABELS" (+ xdkR 17.5) (+ ycgmid 2.0) 2.50 "CAST-IN-SITU RCC"   0.0 0 2 0.84)
      (dl-text "TEXT_LABELS" (+ xdkR 17.5) (- ycgmid 1.8) 2.50 "INTERMEDIATE CROSS" 0.0 0 2 0.84)
      (dl-text "TEXT_LABELS" (+ xdkR 17.5) (- ycgmid 5.6) 2.50 "GIRDER"             0.0 0 2 0.84)
    )
    (progn
      (dl-text "TEXT_LABELS" (+ xdkR 17.5) (+ ycgmid 2.0) 2.50 "CAST-IN-SITU RCC"   0.0 0 2 0.84)
      (dl-text "TEXT_LABELS" (+ xdkR 17.5) (- ycgmid 1.8) 2.50 "END CROSS"          0.0 0 2 0.84)
      (dl-text "TEXT_LABELS" (+ xdkR 17.5) (- ycgmid 5.6) 2.50 "GIRDER"             0.0 0 2 0.84)
    )
  )

  ;; 3-Dot Collector for Precast PSC Longitudinal Girder
  (setq ygmid (+ ybo 19.5))
  (dl-dot-on "TEXT_LABELS" xg1 ygmid 1.35)
  (dl-dot-on "TEXT_LABELS" xg2 ygmid 1.35)
  (dl-dot-on "TEXT_LABELS" xg3 ygmid 1.35)
  (dl-line   "TEXT_LABELS" xg1 ygmid (+ xdkR 15.5) ygmid)
  (dl-text   "TEXT_LABELS" (+ xdkR 17.5) (+ ygmid 2.0) 2.50 "PRE CAST PSC"        0.0 0 2 0.84)
  (dl-text   "TEXT_LABELS" (+ xdkR 17.5) (- ygmid 1.8) 2.50 "LONGITUDINAL GIRDER" 0.0 0 2 0.84)
  (dl-text   "TEXT_LABELS" (+ xdkR 17.5) (- ygmid 5.6) 2.50 "(TYP.)"              0.0 0 2 0.84)

  ;; Support-specific Bold ℄ OF JACK Arrows & 1500 (TYP.) Dimension in SECTION 2-2
  (if (= mode "SUP")
    (progn
      (dl-line  "SECTION_CENTER" (- xcl joff) (- ybo 14.5) (- xcl joff) (+ ycgbo 0.5))
      (dl-arrow "SECTION_CENTER" (- xcl joff) (- ybo 14.5) (- xcl joff) (+ ycgbo 0.5) 6.5 2.3)
      (dl-cl-label "TEXT_LABELS" (- (- xcl joff) 1.2) (- ybo 16.5) 2.45 " OF JACK" 0)

      (dl-line  "SECTION_CENTER" (+ xcl joff) (- ybo 16.0) (+ xcl joff) (+ ycgbo 0.5))
      (dl-arrow "SECTION_CENTER" (+ xcl joff) (- ybo 16.0) (+ xcl joff) (+ ycgbo 0.5) 6.5 2.3)
      (dl-cl-label "TEXT_LABELS" (- (+ xcl joff) 1.5) (- ybo 9.5) 2.45 " OF JACK" 0)

      (dl-dim-h "GFC_DIM_50" (+ xcl joff) xg3 (- ybo 14.8) (- ybo 14.8) (- ybo 14.8) "")
      (dl-text  "DIMENSIONS" (* 0.5 (+ (+ xcl joff) xg3)) (- ybo 18.5) 2.45 "(TYP.)" 0.0 1 0 0.84)
    )
  )

  ;; Native Associative Dimensions (GFC_DIM_50)
  (dl-dim-h "GFC_DIM_50" xdkL xcwL ycbtop (+ ydte 6.0) (+ ycbtop 33.5) "")
  (dl-dim-h "GFC_DIM_50" xcwL xcwR (+ ydte 6.0) (+ ydte 6.0) (+ ycbtop 33.5) "")
  (dl-text  "DIMENSIONS" xcl (+ ycbtop 29.8) 2.60 "CARRIAGEWAY" 0.0 1 0 0.84)
  (dl-dim-h "GFC_DIM_50" xcwR xdkR (+ ydte 6.0) ycbtop (+ ycbtop 33.5) "")

  (dl-dim-h "GFC_DIM_50" xdkL xdkR ycbtop ycbtop (+ ycbtop 50.5) "")
  (dl-text  "DIMENSIONS" xcl (+ ycbtop 46.8) 2.60 "DECK WIDTH" 0.0 1 0 0.84)

  (dl-dim-h "GFC_DIM_50" xg1 xg2 (+ ybo 31.0) (+ ybo 31.0) (+ ybo 31.0) "")
  (dl-text  "DIMENSIONS" (* 0.5 (+ xg1 xg2)) (+ ybo 27.2) 2.50 "(TYP.)" 0.0 1 0 0.84)

  (dl-dim-v "GFC_DIM_50" ybo ygto (- xg3 hbf) (- xg3 htf) (- xg3 19.8) "")

  ;; Section Title & Scale
  (dl-title-ul xcl (- ybo 44.5) 5.2 sec-title "(SCALE 1:50)")
)

;; ============================================================================
;; 3. DETAIL "X" (SCALE 1:50) - GIRDER END LONGITUDINAL ELEVATION
;; ============================================================================
(defun s03-draw-detail-x ( / s xexp xdk xbrg xg0 xeb xtp xbrk ecg2 yb yb1 yb2 ygtop ytf2 yeh ytf1 ydtop ywc ydbotE
                             rcw rch fx xcur ybcur ytcur)
  (setq s      (* 0.02 *DL_K*)
        xexp   615.47
        xdk    (+ xexp (* 0.5 (dl-param 'EXP_GAP) s))
        xbrg   (+ xexp (* (dl-param 'EXP_TO_BRG) s))
        xg0    (- xbrg (* (dl-param 'END_TO_BRG) s))
        xeb    (+ xbrg (* (dl-param 'END_BLK_FROM_BRG) s))
        xtp    (+ xeb  (* (dl-param 'TAPER_LEN) s))
        xbrk   780.86
        ecg2   (* 0.5 (dl-param 'END_CG_THK) s)
        yb     410.75
        yb1    (+ yb (* (dl-param 'BOT_BULB_EDGE_H) s))
        yb2    (+ yb1 (* (dl-param 'BOT_BULB_TAPER_H) s))
        ygtop  (+ yb (* (dl-param 'GIRDER_H) s))
        ytf2   (- ygtop (* (dl-param 'TOP_FLANGE_EDGE_D) s))
        yeh    (- ytf2 0.85)
        ytf1   (- ytf2  (* (dl-param 'TOP_FLANGE_HAUNCH_D) s))
        ydtop  (+ ygtop (* (dl-param 'END_DECK_SLAB_THK) s))
        ywc    (+ ydtop (* (dl-param 'WEARING_COAT_THK) s))
        ydbotE (- ydtop (* 390.0 s))
        rcw    (* (dl-param 'RECESS_W) s)
        rch    (* (dl-param 'RECESS_H) s))

  ;; Girder + Deck Slab + Wearing Coat Outline up to Right Break Line
  (dl-poly "CONCRETE"
    (list
      (list xbrk yb)
      (list xg0  yb)
      (list xg0  ydbotE)
      (list xdk  ydbotE)
      (list xdk  (- ywc rch))
      (list (+ xdk rcw) (- ywc rch))
      (list (+ xdk rcw) ywc)
      (list xbrk ywc)
    )
    nil
  )
  (dl-line "CONCRETE" (+ xdk rcw) ydtop xbrk ydtop)
  (dl-line "CONCRETE" (+ xbrg ecg2) ygtop xbrk ygtop)
  (dl-line "CONCRETE" (+ xbrg ecg2) ytf2  xbrk ytf2)
  (dl-line "CONCRETE" (+ xbrg ecg2) yeh   xeb  yeh)

  ;; 200x200 Expansion Joint Recess
  (dl-rect "BEARING_STOPPER" xdk (- ywc rch) (+ xdk rcw) ywc)
  (dl-line "BEARING_STOPPER" xdk (- ywc rch) (+ xdk rcw) ywc)
  (dl-line "BEARING_STOPPER" xdk ywc (+ xdk rcw) (- ywc rch))

  ;; Left Abutment Dirt-Wall Reference Edge (40 mm Expansion Joint)
  (dl-line "CONCRETE_HIDDEN" (- xexp (* 0.5 (dl-param 'EXP_GAP) s)) ydbotE (- xexp (* 0.5 (dl-param 'EXP_GAP) s)) (+ ywc 9.0))

  ;; 400 mm Cast-in-Situ RCC End Cross Girder Pocket (down to yb2)
  (dl-poly "CONCRETE"
    (list
      (list (- xbrg ecg2) ydbotE)
      (list (- xbrg ecg2) yb2)
      (list (+ xbrg ecg2) yb2)
      (list (+ xbrg ecg2) ygtop)
    )
    nil
  )

  ;; Exact S01 Physical 2000 mm Web/Bulb Taper (starts at yb1 = +250 mm, zero stub below yb2 = +450 mm)
  (dl-line "CONCRETE" xeb yb1  xeb ytf2)
  (dl-line "CONCRETE" xtp yb2  xtp ytf1)
  (dl-line "CONCRETE" xeb yb1  xtp yb2)
  (dl-line "CONCRETE" xeb ytf2 xtp ytf1)
  (dl-line "CONCRETE" xtp ytf1 xbrk ytf1)
  (dl-line "CONCRETE" xtp yb2  xbrk yb2)
  (dl-line "CONCRETE" xeb yb1  xbrk yb1)

  ;; Exact 9 Graduated Vertical Shading Lines on CONCRETE
  (foreach fx '(0.249 0.387 0.513 0.625 0.725 0.812 0.888 0.937 0.976)
    (setq xcur  (+ xeb  (* fx (- xtp xeb)))
          ybcur (+ yb1  (* fx (- yb2 yb1)))
          ytcur (+ ytf2 (* fx (- ytf1 ytf2))))
    (dl-line "CONCRETE" xcur ybcur xcur ytcur)
  )

  (s03-break-v xbrk (- yb 5.0) (+ ywc 6.0))

  ;; Spherical Bearing + RCC Pedestal at xbrg
  (s03-draw-bearing-pedestal xbrg yb)

  ;; Centerlines of Expansion Joint & Bearing
  (dl-ltype-line "SECTION_CENTER" "CENTER" xexp (- ydbotE 6.0) xexp 534.5)
  (dl-ltype-line "SECTION_CENTER" "CENTER" xbrg (- yb 16.5)    xbrg 526.0)

  ;; Bold Horizontal Section Cut E - E (8.8 x 8.8 mm downward triangles)
  (dl-line   "SECTION_CENTER" 590.0 426.0 614.0 426.0)
  (dl-solid3 "SECTION_CENTER" 596.0 417.2 591.6 426.0 600.4 426.0)
  (dl-text   "SECTION_CENTER" 602.0 421.6 5.0 "E" 0.0 0 2 0.88)

  (dl-line   "SECTION_CENTER" 798.0 426.0 822.0 426.0)
  (dl-solid3 "SECTION_CENTER" 816.0 417.2 811.6 426.0 820.4 426.0)
  (dl-text   "SECTION_CENTER" 809.5 421.6 5.0 "E" 0.0 2 2 0.88)

  ;; Native Associative Dimensions (GFC_DIM_50)
  ;; Top: 750 + 1800 + 2000; Mid-height internal: 500 + 400; Right overall: 3020
  (dl-dim-h "GFC_DIM_50" xexp xbrg (+ ywc 4.5) (+ ywc 4.5) 513.8 "")
  (dl-dim-h "GFC_DIM_50" xbrg xeb  (+ ywc 4.5) ygtop       513.8 "")
  (dl-dim-h "GFC_DIM_50" xeb  xtp  ygtop       ygtop       513.8 "")

  (dl-dim-h "GFC_DIM_50" xg0 xbrg 441.5 441.5 441.5 "")
  (dl-dim-h "GFC_DIM_50" (- xbrg ecg2) (+ xbrg ecg2) 431.5 431.5 431.5 "")
  (dl-dim-v "GFC_DIM_50" yb ydtop xbrk xbrk 792.9 "")

  ;; 40mm EXP. JOINT Callout
  (dl-line  "DIMENSIONS" 572.0 (+ ywc 6.2) (+ xexp 8.5) (+ ywc 6.2))
  (dl-arrow "DIMENSIONS" 607.5 (+ ywc 6.2) (- xexp (* 0.5 (dl-param 'EXP_GAP) s)) (+ ywc 6.2) 2.8 0.95)
  (dl-arrow "DIMENSIONS" (+ xexp 8.5) (+ ywc 6.2) xdk (+ ywc 6.2) 2.8 0.95)
  (dl-text  "DIMENSIONS" 589.5 (+ ywc 8.0) 2.55 "40mm EXP." 0.0 1 0 0.84)
  (dl-text  "DIMENSIONS" 589.5 (+ ywc 2.2) 2.55 "JOINT"     0.0 1 0 0.84)

  ;; Component Callouts
  (dl-line  "TEXT_LABELS" xexp 530.5 (+ xexp 9.5) 530.5)
  (dl-arrow "TEXT_LABELS" (+ xexp 9.5) 530.5 xexp 530.5 3.2 1.10)
  (dl-cl-label "TEXT_LABELS" (+ xexp 11.0) 530.5 2.55 " OF EXP. JOINT" 0)

  (dl-line  "TEXT_LABELS" xbrg 522.5 (+ xbrg 9.5) 522.5)
  (dl-arrow "TEXT_LABELS" (+ xbrg 9.5) 522.5 xbrg 522.5 3.2 1.10)
  (dl-cl-label "TEXT_LABELS" (+ xbrg 11.0) 522.5 2.55 " OF BRG." 0)

  (dl-leader-note 683.0 ywc 683.0 544.2 689.0
    '("65mm THICK RCC" "WEARING COAT") 2.55)

  (dl-leader-note 759.6 (- ydtop 1.2) 759.6 533.4 765.0
    '("220mm THICK" "CAST-IN-SITU" "RCC DECK SLAB") 2.55)

  (dl-leader-note xdk (- ywc 2.5) 602.0 492.5 596.0
    '("RECESS FOR" "EXPANSION JOINT" "SIZE 200X200") 2.50)

  (dl-leader-note (- xbrg ecg2) 461.5 602.0 461.5 596.0
    '("CAST-IN-SITU RCC" "END CROSS" "GIRDER") 2.50)

  (dl-leader-note (- xbrg 4.5) (- yb 2.5) 602.0 (- yb 2.5) 596.0
    '("SPHERICAL" "BEARING") 2.50)

  (dl-leader-note 671.4 (+ yb 4.2) 671.4 (- yb 5.0) 678.0
    '("PRE CAST PSC" "LONGITUDINAL GIRDER" "(TYP.)") 2.50)

  ;; Title
  (dl-title-ul 688.0 378.5 3.9 "DETAIL \"X\"" "(SCALE 1:50)")
)

;; ============================================================================
;; 4. DETAIL "E" (SCALE 1:50) - HORIZONTAL SECTION AT END CROSS GIRDER & TAPER
;; ============================================================================
(defun s03-draw-detail-e ( / s xg0 xbrg xeb xtp xbrk ecg2 yce hbf hweb joff ytopcg ybotcg chk)
  (setq s      (* 0.02 *DL_K*)
        xg0    581.81
        xbrg   (+ xg0  (* (dl-param 'END_TO_BRG) s))
        xeb    (+ xbrg (* (dl-param 'END_BLK_FROM_BRG) s))
        xtp    (+ xeb  (* (dl-param 'TAPER_LEN) s))
        xbrk   730.36
        ecg2   (* 0.5 (dl-param 'END_CG_THK) s)
        yce    313.37
        hbf    (* 0.5 (dl-param 'BOT_FLANGE_W) s)
        hweb   (* 0.5 (dl-param 'WEB_THK) s)
        joff   (* (dl-param 'DETAIL_E_JACK_OFF) s)
        ytopcg 352.25
        ybotcg 274.50
        chk    (* 75.0 s))

  ;; Solid Dark Shaded Lower Bulb Shelves outside 300 mm Web (matching Consultant Detail "E")
  (dl-solid3    "BEARING_STOPPER" xeb (+ yce hbf) xtp (+ yce hbf) xtp (+ yce hweb))
  (dl-fill-rect "BEARING_STOPPER" xtp (+ yce hweb) xbrk (+ yce hbf))
  (dl-solid3    "BEARING_STOPPER" xeb (- yce hbf) xtp (- yce hweb) xtp (- yce hbf))
  (dl-fill-rect "BEARING_STOPPER" xtp (- yce hbf) xbrk (- yce hweb))

  ;; Precast PSC Girder Horizontal Section Outline
  (dl-poly "CONCRETE"
    (list
      (list xbrk (+ yce hbf))
      (list xg0  (+ yce hbf))
      (list xg0  (- yce hbf))
      (list xbrk (- yce hbf))
    )
    nil
  )
  (dl-poly "CONCRETE" (list (list xeb (+ yce hbf)) (list xtp (+ yce hweb)) (list xbrk (+ yce hweb))) nil)
  (dl-poly "CONCRETE" (list (list xeb (- yce hbf)) (list xtp (- yce hweb)) (list xbrk (- yce hweb))) nil)
  (s03-break-v xbrk (- yce hbf 3.2) (+ yce hbf 3.2))

  ;; 400 mm Thick Cast-in-Situ RCC End Cross Girder (Top & Bottom Arms + Precast Cheek Herringbone Hatch)
  (dl-line "CONCRETE" (- xbrg ecg2) (+ yce hbf) (- xbrg ecg2) ytopcg)
  (dl-line "CONCRETE" (+ xbrg ecg2) (+ yce hbf) (+ xbrg ecg2) ytopcg)
  (s03-break-h (- xbrg ecg2 3.2) (+ xbrg ecg2 3.2) ytopcg)
  (s03-hatch-herring-rect "HATCH" (- xbrg ecg2) (+ yce hbf) (+ xbrg ecg2) (+ yce hbf chk) 2.2)
  (dl-line "CONCRETE" (- xbrg ecg2) (+ yce hbf chk) (+ xbrg ecg2) (+ yce hbf chk))

  (dl-line "CONCRETE" (- xbrg ecg2) (- yce hbf) (- xbrg ecg2) ybotcg)
  (dl-line "CONCRETE" (+ xbrg ecg2) (- yce hbf) (+ xbrg ecg2) ybotcg)
  (s03-break-h (- xbrg ecg2 3.2) (+ xbrg ecg2 3.2) ybotcg)
  (s03-hatch-herring-rect "HATCH" (- xbrg ecg2) (- yce hbf chk) (+ xbrg ecg2) (- yce hbf) 2.2)
  (dl-line "CONCRETE" (- xbrg ecg2) (- yce hbf chk) (+ xbrg ecg2) (- yce hbf chk))

  ;; Jack Locations (⊗) at ±900 mm
  (s03-jack-mark xbrg (+ yce joff) 2.8)
  (s03-jack-mark xbrg (- yce joff) 2.8)

  ;; Centerlines
  (dl-ltype-line "SECTION_CENTER" "CENTER" 546.0 yce (+ xbrk 5.0) yce)
  (dl-ltype-line "SECTION_CENTER" "CENTER" xbrg (- ybotcg 14.0) xbrg (+ ytopcg 5.0))
  (dl-ltype-line "SECTION_CENTER" "CENTER" 564.5 (+ yce joff) (+ xbrg 7.5) (+ yce joff))
  (dl-ltype-line "SECTION_CENTER" "CENTER" 564.5 (- yce joff) (+ xbrg 7.5) (- yce joff))

  ;; Native Associative Dimensions (GFC_DIM_50)
  (dl-dim-h "GFC_DIM_50" (- xbrg ecg2) (+ xbrg ecg2) ytopcg ytopcg (+ ytopcg 7.5) "")
  (dl-dim-v "GFC_DIM_50" (- yce joff) yce xbrg xg0 574.5 "")
  (dl-dim-v "GFC_DIM_50" yce (+ yce joff) xg0 xbrg 574.5 "")

  (dl-dim-v "GFC_DIM_50" (- yce hweb) (+ yce hweb) xbrk xbrk 741.0 "")
  (dl-dim-v "GFC_DIM_50" (- yce hbf)  (+ yce hbf)  xbrk xbrk 751.0 "")

  (dl-dim-h "GFC_DIM_50" xbrg xeb ybotcg (- yce hbf) 268.0 "")
  (dl-dim-h "GFC_DIM_50" xeb  xtp (- yce hbf) (- yce hbf) 268.0 "")

  ;; Callouts
  (dl-text "TEXT_LABELS" 549.5 (- yce 1.0)         2.45 "C/L OF GIRDER/BEARING" 90.0 0 0 0.82)
  (dl-text "TEXT_LABELS" 563.0 (+ yce joff -1.0)   2.45 "C/L OF JACK"           90.0 0 0 0.82)

  (dl-cl-label "TEXT_LABELS" (- xbrg 1.2) (- ybotcg 17.5) 2.50 " OF BEARING/JACK/END" 0)
  (dl-text     "TEXT_LABELS" (+ xbrg 1.5) (- ybotcg 21.5) 2.50 "CROSS GIRDER"         0.0 0 2 0.84)

  (dl-leader-note (+ xbrg ecg2) 347.5 612.0 347.5 617.0
    '("400 THICK CAST-IN-SITU" "RCC END CROSS GIRDER") 2.50)

  (dl-leader-note 619.2 (+ yce hbf) 619.2 336.5 624.5
    '("PRE CAST PSC" "LONGITUDINAL GIRDER") 2.50)

  ;; Title
  (dl-title-ul 652.0 241.5 3.9 "DETAIL \"E\"" "(SCALE 1:50)")
)

;; ============================================================================
;; 5. NOTES:- (1..9) AT BOTTOM RIGHT
;; ============================================================================
(defun s03-draw-notes ( / xn yn notes-list cur-y y-n7)
  (setq xn 592.0 yn 228.5)
  (dl-text "NOTES" xn yn 5.2 "NOTES:-" 0.0 0 0 0.88)
  (dl-line "NOTES" xn (- yn 1.5) (+ xn 38.5) (- yn 1.5))

  (setq notes-list
    (list
      '(0.0 "1. ALL DIMENSIONS ARE IN MILLIMETERS UNLESS OTHERWISE")
      '(6.4 "MENTIONED.")
      '(0.0 "2. DIMENSIONS ARE NOT TO BE SCALED, ONLY WRITTEN")
      '(6.4 "DIMENSIONS SHALL BE FOLLOWED.")
      '(0.0 "3. GRADE OF CONCRETE SHALL BE AS BELOW:-")
      '(6.4 "a) CAST-IN-SITU (SUPERSTRUCTURE) .................. M40")
      '(6.4 "b) PRE-CAST (SUPERSTRUCTURE) ...................... M50")
      '(0.0 "4. CLEAR COVER TO OUTERMOST STEEL SHALL BE AS BELOW:-")
      '(6.4 "a) CAST-IN-SITU (SUPERSTRUCTURE) .................. 45mm")
      '(6.4 "b) PRE-CAST (SUPERSTRUCTURE) ...................... 40mm")
      '(0.0 "5. REINFORCING STEEL SHALL BE HYSD (TMT) BARS (GRADE")
      '(6.4 "DESIGNATION Fe 500D) CONFORMING TO TABLE 18.1 OF")
      '(6.4 "IRC: 112-2020.")
      '(0.0 "6. 19 T 13 TYPE HT CABLES SHALL BE USED FOR PRESTRESSING.")
      '(0.0 "7. THE LOCATION OF JACK IS SHOWN AS")
      '(6.4 "ELEVATION.")
      '(0.0 "8. LIFTING STRAP HAS BEEN USED FOR LIFTING OF GIRDER.")
      '(0.0 "9. SHUTTERING TYPE -")
      '(6.4 "MS PLATE AND ITS WEIGHT 100KG/M2 HAS BEEN CONSIDERED")
      '(6.4 "IN DESIGN. THIS VALUE SHALL NOT BE EXCEEDED DURING")
      '(6.4 "CONSTRUCTION.")
    )
  )
  (setq cur-y (- yn 8.8)
        y-n7  (- cur-y (* 14.0 5.65)))
  (foreach item notes-list
    (dl-text "NOTES" (+ xn (car item)) cur-y 3.15 (cadr item) 0.0 0 0 0.80)
    (setq cur-y (- cur-y 5.65))
  )
  ;; Vector (⊗) symbol + continuation of Note 7
  (s03-jack-mark (+ xn 69.5) (+ y-n7 1.4) 1.75)
  (dl-text "NOTES" (+ xn 73.2) y-n7 3.15 "IN PLAN AND IN" 0.0 0 0 0.80)
)

;; ============================================================================
;; 6. MASTER COMMANDS: SUPERDIM2 & DLSD
;; ============================================================================
(defun c:SUPERDIM2 ( / *error* old-cmd old-osm old-fil old-lay old-col old-lt old-lts)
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

  (dl-setup-layers-and-styles '(50))

  (s03-draw-deck-cross-section 250.46 376.42 "MID" "SECTION 1-1")
  (s03-draw-deck-cross-section 250.46 125.93 "SUP" "SECTION 2-2")
  (s03-draw-detail-x)
  (s03-draw-detail-e)
  (s03-draw-notes)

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
  (princ "\n[Design Line] SUCCESS! S03 Superstructure Dimension Detail Sh-2 generated.")
  (princ)
)

(defun c:DLSD () (c:SUPERDIM2))

(princ "\n======================================================================")
(princ "\n DESIGN LINE AutoLISP: S03 Dimension Detail of Superstructure (Sh-2)")
(princ "\n Type  SUPERDIM2  (or  DLSD ) and press ENTER to generate drawing.")

;;; --- Zero-Click AutoCAD Vector PDF Plotter (Type PDFNOW or PDFCOLOR) ---
(vl-load-com)
(setq *DL_ACTIVE_SHEET* "S03_DIMENSION_DETAIL_OF_SUPERSTRUCTURE_SH2")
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
