;; ============================================================================
;; DESIGN LINE CONSULTANCY SERVICES — STANDALONE PARAMETRIC AUTOLISP GAD SHEET 1
;; FILE    : 03_Foundation_Raft_and_GAD\GAD01_45M_SPAN_PSC_GIRDER_GAD_SH1.lsp
;; DRAWING : GENERAL ARRANGEMENT DRAWING FOR MAJOR BRIDGE (RIVER) (SPAN 1x45.0m) - SH 1
;; SHEET   : A1 LANDSCAPE (841 x 594 mm)
;;           * Longitudinal Elevation of Proposed Bridge : SCALE 1:200 (GFC_DIM_200)
;;           * Plan (Half Top Plan / Half Bottom Plan)   : SCALE 1:200 (GFC_DIM_200)
;;           * Cross Section of PSC Girder               : SCALE 1:50  (GFC_DIM_50)
;; COMMANDS: GADSH1  and  DLSD
;; ============================================================================

(setq *DL_PARAMS*
  '(("MODULE_ID"           . "GAD01_45M_SPAN_PSC_GIRDER_GAD_SH1")
    ("SPAN_EXP_CC"         . 45000)
    ("SPAN_BRG_CC"         . 43500)
    ("GIRDER_END_TO_EXP"   . 750)
    ("EXP_JOINT_GAP"       . 40)
    ("DECK_WIDTH"          . 8400)
    ("CARRIAGEWAY_WIDTH"   . 7500)
    ("CRASH_BARRIER_WIDTH" . 450)
    ("GIRDER_COUNT"        . 3)
    ("GIRDER_SPACING"      . 3000)
    ("GIRDER_DEPTH"        . 2800)
    ("GIRDER_TOP_FLANGE"   . 1000)
    ("GIRDER_BOT_FLANGE"   . 900)
    ("GIRDER_WEB_MID"      . 300)
    ("SPOUT_SPACING"       . 5000)
    ("APPROACH_SLAB_LEN"   . 3500)
    ("FOOTING_TOTAL_LEN"   . 12500)
    ("FOOTING_TOE"         . 2500)
    ("ABUT_SHAFT_THK"      . 1000)
    ("FOOTING_HEEL"        . 9000)
    ("FOOTING_WIDTH"       . 8400)
    ("FOOTING_EDGE_DEPTH"  . 1000)
    ("FOOTING_MAX_DEPTH"   . 2000)
    ("PCC_THK"             . 100)
    ("FRL_M"               . 1552.568)
    ("CAP_TOP_LVL_M"       . 1549.046)
    ("GL_M"                . 1546.803)
    ("FDN_LVL_M"           . 1542.803)))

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

