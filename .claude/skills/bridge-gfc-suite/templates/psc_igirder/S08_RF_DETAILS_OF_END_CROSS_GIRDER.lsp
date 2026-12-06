;; ============================================================================
;; DESIGN LINE CONSULTANCY SERVICES — STANDALONE PARAMETRIC AUTOLISP GFC MODULE
;; FILE    : 01_Superstructure\S08_RF_DETAILS_OF_END_CROSS_GIRDER.lsp
;; DRAWING : REINFORCEMENT DETAILS OF END CROSS GIRDER (45m PSC I/L-GIRDER)
;; SHEET   : A1 LANDSCAPE (841 x 594 mm) - MULTI-SCALE COLOR-CODED GFC SHEET
;;           * Elevation Showing Reinf. in End Cross Girder          : 1:40
;;           * Section A-A                                           : 1:25
;;           * Detail "1" & Detail "2" (Girder Dowel Anchorage)      : 1:30
;;           * Detail of 8-dia Mesh Type 'm2' at Jack Location       : 1:10
;; COMMANDS: ENDXGIRDER  and  DLSD
;; ============================================================================

;; ----------------------------------------------------------------------------
;; 0. PARAMETRIC STRUCTURAL GEOMETRY & COMPLETE 13-MARK BAR REGISTER
;; ----------------------------------------------------------------------------
(setq *DL_PARAMS*
  '(("MODULE_ID"             . "S08_RF_DETAILS_OF_END_CROSS_GIRDER")
    ("BRIDGE_SPAN_TOTAL"     . 45000)
    ("DECK_TOTAL_WIDTH"      . 8400)
    ("GIRDER_COUNT"          . 3)
    ("GIRDER_SPACING_CC"     . 3000)
    ("CLEAR_BAY_BETWEEN_WEB" . 2000)
    ("DOWEL_LAP_LONG"        . 2000)
    ("DOWEL_LAP_SHORT"       . 1000)
    ("CANTILEVER_TOP_PROJ"   . 500)
    ("END_XGIRDER_THK"       . 300)
    ("DECK_END_THK"          . 400)
    ("SPACER_BAR_DIA"        . 32)
    ("SPACER_BAR_PITCH"      . 1000)
    ("MESH_M2_SIZE"          . 325)
    ("MESH_M2_PITCH"         . 65)
    ("MESH_M2_EDGE"          . 32.5)
    ("STEEL_GRADE_MAIN"      . "HYSD TMT Fe 500D (IRC:112-2011)")
    ("STEEL_GRADE_MESH"      . "MS Grade S250 (IS:432 Part-I)")))

(setq *DL_BARS*
  '(("c1"  ("dia" . 32) ("nos" . "4 NOS") ("spacing" . "4 NOS") ("shape" . "300 |_______| 300")
           ("location" . "Top outer layer across full End Cross Girder length (Elevation & Section A-A)")
           ("role" . "Primary top hogging-moment reinforcement over girders & jacking cantilevers"))
    ("c1a" ("dia" . 25) ("nos" . "4 NOS") ("spacing" . "4 NOS") ("shape" . "300 |_______| 300")
           ("location" . "Top second layer below 32-dia spacer bar across End Cross Girder (Elevation & Section A-A)")
           ("role" . "Secondary top hogging-moment reinforcement"))
    ("c2"  ("dia" . 25) ("nos" . "4 NOS") ("spacing" . "4 NOS") ("shape" . "300 |_______")
           ("location" . "Left & right outer overhang cantilevers anchored 500 mm past outer girders (Elevation & Detail 1)")
           ("role" . "Outer cantilever soffit/top anchorage bar"))
    ("c3"  ("dia" . 20) ("nos" . "2X3 NOS") ("spacing" . "2X3 NOS") ("shape" . "500 |_______ (2000 projection)")
           ("location" . "Bottom of End Cross Girder in 2 layers of 3 bars anchored into outer longitudinal girders (Elevation, Section A-A, Detail 1)")
           ("role" . "Outer-girder bottom tensile dowel bar with 500 mm vertical anchorage leg"))
    ("c3a" ("dia" . 20) ("nos" . "2X3 NOS") ("spacing" . "2X3 NOS") ("shape" . "Straight through-bar (2000+2000)")
           ("location" . "Bottom of End Cross Girder in 2 layers of 3 bars passing through central girder (Elevation, Section A-A, Detail 2)")
           ("role" . "Central-girder continuous bottom tensile dowel bar for jacking & transverse bending"))
    ("c4"  ("dia" . 12) ("nos" . "200 C/C") ("spacing" . "200 C/C (ALTERNATE WITH c4a)") ("shape" . "300 U-hairpin (2000 leg)")
           ("location" . "Both vertical faces of End Cross Girder anchored around outer girder web (Elevation, Section A-A, Detail 1)")
           ("role" . "Long-leg (2000 mm) horizontal side-face U-dowel bar at outer girders"))
    ("c4a" ("dia" . 12) ("nos" . "200 C/C") ("spacing" . "200 C/C (ALTERNATE WITH c4)") ("shape" . "300 U-hairpin (1000 leg)")
           ("location" . "Both vertical faces of End Cross Girder alternating with c4 at outer girder (Elevation, Section A-A, Detail 1)")
           ("role" . "Short-leg (1000 mm) staggered horizontal side-face U-dowel bar at outer girders"))
    ("c4b" ("dia" . 12) ("nos" . "200 C/C") ("spacing" . "200 C/C (ALTERNATE WITH c4c)") ("shape" . "Straight dowel (2000+2000)")
           ("location" . "Both vertical faces passing through central longitudinal girder web (Elevation, Section A-A, Detail 2)")
           ("role" . "Long (2000 mm each side) staggered horizontal through-dowel at central girder"))
    ("c4c" ("dia" . 12) ("nos" . "200 C/C") ("spacing" . "200 C/C (ALTERNATE WITH c4b)") ("shape" . "Straight dowel (1000+1000)")
           ("location" . "Both vertical faces passing through central longitudinal girder web (Elevation, Detail 2)")
           ("role" . "Short (1000 mm each side) staggered horizontal through-dowel at central girder"))
    ("c5"  ("dia" . 12) ("legs" . 2) ("nos" . "2L @ 125 C/C") ("spacing" . "125 C/C") ("shape" . "Closed 2L vertical stirrup")
           ("location" . "Clear End Cross Girder bays between precast L-girder webs (Elevation & Section A-A)")
           ("role" . "Primary 2-legged vertical shear & jacking-force stirrup"))
    ("c5a" ("dia" . 12) ("legs" . 2) ("nos" . "2LEGGED 12-DIA STIRRUP") ("spacing" . "2LEGGED 12-DIA STIRRUP") ("shape" . "Closed 2L stirrup")
           ("location" . "Embedded inside outer & central precast girder end-blocks flanking dowel cage (Details 1 & 2)")
           ("role" . "End-block dowel-confinement vertical stirrup"))
    ("c6"  ("dia" . 10) ("nos" . "300 C/C STAGGERED") ("spacing" . "300 C/C HORIZONTALLY STAGGERED") ("shape" . "180-deg cross-tie link")
           ("location" . "Through End Cross Girder web tying alternate horizontal face bars c4..c4c (Section A-A)")
           ("role" . "Horizontal cross-tie anti-buckling & web-splitting confinement link"))
    ("m2"  ("dia" . 8)  ("nos" . "2 LAYERS AT EACH JACK") ("spacing" . "65 C/C BOTH WAYS (2 LAYERS)") ("shape" . "325 x 325 serpentine MS S250 mesh")
           ("location" . "Soffit of End Cross Girder at both hydraulic jacking points (20mm & 100mm from outer face — Elevation, Detail m2, Note 4)")
           ("role" . "Local bearing/jacking bursting & spalling mild-steel S250 reinforcement mesh"))))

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

