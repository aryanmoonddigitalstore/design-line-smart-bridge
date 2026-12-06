;; ============================================================================
;; DESIGN LINE CONSULTANCY SERVICES — STANDALONE PARAMETRIC AUTOLISP GFC MODULE
;; FILE    : 01_Superstructure\S07_RF_DETAILS_OF_DECK_SLAB.lsp
;; DRAWING : REINFORCEMENT DETAILS OF DECK SLAB (45m SPAN PSC I/L-GIRDER BRIDGE)
;; SHEET   : A1 LANDSCAPE (841 x 594 mm) - MULTI-SCALE COLOR-CODED GFC SHEET
;;           * Section A-A & Section B-B                             : 1:50
;;           * Section C-C, Section D-D & Section E-E                : 1:25
;;           * Top Half Plan & Bottom Half Plan                      : 1:100
;; COMMANDS: DECKSLAB  and  DLSD
;; ============================================================================

;; ----------------------------------------------------------------------------
;; 0. PARAMETRIC STRUCTURAL GEOMETRY & COMPLETE 14-MARK DECK SLAB BAR REGISTER
;; ----------------------------------------------------------------------------
(setq *DL_PARAMS*
  '(("MODULE_ID"             . "S07_RF_DETAILS_OF_DECK_SLAB")
    ("BRIDGE_SPAN_TOTAL"     . 45000)
    ("DECK_HALF_LEN_PLAN"    . 22480)
    ("DECK_TOTAL_WIDTH"      . 8400)
    ("CRASH_BARRIER_EDGE_W"  . 500)
    ("GIRDER_COUNT"          . 3)
    ("GIRDER_SPACING_CC"     . 3000)
    ("CAMBER_SLOPE_PCT"      . 2.5)
    ("SLAB_THK_NORMAL"       . 230)
    ("SLAB_THK_END"          . 400)
    ("END_HAUNCH_TAPER_LEN"  . 750)
    ("END_XGIRDER_WEB_THK"   . 400)
    ("END_TOP_EXTRA_LEN"     . 6500)
    ("MID_TOP_EXTRA_LEN"     . 2850)
    ("END_ANCHOR_PROJ"       . 400)
    ("CONCRETE_GRADE"        . "M40")
    ("STEEL_GRADE"           . "HYSD TMT Fe 500D (IRC:112-2011 Table 18.1)")
    ("MIN_LAP_FACTOR"        . "60 x DIA")))

(setq *DL_BARS*
  '(("d1"  ("dia" . 12) ("spacing" . "100 C/C") ("nos" . "100 C/C") ("shape" . "100 |_______| 100")
           ("location" . "Top layer across full 8400 mm deck width over entire span (Sections A-A..E-E, Top Half Plan)")
           ("role" . "Main transverse top deck-slab reinforcement with 100 mm 90-deg downward end hooks"))
    ("d2"  ("dia" . 10) ("spacing" . "150 C/C") ("nos" . "150 C/C") ("shape" . "200 |_______| 200")
           ("location" . "Top layer running longitudinally over full bridge length (Sections A-A..E-E, Top Half Plan)")
           ("role" . "Continuous longitudinal top distribution & shrinkage reinforcement"))
    ("d2a" ("dia" . 10) ("spacing" . "150 C/C (ALTERNATIVE WITH d2)") ("nos" . "150 C/C") ("shape" . "200 |_______")
           ("location" . "Top layer in 6500 mm end zone from deck end (Sections A-A..E-E, Top Half Plan)")
           ("role" . "Staggered/alternate longitudinal top extra reinforcement over end diaphragm zone"))
    ("d2b" ("dia" . 10) ("spacing" . "150 C/C (ALTERNATIVE WITH d2)") ("nos" . "150 C/C") ("shape" . "100 |_______")
           ("location" . "Top layer in 2850 mm central zone on each side of C/L of symmetry (Section A-A, Top Half Plan)")
           ("role" . "Staggered/alternate longitudinal top extra reinforcement over intermediate cross-girder zone"))
    ("d3"  ("dia" . 12) ("spacing" . "100 C/C") ("nos" . "100 C/C") ("shape" . "100 |_______| 100")
           ("location" . "Bottom layer across full 8400 mm deck width over entire span (Sections A-A..E-E, Bottom Half Plan)")
           ("role" . "Main transverse bottom sagging-moment reinforcement with 100 mm upward end hooks"))
    ("d4"  ("dia" . 10) ("spacing" . "150 C/C") ("nos" . "150 C/C") ("shape" . "100 |_______| 100")
           ("location" . "Bottom layer running longitudinally over full deck span (Sections A-A..E-E, Bottom Half Plan)")
           ("role" . "Continuous longitudinal bottom distribution reinforcement"))
    ("d4a" ("dia" . 10) ("spacing" . "150 C/C") ("nos" . "150 C/C") ("shape" . "200 |____/--- cranked")
           ("location" . "Deck end 400-to-230 mm slab-thickening soffit taper over 750 mm zone (Section E-E, Bottom Half Plan)")
           ("role" . "Cranked longitudinal bottom-to-top transition bar along 750 mm end haunch"))
    ("d5"  ("dia" . 16) ("spacing" . "4 NOS.") ("nos" . "4 NOS.") ("shape" . "100 |_______| 100")
           ("location" . "Outer 500 mm cantilever edge strip top layer under both crash barriers (Section B-B, Top Half Plan)")
           ("role" . "Longitudinal cantilever edge stiffening & crash-barrier base top bar"))
    ("d5a" ("dia" . 16) ("spacing" . "4 NOS.") ("nos" . "4 NOS.") ("shape" . "100 |__/--\\__| 100")
           ("location" . "Outer 500 mm cantilever edge strip bottom layer under both crash barriers (Section B-B, Bottom Half Plan)")
           ("role" . "Stepped/cranked longitudinal cantilever edge bottom stiffening bar"))
    ("d6"  ("dia" . 16) ("spacing" . "8 NOS.") ("nos" . "8 NOS.") ("shape" . "100 |_______| 100")
           ("location" . "Transverse top & outer end-face of 400 mm thickened deck end overhang (Sections C-C, D-D, E-E, Plans)")
           ("role" . "Heavy transverse end-edge trimming & expansion-joint nosing reinforcement"))
    ("d6a" ("dia" . 16) ("spacing" . "10 NOS.") ("nos" . "10 NOS.") ("shape" . "100 |---- / ----")
           ("location" . "Transverse bottom layer of 400 mm thickened deck end overhang (Sections C-C, E-E, Bottom Half Plan)")
           ("role" . "Heavy transverse bottom reinforcement in thickened deck end-block"))
    ("d7"  ("dia" . 12) ("spacing" . "150 C/C") ("nos" . "150 C/C") ("shape" . "U-loop (150 return)")
           ("location" . "Free deck end face & 150 mm projection past End Cross Girder (Sections A-A, C-C, Bottom Half Plan)")
           ("role" . "Longitudinal end-face U-hairpin edge-closure & anchorage loop"))
    ("d7a" ("dia" . 12) ("spacing" . "150 C/C") ("nos" . "150 C/C") ("shape" . "U/L-bar (250 bottom leg)")
           ("location" . "Deck end thickening over longitudinal girder flange with 400 mm top projection (Section D-D, Bottom Half Plan)")
           ("role" . "Longitudinal end-zone bottom anchorage bar with 250 mm return leg"))
    ("d8"  ("dia" . 12) ("spacing" . "200 C/C") ("nos" . "200 C/C") ("shape" . "C-channel U-bar (500)")
           ("location" . "Both longitudinal cantilever free edges over 500 mm crash-barrier zone (Section B-B, Top & Bottom Plans)")
           ("role" . "Transverse cantilever free-edge closure U-bar"))))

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