(defun dl-setup-layers-and-styles (style-pairs)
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
        '(42 . 2.5)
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
  (setvar "DIMTXT"   2.65)
  (setvar "DIMASZ"   2.25)
  (setvar "DIMEXE"   1.20)
  (setvar "DIMEXO"   0.60)
  (setvar "DIMGAP"   0.60)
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

  (foreach sp style-pairs
    (dl-save-dimstyle (car sp) (cadr sp))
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

(defun dl-oval (lay cx cy rx ry / k pts ang)
  (setq k 0 pts nil)
  (while (< k 36)
    (setq ang (* 2.0 pi (/ (float k) 36.0)))
    (setq pts (append pts (list (list (+ cx (* rx (cos ang))) (+ cy (* ry (sin ang)))))))
    (setq k (1+ k))
  )
  (dl-poly lay pts T)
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
  (dl-text "VIEW_TITLES" cx y h txt 0.0 1 0 0.86)
  (setq halfw (* 0.31 h (strlen txt)))
  (dl-line "VIEW_TITLES" (- cx halfw) (- y (* 0.22 h)) (+ cx halfw) (- y (* 0.22 h)))
  (if (and scale-txt (> (strlen scale-txt) 0))
    (dl-text "VIEW_TITLES" cx (- y (* 1.25 h)) (* 0.62 h) scale-txt 0.0 1 0 0.85)
  )
)

(defun dl-arrow (lay xfrom yfrom xtip ytip alen awid / dx dy L ux uy px py bx by)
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

(defun dl-level-mark2 (lay x y t1 t2)
  (dl-solid3 lay x y (- x 4.0) (+ y 5.5) (+ x 4.0) (+ y 5.5))
  (dl-line lay (- x 8.0) y (+ x 14.0) y)
  (if (and t2 (> (strlen t2) 0))
    (progn
      (dl-text lay (- x 6.5) (+ y 13.8) 4.4 t1 0.0 0 0 0.84)
      (dl-text lay (- x 6.5) (+ y 7.2)  4.4 t2 0.0 0 0 0.84)
    )
    (dl-text lay (- x 6.5) (+ y 7.2) 4.4 t1 0.0 0 0 0.84)
  )
)

(defun dl-oval-axis-bubble (cx cy rx ry lbl yline1 yline2)
  (dl-oval "SECTION_CENTER" cx cy rx ry)
  (dl-text "VIEW_TITLES" cx cy 7.0 lbl 0.0 1 2 0.86)
  (dl-ltype-line "SECTION_CENTER" "CENTER" cx yline1 cx yline2)
)

(defun dl-draw-a1-border-and-titleblock (t1 t2 t3 drgno)
  (dl-rect "BORDER" 0.0 0.0 841.0 594.0)
  (dl-rect "BORDER" 0.55 5.21 839.11 590.13)
  (dl-line "TITLEBLOCK" 0.55 49.23 839.11 49.23)

  (foreach xv '(112.48 209.93 310.59 436.06 597.31 635.41 686.97)
    (dl-line "TITLEBLOCK" xv 5.21 xv 49.23)
  )

  (dl-line "TITLEBLOCK" 10.08 5.21 10.08 49.23)
  (dl-line "TITLEBLOCK" 31.33 5.21 31.33 49.23)
  (foreach yr '(10.12 15.70 21.29 26.88 32.47 38.05 43.64)
    (dl-line "TITLEBLOCK" 0.55 yr 112.48 yr)
  )
  (dl-text "TITLEBLOCK_TEXT"  5.20 7.55 2.25 "REV"  0.0 1 2 0.82)
  (dl-text "TITLEBLOCK_TEXT" 20.60 7.55 2.25 "DATE" 0.0 1 2 0.82)
  (dl-text "TITLEBLOCK_TEXT" 63.50 7.55 2.25 "DESCRIPTION OF REVISIONS" 0.0 1 2 0.82)

  (dl-text "TITLEBLOCK_TEXT" 115.1 44.5 2.35 "CLIENT / AUTHORITY :"   0.0 0 0 0.84)
  (dl-text "TITLEBLOCK_TEXT" 148.9 32.0 2.85 "EXECUTIVE ENGINEER"     0.0 0 0 0.86)
  (dl-text "TITLEBLOCK_TEXT" 148.9 26.1 2.85 "PWD R&B DIVISION KATRA" 0.0 0 0 0.86)
  (dl-text "TITLEBLOCK_TEXT" 148.9 20.2 2.85 "JAMMU"                  0.0 0 0 0.86)

  (dl-text "TITLEBLOCK_TEXT" 211.4 44.5 2.35 "PROJECT :" 0.0 0 0 0.84)
  (dl-text "TITLEBLOCK_TEXT" 216.0 34.4 2.65 "CONSTRUCTION OF 45 m SPAN PSC I-GIRDER"  0.0 0 0 0.80)
  (dl-text "TITLEBLOCK_TEXT" 216.0 27.8 2.65 "DOUBLE LANE STANDALONE BRIDGE NEAR"      0.0 0 0 0.80)
  (dl-text "TITLEBLOCK_TEXT" 216.0 21.4 2.65 "UPGRADATION OF ROAD OF KOTLI TO SHIKARI" 0.0 0 0 0.80)
  (dl-text "TITLEBLOCK_TEXT" 216.0 15.4 2.65 "Km 6th RD 925-975"                       0.0 0 0 0.80)

  (dl-text "TITLEBLOCK_TEXT" 313.8 44.5 2.35 "CONSULTANT :" 0.0 0 0 0.84)
  (dl-solid3 "CONSULTANT_LOGO" 331.0 37.0 327.0 29.0 330.2 30.1)
  (dl-solid3 "CONSULTANT_LOGO" 331.0 37.0 335.0 29.0 331.8 30.1)
  (dl-poly   "CONSULTANT_LOGO" '((324.2 30.8) (331.0 26.2) (337.8 30.8) (336.0 31.9) (331.0 28.5) (326.0 31.9)) T)
  (dl-text   "CONSULTANT_LOGO" 331.0 22.2 3.00 "DESIGN LINE"          0.0 1 0 0.85)
  (dl-text   "CONSULTANT_LOGO" 331.0 19.0 1.70 "CONSULTANCY SERVICES" 0.0 1 0 0.82)

  (dl-text "TITLEBLOCK_TEXT" 351.0 33.3 2.90 "DESIGN LINE CONSULTANCY SERVICES"         0.0 0 0 0.84)
  (dl-text "TITLEBLOCK_TEXT" 351.0 28.1 2.55 "SCO 752-754 , 7TH FLOOR ,SATYA THE HIVE," 0.0 0 0 0.80)
  (dl-text "TITLEBLOCK_TEXT" 351.0 23.4 2.55 "SECTOR 102, GURUGRAM-122505"              0.0 0 0 0.82)
  (dl-text "TITLEBLOCK_TEXT" 351.0 18.7 2.55 "MB.   09818438983"                        0.0 0 0 0.82)

  (foreach yr '(14.01 22.81 31.62 40.42)
    (dl-line "TITLEBLOCK" 597.31 yr 686.97 yr)
  )
  (dl-text "TITLEBLOCK_TEXT" 602.5 44.8 2.65 "DRAWN BY"      0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 659.0 44.8 3.00 "ALI"           0.0 1 2 0.86)
  (dl-text "TITLEBLOCK_TEXT" 602.5 36.0 2.65 "DESIGNED BY"   0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 659.0 36.0 3.00 "HT"            0.0 1 2 0.86)
  (dl-text "TITLEBLOCK_TEXT" 602.5 27.2 2.65 "CHECKED BY"    0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 659.0 27.2 3.00 "AK"            0.0 1 2 0.86)
  (dl-text "TITLEBLOCK_TEXT" 602.5 18.4 2.65 "APPROVED BY"   0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 659.0 18.4 3.00 "AK"            0.0 1 2 0.86)
  (dl-text "TITLEBLOCK_TEXT" 602.5  9.6 2.65 "DATE:"         0.0 0 2 0.84)
  (dl-text "TITLEBLOCK_TEXT" 660.2  9.6 2.75 "NOVEMBER 2026" 0.0 1 2 0.82)

  (dl-line "TITLEBLOCK" 686.97 36.40 839.11 36.40)
  (dl-line "TITLEBLOCK" 686.97 19.64 839.11 19.64)
  (dl-text "TITLEBLOCK_TEXT" 690.4 42.6 3.10 "STATUS   :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 775.0 42.6 3.45 "REASI J&K"  0.0 1 2 0.88)

  (dl-text "TITLEBLOCK_TEXT" 690.4 28.0 3.00 "TITLE     :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 776.0 33.3 2.75 t1 0.0 1 2 0.80)
  (dl-text "TITLEBLOCK_TEXT" 776.0 28.1 2.75 t2 0.0 1 2 0.80)
  (dl-text "TITLEBLOCK_TEXT" 776.0 22.3 2.75 t3 0.0 1 2 0.82)

  (dl-text "TITLEBLOCK_TEXT" 690.4 12.4 3.00 "DRG. NO. :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 776.0 12.4 3.50 drgno        0.0 1 2 0.86)
)

;; ----------------------------------------------------------------------------
;; ADDITIONAL GAD HELPERS (C/L SYMBOL, BREAK LINE, STONE PITCHING, GROUND HATCH)
;; ----------------------------------------------------------------------------
(defun dl-cl-symbol (lay x y h)
  (dl-text lay x y h "C" 0.0 0 0 0.85)
  (dl-text lay (+ x (* 0.35 h)) (- y (* 0.38 h)) h "L" 0.0 0 0 0.85)
)

(defun dl-break-v (lay x y1 y2 / ym)
  (setq ym (* 0.5 (+ y1 y2)))
  (dl-poly lay
    (list
      (list x y1)
      (list x (- ym 2.2))
      (list (- x 2.2) (- ym 0.9))
      (list (+ x 2.2) (+ ym 0.9))
      (list x (+ ym 2.2))
      (list x y2)
    )
    nil
  )
)

(defun dl-ground-symbol (x y / k gx)
  (dl-line "EARTH_FILTER" (- x 9.5) y (+ x 9.5) y)
  (setq k 0)
  (while (< k 7)
    (setq gx (+ (- x 7.5) (* k 1.6)))
    (dl-line "EARTH_FILTER" gx y (- gx 3.0) (- y 3.4))
    (setq k (1+ k))
  )
  (setq k 0)
  (while (< k 6)
    (setq gx (+ (+ x 0.3) (* k 1.6)))
    (dl-line "EARTH_FILTER" gx y (+ gx 3.0) (- y 3.4))
    (setq k (1+ k))
  )
)

;; Draw dense 2-band boulder + gravel stone-pitched inclined strip from (x1,y1) to (x2,y2)
(defun dl-draw-pitched-slope (x1 y1 x2 y2 dn / dx dy L ux uy nx ny bx1 by1 bx2 by2 mx1 my1 mx2 my2 s cx cy cx2 cy2)
  (setq dx (- x2 x1) dy (- y2 y1) L (sqrt (+ (* dx dx) (* dy dy))))
  (setq ux (/ dx L) uy (/ dy L))
  (setq nx (if (> dx 0.0) uy (- uy))
        ny (if (> dx 0.0) (- ux) ux))
  (if (> ny 0.0) (setq nx (- nx) ny (- ny)))
  (setq bx1 (+ x1 (* dn nx)) by1 (+ y1 (* dn ny))
        bx2 (+ x2 (* dn nx)) by2 (+ y2 (* dn ny)))
  (setq mx1 (+ x1 (* 0.65 dn nx)) my1 (+ y1 (* 0.65 dn ny))
        mx2 (+ x2 (* 0.65 dn nx)) my2 (+ y2 (* 0.65 dn ny)))
  (dl-line "EARTH_FILTER" x1 y1 x2 y2)
  (dl-line "EARTH_FILTER" mx1 my1 mx2 my2)
  (dl-line "EARTH_FILTER" bx1 by1 bx2 by2)
  (setq s 1.0)
  (while (< s (- L 0.9))
    (setq cx (+ x1 (* s ux) (* 0.32 dn nx))
          cy (+ y1 (* s uy) (* 0.32 dn ny)))
    (dl-poly "HATCH"
      (list
        (list (- cx 0.85) (- cy 0.45))
        (list (+ cx 0.25) (- cy 0.85))
        (list (+ cx 0.90) (+ cy 0.15))
        (list (+ cx 0.10) (+ cy 0.80))
        (list (- cx 0.75) (+ cy 0.40))
      )
      T)
    (setq cx2 (+ x1 (* (+ s 0.7) ux) (* 0.82 dn nx))
          cy2 (+ y1 (* (+ s 0.7) uy) (* 0.82 dn ny)))
    (dl-circle "HATCH" cx2 cy2 0.38)
    (setq s (+ s 1.75))
  )
)

;; ----------------------------------------------------------------------------
;; 1. LONGITUDINAL ELEVATION OF PROPOSED BRIDGE (SCALE 1:200, GFC_DIM_200 = 135.30)
;; ----------------------------------------------------------------------------
(defun dl-draw-gad1-elevation ( / sc xmid xA1-exp xA2-exp xA1-brg xA2-brg
                                y-fdn y-pcc y-ft1 y-ft2 y-gl y-cap y-cap-b y-gir-b y-gir-t y-deck-t y-frl y-wc-t y-cb-t
                                xA1-shL xA1-shR xA1-hl xA1-toe xA1-capL xA1-capR xA1-dwR
                                xA2-shL xA2-shR xA2-toe xA2-hl xA2-capL xA2-capR xA2-dwL
                                xG-L xG-R ti tx1 tx2 sx slen fy)
  (setq sc       135.30
        xmid     289.54
        xA1-exp  (- xmid (/ 22500.0 sc))   ;; 123.24
        xA2-exp  (+ xmid (/ 22500.0 sc))   ;; 455.84
        xA1-brg  (+ xA1-exp (/ 750.0 sc))  ;; 128.78
        xA2-brg  (- xA2-exp (/ 750.0 sc))  ;; 450.30
        y-fdn    433.34
        y-pcc    (- y-fdn (/ 100.0 sc))    ;; 432.60
        y-ft1    (+ y-fdn (/ 1000.0 sc))   ;; 440.73
        y-ft2    (+ y-fdn (/ 2000.0 sc))   ;; 448.12
        y-gl     (+ y-fdn (/ 4000.0 sc))   ;; 462.90  (G.L. = 1546.803M)
        y-cap    (+ y-fdn (/ 6243.0 sc))   ;; 479.48  (CAP TOP = 1549.046M)
        y-cap-b  (- y-cap (/ 600.0 sc))    ;; 475.05
        y-gir-b  (+ y-cap (/ 350.0 sc))    ;; 482.07
        y-gir-t  (+ y-gir-b (/ 2800.0 sc)) ;; 502.76
        y-deck-t (+ y-gir-t (/ 220.0 sc))  ;; 504.39
        y-frl    (+ y-fdn (/ 9765.0 sc))   ;; 505.52  (F.R.L = 1552.568M)
        y-wc-t   (+ y-frl 0.48)            ;; 506.00
        y-cb-t   (+ y-frl (/ 1000.0 sc)))  ;; 512.91

  ;; Oval Axis Bubbles A1 & A2 at C/L of Expansion Joint
  (dl-oval-axis-bubble xA1-exp 567.47 13.40 8.15 "A1" 427.0 559.3)
  (dl-oval-axis-bubble xA2-exp 567.47 13.40 8.15 "A2" 427.0 559.3)
  ;; C/L of Bearing centerlines
  (dl-ltype-line "SECTION_CENTER" "CENTER" xA1-brg 428.0 xA1-brg 540.0)
  (dl-ltype-line "SECTION_CENTER" "CENTER" xA2-brg 428.0 xA2-brg 540.0)

  ;; Ground Line across river + embankment toes + 4 Consultant Ground Symbols
  (dl-line "EARTH_FILTER" 11.77 y-gl 569.88 y-gl)
  (dl-ground-symbol  68.0 y-gl)
  (dl-ground-symbol 212.0 y-gl)
  (dl-ground-symbol 352.0 y-gl)
  (dl-ground-symbol 535.0 y-gl)

  ;; ---- LEFT ABUTMENT A1 & FOOTING (12500 = 9000 heel + 1000 shaft + 2500 toe) ----
  (setq xA1-shL (- xA1-brg (/ 500.0 sc))    ;; 125.09
        xA1-shR (+ xA1-brg (/ 500.0 sc))    ;; 132.48
        xA1-hl  (- xA1-shL (/ 9000.0 sc))   ;; 58.57
        xA1-toe (+ xA1-shR (/ 2500.0 sc)))  ;; 150.96
  (dl-rect "CONCRETE" (- xA1-hl 0.8) y-pcc (+ xA1-toe 0.8) y-fdn)
  (dl-poly "CONCRETE"
    (list (list xA1-hl y-fdn) (list xA1-toe y-fdn) (list xA1-toe y-ft1)
          (list xA1-shR y-ft2) (list xA1-shL y-ft2) (list xA1-hl y-ft1))
    T)
  (dl-rect "CONCRETE" xA1-shL y-ft2 xA1-shR y-cap-b)
  ;; Stem weep-hole lines + 600mm vertical Filter Media behind A1 stem
  (foreach wy '(453.5 460.5 467.5 473.0)
    (dl-line "CONCRETE_HIDDEN" xA1-shL wy xA1-shR (- wy 0.4))
  )
  (dl-line "EARTH_FILTER" (- xA1-shL 4.4) y-ft2 (- xA1-shL 4.4) y-cap-b)
  (setq fy (+ y-ft2 1.8))
  (while (< fy (- y-cap-b 1.0))
    (dl-circle "HATCH" (- xA1-shL 1.5) fy 0.95)
    (dl-circle "HATCH" (- xA1-shL 3.3) (+ fy 0.9) 0.85)
    (setq fy (+ fy 2.4))
  )

  (setq xA1-capL (- xA1-shL (/ 600.0 sc))   ;; 120.65
        xA1-capR (+ xA1-shR (/ 100.0 sc))   ;; 133.22
        xA1-dwR  (- xA1-exp (/ 20.0 sc)))   ;; 123.09
  (dl-rect "CONCRETE" xA1-capL y-cap-b xA1-capR y-cap)
  (dl-rect "CONCRETE" xA1-capL y-cap xA1-dwR y-wc-t)
  ;; Corbel bracket behind dirt wall
  (dl-poly "CONCRETE"
    (list (list xA1-capL (- y-frl 2.2)) (list (- xA1-capL 2.2) (- y-frl 2.2))
          (list (- xA1-capL 2.2) (- y-frl 4.4)) (list xA1-capL (- y-frl 6.6)))
    nil)
  ;; Solid Return Wall outline on heel (solid in Consultant GAD-1!)
  (dl-poly "CONCRETE"
    (list (list xA1-hl y-ft1) (list xA1-hl y-frl) (list xA1-capL y-frl))
    nil)
  ;; Spherical Bearing + Pedestal + Seismic Stopper at A1
  (dl-rect "BEARING_STOPPER" (+ xA1-dwR 0.2) y-cap (- xA1-brg 2.4) (+ y-cap 5.5))
  (dl-rect "BEARING_STOPPER" (- xA1-brg 2.8) y-cap (+ xA1-brg 2.8) (- y-gir-b 0.7))
  (dl-rect "BEARING_STOPPER" (- xA1-brg 2.0) (- y-gir-b 0.7) (+ xA1-brg 2.0) y-gir-b)

  ;; ---- RIGHT ABUTMENT A2 & FOOTING (12500 = 2500 toe + 1000 shaft + 9000 heel) ----
  (setq xA2-shL (- xA2-brg (/ 500.0 sc))    ;; 446.60
        xA2-shR (+ xA2-brg (/ 500.0 sc))    ;; 453.99
        xA2-toe (- xA2-shL (/ 2500.0 sc))   ;; 428.12
        xA2-hl  (+ xA2-shR (/ 9000.0 sc)))  ;; 520.51
  (dl-rect "CONCRETE" (- xA2-toe 0.8) y-pcc (+ xA2-hl 0.8) y-fdn)
  (dl-poly "CONCRETE"
    (list (list xA2-toe y-fdn) (list xA2-hl y-fdn) (list xA2-hl y-ft1)
          (list xA2-shR y-ft2) (list xA2-shL y-ft2) (list xA2-toe y-ft1))
    T)
  (dl-rect "CONCRETE" xA2-shL y-ft2 xA2-shR y-cap-b)
  (foreach wy '(453.5 460.5 467.5 473.0)
    (dl-line "CONCRETE_HIDDEN" xA2-shL (- wy 0.4) xA2-shR wy)
  )
  (dl-line "EARTH_FILTER" (+ xA2-shR 4.4) y-ft2 (+ xA2-shR 4.4) y-cap-b)
  (setq fy (+ y-ft2 1.8))
  (while (< fy (- y-cap-b 1.0))
    (dl-circle "HATCH" (+ xA2-shR 1.5) fy 0.95)
    (dl-circle "HATCH" (+ xA2-shR 3.3) (+ fy 0.9) 0.85)
    (setq fy (+ fy 2.4))
  )

  (setq xA2-capL (- xA2-shL (/ 100.0 sc))   ;; 445.86
        xA2-capR (+ xA2-shR (/ 600.0 sc))   ;; 458.43
        xA2-dwL  (+ xA2-exp (/ 20.0 sc)))   ;; 455.99
  (dl-rect "CONCRETE" xA2-capL y-cap-b xA2-capR y-cap)
  (dl-rect "CONCRETE" xA2-dwL y-cap xA2-capR y-wc-t)
  (dl-poly "CONCRETE"
    (list (list xA2-capR (- y-frl 2.2)) (list (+ xA2-capR 2.2) (- y-frl 2.2))
          (list (+ xA2-capR 2.2) (- y-frl 4.4)) (list xA2-capR (- y-frl 6.6)))
    nil)
  (dl-poly "CONCRETE"
    (list (list xA2-capR y-frl) (list xA2-hl y-frl) (list xA2-hl y-ft1))
    nil)
  (dl-rect "BEARING_STOPPER" (+ xA2-brg 2.4) y-cap (- xA2-dwL 0.2) (+ y-cap 5.5))
  (dl-rect "BEARING_STOPPER" (- xA2-brg 2.8) y-cap (+ xA2-brg 2.8) (- y-gir-b 0.7))
  (dl-rect "BEARING_STOPPER" (- xA2-brg 2.0) (- y-gir-b 0.7) (+ xA2-brg 2.0) y-gir-b)

  ;; ---- PRECAST PSC GIRDER + DECK SLAB + WEARING COAT ACROSS 45m SPAN ----
  (setq xG-L (+ xA1-exp (/ 20.0 sc))        ;; 123.39
        xG-R (- xA2-exp (/ 20.0 sc)))       ;; 455.69
  (dl-rect "CONCRETE" xG-L y-gir-b xG-R y-gir-t)
  (dl-line "CONCRETE" xG-L (- y-gir-t 1.2) xG-R (- y-gir-t 1.2))
  ;; End-diaphragm verticals over bearings
  (dl-line "CONCRETE" (- xA1-brg 2.2) y-gir-b (- xA1-brg 2.2) y-gir-t)
  (dl-line "CONCRETE" (+ xA1-brg 2.2) y-gir-b (+ xA1-brg 2.2) y-gir-t)
  (dl-line "CONCRETE" (- xA2-brg 2.2) y-gir-b (- xA2-brg 2.2) y-gir-t)
  (dl-line "CONCRETE" (+ xA2-brg 2.2) y-gir-b (+ xA2-brg 2.2) y-gir-t)
  ;; Bottom bulb chamfer & 9 closely-spaced vertical end-block taper ribs
  (dl-line "CONCRETE" (+ xG-L 34.0) (+ y-gir-b 3.3) (- xG-R 34.0) (+ y-gir-b 3.3))
  (dl-line "CONCRETE" (+ xG-L 21.0) y-gir-b (+ xG-L 34.0) (+ y-gir-b 3.3))
  (dl-line "CONCRETE" (- xG-R 21.0) y-gir-b (- xG-R 34.0) (+ y-gir-b 3.3))
  (setq ti 0)
  (while (<= ti 8)
    (setq tx1 (+ xG-L 21.0 (* ti 1.625))
          tx2 (- xG-R 21.0 (* ti 1.625)))
    (dl-line "HATCH" tx1 (+ y-gir-b (* ti 0.41)) tx1 (- y-gir-t 1.2))
    (dl-line "HATCH" tx2 (+ y-gir-b (* ti 0.41)) tx2 (- y-gir-t 1.2))
    (setq ti (1+ ti))
  )
  ;; Mid-span diaphragm lines
  (dl-line "CONCRETE" (- xmid 1.1) (+ y-gir-b 3.3) (- xmid 1.1) (- y-gir-t 1.2))
  (dl-line "CONCRETE" (+ xmid 1.1) (+ y-gir-b 3.3) (+ xmid 1.1) (- y-gir-t 1.2))

  ;; Cast-in-situ Deck Slab + Wearing Course across span (clean top at y-wc-t matching Consultant!)
  (dl-rect "CONCRETE" xG-L y-gir-t xG-R y-wc-t)
  (dl-line "CONCRETE" xG-L y-deck-t xG-R y-deck-t)

  ;; ---- APPROACH SLABS, PARAPETS & 1.5:1 STONE-PITCHED CONES ----
  ;; Left approach road & RCC Crash Barrier / Parapet over approach
  (dl-line "CONCRETE" 11.77 y-frl xA1-capL y-frl)
  (dl-rect "CONCRETE" (- xA1-capL 25.8) (- y-frl 2.2) xA1-capL y-frl)
  (dl-rect "CONCRETE" (- xA1-capL 21.0) y-frl (- xA1-dwR 0.4) y-cb-t)
  (dl-line "CONCRETE" (- xA1-capL 21.0) (+ y-frl 1.2) (- xA1-dwR 0.4) (+ y-frl 1.2))
  (dl-rect "CONCRETE" (- xA1-capL 21.6) y-frl (- xA1-capL 21.0) (+ y-frl 1.5))
  (dl-rect "CONCRETE" (- xA1-dwR 1.0)   y-frl (- xA1-dwR 0.4)   (+ y-frl 1.5))
  (dl-break-v "CONCRETE_HIDDEN" 11.77 (- y-gl 6.0) (+ y-frl 4.5))

  ;; Right approach road & RCC Crash Barrier / Parapet over approach
  (dl-line "CONCRETE" xA2-capR y-frl 569.88 y-frl)
  (dl-rect "CONCRETE" xA2-capR (- y-frl 2.2) (+ xA2-capR 25.8) y-frl)
  (dl-rect "CONCRETE" (+ xA2-dwL 0.4) y-frl (+ xA2-capR 21.0) y-cb-t)
  (dl-line "CONCRETE" (+ xA2-dwL 0.4) (+ y-frl 1.2) (+ xA2-capR 21.0) (+ y-frl 1.2))
  (dl-rect "CONCRETE" (+ xA2-dwL 0.4)   y-frl (+ xA2-dwL 1.0)   (+ y-frl 1.5))
  (dl-rect "CONCRETE" (+ xA2-capR 21.0) y-frl (+ xA2-capR 21.6) (+ y-frl 1.5))
  (dl-break-v "CONCRETE_HIDDEN" 569.88 (- y-gl 6.0) (+ y-frl 4.5))

  ;; 1.5 : 1 Stone-Pitched Cones sloping from Return-Wall heel at FRL down to Footing Haunch (y=458.5)
  (dl-draw-pitched-slope xA1-hl (- y-frl 0.4) xA1-shL 458.5 4.2)
  (dl-draw-pitched-slope xA2-shR 458.5 xA2-hl (- y-frl 0.4) 4.2)

  ;; Boulder toe apron around shaft at GL/haunch
  (foreach bx (list (- xA1-shL 0.5) (+ xA1-shL 1.2) (+ xA1-shL 3.0) (+ xA1-shL 4.8) (+ xA1-shL 6.5))
    (dl-circle "EARTH_FILTER" bx 457.2 1.05)
    (dl-circle "HATCH" (+ bx 0.6) 455.6 0.85)
  )
  (foreach bx (list (+ xA2-shL 0.8) (+ xA2-shL 2.5) (+ xA2-shL 4.3) (+ xA2-shL 6.0) (+ xA2-shR 0.5))
    (dl-circle "EARTH_FILTER" bx 457.2 1.05)
    (dl-circle "HATCH" (- bx 0.6) 455.6 0.85)
  )

  ;; Vertical embankment batter stripes behind cone crests
  (setq sx 17.5)
  (while (< sx (- xA1-hl 2.0))
    (setq slen (if (= (rem (fix (/ sx 5.5)) 2) 0) 37.5 23.0))
    (dl-line "HATCH" sx y-frl sx (- y-frl slen))
    (setq sx (+ sx 5.5))
  )
  (setq sx (+ xA2-hl 4.0))
  (while (< sx 566.0)
    (setq slen (if (= (rem (fix (/ sx 5.5)) 2) 0) 37.5 23.0))
    (dl-line "HATCH" sx y-frl sx (- y-frl slen))
    (setq sx (+ sx 5.5))
  )

  ;; Slope triangles 1.5 : 1
  (dl-poly "TEXT_LABELS" (list (list (+ xA1-hl 14.0) (- y-frl 9.2))
                               (list (+ xA1-hl 26.0) (- y-frl 9.2))
                               (list (+ xA1-hl 26.0) (- y-frl 17.2))) nil)
  (dl-text "TEXT_LABELS" (+ xA1-hl 20.0) (- y-frl 8.2) 3.2 "1.5" 0.0 1 0 0.84)
  (dl-text "TEXT_LABELS" (+ xA1-hl 27.2) (- y-frl 14.4) 3.2 "1"  0.0 0 0 0.84)

  (dl-poly "TEXT_LABELS" (list (list (- xA2-hl 14.0) (- y-frl 9.2))
                               (list (- xA2-hl 26.0) (- y-frl 9.2))
                               (list (- xA2-hl 26.0) (- y-frl 17.2))) nil)
  (dl-text "TEXT_LABELS" (- xA2-hl 20.0) (- y-frl 8.2) 3.2 "1.5" 0.0 1 0 0.84)
  (dl-text "TEXT_LABELS" (- xA2-hl 29.0) (- y-frl 14.4) 3.2 "1"  0.0 0 0 0.84)

  ;; Detail 'A' callout circle around A1 bearing/dirt-wall
  (dl-circle "SECTION_CENTER" (- xA1-brg 2.0) 491.5 14.8)
  (dl-poly "SECTION_CENTER" (list (list (+ xA1-brg 10.5) 483.0) (list 160.0 473.5) (list 168.0 473.5)) nil)
  (dl-text "VIEW_TITLES" 169.5 469.5 7.2 "'A'" 0.0 0 0 0.88)

  ;; ---- NATIVE DIMENSIONS ON ELEVATION (GFC_DIM_200 = 135.30) ----
  (dl-dim-h "GFC_DIM_200" xA1-exp xA2-exp y-cb-t y-cb-t 547.3 "45000 C/C OF EXP. GAP")
  (dl-dim-h "GFC_DIM_200" xA1-brg xA2-brg y-wc-t y-wc-t 535.8 "43500 C/C OF BRG.")
  (dl-dim-h "GFC_DIM_200" xA1-exp xA1-brg y-cb-t y-wc-t 535.8 "")
  (dl-dim-h "GFC_DIM_200" xA2-brg xA2-exp y-wc-t y-cb-t 535.8 "")

  ;; A2 Footing Horizontal & Vertical Dimensions (2500 + 1000 + 9000 = 12500; 1000 + 1000)
  (dl-dim-h "GFC_DIM_200" xA2-toe xA2-shL y-fdn y-fdn 420.5 "")
  (dl-dim-h "GFC_DIM_200" xA2-shL xA2-shR y-fdn y-fdn 420.5 "")
  (dl-dim-h "GFC_DIM_200" xA2-shR xA2-hl  y-fdn y-fdn 420.5 "")
  (dl-dim-h "GFC_DIM_200" xA2-toe xA2-hl  420.5 420.5 411.0 "")

  (dl-dim-v "GFC_DIM_200" y-fdn y-ft1 xA2-toe xA2-toe 419.5 "")
  (dl-dim-v "GFC_DIM_200" y-ft1 y-ft2 xA2-toe xA2-shL 412.5 "")

  ;; Callout Labels on Elevation
  (dl-cl-symbol "TEXT_LABELS" (- xA1-exp 51.0) 546.2 3.0)
  (dl-text "TEXT_LABELS" (- xA1-exp 46.0) 545.6 2.9 "OF EXP. JOINT" 0.0 0 0 0.84)
  (dl-line "TEXT_LABELS" (- xA1-exp 14.0) 546.8 xA1-exp 546.8)
  (dl-arrow "TEXT_LABELS" (- xA1-exp 6.0) 546.8 xA1-exp 546.8 2.4 0.8)

  (dl-cl-symbol "TEXT_LABELS" (+ xA2-exp 14.5) 546.2 3.0)
  (dl-text "TEXT_LABELS" (+ xA2-exp 19.5) 545.6 2.9 "OF EXP. JOINT" 0.0 0 0 0.84)
  (dl-line "TEXT_LABELS" (+ xA2-exp 13.0) 546.8 xA2-exp 546.8)
  (dl-arrow "TEXT_LABELS" (+ xA2-exp 6.0) 546.8 xA2-exp 546.8 2.4 0.8)

  (dl-cl-symbol "TEXT_LABELS" (+ xA1-brg 12.5) 524.0 3.0)
  (dl-text "TEXT_LABELS" (+ xA1-brg 17.5) 523.4 2.9 "OF BRG." 0.0 0 0 0.84)
  (dl-line "TEXT_LABELS" (+ xA1-brg 11.0) 524.6 xA1-brg 524.6)
  (dl-arrow "TEXT_LABELS" (+ xA1-brg 5.5) 524.6 xA1-brg 524.6 2.4 0.8)

  (dl-cl-symbol "TEXT_LABELS" (- xA2-brg 36.5) 524.0 3.0)
  (dl-text "TEXT_LABELS" (- xA2-brg 31.5) 523.4 2.9 "OF BRG." 0.0 0 0 0.84)
  (dl-line "TEXT_LABELS" (- xA2-brg 11.0) 524.6 xA2-brg 524.6)
  (dl-arrow "TEXT_LABELS" (- xA2-brg 5.5) 524.6 xA2-brg 524.6 2.4 0.8)

  ;; 40mm EXP. JOINT callouts
  (dl-text "TEXT_LABELS" (+ xA1-exp 14.0) 511.2 2.8 "40mm EXP. JOINT" 0.0 0 0 0.84)
  (dl-line "TEXT_LABELS" (- xA1-exp 6.5) 510.2 (+ xA1-exp 47.5) 510.2)
  (dl-arrow "TEXT_LABELS" (- xA1-exp 5.0) 510.2 xA1-dwR 510.2 2.1 0.7)
  (dl-arrow "TEXT_LABELS" (+ xA1-exp 5.0) 510.2 xG-L    510.2 2.1 0.7)

  (dl-text "TEXT_LABELS" (- xA2-exp 48.0) 511.2 2.8 "40mm EXP. JOINT" 0.0 0 0 0.84)
  (dl-line "TEXT_LABELS" (- xA2-exp 48.5) 510.2 (+ xA2-exp 6.5) 510.2)
  (dl-arrow "TEXT_LABELS" (- xA2-exp 5.0) 510.2 xG-R    510.2 2.1 0.7)
  (dl-arrow "TEXT_LABELS" (+ xA2-exp 5.0) 510.2 xA2-dwL 510.2 2.1 0.7)

  ;; RCC CRASH BARRIER (TYP.) pointing to Approach Parapet
  (dl-text "TEXT_LABELS" 42.0 526.0 2.85 "RCC CRASH"      0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" 42.0 521.8 2.85 "BARRIER (TYP.)" 0.0 0 0 0.84)
  (dl-poly "TEXT_LABELS" (list (list 72.0 526.8) (list 110.5 526.8) (list 110.5 y-cb-t)) nil)
  (dl-arrow "TEXT_LABELS" 110.5 (+ y-cb-t 5.0) 110.5 y-cb-t 2.3 0.75)

  ;; PRECAST PSC GIRDER label
  (dl-text "TEXT_LABELS" 236.0 492.5 3.1 "PRECAST PSC GIRDER" 0.0 1 2 0.85)

  ;; 100mm THK. LEVELLING COURSE (TYP.)
  (dl-poly "TEXT_LABELS" (list (list 140.0 y-pcc) (list 154.0 421.5) (list 162.0 421.5)) nil)
  (dl-arrow "TEXT_LABELS" 145.0 429.0 140.0 y-pcc 2.2 0.72)
  (dl-text "TEXT_LABELS" 163.5 422.2 2.8 "100mm THK. LEVELLING" 0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" 163.5 418.0 2.8 "COURSE (TYP.)"        0.0 0 0 0.84)

  ;; 4 Bold Level Markers on Right of Elevation (FRL, 2-line CAP TOP, GL, FDN)
  (dl-level-mark2 "TEXT_LABELS" 584.0 y-frl "F.R.L=1552.568M" "")
  (dl-level-mark2 "TEXT_LABELS" 584.0 y-cap "CAP TOP" "LVL.=1549.046M")
  (dl-level-mark2 "TEXT_LABELS" 584.0 y-gl  "G.L.=1546.803M" "")
  (dl-level-mark2 "TEXT_LABELS" 584.0 y-fdn "FDN=1542.803M" "")

  ;; View Title
  (dl-title-ul 281.5 389.0 6.6 "LONGITUDINAL ELEVATION OF PROPOSED BRIDGE" "(SCALE 1:200)")
)

;; ----------------------------------------------------------------------------
;; 2. PLAN (HALF TOP PLAN / HALF BOTTOM PLAN - SCALE 1:200, GFC_DIM_200 = 135.30)
;; ----------------------------------------------------------------------------
(defun dl-draw-gad1-plan ( / sc xmid xA1-exp xA2-exp xA1-brg xA2-brg yc hw-deck hw-cway
                           yD-bot yD-top yC-bot yC-top gy sp-i sx x-aprL x-apsL x-coneC r-cone r-in
                           ang-d ar rc1 rc2 ri r-end ex elen xF-L xC-L xC-R xF-R w-rw)
  (setq sc       135.30
        xmid     289.54
        xA1-exp  (- xmid (/ 22500.0 sc))   ;; 123.24
        xA2-exp  (+ xmid (/ 22500.0 sc))   ;; 455.84
        xA1-brg  (+ xA1-exp (/ 750.0 sc))  ;; 128.78
        xA2-brg  (- xA2-exp (/ 750.0 sc))  ;; 450.30
        yc       222.33
        hw-deck  (/ 4200.0 sc)             ;; 31.04  (8400 deck width -> 62.08 mm!)
        hw-cway  (/ 3750.0 sc)             ;; 27.72  (7500 carriageway -> 55.43 mm!)
        yD-bot   (- yc hw-deck)            ;; 191.29
        yD-top   (+ yc hw-deck)            ;; 253.37
        yC-bot   (- yc hw-cway)            ;; 194.61
        yC-top   (+ yc hw-cway))           ;; 250.05

  ;; Oval Axis Bubbles A1 & A2 above Plan
  (dl-oval-axis-bubble xA1-exp 343.2 13.40 8.15 "A1" 165.0 335.0)
  (dl-oval-axis-bubble xA2-exp 343.2 13.40 8.15 "A2" 165.0 335.0)
  (dl-ltype-line "SECTION_CENTER" "CENTER" xA1-brg 174.0 xA1-brg 318.0)
  (dl-ltype-line "SECTION_CENTER" "CENTER" xA2-brg 174.0 xA2-brg 318.0)

  ;; Center split line between HALF TOP PLAN (left) and HALF BOTTOM PLAN (right)
  (dl-ltype-line "SECTION_CENTER" "CENTER" xmid 95.0 xmid 306.0)
  (dl-dot-on "SECTION_CENTER" xmid 95.0 2.8)
  (dl-line "SECTION_CENTER" 176.0 95.0 403.0 95.0)
  (dl-arrow "SECTION_CENTER" 190.0 95.0 176.0 95.0 4.5 1.5)
  (dl-arrow "SECTION_CENTER" 389.0 95.0 403.0 95.0 4.5 1.5)
  (dl-text "VIEW_TITLES" 232.0 99.2 6.0 "HALF TOP PLAN"    0.0 1 0 0.86)
  (dl-text "VIEW_TITLES" 352.0 99.2 6.0 "HALF BOTTOM PLAN" 0.0 1 0 0.86)

  ;; Top Dimension across Plan: 45000 + EXP. JOINT TO EXP. JOINT below line
  (dl-dim-h "GFC_DIM_200" xA1-exp xA2-exp 319.0 319.0 322.4 "")
  (dl-text  "DIMENSIONS" xmid 318.0 3.1 "EXP. JOINT TO EXP. JOINT" 0.0 1 0 0.85)

  ;; C/L callouts on Plan
  (dl-cl-symbol "TEXT_LABELS" (+ xA1-exp 18.0) 329.5 2.9)
  (dl-text "TEXT_LABELS" (+ xA1-exp 23.0) 328.9 2.8 "OF EXP. JOINT" 0.0 0 0 0.84)
  (dl-line "TEXT_LABELS" (+ xA1-exp 16.5) 330.0 xA1-exp 330.0)
  (dl-arrow "TEXT_LABELS" (+ xA1-exp 5.5) 330.0 xA1-exp 330.0 2.2 0.75)

  (dl-cl-symbol "TEXT_LABELS" (- xA2-exp 56.0) 329.5 2.9)
  (dl-text "TEXT_LABELS" (- xA2-exp 51.0) 328.9 2.8 "OF EXP. JOINT" 0.0 0 0 0.84)
  (dl-line "TEXT_LABELS" (- xA2-exp 16.5) 330.0 xA2-exp 330.0)
  (dl-arrow "TEXT_LABELS" (- xA2-exp 5.5) 330.0 xA2-exp 330.0 2.2 0.75)

  (dl-cl-symbol "TEXT_LABELS" (+ xA1-brg 18.0) 310.5 2.9)
  (dl-text "TEXT_LABELS" (+ xA1-brg 23.0) 309.9 2.8 "OF BRG." 0.0 0 0 0.84)
  (dl-line "TEXT_LABELS" (+ xA1-brg 16.5) 311.0 xA1-brg 311.0)
  (dl-arrow "TEXT_LABELS" (+ xA1-brg 5.5) 311.0 xA1-brg 311.0 2.2 0.75)

  (dl-cl-symbol "TEXT_LABELS" (- xA2-brg 42.0) 310.5 2.9)
  (dl-text "TEXT_LABELS" (- xA2-brg 37.0) 309.9 2.8 "OF BRG." 0.0 0 0 0.84)
  (dl-line "TEXT_LABELS" (- xA2-brg 16.5) 311.0 xA2-brg 311.0)
  (dl-arrow "TEXT_LABELS" (- xA2-brg 5.5) 311.0 xA2-brg 311.0 2.2 0.75)

  ;; ---- LEFT SIDE: HALF TOP PLAN ----
  (dl-rect "CONCRETE" xA1-exp yD-bot xmid yD-top)
  (dl-line "CONCRETE" xA1-exp yC-bot xmid yC-bot)
  (dl-line "CONCRETE" xA1-exp yC-top xmid yC-top)
  (dl-line "CONCRETE" xA1-exp (+ yD-bot 1.2) xmid (+ yD-bot 1.2))
  (dl-line "CONCRETE" xA1-exp (- yD-top 1.2) xmid (- yD-top 1.2))

  ;; 3 Precast PSC Girders @ 3000 c/c (yc - 22.17, yc, yc + 22.17) with tapered end-blocks
  (foreach gy (list (- yc (/ 3000.0 sc)) yc (+ yc (/ 3000.0 sc)))
    (dl-ltype-line "CONCRETE_HIDDEN" "CENTER" xA1-exp gy (+ xmid 5.0) gy)
    ;; Top flange dashed +/-3.7 & tapered web/end-block
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (+ xA1-exp 0.3) (- gy 3.7) xmid (- gy 3.7))
    (dl-ltype-line "CONCRETE_HIDDEN" "DASHED" (+ xA1-exp 0.3) (+ gy 3.7) xmid (+ gy 3.7))
    (dl-poly "CONCRETE_HIDDEN"
      (list (list (+ xA1-exp 0.3) (- gy 3.3)) (list (+ xA1-exp 21.0) (- gy 3.3))
            (list (+ xA1-exp 34.0) (- gy 1.1)) (list xmid (- gy 1.1)))
      nil)
    (dl-poly "CONCRETE_HIDDEN"
      (list (list (+ xA1-exp 0.3) (+ gy 3.3)) (list (+ xA1-exp 21.0) (+ gy 3.3))
            (list (+ xA1-exp 34.0) (+ gy 1.1)) (list xmid (+ gy 1.1)))
      nil)
    ;; Hatched Bearing Pads at xA1-brg
    (dl-rect "BEARING_STOPPER" (- xA1-brg 3.1) (- gy 3.1) (+ xA1-brg 3.1) (+ gy 3.1))
    (dl-rect "BEARING_STOPPER" (- xA1-brg 2.1) (- gy 2.1) (+ xA1-brg 2.1) (+ gy 2.1))
    (dl-line "BEARING_STOPPER" (- xA1-brg 2.1) (- gy 2.1) (+ xA1-brg 2.1) (+ gy 2.1))
    (dl-line "BEARING_STOPPER" (- xA1-brg 2.1) (+ gy 2.1) (+ xA1-brg 2.1) (- gy 2.1))
  )

  ;; Girder spacing dimensions at mid-span (3000 + 3000)
  (dl-dim-v "GFC_DIM_200" (- yc (/ 3000.0 sc)) yc xmid xmid (+ xmid 11.5) "")
  (dl-dim-v "GFC_DIM_200" yc (+ yc (/ 3000.0 sc)) xmid xmid (+ xmid 11.5) "")

  ;; Drainage Spouts @ 5000 c/c (36.955 mm @ 135.30)
  (setq sp-i 0)
  (while (< sp-i 4)
    (setq sx (+ xA1-exp 24.5 (* sp-i (/ 5000.0 sc))))
    (dl-rect "BEARING_STOPPER" (- sx 1.1) (+ yC-bot 0.3) (+ sx 1.1) (+ yC-bot 2.2))
    (dl-solid3 "BEARING_STOPPER" (- sx 0.8) (+ yC-bot 0.4) (+ sx 0.8) (+ yC-bot 0.4) sx (+ yC-bot 1.9))
    (dl-rect "BEARING_STOPPER" (- sx 1.1) (- yC-top 2.2) (+ sx 1.1) (- yC-top 0.3))
    (dl-solid3 "BEARING_STOPPER" (- sx 0.8) (- yC-top 0.4) (+ sx 0.8) (- yC-top 0.4) sx (- yC-top 1.9))
    (setq sp-i (1+ sp-i))
  )
  ;; 5000 (TYP.) spout dimension
  (dl-dim-h "GFC_DIM_200" (+ xA1-exp 24.5) (+ xA1-exp 24.5 (/ 5000.0 sc)) (+ yC-bot 2.2) (+ yC-bot 2.2) (+ yC-bot 12.5) "5000 (TYP.)")

  ;; Crash barrier leaders on Half Top Plan
  (dl-poly "TEXT_LABELS" (list (list 142.0 yD-top) (list 142.0 272.5) (list 146.5 272.5)) nil)
  (dl-text "TEXT_LABELS" 147.5 271.5 2.9 "CRASH BARRIER" 0.0 0 0 0.84)
  (dl-poly "TEXT_LABELS" (list (list 142.0 yD-bot) (list 142.0 172.0) (list 146.5 172.0)) nil)
  (dl-text "TEXT_LABELS" 147.5 171.0 2.9 "CRASH BARRIER" 0.0 0 0 0.84)

  ;; Left Approach Road, RCC Approach Slab (3500 = 25.87 mm) & Retaining Walls
  (setq x-aprL  120.35
        x-apsL  (- x-aprL (/ 3500.0 sc))     ;; 94.48
        x-coneC 55.69                        ;; Exact consultant quarter-cone center!
        r-cone  76.13
        r-in    68.72)
  (dl-rect "CONCRETE" x-apsL yD-bot x-aprL yD-top)
  (dl-text "TEXT_LABELS" (- (* 0.5 (+ x-apsL x-aprL)) 1.8) yc 2.85 "RCC APPROACH" 90.0 1 2 0.82)
  (dl-text "TEXT_LABELS" (+ (* 0.5 (+ x-apsL x-aprL)) 2.4) yc 2.85 "SLAB"         90.0 1 2 0.82)

  ;; Approach road continuation to left break line (x = 11.77)
  (dl-line "CONCRETE" 11.77 yD-bot x-apsL yD-bot)
  (dl-line "CONCRETE" 11.77 yD-top x-apsL yD-top)
  (dl-line "CONCRETE" 11.77 yC-bot x-apsL yC-bot)
  (dl-line "CONCRETE" 11.77 yC-top x-apsL yC-top)
  (dl-line "CONCRETE" x-coneC (- yD-bot (/ 300.0 sc)) x-aprL (- yD-bot (/ 300.0 sc)))
  (dl-line "CONCRETE" x-coneC (+ yD-top (/ 300.0 sc)) x-aprL (+ yD-top (/ 300.0 sc)))
  (dl-break-v "CONCRETE_HIDDEN" 11.77 (- yD-bot r-cone 3.0) (+ yD-top r-cone 3.0))

  ;; Deck Width (8400) & Carriageway (7500) + 450 & 300 Dimensions on Left Approach
  (dl-dim-v "GFC_DIM_200" yD-bot yD-top 35.31 35.31 35.31 "")
  (dl-text  "DIMENSIONS" 40.2 yc 2.95 "DECK WIDTH" 90.0 1 0 0.85)
  (dl-dim-v "GFC_DIM_200" yC-bot yC-top 65.19 65.19 65.19 "")
  (dl-text  "DIMENSIONS" 70.0 yc 2.95 "CARRIAGEWAY" 90.0 1 0 0.85)
  (dl-dim-v "GFC_DIM_200" yD-bot yC-bot 66.0 66.0 66.0 "")
  (dl-dim-v "GFC_DIM_200" yC-top yD-top 66.0 66.0 66.0 "")
  (dl-dim-v "GFC_DIM_200" (- yD-bot (/ 300.0 sc)) yD-bot 74.5 74.5 74.5 "")
  (dl-dim-v "GFC_DIM_200" yD-top (+ yD-top (/ 300.0 sc)) 74.5 74.5 74.5 "")

  ;; ---- RADIAL STONE-PITCHED QUARTER CONES WRAPPING TO ABUTMENT FRONT (r = 76.13 mm) ----
  (dl-arc "EARTH_FILTER" x-coneC yD-top r-cone 0.0 90.0)
  (dl-arc "EARTH_FILTER" x-coneC yD-top r-in   0.0 90.0)
  (dl-line "EARTH_FILTER" 11.77 (+ yD-top r-cone) x-coneC (+ yD-top r-cone))

  (dl-arc "EARTH_FILTER" x-coneC yD-bot r-cone 270.0 360.0)
  (dl-arc "EARTH_FILTER" x-coneC yD-bot r-in   270.0 360.0)
  (dl-line "EARTH_FILTER" 11.77 (- yD-bot r-cone) x-coneC (- yD-bot r-cone))

  ;; Dense 2-row packed boulders inside both curved toe bands (r = 68.72 .. 76.13)
  (setq ang-d 1.8)
  (while (<= ang-d 88.2)
    (setq ar  (* pi (/ ang-d 180.0))
          rc1 (+ r-in 1.9)
          rc2 (- r-cone 1.85))
    (dl-poly "HATCH"
      (list
        (list (+ x-coneC (* rc1 (cos ar)) -1.5) (+ yD-top (* rc1 (sin ar)) -0.9))
        (list (+ x-coneC (* rc1 (cos ar))  1.4) (+ yD-top (* rc1 (sin ar)) -1.2))
        (list (+ x-coneC (* rc1 (cos ar))  1.6) (+ yD-top (* rc1 (sin ar))  1.2))
        (list (+ x-coneC (* rc1 (cos ar)) -1.0) (+ yD-top (* rc1 (sin ar))  1.4))
      ) T)
    (dl-circle "HATCH" (+ x-coneC (* rc2 (cos (+ ar 0.022)))) (+ yD-top (* rc2 (sin (+ ar 0.022)))) 1.65)

    (dl-poly "HATCH"
      (list
        (list (+ x-coneC (* rc1 (cos ar)) -1.5) (- yD-bot (* rc1 (sin ar)) -0.9))
        (list (+ x-coneC (* rc1 (cos ar))  1.4) (- yD-bot (* rc1 (sin ar)) -1.2))
        (list (+ x-coneC (* rc1 (cos ar))  1.6) (- yD-bot (* rc1 (sin ar))  1.2))
        (list (+ x-coneC (* rc1 (cos ar)) -1.0) (- yD-bot (* rc1 (sin ar))  1.4))
      ) T)
    (dl-circle "HATCH" (+ x-coneC (* rc2 (cos (+ ar 0.022)))) (- yD-bot (* rc2 (sin (+ ar 0.022)))) 1.65)
    (setq ang-d (+ ang-d 2.65))
  )

  ;; Radial slope lines (alternating long/short) in both quarter cones
  (setq ri 1)
  (while (<= ri 19)
    (setq ar    (* pi (/ (* ri 4.5) 180.0))
          r-end (if (= (rem ri 2) 0) (- r-in 1.2) (* 0.58 r-in)))
    (dl-line "HATCH" (+ x-coneC (* 5.5 (cos ar))) (+ yD-top (* 5.5 (sin ar)))
                     (+ x-coneC (* r-end (cos ar))) (+ yD-top (* r-end (sin ar))))
    (dl-line "HATCH" (+ x-coneC (* 5.5 (cos ar))) (- yD-bot (* 5.5 (sin ar)))
                     (+ x-coneC (* r-end (cos ar))) (- yD-bot (* r-end (sin ar))))
    (setq ri (1+ ri))
  )

  ;; Side embankment batter lines left of x-coneC (1:2 side slope)
  (setq ex 18.2)
  (while (< ex (- x-coneC 2.5))
    (setq elen (if (= (rem (fix (/ ex 7.4)) 2) 0) 62.2 38.0))
    (dl-line "HATCH" ex yD-top ex (+ yD-top elen))
    (dl-line "HATCH" ex yD-bot ex (- yD-bot elen))
    (setq ex (+ ex 7.4))
  )

  ;; Slope labels 1:2 & 1:1.5 on quarter cones
  (dl-text "TEXT_LABELS" 41.5 (+ yD-top 28.0) 2.8 "1:2" 0.0 1 0 0.84)
  (dl-line "TEXT_LABELS" 47.8 (+ yD-top 18.0) 47.8 (+ yD-top 40.0))
  (dl-arrow "TEXT_LABELS" 47.8 (+ yD-top 33.0) 47.8 (+ yD-top 40.0) 2.6 0.85)

  (dl-text "TEXT_LABELS" 41.5 (- yD-bot 31.0) 2.8 "1:2" 0.0 1 0 0.84)
  (dl-line "TEXT_LABELS" 47.8 (- yD-bot 18.0) 47.8 (- yD-bot 40.0))
  (dl-arrow "TEXT_LABELS" 47.8 (- yD-bot 33.0) 47.8 (- yD-bot 40.0) 2.6 0.85)

  (dl-text "TEXT_LABELS" (+ x-coneC 42.0) (+ yD-top 6.8)  2.8 "1:1.5" 0.0 1 0 0.84)
  (dl-line "TEXT_LABELS" (+ x-coneC 32.0) (+ yD-top 5.5)  (+ x-coneC 54.0) (+ yD-top 5.5))
  (dl-arrow "TEXT_LABELS" (+ x-coneC 48.0) (+ yD-top 5.5) (+ x-coneC 54.0) (+ yD-top 5.5) 2.6 0.85)

  (dl-text "TEXT_LABELS" (+ x-coneC 42.0) (- yD-bot 10.2) 2.8 "1:1.5" 0.0 1 0 0.84)
  (dl-line "TEXT_LABELS" (+ x-coneC 32.0) (- yD-bot 6.0)  (+ x-coneC 54.0) (- yD-bot 6.0))
  (dl-arrow "TEXT_LABELS" (+ x-coneC 48.0) (- yD-bot 6.0) (+ x-coneC 54.0) (- yD-bot 6.0) 2.6 0.85)

  ;; RCC RETAINING WALL (TYP.) callout
  (dl-poly "TEXT_LABELS" (list (list 118.0 (- yD-bot 22.0)) (list 148.0 136.5) (list 152.0 136.5)) nil)
  (dl-text "TEXT_LABELS" 152.8 137.4 2.9 "RCC RETAINING WALL" 0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" 152.8 133.2 2.9 "(TYP.)"             0.0 0 0 0.84)

  ;; ---- SECTION 1-1 CUT MARKERS ----
  (dl-line "SECTION_CENTER" 351.0 278.0 351.0 301.0)
  (dl-solid3 "SECTION_CENTER" 351.0 301.0 351.0 291.5 360.5 296.25)
  (dl-text "VIEW_TITLES" 362.0 292.5 7.2 "1" 0.0 0 0 0.88)

  (dl-line "SECTION_CENTER" 351.0 142.0 351.0 165.0)
  (dl-solid3 "SECTION_CENTER" 351.0 142.0 351.0 151.5 360.5 146.75)
  (dl-text "VIEW_TITLES" 362.0 143.5 7.2 "1" 0.0 0 0 0.88)

  ;; ---- RIGHT SIDE: HALF BOTTOM PLAN (A2 RAFT FOOTING 2000+2000+8500 = 12500 x 8400) ----
  (setq xF-L 427.60
        xC-L (+ xF-L (/ 2000.0 sc))         ;; 442.38
        xC-R (+ xC-L (/ 2000.0 sc))         ;; 457.16
        xF-R (+ xC-R (/ 8500.0 sc))         ;; 519.99
        w-rw (/ 850.0 sc))                  ;; 6.28

  (dl-rect "CONCRETE" xF-L yD-bot xF-R yD-top)
  (dl-line "CONCRETE" xC-L yD-bot xC-L yD-top)
  (dl-line "CONCRETE" (+ xC-L 3.7) yD-bot (+ xC-L 3.7) yD-top)
  (dl-line "CONCRETE" (- xC-R 2.6) (+ yD-bot 2.5) (- xC-R 2.6) (- yD-top 2.5))
  (dl-line "CONCRETE" (- xC-R 2.6) (+ yD-bot 2.5) xC-R yD-bot)
  (dl-line "CONCRETE" (- xC-R 2.6) (- yD-top 2.5) xC-R yD-top)
  (dl-line "CONCRETE" xC-R yD-bot xC-R yD-top)
  (dl-line "CONCRETE" xC-R (+ yD-bot w-rw) xF-R (+ yD-bot w-rw))
  (dl-line "CONCRETE" xC-R (- yD-top w-rw) xF-R (- yD-top w-rw))

  ;; Native Dimensions on Half Bottom Plan (8400 vertical; 2000 + 2000 + 8500 = 12500 horizontal)
  (dl-dim-v "GFC_DIM_200" yD-bot yD-top xF-L xF-L 415.41 "")
  (dl-dim-h "GFC_DIM_200" xF-L xC-L yD-bot yD-bot 180.5 "")
  (dl-dim-h "GFC_DIM_200" xC-L xC-R yD-bot yD-bot 180.5 "")
  (dl-dim-h "GFC_DIM_200" xC-R xF-R yD-bot yD-bot 180.5 "")
  (dl-dim-h "GFC_DIM_200" xF-L xF-R 180.5  180.5  171.0 "")

  ;; RCC SOLID RETURN WALL (TYP.) callout
  (dl-poly "TEXT_LABELS" (list (list (+ xC-R 14.0) yD-top) (list (+ xC-R 14.0) 294.5) (list (+ xC-R 20.0) 294.5)) nil)
  (dl-arrow "TEXT_LABELS" (+ xC-R 14.0) (+ yD-top 5.0) (+ xC-R 14.0) yD-top 2.3 0.75)
  (dl-text "TEXT_LABELS" (+ xC-R 21.0) 295.2 2.9 "RCC SOLID RETURN WALL" 0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" (+ xC-R 21.0) 291.0 2.9 "(TYP.)"                0.0 0 0 0.84)

  ;; Plan Title
  (dl-title-ul xmid 78.5 6.8 "PLAN" "(SCALE 1:200)")
)

;; ----------------------------------------------------------------------------
;; 3. CROSS SECTION OF PSC GIRDER (AT SUPPORT & AT MID SPAN - GFC_DIM_50 = 33.825)
;; ----------------------------------------------------------------------------
(defun dl-draw-gad1-girder-sections ( / sc cx1 cx2 yb yt yt-lip yt-ch yb-lip yb-ch hw-tf hw-bf hw-wb)
  (setq sc     33.825
        cx1    697.76
        cx2    775.30
        yb     255.15
        yt     (+ yb (/ 2800.0 sc))         ;; 337.93
        yt-lip (- yt (/ 150.0 sc))          ;; 333.50
        yt-ch  (- yt-lip (/ 100.0 sc))      ;; 330.54
        yb-lip (+ yb (/ 250.0 sc))          ;; 262.54
        yb-ch  (+ yb-lip (/ 200.0 sc))      ;; 268.45
        hw-tf  (/ 500.0 sc)                 ;; 14.78  (1000 top flange)
        hw-bf  (/ 450.0 sc)                 ;; 13.30  (900 bot bulb)
        hw-wb  (/ 150.0 sc))                ;; 4.43   (300 mid web)

  ;; AT SUPPORT polygon
  (dl-poly "CONCRETE"
    (list
      (list (- cx1 hw-bf) yb)
      (list (+ cx1 hw-bf) yb)
      (list (+ cx1 hw-bf) (- yt-lip 0.86))
      (list (+ cx1 hw-tf) yt-lip)
      (list (+ cx1 hw-tf) yt)
      (list (- cx1 hw-tf) yt)
      (list (- cx1 hw-tf) yt-lip)
      (list (- cx1 hw-bf) (- yt-lip 0.86))
    )
    T)
  (dl-dim-h "GFC_DIM_50" (- cx1 hw-tf) (+ cx1 hw-tf) yt yt 346.07 "")
  (dl-dim-h "GFC_DIM_50" (- cx1 hw-bf) (+ cx1 hw-bf) yb yb 246.47 "")
  (dl-dim-v "GFC_DIM_50" yt-lip yt (+ cx1 hw-tf) (+ cx1 hw-tf) (+ cx1 20.0) "")
  (dl-text  "DIMENSIONS" (+ cx1 hw-bf 1.2) (- yt-lip 4.8) 2.5 "29" 0.0 0 0 0.84)
  (dl-dim-v "GFC_DIM_50" yb yt (+ cx1 hw-bf) (+ cx1 hw-tf) 728.96 "")
  (dl-title-ul cx1 232.0 4.8 "AT SUPPORT" "")

  ;; AT MID SPAN polygon
  (dl-poly "CONCRETE"
    (list
      (list (- cx2 hw-bf) yb)
      (list (+ cx2 hw-bf) yb)
      (list (+ cx2 hw-bf) yb-lip)
      (list (+ cx2 hw-wb) yb-ch)
      (list (+ cx2 hw-wb) yt-ch)
      (list (+ cx2 hw-tf) yt-lip)
      (list (+ cx2 hw-tf) yt)
      (list (- cx2 hw-tf) yt)
      (list (- cx2 hw-tf) yt-lip)
      (list (- cx2 hw-wb) yt-ch)
      (list (- cx2 hw-wb) yb-ch)
      (list (- cx2 hw-bf) yb-lip)
    )
    T)
  (dl-dim-h "GFC_DIM_50" (- cx2 hw-tf) (+ cx2 hw-tf) yt yt 346.07 "")
  (dl-dim-h "GFC_DIM_50" (- cx2 hw-wb) (+ cx2 hw-wb) 292.0 292.0 292.0 "")
  (dl-dim-h "GFC_DIM_50" (- cx2 hw-bf) (+ cx2 hw-bf) yb yb 246.47 "")

  ;; Clean vertical chain (250, 200, 2100, 100, 150) + overall 2800 with zero arrow touch!
  (dl-dim-v "GFC_DIM_50" yb     yb-lip (+ cx2 hw-bf) (+ cx2 hw-bf) 798.00 "")
  (dl-dim-v "GFC_DIM_50" yb-lip yb-ch  (+ cx2 hw-bf) (+ cx2 hw-wb) 793.20 "")
  (dl-dim-v "GFC_DIM_50" yb-ch  yt-ch  (+ cx2 hw-wb) (+ cx2 hw-wb) 798.00 "")
  (dl-dim-v "GFC_DIM_50" yt-ch  yt-lip (+ cx2 hw-wb) (+ cx2 hw-tf) 793.20 "")
  (dl-dim-v "GFC_DIM_50" yt-lip yt     (+ cx2 hw-tf) (+ cx2 hw-tf) 798.00 "")
  (dl-dim-v "GFC_DIM_50" yb     yt     (+ cx2 hw-bf) (+ cx2 hw-tf) 809.98 "")
  (dl-title-ul cx2 232.0 4.8 "AT MID SPAN" "")

  ;; Section Group Title
  (dl-title-ul 742.0 220.0 5.5 "CROSS SECTION OF PSC GIRDER" "")
  (dl-title-ul 742.0 210.5 5.2 "(FOR 45m. SPAN)" "(SCALE 1:50)")
)

;; ----------------------------------------------------------------------------
;; 4. COMPLETE LEGEND:- (TOP-RIGHT OF SHEET 1)
;; ----------------------------------------------------------------------------
(defun dl-draw-gad1-legend ( / xl yl leg-items cy row)
  (setq xl 702.0 yl 545.0)
  (dl-text "VIEW_TITLES" xl yl 5.5 "LEGEND:-" 0.0 0 0 0.88)
  (dl-line "VIEW_TITLES" xl (- yl 1.2) (+ xl 41.0) (- yl 1.2))

  (setq leg-items
    (list
      '("F.R.L" "FINISHED ROAD LEVEL")
      '("H.F.L" "HIGH FLOOD LEVEL")
      '("C/L"   "CENTER LINE")
      '("LVL."  "LEVEL")
      '("TYP."  "TYPICAL")
      '("THK."  "THICKNESS")
      '("C/C"   "CENTER TO CENTER")
      '("G.L"   "GROUND LEVEL")
      '("LBL."  "LOWEST BED LEVEL")
      '("M.S.L" "MAXIMUM SCOUR LEVEL")
      '("MIN."  "MINIMUM")
      '("FDN."  "FOUNDING LEVEL")
      '("EXP."  "EXPANSION")
      '("BRG."  "BEARING")
      '("FX"    "FIX BEARING")
      '("FR"    "FREE BEARING")
      '("LHS"   "LEFT HAND SIDE")
      '("RHS"   "RIGHT HAND SIDE")
      '("D/S"   "DOWNSTREAM")
      '("U/S"   "UPSTREAM")
    )
  )
  (setq cy (- yl 8.5))
  (foreach row leg-items
    (if (= (car row) "C/L")
      (dl-cl-symbol "NOTES" xl (+ cy 0.8) 2.8)
      (dl-text "NOTES" xl cy 2.85 (car row) 0.0 0 0 0.82)
    )
    (dl-text "NOTES" (+ xl 28.0) cy 2.85 ":" 0.0 0 0 0.82)
    (dl-text "NOTES" (+ xl 36.5) cy 2.85 (cadr row) 0.0 0 0 0.82)
    (setq cy (- cy 6.45))
  )
)

;; ----------------------------------------------------------------------------
;; 5. MASTER COMMANDS: GADSH1  and  DLSD
;; ----------------------------------------------------------------------------
(defun c:GADSH1 ( / *error* old-cmd old-osm old-fil old-lay old-col old-lt old-lts)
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

  (dl-setup-layers-and-styles '(("GFC_DIM_200" 135.30) ("GFC_DIM_50" 33.825)))
  (dl-draw-gad1-elevation)
  (dl-draw-gad1-plan)
  (dl-draw-gad1-girder-sections)
  (dl-draw-gad1-legend)
  (dl-draw-a1-border-and-titleblock
    "GENERAL ARRANGEMENT DRAWING"
    "FOR MAJOR BRIDGE (RIVER)"
    "(SPAN 1x45.0m)"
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
  (princ "\n[Design Line] GAD Sheet 1 (GADSH1) generated successfully.")
  (princ)
)

(defun c:DLSD () (c:GADSH1))

(princ "\n======================================================================")
(princ "\n DESIGN LINE AutoLISP Loaded: GAD01_45M_SPAN_PSC_GIRDER_GAD_SH1.lsp")
(princ "\n Type  GADSH1  (or  DLSD ) and press ENTER to generate GAD Sheet 1.")

;;; --- Zero-Click AutoCAD Vector PDF Plotter (Type PDFNOW or PDFCOLOR) ---
(vl-load-com)
(setq *DL_ACTIVE_SHEET* "GAD01_45M_SPAN_PSC_GIRDER_GAD_SH1")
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
