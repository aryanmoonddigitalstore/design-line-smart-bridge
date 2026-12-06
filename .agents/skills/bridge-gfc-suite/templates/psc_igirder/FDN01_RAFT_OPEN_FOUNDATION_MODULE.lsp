;; ============================================================================
;; DESIGN LINE CONSULTANCY SERVICES — STANDALONE MODULAR FOUNDATION AUTOLISP
;; FILE    : 03_Foundation_Raft_and_GAD\FDN01_RAFT_OPEN_FOUNDATION_MODULE.lsp
;; MODULE  : SWAPPABLE RAFT / OPEN FOUNDATION MODULE (12500 x 8400 x 2000->1000 mm)
;; SHEET   : A1 LANDSCAPE (841 x 594 mm)
;;           * Raft / Open Footing Elevation Section A-A  : SCALE 1:50 (GFC_DIM_50)
;;           * Plan of Raft / Open Footing Reinforcement  : SCALE 1:50 (GFC_DIM_50)
;;           * Complete Reinforcement Schedule (f1..f7 & Starter Dowels s1..s1b)
;; COMMANDS: RAFTFDN  and  DLSD
;; ============================================================================

;; ----------------------------------------------------------------------------
;; 0. MODULAR FOUNDATION PARAMETERS & COMPLETE REBAR REGISTER (SWAPPABLE API)
;; ----------------------------------------------------------------------------
(setq *DL_PARAMS*
  '(("MODULE_ID"           . "FDN01_RAFT_OPEN_FOUNDATION_MODULE")
    ("FOUNDATION_TYPE"     . "RAFT_OPEN_FOOTING")
    ("FOOTING_LENGTH_MM"   . 12500)
    ("TOE_PROJECTION_MM"   . 2500)
    ("STEM_THICKNESS_MM"   . 1000)
    ("HEEL_PROJECTION_MM"  . 9000)
    ("FOOTING_WIDTH_MM"    . 8400)
    ("DEPTH_AT_EDGE_MM"    . 1000)
    ("DEPTH_AT_STEM_MM"    . 2000)
    ("CURTAILMENT_STEP_MM" . 500)
    ("HAUNCH_CHAMFER_MM"   . 300)
    ("PCC_THICKNESS_MM"    . 100)
    ("PCC_OFFSET_MM"       . 150)
    ("CONCRETE_GRADE_FDN"  . "M35")
    ("CONCRETE_GRADE_PCC"  . "M15")
    ("STEEL_GRADE"         . "Fe-550D")
    ("CLEAR_COVER_MM"      . 75)
    ("SBC_ASSUMED_TM2"     . 35.0)
    ("FDN_LVL_M"           . 1542.803)
    ("GL_LVL_M"            . 1546.803)))

(setq *DL_BARS*
  '(("f1"  ("dia" . 12) ("spacing" . "125 C/C") ("nos" . "100 NOS.") ("cut_len" . 8850)
           ("face" . "BOTTOM_LONGITUDINAL")
           ("hooks" . "300 UP BOTH ENDS")
           ("role" . "Bottom longitudinal distribution reinforcement along 8400 mm width"))
    ("f2"  ("dia" . 32) ("spacing" . "290 C/C (ALT. f2a)") ("nos" . "29 NOS.") ("cut_len" . 12950)
           ("face" . "BOTTOM_TRANSVERSE_MAIN")
           ("hooks" . "300 UP BOTH ENDS")
           ("role" . "Full-length bottom main flexural U-bar across 12500 mm"))
    ("f2a" ("dia" . 20) ("spacing" . "290 C/C (ALT. f2)") ("nos" . "29 NOS.") ("cut_len" . 4225)
           ("face" . "BOTTOM_TRANSVERSE_CURTAILED")
           ("hooks" . "300 UP AT TOE + CURTAILED 500 PAST STEM")
           ("role" . "Alternate curtailed bottom flexural L-bar under toe & stem"))
    ("f3"  ("dia" . 16) ("spacing" . "125 C/C") ("nos" . "100 NOS.") ("cut_len" . 8850)
           ("face" . "TOP_LONGITUDINAL")
           ("hooks" . "300 DOWN BOTH ENDS")
           ("role" . "Top longitudinal distribution reinforcement along tapered top mat"))
    ("f4"  ("dia" . 32) ("spacing" . "145 C/C (ALT. f4a)") ("nos" . "58 NOS.") ("cut_len" . 13205)
           ("face" . "TOP_TRANSVERSE_MAIN")
           ("hooks" . "300 DOWN BOTH ENDS")
           ("role" . "Full-length top main cantilever heel flexural bar following 2000->1000 taper"))
    ("f4a" ("dia" . 25) ("spacing" . "145 C/C (ALT. f4)") ("nos" . "58 NOS.") ("cut_len" . 10465)
           ("face" . "TOP_TRANSVERSE_CURTAILED")
           ("hooks" . "300 DOWN AT TOE + CURTAILED ON HEEL")
           ("role" . "Alternate curtailed top cantilever flexural bar"))
    ("f5"  ("dia" . 12) ("spacing" . "END SKIN") ("nos" . "2x3 = 6") ("cut_len" . 8850)
           ("face" . "TOE_AND_HEEL_END_FACES")
           ("hooks" . "300 HORIZONTAL RETURN BOTH ENDS")
           ("role" . "Longitudinal side-face skin bars on 1000 mm vertical toe & heel faces"))
    ("f6"  ("dia" . 12) ("spacing" . "SIDE SKIN") ("nos" . "2x3 = 6") ("cut_len" . 12950)
           ("face" . "TRANSVERSE_SIDE_FACES")
           ("hooks" . "300 HORIZONTAL RETURN BOTH ENDS")
           ("role" . "Transverse side-face skin bars on both 12500 mm side faces"))
    ("f7"  ("dia" . 10) ("spacing" . "290x290 C/C") ("nos" . "1247 NOS.") ("cut_len" . 1650)
           ("face" . "VERTICAL_SHEAR_TIES")
           ("hooks" . "STANDARD 180/90 VERTICAL C-LINKS")
           ("role" . "Vertical two-way shear & mat-tie links connecting bottom & top mats"))
    ("s1"  ("dia" . 20) ("spacing" . "100 C/C (1ST LYR)") ("nos" . "84 NOS.") ("cut_len" . 4650)
           ("face" . "STEM_EARTH_OUTER")
           ("hooks" . "400 HORIZONTAL BASE LEG + 400 TOP")
           ("role" . "Abutment shaft earth-face primary vertical starter dowel"))
    ("s1a" ("dia" . 20) ("spacing" . "100 C/C (2ND LYR)") ("nos" . "84 NOS.") ("cut_len" . 2850)
           ("face" . "STEM_EARTH_INNER")
           ("hooks" . "400 HORIZONTAL BASE LEG")
           ("role" . "Abutment shaft earth-face second-layer curtailed starter dowel"))
    ("s1b" ("dia" . 20) ("spacing" . "100 C/C") ("nos" . "84 NOS.") ("cut_len" . 4450)
           ("face" . "STEM_FRONT_FACE")
           ("hooks" . "300 HORIZONTAL BASE LEG + 300 TOP")
           ("role" . "Abutment shaft front/other-face vertical starter dowel"))))

;; ============================================================================
;; SHARED GOLD-STANDARD AUTOLISP FOUNDATION BLOCK (COPY INTO EVERY STANDALONE .LSP)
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
  (setvar "DIMTXT"   2.05)
  (setvar "DIMASZ"   1.90)
  (setvar "DIMEXE"   1.05)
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