(defun dl-title-ul (cx y h txt scale-txt / halfw)
  (dl-text "VIEW_TITLES" cx y h txt 0.0 1 0 0.88)
  (setq halfw (* 0.42 h (strlen txt)))
  (dl-line "VIEW_TITLES" (- cx halfw) (- y (* 0.25 h)) (+ cx halfw) (- y (* 0.25 h)))
  (if (and scale-txt (> (strlen scale-txt) 0))
    (dl-text "VIEW_TITLES" cx (- y (* 0.96 h)) (* 0.60 h) scale-txt 0.0 1 0 0.85)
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

(defun dl-bm-pair (cx1 cx2 cy r lbl1 lbl2)
  (dl-bm cx1 cy r lbl1)
  (dl-text "BAR_LABELS" (* 0.5 (+ cx1 cx2)) cy 2.15 "+" 0.0 1 2 0.84)
  (dl-bm cx2 cy r lbl2)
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

(defun dl-break-h (x1 x2 y / xm)
  (setq xm (* 0.5 (+ x1 x2)))
  (dl-poly "CONCRETE_HIDDEN"
    (list
      (list x1 y)
      (list (- xm 1.4) y)
      (list (- xm 0.7) (+ y 1.6))
      (list (+ xm 0.7) (- y 1.6))
      (list (+ xm 1.4) y)
      (list x2 y)
    )
    nil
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

(defun dl-symmetry-mark (xsym ybot ytop yflag)
  (dl-ltype-line "SECTION_CENTER" "CENTER" xsym ybot xsym ytop)
  (dl-line "SECTION_CENTER" (- xsym 5.8) yflag (+ xsym 5.8) yflag)
  (dl-solid3 "SECTION_CENTER" (- xsym 5.5) yflag xsym yflag (- xsym 1.1) (- yflag 1.5))
  (dl-solid3 "SECTION_CENTER" (+ xsym 5.5) yflag xsym yflag (+ xsym 1.1) (- yflag 1.5))
  (dl-text "SECTION_CENTER" (- xsym 1.8) (+ yflag 1.6) 2.25 "C/L OF SYMMETRY" 0.0 0 0 0.84)
)

(defun dl-plan-cut-h (x1 x2 y lbl hollow-inner)
  (dl-line "SECTION_CENTER" x1 y (+ x1 7.2) y)
  (dl-line "SECTION_CENTER" (- x2 7.2) y x2 y)
  (dl-solid3 "SECTION_CENTER" (+ x1 0.8) y (+ x1 2.7) y (+ x1 1.75) (+ y 3.1))
  (if hollow-inner
    (dl-poly "SECTION_CENTER"
      (list (list (- x2 0.8) y) (list (- x2 2.7) y) (list (- x2 1.75) (+ y 3.1)))
      T
    )
    (dl-solid3 "SECTION_CENTER" (- x2 0.8) y (- x2 2.7) y (- x2 1.75) (+ y 3.1))
  )
  (dl-text "SECTION_CENTER" (+ x1 3.3) (+ y 0.6) 3.10 lbl 0.0 0 0 0.86)
  (dl-text "SECTION_CENTER" (- x2 6.0) (+ y 0.6) 3.10 lbl 0.0 0 0 0.86)
)

(defun dl-plan-cut-v (x ybot ytop lbl)
  (dl-line "SECTION_CENTER" x (- ybot 10.5) x (- ybot 2.5))
  (dl-line "SECTION_CENTER" x (+ ytop 2.5)  x (+ ytop 10.5))
  (dl-solid3 "SECTION_CENTER" x (- ybot 9.6) x (- ybot 6.6) (+ x 3.1) (- ybot 8.1))
  (dl-solid3 "SECTION_CENTER" x (+ ytop 9.6) x (+ ytop 6.6) (+ x 3.1) (+ ytop 8.1))
  (dl-text "SECTION_CENTER" (+ x 3.6) (- ybot 9.3) 3.10 lbl 0.0 0 0 0.86)
  (dl-text "SECTION_CENTER" (+ x 3.6) (+ ytop 6.9) 3.10 lbl 0.0 0 0 0.86)
)


;; ============================================================================
;; 3. VIEW 1: SECTION A-A (SCALE 1:50) — LONGITUDINAL HALF-SPAN SECTION
;; ============================================================================
(defun dl-draw-section-aa ( / x0 x-oh x-xg x-d2a x-d2b x-ig xs y-top y-sof y-end y-web dx)
  ;; Reference A1 coordinates matching RF DETAILS OF DECK SLAB.pdf (6500 @ 22.56..142.57; 2850 @ 372.14..422.14)
  (setq x0    22.56
        x-oh  33.15
        x-xg  41.15
        x-d2a 142.57
        x-d2b 372.14
        x-ig  419.13
        xs    422.14
        y-top 526.47
        y-sof 521.86
        y-end 518.47
        y-web 479.87)

  ;; Concrete outline & girder edge projection (CONCRETE Green ACI 3)
  (dl-line "CONCRETE" x0 y-top xs y-top)
  (dl-line "CONCRETE" x0 y-end x0 y-top)
  (dl-line "CONCRETE" x0 y-end x-oh y-end)
  (dl-line "CONCRETE" x-oh y-web x-oh y-end)
  (dl-line "CONCRETE" x-oh y-web x-xg y-web)
  (dl-line "CONCRETE" x-xg y-web x-xg y-sof)
  (dl-line "CONCRETE" 40.17 y-web 40.17 y-sof)
  (dl-line "CONCRETE" x-xg y-sof x-ig y-sof)
  (dl-line "CONCRETE" x-ig 508.23 x-ig y-sof)
  (dl-break-v xs 506.8 527.8)

  ;; End Cross-Girder vertical stirrup leg at left web face
  (dl-line "REBAR_STIRRUP" 34.45 480.8 34.45 525.4)

  ;; Longitudinal slab reinforcement (REBAR_MAIN Red ACI 1)
  ;; d2 continuous top bar
  (dl-poly "REBAR_MAIN" (list (list 24.04 522.4) (list 24.04 525.55) (list xs 525.55)) nil)
  ;; d2a end-zone 6500 mm top extra bar
  (dl-poly "REBAR_MAIN" (list (list 24.65 522.0) (list 24.65 524.99) (list x-d2a 524.99)) nil)
  ;; d2b mid-span 2850 mm top extra bar
  (dl-line "REBAR_MAIN" x-d2b 524.99 xs 524.99)
  ;; d4 continuous bottom longitudinal bar
  (dl-poly "REBAR_MAIN" (list (list 24.26 525.0) (list 24.26 523.34) (list xs 523.34)) nil)
  ;; d7 end-face hairpin U-bar
  (dl-poly "REBAR_STIRRUP" (list (list 39.67 522.39) (list 23.55 522.39) (list 23.55 519.56) (list 36.45 519.56)) nil)

  ;; Representative transverse bar dots d1 (top) & d3 (bottom)
  (setq dx 44.58)
  (while (<= dx 419.8)
    (dl-dot dx 525.85 0.36)
    (dl-dot dx 522.75 0.36)
    (setq dx (+ dx 15.0))
  )

  ;; Transverse distribution range lines for d1 (top) & d3 (bottom) (42.08..422.14)
  (dl-line "BAR_LABELS" 42.08 553.52 422.14 553.52)
  (dl-arrow "BAR_LABELS" 47.0 553.52 42.08 553.52 2.2 0.65)
  (dl-arrow "BAR_LABELS" 417.2 553.52 422.14 553.52 2.2 0.65)
  (dl-line "BAR_LABELS" 42.08 526.09 42.08 554.80)
  (dl-line "BAR_LABELS" 422.14 526.09 422.14 554.80)
  (dl-bm 255.88 557.81 3.15 "d1")

  (dl-line "BAR_LABELS" 42.08 499.43 422.14 499.43)
  (dl-arrow "BAR_LABELS" 47.0 499.43 42.08 499.43 2.2 0.65)
  (dl-arrow "BAR_LABELS" 417.2 499.43 422.14 499.43 2.2 0.65)
  (dl-line "BAR_LABELS" 42.08 498.16 42.08 522.20)
  (dl-line "BAR_LABELS" 422.14 498.16 422.14 522.71)
  (dl-bm 171.22 503.60 3.15 "d3")

  ;; Individual bar-mark callouts & leaders
  (dl-bm-pair 53.80 61.60 536.42 2.85 "d2" "d2a")
  (dl-poly "BAR_LABELS" '((50.95 536.42) (48.39 536.42) (48.39 525.25)) nil)
  (dl-arrow "BAR_LABELS" 48.39 529.0 48.39 525.25 1.65 0.54)

  (dl-bm 153.20 534.50 3.00 "d2a")
  (dl-poly "BAR_LABELS" (list (list 150.20 534.50) (list 147.20 534.50) (list x-d2a 524.99)) nil)
  (dl-arrow "BAR_LABELS" 147.20 534.50 x-d2a 524.99 1.65 0.54)

  (dl-bm 254.23 536.42 2.95 "d2")
  (dl-poly "BAR_LABELS" '((251.28 536.42) (248.11 536.42) (248.11 525.55)) nil)
  (dl-arrow "BAR_LABELS" 248.11 529.0 248.11 525.55 1.65 0.54)

  (dl-bm 254.23 510.26 2.95 "d4")
  (dl-poly "BAR_LABELS" '((251.28 510.26) (248.11 510.26) (248.11 523.34)) nil)
  (dl-arrow "BAR_LABELS" 248.11 518.5 248.11 523.34 1.65 0.54)

  (dl-bm 361.80 533.00 3.00 "d2b")
  (dl-poly "BAR_LABELS" (list (list 364.80 533.00) (list 367.60 533.00) (list x-d2b 524.99)) nil)
  (dl-arrow "BAR_LABELS" 367.60 533.00 x-d2b 524.99 1.65 0.54)

  (dl-bm-pair 385.60 393.40 536.42 2.85 "d2" "d2b")
  (dl-poly "BAR_LABELS" '((382.75 536.42) (380.19 536.42) (380.19 525.25)) nil)
  (dl-arrow "BAR_LABELS" 380.19 529.0 380.19 525.25 1.65 0.54)

  (dl-bm 21.48 509.33 3.00 "d7")
  (dl-poly "BAR_LABELS" '((24.48 509.33) (28.15 509.33) (28.15 519.56)) nil)
  (dl-arrow "BAR_LABELS" 28.15 515.0 28.15 519.56 1.65 0.54)

  ;; Native Associative 1:50 Dimensions (6500 & 2850)
  (dl-dim-h "GFC_DIM_50" x0    x-d2a 526.47 526.47 544.42 "6500")
  (dl-dim-h "GFC_DIM_50" x-d2b xs    526.47 526.47 544.59 "2850")

  (dl-title-ul 210.88 485.05 4.80 "SECTION A-A" "(SCALE 1:50)")
)


;; ============================================================================
;; 4. VIEW 2: SECTION B-B (SCALE 1:50) — FULL TRANSVERSE DECK CROSS-SECTION
;; ============================================================================
(defun dl-draw-girder-head-bb (xg yflng ysofL ysofR / xf1 xf2 xw1 xw2 yh yb)
  (setq xf1 (- xg 10.0) xf2 (+ xg 10.0)
        xw1 (- xg 3.0)  xw2 (+ xg 3.0)
        yh  (- yflng 5.0)
        yb  (- yflng 13.2))
  ;; Leveling haunch up to cambered deck soffit + horizontal precast top flange
  (dl-line "CONCRETE" xf1 yflng xf2 yflng)
  (dl-line "CONCRETE" xf1 ysofL xf1 (- yflng 2.0))
  (dl-line "CONCRETE" xf2 ysofR xf2 (- yflng 2.0))
  (dl-line "CONCRETE" xf1 (- yflng 2.0) xw1 yh)
  (dl-line "CONCRETE" xf2 (- yflng 2.0) xw2 yh)
  (dl-line "CONCRETE" xw1 yh xw1 yb)
  (dl-line "CONCRETE" xw2 yh xw2 yb)
  (dl-break-h (- xw1 2.2) (+ xw2 2.2) yb)
)

(defun dl-draw-section-bb ( / xl xm xr dx ydx)
  (setq xl 35.81 xm 119.80 xr 203.79)

  ;; Deck Slab 2.5% Cambered Profile + Left/Right Crash Barriers (No spurious wearing coat!)
  (dl-poly "CONCRETE" '((35.81 360.12) (119.80 362.25) (203.79 360.12)) nil)
  (dl-poly "CONCRETE" '((35.81 364.70) (119.80 366.86) (203.79 364.70)) nil)

  ;; Left Crash Barrier
  (dl-poly "CONCRETE"
    '((35.81 360.12) (35.81 364.70) (36.83 384.30) (40.30 384.30) (41.20 374.60) (44.66 366.27) (44.66 364.93))
    nil
  )
  ;; Right Crash Barrier
  (dl-poly "CONCRETE"
    '((203.79 360.12) (203.79 364.70) (202.80 384.30) (199.30 384.30) (198.45 374.60) (194.94 366.27) (194.94 364.93))
    nil
  )

  ;; 3 Precast PSC Girder Heads @ 3000 mm c/c (60.0 mm @ 1:50) with horizontal top flanges
  (dl-draw-girder-head-bb  59.81 360.46 360.48 360.98)
  (dl-draw-girder-head-bb 119.80 361.94 362.00 362.00)
  (dl-draw-girder-head-bb 179.80 360.46 360.98 360.48)

  ;; Main Transverse Top Bar d1 & Bottom Bar d3 (REBAR_MAIN Red)
  (dl-poly "REBAR_MAIN" '((36.7 362.5) (36.7 363.95) (119.80 366.02) (202.9 363.95) (202.9 362.5)) nil)
  (dl-poly "REBAR_MAIN" '((36.7 362.3) (36.7 360.95) (119.80 363.02) (202.9 360.95) (202.9 362.3)) nil)

  ;; Cantilever Edge U-bars d8 (in slab + pullout U-icons above slab)
  (dl-poly "REBAR_STIRRUP" '((45.8 364.15) (36.4 363.92) (36.4 360.95) (45.8 361.18)) nil)
  (dl-poly "REBAR_STIRRUP" '((193.8 364.15) (203.2 363.92) (203.2 360.95) (193.8 361.18)) nil)
  ;; Pullout U-icons for d8 (matching reference sheet)
  (dl-poly "REBAR_STIRRUP" '((56.8 373.9) (50.5 373.8) (50.5 371.0) (56.8 371.1)) nil)
  (dl-poly "REBAR_STIRRUP" '((182.8 373.9) (189.1 373.8) (189.1 371.0) (182.8 371.1)) nil)

  ;; Longitudinal edge bars d5 (4 top 16-dia) & d5a (4 bottom 16-dia) on both edges + individual vertical ticks!
  (foreach ex '(37.46 39.37 41.10 42.92)
    (dl-dot ex 363.55 0.44)
    (dl-dot ex 361.40 0.44)
    (dl-line "BAR_LABELS" ex 363.55 ex 369.01)
    (dl-line "BAR_LABELS" ex 361.40 ex 356.02)
  )
  (foreach ex '(196.68 198.50 200.23 202.18)
    (dl-dot ex 363.55 0.44)
    (dl-dot ex 361.40 0.44)
    (dl-line "BAR_LABELS" ex 363.55 ex 369.01)
    (dl-line "BAR_LABELS" ex 361.40 ex 356.02)
  )

  ;; Longitudinal distribution bar dots d2+d2a (top) & d4 (bottom) across deck
  (setq dx 47.2)
  (while (<= dx 192.6)
    (setq ydx (- 365.65 (* 0.0248 (abs (- dx 119.80)))))
    (dl-dot dx ydx 0.34)
    (dl-dot dx (- ydx 2.35) 0.34)
    (setq dx (+ dx 7.25))
  )

  ;; Range lines & Bar-Mark Callouts (exact extensions at 44.66 and 194.94)
  (dl-line "BAR_LABELS" 44.66 386.66 194.94 386.66)
  (dl-arrow "BAR_LABELS" 49.0 386.66 44.66 386.66 1.9 0.58)
  (dl-arrow "BAR_LABELS" 190.5 386.66 194.94 386.66 1.9 0.58)
  (dl-line "BAR_LABELS" 44.66 364.06 44.66 387.93)
  (dl-line "BAR_LABELS" 194.94 364.06 194.94 387.93)
  (dl-bm-pair 112.50 120.30 390.80 2.85 "d2" "d2a")

  (dl-line "BAR_LABELS" 44.66 343.83 194.94 343.83)
  (dl-arrow "BAR_LABELS" 49.0 343.83 44.66 343.83 1.9 0.58)
  (dl-arrow "BAR_LABELS" 190.5 343.83 194.94 343.83 1.9 0.58)
  (dl-line "BAR_LABELS" 44.66 342.56 44.66 361.18)
  (dl-line "BAR_LABELS" 194.94 342.56 194.94 361.18)
  (dl-bm 164.02 348.50 2.95 "d4")

  (dl-bm 105.35 378.10 2.75 "d1")
  (dl-poly "BAR_LABELS" '((102.60 378.10) (100.5 378.10) (97.5 365.45)) nil)
  (dl-arrow "BAR_LABELS" 100.5 378.10 97.5 365.45 1.55 0.52)

  (dl-bm 105.52 349.95 2.75 "d3")
  (dl-poly "BAR_LABELS" '((102.77 349.95) (100.5 349.95) (97.5 362.45)) nil)
  (dl-arrow "BAR_LABELS" 100.5 349.95 97.5 362.45 1.55 0.52)

  ;; d8 callouts pointing cleanly to the pullout U-bar icons (zero crossing into slab!)
  (dl-bm 53.50 378.20 2.65 "d8")
  (dl-poly "BAR_LABELS" '((50.85 378.20) (49.0 378.20) (50.5 373.8)) nil)
  (dl-arrow "BAR_LABELS" 49.0 378.20 50.5 373.8 1.45 0.48)

  (dl-bm 186.10 378.20 2.65 "d8")
  (dl-poly "BAR_LABELS" '((188.75 378.20) (190.6 378.20) (189.1 373.8)) nil)
  (dl-arrow "BAR_LABELS" 190.6 378.20 189.1 373.8 1.45 0.48)

  ;; Edge d5 & d5a horizontal manifolds left & right
  (dl-bm 29.80 369.01 2.65 "d5")
  (dl-line "BAR_LABELS" 32.45 369.01 42.92 369.01)
  (dl-bm 29.50 356.02 3.00 "d5a")
  (dl-line "BAR_LABELS" 32.50 356.02 42.92 356.02)

  (dl-bm 209.80 369.01 2.65 "d5")
  (dl-line "BAR_LABELS" 196.68 369.01 207.15 369.01)
  (dl-bm 210.10 356.02 3.00 "d5a")
  (dl-line "BAR_LABELS" 196.68 356.02 207.10 356.02)

  (dl-title-ul 105.08 325.45 4.80 "SECTION B-B" "(SCALE 1:50)")
)


;; ============================================================================
;; 5. VIEW 3: SECTION C-C (SCALE 1:25) — DECK END AT END CROSS GIRDER
;; ============================================================================
(defun dl-draw-section-cc ( / x0 x-w1 x-w2 xs y-top y-end y-sof y-wbot rx)
  ;; Scale 1:25 -> 400 mm = 16.00 mm; 150 mm = 6.00 mm; 230 mm = 9.20 mm
  (setq x0     514.56
        x-w1   535.77
        x-w2   551.77
        xs     604.86
        y-top  529.04
        y-end  513.04
        y-sof  519.84
        y-wbot 481.29)

  ;; Concrete outline
  (dl-line "CONCRETE" x0 y-top xs y-top)
  (dl-line "CONCRETE" x0 y-end x0 y-top)
  (dl-line "CONCRETE" x0 y-end x-w1 y-end)
  (dl-line "CONCRETE" x-w1 y-wbot x-w1 y-end)
  (dl-line "CONCRETE" x-w2 y-wbot x-w2 y-sof)
  (dl-line "CONCRETE" x-w2 y-sof xs y-sof)
  (dl-break-h (- x-w1 2.0) (+ x-w2 2.0) y-wbot)
  (dl-break-v xs 518.5 530.5)

  ;; End Cross-Girder vertical stirrup legs & top/bottom cross-girder bars
  (dl-line "REBAR_STIRRUP" 537.76 481.5 537.76 527.4)
  (dl-line "REBAR_STIRRUP" 549.74 481.5 549.74 527.4)
  (foreach cy '(526.2 522.8 518.5 514.2)
    (dl-dot 538.4 cy 0.42)
    (dl-dot 549.1 cy 0.42)
  )

  ;; Longitudinal Slab Rebar: d2+d2a (top), d4 (bottom), d7 (end U-loop)
  (dl-poly "REBAR_MAIN" (list (list 516.8 521.0) (list 516.8 526.85) (list xs 526.85)) nil)
  (dl-line "REBAR_MAIN" 551.77 521.45 xs 521.45)
  (dl-poly "REBAR_STIRRUP"
    (list (list 547.0 522.77) (list 516.2 522.77) (list 516.2 515.96) (list 541.77 515.96))
    nil
  )

  ;; Heavy transverse bars d6 (8 Nos top/end face) & d6a (10 Nos bottom of end thickening)
  (foreach dx '(518.0 522.6 527.3 532.3 553.4)
    (dl-dot dx 527.45 0.56)
  )
  (dl-dot 517.5 524.0 0.56)
  (dl-dot 517.5 520.2 0.56)
  (foreach dx '(518.2 522.8 527.5 532.6)
    (dl-dot dx 514.55 0.56)
  )

  ;; Transverse main d1 (top) & d3 (bottom) dots in normal slab
  (setq rx 558.0)
  (while (<= rx 602.5)
    (dl-dot rx 527.45 0.42)
    (dl-dot rx 520.90 0.42)
    (setq rx (+ rx 7.2))
  )

  ;; Range lines & Callouts
  (dl-line "BAR_LABELS" 556.09 542.88 602.36 542.88)
  (dl-arrow "BAR_LABELS" 560.5 542.88 556.09 542.88 1.7 0.55)
  (dl-arrow "BAR_LABELS" 598.0 542.88 602.36 542.88 1.7 0.55)
  (dl-line "BAR_LABELS" 556.09 527.45 556.09 544.0)
  (dl-line "BAR_LABELS" 602.36 527.45 602.36 544.0)
  (dl-bm 579.27 550.23 3.15 "d1")
  (dl-line "BAR_LABELS" 579.27 547.08 579.27 542.88)

  (dl-bm-pair 572.80 580.60 536.98 2.85 "d2" "d2a")
  (dl-poly "BAR_LABELS" '((569.95 536.98) (565.5 536.98) (565.5 526.85)) nil)
  (dl-arrow "BAR_LABELS" 565.5 531.0 565.5 526.85 1.5 0.50)

  (dl-line "BAR_LABELS" 556.09 507.45 602.28 507.45)
  (dl-arrow "BAR_LABELS" 560.5 507.45 556.09 507.45 1.7 0.55)
  (dl-arrow "BAR_LABELS" 598.0 507.45 602.28 507.45 1.7 0.55)
  (dl-line "BAR_LABELS" 556.09 506.2 556.09 520.90)
  (dl-line "BAR_LABELS" 602.28 506.2 602.28 520.90)
  (dl-bm 568.35 513.69 3.05 "d3")
  (dl-line "BAR_LABELS" 568.35 510.64 568.35 507.45)

  (dl-bm 587.06 515.77 3.05 "d4")
  (dl-poly "BAR_LABELS" '((584.01 515.77) (580.5 515.77) (580.5 521.45)) nil)
  (dl-arrow "BAR_LABELS" 580.5 518.0 580.5 521.45 1.5 0.50)

  ;; Left-end d6 multi-dot manifold, d7, d6a callouts
  (dl-bm 491.17 526.99 2.95 "d6")
  (dl-line "BAR_LABELS" 494.12 526.99 502.0 526.99)
  (dl-line "BAR_LABELS" 502.0 520.2 502.0 545.55)
  (dl-line "BAR_LABELS" 502.0 545.55 532.3 545.55)
  (foreach dx '(518.0 522.6 527.3 532.3)
    (dl-line "BAR_LABELS" dx 545.55 dx 527.45)
  )
  (dl-line "BAR_LABELS" 502.0 524.0 517.5 524.0)
  (dl-line "BAR_LABELS" 502.0 520.2 517.5 520.2)

  (dl-bm 516.02 498.67 2.95 "d7")
  (dl-poly "BAR_LABELS" '((516.02 501.62) (516.02 515.96)) nil)
  (dl-arrow "BAR_LABELS" 516.02 511.5 516.02 515.96 1.5 0.50)

  (dl-bm 529.95 496.76 3.15 "d6a")
  (dl-line "BAR_LABELS" 518.2 511.2 532.6 511.2)
  (foreach dx '(518.2 522.8 527.5 532.6)
    (dl-line "BAR_LABELS" dx 511.2 dx 514.55)
  )
  (dl-line "BAR_LABELS" 529.95 499.91 529.95 511.2)

  (dl-leader-bm 561.74 503.58 2.95 "d7" 541.77 515.96)

  ;; Native 1:25 Dimensions: 150 mm (6.00 mm) & 400 mm (16.00 mm) tucked cleanly inside overhang
  (dl-dim-h "GFC_DIM_25" x-w1 (+ x-w1 6.00) 513.04 515.96 508.20 "")
  (dl-dim-v "GFC_DIM_25" y-end y-top x-w1 x-w1 543.20 "")

  ;; Reference annotations on TEXT_LABELS
  (dl-text "TEXT_LABELS" 480.5 556.8 2.15 "END CROSS GIRDER REINF."  0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" 480.5 553.4 2.15 "REFER SEPARATE DRAWING"   0.0 0 0 0.82)
  (dl-line "TEXT_LABELS" 533.5 555.0 549.74 555.0)
  (foreach xv '(537.76 541.8 545.8 549.74)
    (dl-line "TEXT_LABELS" xv 555.0 xv 527.4)
  )

  (dl-text "TEXT_LABELS" 560.5 496.4 2.15 "END CROSS GIRDER REINF." 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" 560.5 493.0 2.15 "REFER SEPARATE DRAWING"  0.0 0 0 0.82)
  (dl-line "TEXT_LABELS" 537.76 495.3 559.2 495.3)

  (dl-title-ul 545.63 464.05 4.80 "SECTION C-C" "(SCALE-1:25)")
)


;; ============================================================================
;; 6. VIEW 4: SECTION D-D (SCALE 1:25) — DECK END OVER LONGITUDINAL GIRDER
;; ============================================================================
(defun dl-draw-section-dd ( / x0 x-w1 x-w2 xs y-top y-end y-sof y-flng y-wbot rx)
  (setq x0     514.56
        x-w1   535.77
        x-w2   551.77
        xs     604.86
        y-top  400.64
        y-end  384.64
        y-sof  391.45
        y-flng 384.64
        y-wbot 352.89)

  ;; Concrete outline (Deck + Precast Girder Top Flange + End Web)
  (dl-line "CONCRETE" x0 y-top xs y-top)
  (dl-line "CONCRETE" x0 y-end x0 y-top)
  (dl-line "CONCRETE" x0 y-end x-w1 y-end)
  (dl-line "CONCRETE" x-w1 y-wbot x-w1 y-end)
  (dl-line "CONCRETE" x-w2 y-wbot x-w2 y-flng)
  (dl-line "CONCRETE" x-w2 y-flng xs y-flng)
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" x-w2 y-sof xs y-sof)
  (dl-break-h (- x-w1 2.0) (+ x-w2 2.0) y-wbot)
  (dl-break-v xs 383.5 402.0)

  ;; Precast girder interface shear stirrups & cross-girder stirrups
  (dl-line "REBAR_STIRRUP" 537.76 353.2 537.76 399.0)
  (dl-line "REBAR_STIRRUP" 549.74 353.2 549.74 399.0)
  (dl-poly "REBAR_HIDDEN" (list (list xs 389.21) (list 528.4 389.21) (list 528.4 386.63) (list xs 386.63)) nil)
  (foreach gx '(556.0 564.0 572.0 580.0 588.0 596.0)
    (dl-ltype-line "REBAR_HIDDEN" "DASHED" gx 385.5 gx 396.5)
  )

  ;; Longitudinal Slab Rebar: d2+d2a, d4, and d7a (projects 400 mm = 16.00 mm past x-w2 -> 567.77!)
  (dl-poly "REBAR_MAIN" (list (list 516.8 392.5) (list 516.8 398.45) (list xs 398.45)) nil)
  (dl-line "REBAR_MAIN" 551.77 393.05 xs 393.05)
  (dl-poly "REBAR_STIRRUP"
    (list (list 525.4 387.56) (list 516.2 387.56) (list 516.2 394.38) (list 567.77 394.38))
    nil
  )

  ;; Heavy d6 dots + d1/d3 dots
  (foreach dx '(518.0 522.6 527.3 532.3 553.4)
    (dl-dot dx 399.05 0.56)
  )
  (dl-dot 517.5 395.5 0.56)
  (dl-dot 517.5 391.7 0.56)
  (dl-dot 518.3 386.2 0.56)
  (dl-dot 522.9 386.2 0.56)

  (setq rx 558.0)
  (while (<= rx 602.5)
    (dl-dot rx 399.05 0.42)
    (dl-dot rx 392.55 0.42)
    (setq rx (+ rx 7.2))
  )

  ;; Range lines & Callouts
  (dl-line "BAR_LABELS" 556.09 414.44 602.36 414.44)
  (dl-arrow "BAR_LABELS" 560.5 414.44 556.09 414.44 1.7 0.55)
  (dl-arrow "BAR_LABELS" 598.0 414.44 602.36 414.44 1.7 0.55)
  (dl-line "BAR_LABELS" 556.09 399.05 556.09 415.6)
  (dl-line "BAR_LABELS" 602.36 399.05 602.36 415.6)
  (dl-bm 579.27 421.83 3.15 "d1")
  (dl-line "BAR_LABELS" 579.27 418.68 579.27 414.44)

  (dl-bm-pair 572.80 580.60 408.58 2.85 "d2" "d2a")
  (dl-poly "BAR_LABELS" '((569.95 408.58) (565.5 408.58) (565.5 398.45)) nil)
  (dl-arrow "BAR_LABELS" 565.5 403.0 565.5 398.45 1.5 0.50)

  (dl-line "BAR_LABELS" 556.09 367.33 602.28 367.33)
  (dl-arrow "BAR_LABELS" 560.5 367.33 556.09 367.33 1.7 0.55)
  (dl-arrow "BAR_LABELS" 598.0 367.33 602.28 367.33 1.7 0.55)
  (dl-line "BAR_LABELS" 556.09 366.1 556.09 392.55)
  (dl-line "BAR_LABELS" 602.28 366.1 602.28 392.55)
  (dl-bm 568.35 373.57 3.05 "d3")
  (dl-line "BAR_LABELS" 568.35 370.52 568.35 367.33)

  (dl-bm 580.03 373.57 3.15 "d7a")
  (dl-poly "BAR_LABELS" '((576.88 373.57) (574.0 373.57) (574.0 394.38) (567.77 394.38)) nil)
  (dl-arrow "BAR_LABELS" 571.0 394.38 567.77 394.38 1.5 0.50)

  (dl-bm 590.5 380.56 3.05 "d4")
  (dl-poly "BAR_LABELS" '((587.45 380.56) (584.5 380.56) (584.5 393.05)) nil)

  ;; Left d6 full manifold
  (dl-bm 491.17 398.59 2.95 "d6")
  (dl-line "BAR_LABELS" 494.12 398.59 502.0 398.59)
  (dl-line "BAR_LABELS" 502.0 391.7 502.0 417.15)
  (dl-line "BAR_LABELS" 502.0 417.15 532.3 417.15)
  (foreach dx '(518.0 522.6 527.3 532.3)
    (dl-line "BAR_LABELS" dx 417.15 dx 399.05)
  )
  (dl-line "BAR_LABELS" 502.0 395.5 517.5 395.5)
  (dl-line "BAR_LABELS" 502.0 391.7 517.5 391.7)

  (dl-bm 515.47 368.32 3.15 "d7a")
  (dl-poly "BAR_LABELS" '((515.47 371.47) (515.47 387.56)) nil)
  (dl-arrow "BAR_LABELS" 515.47 383.0 515.47 387.56 1.5 0.50)

  ;; Native 1:25 Dimension: 400 mm anchorage projection
  (dl-dim-h "GFC_DIM_25" x-w2 567.77 384.64 394.38 379.50 "")

  ;; Reference annotations on TEXT_LABELS
  (dl-text "TEXT_LABELS" 531.0 441.5 2.15 "LONGITUDINAL GIRDER REINF." 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" 536.0 438.1 2.15 "REFER SEPARATE DRAWING"     0.0 0 0 0.82)
  (dl-poly "TEXT_LABELS" '((591.0 440.0) (598.2 440.0) (598.2 389.21)) nil)

  (dl-text "TEXT_LABELS" 480.5 426.5 2.15 "END CROSS GIRDER REINF." 0.0 0 0 0.82)
  (dl-line "TEXT_LABELS" 534.5 427.0 549.74 427.0)
  (foreach xv '(537.76 541.8 545.8 549.74)
    (dl-line "TEXT_LABELS" xv 427.0 xv 399.0)
  )

  (dl-text "TEXT_LABELS" 560.5 356.0 2.15 "END CROSS GIRDER REINF" 0.0 0 0 0.82)
  (dl-line "TEXT_LABELS" 537.76 356.7 559.2 356.7)

  (dl-title-ul 545.63 335.65 4.80 "SECTION D-D" "(SCALE-1:25)")
)


;; ============================================================================
;; 7. VIEW 5: SECTION E-E (SCALE 1:25) — 750mm END SLAB THICKENING TAPER
;; ============================================================================
(defun dl-draw-section-ee ( / x0 x-t1 x-t2 x-750 xs y-top y-end y-sof rx)
  ;; Scale 1:25 -> 750 mm = 30.00 mm (x-t2=346.03 .. x-750=376.03)
  (setq x0    308.86
        x-t1  330.03
        x-t2  346.03
        x-750 376.03
        xs    399.16
        y-top 373.00
        y-end 356.95
        y-sof 363.77)

  ;; Concrete outline with 400 -> 230 mm soffit taper
  (dl-line "CONCRETE" x0 y-top xs y-top)
  (dl-line "CONCRETE" x0 y-end x0 y-top)
  (dl-poly "CONCRETE" (list (list x0 y-end) (list x-t1 y-end) (list x-t2 y-sof) (list xs y-sof)) nil)
  (dl-break-v xs 362.5 374.2)

  ;; Rebar: d2+d2a (top), d4 (bottom normal slab), d4a (cranked along soffit taper + 750 lap near top!)
  (dl-poly "REBAR_MAIN" (list (list 311.2 365.0) (list 311.2 370.85) (list xs 370.85)) nil)
  (dl-line "REBAR_MAIN" x-t2 365.25 xs 365.25)
  ;; Cranked bar d4a rising parallel to haunch into top zone (y=369.65)
  (dl-poly "REBAR_STIRRUP"
    (list
      (list 310.6 367.8)
      (list 310.6 359.88)
      (list 329.44 359.88)
      (list 346.03 369.65)
      (list x-750  369.65)
    )
    nil
  )

  ;; Heavy d6 & d6a dots in thickened end overhang + d1/d3 dots in slab
  (foreach dx '(312.3 317.0 321.7 326.9 347.6)
    (dl-dot dx 371.40 0.56)
  )
  (dl-dot 311.8 368.0 0.56)
  (dl-dot 311.6 364.1 0.56)
  (foreach dx '(312.6 317.2 321.8 327.0)
    (dl-dot dx 358.55 0.56)
  )

  (setq rx 352.0)
  (while (<= rx 396.8)
    (dl-dot rx 371.40 0.42)
    (dl-dot rx 364.80 0.42)
    (setq rx (+ rx 7.2))
  )

  ;; Range lines & Callouts
  (dl-line "BAR_LABELS" 350.39 386.80 396.66 386.80)
  (dl-arrow "BAR_LABELS" 354.8 386.80 350.39 386.80 1.7 0.55)
  (dl-arrow "BAR_LABELS" 392.2 386.80 396.66 386.80 1.7 0.55)
  (dl-line "BAR_LABELS" 350.39 371.40 350.39 388.0)
  (dl-line "BAR_LABELS" 396.66 371.40 396.66 388.0)
  (dl-bm 373.53 394.19 3.15 "d1")
  (dl-line "BAR_LABELS" 373.53 391.04 373.53 386.80)

  (dl-bm-pair 358.40 366.20 380.94 2.85 "d2" "d2a")
  (dl-poly "BAR_LABELS" '((355.55 380.94) (352.0 380.94) (352.0 370.85)) nil)

  (dl-bm 381.50 380.94 3.05 "d4a")
  (dl-poly "BAR_LABELS" '((378.45 380.94) (374.0 380.94) (374.0 369.65)) nil)
  (dl-arrow "BAR_LABELS" 374.0 373.5 374.0 369.65 1.5 0.50)

  (dl-line "BAR_LABELS" 350.39 344.80 396.58 344.80)
  (dl-arrow "BAR_LABELS" 354.8 344.80 350.39 344.80 1.7 0.55)
  (dl-arrow "BAR_LABELS" 392.2 344.80 396.58 344.80 1.7 0.55)
  (dl-line "BAR_LABELS" 350.39 343.6 350.39 364.80)
  (dl-line "BAR_LABELS" 396.58 343.6 396.58 364.80)
  (dl-bm 362.65 351.05 3.05 "d3")
  (dl-line "BAR_LABELS" 362.65 348.00 362.65 344.80)

  (dl-bm 390.59 353.12 3.05 "d4")
  (dl-poly "BAR_LABELS" '((387.54 353.12) (384.5 353.12) (384.5 365.25)) nil)

  ;; Clean single d4a callout below inclined crank
  (dl-leader-bm 338.18 350.63 3.15 "d4a" 336.5 364.0)

  (dl-bm 324.21 340.68 3.15 "d6a")
  (dl-line "BAR_LABELS" 312.6 355.2 327.0 355.2)
  (foreach dx '(312.6 317.2 321.8 327.0)
    (dl-line "BAR_LABELS" dx 355.2 dx 358.55)
  )
  (dl-line "BAR_LABELS" 324.21 343.83 324.21 355.2)

  ;; Left d6 full manifold
  (dl-bm 285.47 370.90 2.95 "d6")
  (dl-line "BAR_LABELS" 288.42 370.90 296.3 370.90)
  (dl-line "BAR_LABELS" 296.3 364.1 296.3 389.51)
  (dl-line "BAR_LABELS" 296.3 389.51 326.9 389.51)
  (foreach dx '(312.3 317.0 321.7 326.9)
    (dl-line "BAR_LABELS" dx 389.51 dx 371.40)
  )
  (dl-line "BAR_LABELS" 296.3 368.0 311.8 368.0)
  (dl-line "BAR_LABELS" 296.3 364.1 311.6 364.1)

  ;; Native 1:25 Dimension: 750 mm (346.03 .. 376.03 = 30.00 mm * 25 = 750!)
  (dl-dim-h "GFC_DIM_25" x-t2 x-750 363.77 369.65 358.77 "")

  (dl-text "TEXT_LABELS" 274.5 398.5 2.15 "END CROSS GIRDER REINF." 0.0 0 0 0.82)
  (dl-line "TEXT_LABELS" 329.0 399.0 344.0 399.0)
  (foreach xv '(332.5 336.1 339.7 343.3)
    (dl-line "TEXT_LABELS" xv 399.0 xv 371.4)
  )

  (dl-title-ul 339.53 322.50 4.80 "SECTION E-E" "(SCALE-1:25)")
)


;; ============================================================================
;; 8. VIEW 6 & VIEW 7: TOP HALF PLAN & BOTTOM HALF PLAN (SCALE 1:100)
;; ============================================================================
(defun dl-draw-deck-plan-base (x0 xs y1 y2 / yc yg1 yg3 x-xg x-tp1 x-tp2)
  (setq yc    (* 0.5 (+ y1 y2))
        yg1   (- yc 30.0)
        yg3   (+ yc 30.0)
        x-xg  (+ x0 4.0)
        x-tp1 (+ x0 23.0)
        x-tp2 (+ x0 43.0))

  ;; Outer Deck Slab Rectangle & 500mm Crash Barrier Edge Lines (4.50..5.00 mm @ 1:100)
  (dl-line "CONCRETE" x0 y1 xs y1)
  (dl-line "CONCRETE" x0 y2 xs y2)
  (dl-line "CONCRETE" x0 y1 x0 y2)
  (dl-line "CONCRETE" x0 (+ y1 5.0) xs (+ y1 5.0))
  (dl-line "CONCRETE" x0 (- y2 5.0) xs (- y2 5.0))

  ;; Hidden Precast Girders (3 Nos @ 3000 mm = 30.0 mm) & Cross Girders
  (foreach yg (list yg1 yc yg3)
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" x-xg (- yg 5.0) xs (- yg 5.0))
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" x-xg (+ yg 5.0) xs (+ yg 5.0))
    (dl-poly "CONCRETE_HIDDEN"
      (list (list x-xg (- yg 4.5)) (list x-tp1 (- yg 4.5)) (list x-tp2 (- yg 1.5)) (list xs (- yg 1.5)))
      nil
    )
    (dl-poly "CONCRETE_HIDDEN"
      (list (list x-xg (+ yg 4.5)) (list x-tp1 (+ yg 4.5)) (list x-tp2 (+ yg 1.5)) (list xs (+ yg 1.5)))
      nil
    )
  )
  ;; End Cross Girder & Intermediate Cross Girder at C/L of Symmetry
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (+ x0 1.2) (+ y1 5.0) (+ x0 1.2) (- y2 5.0))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" x-xg       (+ y1 5.0) x-xg       (- y2 5.0))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (- xs 1.5) (+ y1 5.0) (- xs 1.5) (- y2 5.0))

  ;; Full-length top & bottom d8 distribution range lines (y=228.53 & y=138.24)
  (dl-line "BAR_LABELS" x0 (+ y2 3.13) xs (+ y2 3.13))
  (dl-arrow "BAR_LABELS" (+ x0 3.5) (+ y2 3.13) x0 (+ y2 3.13) 1.7 0.52)
  (dl-arrow "BAR_LABELS" (- xs 3.5) (+ y2 3.13) xs (+ y2 3.13) 1.7 0.52)
  (dl-line "BAR_LABELS" x0 y2 x0 (+ y2 4.2))

  (dl-line "BAR_LABELS" x0 (- y1 3.13) xs (- y1 3.13))
  (dl-arrow "BAR_LABELS" (+ x0 3.5) (- y1 3.13) x0 (- y1 3.13) 1.7 0.52)
  (dl-arrow "BAR_LABELS" (- xs 3.5) (- y1 3.13) xs (- y1 3.13) 1.7 0.52)
  (dl-line "BAR_LABELS" x0 (- y1 4.2) x0 y1)

  ;; C/L OF SYMMETRY at right boundary xs
  (dl-symmetry-mark xs (- y1 7.0) (+ y2 13.5) (+ y2 11.2))
)

(defun dl-draw-top-half-plan ( / x0 xs y1 y2 x-6500 x-2850)
  ;; Scale 1:100 -> 22480 mm = 224.80 mm; 8400 mm = 84.00 mm; 6500 mm = 65.00 mm; 2850 mm = 28.50 mm; 500 mm = 5.00 mm
  (setq x0     35.98
        xs     260.78
        y1     141.37
        y2     225.37
        x-6500 (+ x0 65.00)
        x-2850 (- xs 28.50))

  (dl-draw-deck-plan-base x0 xs y1 y2)

  ;; Top longitudinal bars: d2 (full), d2a (6500 end), d2b (2850 mid), d5 (edge 4 Nos top & bot)
  (dl-line "REBAR_MAIN" (+ x0 0.5) 201.31 xs 201.31)
  (dl-line "REBAR_MAIN" (+ x0 0.5) 194.54 x-6500 194.54)
  (dl-line "REBAR_MAIN" x-2850     163.47 xs 163.47)

  (foreach dy '(0.9 1.85 2.8 3.75)
    (dl-line "REBAR_MAIN" (+ x0 0.5) (+ y1 dy) xs (+ y1 dy))
    (dl-line "REBAR_MAIN" (+ x0 0.5) (- y2 dy) xs (- y2 dy))
  )

  ;; Left-end transverse d6 bars (8 Nos in thickened end zone)
  (foreach dx '(1.02 2.12 3.18 4.24)
    (dl-line "REBAR_MAIN" (+ x0 dx) (+ y1 0.6) (+ x0 dx) (- y2 0.6))
  )

  ;; Representative transverse top bar d1 at x=177.20 + full-span horizontal distribution line at y=192.42!
  (dl-line "REBAR_MAIN" 177.20 (+ y1 0.6) 177.20 (- y2 0.6))
  (dl-line "BAR_LABELS" (+ x0 4.5) 192.42 (- xs 3.0) 192.42)
  (dl-arrow "BAR_LABELS" (+ x0 8.2) 192.42 (+ x0 4.5) 192.42 1.7 0.52)
  (dl-arrow "BAR_LABELS" (- xs 6.7) 192.42 (- xs 3.0) 192.42 1.7 0.52)
  (dl-dot-on "BAR_LABELS" 177.20 192.42 0.45)

  ;; Vertical distribution range lines for d2a, d2, d2b
  (dl-line "BAR_LABELS" 49.83  (+ y1 5.2) 49.83  (- y2 5.2))
  (dl-line "BAR_LABELS" 58.93  (+ y1 5.2) 58.93  (- y2 5.2))
  (dl-line "BAR_LABELS" 237.48 (+ y1 5.2) 237.48 (- y2 5.2))

  ;; Callouts on BAR_LABELS
  (dl-bm 54.63 234.21 3.05 "d2a")
  (dl-poly "BAR_LABELS" '((51.58 234.21) (49.83 234.21) (49.83 194.54)) nil)
  (dl-dot-on "BAR_LABELS" 49.83 194.54 0.42)

  (dl-bm 63.69 234.21 2.75 "d2")
  (dl-poly "BAR_LABELS" '((60.94 234.21) (58.93 234.21) (58.93 201.31)) nil)
  (dl-dot-on "BAR_LABELS" 58.93 201.31 0.42)

  ;; FIXED: Transverse top bar mark "d1" (NOT "d2"!) connected to horizontal d1 range line!
  (dl-bm 165.59 235.72 2.75 "d1")
  (dl-poly "BAR_LABELS" '((168.34 235.72) (173.27 235.72) (173.27 192.42)) nil)

  (dl-bm 227.48 233.66 3.05 "d2b")
  (dl-poly "BAR_LABELS" '((230.53 233.66) (237.48 233.66) (237.48 163.47)) nil)
  (dl-dot-on "BAR_LABELS" 237.48 163.47 0.42)

  ;; Edge d8 & 4-tick d5 callouts (top & bottom)
  (dl-bm 104.84 235.86 2.75 "d8")
  (dl-poly "BAR_LABELS" '((107.59 235.86) (110.5 235.86) (110.5 228.50)) nil)
  (dl-bm 143.70 233.32 2.75 "d5")
  (dl-line "BAR_LABELS" 127.0 233.32 140.95 233.32)
  (foreach xv '(127.0 129.5 132.0 134.5)
    (dl-line "BAR_LABELS" xv 233.32 xv (- y2 (nth (fix (/ (- xv 127.0) 2.5)) '(0.9 1.85 2.8 3.75))))
  )

  (dl-bm 104.84 131.00 2.75 "d8")
  (dl-poly "BAR_LABELS" '((107.59 131.00) (110.5 131.00) (110.5 138.24)) nil)
  (dl-bm 143.70 133.50 2.75 "d5")
  (dl-line "BAR_LABELS" 127.0 133.50 140.95 133.50)
  (foreach xv '(127.0 129.5 132.0 134.5)
    (dl-line "BAR_LABELS" xv 133.50 xv (+ y1 (nth (fix (/ (- xv 127.0) 2.5)) '(0.9 1.85 2.8 3.75))))
  )

  (dl-bm 31.26 158.09 2.75 "d6")
  (dl-poly "BAR_LABELS" '((31.26 160.84) (31.26 165.1) (40.22 165.1)) nil)

  ;; Native 1:100 Dimensions: 6500, 2850, and clean 500 (top & bottom)
  (dl-dim-h "GFC_DIM_100" x0     x-6500 194.54 194.54 196.49 "")
  (dl-dim-h "GFC_DIM_100" x-2850 xs     163.47 163.47 168.51 "")
  (dl-dim-v "GFC_DIM_100" (- y2 5.0) y2 117.2 117.2 115.0 "")
  (dl-dim-v "GFC_DIM_100" y1 (+ y1 5.0) 117.2 117.2 115.0 "")

  ;; Section Cut Markers A, B, C, D (hollow inner triangle!), E
  (dl-plan-cut-h (- x0 7.5) (+ x0 39.5) 219.50 "E" nil)
  (dl-plan-cut-h (- x0 7.5) (+ x0 39.5) 203.50 "C" nil)
  (dl-plan-cut-h (- x0 7.5) (+ x0 38.0) 182.08 "D" T)
  (dl-plan-cut-h (- x0 7.5) (+ xs 11.5) 167.39 "A" nil)
  (dl-plan-cut-v 190.88 y1 y2 "B")

  (dl-title-ul 149.86 114.20 5.00 "TOP HALF PLAN" "(SCALE 1:100)")
)

(defun dl-draw-bottom-half-plan ( / x0 xs y1 y2)
  (setq x0 341.21
        xs 566.01
        y1 141.37
        y2 225.37)

  (dl-draw-deck-plan-base x0 xs y1 y2)

  ;; Bottom bars: d3 (transverse + full horizontal range line), d4 (longitudinal + vertical range line), d5a (edge 4 Nos)
  (dl-line "REBAR_MAIN" 554.00 (+ y1 0.6) 554.00 (- y2 0.6))
  (dl-line "BAR_LABELS" (+ x0 4.5) 205.91 (- xs 3.0) 205.91)
  (dl-arrow "BAR_LABELS" (+ x0 8.2) 205.91 (+ x0 4.5) 205.91 1.7 0.52)
  (dl-arrow "BAR_LABELS" (- xs 6.7) 205.91 (- xs 3.0) 205.91 1.7 0.52)

  (dl-line "REBAR_MAIN" (+ x0 0.5) 196.72 xs 196.72)
  (dl-line "BAR_LABELS" 547.69 (+ y1 5.2) 547.69 (- y2 5.2))

  (foreach dy '(0.9 1.85 2.8 3.75)
    (dl-line "REBAR_MAIN" (+ x0 0.5) (+ y1 dy) xs (+ y1 dy))
    (dl-line "REBAR_MAIN" (+ x0 0.5) (- y2 dy) xs (- y2 dy))
  )

  ;; End-zone cranked & anchorage bars at left
  (foreach ey '(222.42 214.84 198.33 184.83 170.01 154.81 144.40)
    (dl-line "REBAR_STIRRUP" (+ x0 0.5) ey (+ x0 17.4) ey)
  )
  (foreach dx '(1.02 2.12 3.18 4.24)
    (dl-line "REBAR_MAIN" (+ x0 dx) (+ y1 0.6) (+ x0 dx) (- y2 0.6))
  )

  ;; Callouts on BAR_LABELS
  (dl-bm 583.97 205.97 3.05 "d3")
  (dl-line "BAR_LABELS" 563.0 205.91 580.92 205.91)
  (dl-dot-on "BAR_LABELS" 554.00 205.91 0.45)

  (dl-bm 542.99 234.97 2.75 "d4")
  (dl-poly "BAR_LABELS" '((545.74 234.97) (547.69 234.97) (547.69 196.72)) nil)
  (dl-dot-on "BAR_LABELS" 547.69 196.72 0.42)

  ;; Edge d8 & 4-tick d5a callouts (top & bottom)
  (dl-bm 410.02 235.86 2.75 "d8")
  (dl-poly "BAR_LABELS" '((412.77 235.86) (415.7 235.86) (415.7 228.50)) nil)
  (dl-bm 449.73 233.32 3.05 "d5a")
  (dl-line "BAR_LABELS" 432.5 233.32 446.68 233.32)
  (foreach xv '(432.5 435.0 437.5 440.0)
    (dl-line "BAR_LABELS" xv 233.32 xv (- y2 (nth (fix (/ (- xv 432.5) 2.5)) '(0.9 1.85 2.8 3.75))))
  )

  (dl-bm 410.02 131.00 2.75 "d8")
  (dl-poly "BAR_LABELS" '((412.77 131.00) (415.7 131.00) (415.7 138.24)) nil)
  (dl-bm 449.73 133.50 3.05 "d5a")
  (dl-line "BAR_LABELS" 432.5 133.50 446.68 133.50)
  (foreach xv '(432.5 435.0 437.5 440.0)
    (dl-line "BAR_LABELS" xv 133.50 xv (+ y1 (nth (fix (/ (- xv 432.5) 2.5)) '(0.9 1.85 2.8 3.75))))
  )

  ;; Left-end stacked bar-mark column (d4a, d6a, d7a, d7, d6a, d7a, d7, d6a, d6, d7a, d6a, d4a)
  (dl-leader-bm 336.53 232.26 3.00 "d4a" 347.96 222.42)
  (dl-leader-bm 336.44 218.67 3.00 "d6a" 343.60 218.67)
  (dl-leader-bm 334.24 210.80 3.00 "d7a" 347.96 214.84)
  (dl-leader-bm 334.24 199.80 2.85 "d7"  347.96 198.33)
  (dl-leader-bm 336.44 190.18 3.00 "d6a" 343.60 190.18)
  (dl-leader-bm 334.24 181.80 3.00 "d7a" 347.96 184.83)
  (dl-leader-bm 332.38 174.20 2.85 "d7"  347.96 170.01)
  (dl-leader-bm 336.44 166.50 3.00 "d6a" 343.60 166.50)
  (dl-leader-bm 336.44 158.09 2.75 "d6"  342.20 158.09)
  (dl-leader-bm 334.24 150.20 3.00 "d7a" 347.96 154.81)
  (dl-leader-bm 336.44 142.43 3.00 "d6a" 343.60 144.40)
  (dl-leader-bm 336.53 134.00 3.00 "d4a" 347.96 144.40)

  ;; Native 1:100 Dimensions: 500 top & bottom
  (dl-dim-v "GFC_DIM_100" (- y2 5.0) y2 422.4 422.4 420.2 "")
  (dl-dim-v "GFC_DIM_100" y1 (+ y1 5.0) 422.4 422.4 420.2 "")

  ;; Section Cut Markers A, B, C, D (hollow inner!), E
  (dl-plan-cut-h (- x0 15.0) (+ x0 39.5) 219.50 "E" nil)
  (dl-plan-cut-h (- x0 15.0) (+ x0 39.5) 203.50 "C" nil)
  (dl-plan-cut-h (- x0 15.0) (+ x0 38.0) 182.08 "D" T)
  (dl-plan-cut-h (- x0 15.0) (+ xs 11.5) 167.39 "A" nil)
  (dl-plan-cut-v 496.10 y1 y2 "B")

  (dl-title-ul 460.26 114.20 5.00 "BOTTOM HALF PLAN" "(SCALE 1:100)")
)


;; ============================================================================
;; 9. SCHEDULE OF BEAM REINFORCEMENT (d1 .. d8 — 14 ROWS WITH VECTOR SHAPES)
;; ============================================================================
(defun dl-sched-hooked-bar (ym htxt)
  (dl-poly "SCHEDULE_SHAPES"
    (list (list 794.24 (- ym 2.54)) (list 794.24 (+ ym 2.54)) (list 813.33 (+ ym 2.54)) (list 813.33 (- ym 2.54)))
    nil
  )
  (dl-text "SCHEDULE_TEXT" 793.1 (- ym 0.3) 2.00 htxt 0.0 2 2 0.82)
  (dl-text "SCHEDULE_TEXT" 814.5 (- ym 0.3) 2.00 htxt 0.0 0 2 0.82)
)

(defun dl-draw-schedule ( / x0 x1 x2 x3 x4 ytop yhdr ybot)
  (setq x0   720.03
        x1   732.01
        x2   752.03
        x3   781.33
        x4   827.09
        ytop 572.36
        yhdr 562.83
        ybot 447.40)

  (dl-text "VIEW_TITLES" 773.5 575.5 3.30 "SCHEDULE OF BEAM REINFORCEMENT" 0.0 1 0 0.88)
  (dl-line "VIEW_TITLES" 724.5 574.35 822.5 574.35)

  ;; Outer & vertical grid lines on SCHEDULE_GRID (Cyan ACI 4)
  (dl-rect "SCHEDULE_GRID" x0 ybot x4 ytop)
  (dl-line "SCHEDULE_GRID" x1 ybot x1 ytop)
  (dl-line "SCHEDULE_GRID" x2 ybot x2 ytop)
  (dl-line "SCHEDULE_GRID" x3 ybot x3 ytop)
  (dl-line "SCHEDULE_GRID" x0 yhdr x4 yhdr)

  ;; Column headers
  (dl-text "SCHEDULE_TEXT" 726.0 569.2 1.95 "BAR"           0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 726.0 565.8 1.95 "MKD."          0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 742.0 569.2 1.95 "DIA OF BAR"    0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 742.0 565.8 1.95 "(mm)"          0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 766.7 569.2 1.95 "SPACINGS/NOS." 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 766.7 565.8 1.95 "(mm)"          0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 804.2 567.5 2.05 "SHAPE"         0.0 1 2 0.84)

  ;; Exact horizontal row dividers matching reference sheet
  (foreach yr '(555.13 547.38 535.95 524.48 516.78 509.08 501.37 493.67 485.92 478.22 470.52 462.81 455.11)
    (dl-line "SCHEDULE_GRID" x0 yr x4 yr)
  )

  ;; Row 1: d1 (555.13..562.83)
  (dl-text "BAR_LABELS"    726.0 558.98 2.15 "d1"      0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 742.0 558.98 2.10 "12"      0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 766.7 558.98 2.05 "100 C/C" 0.0 1 2 0.84)
  (dl-sched-hooked-bar 558.81 "100")

  ;; Row 2: d2 (547.38..555.13)
  (dl-text "BAR_LABELS"    726.0 551.25 2.15 "d2"      0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 742.0 551.25 2.10 "10"      0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 766.7 551.25 2.05 "150 C/C" 0.0 1 2 0.84)
  (dl-sched-hooked-bar 551.11 "200")

  ;; Row 3: d2a (535.95..547.38)
  (dl-text "BAR_LABELS"    726.0 541.66 2.15 "d2a"     0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 742.0 541.66 2.10 "10"      0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 766.7 541.66 2.05 "150 C/C" 0.0 1 2 0.84)
  (dl-poly "SCHEDULE_SHAPES" '((794.24 540.86) (794.24 545.94) (813.33 545.94)) nil)
  (dl-text "SCHEDULE_TEXT" 793.1 543.4 2.00 "200"                   0.0 2 2 0.82)
  (dl-text "SCHEDULE_TEXT" 788.4 538.9 1.95 "(ALTERNATIVE WITH d2)" 0.0 0 2 0.80)

  ;; Row 4: d2b (524.48..535.95)
  (dl-text "BAR_LABELS"    726.0 530.21 2.15 "d2b"     0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 742.0 530.21 2.10 "10"      0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 766.7 530.21 2.05 "150 C/C" 0.0 1 2 0.84)
  (dl-poly "SCHEDULE_SHAPES" '((794.24 529.39) (794.24 534.47) (813.33 534.47)) nil)
  (dl-text "SCHEDULE_TEXT" 793.1 531.9 2.00 "100"                   0.0 2 2 0.82)
  (dl-text "SCHEDULE_TEXT" 788.4 527.4 1.95 "(ALTERNATIVE WITH d2)" 0.0 0 2 0.80)

  ;; Row 5: d3 (516.78..524.48)
  (dl-text "BAR_LABELS"    726.0 520.63 2.15 "d3"      0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 742.0 520.63 2.10 "12"      0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 766.7 520.63 2.05 "100 C/C" 0.0 1 2 0.84)
  (dl-poly "SCHEDULE_SHAPES" '((794.24 523.00) (794.24 517.92) (813.33 517.92) (813.33 523.00)) nil)
  (dl-text "SCHEDULE_TEXT" 793.1 520.6 2.00 "100" 0.0 2 2 0.82)
  (dl-text "SCHEDULE_TEXT" 814.5 520.6 2.00 "100" 0.0 0 2 0.82)

  ;; Row 6: d4 (509.08..516.78)
  (dl-text "BAR_LABELS"    726.0 512.93 2.15 "d4"      0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 742.0 512.93 2.10 "10"      0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 766.7 512.93 2.05 "150 C/C" 0.0 1 2 0.84)
  (dl-poly "SCHEDULE_SHAPES" '((794.24 515.30) (794.24 510.22) (813.33 510.22) (813.33 515.30)) nil)
  (dl-text "SCHEDULE_TEXT" 793.1 512.9 2.00 "100" 0.0 2 2 0.82)
  (dl-text "SCHEDULE_TEXT" 814.5 512.9 2.00 "100" 0.0 0 2 0.82)

  ;; Row 7: d4a (501.37..509.08) — cranked bar
  (dl-text "BAR_LABELS"    726.0 505.22 2.15 "d4a"     0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 742.0 505.22 2.10 "10"      0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 766.7 505.22 2.05 "150 C/C" 0.0 1 2 0.84)
  (dl-poly "SCHEDULE_SHAPES" '((794.24 507.59) (794.24 502.52) (801.73 502.52) (813.33 507.59)) nil)
  (dl-text "SCHEDULE_TEXT" 793.1 505.1 2.00 "200" 0.0 2 2 0.82)

  ;; Row 8: d5 (493.67..501.37)
  (dl-text "BAR_LABELS"    726.0 497.52 2.15 "d5"     0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 742.0 497.52 2.10 "16"     0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 766.7 497.52 2.05 "4 NOS." 0.0 1 2 0.84)
  (dl-sched-hooked-bar 497.35 "100")

  ;; Row 9: d5a (485.92..493.67) — stepped/cranked bar
  (dl-text "BAR_LABELS"    726.0 489.80 2.15 "d5a"    0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 742.0 489.80 2.10 "16"     0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 766.7 489.80 2.05 "4 NOS." 0.0 1 2 0.84)
  (dl-poly "SCHEDULE_SHAPES"
    '((794.24 491.00) (794.24 487.07) (798.0 487.07) (800.4 488.4) (807.2 488.4) (809.6 487.07) (813.33 487.07) (813.33 491.00))
    nil
  )
  (dl-text "SCHEDULE_TEXT" 793.1 489.7 2.00 "100" 0.0 2 2 0.82)
  (dl-text "SCHEDULE_TEXT" 814.5 489.7 2.00 "100" 0.0 0 2 0.82)

  ;; Row 10: d6 (478.22..485.92)
  (dl-text "BAR_LABELS"    726.0 482.07 2.15 "d6"     0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 742.0 482.07 2.10 "16"     0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 766.7 482.07 2.05 "8 NOS." 0.0 1 2 0.84)
  (dl-sched-hooked-bar 481.94 "100")

  ;; Row 11: d6a (470.52..478.22) — L-hook + slash + straight bar
  (dl-text "BAR_LABELS"    726.0 474.37 2.15 "d6a"     0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 742.0 474.37 2.10 "16"      0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 766.7 474.37 2.05 "10 NOS." 0.0 1 2 0.84)
  (dl-poly "SCHEDULE_SHAPES" '((794.24 472.34) (794.24 475.51) (802.96 475.51)) nil)
  (dl-line "SCHEDULE_SHAPES" 802.87 471.62 806.09 476.40)
  (dl-line "SCHEDULE_SHAPES" 806.68 473.52 818.32 473.52)
  (dl-text "SCHEDULE_TEXT" 793.1 474.1 2.00 "100" 0.0 2 2 0.82)

  ;; Row 12: d7 (462.81..470.52) — exact U-hairpin
  (dl-text "BAR_LABELS"    726.0 466.66 2.15 "d7"      0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 742.0 466.66 2.10 "12"      0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 766.7 466.66 2.05 "150 C/C" 0.0 1 2 0.84)
  (dl-poly "SCHEDULE_SHAPES" '((798.47 466.54) (794.24 466.54) (794.24 468.65) (803.68 468.65) (803.68 464.34)) nil)

  ;; Row 13: d7a (455.11..462.81) — 250 bottom return bar
  (dl-text "BAR_LABELS"    726.0 458.96 2.15 "d7a"     0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 742.0 458.96 2.10 "12"      0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 766.7 458.96 2.05 "150 C/C" 0.0 1 2 0.84)
  (dl-poly "SCHEDULE_SHAPES" '((798.47 458.83) (794.24 458.83) (794.24 460.95) (805.50 460.95)) nil)
  (dl-text "SCHEDULE_TEXT" 796.4 456.6 1.85 "250" 0.0 1 2 0.82)

  ;; Row 14: d8 (447.40..455.11) — C-channel cantilever U-bar
  (dl-text "BAR_LABELS"    726.0 451.25 2.15 "d8"      0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 742.0 451.25 2.10 "12"      0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 766.7 451.25 2.05 "200 C/C" 0.0 1 2 0.84)
  (dl-poly "SCHEDULE_SHAPES" '((800.21 452.53) (794.24 452.53) (794.24 449.65) (800.21 449.65)) nil)
)


;; ============================================================================
;; 10. NOTES:- (1..5) & IRC:112 TENSION / COMPRESSION ZONE LAP DIAGRAMS
;; ============================================================================
(defun dl-draw-lap-zone-diagrams ( / )
  ;; Exact A1 reference coordinates matching RF DETAILS OF DECK SLAB.pdf (x=688..828, y=155..332)
  ;; Sub-diagram 1: (AS PER DRAWING)
  (dl-line "NOTES" 696.20 323.51 776.16 323.51)
  (dl-arrow "NOTES" 701.40 323.51 696.20 323.51 2.2 0.65)
  (dl-arrow "NOTES" 770.95 323.51 776.16 323.51 2.2 0.65)
  (dl-text "NOTES" 750.5 327.8 2.60 "d1 @ SPACING St" 0.0 1 0 0.84)
  (dl-line "NOTES" 732.35 327.15 768.6 327.15)
  (dl-line "NOTES" 725.07 303.36 725.07 332.23)
  (dl-circle "NOTES" 725.07 323.51 0.85)

  (dl-rect "SCHEDULE_SHAPES" 708.73 317.71 792.80 319.55)
  (dl-rect "SCHEDULE_SHAPES" 692.34 312.13 774.13 313.97)

  (dl-line "DIMENSIONS" 708.73 317.71 708.73 303.83)
  (dl-line "DIMENSIONS" 774.13 312.13 774.13 303.83)
  (dl-line "DIMENSIONS" 708.73 305.40 774.13 305.40)
  (dl-arrow "DIMENSIONS" 713.5 305.40 708.73 305.40 2.1 0.62)
  (dl-arrow "DIMENSIONS" 769.3 305.40 774.13 305.40 2.1 0.62)
  (dl-text "NOTES" 741.4 306.8 2.45 "LAP LENGTH = Lp" 0.0 1 0 0.82)

  ;; Right angled bracket (AS PER DRAWING)
  (dl-poly "NOTES" '((799.8 332.8) (803.08 329.78) (803.08 304.76) (799.8 301.7)) nil)
  (dl-text "NOTES" 808.5 317.2 2.45 "(AS PER"   90.0 1 2 0.82)
  (dl-text "NOTES" 812.8 317.2 2.45 "DRAWING)"  90.0 1 2 0.82)

  ;; Sub-diagram 2: (TENSION ZONE) (TO BE DONE AT SITE)
  (foreach seg (list (list 687.0 708.73 "d1@St")
                     (list 708.73 730.53 "2St/3")
                     (list 730.53 752.33 "d1@St")
                     (list 752.33 774.13 "2St/3")
                     (list 774.13 795.80 "d1@St"))
    (dl-line "NOTES" (car seg) 282.07 (cadr seg) 282.07)
    (dl-arrow "NOTES" (+ (car seg) 3.2) 282.07 (car seg) 282.07 1.85 0.56)
    (dl-arrow "NOTES" (- (cadr seg) 3.2) 282.07 (cadr seg) 282.07 1.85 0.56)
    (dl-text "NOTES" (* 0.5 (+ (car seg) (cadr seg))) 283.6 2.35 (caddr seg) 0.0 1 0 0.82)
  )
  (dl-text "NOTES" 719.6 287.8 2.35 "d1@" 0.0 1 0 0.82)
  (dl-text "NOTES" 763.2 287.8 2.35 "d1@" 0.0 1 0 0.82)

  (dl-rect "SCHEDULE_SHAPES" 708.73 273.50 792.80 275.30)
  (dl-rect "SCHEDULE_SHAPES" 692.34 267.90 774.13 269.70)

  (foreach xp '(708.73 730.53 752.33 774.13)
    (dl-line "DIMENSIONS" xp 283.68 xp 256.17)
  )
  (foreach seg '((708.73 730.53) (730.53 752.33) (752.33 774.13))
    (dl-line "DIMENSIONS" (car seg) 257.78 (cadr seg) 257.78)
    (dl-arrow "DIMENSIONS" (+ (car seg) 3.2) 257.78 (car seg) 257.78 1.85 0.56)
    (dl-arrow "DIMENSIONS" (- (cadr seg) 3.2) 257.78 (cadr seg) 257.78 1.85 0.56)
    (dl-text "NOTES" (* 0.5 (+ (car seg) (cadr seg))) 259.4 2.40 "Lp/3" 0.0 1 0 0.82)
  )
  (dl-text "NOTES" 741.4 249.8 2.55 "(TENSION ZONE)" 0.0 1 0 0.84)

  (dl-poly "NOTES" '((799.8 286.2) (803.08 283.17) (803.08 258.20) (799.8 255.2)) nil)
  (dl-text "NOTES" 808.0 270.7 2.35 "(TO BE"   90.0 1 2 0.80)
  (dl-text "NOTES" 812.0 270.7 2.35 "DONE AT"  90.0 1 2 0.80)
  (dl-text "NOTES" 816.0 270.7 2.35 "SITE)"    90.0 1 2 0.80)

  ;; Sub-diagram 3: (COMPRESSION ZONE)
  (dl-line "DIMENSIONS" 743.18 205.92 743.18 240.00)
  (dl-line "DIMENSIONS" 754.11 205.42 754.11 240.00)
  (dl-line "DIMENSIONS" 743.18 238.20 754.11 238.20)
  (dl-arrow "DIMENSIONS" 746.2 238.20 743.18 238.20 1.65 0.52)
  (dl-arrow "DIMENSIONS" 751.1 238.20 754.11 238.20 1.65 0.52)
  (dl-text "NOTES" 748.6 240.0 2.30 "<=150mm" 0.0 1 0 0.82)

  (foreach seg (list (list 721.50 743.18 "d1@St")
                     (list 743.18 764.99 "2St/3")
                     (list 764.99 786.79 "d1@St")
                     (list 786.79 808.59 "2St/3")
                     (list 808.59 830.20 "d1@St"))
    (dl-line "NOTES" (car seg) 225.40 (cadr seg) 225.40)
    (dl-arrow "NOTES" (+ (car seg) 3.2) 225.40 (car seg) 225.40 1.85 0.56)
    (dl-arrow "NOTES" (- (cadr seg) 3.2) 225.40 (cadr seg) 225.40 1.85 0.56)
    (dl-text "NOTES" (* 0.5 (+ (car seg) (cadr seg))) 226.9 2.30 (caddr seg) 0.0 1 0 0.82)
  )
  (dl-text "NOTES" 754.1 231.0 2.30 "d1@" 0.0 1 0 0.82)
  (dl-text "NOTES" 797.7 231.0 2.30 "d1@" 0.0 1 0 0.82)

  (dl-rect "SCHEDULE_SHAPES" 754.11 217.35 831.50 219.17)
  (dl-rect "SCHEDULE_SHAPES" 733.50 211.60 797.71 213.42)
  (dl-text "NOTES" 776.0 206.5 2.30 "(COMPRESSION ZONE)" 0.0 1 0 0.80)

  (foreach xp '(743.18 764.99 786.79 808.59)
    (dl-line "DIMENSIONS" xp 227.00 xp 192.38)
  )
  (dl-line "DIMENSIONS" 724.47 193.99 827.30 193.99)
  (dl-arrow "DIMENSIONS" 739.5 193.99 743.18 193.99 1.85 0.56)
  (dl-arrow "DIMENSIONS" 746.8 193.99 743.18 193.99 1.85 0.56)
  (dl-arrow "DIMENSIONS" 761.3 193.99 764.99 193.99 1.85 0.56)
  (dl-arrow "DIMENSIONS" 768.6 193.99 764.99 193.99 1.85 0.56)
  (dl-arrow "DIMENSIONS" 783.1 193.99 786.79 193.99 1.85 0.56)
  (dl-arrow "DIMENSIONS" 790.4 193.99 786.79 193.99 1.85 0.56)
  (dl-arrow "DIMENSIONS" 804.9 193.99 808.59 193.99 1.85 0.56)
  (dl-arrow "DIMENSIONS" 812.2 193.99 808.59 193.99 1.85 0.56)
  (dl-text "NOTES" 754.1 195.6 2.25 "Lp/3+4%%c" 0.0 1 0 0.78)
  (dl-text "NOTES" 775.9 195.6 2.30 "Lp/3"      0.0 1 0 0.80)
  (dl-text "NOTES" 797.7 195.6 2.25 "Lp/3+4%%c" 0.0 1 0 0.78)

  (dl-text "NOTES" 694.5 204.2 2.30 "AT LEAST ONE BAR"  0.0 1 0 0.80)
  (dl-text "NOTES" 694.5 200.4 2.30 "BEYOND LAPPING"    0.0 1 0 0.80)
  (dl-text "NOTES" 694.5 196.6 2.30 "ZONE ON BOTH SIDE" 0.0 1 0 0.80)
  (dl-poly "NOTES" '((716.47 202.37) (725.24 202.37) (725.24 208.21) (742.8 208.21)) nil)
  (dl-arrow "NOTES" 739.2 208.21 742.8 208.21 1.8 0.54)

  ;; WHERE legend
  (dl-text "NOTES" 686.5 182.5 2.40 "WHERE,"                                   0.0 0 0 0.82)
  (dl-text "NOTES" 686.5 178.2 2.40 "d1 = DIA OF TRANSVERSE REINFORCEMENT"     0.0 0 0 0.82)
  (dl-text "NOTES" 686.5 173.9 2.40 "St = SPACING OF TRANSVERSE REINFORCEMENT" 0.0 0 0 0.82)
)

(defun dl-draw-notes ( / xn yn notes-list cur-y)
  (setq xn 670.10 yn 416.80)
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
  (setq cur-y 409.50)
  (foreach item notes-list
    (dl-text "NOTES" (+ xn (car item)) cur-y 2.42 (cadr item) 0.0 0 0 0.81)
    (setq cur-y (- cur-y 5.25))
  )

  ;; Lap zone diagrams below Note 5
  (dl-draw-lap-zone-diagrams)
)


;; ============================================================================
;; 11. A1 SHEET BORDER & DESIGN LINE CONSULTANCY TITLE BLOCK
;; ============================================================================
(defun dl-draw-a1-border-and-titleblock (t1 t2 drgno)
  (dl-rect "BORDER" 0.00 3.17 840.93 590.68)
  (dl-rect "BORDER" 0.55 5.21 839.11 588.87)
  (dl-line "TITLEBLOCK" 0.55 49.23 839.11 49.23)

  (foreach xv '(112.48 209.93 310.59 436.06 597.31 635.41 686.97 717.40)
    (dl-line "TITLEBLOCK" xv 5.21 xv 49.23)
  )

  ;; 1. Revision Grid (left — exact 7 rows)
  (dl-line "TITLEBLOCK" 10.08 5.21 10.08 49.23)
  (dl-line "TITLEBLOCK" 31.33 5.21 31.33 49.23)
  (foreach yr '(10.12 15.70 21.29 26.88 32.47 38.05 43.64)
    (dl-line "TITLEBLOCK" 0.55 yr 112.48 yr)
  )
  (dl-text "TITLEBLOCK_TEXT"  5.31 7.66 2.15 "REV"  0.0 1 2 0.82)
  (dl-text "TITLEBLOCK_TEXT" 20.70 7.66 2.15 "DATE" 0.0 1 2 0.82)
  (dl-text "TITLEBLOCK_TEXT" 71.90 7.66 2.15 "DESCRIPTION OF REVISIONS" 0.0 1 2 0.82)

  ;; 2. CLIENT / AUTHORITY
  (dl-text "TITLEBLOCK_TEXT" 114.2 45.8 2.25 "CLIENT / AUTHORITY :"   0.0 0 0 0.84)
  (dl-text "TITLEBLOCK_TEXT" 149.0 30.8 2.65 "EXECUTIVE ENGINEER"     0.0 0 0 0.86)
  (dl-text "TITLEBLOCK_TEXT" 149.0 25.0 2.65 "PWD R&B DIVISION KATRA" 0.0 0 0 0.86)
  (dl-text "TITLEBLOCK_TEXT" 149.0 19.2 2.65 "JAMMU"                  0.0 0 0 0.86)

  ;; 3. PROJECT
  (dl-text "TITLEBLOCK_TEXT" 211.8 45.8 2.25 "PROJECT :" 0.0 0 0 0.84)
  (dl-text "TITLEBLOCK_TEXT" 214.2 33.2 2.35 "CONSTRUCTION OF 45 m SPAN PSC I-GIRDER"  0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 214.2 28.0 2.35 "DOUBLE LANE STANDALONE BRIDGE NEAR"      0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 214.2 22.8 2.35 "UPGRADATION OF ROAD OF KOTLI TO SHIKARI" 0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 214.2 17.6 2.35 "Km 6th RD 925-975"                       0.0 0 0 0.82)

  ;; 4. CONSULTANT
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

  ;; 5. DRAWN / DESIGNED / CHECKED / APPROVED / DATE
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

  ;; 6. STATUS / TITLE / DRG. NO. (with exact 717.40 divider & clean title!)
  (dl-line "TITLEBLOCK" 686.97 36.40 839.11 36.40)
  (dl-line "TITLEBLOCK" 686.97 19.64 839.11 19.64)
  (dl-text "TITLEBLOCK_TEXT" 688.8 42.5 2.65 "STATUS   :" 0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 778.2 42.5 3.35 "REASI J&K"  0.0 1 2 0.88)

  (dl-text "TITLEBLOCK_TEXT" 688.8 28.0 2.65 "TITLE     :" 0.0 0 2 0.84)
  (if (and t2 (> (strlen t2) 0))
    (progn
      (dl-text "TITLEBLOCK_TEXT" 778.2 31.2 2.70 t1 0.0 1 2 0.84)
      (dl-text "TITLEBLOCK_TEXT" 778.2 25.4 2.70 t2 0.0 1 2 0.84)
    )
    (dl-text "TITLEBLOCK_TEXT" 778.2 31.2 2.70 t1 0.0 1 2 0.84)
  )

  (dl-text "TITLEBLOCK_TEXT" 688.8 12.4 2.65 "DRG. NO. :" 0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 778.2 12.4 2.95 drgno        0.0 1 2 0.86)
)


;; ============================================================================
;; 12. MASTER COMMANDS: DECKSLAB  &  DLSD
;; ============================================================================
(defun c:DECKSLAB ( / *error* old-cmd old-osm old-fil old-lay old-col old-lt old-lts)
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

  (princ "\n[Design Line] Setting up 26 colored semantic layers & metric DimStyles (1:25, 1:50, 1:100)...")
  (dl-setup-layers-and-styles '(25 50 100))

  (princ "\n[Design Line] Generating 45m Span Deck Slab Reinforcement Details (S07)...")
  (dl-draw-section-aa)
  (dl-draw-section-bb)
  (dl-draw-section-cc)
  (dl-draw-section-dd)
  (dl-draw-section-ee)
  (dl-draw-top-half-plan)
  (dl-draw-bottom-half-plan)
  (dl-draw-schedule)
  (dl-draw-notes)
  (dl-draw-a1-border-and-titleblock
    "REINFORCEMENT DETAILS OF DECK SLAB"
    ""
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
  (princ "\n[Design Line] SUCCESS! S07 Deck Slab Reinforcement sheet generated.")
  (princ)
)

(defun c:DLSD () (c:DECKSLAB))

(princ "\n======================================================================")
(princ "\n DESIGN LINE AutoLISP Loaded: S07_RF_DETAILS_OF_DECK_SLAB.lsp")
(princ "\n Type  DECKSLAB  (or  DLSD ) and press ENTER to generate the drawing.")

;;; --- Zero-Click AutoCAD Vector PDF Plotter (Type PDFNOW or PDFCOLOR) ---
(vl-load-com)
(setq *DL_ACTIVE_SHEET* "S07_RF_DETAILS_OF_DECK_SLAB")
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