(defun dl-leader-bm (cx cy r lbl tx ty / dx dy d sx sy)
  (dl-bm cx cy r lbl)
  (setq dx (- tx cx) dy (- ty cy) d (sqrt (+ (* dx dx) (* dy dy))))
  (if (> d (+ r 0.2))
    (progn
      (setq sx (+ cx (* r (/ dx d))) sy (+ cy (* r (/ dy d))))
      (dl-line "BAR_LABELS" sx sy tx ty)
      (dl-arrow "BAR_LABELS" sx sy tx ty 1.60 0.55)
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
;; 3. VIEW 1: ELEVATION SHOWING REINF. IN END CROSS GIRDER (SCALE 1:40)
;; ============================================================================
(defun dl-draw-precast-endblock-elev (xg ytop ybot / xf1 xf2 xw1 xw2)
  ;; Precast L-Girder End Block @ 1:40: Top Flange = 1000mm (25.0mm), End Web = 900mm (22.5mm)
  (setq xf1 (- xg 12.50) xf2 (+ xg 12.50)
        xw1 (- xg 11.24) xw2 (+ xg 11.24))
  (dl-rect "CONCRETE" xw1 ybot xw2 (- ytop 3.8))
  (dl-line "CONCRETE" xw1 (+ ybot 4.6) xw2 (+ ybot 4.6))
  (dl-line "CONCRETE" xf1 ytop xf2 ytop)
  (dl-line "CONCRETE" xf1 ytop xf1 (- ytop 3.8))
  (dl-line "CONCRETE" xf2 ytop xf2 (- ytop 3.8))
  (dl-line "CONCRETE" xf1 (- ytop 3.8) xw1 (- ytop 3.8))
  (dl-line "CONCRETE" xf2 (- ytop 3.8) xw2 (- ytop 3.8))
  ;; Embedded vertical T-head anchorage ticks inside end-block
  (foreach tx (list (- xg 6.5) (+ xg 6.5))
    (dl-line "CONCRETE" tx (+ ybot 5.8) tx (+ ybot 7.8))
    (dl-line "CONCRETE" (- tx 0.9) (+ ybot 5.8) (+ tx 0.9) (+ ybot 5.8))
    (dl-line "CONCRETE" tx (- ytop 6.8) tx (- ytop 4.6))
    (dl-line "CONCRETE" (- tx 0.9) (- ytop 4.6) (+ tx 0.9) (- ytop 4.6))
  )
  ;; Cross-hatched side strips matching reference PDF precast interface
  (dl-line "HATCH" (+ xw1 1.45) (+ ybot 4.6) (+ xw1 1.45) (- ytop 3.8))
  (dl-line "HATCH" (- xw2 1.45) (+ ybot 4.6) (- xw2 1.45) (- ytop 3.8))
  (dl-hatch-strip-x "HATCH" xw1 (+ ybot 4.6) (+ xw1 1.45) (- ytop 3.8) 2.2)
  (dl-hatch-strip-x "HATCH" (- xw2 1.45) (+ ybot 4.6) xw2 (- ytop 3.8) 2.2)
)

(defun dl-draw-jack-arrow (xj ysof / mx)
  ;; Solid filled hydraulic jack upward arrow + solid filled stem
  (dl-solid3 "BEARING_STOPPER" xj ysof (- xj 1.65) (- ysof 6.7) (+ xj 1.65) (- ysof 6.7))
  (dl-solid3 "BEARING_STOPPER" (- xj 0.72) (- ysof 12.9) (+ xj 0.72) (- ysof 12.9) (- xj 0.72) (- ysof 6.7))
  (dl-solid3 "BEARING_STOPPER" (+ xj 0.72) (- ysof 12.9) (+ xj 0.72) (- ysof 6.7)  (- xj 0.72) (- ysof 6.7))
  ;; m2 jacking mesh (325 mm = 8.12 mm @ 1:40, explicit 2 layers with 8-dia bar dots at 20mm & 100mm)
  (dl-line "REBAR_MESH" (- xj 4.10) (+ ysof 0.55) (+ xj 4.10) (+ ysof 0.55))
  (dl-line "REBAR_MESH" (- xj 4.10) (+ ysof 2.45) (+ xj 4.10) (+ ysof 2.45))
  (foreach mx (list (- xj 3.25) (- xj 1.62) xj (+ xj 1.62) (+ xj 3.25))
    (dl-dot-on "REBAR_MESH" mx (+ ysof 0.88) 0.34)
    (dl-dot-on "REBAR_MESH" mx (+ ysof 2.12) 0.34)
  )
)

(defun dl-draw-elevation ( / xl xm xr)
  ;; Scale 1:40 -> 8400 mm = 210.00 mm (57.02 .. 267.02, C/L = 162.02)
  ;; 3 Girders @ 3000 mm = 75.00 mm -> 87.02, 162.02, 237.02
  (setq xl 57.02 xm 162.02 xr 267.02)

  ;; Deck Slab Cambered Profile + Left/Right Crash Barriers
  (dl-poly "CONCRETE" (list (list xl 533.02) (list xm 535.64) (list xr 533.02)) nil)
  (dl-poly "CONCRETE" (list (list xl 528.80) (list xm 531.42) (list xr 528.80)) nil)
  (dl-line "CONCRETE" xl 522.99 75.78 523.45)
  (dl-line "CONCRETE" 248.26 523.45 xr 522.99)
  (dl-line "CONCRETE" xl 522.99 xl 533.02)
  (dl-line "CONCRETE" xr 522.99 xr 533.02)

  ;; Left & Right Crash Barriers
  (dl-poly "CONCRETE"
    '((57.02 533.02) (58.25 557.40) (62.65 557.40) (63.71 545.30) (68.28 535.22) (68.28 533.30))
    nil
  )
  (dl-poly "CONCRETE"
    '((267.02 533.02) (265.79 557.40) (261.39 557.40) (260.33 545.30) (255.78 535.22) (255.78 533.30))
    nil
  )

  ;; 3 Precast L-Girder End Blocks + Cross-Girder Soffit Between Webs
  (dl-draw-precast-endblock-elev  87.02 527.68 457.67)
  (dl-draw-precast-endblock-elev 162.02 529.55 459.53)
  (dl-draw-precast-endblock-elev 237.02 527.68 457.67)

  (dl-line "CONCRETE"  98.26 463.93 150.78 463.93)
  (dl-line "CONCRETE" 173.26 463.93 225.78 463.93)

  ;; Two Jack Locations + Mesh Type m2 (centered in clear bays: x=124.52 & x=199.52)
  (dl-draw-jack-arrow 124.52 463.93)
  (dl-draw-jack-arrow 199.52 463.93)

  ;; Main Top Bars c1 (32-dia) & c1a (25-dia) + Outer Cantilever Bar c2
  (dl-poly "REBAR_MAIN" '((60.45 525.5) (60.45 531.62) (162.02 534.20) (263.59 531.62) (263.59 525.5)) nil)
  (dl-poly "REBAR_MAIN" '((61.85 525.5) (61.85 530.27) (162.02 532.81) (262.19 530.27) (262.19 525.5)) nil)
  ;; c2 outer cantilever bars
  (dl-poly "REBAR_MAIN" '((59.00 529.3) (59.00 524.47) (112.02 525.78)) nil)
  (dl-poly "REBAR_MAIN" '((265.04 529.3) (265.04 524.47) (212.02 525.78)) nil)

  ;; Staggered Horizontal Side-Face / Dowel Bars c4, c4a, c4b, c4c (1000=25.0mm, 2000=50.0mm @ 1:40)
  (dl-line "REBAR_WEB_SKIN"  76.88 494.20 149.52 494.20)
  (dl-line "REBAR_WEB_SKIN" 124.52 494.71 199.52 494.71)
  (dl-line "REBAR_WEB_SKIN" 174.52 494.20 247.16 494.20)

  (dl-line "REBAR_WEB_SKIN"  76.88 477.60 124.52 477.60)
  (dl-line "REBAR_WEB_SKIN"  99.52 478.11 224.52 478.11)
  (dl-line "REBAR_WEB_SKIN" 199.52 477.60 247.16 477.60)

  ;; Bottom Tensile Dowels c3 & c3a
  (dl-poly "REBAR_MAIN" '((77.50 479.0) (77.50 466.01) (149.52 466.01)) nil)
  (dl-line "REBAR_MAIN"  78.60 467.57 149.52 467.57)
  (dl-poly "REBAR_MAIN" '((246.54 479.0) (246.54 466.01) (174.52 466.01)) nil)
  (dl-line "REBAR_MAIN" 174.52 467.57 245.44 467.57)

  (dl-line "REBAR_MAIN" 99.52 466.51 224.52 466.51)
  (dl-line "REBAR_MAIN" 99.52 468.08 224.52 468.08)

  ;; Vertical Stirrups c5 in clear bays + Stirrup range lines at y=517.52
  (dl-line "REBAR_STIRRUP" 137.84 466.01 137.84 533.5)
  (dl-line "REBAR_STIRRUP" 216.92 466.01 216.92 533.5)
  (foreach sx '(81.15 94.45 156.59 167.22 230.34 242.32)
    (dl-line "REBAR_STIRRUP" sx 467.5 sx 526.0)
  )

  (dl-line "BAR_LABELS" 102.02 517.52 147.02 517.52)
  (dl-arrow "BAR_LABELS" 106.0 517.52 102.02 517.52 1.6 0.52)
  (dl-arrow "BAR_LABELS" 143.0 517.52 147.02 517.52 1.6 0.52)
  (dl-circle "BAR_LABELS" 137.84 517.52 0.75)

  (dl-line "BAR_LABELS" 177.02 517.52 222.02 517.52)
  (dl-arrow "BAR_LABELS" 181.0 517.52 177.02 517.52 1.6 0.52)
  (dl-arrow "BAR_LABELS" 218.0 517.52 222.02 517.52 1.6 0.52)
  (dl-circle "BAR_LABELS" 216.92 517.52 0.75)

  ;; Bar-Mark Callouts on BAR_LABELS
  (dl-bm 72.75 549.59 3.05 "c4")
  (dl-poly "BAR_LABELS" '((75.80 549.59) (81.15 549.59) (81.15 494.20)) nil)
  (dl-circle "BAR_LABELS" 81.15 494.20 0.75)

  (dl-bm 105.26 549.59 3.20 "c4a")
  (dl-poly "BAR_LABELS" '((102.06 549.59) (94.45 549.59) (94.45 477.60)) nil)
  (dl-circle "BAR_LABELS" 94.45 477.60 0.75)

  (dl-bm 141.33 546.76 3.05 "c5")
  (dl-poly "BAR_LABELS" '((138.28 546.76) (133.86 546.76) (133.86 517.52)) nil)

  (dl-bm 156.61 552.85 3.20 "c4c")
  (dl-line "BAR_LABELS" 156.61 549.65 156.61 494.71)
  (dl-circle "BAR_LABELS" 156.61 494.71 0.75)

  (dl-bm 167.24 552.98 3.20 "c4b")
  (dl-line "BAR_LABELS" 167.24 549.78 167.24 478.11)
  (dl-circle "BAR_LABELS" 167.24 478.11 0.75)

  (dl-bm 177.99 556.96 3.00 "c1")
  (dl-poly "BAR_LABELS" '((180.99 556.96) (185.46 556.96) (185.46 533.6)) nil)

  (dl-bm 175.11 549.68 3.15 "c1a")
  (dl-poly "BAR_LABELS" '((178.26 549.68) (182.50 549.68) (182.50 532.2)) nil)

  (dl-bm 196.41 546.76 3.05 "c5")
  (dl-poly "BAR_LABELS" '((199.46 546.76) (203.83 546.76) (203.83 517.52)) nil)

  (dl-bm 219.56 549.59 3.20 "c4a")
  (dl-poly "BAR_LABELS" '((222.76 549.59) (230.34 549.59) (230.34 477.60)) nil)
  (dl-circle "BAR_LABELS" 230.34 477.60 0.75)

  (dl-bm 250.76 549.59 3.05 "c4")
  (dl-poly "BAR_LABELS" '((247.71 549.59) (242.32 549.59) (242.32 494.20)) nil)
  (dl-circle "BAR_LABELS" 242.32 494.20 0.75)

  (dl-leader-bm  60.18 518.10 3.05 "c2"  66.38 524.65)
  (dl-leader-bm 263.93 518.10 3.05 "c2" 257.68 524.65)

  (dl-bm 73.51 448.12 3.05 "c3")
  (dl-poly "BAR_LABELS" '((76.56 448.12) (83.02 448.12) (83.02 466.01)) nil)
  (dl-line "BAR_LABELS" 80.22 448.12 80.22 467.57)

  (dl-bm 150.09 449.52 3.20 "c3a")
  (dl-poly "BAR_LABELS" '((153.29 449.52) (158.83 449.52) (158.83 466.51)) nil)
  (dl-line "BAR_LABELS" 155.53 449.52 155.53 468.08)

  (dl-bm 250.59 448.12 3.05 "c3")
  (dl-poly "BAR_LABELS" '((247.54 448.12) (241.05 448.12) (241.05 466.01)) nil)
  (dl-line "BAR_LABELS" 243.84 448.12 243.84 467.57)

  ;; Thin solid chamfered Detail Callout Boxes "1" & "2" + Section Cut A-A
  (dl-chamfer-box "TEXT_LABELS"  70.44 452.20 104.22 537.50 1.8)
  (dl-poly "TEXT_LABELS" '((70.44 459.99) (65.0 458.00) (63.2 458.00)) nil)
  (dl-text "TEXT_LABELS" 57.5 456.8 3.35 "\"1\"" 0.0 0 0 0.86)

  (dl-chamfer-box "TEXT_LABELS" 145.67 445.73 177.29 535.20 1.8)
  (dl-poly "TEXT_LABELS" '((154.69 445.73) (154.69 439.76)) nil)
  (dl-text "TEXT_LABELS" 151.6 435.5 3.35 "\"2\"" 0.0 0 0 0.86)

  ;; Section A-A cut marker
  (dl-line "SECTION_CENTER" 192.24 549.44 192.24 558.88)
  (dl-solid3 "SECTION_CENTER" 192.24 558.88 192.24 554.60 188.04 556.74)
  (dl-text "SECTION_CENTER" 186.2 550.2 3.70 "A" 0.0 0 0 0.88)

  (dl-line "SECTION_CENTER" 192.24 440.73 192.24 450.21)
  (dl-solid3 "SECTION_CENTER" 192.24 440.73 192.24 445.01 188.04 442.87)
  (dl-text "SECTION_CENTER" 186.2 444.8 3.70 "A" 0.0 0 0 0.88)

  ;; Native 1:40 Dimensions: 1000 (25.00mm) & 2000 (50.00mm)
  (dl-dim-h "GFC_DIM_40" 124.52 149.52 494.71 494.71 497.20 "")
  (dl-dim-h "GFC_DIM_40" 174.52 199.52 494.71 494.71 497.20 "")
  (dl-dim-h "GFC_DIM_40"  99.52 124.52 477.60 477.60 480.20 "")
  (dl-dim-h "GFC_DIM_40" 199.52 224.52 477.60 477.60 480.20 "")
  (dl-dim-h "GFC_DIM_40"  99.52 149.52 466.01 466.01 470.30 "")
  (dl-dim-h "GFC_DIM_40" 174.52 224.52 466.01 466.01 470.30 "")

  ;; Reference S08 has NO scale subtitle under Elevation
  (dl-title-ul2 163.34 420.55 4.80 "ELEVATION SHOWING REINF. IN" "END CROSS GIRDER" "")
)


;; ============================================================================
;; 4. VIEW 2: SECTION A-A (SCALE 1:25) — CROSS SECTION OF END CROSS GIRDER
;; ============================================================================
(defun dl-draw-section-aa ( / x0 xw1 xw2 xs ytop yend ysof ybot dy)
  ;; Scale 1:25 -> Web 300 mm = 12.00 mm (384.05..396.05), End Deck 400 mm = 16.00 mm
  (setq x0   362.84
        xw1  384.05
        xw2  396.05
        xs   417.70
        ytop 543.39
        yend 527.39
        ysof 534.20
        ybot 443.74)

  ;; Concrete outline
  (dl-line "CONCRETE" x0 ytop xs ytop)
  (dl-line "CONCRETE" x0 yend x0 ytop)
  (dl-line "CONCRETE" x0 yend xw1 yend)
  (dl-line "CONCRETE" xw1 ybot xw1 yend)
  (dl-line "CONCRETE" xw1 ybot xw2 ybot)
  (dl-line "CONCRETE" xw2 ybot xw2 ysof)
  (dl-line "CONCRETE" xw2 ysof xs ysof)
  (dl-break-v xs 532.0 545.2)

  ;; Closed 2-legged vertical stirrup c5 (REBAR_STIRRUP Magenta)
  (dl-rect "REBAR_STIRRUP" 386.08 445.73 394.02 541.40)

  ;; 32-dia Top & Bottom Spacer Bars (@1000 C/C)
  (dl-rect "BEARING_STOPPER" 386.08 539.83 394.02 540.47)
  (dl-rect "BEARING_STOPPER" 386.08 446.66 394.02 447.29)

  ;; Top Main Bars c1 (4x32-dia upper) & c1a (4x25-dia lower)
  (foreach bx '(386.9 388.9 391.2 393.2)
    (dl-dot bx 540.95 0.52)
    (dl-dot bx 539.25 0.45)
  )

  ;; FIXED PARITY: Bottom Main Bars c3 (2X3 NOS) + c3a (2X3 NOS) = 3 BARS PER LAYER IN 2 LAYERS!
  (foreach bx '(387.1 390.05 393.0)
    (dl-dot bx 447.85 0.48)
    (dl-dot bx 446.15 0.48)
  )

  ;; Side-Face Horizontal Web Bars c4/c4a + c4b/c4c B/F + Staggered Links c6
  (setq dy 453.05)
  (while (<= dy 530.5)
    (dl-dot 386.75 dy 0.38)
    (dl-dot 393.35 dy 0.38)
    (setq dy (+ dy 7.70))
  )
  ;; Representative c6 horizontal cross-tie link at y=486.75
  (dl-line "REBAR_STIRRUP" 386.3 486.75 393.8 486.75)

  ;; Deck Slab Overhang Rebar + transverse d6/d6a/d1/d3 dots matching reference
  (dl-poly "REBAR_HIDDEN" '((364.8 531.0) (364.8 541.4) (417.0 541.4)) nil)
  (dl-line "REBAR_HIDDEN" 396.05 536.19 417.0 536.19)
  (dl-poly "REBAR_HIDDEN" '((388.0 535.1) (364.8 535.1) (364.8 529.2) (384.0 529.2)) nil)
  (foreach dx '(366.8 371.6 376.4 381.2)
    (dl-dot dx 541.9 0.40)
    (dl-dot dx 528.8 0.40)
  )
  (foreach dx '(401.5 408.5 415.0)
    (dl-dot dx 541.9 0.36)
    (dl-dot dx 535.7 0.36)
  )

  ;; Annotations & Callouts
  (dl-text "TEXT_LABELS" 346.0 558.2 2.25 "DECK SLAB"     0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" 346.0 554.8 2.25 "REINFORCEMENT" 0.0 0 0 0.82)
  (dl-poly "TEXT_LABELS" '((366.5 558.5) (372.32 558.5) (372.32 536.2)) nil)

  (dl-text "TEXT_LABELS" 394.5 569.8 2.25 "32%%c SPACER" 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" 394.5 566.4 2.25 "BAR, SPACING" 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" 394.5 563.0 2.25 "@1000C/C"     0.0 0 0 0.82)
  (dl-poly "TEXT_LABELS" '((393.8 569.98) (388.58 569.98) (388.58 540.47)) nil)

  (dl-bm 403.46 554.29 3.00 "c1")
  (dl-poly "BAR_LABELS" '((400.46 554.29) (391.2 554.29) (391.2 540.95)) nil)

  (dl-bm 408.75 547.65 3.15 "c1a")
  (dl-poly "BAR_LABELS" '((405.60 547.65) (393.2 547.65) (393.2 539.25)) nil)

  (dl-bm 376.07 500.74 2.95 "c5")
  (dl-line "BAR_LABELS" 379.02 500.74 386.08 500.74)
  (dl-arrow "BAR_LABELS" 382.5 500.74 386.08 500.74 1.5 0.50)

  (dl-bm 376.07 484.95 2.95 "c6")
  (dl-poly "BAR_LABELS" '((379.02 484.95) (388.70 484.95) (388.70 486.75)) nil)

  ;; FIXED: Right vertical range bracket with 90-deg rotated (c4) / (c4a) + (c4b) B/F + diagonal arrow!
  (dl-line "TEXT_LABELS" 394.25 530.50 406.95 530.50)
  (dl-line "TEXT_LABELS" 394.25 453.05 406.95 453.05)
  (dl-line "TEXT_LABELS" 405.72 453.05 405.72 530.50)
  (dl-arrow "TEXT_LABELS" 405.72 457.5 405.72 453.05 1.7 0.54)
  (dl-arrow "TEXT_LABELS" 405.72 526.0 405.72 530.50 1.7 0.54)
  (dl-line "BAR_LABELS" 398.2 495.5 393.35 491.55)
  (dl-arrow "BAR_LABELS" 396.5 494.1 393.35 491.55 1.4 0.46)

  (dl-bm-rot 401.8 475.5 2.85 "c4"  90.0)
  (dl-text "BAR_LABELS" 401.8 481.2 2.20 "/" 90.0 1 2 0.82)
  (dl-bm-rot 401.8 487.0 3.05 "c4a" 90.0)
  (dl-text "BAR_LABELS" 401.8 492.8 2.20 "+" 90.0 1 2 0.82)
  (dl-bm-rot 401.8 498.6 3.05 "c4b" 90.0)
  (dl-text "TEXT_LABELS" 408.8 487.0 2.35 "B/F" 90.0 1 2 0.84)

  ;; Bottom Spacer & c3 + c3a (IN 2 LAYERS)
  (dl-text "TEXT_LABELS" 348.5 447.6 2.25 "32%%c SPACER" 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" 348.5 444.2 2.25 "BAR, SPACING" 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" 348.5 440.8 2.25 "@1000C/C"     0.0 0 0 0.82)
  (dl-line "TEXT_LABELS" 375.5 446.96 386.08 446.96)

  (dl-bm 405.49 439.57 2.95 "c3")
  (dl-text "BAR_LABELS" 411.5 439.57 2.15 "+" 0.0 1 2 0.82)
  (dl-bm 418.20 439.57 3.15 "c3a")
  (dl-text "TEXT_LABELS" 411.8 434.0 2.15 "(IN 2 LAYERS)" 0.0 1 0 0.82)
  (dl-poly "BAR_LABELS" '((402.54 439.57) (390.05 439.57) (390.05 446.15)) nil)
  (dl-line "BAR_LABELS" 398.9 449.03 393.0 447.85)
  (dl-line "BAR_LABELS" 398.9 449.03 398.9 439.57)

  (dl-title-ul2 395.19 419.65 4.80 "SECTION A-A" "" "(SCALE 1:25)")
)


;; ============================================================================
;; 5. VIEW 3 & VIEW 4: DETAIL "1" & DETAIL "2" (SCALE 1:30 — DOWEL BARS)
;; ============================================================================
(defun dl-draw-detail-1 ( / xw1 xw2 x-500 x-1000 x-2000)
  ;; Exact A1 reference coordinates matching RF DETAILS OF END CROSS GIRDER.pdf
  (setq xw1    59.90
        xw2    93.26
        x-500  109.89
        x-1000 123.19
        x-2000 156.54)

  ;; Precast Outer Longitudinal Girder End-Block Concrete + Deck Flange & Cross-Girder Soffit
  (dl-rect "CONCRETE" xw1 289.99 xw2 361.82)
  (dl-line "CONCRETE" 34.00 361.40 112.00 362.90)
  (dl-line "CONCRETE" 63.25 282.00 63.25 289.99)
  (dl-line "CONCRETE" 89.90 282.00 89.90 289.99)
  (dl-line "CONCRETE" 63.25 282.00 89.90 282.00)
  (dl-line "CONCRETE" xw2   291.20 156.54 293.35)
  (dl-line "HATCH" 61.60 289.99 61.60 361.50)
  (dl-line "HATCH" 91.52 289.99 91.52 361.80)
  (dl-hatch-strip-x "HATCH" xw1 289.99 61.60 361.50 2.6)
  (dl-hatch-strip-x "HATCH" 91.52 289.99 xw2 361.80 2.6)

  ;; Stirrups c5a embedded in end block (left & right legs)
  (dl-line "REBAR_STIRRUP" 61.81 292.61 61.81 371.81)
  (dl-line "REBAR_STIRRUP" 91.21 292.78 91.21 372.02)
  (dl-dot 61.81 371.81 0.45)
  (dl-dot 91.21 372.02 0.45)

  ;; Top cantilever bar c2 (projects 500 mm past xw2 -> x-500)
  (dl-poly "REBAR_MAIN" (list (list 34.25 352.5) (list 34.25 360.34) (list x-500 362.24)) nil)

  ;; Horizontal U-dowel bars c4 (2000 mm) & c4a (1000 mm)
  (dl-poly "REBAR_WEB_SKIN"
    (list (list x-2000 333.50) (list 91.52 330.88) (list 65.06 330.88) (list 65.06 329.8))
    nil
  )
  (dl-poly "REBAR_WEB_SKIN"
    (list (list x-1000 314.28) (list 91.52 312.97) (list 65.06 312.97) (list 65.06 311.9))
    nil
  )
  (dl-line "BAR_LABELS" 69.21 297.78 69.21 380.61)
  (dl-line "BAR_LABELS" 82.08 297.78 82.08 380.57)
  (dl-circle "BAR_LABELS" 69.21 330.88 0.90)
  (dl-circle "BAR_LABELS" 82.08 312.97 0.90)

  ;; Bottom tensile dowel c3 (IN 2 LAYERS — 2000 mm projection)
  (dl-poly "REBAR_MAIN" (list (list 61.21 301.3) (list 61.21 292.82) (list 91.56 292.87) (list x-2000 295.02)) nil)
  (dl-poly "REBAR_MAIN" (list (list 62.06 300.5) (list 62.06 294.22) (list 91.52 294.31) (list x-2000 296.46)) nil)

  ;; Callouts on BAR_LABELS
  (dl-bm 62.29 380.81 3.00 "c4")
  (dl-line "BAR_LABELS" 65.29 380.81 69.21 380.81)

  (dl-bm 89.60 380.89 3.15 "c4a")
  (dl-line "BAR_LABELS" 82.08 380.89 86.45 380.89)

  (dl-bm 29.02 351.73 3.00 "c2")
  (dl-poly "BAR_LABELS" '((32.02 351.73) (36.24 351.73) (36.24 360.40)) nil)

  (dl-bm 47.82 347.68 3.15 "c5a")
  (dl-line "BAR_LABELS" 50.97 347.68 61.81 347.68)

  (dl-bm 105.39 347.68 3.15 "c5a")
  (dl-line "BAR_LABELS" 91.21 347.68 102.24 347.68)

  (dl-bm 64.71 268.99 3.00 "c3")
  (dl-text "TEXT_LABELS" 64.7 263.2 2.15 "(IN 2 LAYERS)" 0.0 1 0 0.82)
  (dl-poly "BAR_LABELS" '((67.71 268.99) (76.28 268.99) (76.28 292.85)) nil)
  (dl-line "BAR_LABELS" 72.60 268.99 72.60 294.26)

  (dl-text "TEXT_LABELS" 90.0 272.2 2.15 "LONGITUDINAL GIRDER" 0.0 0 0 0.82)
  (dl-poly "TEXT_LABELS" '((89.2 273.0) (83.10 273.0) (83.10 282.00)) nil)

  ;; Native 1:30 Dimensions: 500, 2000, 1000, 2000
  (dl-dim-h "GFC_DIM_30" xw2 x-500  361.82 362.24 366.98 "500")
  (dl-dim-h "GFC_DIM_30" xw2 x-2000 330.88 333.50 338.11 "2000")
  (dl-dim-h "GFC_DIM_30" xw2 x-1000 312.97 314.28 318.26 "1000")
  (dl-dim-h "GFC_DIM_30" xw2 x-2000 292.87 295.02 287.15 "2000")

  (dl-title-ul2 78.96 251.30 4.80 "DETAIL \"1\"" "" "(SCALE 1:30)")
  (dl-text "TEXT_LABELS" 78.96 242.2 2.25 "(DETAIL OF DOWEL BARS" 0.0 1 0 0.82)
  (dl-text "TEXT_LABELS" 78.96 238.4 2.25 "FOR END CROSS GIRDER)" 0.0 1 0 0.82)
)

(defun dl-draw-detail-2 ( / xw1 xw2 xl-1000 xr-1000 xl-2000 xr-2000)
  ;; Exact A1 reference coordinates matching RF DETAILS OF END CROSS GIRDER.pdf
  (setq xw1     297.43
        xw2     330.78
        xl-1000 267.50
        xr-1000 360.46
        xl-2000 234.05
        xr-2000 394.11)

  ;; Precast Central Girder Concrete + Top Flange & Cross-Girder Soffit
  (dl-rect "CONCRETE" xw1 289.90 xw2 360.00)
  (dl-rect "CONCRETE" 300.77 281.69 327.44 289.90)
  (dl-line "CONCRETE" 282.0 360.00 346.0 360.00)
  (dl-line "CONCRETE" xl-2000 289.20 xw1 291.30)
  (dl-line "CONCRETE" xw2 291.30 xr-2000 291.30)
  (dl-line "HATCH" 299.08 289.90 299.08 360.00)
  (dl-line "HATCH" 329.09 289.90 329.09 360.00)
  (dl-hatch-strip-x "HATCH" xw1 289.90 299.08 360.00 2.6)
  (dl-hatch-strip-x "HATCH" 329.09 289.90 xw2 360.00 2.6)

  ;; Stirrups c5a (left & right)
  (dl-line "REBAR_STIRRUP" 299.33 292.61 299.33 371.81)
  (dl-line "REBAR_STIRRUP" 328.73 292.78 328.73 372.02)
  (dl-dot 299.33 371.81 0.45)
  (dl-dot 328.73 372.02 0.45)

  ;; Upper Through-Dowels c4c (1000+1000) & Lower Through-Dowels c4b (2000+2000) with exact camber
  (dl-poly "REBAR_WEB_SKIN" (list (list xl-1000 328.29) (list 299.08 329.35) (list 329.09 329.35) (list xr-1000 329.35)) nil)
  (dl-poly "REBAR_WEB_SKIN" (list (list xl-2000 311.83) (list 299.08 313.99) (list 329.09 313.99) (list xr-2000 313.99)) nil)

  (dl-line "BAR_LABELS" 306.74 297.78 306.74 377.73)
  (dl-line "BAR_LABELS" 319.61 297.78 319.61 377.90)
  (dl-circle "BAR_LABELS" 306.74 329.35 0.90)
  (dl-circle "BAR_LABELS" 319.61 313.99 0.90)

  ;; Bottom Through-Dowels c3a (IN 2 LAYERS — 2000 left + 2000 right)
  (dl-poly "REBAR_MAIN" (list (list xl-2000 290.88) (list 299.08 293.04) (list 329.09 292.99) (list xr-2000 292.99)) nil)
  (dl-poly "REBAR_MAIN" (list (list xl-2000 292.32) (list 299.08 294.47) (list 329.09 294.43) (list xr-2000 294.43)) nil)

  ;; Callouts on BAR_LABELS
  (dl-bm 306.74 381.00 3.15 "c4c")
  (dl-bm 319.61 381.15 3.15 "c4b")

  (dl-bm 285.35 347.68 3.15 "c5a")
  (dl-line "BAR_LABELS" 288.50 347.68 299.33 347.68)

  (dl-bm 342.92 347.68 3.15 "c5a")
  (dl-line "BAR_LABELS" 328.73 347.68 339.77 347.68)

  (dl-bm 305.75 270.77 3.15 "c3a")
  (dl-text "TEXT_LABELS" 308.5 265.0 2.15 "(IN 2 LAYERS)" 0.0 1 0 0.82)
  (dl-poly "BAR_LABELS" '((308.90 270.77) (319.31 270.77) (319.31 293.00)) nil)
  (dl-line "BAR_LABELS" 314.91 270.77 314.91 294.45)

  ;; Native 1:30 Dimensions: 1000+1000 & 2000+2000 (upper & bottom)
  (dl-dim-h "GFC_DIM_30" xl-1000 xw1 328.29 329.35 334.20 "1000")
  (dl-dim-h "GFC_DIM_30" xw2 xr-1000 329.35 329.35 333.75 "1000")
  (dl-dim-h "GFC_DIM_30" xl-2000 xw1 311.83 313.99 318.64 "2000")
  (dl-dim-h "GFC_DIM_30" xw2 xr-2000 313.99 313.99 319.70 "2000")
  (dl-dim-h "GFC_DIM_30" xl-2000 xw1 290.88 293.04 285.92 "2000")
  (dl-dim-h "GFC_DIM_30" xw2 xr-2000 292.99 292.99 285.75 "2000")

  (dl-title-ul2 312.89 251.30 4.80 "DETAIL \"2\"" "" "(SCALE 1:30)")
  (dl-text "TEXT_LABELS" 312.89 242.2 2.25 "(DETAIL OF DOWEL BARS" 0.0 1 0 0.82)
  (dl-text "TEXT_LABELS" 312.89 238.4 2.25 "FOR END CROSS GIRDER)" 0.0 1 0 0.82)
)


;; ============================================================================
;; 6. VIEW 5: DETAIL OF 8-DIA MESH TYPE 'm2' (SCALE-1:10 — TRUE SERPENTINE MESH)
;; ============================================================================
(defun dl-draw-mesh-m2 ( / x0 y0 x1 x2 x3 x4 x5 x6 y1 y2 y3 y4 y5 y6 r)
  ;; Scale 1:10 -> 325 mm = 32.51 mm (128.27..160.78 x 128.68..161.18), pitch 65 mm = 6.50 mm, bend r = 3.25 mm
  (setq x0 128.27 y0 128.68
        x1 131.53 x2 138.05 x3 144.52 x4 151.04 x5 157.56 x6 160.78
        y1 131.89 y2 138.41 y3 144.93 y4 151.41 y5 157.92 y6 161.18
        r  3.25)

  ;; 1. Outer filleted 325 x 325 perimeter loop + bottom-left corner anchorage hooks
  (dl-line "REBAR_MESH" (+ x0 0.8) y0 (- x6 0.8) y0)
  (dl-line "REBAR_MESH" x6 (+ y0 0.8) x6 (- y6 0.8))
  (dl-line "REBAR_MESH" (+ x0 0.8) y6 (- x6 0.8) y6)
  (dl-line "REBAR_MESH" x0 (+ y0 0.8) x0 (- y6 0.8))
  (dl-arc  "REBAR_MESH" (+ x0 0.8) (+ y0 0.8) 0.8 180.0 270.0)
  (dl-arc  "REBAR_MESH" (- x6 0.8) (+ y0 0.8) 0.8 270.0 360.0)
  (dl-arc  "REBAR_MESH" (- x6 0.8) (- y6 0.8) 0.8   0.0  90.0)
  (dl-arc  "REBAR_MESH" (+ x0 0.8) (- y6 0.8) 0.8  90.0 180.0)
  ;; Bottom-left overlap hooks matching reference PDF
  (dl-line "REBAR_MESH" (+ x0 2.0) y0 (+ x0 2.0) (+ y0 2.2))
  (dl-line "REBAR_MESH" x0 (+ y0 2.0) (+ x0 2.2) (+ y0 2.0))

  ;; 2. Vertical Serpentine Bar (x1..x5 with alternating 180-deg U-turns at top y5 and bottom y1!)
  (dl-line "REBAR_MESH" x1 y1 x1 (- y6 0.8))
  (dl-line "REBAR_MESH" x2 y1 x2 (- y5 r))
  (dl-line "REBAR_MESH" x3 (+ y1 r) x3 (- y5 r))
  (dl-line "REBAR_MESH" x4 (+ y1 r) x4 (- y5 r))
  (dl-line "REBAR_MESH" x5 (+ y0 0.8) x5 (- y5 r))
  ;; Semicircular 180-deg bends for vertical serpentine: top (x1-x2, x3-x4) & bottom (x2-x3, x4-x5)
  (dl-arc "REBAR_MESH" (* 0.5 (+ x1 x2)) (- y5 r) r   0.0 180.0)
  (dl-arc "REBAR_MESH" (* 0.5 (+ x2 x3)) (+ y1 r) r 180.0 360.0)
  (dl-arc "REBAR_MESH" (* 0.5 (+ x3 x4)) (- y5 r) r   0.0 180.0)
  (dl-arc "REBAR_MESH" (* 0.5 (+ x4 x5)) (+ y1 r) r 180.0 360.0)

  ;; 3. Horizontal Serpentine Bar (y1..y5 with alternating 180-deg U-turns at right x5 and left x1!)
  (dl-line "REBAR_MESH" (+ x0 0.8) y1 (- x5 r) y1)
  (dl-line "REBAR_MESH" (+ x1 r)   y2 (- x5 r) y2)
  (dl-line "REBAR_MESH" (+ x1 r)   y3 (- x5 r) y3)
  (dl-line "REBAR_MESH" (+ x1 r)   y4 (- x5 r) y4)
  (dl-line "REBAR_MESH" (+ x1 r)   y5 (- x6 0.8) y5)
  ;; Semicircular 180-deg bends for horizontal serpentine: right (y1-y2, y3-y4) & left (y2-y3, y4-y5)
  (dl-arc "REBAR_MESH" (- x5 r) (* 0.5 (+ y1 y2)) r 270.0 450.0)
  (dl-arc "REBAR_MESH" (+ x1 r) (* 0.5 (+ y2 y3)) r  90.0 270.0)
  (dl-arc "REBAR_MESH" (- x5 r) (* 0.5 (+ y3 y4)) r 270.0 450.0)
  (dl-arc "REBAR_MESH" (+ x1 r) (* 0.5 (+ y4 y5)) r  90.0 270.0)

  ;; Native 1:10 Overall Dimensions (325 horizontal @ y=179.5 & 325 vertical @ x=110.15)
  (dl-dim-h "GFC_DIM_10" x0 x6 y6 y6 179.50 "325")
  (dl-dim-v "GFC_DIM_10" y0 y6 x0 x0 110.15 "325")

  ;; Aligned sub-pitch chains: 65, 65, 65, 65 at y=165.92 & x=123.53 + clean 32.5 edge callouts
  (dl-dim-h "GFC_DIM_10" x1 x2 y6 y6 165.92 "")
  (dl-dim-h "GFC_DIM_10" x2 x3 y6 y6 165.92 "")
  (dl-dim-h "GFC_DIM_10" x3 x4 y6 y6 165.92 "")
  (dl-dim-h "GFC_DIM_10" x4 x5 y6 y6 165.92 "")
  (dl-dim-h "GFC_DIM_10" x0 x1 y6 y6 170.96 "32.5")
  (dl-line "DIMENSIONS" x5 y6 x5 170.5)
  (dl-line "DIMENSIONS" x6 y6 x6 170.5)
  (dl-poly "DIMENSIONS" (list (list (* 0.5 (+ x5 x6)) 169.5) (list (+ x6 4.2) 173.2) (list (+ x6 11.5) 173.2)) nil)
  (dl-text "TEXT_LABELS" (+ x6 7.8) 174.0 2.25 "32.5" 0.0 1 0 0.82)

  (dl-dim-v "GFC_DIM_10" y1 y2 x0 x0 123.53 "")
  (dl-dim-v "GFC_DIM_10" y2 y3 x0 x0 123.53 "")
  (dl-dim-v "GFC_DIM_10" y3 y4 x0 x0 123.53 "")
  (dl-dim-v "GFC_DIM_10" y4 y5 x0 x0 123.53 "")
  (dl-dim-v "GFC_DIM_10" y0 y1 x0 x0 118.49 "32.5")
  (dl-line "DIMENSIONS" x0 y5 117.6 y5)
  (dl-line "DIMENSIONS" x0 y6 117.6 y6)
  (dl-poly "DIMENSIONS" (list (list 118.91 (* 0.5 (+ y5 y6))) (list 115.23 163.3) (list 115.23 171.8)) nil)
  (dl-text "TEXT_LABELS" 114.6 167.8 2.25 "32.5" 90.0 1 0 0.82)

  (dl-title-ul2 147.45 109.20 4.65 "DETAIL OF 8%%c" "MESH TYPE 'm2'" "(SCALE-1:10)")
  (dl-text "TEXT_LABELS" 147.45 92.2 2.20 "(IN TWO LAYERS AT JACK LOCATION)" 0.0 1 0 0.82)
)


;; ============================================================================
;; 7. SCHEDULE OF BEAM REINFORCEMENT (c1 .. c6 — 12 ROWS WITH VECTOR SHAPES)
;; ============================================================================
(defun dl-draw-schedule ( / x0 x1 x2 x3 x4 ytop yhdr ybot)
  (setq x0   715.63
        x1   727.65
        x2   747.67
        x3   776.92
        x4   822.68
        ytop 569.73
        yhdr 560.21
        ybot 415.24)

  (dl-text "VIEW_TITLES" 769.2 572.9 3.30 "SCHEDULE OF BEAM REINFORCEMENT" 0.0 1 0 0.88)
  (dl-line "VIEW_TITLES" 720.0 571.72 818.4 571.72)

  (dl-rect "SCHEDULE_GRID" x0 ybot x4 ytop)
  (dl-line "SCHEDULE_GRID" x1 ybot x1 ytop)
  (dl-line "SCHEDULE_GRID" x2 455.49 x2 ytop)
  (dl-line "SCHEDULE_GRID" x3 ybot x3 ytop)
  (dl-line "SCHEDULE_GRID" x0 yhdr x4 yhdr)

  (dl-text "SCHEDULE_TEXT" 721.6 566.5 1.95 "BAR"           0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 721.6 563.2 1.95 "MKD."          0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 737.7 566.5 1.95 "DIA OF BAR"    0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 737.7 563.2 1.95 "(mm)"          0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 762.3 566.5 1.95 "SPACINGS/NOS." 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 762.3 563.2 1.95 "(mm)"          0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 799.8 564.8 2.05 "SHAPE"         0.0 1 2 0.84)

  (foreach yr '(550.05 539.89 526.73 513.52 501.97 489.77 478.13 466.49 455.49 442.33 431.57)
    (dl-line "SCHEDULE_GRID" x0 yr x4 yr)
  )

  ;; Row 1: c1 (550.05..560.21)
  (dl-text "BAR_LABELS"    721.6 555.13 2.15 "c1"    0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 737.7 555.13 2.10 "32"    0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 762.3 555.13 2.05 "4 NOS" 0.0 1 2 0.84)
  (dl-poly "SCHEDULE_SHAPES" '((789.9 551.8) (789.9 556.8) (809.0 556.8) (809.0 551.8)) nil)
  (dl-text "SCHEDULE_TEXT" 788.7 554.2 1.95 "300" 0.0 2 2 0.82)
  (dl-text "SCHEDULE_TEXT" 810.2 554.2 1.95 "300" 0.0 0 2 0.82)

  ;; Row 2: c1a (539.89..550.05)
  (dl-text "BAR_LABELS"    721.6 544.97 2.15 "c1a"   0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 737.7 544.97 2.10 "25"    0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 762.3 544.97 2.05 "4 NOS" 0.0 1 2 0.84)
  (dl-poly "SCHEDULE_SHAPES" '((789.9 541.6) (789.9 546.6) (809.0 546.6) (809.0 541.6)) nil)
  (dl-text "SCHEDULE_TEXT" 788.7 544.0 1.95 "300" 0.0 2 2 0.82)
  (dl-text "SCHEDULE_TEXT" 810.2 544.0 1.95 "300" 0.0 0 2 0.82)

  ;; Row 3: c2 (526.73..539.89)
  (dl-text "BAR_LABELS"    721.6 533.31 2.15 "c2"    0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 737.7 533.31 2.10 "25"    0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 762.3 533.31 2.05 "4 NOS" 0.0 1 2 0.84)
  (dl-poly "SCHEDULE_SHAPES" '((790.0 535.2) (790.0 530.2) (809.1 530.2)) nil)
  (dl-text "SCHEDULE_TEXT" 788.7 532.7 1.95 "300" 0.0 2 2 0.82)

  ;; Row 4: c3 (513.52..526.73)
  (dl-text "BAR_LABELS"    721.6 520.13 2.15 "c3"      0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 737.7 520.13 2.10 "20"      0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 762.3 520.13 2.05 "2X3 NOS" 0.0 1 2 0.84)
  (dl-poly "SCHEDULE_SHAPES" '((790.0 522.0) (790.0 517.0) (809.1 517.0)) nil)
  (dl-text "SCHEDULE_TEXT" 788.7 519.5 1.95 "500" 0.0 2 2 0.82)

  ;; Row 5: c3a (501.97..513.52)
  (dl-text "BAR_LABELS"    721.6 507.75 2.15 "c3a"     0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 737.7 507.75 2.10 "20"      0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 762.3 507.75 2.05 "2X3 NOS" 0.0 1 2 0.84)
  (dl-line "SCHEDULE_SHAPES" 785.0 508.2 806.1 508.2)

  ;; Row 6: c4 (489.77..501.97) — 300 U-hairpin dowel
  (dl-text "BAR_LABELS"    721.6 495.87 2.15 "c4"                     0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 737.7 495.87 2.10 "12"                     0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 762.3 497.90 1.95 "200 C/C"                0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 762.3 493.80 1.75 "(ALTERNATE WITH c4a)"   0.0 1 2 0.74)
  (dl-poly "SCHEDULE_SHAPES" '((808.8 499.1) (789.6 499.1) (789.6 493.3) (808.8 493.3)) nil)
  (dl-text "SCHEDULE_TEXT" 788.4 496.2 1.95 "300" 0.0 2 2 0.82)

  ;; Row 7: c4a (478.13..489.77) — 300 U-hairpin dowel
  (dl-text "BAR_LABELS"    721.6 483.95 2.15 "c4a"                   0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 737.7 483.95 2.10 "12"                    0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 762.3 485.90 1.95 "200 C/C"               0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 762.3 481.90 1.75 "(ALTERNATE WITH c4)"   0.0 1 2 0.74)
  (dl-poly "SCHEDULE_SHAPES" '((808.8 487.2) (789.6 487.2) (789.6 481.6) (808.8 481.6)) nil)
  (dl-text "SCHEDULE_TEXT" 788.4 484.4 1.95 "300" 0.0 2 2 0.82)

  ;; Row 8: c4b (466.49..478.13)
  (dl-text "BAR_LABELS"    721.6 472.31 2.15 "c4b"                    0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 737.7 472.31 2.10 "12"                     0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 762.3 474.25 1.95 "200 C/C"                0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 762.3 470.25 1.75 "(ALTERNATE WITH c4c)"   0.0 1 2 0.74)
  (dl-line "SCHEDULE_SHAPES" 789.1 472.8 810.2 472.8)

  ;; Row 9: c4c (455.49..466.49)
  (dl-text "BAR_LABELS"    721.6 460.99 2.15 "c4c"                    0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 737.7 460.99 2.10 "12"                     0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 762.3 462.90 1.95 "200 C/C"                0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 762.3 458.95 1.75 "(ALTERNATE WITH c4b)"   0.0 1 2 0.74)
  (dl-line "SCHEDULE_SHAPES" 789.1 461.5 810.2 461.5)

  ;; Row 10: c5 (442.33..455.49) — spanning cols 2+3 with twin 135-deg seismic hooks
  (dl-text "BAR_LABELS"    721.6 448.91 2.15 "c5" 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 734.0 450.8 2.00 "2L 12%%c STIRRUP" 0.0 0 2 0.82)
  (dl-text "SCHEDULE_TEXT" 734.0 447.0 2.00 "@ 125 C/C"        0.0 0 2 0.82)
  (dl-rect "SCHEDULE_SHAPES" 796.8 444.2 801.5 451.8)
  (dl-line "SCHEDULE_SHAPES" 796.8 451.8 798.2 450.4)
  (dl-line "SCHEDULE_SHAPES" 801.5 451.8 800.1 450.4)

  ;; Row 11: c5a (431.57..442.33)
  (dl-text "BAR_LABELS"    721.6 436.95 2.15 "c5a" 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 734.5 436.95 2.00 "2LEGGED 12%%c STIRRUP" 0.0 0 2 0.82)
  (dl-rect "SCHEDULE_SHAPES" 796.8 433.6 801.5 441.2)
  (dl-line "SCHEDULE_SHAPES" 796.8 441.2 798.2 439.8)
  (dl-line "SCHEDULE_SHAPES" 801.5 441.2 800.1 439.8)

  ;; Row 12: c6 (415.24..431.57) — 10-dia cross-tie link
  (dl-text "BAR_LABELS"    721.6 423.40 2.15 "c6" 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 729.2 429.2 1.85 "10%%c LINKS TIED TO"         0.0 0 2 0.78)
  (dl-text "SCHEDULE_TEXT" 729.2 425.9 1.85 "ALTERNATE HORIZONTAL BARS"   0.0 0 2 0.78)
  (dl-text "SCHEDULE_TEXT" 729.2 422.6 1.85 "@300 C/C HORIZONTALLY IN"    0.0 0 2 0.78)
  (dl-text "SCHEDULE_TEXT" 729.2 419.3 1.85 "STAGGERED MANNER"            0.0 0 2 0.78)
  (dl-line "SCHEDULE_SHAPES" 791.0 424.9 806.0 424.9)
  (dl-arc  "SCHEDULE_SHAPES" 791.0 424.0 0.90 90.0 270.0)
  (dl-arc  "SCHEDULE_SHAPES" 806.0 424.0 0.90 270.0 450.0)
  (dl-line "SCHEDULE_SHAPES" 791.0 423.1 793.5 423.1)
  (dl-line "SCHEDULE_SHAPES" 803.5 423.1 806.0 423.1)
)


;; ============================================================================
;; 8. NOTES:- (1..7) & IRC:112 TENSION / COMPRESSION ZONE LAP DIAGRAMS
;; ============================================================================
(defun dl-draw-lap-zone-diagrams (dx dy / )
  ;; Full-scale reference IRC:112 Lap Zone Diagrams (dx, dy shift from S07 master anchor)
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
  (setq xn 666.80 yn 398.95)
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
      '(0.0 "4.  MESH TYPE 'm2' SHALL BE PROVIDED IN END CROSS GIRDER")
      '(6.8 "AT JACK LOCATION, IN TWO LAYERS AT 20mm AND 100mm")
      '(6.8 "FROM OUTER FACE OF GIRDER.")
      '(0.0 "5.  MESH REINFORCEMENT SHALL BE MS BARS (GRADE")
      '(6.8 "DESIGNATION S250) CONFORMING TO IS: 432 (PART-I) MILD")
      '(6.8 "STEEL.")
      '(0.0 "6.  BARS SHOWN IN THE DRAWING ARE NOT TO BE COUNTED.")
      '(6.8 "ONLY WRITTEN DATA SHALL BE FOLLOWED.")
      '(0.0 "7.  OVERLAPPING FOR SPLICING OF REINFORCEMENT SHALL BE AS")
      '(6.8 "PER CLAUSE NO. 15.2.2 OF IRC : 112.2011. LAP LENGTH")
      '(6.8 "SHALL NOT BE LESS THAN 60%%c.")
      '(6.8 "ARRANGEMENT OF TRANSVERSE REINFORCEMENT IN")
      '(6.8 "LAP ZONE:-")
    )
  )
  (setq cur-y 391.70)
  (foreach item notes-list
    (dl-text "NOTES" (+ xn (car item)) cur-y 2.40 (cadr item) 0.0 0 0 0.81)
    (setq cur-y (- cur-y 5.05))
  )

  ;; Shifted (-3.3, -46.5) relative to S07 master anchor to match S08 7-note block!
  (dl-draw-lap-zone-diagrams -3.30 -46.50)
)


;; ============================================================================
;; 9. A1 SHEET BORDER & DESIGN LINE CONSULTANCY TITLE BLOCK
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
  (dl-text "TITLEBLOCK_TEXT" 778.2 31.2 2.70 t1 0.0 1 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 778.2 25.8 2.70 t2 0.0 1 2 0.84)

  (dl-text "TITLEBLOCK_TEXT" 688.8 12.4 2.65 "DRG. NO. :" 0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 778.2 12.4 2.95 drgno        0.0 1 2 0.86)
)


;; ============================================================================
;; 10. MASTER COMMANDS: ENDXGIRDER  &  DLSD
;; ============================================================================
(defun c:ENDXGIRDER ( / *error* old-cmd old-osm old-fil old-lay old-col old-lt old-lts)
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

  (princ "\n[Design Line] Setting up 26 colored semantic layers & metric DimStyles (1:10, 1:25, 1:30, 1:40)...")
  (dl-setup-layers-and-styles '(10 25 30 40))

  (princ "\n[Design Line] Generating 45m Span End Cross Girder Reinforcement Details (S08)...")
  (dl-draw-elevation)
  (dl-draw-section-aa)
  (dl-draw-detail-1)
  (dl-draw-detail-2)
  (dl-draw-mesh-m2)
  (dl-draw-schedule)
  (dl-draw-notes)
  (dl-draw-a1-border-and-titleblock
    "REINFORCEMENT DETAILS OF END"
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
  (princ "\n[Design Line] SUCCESS! S08 End Cross Girder Reinforcement sheet generated.")
  (princ)
)

(defun c:DLSD () (c:ENDXGIRDER))

(princ "\n======================================================================")
(princ "\n DESIGN LINE AutoLISP Loaded: S08_RF_DETAILS_OF_END_CROSS_GIRDER.lsp")
(princ "\n Type  ENDXGIRDER  (or  DLSD ) and press ENTER to generate the drawing.")

;;; --- Zero-Click AutoCAD Vector PDF Plotter (Type PDFNOW or PDFCOLOR) ---
(vl-load-com)
(setq *DL_ACTIVE_SHEET* "S08_RF_DETAILS_OF_END_CROSS_GIRDER")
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