;; K-139: consultant A2->A1 (1.478x) plot text parity - layer-wise text cap-height factor
(setq *DL_TXT_K* 1.6)
(defun dl-text-scale (lay)
  (cond ((or (= lay "SCHEDULE_TEXT") (= lay "NOTES") (= lay "TEXT_LABELS")) *DL_TXT_K*)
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

(defun dl-title-ul (cx y h txt scale-txt)
  (dl-text "VIEW_TITLES" cx y h txt 0.0 1 0 0.88)
  (setq halfw (* 0.43 h (strlen txt)))
  (dl-line "VIEW_TITLES" (- cx halfw) (- y (* 0.32 h)) (+ cx halfw) (- y (* 0.32 h)))
  (if (and scale-txt (> (strlen scale-txt) 0))
    (dl-text "VIEW_TITLES" cx (- y (* 1.35 h)) (* 0.72 h) scale-txt 0.0 1 0 0.85)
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
  (dl-text "BAR_LABELS" cx cy (* r 0.72) lbl 0.0 1 2 0.82)
)

(defun dl-leader-bm (cx cy r lbl tx ty)
  (dl-bm cx cy r lbl)
  (setq dx (- tx cx) dy (- ty cy) d (sqrt (+ (* dx dx) (* dy dy))))
  (if (> d (+ r 0.2))
    (progn
      (setq sx (+ cx (* r (/ dx d))) sy (+ cy (* r (/ dy d))))
      (dl-line "BAR_LABELS" sx sy tx ty)
      (dl-arrow "BAR_LABELS" sx sy tx ty 1.65 0.58)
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

(defun dl-level-mark (lay x y txt)
  (dl-solid3 lay x y (- x 2.2) (+ y 3.6) (+ x 2.2) (+ y 3.6))
  (dl-line lay (- x 4.0) y (+ x 18.0) y)
  (dl-text lay (+ x 2.8) (+ y 4.2) 2.2 txt 0.0 0 0 0.84)
)

(defun dl-axis-bubble (cx cy r lbl yline1 yline2)
  (dl-circle "SECTION_CENTER" cx cy r)
  (dl-text "SECTION_CENTER" cx cy (* r 0.72) lbl 0.0 1 2 0.85)
  (dl-ltype-line "SECTION_CENTER" "CENTER" cx yline1 cx yline2)
)

(defun dl-draw-a1-border-and-titleblock (t1 t2 t3 drgno)
  ;; Outer A1 sheet frame (841 x 594 mm) + inner working border
  (dl-rect "BORDER" 0.0 0.0 841.0 594.0)
  (dl-rect "BORDER" 1.87 5.21 839.13 588.87)
  (dl-line "TITLEBLOCK" 1.87 49.24 839.13 49.24)

  ;; Vertical dividers across title strip
  (foreach xv '(112.95 210.42 311.50 436.20 597.32 642.16 686.99)
    (dl-line "TITLEBLOCK" xv 5.21 xv 49.24)
  )

  ;; 1. Revision Grid (left)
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
  (dl-text "TITLEBLOCK_TEXT" 776.0 32.6 2.15 t1 0.0 1 2 0.80)
  (dl-text "TITLEBLOCK_TEXT" 776.0 27.8 2.15 t2 0.0 1 2 0.80)
  (dl-text "TITLEBLOCK_TEXT" 776.0 22.8 2.15 t3 0.0 1 2 0.82)

  (dl-text "TITLEBLOCK_TEXT" 689.5 12.4 2.5  "DRG. NO. :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 776.0 12.4 2.5  drgno        0.0 1 2 0.84)
)


;; ----------------------------------------------------------------------------
;; ADDITIONAL HELPERS FOR RAFT FOUNDATION REINFORCEMENT DETAILING
;; ----------------------------------------------------------------------------
(defun dl-break-h (lay x1 x2 y)
  (setq xm (* 0.5 (+ x1 x2)))
  (dl-poly lay
    (list (list x1 y) (list (- xm 1.6) y) (list (- xm 0.7) (+ y 1.5))
          (list (+ xm 0.7) (- y 1.5)) (list (+ xm 1.6) y) (list x2 y))
    nil)
)

(defun dl-sec-flag-v (x y lbl dir-right)
  (setq sgn (if dir-right 1.0 -1.0))
  (dl-circle "SECTION_CENTER" x y 4.2)
  (dl-line "SECTION_CENTER" (- x 4.2) y (+ x 4.2) y)
  (dl-text "SECTION_CENTER" x (+ y 1.8) 2.6 lbl 0.0 1 2 0.85)
  (dl-text "SECTION_CENTER" x (- y 1.9) 2.2 "-" 0.0 1 2 0.85)
  (dl-solid3 "SECTION_CENTER" (+ x (* sgn 4.2)) (+ y 3.2) (+ x (* sgn 4.2)) (- y 3.2) (+ x (* sgn 8.2)) y)
)

;; ----------------------------------------------------------------------------
;; 1. RAFT / OPEN FOOTING ELEVATION SECTION A-A (SCALE 1:50)
;; ----------------------------------------------------------------------------
(defun dl-draw-raft-elevation ()
  ;; Scale 1:50 -> 1 mm = 50 mm
  ;; 12500 mm = 250.00 mm (2500 toe = 50.0 + 1000 stem = 20.0 + 9000 heel = 180.0)
  (setq sc 50.0
        x0    68.00                        ;; Left toe face
        x1    (+ x0 (/ 2500.0 sc))         ;; 118.00 (Stem front/river face)
        x2    (+ x1 (/ 1000.0 sc))         ;; 138.00 (Stem earth/rear face)
        x3    (+ x2 (/ 9000.0 sc))         ;; 318.00 (Right heel face; x3 - x0 = 250.0 -> 12500!)
        y-fdn 434.00                       ;; Founding level 1542.803M
        y-pcc (- y-fdn (/ 100.0 sc))       ;; 432.00 (100mm M15 PCC)
        y-edg (+ y-fdn (/ 1000.0 sc))      ;; 454.00 (1000mm vertical edge)
        y-top (+ y-fdn (/ 2000.0 sc))      ;; 474.00 (2000mm max footing depth)
        y-stm 524.00                       ;; Stem starter cut height
        cov   (/ 75.0 sc))                 ;; 1.50 mm (75mm clear cover)

  ;; 100mm M15 PCC Levelling Course (with 150mm = 3.0mm projection each side)
  (dl-rect "CONCRETE" (- x0 3.0) y-pcc (+ x3 3.0) y-fdn)
  (dl-hatch-rect-45 "HATCH" (- x0 3.0) y-pcc (+ x3 3.0) y-fdn 2.2)

  ;; Tapered Raft / Open Footing Concrete Outline + Abutment Stem Starter
  (dl-poly "CONCRETE"
    (list (list x0 y-fdn) (list x3 y-fdn) (list x3 y-edg) (list x2 y-top)
          (list x2 y-stm) (list x1 y-stm) (list x1 y-top) (list x0 y-edg))
    T)
  ;; Construction joint line across stem base + top break line
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" x1 y-top x2 y-top)
  (dl-break-h "CONCRETE_HIDDEN" (- x1 3.5) (+ x2 3.5) y-stm)
  ;; Stem centerline
  (dl-ltype-line "SECTION_CENTER" "CENTER" (* 0.5 (+ x1 x2)) (- y-pcc 6.0) (* 0.5 (+ x1 x2)) (+ y-stm 8.0))

  ;; ---- BOTTOM REINFORCEMENT MAT: f2 + f2a (REBAR_MAIN) & f1 DOTS (REBAR_DOT) ----
  (setq yb-bar (+ y-fdn cov)
        xb-L   (+ x0 cov)
        xb-R   (- x3 cov))
  ;; f2 full-width U-bar with 300mm (6.0mm) upward hooks at both ends
  (dl-poly "REBAR_MAIN"
    (list (list xb-L (+ yb-bar 6.0)) (list xb-L yb-bar)
          (list xb-R yb-bar) (list xb-R (+ yb-bar 6.0)))
    nil)
  ;; f2a curtailed bar (300mm upward hook at toe + curtailed 500mm = 10.0mm past stem earth face!)
  (setq x-curt-b (+ x2 (/ 500.0 sc)))      ;; 148.00 (500mm past stem earth face!)
  (dl-poly "REBAR_HIDDEN"
    (list (list (+ xb-L 0.75) (+ yb-bar 5.8))
          (list (+ xb-L 0.75) (+ yb-bar 0.85))
          (list x-curt-b (+ yb-bar 0.85))
          (list (+ x-curt-b 1.2) (+ yb-bar 2.2)))
    nil)

  ;; f1 (12 dia @ 125 c/c -> 2.50 mm pitch) bottom longitudinal distribution dots
  (setq dx (+ xb-L 2.0))
  (while (< dx (- xb-R 1.5))
    (dl-dot dx (+ yb-bar 0.65) 0.36)
    (setq dx (+ dx 5.0))
  )

  ;; ---- TOP REINFORCEMENT MAT: f4 + f4a (REBAR_MAIN) & f3 DOTS (REBAR_DOT) ----
  (setq yt-edg (- y-edg cov)
        yt-top (- y-top cov))
  ;; f4 full-width tapered inverted U-bar with 300mm (6.0mm) downward legs
  (dl-poly "REBAR_MAIN"
    (list (list (+ xb-L 0.6) (- yt-edg 6.0))
          (list (+ xb-L 0.6) yt-edg)
          (list x1 yt-top)
          (list x2 yt-top)
          (list (- xb-R 0.6) yt-edg)
          (list (- xb-R 0.6) (- yt-edg 6.0)))
    nil)
  ;; f4a curtailed top bar (from toe hook across stem, curtailed 6500mm past stem on heel)
  (setq x-curt-t (- x1 (/ 500.0 sc))       ;; 108.00 (500mm step dimension on toe side)
        x-f4a-end (- xb-R (/ 2500.0 sc))
        y-f4a-end (- yt-top (* (- yt-top yt-edg) (/ (- x-f4a-end x2) (- (- xb-R 0.6) x2)))))
  (dl-poly "REBAR_HIDDEN"
    (list (list (+ xb-L 1.3) (- yt-edg 5.5))
          (list (+ xb-L 1.3) (- yt-edg 0.75))
          (list x1 (- yt-top 0.75))
          (list x2 (- yt-top 0.75))
          (list x-f4a-end (- y-f4a-end 0.75))
          (list (- x-f4a-end 1.2) (- y-f4a-end 2.2)))
    nil)

  ;; f3 (16 dia @ 125 c/c) top longitudinal distribution dots along tapered top surface
  (setq s 0)
  (while (<= s 8)
    (setq px (+ xb-L 2.5 (* s 5.8))
          py (- (+ yt-edg (* (- yt-top yt-edg) (/ (- px (+ xb-L 0.6)) (- x1 (+ xb-L 0.6))))) 0.65))
    (dl-dot px py 0.38)
    (setq s (1+ s))
  )
  (dl-dot (- (* 0.5 (+ x1 x2)) 4.5) (- yt-top 0.65) 0.38)
  (dl-dot (+ (* 0.5 (+ x1 x2)) 4.5) (- yt-top 0.65) 0.38)
  (setq s 0)
  (while (<= s 28)
    (setq px (+ x2 3.0 (* s 6.0))
          py (- yt-top (* (- yt-top yt-edg) (/ (- px x2) (- (- xb-R 0.6) x2))) 0.65))
    (dl-dot px py 0.38)
    (setq s (1+ s))
  )

  ;; ---- SIDE FACE SKIN BARS f5 (2x3 NOS ON TOE & HEEL VERTICAL FACES) ----
  (foreach dy '(4.8 9.2 13.6)
    (dl-dot (+ xb-L 1.4) (+ yb-bar dy) 0.40)
    (dl-dot (- xb-R 1.4) (+ yb-bar dy) 0.40)
  )

  ;; ---- VERTICAL TWO-WAY SHEAR LINKS f7 (10 DIA @ 290 C/C = 5.80 mm) ----
  (foreach lx '(82.0 93.6 105.2 155.0 172.4 189.8 207.2 224.6 242.0 259.4 276.8 294.2 305.8)
    (setq ly-top
      (cond
        ((< lx x1) (+ yt-edg (* (- yt-top yt-edg) (/ (- lx (+ xb-L 0.6)) (- x1 (+ xb-L 0.6))))))
        ((> lx x2) (- yt-top (* (- yt-top yt-edg) (/ (- lx x2) (- (- xb-R 0.6) x2)))))
        (T         yt-top)
      )
    )
    (dl-poly "REBAR_STIRRUP"
      (list (list (+ lx 0.9) (+ yb-bar 1.8)) (list lx yb-bar)
            (list lx ly-top) (list (+ lx 0.9) (- ly-top 1.8)))
      nil)
  )

  ;; ---- ABUTMENT STEM STARTER DOWELS (s1b FRONT, s1 & s1a EARTH FACE) ----
  (setq xs-f  (+ x1 1.5)                   ;; s1b front/other face main starter bar
        xs-e2 (- x2 3.2)                   ;; s1a second curtailed earth-face layer
        xs-e1 (- x2 1.5))                  ;; s1 primary outer earth-face layer
  ;; s1b: 300mm (6.0mm) base leg left into toe + full starter height
  (dl-poly "REBAR_MAIN" (list (list (- xs-f 6.0) (+ yb-bar 1.2)) (list xs-f (+ yb-bar 1.2)) (list xs-f (- y-stm 1.5))) nil)
  ;; s1: 400mm (8.0mm) base leg left + full starter height on earth face
  (dl-poly "REBAR_MAIN" (list (list (- xs-e1 8.0) (+ yb-bar 1.2)) (list xs-e1 (+ yb-bar 1.2)) (list xs-e1 (- y-stm 1.5))) nil)
  ;; s1a: 400mm (8.0mm) base leg left + curtailed in stem with tick on earth face
  (dl-poly "REBAR_WEB_SKIN"
    (list (list (- xs-e2 8.0) (+ yb-bar 1.75)) (list xs-e2 (+ yb-bar 1.75))
          (list xs-e2 (- y-stm 14.0)) (list (- xs-e2 1.5) (- y-stm 15.6)))
    nil)

  ;; Reference horizontal stem binders & cross-links (detailed in SUB-02)
  (setq sy (+ y-top 4.0))
  (while (< sy (- y-stm 3.0))
    (dl-dot (+ xs-f 0.6) sy 0.36)
    (dl-dot (- xs-e1 0.6) sy 0.36)
    (dl-line "REBAR_STIRRUP" xs-f (+ sy 1.8) xs-e1 (+ sy 1.8))
    (setq sy (+ sy 6.5))
  )

  ;; ---- NATIVE DIMENSIONS ON ELEVATION (GFC_DIM_50 -> EXACT 1:50!) ----
  ;; Bottom: 2500 + 1000 + 9000 = 12500
  (dl-dim-h "GFC_DIM_50" x0 x1 y-pcc y-pcc 415.0 "")
  (dl-dim-h "GFC_DIM_50" x1 x2 y-pcc y-pcc 415.0 "")
  (dl-dim-h "GFC_DIM_50" x2 x3 y-pcc y-pcc 415.0 "")
  (dl-dim-h "GFC_DIM_50" x0 x3 415.0 415.0 406.5 "")

  ;; Left Vertical: 1000 + 1000 = 2000; Right Heel PCC: 100 (clean, zero overlap!)
  (dl-dim-v "GFC_DIM_50" y-fdn y-edg x0 x0 (- x0 10.5) "")
  (dl-dim-v "GFC_DIM_50" y-edg y-top x0 x1 (- x0 10.5) "")
  (dl-dim-v "GFC_DIM_50" y-fdn y-top (- x0 10.5) (- x0 10.5) (- x0 18.5) "")
  (dl-dim-v "GFC_DIM_50" y-pcc y-fdn (+ x3 3.0) (+ x3 3.0) (+ x3 10.5) "100")

  ;; Curtailment step 500 dimensions (top & bottom)
  (dl-dim-h "GFC_DIM_50" x-curt-t x1 y-top y-top (+ y-top 7.5) "")
  (dl-dim-h "GFC_DIM_50" x2 x-curt-b y-fdn y-fdn (- y-fdn 7.5) "")
  ;; Stem thickness 1000 at top
  (dl-dim-h "GFC_DIM_50" x1 x2 y-stm y-stm (+ y-stm 8.5) "")

  ;; ---- CIRCULAR BAR-MARK CALLOUTS ON ELEVATION (100% 1:1 SCHEDULE PARITY!) ----
  ;; Bottom & side-face callouts: f5, f2, f2a, f1, f7
  (dl-leader-bm 74.0  423.5 3.1 "f5"  (+ xb-L 1.4) (+ yb-bar 4.8))
  (dl-leader-bm 94.0  423.5 3.1 "f2"  94.0  yb-bar)
  (dl-leader-bm 112.0 423.5 3.3 "f2a" 112.0 (+ yb-bar 0.85))
  (dl-leader-bm 156.0 423.5 3.3 "f2a" 145.5 (+ yb-bar 0.85))
  (dl-leader-bm 192.0 423.5 3.1 "f1"  189.5 (+ yb-bar 0.65))
  (dl-leader-bm 226.0 423.5 3.1 "f7"  224.6 (+ yb-bar 8.0))
  (dl-leader-bm 268.0 423.5 3.1 "f2"  264.0 yb-bar)
  (dl-leader-bm 331.5 450.0 3.1 "f5"  (- xb-R 1.4) (+ yb-bar 9.2))

  ;; Top slope callouts: f4, f4a, f3 (clear of 500 curtailment dim!)
  (dl-leader-bm 76.0  475.0 3.1 "f4"  86.0  460.8)
  (dl-leader-bm 87.5  483.0 3.3 "f4a" 96.0  464.2)
  (dl-leader-bm 99.0  491.0 3.1 "f3"  101.1 466.2)
  (dl-bm 212.0 478.0 3.1 "f4")
  (dl-text "BAR_LABELS" 218.2 478.0 2.3 "+" 0.0 1 2 0.85)
  (dl-bm 224.8 478.0 3.3 "f4a")
  (dl-line "BAR_LABELS" 212.0 474.9 206.0 464.2)
  (dl-arrow "BAR_LABELS" 209.0 469.5 206.0 464.2 1.7 0.56)

  ;; Stem starter dowel callouts: ONLY scheduled s1b (front), s1 & s1a (earth) — zero orphan marks!
  (dl-leader-bm 103.0 512.0 3.3 "s1b" xs-f  512.0)
  (dl-leader-bm 156.0 516.5 3.1 "s1"  xs-e1 516.5)
  (dl-leader-bm 156.0 506.0 3.3 "s1a" xs-e2 506.0)
  ;; Clean reference pointer for stem horizontal binders & cross-links (detailed in SUB-02)
  (dl-line "TEXT_LABELS" 152.0 494.0 (- xs-e1 0.6) 494.0)
  (dl-arrow "TEXT_LABELS" 146.0 494.0 (- xs-e1 0.6) 494.0 1.55 0.52)
  (dl-text "TEXT_LABELS" 153.5 495.5 1.85 "STEM HORZ. BARS & LINKS" 0.0 0 2 0.82)
  (dl-text "TEXT_LABELS" 153.5 491.6 1.80 "(REFER DRG. SUB-02)"     0.0 0 2 0.82)

  ;; Founding Level & Ground Level Notes
  (dl-level-mark "TEXT_LABELS" 338.0 y-fdn "FDN LVL.=1542.803M")
  (dl-text "TEXT_LABELS" 262.0 496.0 2.15 "M35 RCC TAPERED RAFT / OPEN FOOTING" 0.0 1 0 0.84)
  (dl-text "TEXT_LABELS" 262.0 492.2 2.00 "(100mm THK. M15 PCC LEVELLING COURSE)" 0.0 1 0 0.82)

  ;; View Title
  (dl-title-ul 193.0 395.5 3.8 "RAFT / OPEN FOOTING ELEVATION SECTION A-A" "(SCALE 1:50)")
)

;; ----------------------------------------------------------------------------
;; 2. PLAN OF RAFT / OPEN FOOTING REINFORCEMENT (SCALE 1:50)
;; ----------------------------------------------------------------------------
(defun dl-draw-raft-plan ()
  ;; Full un-broken 1:50 Plan: 12500 x 8400 mm = 250.00 x 168.00 mm, aligned 1:1 with Elevation!
  (setq sc 50.0
        x0   68.00
        x1   (+ x0 (/ 2500.0 sc))          ;; 118.00 (Stem front face)
        x2   (+ x1 (/ 1000.0 sc))          ;; 138.00 (Stem earth face)
        x3   (+ x2 (/ 9000.0 sc))          ;; 318.00 (Heel face)
        yB   144.00
        yT   (+ yB (/ 8400.0 sc))          ;; 312.00 (168.00 mm = 8400 mm!)
        ym   (* 0.5 (+ yB yT))             ;; 228.00
        cov  (/ 75.0 sc)                   ;; 1.50 mm
        x-cb (+ x2 (/ 500.0 sc))           ;; 148.00 (500mm bottom curtailment)
        x-ct (- x1 (/ 500.0 sc)))          ;; 108.00 (500mm top curtailment step)

  ;; PCC Outer Outline (150mm = 3.0mm around all 4 sides)
  (dl-rect "CONCRETE_HIDDEN" (- x0 3.0) (- yB 3.0) (+ x3 3.0) (+ yT 3.0))
  ;; Main Raft / Open Footing Concrete Outline (12500 x 8400)
  (dl-rect "CONCRETE" x0 yB x3 yT)
  ;; Hidden / Starter Stem Projection (1000mm wide + 300x300 haunches at corners)
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" x1 yB x1 yT)
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" x2 (+ yB 17.0) x2 (- yT 17.0))
  ;; Return wall footprint lines (850mm = 17.00 mm along top & bottom edges of heel)
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" x2 (+ yB 17.0) x3 (+ yB 17.0))
  (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" x2 (- yT 17.0) x3 (- yT 17.0))
  ;; 300 x 300 corner haunches inside stem-return wall junction
  (dl-line "CONCRETE_HIDDEN" x2 (+ yB 23.0) (+ x2 6.0) (+ yB 17.0))
  (dl-line "CONCRETE_HIDDEN" x2 (- yT 23.0) (+ x2 6.0) (- yT 17.0))

  ;; Centerlines of Footing & Section A-A Cut Flags
  (dl-ltype-line "SECTION_CENTER" "CENTER" (- x0 8.0) ym (+ x3 8.0) ym)
  (dl-ltype-line "SECTION_CENTER" "CENTER" (* 0.5 (+ x1 x2)) (- yB 6.0) (* 0.5 (+ x1 x2)) (+ yT 8.0))
  (dl-sec-flag-v (- x0 14.0) ym "A" T)
  (dl-sec-flag-v (+ x3 14.0) ym "A" nil)

  ;; Traffic Direction Banner above Plan
  (dl-text "VIEW_TITLES" 193.0 366.0 3.1 "TRAFFIC  DIRECTION" 0.0 1 2 0.88)
  (dl-line "VIEW_TITLES" 142.0 366.0 158.0 366.0)
  (dl-arrow "VIEW_TITLES" 152.0 366.0 142.0 366.0 3.2 1.2)
  (dl-line "VIEW_TITLES" 228.0 366.0 244.0 366.0)
  (dl-arrow "VIEW_TITLES" 234.0 366.0 244.0 366.0 3.2 1.2)

  ;; ---- REPRESENTATIVE REINFORCEMENT BARS IN PLAN (TOP = SOLID, BOTTOM = DASHED) ----
  ;; 1. Transverse Main Bars (parallel to 12500 axis):
  ;;    f4 (Top full-width solid, y = 278.0)
  (dl-line "REBAR_MAIN" (+ x0 cov) 278.0 (- x3 cov) 278.0)
  (dl-line "REBAR_MAIN" (+ x0 cov) 278.0 (+ x0 cov 2.5) 275.8)
  (dl-line "REBAR_MAIN" (- x3 cov) 278.0 (- x3 cov 2.5) 275.8)

  ;;    f4a (Top curtailed solid, y = 258.0: from x0+cov to x3-50.0)
  (dl-line "REBAR_MAIN" (+ x0 cov) 258.0 (- x3 50.0) 258.0)
  (dl-line "REBAR_MAIN" (+ x0 cov) 258.0 (+ x0 cov 2.5) 255.8)
  (dl-line "REBAR_MAIN" (- x3 50.0) 258.0 (- x3 52.0) 256.0)

  ;;    f2 (Bottom full-width dashed, y = 202.0)
  (dl-ltype-line "REBAR_HIDDEN" "DASHED" (+ x0 cov) 202.0 (- x3 cov) 202.0)
  (dl-line "REBAR_HIDDEN" (+ x0 cov) 202.0 (+ x0 cov 2.5) 204.2)
  (dl-line "REBAR_HIDDEN" (- x3 cov) 202.0 (- x3 cov 2.5) 204.2)

  ;;    f2a (Bottom curtailed dashed under toe + stem, y = 180.0: from x0+cov to x-cb = 148.0)
  (dl-ltype-line "REBAR_HIDDEN" "DASHED" (+ x0 cov) 180.0 x-cb 180.0)
  (dl-line "REBAR_HIDDEN" (+ x0 cov) 180.0 (+ x0 cov 2.5) 182.2)
  (dl-line "REBAR_HIDDEN" x-cb 180.0 (- x-cb 2.0) 182.0)
  ;; Curtailment dashed line at x-cb (500mm from stem earth face) & x-ct (500mm from stem front face)
  (dl-ltype-line "REBAR_STIRRUP" "DASHED" x-cb (+ yB 8.0) x-cb (- yT 8.0))
  (dl-ltype-line "REBAR_STIRRUP" "DASHED" x-ct (+ yB 8.0) x-ct (- yT 8.0))
  (dl-dim-h "GFC_DIM_50" x2 x-cb 190.0 190.0 190.0 "500(TYP.)")
  (dl-dim-h "GFC_DIM_50" x-ct x1 268.0 268.0 268.0 "500(TYP.)")

  ;; 2. Longitudinal Distribution Bars (parallel to 8400 axis):
  ;;    f3 (Top solid vertical lines at x = 96.0 & x = 232.0)
  (foreach vx '(96.0 232.0)
    (dl-line "REBAR_WEB_SKIN" vx (+ yB cov) vx (- yT cov))
    (dl-line "REBAR_WEB_SKIN" vx (+ yB cov) (+ vx 2.2) (+ yB cov 2.2))
    (dl-line "REBAR_WEB_SKIN" vx (- yT cov) (+ vx 2.2) (- yT cov 2.2))
  )
  ;;    f1 (Bottom dashed vertical lines at x = 84.0 & x = 266.0 — wide clear of 500(TYP.)!)
  (foreach vx '(84.0 266.0)
    (dl-ltype-line "REBAR_HIDDEN" "DASHED" vx (+ yB cov) vx (- yT cov))
    (dl-line "REBAR_HIDDEN" vx (+ yB cov) (- vx 2.2) (+ yB cov 2.2))
    (dl-line "REBAR_HIDDEN" vx (- yT cov) (- vx 2.2) (- yT cov 2.2))
  )

  ;; 3. Perimeter Side-Face Skin Bars f5 (along y-axis on left/right edges) & f6 (along x-axis on top/bottom edges)
  (dl-line "REBAR_STIRRUP" (+ x0 2.6) (+ yB cov) (+ x0 2.6) (- yT cov))
  (dl-line "REBAR_STIRRUP" (- x3 2.6) (+ yB cov) (- x3 2.6) (- yT cov))
  (dl-line "REBAR_STIRRUP" (+ x0 cov) (+ yB 2.6) (- x3 cov) (+ yB 2.6))
  (dl-line "REBAR_STIRRUP" (+ x0 cov) (- yT 2.6) (- x3 cov) (- yT 2.6))

  ;; ---- NATIVE DIMENSIONS ON PLAN (GFC_DIM_50 -> 12500 x 8400) ----
  (dl-dim-v "GFC_DIM_50" yB yT x0 x0 (- x0 25.0) "8400 (FOOTING WIDTH)")
  (dl-dim-h "GFC_DIM_50" x0 x1 yB yB 118.0 "")
  (dl-dim-h "GFC_DIM_50" x1 x2 yB yB 118.0 "")
  (dl-dim-h "GFC_DIM_50" x2 x3 yB yB 118.0 "")
  (dl-dim-h "GFC_DIM_50" x0 x3 118.0 118.0 109.5 "")

  ;; ---- BAR-MARK CALLOUTS AROUND PLAN (BAR_LABELS Yellow ACI 2) ----
  (dl-leader-bm 76.0  344.0 3.1 "f5"  (+ x0 2.6) (- yT 12.0))
  (dl-leader-bm 138.0 344.0 3.1 "f6"  138.0 (- yT 2.6))
  (dl-leader-bm 176.0 344.0 3.1 "f4"  176.0 278.0)
  (dl-leader-bm 198.0 344.0 3.3 "f4a" 198.0 258.0)
  (dl-leader-bm 232.0 344.0 3.1 "f3"  232.0 (- yT 10.0))
  (dl-leader-bm 266.0 344.0 3.1 "f1"  266.0 (- yT 10.0))
  (dl-leader-bm 310.0 344.0 3.1 "f5"  (- x3 2.6) (- yT 12.0))

  ;; Left, Right & Bottom callouts for f2a, f2, f6
  (dl-leader-bm 55.5  180.0 3.3 "f2a" (+ x0 cov 4.5) 180.0)
  (dl-leader-bm 344.0 202.0 3.1 "f2"  (- x3 10.0) 202.0)
  (dl-leader-bm 344.0 156.0 3.1 "f6"  (- x3 14.0) (+ yB 2.6))

  ;; View Title & Clarity Subtitle
  (dl-title-ul 193.0 91.5 3.8 "PLAN OF RAFT / OPEN FOOTING REINFORCEMENT" "(SCALE 1:50)")
  (dl-text "TEXT_LABELS" 193.0 81.5 2.05 "(SHEAR LINKS 'f7' OMITTED IN PLAN FOR CLARITY)" 0.0 1 0 0.84)
)

;; ----------------------------------------------------------------------------
;; 3. SCHEDULE OF RAFT REINFORCEMENT (BAR MARK | DIA | SPACING | NO. OF BARS | CUT LENGTH | VECTOR BAR SHAPE)
;; ----------------------------------------------------------------------------
(defun dl-draw-raft-schedule ()
  (setq x0 398.0 x1 420.0 x2 440.0 x3 508.0 x4 556.0 x5 604.0 x6 824.0
        yT 558.0)

  (dl-title-ul 611.0 564.5 3.6 "SCHEDULE OF RAFT REINFORCEMENT" "")

  ;; Header Band & Segmented Vertical Dividers (6 columns, unbroken sub-header banners!)
  (dl-rect "SCHEDULE_GRID" x0 238.0 x6 yT)
  (dl-line "SCHEDULE_GRID" x0 544.0 x6 544.0)
  (foreach xv (list x1 x2 x3 x4 x5)
    (dl-line "SCHEDULE_GRID" xv 544.0 xv yT)
    (dl-line "SCHEDULE_GRID" xv 338.0 xv 536.0)
    (dl-line "SCHEDULE_GRID" xv 238.0 xv 330.0)
  )
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ x0 x1)) 553.0 1.95 "BAR"        0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ x0 x1)) 548.5 1.95 "MARK"       0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ x1 x2)) 553.0 1.95 "DIA"        0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ x1 x2)) 548.5 1.95 "(mm)"       0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ x2 x3)) 550.8 2.00 "SPACING"    0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ x3 x4)) 553.0 1.95 "NO. OF"     0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ x3 x4)) 548.5 1.95 "BARS"       0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ x4 x5)) 553.0 1.95 "CUT LENGTH" 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ x4 x5)) 548.5 1.95 "(mm)"       0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" (* 0.5 (+ x5 x6)) 550.8 2.05 "VECTOR BAR SHAPE (IS:2502)" 0.0 1 2 0.84)

  ;; Section Sub-header 1: ABUTMENT RAFT / OPEN FOOTING (f1..f7)
  (dl-line "SCHEDULE_GRID" x0 536.0 x6 536.0)
  (dl-text "VIEW_TITLES" (+ x0 3.0) 540.0 2.2 "A. RAFT / OPEN FOOTING CAGE (f1 TO f7):-" 0.0 0 2 0.86)

  ;; 9 Footing Rows (height = 22.0 mm each -> 536 down to 338)
  (setq r-idx 1)
  (while (<= r-idx 9)
    (dl-line "SCHEDULE_GRID" x0 (- 536.0 (* r-idx 22.0)) x6 (- 536.0 (* r-idx 22.0)))
    (setq r-idx (1+ r-idx))
  )

  ;; Row f1 (y = 514..536, mid = 525)
  (dl-bm 409.0 525.0 3.1 "f1")
  (dl-text "SCHEDULE_TEXT" 430.0 525.0 2.10 "12"       0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT" 474.0 525.0 2.00 "125 C/C"  0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 532.0 525.0 2.00 "100 NOS." 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 580.0 525.0 2.05 "8850"     0.0 1 2 0.85)
  (dl-poly "SCHEDULE_SHAPES" '((668.0 531.0) (668.0 523.5) (758.0 523.5) (758.0 531.0)) nil)
  (dl-text "SCHEDULE_TEXT" 660.0 527.2 1.80 "300"  0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 713.0 526.0 1.80 "8250" 0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 766.0 527.2 1.80 "300"  0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 713.0 518.2 1.75 "BOT. LONG. DIST. (8400 WIDTH)" 0.0 1 2 0.80)

  ;; Row f2 (y = 492..514, mid = 503)
  (dl-bm 409.0 503.0 3.1 "f2")
  (dl-text "SCHEDULE_TEXT" 430.0 503.0 2.10 "32"             0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT" 474.0 505.2 1.95 "290 C/C"        0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 474.0 500.5 1.75 "(ALT. WITH f2a)" 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 532.0 503.0 2.00 "29 NOS."        0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 580.0 503.0 2.05 "12950"          0.0 1 2 0.85)
  (dl-poly "SCHEDULE_SHAPES" '((662.0 509.0) (662.0 501.5) (764.0 501.5) (764.0 509.0)) nil)
  (dl-text "SCHEDULE_TEXT" 654.0 505.2 1.80 "300"   0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 713.0 504.0 1.80 "12350" 0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 772.0 505.2 1.80 "300"   0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 713.0 496.2 1.75 "BOT. TRANS. MAIN (FULL 12500)" 0.0 1 2 0.80)

  ;; Row f2a (y = 470..492, mid = 481)
  (dl-bm 409.0 481.0 3.3 "f2a")
  (dl-text "SCHEDULE_TEXT" 430.0 481.0 2.10 "20"            0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT" 474.0 483.2 1.95 "290 C/C"       0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 474.0 478.5 1.75 "(ALT. WITH f2)" 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 532.0 481.0 2.00 "29 NOS."       0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 580.0 481.0 2.05 "4225"          0.0 1 2 0.85)
  (dl-poly "SCHEDULE_SHAPES" '((674.0 487.0) (674.0 479.5) (748.0 479.5)) nil)
  (dl-text "SCHEDULE_TEXT" 666.0 483.2 1.80 "300"  0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 713.0 482.2 1.80 "3925" 0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 713.0 474.2 1.75 "BOT. CURTAILED (TOE + 500 PAST STEM)" 0.0 1 2 0.80)

  ;; Row f3 (y = 448..470, mid = 459)
  (dl-bm 409.0 459.0 3.1 "f3")
  (dl-text "SCHEDULE_TEXT" 430.0 459.0 2.10 "16"       0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT" 474.0 459.0 2.00 "125 C/C"  0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 532.0 459.0 2.00 "100 NOS." 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 580.0 459.0 2.05 "8850"     0.0 1 2 0.85)
  (dl-poly "SCHEDULE_SHAPES" '((668.0 457.5) (668.0 465.0) (758.0 465.0) (758.0 457.5)) nil)
  (dl-text "SCHEDULE_TEXT" 660.0 461.2 1.80 "300"  0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 713.0 461.8 1.80 "8250" 0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 766.0 461.2 1.80 "300"  0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 713.0 452.2 1.75 "TOP LONG. DIST. (TAPERED MAT)" 0.0 1 2 0.80)

  ;; Row f4 (y = 426..448, mid = 437)
  (dl-bm 409.0 437.0 3.1 "f4")
  (dl-text "SCHEDULE_TEXT" 430.0 437.0 2.10 "32"             0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT" 474.0 439.2 1.95 "145 C/C"        0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 474.0 434.5 1.75 "(ALT. WITH f4a)" 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 532.0 437.0 2.00 "58 NOS."        0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 580.0 437.0 2.05 "13205"          0.0 1 2 0.85)
  (dl-poly "SCHEDULE_SHAPES" '((662.0 434.0) (662.0 439.5) (688.0 443.5) (704.0 443.5) (764.0 439.5) (764.0 434.0)) nil)
  (dl-text "SCHEDULE_TEXT" 654.0 437.0 1.80 "300"   0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 713.0 439.2 1.75 "12605" 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 772.0 437.0 1.80 "300"   0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 713.0 430.2 1.75 "TOP TRANS. MAIN TAPERED (2000->1000)" 0.0 1 2 0.80)

  ;; Row f4a (y = 404..426, mid = 415)
  (dl-bm 409.0 415.0 3.3 "f4a")
  (dl-text "SCHEDULE_TEXT" 430.0 415.0 2.10 "25"            0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT" 474.0 417.2 1.95 "145 C/C"       0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 474.0 412.5 1.75 "(ALT. WITH f4)" 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 532.0 415.0 2.00 "58 NOS."       0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 580.0 415.0 2.05 "10465"         0.0 1 2 0.85)
  (dl-poly "SCHEDULE_SHAPES" '((662.0 412.0) (662.0 417.5) (688.0 421.5) (704.0 421.5) (746.0 418.8)) nil)
  (dl-text "SCHEDULE_TEXT" 654.0 415.0 1.80 "300"   0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 713.0 417.2 1.75 "10165" 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 713.0 408.2 1.75 "TOP TRANS. CURTAILED (TOE HOOK + HEEL)" 0.0 1 2 0.80)

  ;; Row f5 (y = 382..404, mid = 393)
  (dl-bm 409.0 393.0 3.1 "f5")
  (dl-text "SCHEDULE_TEXT" 430.0 393.0 2.10 "12"       0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT" 474.0 393.0 1.95 "END SKIN" 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 532.0 393.0 2.00 "2x3 = 6"  0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 580.0 393.0 2.05 "8850"     0.0 1 2 0.85)
  (dl-poly "SCHEDULE_SHAPES" '((668.0 391.5) (668.0 399.0) (758.0 399.0) (758.0 391.5)) nil)
  (dl-text "SCHEDULE_TEXT" 660.0 395.2 1.80 "300"  0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 713.0 395.8 1.80 "8250" 0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 766.0 395.2 1.80 "300"  0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 713.0 386.2 1.75 "TOE & HEEL END-FACE SKIN BARS" 0.0 1 2 0.80)

  ;; Row f6 (y = 360..382, mid = 371)
  (dl-bm 409.0 371.0 3.1 "f6")
  (dl-text "SCHEDULE_TEXT" 430.0 371.0 2.10 "12"        0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT" 474.0 371.0 1.95 "SIDE SKIN" 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 532.0 371.0 2.00 "2x3 = 6"   0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 580.0 371.0 2.05 "12950"     0.0 1 2 0.85)
  (dl-poly "SCHEDULE_SHAPES" '((662.0 369.5) (662.0 377.0) (764.0 377.0) (764.0 369.5)) nil)
  (dl-text "SCHEDULE_TEXT" 654.0 373.2 1.80 "300"   0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 713.0 373.8 1.80 "12350" 0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 772.0 373.2 1.80 "300"   0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 713.0 364.2 1.75 "TRANSVERSE SIDE-FACE SKIN BARS" 0.0 1 2 0.80)

  ;; Row f7 (y = 338..360, mid = 349)
  (dl-bm 409.0 349.0 3.1 "f7")
  (dl-text "SCHEDULE_TEXT" 430.0 349.0 2.10 "10"        0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT" 474.0 351.2 1.85 "290 C/C x" 0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 474.0 346.5 1.85 "290 C/C"   0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 532.0 349.0 1.95 "1247 NOS." 0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 580.0 351.2 1.95 "1650"      0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 580.0 346.5 1.70 "(AVG.)"    0.0 1 2 0.80)
  (dl-poly "SCHEDULE_SHAPES" '((684.5 354.5) (681.0 356.5) (681.0 341.5) (684.5 343.5)) nil)
  (dl-text "SCHEDULE_TEXT" 691.0 351.2 1.80 "VARIES (850..1850)" 0.0 0 2 0.82)
  (dl-text "SCHEDULE_TEXT" 691.0 346.2 1.75 "VERTICAL TWO-WAY SHEAR C-LINKS" 0.0 0 2 0.80)

  ;; Section Sub-header 2: ABUTMENT SHAFT STARTER DOWELS (s1, s1a, s1b)
  (dl-line "SCHEDULE_GRID" x0 330.0 x6 330.0)
  (dl-text "VIEW_TITLES" (+ x0 3.0) 334.0 2.2 "B. ABUTMENT STEM STARTER DOWELS ANCHORED IN RAFT (s1, s1a, s1b):-" 0.0 0 2 0.86)

  (dl-line "SCHEDULE_GRID" x0 299.3 x6 299.3)
  (dl-line "SCHEDULE_GRID" x0 268.6 x6 268.6)

  ;; Row s1 (y = 299.3..330.0, mid = 314.6)
  (dl-bm 409.0 314.6 3.1 "s1")
  (dl-text "SCHEDULE_TEXT" 430.0 314.6 2.10 "20"         0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT" 474.0 317.0 1.95 "100 C/C"    0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 474.0 312.0 1.75 "(1ST LAYER)" 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 532.0 314.6 2.00 "84 NOS."    0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 580.0 314.6 2.05 "4650"       0.0 1 2 0.85)
  (dl-poly "SCHEDULE_SHAPES" '((660.0 305.0) (676.0 305.0) (676.0 324.5) (690.0 324.5)) nil)
  (dl-text "SCHEDULE_TEXT" 667.0 308.0 1.80 "400"  0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 683.0 314.6 1.75 "3850" 0.0 0 2 0.80)
  (dl-text "SCHEDULE_TEXT" 683.0 321.5 1.80 "400"  0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 714.0 314.6 1.80 "STEM EARTH FACE (1ST LYR)" 0.0 0 2 0.80)

  ;; Row s1a (y = 268.6..299.3, mid = 284.0)
  (dl-bm 409.0 284.0 3.3 "s1a")
  (dl-text "SCHEDULE_TEXT" 430.0 284.0 2.10 "20"         0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT" 474.0 286.5 1.95 "100 C/C"    0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 474.0 281.5 1.75 "(2ND LAYER)" 0.0 1 2 0.80)
  (dl-text "SCHEDULE_TEXT" 532.0 284.0 2.00 "84 NOS."    0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 580.0 284.0 2.05 "2850"       0.0 1 2 0.85)
  (dl-poly "SCHEDULE_SHAPES" '((660.0 274.5) (676.0 274.5) (676.0 293.5)) nil)
  (dl-text "SCHEDULE_TEXT" 667.0 277.5 1.80 "400"  0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 683.0 284.0 1.75 "2450" 0.0 0 2 0.80)
  (dl-text "SCHEDULE_TEXT" 714.0 284.0 1.80 "STEM EARTH FACE CURTAILED" 0.0 0 2 0.80)

  ;; Row s1b (y = 238.0..268.6, mid = 253.3)
  (dl-bm 409.0 253.3 3.3 "s1b")
  (dl-text "SCHEDULE_TEXT" 430.0 253.3 2.10 "20"      0.0 1 2 0.85)
  (dl-text "SCHEDULE_TEXT" 474.0 253.3 2.00 "100 C/C" 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 532.0 253.3 2.00 "84 NOS." 0.0 1 2 0.84)
  (dl-text "SCHEDULE_TEXT" 580.0 253.3 2.05 "4450"    0.0 1 2 0.85)
  (dl-poly "SCHEDULE_SHAPES" '((662.0 244.0) (676.0 244.0) (676.0 263.0) (688.0 263.0)) nil)
  (dl-text "SCHEDULE_TEXT" 668.0 247.0 1.80 "300"  0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 683.0 253.3 1.75 "3850" 0.0 0 2 0.80)
  (dl-text "SCHEDULE_TEXT" 683.0 260.0 1.80 "300"  0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 714.0 253.3 1.80 "STEM FRONT / OTHER FACE" 0.0 0 2 0.80)
)

;; ----------------------------------------------------------------------------
;; 4. LEGEND & TECHNICAL NOTES FOR MODULAR RAFT FOUNDATION (BOTTOM-RIGHT)
;; ----------------------------------------------------------------------------
(defun dl-draw-raft-legend-and-notes ()
  ;; Legend Box (x = 398 .. 568, y = 178 .. 224)
  (dl-text "VIEW_TITLES" 398.0 226.5 3.1 "LEGEND:-" 0.0 0 0 0.88)
  (dl-rect "SCHEDULE_GRID" 398.0 176.0 568.0 222.0)
  (dl-line "SCHEDULE_GRID" 398.0 206.5 568.0 206.5)
  (dl-line "SCHEDULE_GRID" 398.0 191.0 568.0 191.0)
  (dl-line "SCHEDULE_GRID" 512.0 176.0 512.0 222.0)

  (dl-text "SCHEDULE_TEXT" 402.0 214.2 1.95 "REINFORCEMENT AT TOP FACE"    0.0 0 2 0.82)
  (dl-line "REBAR_MAIN"    518.0 214.2 562.0 214.2)

  (dl-text "SCHEDULE_TEXT" 402.0 198.8 1.95 "REINFORCEMENT AT BOTTOM FACE" 0.0 0 2 0.82)
  (dl-ltype-line "REBAR_HIDDEN" "DASHED" 518.0 198.8 562.0 198.8)

  (dl-text "SCHEDULE_TEXT" 402.0 183.5 1.95 "B/F  (BOTH FACES)"            0.0 0 2 0.82)
  (dl-text "SCHEDULE_TEXT" 540.0 183.5 1.95 "BOTH FACE"                    0.0 1 2 0.84)

  ;; Modular Swap Note Box (x = 580 .. 824, y = 176 .. 222)
  (dl-rect "SCHEDULE_GRID" 580.0 176.0 824.0 222.0)
  (dl-text "VIEW_TITLES"   702.0 214.5 2.35 "MODULAR FOUNDATION INTERFACE" 0.0 1 2 0.86)
  (dl-text "SCHEDULE_TEXT" 702.0 205.0 1.90 "FOOTING SIZE : 12500 x 8400 x (2000->1000) mm" 0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 702.0 197.5 1.90 "TOE = 2500 | STEM = 1000 | HEEL = 9000 mm"     0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 702.0 190.0 1.90 "FDN. LVL = 1542.803M | DESIGN SBC = 35 t/m2"   0.0 1 2 0.82)
  (dl-text "SCHEDULE_TEXT" 702.0 182.5 1.90 "SWAPPABLE VIA *DL_PARAMS* & *DL_BARS* API"     0.0 1 2 0.82)

  ;; Foundation Notes (x = 398 .. 824, y = 62 .. 166)
  (setq xn 398.0 yn 164.0)
  (dl-text "VIEW_TITLES" xn yn 3.2 "NOTES:-" 0.0 0 0 0.88)
  (dl-line "VIEW_TITLES" xn (- yn 1.0) (+ xn 23.0) (- yn 1.0))

  (setq fdn-notes
    (list
      "1. ALL DIMENSIONS ARE IN MILLIMETERS & LEVELS IN METERS UNLESS OTHERWISE MENTIONED."
      "2. DIMENSIONS ARE NOT TO BE SCALED; ONLY WRITTEN DIMENSIONS SHALL BE FOLLOWED."
      "3. CONCRETE GRADE: M35 FOR RAFT / OPEN FOOTING & STEM; M15 FOR 100mm THK. PCC LEVELLING COURSE."
      "4. REINFORCING STEEL: HYSD TMT BARS GRADE Fe-550D CONFORMING TO IS:1786 & TABLE 18.1 OF IRC:112-2020."
      "5. CLEAR COVER TO OUTERMOST REINFORCEMENT IN FOUNDATION = 75mm (ALL FACES)."
      "6. SAFE BEARING CAPACITY (SBC) OF 35 t/m2 AT FOUNDING LEVEL 1542.803M SHALL BE CONFIRMED AT SITE."
      "7. BARS f2 & f2a (BOTTOM) AND f4 & f4a (TOP) SHALL BE PLACED STRICTLY ALTERNATELY AS SCHEDULED."
      "8. VERTICAL LINKS 'f7' (10 DIA @ 290x290 C/C) SHALL HOOK AROUND OUTERMOST MAT BARS AT TOP & BOTTOM."
      "9. LAPPING OF BARS SHALL BE STAGGERED SUCH THAT NOT MORE THAN 50% BARS ARE LAPPED AT ANY SECTION."
    )
  )
  (setq ny (- yn 6.5))
  (foreach line fdn-notes
    (dl-text "NOTES" xn ny 1.95 line 0.0 0 0 0.81)
    (setq ny (- ny 5.1))
  )
)

;; ----------------------------------------------------------------------------
;; 5. MASTER COMMANDS: RAFTFDN  and  DLSD
;; ----------------------------------------------------------------------------
(defun c:RAFTFDN ( / *error* old-cmd old-osm old-fil old-lay old-col old-lt old-lts)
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
  (dl-draw-raft-elevation)
  (dl-draw-raft-plan)
  (dl-draw-raft-schedule)
  (dl-draw-raft-legend-and-notes)
  (dl-draw-a1-border-and-titleblock
    "DIMENSION & REINFORCEMENT DETAIL"
    "OF RAFT / OPEN FOUNDATION MODULE"
    "(12.50m x 8.40m FOOTING - 1x45.0m)"
    "FDN-RAFT-01"
  )

  (setvar "CLAYER"   "0")
  (setvar "OSMODE"   old-osm)
  (setvar "FILLMODE" old-fil)
  (setvar "CECOLOR"  old-col)
  (setvar "CELTYPE"  old-lt)
  (command "_.REGEN")
  (command "_.ZOOM" "_.E")
  (setvar "CMDECHO"  old-cmd)
  (princ "\n[Design Line] Modular Raft/Open Foundation (RAFTFDN) generated successfully.")
  (princ)
)

(defun c:DLSD () (c:RAFTFDN))

(princ "\n======================================================================")
(princ "\n DESIGN LINE AutoLISP Loaded: FDN01_RAFT_OPEN_FOUNDATION_MODULE.lsp")
(princ "\n Type  RAFTFDN  (or  DLSD ) and press ENTER to generate Foundation GFC.")

;;; --- Zero-Click AutoCAD Vector PDF Plotter (Type PDFNOW or PDFCOLOR) ---
(vl-load-com)
(setq *DL_ACTIVE_SHEET* "FDN01_RAFT_OPEN_FOUNDATION_MODULE")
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
