;; ============================================================================
;; DESIGN LINE CONSULTANCY SERVICES — STANDALONE PARAMETRIC AUTOLISP GFC MODULE
;; FILE    : 01_Superstructure\S09_RF_DETAILS_OF_INTERMEDIATE_CROSS_GIRDER.lsp
;; DRAWING : REINFORCEMENT DETAILS OF INTERMEDIATE CROSS GIRDER (45m PSC GIRDER)
;; SHEET   : A1 LANDSCAPE (841 x 594 mm) - MULTI-SCALE COLOR-CODED GFC SHEET
;;           * Elevation Showing Reinf. in Intermediate Cross Girder : 1:40
;;           * Section D-D                                           : 1:25
;;           * Detail "3" & Detail "4" (Girder Dowel Anchorage)      : 1:25
;; COMMANDS: INTXGIRDER  and  DLSD
;; ============================================================================

;; ----------------------------------------------------------------------------
;; 0. PARAMETRIC STRUCTURAL GEOMETRY & COMPLETE 13-MARK BAR REGISTER
;; ----------------------------------------------------------------------------
(setq *DL_PARAMS*
  '(("MODULE_ID"             . "S09_RF_DETAILS_OF_INTERMEDIATE_CROSS_GIRDER")
    ("BRIDGE_SPAN_TOTAL"     . 45000)
    ("DECK_TOTAL_WIDTH"      . 8400)
    ("GIRDER_COUNT"          . 3)
    ("GIRDER_SPACING_CC"     . 3000)
    ("MID_GIRDER_WEB_THK"    . 300)
    ("INT_XGIRDER_THK"       . 300)
    ("DECK_SLAB_THK"         . 230)
    ("DOWEL_LAP_LONG"        . 2000)
    ("DOWEL_LAP_BOT_OUTER"   . 1700)
    ("DOWEL_LAP_SHORT"       . 1000)
    ("SPACER_BAR_DIA"        . 32)
    ("SPACER_BAR_PITCH"      . 1000)
    ("CONCRETE_GRADE"        . "M40")
    ("STEEL_GRADE"           . "HYSD TMT Fe 500D (IRC:112-2011 Table 18.1)")))

(setq *DL_BARS*
  '(("i1"  ("dia" . 25) ("nos" . "3 NOS") ("spacing" . "3 NOS") ("shape" . "100 |_______| 100")
           ("location" . "Top outer layer across full Intermediate Cross Girder length (Elevation & Section D-D)")
           ("role" . "Primary top transverse hogging-moment reinforcement"))
    ("i1a" ("dia" . 25) ("nos" . "3 NOS") ("spacing" . "3 NOS") ("shape" . "100 |_______| 100")
           ("location" . "Top second layer below 32-dia spacer bar across Intermediate Cross Girder (Elevation & Section D-D)")
           ("role" . "Secondary top transverse hogging-moment reinforcement"))
    ("i2"  ("dia" . 32) ("nos" . "3 NOS") ("spacing" . "3 NOS") ("shape" . "|------- (L-hook + 1700 projection)")
           ("location" . "Bottom lower layer anchored in outer longitudinal I-girder bulb (Elevation, Section D-D, Detail 3)")
           ("role" . "Primary outer-girder bottom sagging-moment & load-distribution dowel bar"))
    ("i2a" ("dia" . 20) ("nos" . "3 NOS") ("spacing" . "3 NOS") ("shape" . "|------- (L-hook + 1700 projection)")
           ("location" . "Bottom second layer anchored in outer longitudinal I-girder bulb (Elevation, Section D-D, Detail 3)")
           ("role" . "Secondary outer-girder bottom tensile dowel bar"))
    ("i2b" ("dia" . 20) ("nos" . "3 NOS") ("spacing" . "3 NOS") ("shape" . "Straight through-bar (2000+2000)")
           ("location" . "Bottom lower layer passing through central I-girder bulb (Elevation, Section D-D, Detail 4)")
           ("role" . "Central-girder continuous bottom lower-layer tensile dowel bar"))
    ("i2c" ("dia" . 20) ("nos" . "3 NOS") ("spacing" . "3 NOS") ("shape" . "Straight through-bar (2000+2000)")
           ("location" . "Bottom second layer passing through central I-girder bulb (Elevation, Section D-D, Detail 4)")
           ("role" . "Central-girder continuous bottom second-layer tensile dowel bar"))
    ("i3"  ("dia" . 16) ("nos" . "250 C/C") ("spacing" . "250 C/C (ALTERNATE WITH i3a)") ("shape" . "200 U-hairpin (2000 leg)")
           ("location" . "Both vertical faces anchored around outer I-girder web (Elevation, Section D-D, Detail 3)")
           ("role" . "Long-leg (2000 mm) horizontal side-face U-dowel bar at outer girders"))
    ("i3a" ("dia" . 16) ("nos" . "250 C/C") ("spacing" . "250 C/C (ALTERNATE WITH i3)") ("shape" . "200 U-hairpin (1000 leg)")
           ("location" . "Both vertical faces alternating with i3 at outer I-girder web (Elevation, Section D-D, Detail 3)")
           ("role" . "Short-leg (1000 mm) staggered horizontal side-face U-dowel bar at outer girders"))
    ("i3b" ("dia" . 16) ("nos" . "250 C/C") ("spacing" . "250 C/C (ALTERNATE WITH i3c)") ("shape" . "Straight dowel (2000+2000)")
           ("location" . "Both vertical faces passing through central I-girder web (Elevation, Section D-D, Detail 4)")
           ("role" . "Long (2000 mm each side) staggered horizontal through-dowel at central girder"))
    ("i3c" ("dia" . 16) ("nos" . "250 C/C") ("spacing" . "250 C/C (ALTERNATE WITH i3b)") ("shape" . "Straight dowel (1000+1000)")
           ("location" . "Both vertical faces passing through central I-girder web (Elevation, Detail 4)")
           ("role" . "Short (1000 mm each side) staggered horizontal through-dowel at central girder"))
    ("i4"  ("dia" . 12) ("legs" . 2) ("nos" . "2L @ 125 C/C") ("spacing" . "125 C/C") ("shape" . "Closed 2L vertical stirrup")
           ("location" . "Clear Intermediate Cross Girder bays between precast I-girder flanges (Elevation & Section D-D)")
           ("role" . "Primary 2-legged vertical transverse-shear & torsion stirrup"))
    ("i4a" ("dia" . 12) ("legs" . 2) ("nos" . "2 NOS. 2L 12-DIA STIRRUP") ("spacing" . "2 NOS. 2L 12-DIA STIRRUP") ("shape" . "Closed 2L stirrup")
           ("location" . "Infill recess pockets on both sides of outer & central precast I-girder webs (Elevation, Details 3 & 4)")
           ("role" . "Girder-recess infill confinement stirrup"))
    ("i5"  ("dia" . 10) ("nos" . "300 C/C STAGGERED") ("spacing" . "300 C/C HORIZONTALLY STAGGERED") ("shape" . "180-deg cross-tie link")
           ("location" . "Through Intermediate Cross Girder web tying alternate horizontal bars i3..i3c (Section D-D)")
           ("role" . "Horizontal cross-tie anti-buckling & web-splitting confinement link"))))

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
  (setvar "DIMTXT"   2.50)
  (setvar "DIMASZ"   2.20)
  (setvar "DIMEXE"   1.15)
  (setvar "DIMEXO"   0.60)
  (setvar "DIMGAP"   0.55)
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

;; ============================================================================
;; 2. PURE BYLAYER CAD ENTITY & ANNOTATION HELPERS
;; ============================================================================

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

(defun dl-title-ul2 (cx y h t1 t2 scale-txt / hw1 hw2)
  (dl-text "VIEW_TITLES" cx y h t1 0.0 1 0 0.88)
  (setq hw1 (* 0.42 h (strlen t1)))
  (dl-line "VIEW_TITLES" (- cx hw1) (- y (* 0.25 h)) (+ cx hw1) (- y (* 0.25 h)))
  (if (and t2 (> (strlen t2) 0))
    (progn
      (dl-text "VIEW_TITLES" cx (- y (* 1.65 h)) h t2 0.0 1 0 0.88)
      (setq hw2 (* 0.42 h (strlen t2)))
      (dl-line "VIEW_TITLES" (- cx hw2) (- y (* 1.90 h)) (+ cx hw2) (- y (* 1.90 h)))
      (if (and scale-txt (> (strlen scale-txt) 0))
        (dl-text "VIEW_TITLES" cx (- y (* 2.60 h)) (* 0.60 h) scale-txt 0.0 1 0 0.85)
      )
    )
    (if (and scale-txt (> (strlen scale-txt) 0))
      (dl-text "VIEW_TITLES" cx (- y (* 0.96 h)) (* 0.60 h) scale-txt 0.0 1 0 0.85)
    )
  )
)

(defun dl-arrow (lay xfrom yfrom xtip ytip alen awid / dx dy L ux uy px py bx by)
  (setq dx (- xtip xfrom)
        dy (- ytip yfrom)
        L  (sqrt (+ (* dx dx) (* dy dy))))
  (if (> L 0.001)
    (progn
      (setq ux (/ dx L)
            uy (/ dy L)
            px (- uy)
            py ux
            bx (- xtip (* alen ux))
            by (- ytip (* alen uy)))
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
  (dl-text "BAR_LABELS" cx cy (* r 0.72) lbl 0.0 1 2 0.82)
)

(defun dl-bm-rot (cx cy r lbl rot-deg)
  (dl-circle "BAR_LABELS" cx cy r)
  (dl-text "BAR_LABELS" cx cy (* r 0.72) lbl rot-deg 1 2 0.82)
)

(defun dl-chamfer-box (lay x1 y1 x2 y2 ch)
  (dl-poly lay
    (list
      (list (+ x1 ch) y1) (list (- x2 ch) y1)
      (list x2 (+ y1 ch)) (list x2 (- y2 ch))
      (list (- x2 ch) y2) (list (+ x1 ch) y2)
      (list x1 (- y2 ch)) (list x1 (+ y1 ch))
    )
    T
  )
)

(defun dl-hatch-pocket-45 (lay xbot-out xtop-out xweb ybot ytop step / cy xl xr dx)
  ;; Clipped +/-45-deg cross-hatching inside tapered I-girder side infill pocket
  (setq cy (+ ybot (* 0.5 step)))
  (while (< (+ cy step) ytop)
    (setq xl (+ xbot-out (* (- xtop-out xbot-out) (/ (- cy ybot) (- ytop ybot))))
          xr xweb)
    (if (> xl xr)
      (setq dx xl xl xr xr dx)
    )
    (setq dx (- xr xl))
    (if (> dx 0.6)
      (progn
        (dl-line lay xl cy xr (min ytop (+ cy dx)))
        (dl-line lay xr cy xl (min ytop (+ cy dx)))
      )
    )
    (setq cy (+ cy step))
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

(defun dl-hatch-strip-x (lay x1 y1 x2 y2 step / cy)
  (setq cy y1)
  (while (< (+ cy step) y2)
    (dl-line lay x1 cy x2 (+ cy step))
    (dl-line lay x2 cy x1 (+ cy step))
    (setq cy (+ cy step))
  )
)

(defun dl-break-v (x y1 y2 / ym)
  (setq ym (* 0.5 (+ y1 y2)))
  (dl-poly "CONCRETE_HIDDEN"
    (list
      (list x y1)
      (list x (- ym 1.4))
      (list (+ x 1.5) (- ym 0.7))
      (list (- x 1.5) (+ ym 0.7))
      (list x (+ ym 1.4))
      (list x y2)
    )
    nil
  )
)


;; ============================================================================
;; 3. VIEW 1: ELEVATION SHOWING REINF. IN INTERMEDIATE CROSS GIRDER (1:40)
;; ============================================================================
(defun dl-draw-precast-igirder-elev (xg ytop ybot / xf1 xf2 xb1 xb2 xw1 xw2 yf2 ytf ybh yb2)
  ;; Scale 1:40: Top Flange = 1000mm (25.0mm), Bot Bulb = 900mm (22.5mm), Mid Web = 300mm (7.5mm)
  (setq xf1 (- xg 12.50) xf2 (+ xg 12.50)
        xb1 (- xg 11.25) xb2 (+ xg 11.25)
        xw1 (- xg 3.77)  xw2 (+ xg 3.77)
        yf2 (- ytop 3.75)
        ytf (- ytop 6.25)
        ybh (+ ybot 11.25)
        yb2 (+ ybot 6.27))

  ;; Precast I-Girder Contour on CONCRETE (Green ACI 3)
  (dl-poly "CONCRETE"
    (list
      (list xf1 ytop) (list xf2 ytop)
      (list xf2 yf2)  (list xw2 ytf)
      (list xw2 ybh)  (list xb2 yb2)
      (list xb2 ybot) (list xb1 ybot)
      (list xb1 yb2)  (list xw1 ybh)
      (list xw1 ytf)  (list xf1 yf2)
    )
    T
  )
  ;; Cross-hatched cast-in-situ infill pockets + embedded i4a inclined stirrup pairs
  (dl-line "CONCRETE" xf1 yf2 xb1 yb2)
  (dl-line "CONCRETE" xf2 yf2 xb2 yb2)
  (dl-hatch-pocket-45 "HATCH" (+ xb1 0.5) (+ xf1 0.5) (- xw1 0.4) (+ yb2 1.2) (- ytf 0.8) 3.4)
  (dl-hatch-pocket-45 "HATCH" (- xb2 0.5) (- xf2 0.5) (+ xw2 0.4) (+ yb2 1.2) (- ytf 0.8) 3.4)

  ;; Inclined i4a pocket stirrup legs visible in Elevation
  (dl-line "REBAR_STIRRUP" (- xg 10.4) (+ ytop 2.8) (- xg 7.8) (+ yb2 4.5))
  (dl-line "REBAR_STIRRUP" (- xg  7.9) (+ ytop 2.8) (- xg 5.3) (+ yb2 4.5))
  (dl-line "REBAR_STIRRUP" (+ xg  7.9) (+ ytop 2.8) (+ xg 5.3) (+ yb2 4.5))
  (dl-line "REBAR_STIRRUP" (+ xg 10.4) (+ ytop 2.8) (+ xg 7.8) (+ yb2 4.5))
)

(defun dl-draw-elevation ( / xl xm xr)
  ;; Scale 1:40 -> 8400 mm = 210.00 mm (99.38 .. 309.38, C/L = 204.38)
  ;; 3 Girders @ 3000 mm = 75.00 mm -> 129.38, 204.38, 279.38
  (setq xl 99.38 xm 204.38 xr 309.38)

  ;; Cambered Deck Slab + Left/Right Crash Barriers
  (dl-poly "CONCRETE" (list (list xl 523.62) (list xm 526.25) (list xr 523.62)) nil)
  (dl-poly "CONCRETE" (list (list xl 519.40) (list xm 522.03) (list xr 519.40)) nil)
  (dl-line "CONCRETE" xl 513.63 116.88 514.05)
  (dl-line "CONCRETE" 291.88 514.05 xr 513.63)
  (dl-line "CONCRETE" xl 513.63 xl 523.62)
  (dl-line "CONCRETE" xr 513.63 xr 523.62)

  (dl-poly "CONCRETE"
    '((99.38 523.62) (100.63 548.05) (104.99 548.05) (106.09 535.94) (110.62 525.53) (110.62 523.90))
    nil
  )
  (dl-poly "CONCRETE"
    '((309.38 523.62) (308.13 548.05) (303.77 548.05) (302.67 535.94) (298.15 525.53) (298.15 523.90))
    nil
  )

  ;; 3 Precast I-Girders + Inclined Cross-Girder Soffit Between Bulbs
  (dl-draw-precast-igirder-elev 129.38 518.33 448.31)
  (dl-draw-precast-igirder-elev 204.38 520.19 450.17)
  (dl-draw-precast-igirder-elev 279.38 518.33 448.31)

  (dl-line "CONCRETE" 140.63 454.58 193.13 456.44)
  (dl-line "CONCRETE" 215.63 456.44 268.13 454.58)

  ;; Top Main Bars i1 (25-dia 3 Nos) & i1a (25-dia 3 Nos)
  (dl-poly "REBAR_MAIN" '((101.22 516.2) (101.22 522.44) (204.38 525.02) (307.54 522.44) (307.54 516.2)) nil)
  (dl-poly "REBAR_MAIN" '((102.49 516.2) (102.49 521.21) (204.38 523.75) (306.27 521.21) (306.27 516.2)) nil)

  ;; Horizontal Side-Face / Dowel Bars i3, i3a, i3b, i3c (1000=25.00mm, 2000=50.00mm @ 1:40)
  (dl-line "REBAR_WEB_SKIN" 119.34 491.41 191.88 491.41)
  (dl-line "REBAR_WEB_SKIN" 166.88 491.83 241.88 491.83)
  (dl-line "REBAR_WEB_SKIN" 216.88 491.41 289.42 491.41)

  (dl-line "REBAR_WEB_SKIN" 119.34 476.12 166.88 476.12)
  (dl-line "REBAR_WEB_SKIN" 141.88 476.59 266.88 476.59)
  (dl-line "REBAR_WEB_SKIN" 241.88 476.12 289.42 476.12)

  ;; Bottom Tensile Dowels: i2 & i2a (1700 = 42.50mm from outer bulb) and i2b & i2c (2000+2000 through central bulb)
  (dl-poly "REBAR_MAIN" '((118.83 451.5) (118.83 455.38) (184.38 457.70)) nil)
  (dl-poly "REBAR_MAIN" '((119.80 452.5) (119.80 456.65) (184.38 458.95)) nil)

  (dl-poly "REBAR_MAIN" '((289.93 451.5) (289.93 455.38) (224.38 457.70)) nil)
  (dl-poly "REBAR_MAIN" '((288.96 452.5) (288.96 456.65) (224.38 458.95)) nil)

  (dl-poly "REBAR_MAIN" '((145.63 456.78) (204.38 458.85) (263.13 456.78)) nil)
  (dl-poly "REBAR_MAIN" '((145.63 458.00) (204.38 460.12) (263.13 458.00)) nil)

  ;; Vertical Stirrups i4 in clear bays + range lines at y=511.05
  (dl-line "REBAR_STIRRUP" 159.38 456.40 159.38 524.13)
  (dl-line "REBAR_STIRRUP" 249.38 456.40 249.38 524.13)

  (dl-line "BAR_LABELS" 145.63 511.05 188.13 511.05)
  (dl-arrow "BAR_LABELS" 149.5 511.05 145.63 511.05 1.6 0.52)
  (dl-arrow "BAR_LABELS" 184.2 511.05 188.13 511.05 1.6 0.52)
  (dl-circle "BAR_LABELS" 159.38 511.05 0.75)

  (dl-line "BAR_LABELS" 220.63 511.05 263.13 511.05)
  (dl-arrow "BAR_LABELS" 224.5 511.05 220.63 511.05 1.6 0.52)
  (dl-arrow "BAR_LABELS" 259.2 511.05 263.13 511.05 1.6 0.52)
  (dl-circle "BAR_LABELS" 249.38 511.05 0.75)

  ;; Bar-Mark Callouts
  (dl-bm 119.23 554.29 3.05 "i3")
  (dl-poly "BAR_LABELS" '((122.28 554.29) (127.25 554.29) (127.25 491.41)) nil)
  (dl-circle "BAR_LABELS" 127.25 491.41 0.75)

  (dl-bm 140.40 554.08 3.20 "i3a")
  (dl-poly "BAR_LABELS" '((137.20 554.08) (130.60 554.08) (130.60 476.12)) nil)
  (dl-circle "BAR_LABELS" 130.60 476.12 0.75)

  (dl-bm 162.79 540.79 3.05 "i4")
  (dl-poly "BAR_LABELS" '((159.74 540.79) (155.19 540.79) (155.19 511.05)) nil)

  (dl-bm 196.36 550.61 3.20 "i3c")
  (dl-poly "BAR_LABELS" '((199.56 550.61) (202.27 550.61) (202.27 491.83)) nil)
  (dl-circle "BAR_LABELS" 202.27 491.83 0.75)

  (dl-bm 211.05 549.25 3.20 "i3b")
  (dl-poly "BAR_LABELS" '((207.85 549.25) (205.61 549.25) (205.61 476.59)) nil)
  (dl-circle "BAR_LABELS" 205.61 476.59 0.75)

  (dl-bm 230.95 542.23 3.05 "i1")
  (dl-poly "BAR_LABELS" '((234.00 542.23) (235.25 542.23) (235.25 524.2)) nil)

  (dl-bm 220.96 535.96 3.15 "i1a")
  (dl-poly "BAR_LABELS" '((224.11 535.96) (227.67 535.96) (227.67 523.0)) nil)

  (dl-bm 246.02 540.79 3.05 "i4")
  (dl-poly "BAR_LABELS" '((249.07 540.79) (253.58 540.79) (253.58 511.05)) nil)

  (dl-bm 267.53 554.08 3.20 "i3a")
  (dl-poly "BAR_LABELS" '((270.73 554.08) (277.28 554.08) (277.28 476.12)) nil)
  (dl-circle "BAR_LABELS" 277.28 476.12 0.75)

  (dl-bm 288.69 554.29 3.05 "i3")
  (dl-poly "BAR_LABELS" '((285.64 554.29) (280.63 554.29) (280.63 491.41)) nil)
  (dl-circle "BAR_LABELS" 280.63 491.41 0.75)

  ;; Bottom Bar Callouts: i2a, i2 (outer left & right) and i2c, i2b (central)
  (dl-bm 118.55 443.38 3.15 "i2a")
  (dl-poly "BAR_LABELS" '((121.70 443.38) (123.15 443.38) (123.15 456.75)) nil)
  (dl-bm 124.23 438.81 3.00 "i2")
  (dl-poly "BAR_LABELS" '((127.23 438.81) (128.82 438.81) (128.82 455.65)) nil)

  (dl-bm 192.68 445.54 3.15 "i2c")
  (dl-poly "BAR_LABELS" '((195.83 445.54) (197.29 445.54) (197.29 459.85)) nil)
  (dl-bm 200.89 442.70 3.15 "i2b")
  (dl-poly "BAR_LABELS" '((204.04 442.70) (206.80 442.70) (206.80 458.75)) nil)

  (dl-bm 290.26 443.38 3.15 "i2a")
  (dl-poly "BAR_LABELS" '((287.11 443.38) (285.62 443.38) (285.62 456.75)) nil)
  (dl-bm 284.59 438.81 3.00 "i2")
  (dl-poly "BAR_LABELS" '((281.59 438.81) (279.95 438.81) (279.95 455.65)) nil)

  ;; Thin solid chamfered Detail Boxes "3" & "4" + Section Cut D-D
  (dl-chamfer-box "TEXT_LABELS" 112.44 432.86 145.58 526.80 1.8)
  (dl-poly "TEXT_LABELS" '((112.44 442.13) (102.0 437.73) (100.0 437.73)) nil)
  (dl-text "TEXT_LABELS" 94.2 436.2 3.35 "\"3\"" 0.0 0 0 0.86)

  (dl-chamfer-box "TEXT_LABELS" 186.65 435.65 219.75 529.59 1.8)
  (dl-poly "TEXT_LABELS" '((186.65 444.88) (176.2 440.48) (174.2 440.48)) nil)
  (dl-text "TEXT_LABELS" 168.4 438.9 3.35 "\"4\"" 0.0 0 0 0.86)

  (dl-line "SECTION_CENTER" 243.06 527.56 243.06 537.04)
  (dl-solid3 "SECTION_CENTER" 243.06 537.04 243.06 532.76 238.84 534.90)
  (dl-text "SECTION_CENTER" 236.8 528.8 3.70 "D" 0.0 0 0 0.88)

  (dl-line "SECTION_CENTER" 243.06 443.40 243.06 452.88)
  (dl-solid3 "SECTION_CENTER" 243.06 443.40 243.06 447.68 238.84 445.54)
  (dl-text "SECTION_CENTER" 236.8 446.8 3.70 "D" 0.0 0 0 0.88)

  ;; Native 1:40 Dimensions: 1000 (25.00mm) & 1700 (42.50mm)
  (dl-dim-h "GFC_DIM_40" 166.88 191.88 491.83 491.83 495.30 "")
  (dl-dim-h "GFC_DIM_40" 216.88 241.88 491.83 491.83 495.30 "")
  (dl-dim-h "GFC_DIM_40" 141.88 166.88 476.12 476.12 479.90 "")
  (dl-dim-h "GFC_DIM_40" 241.88 266.88 476.12 476.12 479.90 "")
  (dl-dim-h "GFC_DIM_40" 141.88 184.38 457.70 457.70 462.40 "")
  (dl-dim-h "GFC_DIM_40" 224.38 266.88 457.70 457.70 462.40 "")

  (dl-title-ul2 205.52 420.85 4.80 "ELEVATION SHOWING REINF. IN" "INTERMEDIATE CROSS GIRDER" "(SCALE-1:40)")
)


;; ============================================================================
;; 4. VIEW 2: SECTION D-D (SCALE 1:25) — SYMMETRICAL MID-SPAN T-SECTION
;; ============================================================================
(defun dl-draw-section-dd ( / xl xw1 xw2 xr ytop ysof ybot dy)
  ;; Scale 1:25 -> Web 300mm = 12.00mm (518.84..530.84), Slab 230mm = 9.20mm (524.08..533.28)
  (setq xl   497.21
        xw1  518.84
        xw2  530.84
        xr   552.49
        ytop 533.28
        ysof 524.08
        ybot 433.62)

  ;; Symmetrical Concrete T-Section + Break Lines on Both Deck Sides
  (dl-line "CONCRETE" xl ytop xr ytop)
  (dl-line "CONCRETE" xl ysof xw1 ysof)
  (dl-line "CONCRETE" xw2 ysof xr ysof)
  (dl-line "CONCRETE" xw1 ybot xw1 ysof)
  (dl-line "CONCRETE" xw2 ybot xw2 ysof)
  (dl-line "CONCRETE" xw1 ybot xw2 ybot)
  (dl-break-v xl 522.0 535.2)
  (dl-break-v xr 522.0 535.2)

  ;; Closed 2-Legged Stirrup i4 + 32-dia Top & Bottom Spacer Bars
  (dl-rect "REBAR_STIRRUP" 520.87 435.65 528.85 531.28)
  (dl-rect "BEARING_STOPPER" 520.87 529.72 528.85 530.35)
  (dl-rect "BEARING_STOPPER" 520.87 436.54 528.85 437.22)

  ;; Top Main Bars i1 (3x25-dia) & i1a (3x25-dia)
  (foreach bx '(521.6 524.85 528.1)
    (dl-dot bx 530.82 0.48)
    (dl-dot bx 529.15 0.48)
  )

  ;; Bottom Main Bars: Upper Layer (i2a + i2c) & Lower Layer (i2 + i2b)
  (foreach bx '(521.6 524.85 528.1)
    (dl-dot bx 437.75 0.46)
    (dl-dot bx 436.08 0.52)
  )

  ;; Side-Face Horizontal Web Bars i3/i3a + i3b/i3c B/F + Staggered Links i5
  (setq dy 442.93)
  (while (<= dy 520.2)
    (dl-dot 521.55 dy 0.40)
    (dl-dot 528.15 dy 0.40)
    (setq dy (+ dy 9.60))
  )
  (dl-line "REBAR_STIRRUP" 521.1 476.63 528.6 476.63)

  ;; Dashed Deck Slab Reinforcement + transverse deck bar dots on both sides!
  (dl-line "REBAR_HIDDEN" (+ xl 0.6) 531.4 (- xr 0.6) 531.4)
  (dl-line "REBAR_HIDDEN" (+ xl 0.6) 525.9 xw1        525.9)
  (dl-line "REBAR_HIDDEN" xw2        525.9 (- xr 0.6) 525.9)
  (foreach dx '(500.5 506.5 512.5 536.5 542.5 548.5)
    (dl-dot dx 531.9 0.36)
    (dl-dot dx 525.4 0.36)
  )

  ;; Annotations & Callouts
  (dl-text "TEXT_LABELS" 485.0 548.5 2.25 "DECK SLAB"     0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" 485.0 545.1 2.25 "REINFORCEMENT" 0.0 0 0 0.82)
  (dl-poly "TEXT_LABELS" '((505.5 549.2) (512.78 549.2) (512.78 525.9)) nil)
  (dl-arrow "TEXT_LABELS" 512.78 529.0 512.78 525.9 1.4 0.46)

  (dl-text "TEXT_LABELS" 529.2 559.8 2.25 "32%%c SPACER" 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" 529.2 556.4 2.25 "BAR, SPACING" 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" 529.2 553.0 2.25 "@1000C/C"     0.0 0 0 0.82)
  (dl-poly "TEXT_LABELS" '((528.5 559.86) (523.37 559.86) (523.37 530.35)) nil)

  (dl-bm 538.25 544.17 2.95 "i1")
  (dl-poly "BAR_LABELS" '((535.30 544.17) (524.85 544.17) (524.85 530.82)) nil)

  (dl-bm 543.54 537.15 3.15 "i1a")
  (dl-poly "BAR_LABELS" '((540.39 537.15) (528.1 537.15) (528.1 529.15)) nil)

  (dl-bm 510.86 490.62 2.95 "i4")
  (dl-line "BAR_LABELS" 513.81 490.62 520.87 490.62)
  (dl-arrow "BAR_LABELS" 517.5 490.62 520.87 490.62 1.5 0.50)

  (dl-bm 510.86 474.83 2.95 "i5")
  (dl-poly "BAR_LABELS" '((513.81 474.83) (523.5 474.83) (523.5 476.63)) nil)

  ;; FIXED: Right vertical range bracket with 90-deg rotated (i3) / (i3a) + (i3b) B/F + diagonal arrow!
  (dl-line "TEXT_LABELS" 529.04 519.85 541.74 519.85)
  (dl-line "TEXT_LABELS" 529.04 442.93 541.74 442.93)
  (dl-line "TEXT_LABELS" 540.51 442.93 540.51 519.85)
  (dl-arrow "TEXT_LABELS" 540.51 447.5 540.51 442.93 1.7 0.54)
  (dl-arrow "TEXT_LABELS" 540.51 515.2 540.51 519.85 1.7 0.54)
  (dl-line "BAR_LABELS" 533.0 485.0 528.15 481.33)
  (dl-arrow "BAR_LABELS" 531.3 483.7 528.15 481.33 1.4 0.46)

  (dl-bm-rot 536.6 465.5 2.85 "i3"  90.0)
  (dl-text "BAR_LABELS" 536.6 471.2 2.20 "/" 90.0 1 2 0.82)
  (dl-bm-rot 536.6 477.0 3.05 "i3a" 90.0)
  (dl-text "BAR_LABELS" 536.6 482.8 2.20 "+" 90.0 1 2 0.82)
  (dl-bm-rot 536.6 488.6 3.05 "i3b" 90.0)
  (dl-text "TEXT_LABELS" 543.6 477.0 2.35 "B/F" 90.0 1 2 0.84)

  ;; Bottom Spacer & i2a + i2c / i2 + i2b
  (dl-text "TEXT_LABELS" 484.0 437.6 2.25 "32%%c SPACER" 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" 484.0 434.2 2.25 "BAR, SPACING" 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" 484.0 430.8 2.25 "@1000C/C"     0.0 0 0 0.82)
  (dl-line "TEXT_LABELS" 510.8 436.88 520.87 436.88)

  (dl-bm 540.83 434.15 3.15 "i2a")
  (dl-text "BAR_LABELS" 547.6 434.15 2.15 "+" 0.0 1 2 0.82)
  (dl-bm 554.50 434.15 3.15 "i2c")
  (dl-poly "BAR_LABELS" '((537.68 434.15) (533.70 434.15) (533.70 438.91) (528.1 437.75)) nil)

  (dl-bm 538.20 424.46 2.95 "i2")
  (dl-text "BAR_LABELS" 544.5 424.46 2.15 "+" 0.0 1 2 0.82)
  (dl-bm 550.82 424.46 3.15 "i2b")
  (dl-poly "BAR_LABELS" '((535.25 424.46) (524.85 424.46) (524.85 436.08)) nil)

  (dl-title-ul2 530.35 409.60 4.80 "SECTION D-D" "" "(SCALE 1:25)")
)


;; ============================================================================
;; 5. VIEW 3 & VIEW 4: DETAIL "3" & DETAIL "4" (SCALE 1:25 — DOWEL BARS)
;; ============================================================================
(defun dl-draw-igirder-detail-body (xg / xf1 xf2 xb1 xb2 xw1 xw2)
  ;; Scale 1:25: Top Flange 1000mm=40.00mm, Bot Bulb 800mm=32.00mm, Web 300mm=12.00mm
  (setq xf1 (- xg 20.00) xf2 (+ xg 20.00)
        xb1 (- xg 16.00) xb2 (+ xg 16.00)
        xw1 (- xg 6.00)  xw2 (+ xg 6.00))

  (dl-poly "CONCRETE"
    (list
      (list xf1 283.55) (list xf2 283.55)
      (list xf2 277.50) (list xw2 273.52)
      (list xw2 199.49) (list xb2 193.48)
      (list xb2 183.49) (list xb1 183.49)
      (list xb1 193.48) (list xw1 199.49)
      (list xw1 273.52) (list xf1 277.50)
    )
    T
  )
  ;; Inner web vertical projection lines down through bottom bulb
  (dl-line "CONCRETE" xw1 183.49 xw1 199.49)
  (dl-line "CONCRETE" xw2 183.49 xw2 199.49)

  ;; Side infill edges & true clipped +/-45-deg cross-hatching
  (dl-line "CONCRETE" xf1 277.50 xb1 193.48)
  (dl-line "CONCRETE" xf2 277.50 xb2 193.48)
  (dl-hatch-pocket-45 "HATCH" (+ xb1 0.6) (+ xf1 0.6) (- xw1 0.5) 196.0 272.8 5.6)
  (dl-hatch-pocket-45 "HATCH" (- xb2 0.6) (- xf2 0.6) (+ xw2 0.5) 196.0 272.8 5.6)

  ;; 2 Nos inclined 2L confinement stirrups i4a on left & right pockets bending along bottom bulb chamfer!
  (dl-poly "REBAR_STIRRUP" (list (list (- xg 16.83) 289.99) (list (- xg 12.68) 201.82) (list (- xg 15.6) 195.8)) nil)
  (dl-poly "REBAR_STIRRUP" (list (list (- xg 12.76) 289.99) (list (- xg  8.61) 201.95) (list (- xg 13.5) 198.2)) nil)
  (dl-poly "REBAR_STIRRUP" (list (list (+ xg 12.76) 289.99) (list (+ xg  8.61) 201.95) (list (+ xg 13.5) 198.2)) nil)
  (dl-poly "REBAR_STIRRUP" (list (list (+ xg 16.83) 289.99) (list (+ xg 12.68) 201.82) (list (+ xg 15.6) 195.8)) nil)
  (foreach sx (list (- xg 16.83) (- xg 12.76) (+ xg 12.76) (+ xg 16.83))
    (dl-dot sx 289.99 0.45)
  )
  (foreach bp (list (list (- xg 12.68) 201.82) (list (- xg 8.61) 201.95) (list (+ xg 8.61) 201.95) (list (+ xg 12.68) 201.82))
    (dl-dot (car bp) (cadr bp) 0.40)
  )
)

(defun dl-draw-detail-3 ( / xg xf2 x-2000 x-1000 x-1700)
  ;; Exact A1 reference coordinates matching RF DETAILS OF INTERMEDIATE CROSS GIRDER.pdf
  (setq xg     63.18
        xf2    83.18
        x-2000 163.19
        x-1000 125.18
        x-1700 152.18)

  (dl-draw-igirder-detail-body xg)
  ;; Cross-girder bottom concrete soffit line
  (dl-line "CONCRETE" 79.16 201.00 x-1700 203.75)

  ;; Horizontal U-dowels i3 (2000mm) & i3a (1000mm)
  (dl-poly "REBAR_WEB_SKIN" (list (list x-2000 254.14) (list 46.27 254.14) (list 46.27 253.0)) nil)
  (dl-poly "REBAR_WEB_SKIN" (list (list x-1000 230.47) (list 47.41 230.47) (list 47.41 229.3)) nil)

  (dl-line "BAR_LABELS" 60.37 210.24 60.37 297.82)
  (dl-line "BAR_LABELS" 65.66 210.24 65.66 297.69)
  (dl-circle "BAR_LABELS" 60.37 254.14 1.05)
  (dl-circle "BAR_LABELS" 65.66 230.47 1.05)

  ;; Bottom L-hooked dowels i2a (upper) & i2 (lower) — 1700 mm projection
  (dl-poly "REBAR_MAIN" (list (list 48.98 197.5) (list 48.98 204.87) (list x-1700 208.68)) nil)
  (dl-poly "REBAR_MAIN" (list (list 47.96 196.2) (list 47.96 202.83) (list x-1700 206.69)) nil)

  ;; Callouts on BAR_LABELS (with 2-branch horizontal leaders for i4a!)
  (dl-bm 53.66 298.13 3.00 "i3")
  (dl-line "BAR_LABELS" 56.66 298.13 60.37 298.13)

  (dl-bm 72.75 297.75 3.15 "i3a")
  (dl-line "BAR_LABELS" 65.66 297.75 69.60 297.75)

  (dl-bm 33.13 267.22 3.15 "i4a")
  (dl-line "BAR_LABELS" 36.28 267.22 51.40 267.22)
  (dl-dot-on "BAR_LABELS" 47.45 267.22 0.36)
  (dl-dot-on "BAR_LABELS" 51.40 267.22 0.36)

  (dl-bm 99.04 267.60 3.15 "i4a")
  (dl-line "BAR_LABELS" 75.00 267.60 95.89 267.60)
  (dl-dot-on "BAR_LABELS" 75.00 267.60 0.36)
  (dl-dot-on "BAR_LABELS" 79.05 267.60 0.36)

  (dl-bm 39.60 189.97 3.15 "i2a")
  (dl-poly "BAR_LABELS" '((42.75 189.97) (59.14 189.97) (59.14 205.25)) nil)

  (dl-bm 39.22 178.88 3.00 "i2")
  (dl-poly "BAR_LABELS" '((42.22 178.88) (65.32 178.88) (65.32 203.45)) nil)

  ;; Native 1:25 Dimensions: 2000, 1000, 1700
  (dl-dim-h "GFC_DIM_25" xf2   x-2000 254.14 254.14 257.78 "2000")
  (dl-dim-h "GFC_DIM_25" xf2   x-1000 230.47 230.47 235.98 "1000")
  (dl-dim-h "GFC_DIM_25" 80.73 x-1700 203.90 206.69 213.46 "1700")

  (dl-title-ul2 63.39 165.75 4.80 "DETAIL \"3\"" "" "(SCALE 1:25)")
  (dl-text "TEXT_LABELS" 63.39 156.6 2.25 "(DETAIL OF DOWEL BARS FOR"   0.0 1 0 0.82)
  (dl-text "TEXT_LABELS" 63.39 152.8 2.25 "INTERMEDIATE CROSS GIRDER)"  0.0 1 0 0.82)
)

(defun dl-draw-detail-4 ( / xg xf1 xf2 xb1 xb2 xl-1000 xr-1000 xl-2000 xr-2000 xl-b2000 xr-b2000)
  ;; Exact A1 reference coordinates matching RF DETAILS OF INTERMEDIATE CROSS GIRDER.pdf
  (setq xg       334.81
        xf1      314.82
        xf2      354.83
        xb1      318.80
        xb2      350.81
        xl-1000  272.79
        xr-1000  396.82
        xl-2000  233.21
        xr-2000  436.40
        xl-b2000 233.80
        xr-b2000 435.81)

  (dl-draw-igirder-detail-body xg)
  ;; Cross-girder bottom concrete soffit lines
  (dl-line "CONCRETE" xl-b2000 198.10 xb1 200.90)
  (dl-line "CONCRETE" xb2 201.40 xr-b2000 201.40)

  ;; Through-Dowels i3c (1000+1000) & i3b (2000+2000)
  (dl-line "REBAR_WEB_SKIN" xl-1000 249.56 xr-1000 249.56)
  (dl-line "REBAR_WEB_SKIN" xl-2000 228.57 xr-2000 228.57)

  (dl-line "BAR_LABELS" 331.97 210.24 331.97 300.48)
  (dl-line "BAR_LABELS" 336.33 210.24 336.33 298.28)
  (dl-circle "BAR_LABELS" 331.97 249.56 1.05)
  (dl-circle "BAR_LABELS" 336.33 228.57 1.05)

  ;; Bottom Through-Dowels i2c & i2b (exact 233.80 .. 435.81 span!)
  (dl-poly "REBAR_MAIN" (list (list xl-b2000 201.86) (list xg 205.21) (list xr-b2000 205.21)) nil)
  (dl-poly "REBAR_MAIN" (list (list xl-b2000 199.83) (list xg 203.22) (list xr-b2000 203.22)) nil)

  ;; Callouts on BAR_LABELS
  (dl-bm 324.38 300.55 3.15 "i3c")
  (dl-line "BAR_LABELS" 327.53 300.55 331.97 300.55)

  (dl-bm 343.13 298.34 3.15 "i3b")
  (dl-line "BAR_LABELS" 336.33 298.34 339.98 298.34)

  (dl-bm 304.57 271.29 3.15 "i4a")
  (dl-line "BAR_LABELS" 307.72 271.29 323.00 271.29)
  (dl-dot-on "BAR_LABELS" 319.00 271.29 0.36)
  (dl-dot-on "BAR_LABELS" 323.00 271.29 0.36)

  (dl-bm 370.27 271.89 3.15 "i4a")
  (dl-line "BAR_LABELS" 346.60 271.89 367.12 271.89)
  (dl-dot-on "BAR_LABELS" 346.60 271.89 0.36)
  (dl-dot-on "BAR_LABELS" 350.65 271.89 0.36)

  (dl-bm 308.97 189.16 3.15 "i2c")
  (dl-poly "BAR_LABELS" '((312.12 189.16) (331.40 189.16) (331.40 205.10)) nil)

  (dl-bm 328.49 177.18 3.15 "i2b")
  (dl-poly "BAR_LABELS" '((331.64 177.18) (336.03 177.18) (336.03 203.22)) nil)

  ;; Native 1:25 Dimensions: 1000+1000 & 2000+2000 (mid & bottom)
  (dl-dim-h "GFC_DIM_25" xl-1000  xf1      249.56 249.56 256.42 "1000")
  (dl-dim-h "GFC_DIM_25" xf2      xr-1000  249.56 249.56 256.42 "1000")
  (dl-dim-h "GFC_DIM_25" xl-2000  xf1      228.57 228.57 232.72 "2000")
  (dl-dim-h "GFC_DIM_25" xf2      xr-2000  228.57 228.57 232.72 "2000")
  (dl-dim-h "GFC_DIM_25" xl-b2000 xb1      201.86 204.50 208.30 "2000")
  (dl-dim-h "GFC_DIM_25" xb2      xr-b2000 205.21 205.21 208.30 "2000")

  (dl-title-ul2 334.36 165.15 4.80 "DETAIL \"4\"" "" "(SCALE 1:25)")
  (dl-text "TEXT_LABELS" 334.36 156.0 2.25 "(DETAIL OF DOWEL BARS FOR"   0.0 1 0 0.82)
  (dl-text "TEXT_LABELS" 334.36 152.2 2.25 "INTERMEDIATE CROSS GIRDER)"  0.0 1 0 0.82)
)


;; ============================================================================
;; 6. SCHEDULE OF BEAM REINFORCEMENT (i1 .. i5 — 13 ROWS WITH VECTOR SHAPES)
;; ============================================================================
(defun dl-draw-schedule ( / x0 x1 x2 x3 x4 ytop yhdr ybot)
  (setq x0   720.32
        x1   732.30
        x2   752.33
        x3   781.58
        x4   827.34
        ytop 574.73
        yhdr 565.16
        ybot 408.97)

  (dl-text "VIEW_TITLES" 773.8 577.9 3.30 "SCHEDULE OF BEAM REINFORCEMENT" 0.0 1 0 0.88)
  (dl-line "VIEW_TITLES" 724.6 576.67 823.0 576.67)

  (dl-rect "SCHEDULE_GRID" x0 ybot x4 ytop)
  (dl-line "SCHEDULE_GRID" x1 ybot x1 ytop)
  (dl-line "SCHEDULE_GRID" x2 447.28 x2 ytop)
  (dl-line "SCHEDULE_GRID" x3 ybot x3 ytop)
  (dl-line "SCHEDULE_GRID" x0 yhdr x4 yhdr)

  (dl-text "SCHEDULE_TEXT" 726.3 571.5 1.95 "BAR"           0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 726.3 568.2 1.95 "MKD."          0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 742.3 571.5 1.95 "DIA OF BAR"    0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 742.3 568.2 1.95 "(mm)"          0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 767.0 571.5 1.95 "SPACINGS/NOS." 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 767.0 568.2 1.95 "(mm)"          0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 804.5 569.8 2.05 "SHAPE"         0.0 1 2 0.84)

  (foreach yr '(555.04 544.89 531.68 518.52 506.96 494.77 483.13 471.49 460.48 447.28 436.57 427.21)
    (dl-line "SCHEDULE_GRID" x0 yr x4 yr)
  )

  ;; Row 1: i1 (555.04..565.16)
  (dl-bm 726.38 560.10 2.75 "i1")
  (dl-text "SCHEDULE_TEXT" 742.3 560.10 2.10 "25"    0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 767.0 560.10 2.05 "3 NOS" 0.0 1 2 0.84)
  (dl-poly "SCHEDULE_SHAPES" '((794.5 556.8) (794.5 561.8) (813.6 561.8) (813.6 556.8)) nil)
  (dl-text "SCHEDULE_TEXT" 793.3 559.2 1.95 "100" 0.0 2 2 0.82)
  (dl-text "SCHEDULE_TEXT" 814.8 559.2 1.95 "100" 0.0 0 2 0.82)

  ;; Row 2: i1a (544.89..555.04)
  (dl-bm 726.38 549.96 2.85 "i1a")
  (dl-text "SCHEDULE_TEXT" 742.3 549.96 2.10 "25"    0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 767.0 549.96 2.05 "3 NOS" 0.0 1 2 0.84)
  (dl-poly "SCHEDULE_SHAPES" '((794.5 546.6) (794.5 551.6) (813.6 551.6) (813.6 546.6)) nil)
  (dl-text "SCHEDULE_TEXT" 793.3 549.0 1.95 "100" 0.0 2 2 0.82)
  (dl-text "SCHEDULE_TEXT" 814.8 549.0 1.95 "100" 0.0 0 2 0.82)

  ;; Row 3: i2 (531.68..544.89)
  (dl-bm 726.38 538.28 2.75 "i2")
  (dl-text "SCHEDULE_TEXT" 742.3 538.28 2.10 "32"    0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 767.0 538.28 2.05 "3 NOS" 0.0 1 2 0.84)
  (dl-poly "SCHEDULE_SHAPES" '((794.6 535.4) (794.6 540.5) (813.7 540.5)) nil)

  ;; Row 4: i2a (518.52..531.68) — centered cleanly in row!
  (dl-bm 726.38 525.10 2.85 "i2a")
  (dl-text "SCHEDULE_TEXT" 742.3 525.10 2.10 "20"    0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 767.0 525.10 2.05 "3 NOS" 0.0 1 2 0.84)
  (dl-poly "SCHEDULE_SHAPES" '((794.5 522.4) (794.5 527.5) (813.6 527.5)) nil)

  ;; Row 5: i2b (506.96..518.52)
  (dl-bm 726.38 512.74 2.85 "i2b")
  (dl-text "SCHEDULE_TEXT" 742.3 512.74 2.10 "20"    0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 767.0 512.74 2.05 "3 NOS" 0.0 1 2 0.84)
  (dl-line "SCHEDULE_SHAPES" 789.6 513.2 810.7 513.2)

  ;; Row 6: i2c (494.77..506.96)
  (dl-bm 726.38 500.86 2.85 "i2c")
  (dl-text "SCHEDULE_TEXT" 742.3 500.86 2.10 "20"    0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 767.0 500.86 2.05 "3 NOS" 0.0 1 2 0.84)
  (dl-line "SCHEDULE_SHAPES" 789.6 501.2 810.7 501.2)

  ;; Row 7: i3 (483.13..494.77) — 200 U-hairpin dowel
  (dl-bm 726.38 488.95 2.75 "i3")
  (dl-text "SCHEDULE_TEXT" 742.3 488.95 2.10 "16"                     0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 767.0 490.90 1.95 "250 C/C"                0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 767.0 486.95 1.75 "(ALTERNATE WITH i3a)"   0.0 1 2 0.74)
  (dl-poly "SCHEDULE_SHAPES" '((813.4 491.9) (794.2 491.9) (794.2 486.1) (813.4 486.1)) nil)
  (dl-text "SCHEDULE_TEXT" 793.0 489.0 1.95 "200" 0.0 2 2 0.82)

  ;; Row 8: i3a (471.49..483.13) — 200 U-hairpin dowel
  (dl-bm 726.38 477.31 2.85 "i3a")
  (dl-text "SCHEDULE_TEXT" 742.3 477.31 2.10 "16"                    0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 767.0 479.25 1.95 "250 C/C"               0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 767.0 475.30 1.75 "(ALTERNATE WITH i3)"   0.0 1 2 0.74)
  (dl-poly "SCHEDULE_SHAPES" '((813.4 480.2) (794.2 480.2) (794.2 474.5) (813.4 474.5)) nil)
  (dl-text "SCHEDULE_TEXT" 793.0 477.3 1.95 "200" 0.0 2 2 0.82)

  ;; Row 9: i3b (460.48..471.49)
  (dl-bm 726.38 465.98 2.85 "i3b")
  (dl-text "SCHEDULE_TEXT" 742.3 465.98 2.10 "16"                     0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 767.0 467.90 1.95 "250 C/C"                0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 767.0 464.00 1.75 "(ALTERNATE WITH i3c)"   0.0 1 2 0.74)
  (dl-line "SCHEDULE_SHAPES" 793.8 465.9 814.9 465.9)

  ;; Row 10: i3c (447.28..460.48)
  (dl-bm 726.38 453.88 2.85 "i3c")
  (dl-text "SCHEDULE_TEXT" 742.3 453.88 2.10 "16"                     0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 767.0 455.85 1.95 "250 C/C"                0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 767.0 451.90 1.75 "(ALTERNATE WITH i3b)"   0.0 1 2 0.74)
  (dl-line "SCHEDULE_SHAPES" 793.8 454.9 814.9 454.9)

  ;; Row 11: i4 (436.57..447.28) — twin 135-deg seismic hooks
  (dl-bm 726.38 441.92 2.75 "i4")
  (dl-text "SCHEDULE_TEXT" 739.0 443.8 2.00 "2L 12%%c STIRRUP" 0.0 0 2 0.82)
  (dl-text "SCHEDULE_TEXT" 739.0 440.0 2.00 "@ 125 C/C"        0.0 0 2 0.82)
  (dl-rect "SCHEDULE_SHAPES" 801.5 438.2 806.2 445.8)
  (dl-line "SCHEDULE_SHAPES" 801.5 445.8 802.9 444.4)
  (dl-line "SCHEDULE_SHAPES" 806.2 445.8 804.8 444.4)

  ;; Row 12: i4a (427.21..436.57)
  (dl-bm 726.38 431.89 2.85 "i4a")
  (dl-text "SCHEDULE_TEXT" 736.5 431.89 2.00 "2 NOS. 2L 12%%c STIRRUP" 0.0 0 2 0.82)
  (dl-rect "SCHEDULE_SHAPES" 801.5 428.0 806.2 435.5)
  (dl-line "SCHEDULE_SHAPES" 801.5 435.5 802.9 434.1)
  (dl-line "SCHEDULE_SHAPES" 806.2 435.5 804.8 434.1)

  ;; Row 13: i5 (408.97..427.21)
  (dl-bm 726.38 418.09 2.75 "i5")
  (dl-text "SCHEDULE_TEXT" 734.0 423.9 1.85 "10%%c LINKS TIED TO"         0.0 0 2 0.78)
  (dl-text "SCHEDULE_TEXT" 734.0 420.6 1.85 "ALTERNATE HORIZONTAL BARS"   0.0 0 2 0.78)
  (dl-text "SCHEDULE_TEXT" 734.0 417.3 1.85 "@300 C/C HORIZONTALLY IN"    0.0 0 2 0.78)
  (dl-text "SCHEDULE_TEXT" 734.0 414.0 1.85 "STAGGERED MANNER"            0.0 0 2 0.78)
  (dl-line "SCHEDULE_SHAPES" 795.7 418.7 810.4 418.7)
  (dl-arc  "SCHEDULE_SHAPES" 795.7 417.8 0.90 90.0 270.0)
  (dl-arc  "SCHEDULE_SHAPES" 810.4 417.8 0.90 270.0 450.0)
  (dl-line "SCHEDULE_SHAPES" 795.7 416.9 798.2 416.9)
  (dl-line "SCHEDULE_SHAPES" 807.9 416.9 810.4 416.9)
)


;; ============================================================================
;; 7. NOTES:- (1..5) & IRC:112 TENSION / COMPRESSION ZONE LAP DIAGRAMS
;; ============================================================================
(defun dl-draw-lap-zone-diagrams (dx dy / )
  ;; Full-scale reference IRC:112 Lap Zone Diagrams
  (dl-line "NOTES" (+ 696.20 dx) (+ 323.51 dy) (+ 776.16 dx) (+ 323.51 dy))
  (dl-arrow "NOTES" (+ 701.40 dx) (+ 323.51 dy) (+ 696.20 dx) (+ 323.51 dy) 2.2 0.65)
  (dl-arrow "NOTES" (+ 770.95 dx) (+ 323.51 dy) (+ 776.16 dx) (+ 323.51 dy) 2.2 0.65)
  (dl-text "NOTES" (+ 750.5 dx) (+ 327.8 dy) 2.60 "d1 @ SPACING St" 0.0 1 0 0.84)
  (dl-line "NOTES" (+ 732.35 dx) (+ 327.15 dy) (+ 768.6 dx) (+ 327.15 dy))
  (dl-line "NOTES" (+ 725.07 dx) (+ 303.36 dy) (+ 725.07 dx) (+ 332.23 dy))
  (dl-circle "NOTES" (+ 725.07 dx) (+ 323.51 dy) 0.85)

  (dl-rect "SCHEDULE_SHAPES" (+ 708.73 dx) (+ 317.71 dy) (+ 792.80 dx) (+ 319.55 dy))
  (dl-rect "SCHEDULE_SHAPES" (+ 692.34 dx) (+ 312.13 dy) (+ 774.13 dx) (+ 313.97 dy))

  (dl-line "DIMENSIONS" (+ 708.73 dx) (+ 317.71 dy) (+ 708.73 dx) (+ 303.83 dy))
  (dl-line "DIMENSIONS" (+ 774.13 dx) (+ 312.13 dy) (+ 774.13 dx) (+ 303.83 dy))
  (dl-line "DIMENSIONS" (+ 708.73 dx) (+ 305.40 dy) (+ 774.13 dx) (+ 305.40 dy))
  (dl-arrow "DIMENSIONS" (+ 713.5 dx) (+ 305.40 dy) (+ 708.73 dx) (+ 305.40 dy) 2.1 0.62)
  (dl-arrow "DIMENSIONS" (+ 769.3 dx) (+ 305.40 dy) (+ 774.13 dx) (+ 305.40 dy) 2.1 0.62)
  (dl-text "NOTES" (+ 741.4 dx) (+ 306.8 dy) 2.45 "LAP LENGTH = Lp" 0.0 1 0 0.82)

  (dl-poly "NOTES"
    (list (list (+ 799.8 dx) (+ 332.8 dy)) (list (+ 803.08 dx) (+ 329.78 dy))
          (list (+ 803.08 dx) (+ 304.76 dy)) (list (+ 799.8 dx) (+ 301.7 dy)))
    nil
  )
  (dl-text "NOTES" (+ 808.5 dx) (+ 317.2 dy) 2.45 "(AS PER"   90.0 1 2 0.82)
  (dl-text "NOTES" (+ 812.8 dx) (+ 317.2 dy) 2.45 "DRAWING)"  90.0 1 2 0.82)

  ;; Sub-diagram 2: (TENSION ZONE)
  (foreach seg (list (list 687.0 708.73 "d1@St")
                     (list 708.73 730.53 "2St/3")
                     (list 730.53 752.33 "d1@St")
                     (list 752.33 774.13 "2St/3")
                     (list 774.13 795.80 "d1@St"))
    (dl-line "NOTES" (+ (car seg) dx) (+ 282.07 dy) (+ (cadr seg) dx) (+ 282.07 dy))
    (dl-arrow "NOTES" (+ (car seg) dx 3.2) (+ 282.07 dy) (+ (car seg) dx) (+ 282.07 dy) 1.85 0.56)
    (dl-arrow "NOTES" (+ (cadr seg) dx -3.2) (+ 282.07 dy) (+ (cadr seg) dx) (+ 282.07 dy) 1.85 0.56)
    (dl-text "NOTES" (+ (* 0.5 (+ (car seg) (cadr seg))) dx) (+ 283.6 dy) 2.35 (caddr seg) 0.0 1 0 0.82)
  )
  (dl-text "NOTES" (+ 719.6 dx) (+ 287.8 dy) 2.35 "d1@" 0.0 1 0 0.82)
  (dl-text "NOTES" (+ 763.2 dx) (+ 287.8 dy) 2.35 "d1@" 0.0 1 0 0.82)

  (dl-rect "SCHEDULE_SHAPES" (+ 708.73 dx) (+ 273.50 dy) (+ 792.80 dx) (+ 275.30 dy))
  (dl-rect "SCHEDULE_SHAPES" (+ 692.34 dx) (+ 267.90 dy) (+ 774.13 dx) (+ 269.70 dy))

  (foreach xp '(708.73 730.53 752.33 774.13)
    (dl-line "DIMENSIONS" (+ xp dx) (+ 283.68 dy) (+ xp dx) (+ 256.17 dy))
  )
  (foreach seg '((708.73 730.53) (730.53 752.33) (752.33 774.13))
    (dl-line "DIMENSIONS" (+ (car seg) dx) (+ 257.78 dy) (+ (cadr seg) dx) (+ 257.78 dy))
    (dl-arrow "DIMENSIONS" (+ (car seg) dx 3.2) (+ 257.78 dy) (+ (car seg) dx) (+ 257.78 dy) 1.85 0.56)
    (dl-arrow "DIMENSIONS" (+ (cadr seg) dx -3.2) (+ 257.78 dy) (+ (cadr seg) dx) (+ 257.78 dy) 1.85 0.56)
    (dl-text "NOTES" (+ (* 0.5 (+ (car seg) (cadr seg))) dx) (+ 259.4 dy) 2.40 "Lp/3" 0.0 1 0 0.82)
  )
  (dl-text "NOTES" (+ 741.4 dx) (+ 249.8 dy) 2.55 "(TENSION ZONE)" 0.0 1 0 0.84)

  (dl-poly "NOTES"
    (list (list (+ 799.8 dx) (+ 286.2 dy)) (list (+ 803.08 dx) (+ 283.17 dy))
          (list (+ 803.08 dx) (+ 258.20 dy)) (list (+ 799.8 dx) (+ 255.2 dy)))
    nil
  )
  (dl-text "NOTES" (+ 808.0 dx) (+ 270.7 dy) 2.35 "(TO BE"   90.0 1 2 0.80)
  (dl-text "NOTES" (+ 812.0 dx) (+ 270.7 dy) 2.35 "DONE AT"  90.0 1 2 0.80)
  (dl-text "NOTES" (+ 816.0 dx) (+ 270.7 dy) 2.35 "SITE)"    90.0 1 2 0.80)

  ;; Sub-diagram 3: (COMPRESSION ZONE)
  (dl-line "DIMENSIONS" (+ 743.18 dx) (+ 205.92 dy) (+ 743.18 dx) (+ 240.00 dy))
  (dl-line "DIMENSIONS" (+ 754.11 dx) (+ 205.42 dy) (+ 754.11 dx) (+ 240.00 dy))
  (dl-line "DIMENSIONS" (+ 743.18 dx) (+ 238.20 dy) (+ 754.11 dx) (+ 238.20 dy))
  (dl-arrow "DIMENSIONS" (+ 746.2 dx) (+ 238.20 dy) (+ 743.18 dx) (+ 238.20 dy) 1.65 0.52)
  (dl-arrow "DIMENSIONS" (+ 751.1 dx) (+ 238.20 dy) (+ 754.11 dx) (+ 238.20 dy) 1.65 0.52)
  (dl-text "NOTES" (+ 748.6 dx) (+ 240.0 dy) 2.30 "<=150mm" 0.0 1 0 0.82)

  (foreach seg (list (list 721.50 743.18 "d1@St")
                     (list 743.18 764.99 "2St/3")
                     (list 764.99 786.79 "d1@St")
                     (list 786.79 808.59 "2St/3")
                     (list 808.59 830.20 "d1@St"))
    (dl-line "NOTES" (+ (car seg) dx) (+ 225.40 dy) (+ (cadr seg) dx) (+ 225.40 dy))
    (dl-arrow "NOTES" (+ (car seg) dx 3.2) (+ 225.40 dy) (+ (car seg) dx) (+ 225.40 dy) 1.85 0.56)
    (dl-arrow "NOTES" (+ (cadr seg) dx -3.2) (+ 225.40 dy) (+ (cadr seg) dx) (+ 225.40 dy) 1.85 0.56)
    (dl-text "NOTES" (+ (* 0.5 (+ (car seg) (cadr seg))) dx) (+ 226.9 dy) 2.30 (caddr seg) 0.0 1 0 0.82)
  )
  (dl-text "NOTES" (+ 754.1 dx) (+ 231.0 dy) 2.30 "d1@" 0.0 1 0 0.82)
  (dl-text "NOTES" (+ 797.7 dx) (+ 231.0 dy) 2.30 "d1@" 0.0 1 0 0.82)

  (dl-rect "SCHEDULE_SHAPES" (+ 754.11 dx) (+ 217.35 dy) (+ 831.50 dx) (+ 219.17 dy))
  (dl-rect "SCHEDULE_SHAPES" (+ 733.50 dx) (+ 211.60 dy) (+ 797.71 dx) (+ 213.42 dy))
  (dl-text "NOTES" (+ 776.0 dx) (+ 206.5 dy) 2.30 "(COMPRESSION ZONE)" 0.0 1 0 0.80)

  (foreach xp '(743.18 764.99 786.79 808.59)
    (dl-line "DIMENSIONS" (+ xp dx) (+ 227.00 dy) (+ xp dx) (+ 192.38 dy))
  )
  (dl-line "DIMENSIONS" (+ 724.47 dx) (+ 193.99 dy) (+ 827.30 dx) (+ 193.99 dy))
  (dl-arrow "DIMENSIONS" (+ 739.5 dx) (+ 193.99 dy) (+ 743.18 dx) (+ 193.99 dy) 1.85 0.56)
  (dl-arrow "DIMENSIONS" (+ 746.8 dx) (+ 193.99 dy) (+ 743.18 dx) (+ 193.99 dy) 1.85 0.56)
  (dl-arrow "DIMENSIONS" (+ 761.3 dx) (+ 193.99 dy) (+ 764.99 dx) (+ 193.99 dy) 1.85 0.56)
  (dl-arrow "DIMENSIONS" (+ 768.6 dx) (+ 193.99 dy) (+ 764.99 dx) (+ 193.99 dy) 1.85 0.56)
  (dl-arrow "DIMENSIONS" (+ 783.1 dx) (+ 193.99 dy) (+ 786.79 dx) (+ 193.99 dy) 1.85 0.56)
  (dl-arrow "DIMENSIONS" (+ 790.4 dx) (+ 193.99 dy) (+ 786.79 dx) (+ 193.99 dy) 1.85 0.56)
  (dl-arrow "DIMENSIONS" (+ 804.9 dx) (+ 193.99 dy) (+ 808.59 dx) (+ 193.99 dy) 1.85 0.56)
  (dl-arrow "DIMENSIONS" (+ 812.2 dx) (+ 193.99 dy) (+ 808.59 dx) (+ 193.99 dy) 1.85 0.56)
  (dl-text "NOTES" (+ 754.1 dx) (+ 195.6 dy) 2.25 "Lp/3+4%%c" 0.0 1 0 0.78)
  (dl-text "NOTES" (+ 775.9 dx) (+ 195.6 dy) 2.30 "Lp/3"      0.0 1 0 0.80)
  (dl-text "NOTES" (+ 797.7 dx) (+ 195.6 dy) 2.25 "Lp/3+4%%c" 0.0 1 0 0.78)

  (dl-text "NOTES" (+ 694.5 dx) (+ 204.2 dy) 2.30 "AT LEAST ONE BAR"  0.0 1 0 0.80)
  (dl-text "NOTES" (+ 694.5 dx) (+ 200.4 dy) 2.30 "BEYOND LAPPING"    0.0 1 0 0.80)
  (dl-text "NOTES" (+ 694.5 dx) (+ 196.6 dy) 2.30 "ZONE ON BOTH SIDE" 0.0 1 0 0.80)
  (dl-poly "NOTES"
    (list (list (+ 716.47 dx) (+ 202.37 dy)) (list (+ 725.24 dx) (+ 202.37 dy))
          (list (+ 725.24 dx) (+ 208.21 dy)) (list (+ 742.8 dx) (+ 208.21 dy)))
    nil
  )
  (dl-arrow "NOTES" (+ 739.2 dx) (+ 208.21 dy) (+ 742.8 dx) (+ 208.21 dy) 1.8 0.54)

  (dl-text "NOTES" (+ 686.5 dx) (+ 182.5 dy) 2.40 "WHERE,"                                   0.0 0 0 0.82)
  (dl-text "NOTES" (+ 686.5 dx) (+ 178.2 dy) 2.40 "d1 = DIA OF TRANSVERSE REINFORCEMENT"     0.0 0 0 0.82)
  (dl-text "NOTES" (+ 686.5 dx) (+ 173.9 dy) 2.40 "St = SPACING OF TRANSVERSE REINFORCEMENT" 0.0 0 0 0.82)
)

(defun dl-draw-notes ( / xn yn notes-list cur-y)
  (setq xn 667.80 yn 377.70)
  (dl-text "NOTES" xn yn 4.85 "NOTES:-" 0.0 0 0 0.88)
  (dl-line "NOTES" xn (- yn 1.2) (+ xn 28.8) (- yn 1.2))

  (setq notes-list
    (list
      '(0.0 "1.  ALL DIMENSIONS ARE IN MILLIMETERS UNLESS OTHERWISE")
      '(6.8 "MENTIONED.")
      '(0.0 "2.  DIMENSIONS ARE NOT TO BE SCALED, ONLY WRITTEN")
      '(6.8 "DIMENSIONS SHALL BE FOLLOWED.")
      '(0.0 "3.  REINFORCING STEEL SHALL BE HYSD (TMT) BARS (GRADE")
      '(6.8 "DESIGNATION Fe 500D ) CONFORMING TO TABLE 18.1 OF IRC:")
      '(6.8 "112-2011.")
      '(0.0 "4.  BARS SHOWN IN THE DRAWING ARE NOT TO BE COUNTED.")
      '(6.8 "ONLY WRITTEN DATA SHALL BE FOLLOWED.")
      '(0.0 "5.  OVERLAPPING FOR SPLICING OF REINFORCEMENT SHALL BE AS")
      '(6.8 "PER CLAUSE NO. 15.2.2 OF IRC : 112.2011. LAP LENGTH")
      '(6.8 "SHALL NOT BE LESS THAN 60%%c.")
      '(6.8 "ARRANGEMENT OF TRANSVERSE REINFORCEMENT IN")
      '(6.8 "LAP ZONE:-")
    )
  )
  (setq cur-y 370.40)
  (foreach item notes-list
    (dl-text "NOTES" (+ xn (car item)) cur-y 2.42 (cadr item) 0.0 0 0 0.81)
    (setq cur-y (- cur-y 5.25))
  )

  ;; Shifted (-2.30, -39.10) relative to S07 master anchor to match S09 Notes block!
  (dl-draw-lap-zone-diagrams -2.30 -39.10)
)


;; ============================================================================
;; 8. A1 SHEET BORDER & DESIGN LINE CONSULTANCY TITLE BLOCK
;; ============================================================================
(defun dl-draw-a1-border-and-titleblock (t1 t2 drgno)
  (dl-rect "BORDER" 0.00 3.17 840.93 590.68)
  (dl-rect "BORDER" 0.55 5.21 839.11 588.87)
  (dl-line "TITLEBLOCK" 0.55 49.23 839.11 49.23)

  (foreach xv '(112.48 209.93 310.59 436.06 597.31 635.41 686.97 717.40)
    (dl-line "TITLEBLOCK" xv 5.21 xv 49.23)
  )

  (dl-line "TITLEBLOCK" 10.08 5.21 10.08 49.23)
  (dl-line "TITLEBLOCK" 31.33 5.21 31.33 49.23)
  (foreach yr '(10.12 15.70 21.29 26.88 32.47 38.05 43.64)
    (dl-line "TITLEBLOCK" 0.55 yr 112.48 yr)
  )
  (dl-text "TITLEBLOCK_TEXT"  5.31 7.66 2.15 "REV"  0.0 1 2 0.82)
  (dl-text "TITLEBLOCK_TEXT" 20.70 7.66 2.15 "DATE" 0.0 1 2 0.82)
  (dl-text "TITLEBLOCK_TEXT" 71.90 7.66 2.15 "DESCRIPTION OF REVISIONS" 0.0 1 2 0.82)

  (dl-text "TITLEBLOCK_TEXT" 114.2 45.8 2.25 "CLIENT / AUTHORITY :"   0.0 0 0 0.84)
  (dl-text "TITLEBLOCK_TEXT" 149.0 30.8 2.65 "EXECUTIVE ENGINEER"     0.0 0 0 0.86)
  (dl-text "TITLEBLOCK_TEXT" 149.0 25.0 2.65 "PWD R&B DIVISION KATRA" 0.0 0 0 0.86)
  (dl-text "TITLEBLOCK_TEXT" 149.0 19.2 2.65 "JAMMU"                  0.0 0 0 0.86)

  (dl-text "TITLEBLOCK_TEXT" 211.8 45.8 2.25 "PROJECT :" 0.0 0 0 0.84)
  (dl-text "TITLEBLOCK_TEXT" 214.2 33.2 2.35 "CONSTRUCTION OF 45 m SPAN PSC I-GIRDER"  0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 214.2 28.0 2.35 "DOUBLE LANE STANDALONE BRIDGE NEAR"      0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 214.2 22.8 2.35 "UPGRADATION OF ROAD OF KOTLI TO SHIKARI" 0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 214.2 17.6 2.35 "Km 6th RD 925-975"                       0.0 0 0 0.82)

  (dl-text "TITLEBLOCK_TEXT" 312.5 45.8 2.25 "CONSULTANT :" 0.0 0 0 0.84)
  (dl-solid3 "CONSULTANT_LOGO" 331.0 36.2 327.2 28.5 330.3 29.5)
  (dl-solid3 "CONSULTANT_LOGO" 331.0 36.2 334.8 28.5 331.7 29.5)
  (dl-poly   "CONSULTANT_LOGO" '((324.5 30.2) (331.0 25.8) (337.5 30.2) (335.8 31.3) (331.0 28.0) (326.2 31.3)) T)
  (dl-text   "CONSULTANT_LOGO" 331.0 21.8 2.95 "DESIGN LINE"          0.0 1 0 0.85)
  (dl-text   "CONSULTANT_LOGO" 331.0 18.8 1.65 "CONSULTANCY SERVICES" 0.0 1 0 0.82)

  (dl-text "TITLEBLOCK_TEXT" 351.0 32.5 2.55 "DESIGN LINE CONSULTANCY SERVICES"         0.0 0 0 0.84)
  (dl-text "TITLEBLOCK_TEXT" 351.0 27.6 2.15 "SCO 752-754 , 7TH FLOOR ,SATYA THE HIVE," 0.0 0 0 0.80)
  (dl-text "TITLEBLOCK_TEXT" 351.0 23.2 2.15 "SECTOR 102, GURUGRAM-122505"              0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 351.0 18.8 2.15 "MB.   09818438983"                        0.0 0 0 0.82)

  (foreach yr '(14.01 22.81 31.62 40.42)
    (dl-line "TITLEBLOCK" 597.31 yr 686.97 yr)
  )
  (dl-text "TITLEBLOCK_TEXT" 600.2 44.8 2.40 "DRAWN BY"      0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 661.2 44.8 2.75 "ALI"           0.0 1 2 0.86)
  (dl-text "TITLEBLOCK_TEXT" 600.2 36.0 2.40 "DESIGNED BY"   0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 661.2 36.0 2.75 "HT"            0.0 1 2 0.86)
  (dl-text "TITLEBLOCK_TEXT" 600.2 27.2 2.40 "CHECKED BY"    0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 661.2 27.2 2.75 "AK"            0.0 1 2 0.86)
  (dl-text "TITLEBLOCK_TEXT" 600.2 18.4 2.40 "APPROVED BY"   0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 661.2 18.4 2.75 "AK"            0.0 1 2 0.86)
  (dl-text "TITLEBLOCK_TEXT" 600.2  9.6 2.40 "DATE:"         0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 661.2  9.6 2.65 "NOVEMBER 2026" 0.0 1 2 0.84)

  (dl-line "TITLEBLOCK" 686.97 36.40 839.11 36.40)
  (dl-line "TITLEBLOCK" 686.97 19.64 839.11 19.64)
  (dl-text "TITLEBLOCK_TEXT" 688.8 42.5 2.65 "STATUS   :" 0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 778.2 42.5 3.35 "REASI J&K"  0.0 1 2 0.88)

  (dl-text "TITLEBLOCK_TEXT" 688.8 28.0 2.65 "TITLE     :" 0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 778.2 31.2 2.55 t1 0.0 1 2 0.82)
  (dl-text "TITLEBLOCK_TEXT" 778.2 25.8 2.65 t2 0.0 1 2 0.84)

  (dl-text "TITLEBLOCK_TEXT" 688.8 12.4 2.65 "DRG. NO. :" 0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 778.2 12.4 2.95 drgno        0.0 1 2 0.86)
)


;; ============================================================================
;; 9. MASTER COMMANDS: INTXGIRDER  &  DLSD
;; ============================================================================
(defun c:INTXGIRDER ( / *error* old-cmd old-osm old-fil old-lay old-col old-lt old-lts)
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

  (princ "\n[Design Line] Setting up 26 colored semantic layers & metric DimStyles (1:25, 1:40)...")
  (dl-setup-layers-and-styles '(25 40))

  (princ "\n[Design Line] Generating 45m Span Intermediate Cross Girder Reinforcement Details (S09)...")
  (dl-draw-elevation)
  (dl-draw-section-dd)
  (dl-draw-detail-3)
  (dl-draw-detail-4)
  (dl-draw-schedule)
  (dl-draw-notes)
  (dl-draw-a1-border-and-titleblock
    "REINFORCEMENT DETAILS OF INTERMEDIATE"
    "CROSS GIRDER"
    "----------------"
  )

  (setvar "CLAYER"   "0")
  (setvar "OSMODE"   old-osm)
  (setvar "FILLMODE" old-fil)
  (setvar "CECOLOR"  old-col)
  (setvar "CELTYPE"  old-lt)
  (command "_.REGEN")
  (command "_.ZOOM" "_.E")
  (setvar "CMDECHO"  old-cmd)
  (princ "\n[Design Line] SUCCESS! S09 Intermediate Cross Girder Reinforcement sheet generated.")
  (princ)
)

(defun c:DLSD () (c:INTXGIRDER))

(princ "\n======================================================================")
(princ "\n DESIGN LINE AutoLISP Loaded: S09_RF_DETAILS_OF_INTERMEDIATE_CROSS_GIRDER.lsp")
(princ "\n Type  INTXGIRDER  (or  DLSD ) and press ENTER to generate the drawing.")

;;; --- Zero-Click AutoCAD Vector PDF Plotter (Type PDFNOW or PDFCOLOR) ---
(vl-load-com)
(setq *DL_ACTIVE_SHEET* "S09_RF_DETAILS_OF_INTERMEDIATE_CROSS_GIRDER")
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
