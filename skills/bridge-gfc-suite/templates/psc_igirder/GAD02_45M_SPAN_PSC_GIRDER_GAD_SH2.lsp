;; ============================================================================
;; DESIGN LINE CONSULTANCY SERVICES — STANDALONE PARAMETRIC AUTOLISP GAD SHEET 2
;; FILE    : 03_Foundation_Raft_and_GAD\GAD02_45M_SPAN_PSC_GIRDER_GAD_SH2.lsp
;; DRAWING : GENERAL ARRANGEMENT DRAWING FOR MAJOR BRIDGE (RIVER) (SPAN 1x45.0m) - SH 2
;; SHEET   : A1 LANDSCAPE (841 x 594 mm)
;;           * Section 1-1 (Transverse Bridge & Abutment Section) : SCALE 1:75 (GFC_DIM_75)
;;           * Detail-'A'  (Bearing, Dirt Wall, Approach & Filter): SCALE 1:75 (GFC_DIM_75)
;;           * Complete General & Technical Notes (1 to 21)
;; COMMANDS: GADSH2  and  DLSD
;; ============================================================================

(setq *DL_PARAMS*
  '(("MODULE_ID"           . "GAD02_45M_SPAN_PSC_GIRDER_GAD_SH2")
    ("DECK_WIDTH"          . 8400)
    ("CARRIAGEWAY_WIDTH"   . 7500)
    ("CRASH_BARRIER_WIDTH" . 450)
    ("CAMBER_SLOPE_PCT"    . 2.5)
    ("GIRDER_COUNT"        . 3)
    ("GIRDER_SPACING"      . 3000)
    ("GIRDER_DEPTH"        . 2800)
    ("GIRDER_OUTER_OFFSET" . 700)
    ("JACK_OFFSET_FROM_BRG". 1500)
    ("PEDESTAL_BRG_MIN"    . 350)
    ("CAP_DEPTH_TOTAL"     . 600)
    ("CAP_WIDTH_TOTAL"     . 1700)
    ("RETURN_WALL_THK"     . 850)
    ("WEEP_HOLE_SPACING"   . 1000)
    ("FOOTING_WIDTH"       . 8400)
    ("FOOTING_DEPTH_EDGE"  . 1000)
    ("FOOTING_DEPTH_MAX"   . 2000)
    ("PCC_THK"             . 100)
    ("DECK_SLAB_THK"       . 220)
    ("WEARING_COURSE_THK"  . 65)
    ("APPROACH_SLAB_THK"   . 300)
    ("APPROACH_PCC_THK"    . 150)
    ("CORBEL_SIZE"         . 300)
    ("DIRT_WALL_THK"       . 300)
    ("FILTER_MEDIA_THK"    . 600)
    ("EXP_GAP_MM"          . 40)
    ("BRG_TO_EXP_MM"       . 750)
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

(defun dl-hatch-rect-45 (lay x1 y1 x2 y2 step / w h s xa ya xb yb)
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

;; Concrete PCC Stipple + Aggregate Triangles Hatch
(defun dl-pcc-hatch (x1 y1 x2 y2 / xp ym)
  (setq xp (+ x1 1.4) ym (* 0.5 (+ y1 y2)))
  (while (< xp (- x2 1.2))
    (dl-poly "HATCH"
      (list (list xp (- ym 0.55)) (list (+ xp 1.1) (- ym 0.45)) (list (+ xp 0.5) (+ ym 0.65)))
      T)
    (dl-dot-on "HATCH" (+ xp 2.0) (+ ym 0.25) 0.22)
    (dl-dot-on "HATCH" (+ xp 2.7) (- ym 0.35) 0.22)
    (setq xp (+ xp 3.6))
  )
)

(defun dl-level-mark2 (lay x y t1 t2)
  (dl-solid3 lay x y (- x 3.5) (+ y 5.0) (+ x 3.5) (+ y 5.0))
  (dl-line lay (- x 7.5) y (+ x 14.0) y)
  (if (and t2 (> (strlen t2) 0))
    (progn
      (dl-text lay (- x 5.0) (+ y 11.8) 3.45 t1 0.0 0 0 0.84)
      (dl-text lay (- x 5.0) (+ y 6.4)  3.45 t2 0.0 0 0 0.84)
    )
    (dl-text lay (- x 5.0) (+ y 6.4) 3.45 t1 0.0 0 0 0.84)
  )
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
  (dl-text "TITLEBLOCK_TEXT" 216.5 35.4 2.65 "CONSTRUCTION OF 45 m SPAN PSC I-GIRDER"  0.0 0 0 0.80)
  (dl-text "TITLEBLOCK_TEXT" 216.5 28.8 2.65 "DOUBLE LANE STANDALONE BRIDGE NEAR"      0.0 0 0 0.80)
  (dl-text "TITLEBLOCK_TEXT" 216.5 22.4 2.65 "UPGRADATION OF ROAD OF KOTLI TO SHIKARI" 0.0 0 0 0.80)
  (dl-text "TITLEBLOCK_TEXT" 216.5 16.4 2.65 "Km 6th RD 925-975"                       0.0 0 0 0.80)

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
  (dl-text "TITLEBLOCK_TEXT" 776.5 42.6 3.45 "REASI J&K"  0.0 1 2 0.88)

  (dl-text "TITLEBLOCK_TEXT" 690.4 28.0 3.00 "TITLE     :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 776.0 33.3 2.75 t1 0.0 1 2 0.80)
  (dl-text "TITLEBLOCK_TEXT" 776.0 28.1 2.75 t2 0.0 1 2 0.80)
  (dl-text "TITLEBLOCK_TEXT" 776.0 22.3 2.75 t3 0.0 1 2 0.82)

  (dl-text "TITLEBLOCK_TEXT" 690.4 12.4 3.00 "DRG. NO. :" 0.0 0 2 0.85)
  (dl-text "TITLEBLOCK_TEXT" 776.0 12.4 3.50 drgno        0.0 1 2 0.86)
)

;; ----------------------------------------------------------------------------
;; ADDITIONAL HELPERS FOR GAD SHEET 2
;; ----------------------------------------------------------------------------
(defun dl-cl-symbol (lay x y h)
  (dl-text lay x y h "C" 0.0 0 0 0.85)
  (dl-text lay (+ x (* 0.35 h)) (- y (* 0.38 h)) h "L" 0.0 0 0 0.85)
)

(defun dl-break-v (lay x y1 y2 / ym)
  (setq ym (* 0.5 (+ y1 y2)))
  (dl-poly lay
    (list (list x y1) (list x (- ym 2.2)) (list (- x 2.2) (- ym 0.9))
          (list (+ x 2.2) (+ ym 0.9)) (list x (+ ym 2.2)) (list x y2))
    nil)
)

(defun dl-break-h (lay x1 x2 y / xm)
  (setq xm (* 0.5 (+ x1 x2)))
  (dl-poly lay
    (list (list x1 y) (list (- xm 2.2) y) (list (- xm 0.9) (+ y 2.2))
          (list (+ xm 0.9) (- y 2.2)) (list (+ xm 2.2) y) (list x2 y))
    nil)
)

(defun dl-ground-symbol (x y / k gx)
  (dl-line "EARTH_FILTER" (- x 9.5) y (+ x 9.5) y)
  (setq k 0)
  (while (< k 6)
    (setq gx (+ (- x 7.0) (* k 1.6)))
    (dl-line "EARTH_FILTER" gx y (- gx 2.8) (- y 3.2))
    (setq k (1+ k))
  )
  (setq k 0)
  (while (< k 5)
    (setq gx (+ (+ x 0.3) (* k 1.6)))
    (dl-line "EARTH_FILTER" gx y (+ gx 2.8) (- y 3.2))
    (setq k (1+ k))
  )
)

;; Draw a 1:75 Precast PSC I-Girder cross-section at (cx, yb) using calibrated sc=50.737
(defun dl-draw-psc-girder-sec75 (cx yb ycl-bot / sc hw-tf hw-bf hw-wb yt yt1 yt2 yb1 yb2)
  (setq sc    50.737
        hw-tf (/ 500.0 sc)      ;; 9.855  (1000 top flange)
        hw-bf (/ 450.0 sc)      ;; 8.869  (900 bot bulb / end block)
        hw-wb (/ 150.0 sc)      ;; 2.956  (300 mid web)
        yt    (+ yb (/ 2800.0 sc))
        yt1   (- yt (/ 150.0 sc))
        yt2   (- yt1 (/ 100.0 sc))
        yb1   (+ yb (/ 250.0 sc))
        yb2   (+ yb1 (/ 200.0 sc)))
  ;; End-block outer rectangle (900 wide) shown solid/dashed behind I-section
  (dl-line "CONCRETE" (- cx hw-bf) yb1 (- cx hw-bf) (- yt1 0.5))
  (dl-line "CONCRETE" (+ cx hw-bf) yb1 (+ cx hw-bf) (- yt1 0.5))
  ;; Mid-span I-girder concrete outline
  (dl-poly "CONCRETE"
    (list
      (list (- cx hw-bf) yb)
      (list (+ cx hw-bf) yb)
      (list (+ cx hw-bf) yb1)
      (list (+ cx hw-wb) yb2)
      (list (+ cx hw-wb) yt2)
      (list (+ cx hw-tf) yt1)
      (list (+ cx hw-tf) yt)
      (list (- cx hw-tf) yt)
      (list (- cx hw-tf) yt1)
      (list (- cx hw-wb) yt2)
      (list (- cx hw-wb) yb2)
      (list (- cx hw-bf) yb1)
    )
    T)
  ;; Vertical girder centerline
  (dl-ltype-line "SECTION_CENTER" "CENTER" cx ycl-bot cx (+ yt 6.0))
)

;; Draw Spherical Bearing + Pedestal assembly under a girder at (cx, y-cap .. yb)
(defun dl-draw-spherical-brg (cx y-cap yb)
  ;; Pedestal (width 900 -> +/-8.87)
  (dl-rect "BEARING_STOPPER" (- cx 8.87) y-cap (+ cx 8.87) (- yb 2.6))
  ;; Bottom masonry plate + spherical rocker + top sole plate
  (dl-rect "BEARING_STOPPER" (- cx 6.2) (- yb 2.6) (+ cx 6.2) (- yb 1.6))
  (dl-solid3 "BEARING_STOPPER" (- cx 4.8) (- yb 1.6) (+ cx 4.8) (- yb 1.6) cx (- yb 0.7))
  (dl-rect "BEARING_STOPPER" (- cx 7.2) (- yb 0.7) (+ cx 7.2) yb)
)

;; ----------------------------------------------------------------------------
;; 1. SECTION 1-1 (SCALE 1:75, GFC_DIM_75 = 50.737) — TOP-LEFT OF SHEET 2
;; ----------------------------------------------------------------------------
(defun dl-draw-gad2-section11 ( / sc cx hw-deck hw-cway xL xR xCL xCR w-rw dx-g dx-jk
                                y-fdn y-pcc y-ft1 y-ft2 y-gl y-cap y-cap-m y-cap-b
                                y-gir-bo y-gir-bc y-gir-to y-gir-tc y-frl-c y-frl-e y-wc-b y-wc-be wi yst jcx)
  (setq sc       50.737
        cx       177.69
        hw-deck  (/ 4200.0 sc)             ;; 82.78  (8400 width -> 165.56 mm!)
        hw-cway  (/ 3750.0 sc)             ;; 73.91  (7500 carriageway -> 147.82 mm!)
        xL       (- cx hw-deck)            ;; 94.91
        xR       (+ cx hw-deck)            ;; 260.47
        xCL      (- cx hw-cway)            ;; 103.78
        xCR      (+ cx hw-cway)            ;; 251.60
        w-rw     (/ 850.0 sc)              ;; 16.75  (850mm solid return wall)
        dx-g     (/ 3000.0 sc)             ;; 59.13  (3000 girder spacing)
        dx-jk    (/ 1500.0 sc)             ;; 29.56  (1500 jacking offset)
        y-fdn    331.34
        y-pcc    (- y-fdn (/ 100.0 sc))    ;; 329.37
        y-ft1    (+ y-fdn (/ 1000.0 sc))   ;; 351.05
        y-ft2    (+ y-fdn (/ 2000.0 sc))   ;; 370.76
        y-gl     (+ y-fdn (/ 4000.0 sc))   ;; 410.18 (GL = 1546.803M)
        y-cap    450.24                    ;; ABUT CAP TOP = 1549.046M
        y-cap-m  (- y-cap (/ 300.0 sc))    ;; 444.33
        y-cap-b  (- y-cap (/ 600.0 sc))    ;; 438.41
        y-gir-bo (+ y-cap (/ 350.0 sc))    ;; 457.14 (outer girders: 350 MIN pedestal+bearing)
        y-gir-bc (+ y-gir-bo (/ 75.0 sc))  ;; 458.62 (center girder stepped +75mm for 2.5% crossfall!)
        y-gir-to (+ y-gir-bo (/ 2800.0 sc));; 512.33
        y-gir-tc (+ y-gir-bc (/ 2800.0 sc));; 513.81
        y-frl-c  (+ y-gir-tc (/ 285.0 sc)) ;; 519.43 (220 deck + 65 wearing course at crown)
        y-frl-e  (- y-frl-c (/ 93.75 sc))  ;; 517.58 (2.5% camber drop across 3750mm)
        y-wc-b   (- y-frl-c (/ 65.0 sc))   ;; 518.15
        y-wc-be  (- y-frl-e (/ 65.0 sc)))  ;; 516.30

  ;; Centerline of Structure
  (dl-ltype-line "SECTION_CENTER" "CENTER" cx 324.0 cx 538.0)
  (dl-cl-symbol "TEXT_LABELS" (- cx 2.0) 541.5 3.1)
  (dl-text "TEXT_LABELS" (+ cx 3.8) 540.9 3.0 "OF STRUCTURE" 0.0 0 0 0.84)

  ;; ---- M15 PCC LEVELLING COURSE + RAFT/OPEN FOOTING (8400 x 2000) ----
  (dl-rect "CONCRETE" (- xL 2.0) y-pcc (+ xR 2.0) y-fdn)
  (dl-pcc-hatch (- xL 2.0) y-pcc (+ xR 2.0) y-fdn)
  (dl-rect "CONCRETE" xL y-fdn xR y-ft2)
  (dl-line "CONCRETE" xL y-ft1 xR y-ft1)
  ;; Return wall inner vertical projections through footing/shaft
  (dl-line "CONCRETE" (+ xL w-rw) y-fdn (+ xL w-rw) y-cap-b)
  (dl-line "CONCRETE" (- xR w-rw) y-fdn (- xR w-rw) y-cap-b)

  ;; ---- RCC WALL TYPE ABUTMENT SHAFT + RETURN WALL STEPS + 6+7 WEEP HOLES ----
  (dl-rect "CONCRETE" xL y-ft2 xR y-cap-b)
  (foreach yst (list 395.5 419.5 434.5)
    (dl-line "CONCRETE" (- xL 1.5) (+ yst 0.9) (+ xL w-rw) yst)
    (dl-line "CONCRETE" (- xR w-rw) yst (+ xR 1.5) (+ yst 0.9))
  )
  ;; Lower row: 7 staggered 100mm dia Weep Holes @ 1000mm c/c (19.71 mm)
  (setq wi -3)
  (while (<= wi 3)
    (dl-circle "CONCRETE" (+ cx (* wi (/ 1000.0 sc))) (+ y-ft2 4.8) 0.98)
    (setq wi (1+ wi))
  )
  ;; Upper row: 6 staggered 100mm dia Weep Holes @ 1000mm c/c
  (setq wi -3)
  (while (<= wi 2)
    (dl-circle "CONCRETE" (+ cx (* (+ wi 0.5) (/ 1000.0 sc))) (+ y-ft2 24.5) 0.98)
    (setq wi (1+ wi))
  )
  ;; 1000(TYP.) weep hole spacing dimension
  (dl-dim-h "GFC_DIM_75" (- cx (/ 500.0 sc)) (+ cx (/ 500.0 sc)) (+ y-ft2 24.5) (+ y-ft2 24.5) (+ y-ft2 33.5) "1000(TYP.)")

  ;; ---- ABUTMENT CAP (300 + 300 = 600mm) ----
  (dl-rect "CONCRETE" xL y-cap-b xR y-cap)
  (dl-line "CONCRETE" xL y-cap-m xR y-cap-m)

  ;; ---- BEARINGS, PEDESTALS (STEPPED FOR CROSSFALL), GIRDERS & 4 HATCHED SEISMIC STOPPERS ----
  (dl-draw-spherical-brg (- cx dx-g) y-cap y-gir-bo)
  (dl-draw-psc-girder-sec75 (- cx dx-g) y-gir-bo 420.0)

  (dl-draw-spherical-brg cx y-cap y-gir-bc)
  (dl-draw-psc-girder-sec75 cx y-gir-bc 324.0)

  (dl-draw-spherical-brg (+ cx dx-g) y-cap y-gir-bo)
  (dl-draw-psc-girder-sec75 (+ cx dx-g) y-gir-bo 420.0)

  ;; End Cross-Girder / Diaphragm soffit between PSC Girders
  (dl-line "CONCRETE" (+ (- cx dx-g) 8.87) (+ y-gir-bo 4.9) (- cx 8.87) (+ y-gir-bo 4.9))
  (dl-line "CONCRETE" (+ cx 8.87) (+ y-gir-bo 4.9) (- (+ cx dx-g) 8.87) (+ y-gir-bo 4.9))

  ;; 4 Densely-Hatched Longitudinal-cum-Transverse Seismic Stoppers on Cap
  (dl-rect "BEARING_STOPPER" xL y-cap (+ xL w-rw) (+ y-cap 15.8))
  (dl-hatch-rect-45 "HATCH"  xL y-cap (+ xL w-rw) (+ y-cap 15.8) 1.35)
  (dl-rect "BEARING_STOPPER" (- xR w-rw) y-cap xR (+ y-cap 15.8))
  (dl-hatch-rect-45 "HATCH"  (- xR w-rw) y-cap xR (+ y-cap 15.8) 1.35)
  (foreach jcx (list (- cx dx-jk) (+ cx dx-jk))
    (dl-rect "BEARING_STOPPER" (- jcx 7.9) y-cap (+ jcx 7.9) (+ y-cap 15.8))
    (dl-hatch-rect-45 "HATCH"  (- jcx 7.9) y-cap (+ jcx 7.9) (+ y-cap 15.8) 1.35)
    (dl-ltype-line "SECTION_CENTER" "CENTER" jcx (- y-cap 16.5) jcx (+ y-cap 19.5))
  )

  ;; ---- CAST-IN-SITU DECK SLAB + DRIP COURSE + 65mm WEARING COURSE + 2.5% CAMBER + CRASH BARRIERS ----
  ;; Cantilever soffits with semicircular Drip Course notches
  (dl-line "CONCRETE" xL (- y-gir-to 0.6) (+ xL 2.2) (- y-gir-to 0.6))
  (dl-arc  "CONCRETE" (+ xL 2.9) (- y-gir-to 0.6) 0.7 0.0 180.0)
  (dl-line "CONCRETE" (+ xL 3.6) (- y-gir-to 0.6) (- (- cx dx-g) 9.855) y-gir-to)

  (dl-line "CONCRETE" (+ (+ cx dx-g) 9.855) y-gir-to (- xR 3.6) (- y-gir-to 0.6))
  (dl-arc  "CONCRETE" (- xR 2.9) (- y-gir-to 0.6) 0.7 0.0 180.0)
  (dl-line "CONCRETE" (- xR 2.2) (- y-gir-to 0.6) xR (- y-gir-to 0.6))

  ;; Deck slab top between girders & wearing course
  (dl-poly "CONCRETE" (list (list xL (- y-wc-be 0.2)) (list xCL y-wc-be) (list cx y-wc-b) (list xCR y-wc-be) (list xR (- y-wc-be 0.2))) nil)
  (dl-poly "CONCRETE" (list (list xCL y-frl-e) (list cx y-frl-c) (list xCR y-frl-e)) nil)

  ;; New Jersey RCC Crash Barriers (450 wide = 8.87 mm)
  (dl-poly "CONCRETE"
    (list (list xL (- y-gir-to 0.6)) (list xL (+ y-frl-e 19.5)) (list (+ xL 3.5) (+ y-frl-e 19.5))
          (list (+ xL 4.8) (+ y-frl-e 7.0)) (list xCL (+ y-frl-e 3.2)) (list xCL y-wc-be))
    nil)
  (dl-poly "CONCRETE"
    (list (list xR (- y-gir-to 0.6)) (list xR (+ y-frl-e 19.5)) (list (- xR 3.5) (+ y-frl-e 19.5))
          (list (- xR 4.8) (+ y-frl-e 7.0)) (list xCR (+ y-frl-e 3.2)) (list xCR y-wc-be))
    nil)
  (dl-line "CONCRETE_HIDDEN" xCL (+ y-frl-e 1.6) xCR (+ y-frl-e 1.6))

  ;; Drainage Spouts angled diagonally through kerbs
  (dl-poly "BEARING_STOPPER" (list (list (+ xCL 1.8) y-frl-e) (list (- xL 3.2) (- y-gir-to 9.2))) nil)
  (dl-poly "BEARING_STOPPER" (list (list (+ xCL 3.2) y-frl-e) (list (- xL 1.8) (- y-gir-to 9.8))) nil)
  (dl-poly "BEARING_STOPPER" (list (list (- xCR 1.8) y-frl-e) (list (+ xR 3.2) (- y-gir-to 9.2))) nil)
  (dl-poly "BEARING_STOPPER" (list (list (- xCR 3.2) y-frl-e) (list (+ xR 1.8) (- y-gir-to 9.8))) nil)

  ;; 2.5% Camber Slope Arrows
  (dl-text "TEXT_LABELS" (- cx 34.0) (+ y-frl-c 4.2) 3.1 "SLOPE 2.5%" 0.0 1 0 0.85)
  (dl-line "TEXT_LABELS" (- cx 16.0) (+ y-frl-c 2.6) (- cx 52.0) (+ y-frl-c 1.7))
  (dl-arrow "TEXT_LABELS" (- cx 43.0) (+ y-frl-c 1.92) (- cx 52.0) (+ y-frl-c 1.7) 3.2 1.0)

  (dl-text "TEXT_LABELS" (+ cx 34.0) (+ y-frl-c 4.2) 3.1 "SLOPE 2.5%" 0.0 1 0 0.85)
  (dl-line "TEXT_LABELS" (+ cx 16.0) (+ y-frl-c 2.6) (+ cx 52.0) (+ y-frl-c 1.7))
  (dl-arrow "TEXT_LABELS" (+ cx 43.0) (+ y-frl-c 1.92) (+ cx 52.0) (+ y-frl-c 1.7) 3.2 1.0)

  ;; ---- NATIVE ASSOCIATIVE DIMENSIONS ON SECTION 1-1 (GFC_DIM_75 = 50.737) ----
  (dl-dim-h "GFC_DIM_75" xL  xCL (+ y-frl-e 19.5) (+ y-frl-e 19.5) 558.35 "")
  (dl-dim-h "GFC_DIM_75" xCL xCR (+ y-frl-e 19.5) (+ y-frl-e 19.5) 558.35 "")
  (dl-text  "DIMENSIONS" cx 554.4 2.9 "CARRIAGEWAY" 0.0 1 0 0.85)
  (dl-dim-h "GFC_DIM_75" xCR xR  (+ y-frl-e 19.5) (+ y-frl-e 19.5) 558.35 "")
  (dl-dim-h "GFC_DIM_75" xL  xR  558.35 558.35 569.69 "")
  (dl-text  "DIMENSIONS" cx 565.7 2.9 "DECK WIDTH" 0.0 1 0 0.85)

  ;; Girder spacing 3000 (TYP.), Girder depth 2800, Outer 700, Jack 1500 (TYP.)
  (dl-dim-h "GFC_DIM_75" (- cx dx-g) cx (+ y-gir-bo 28.0) (+ y-gir-bo 28.0) (+ y-gir-bo 28.0) "")
  (dl-text  "DIMENSIONS" (- cx (* 0.5 dx-g)) (+ y-gir-bo 24.0) 2.75 "(TYP.)" 0.0 1 0 0.85)
  (dl-dim-v "GFC_DIM_75" y-gir-bo y-gir-to 223.6 223.6 223.6 "")
  (dl-dim-h "GFC_DIM_75" (+ (+ cx dx-g) (/ 500.0 sc)) xR (+ y-gir-bo 20.0) (+ y-gir-bo 20.0) (+ y-gir-bo 20.0) "")
  (dl-dim-h "GFC_DIM_75" (+ cx dx-jk) (+ cx dx-g) y-cap-b y-cap-b (- y-cap-b 7.8) "")
  (dl-text  "DIMENSIONS" (+ cx (* 0.5 (+ dx-jk dx-g))) (- y-cap-b 11.6) 2.75 "(TYP.)" 0.0 1 0 0.85)

  ;; Left Cap & Pedestal Dimensions: 350(MIN), 300, 300
  (dl-dim-v "GFC_DIM_75" y-cap y-gir-bo xL (- (- cx dx-g) 8.87) (- xL 32.0) "350(MIN)")
  (dl-dim-v "GFC_DIM_75" y-cap-m y-cap   xL xL (- xL 18.0) "")
  (dl-dim-v "GFC_DIM_75" y-cap-b y-cap-m xL xL (- xL 9.5) "")

  ;; Return Wall 850 + 850 & Footing 8400 + (1000 + 1000 = 2000)
  (dl-dim-h "GFC_DIM_75" xL (+ xL w-rw) (+ y-ft2 10.5) (+ y-ft2 10.5) (+ y-ft2 10.5) "")
  (dl-dim-h "GFC_DIM_75" (- xR w-rw) xR (+ y-ft2 10.5) (+ y-ft2 10.5) (+ y-ft2 10.5) "")
  (dl-dim-h "GFC_DIM_75" xL xR (- y-ft2 6.8) (- y-ft2 6.8) (- y-ft2 6.8) "")
  (dl-text  "TEXT_LABELS" cx (- y-ft2 11.2) 2.95 "RCC WALL TYPE ABUTMENT" 0.0 1 0 0.85)
  (dl-dim-h "GFC_DIM_75" xL xR (+ y-fdn 8.0) (+ y-fdn 8.0) (+ y-fdn 8.0) "")

  (dl-dim-v "GFC_DIM_75" y-fdn y-ft1 xR xR (+ xR 10.5) "")
  (dl-dim-v "GFC_DIM_75" y-ft1 y-ft2 xR xR (+ xR 10.5) "")
  (dl-dim-v "GFC_DIM_75" y-fdn y-ft2 (+ xR 10.5) (+ xR 10.5) (+ xR 19.5) "")

  ;; ---- CALLOUT LEADERS & LEVEL FLAGS ON SECTION 1-1 ----
  (dl-ground-symbol (- xL 22.0) y-gl)
  (dl-solid3 "TEXT_LABELS" (- xL 12.0) y-fdn (- xL 15.5) (+ y-fdn 5.0) (- xL 8.5) (+ y-fdn 5.0))
  (dl-line   "TEXT_LABELS" (- xL 24.0) y-fdn xL y-fdn)
  (dl-text   "TEXT_LABELS" (- xL 52.0) (+ y-fdn 6.4) 3.1 "FOUNDING LVL." 0.0 0 0 0.84)

  (dl-level-mark2 "TEXT_LABELS" 291.5 y-frl-c "F.R.L=1552.568M" "")
  (dl-level-mark2 "TEXT_LABELS" 291.5 y-cap   "ABUT CAP TOP" "LVL.=1549.046M")
  (dl-level-mark2 "TEXT_LABELS" 291.5 y-gl    "GL=1546.803M" "")
  (dl-level-mark2 "TEXT_LABELS" 291.5 y-fdn   "FDN=1542.803M" "")

  (dl-poly "TEXT_LABELS" (list (list xR (+ y-frl-e 16.0)) (list 292.0 556.5) (list 298.0 556.5)) nil)
  (dl-arrow "TEXT_LABELS" (+ xR 5.0) (+ y-frl-e 18.2) xR (+ y-frl-e 16.0) 2.4 0.8)
  (dl-text "TEXT_LABELS" 299.5 557.2 3.0 "RCC CRASH BARRIER" 0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" 299.5 552.5 3.0 "(TYP.)"            0.0 0 0 0.84)

  (dl-poly "TEXT_LABELS" (list (list (+ xL 2.9) (- y-gir-to 0.6)) (list 68.0 521.5) (list 60.0 521.5)) nil)
  (dl-arrow "TEXT_LABELS" (- xL 3.0) (+ y-gir-to 2.5) (+ xL 2.5) (- y-gir-to 0.6) 2.3 0.76)
  (dl-text "TEXT_LABELS"  8.0 520.6 2.95 "DRIP COURSE (TYP.)" 0.0 0 0 0.84)

  (dl-poly "TEXT_LABELS" (list (list (- xL 2.5) (- y-gir-to 9.5)) (list 75.0 502.5) (list 68.0 502.5)) nil)
  (dl-arrow "TEXT_LABELS" (- xL 7.5) (- y-gir-to 9.5) (- xL 2.5) (- y-gir-to 9.5) 2.3 0.76)
  (dl-text "TEXT_LABELS"  8.0 501.6 2.95 "DRAINAGE SPOUT(TYP.)" 0.0 0 0 0.84)

  (dl-poly "TEXT_LABELS" (list (list (- (- cx dx-g) 2.95) (+ y-gir-bo 28.0)) (list 65.0 485.0) (list 57.0 485.0)) nil)
  (dl-arrow "TEXT_LABELS" (- (- cx dx-g) 8.5) (+ y-gir-bo 28.0) (- (- cx dx-g) 2.95) (+ y-gir-bo 28.0) 2.3 0.76)
  (dl-text "TEXT_LABELS" 16.0 485.8 2.95 "PRECAST PSC"   0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" 16.0 481.2 2.95 "GIRDER (TYP.)" 0.0 0 0 0.84)

  (dl-poly "TEXT_LABELS" (list (list (+ xL 5.0) (+ y-cap 5.5)) (list 75.0 426.0) (list 68.0 426.0)) nil)
  (dl-arrow "TEXT_LABELS" (- xL 1.0) (+ y-cap 1.2) (+ xL 5.0) (+ y-cap 5.5) 2.3 0.76)
  (dl-text "TEXT_LABELS" 10.0 431.0 2.9 "LONGITUDINAL CUM"       0.0 0 0 0.83)
  (dl-text "TEXT_LABELS" 10.0 426.4 2.9 "TRANSVERSE"             0.0 0 0 0.83)
  (dl-text "TEXT_LABELS" 10.0 421.8 2.9 "SEISMIC STOPPER (TYP.)" 0.0 0 0 0.83)

  ;; C/L OF BRG. and C/L OF JACK labels cleanly below cap
  (dl-cl-symbol "TEXT_LABELS" (- (- cx dx-g) 2.5) (- y-cap-b 11.2) 2.8)
  (dl-text "TEXT_LABELS" (+ (- cx dx-g) 2.5) (- y-cap-b 11.8) 2.8 "OF BRG." 0.0 0 0 0.84)
  (dl-cl-symbol "TEXT_LABELS" (- (- cx dx-jk) 2.0) (- y-cap-b 4.5) 2.8)
  (dl-text "TEXT_LABELS" (+ (- cx dx-jk) 3.0) (- y-cap-b 5.1) 2.8 "OF JACK" 0.0 0 0 0.84)

  ;; WEEP HOLES (TYP.) 2-branch leader
  (dl-poly "TEXT_LABELS" (list (list (+ cx (* 0.5 (/ 1000.0 sc))) (+ y-ft2 24.5)) (list (+ cx 2.0) (+ y-ft2 11.0)) (list (- cx 5.0) (+ y-ft2 11.0))) nil)
  (dl-poly "TEXT_LABELS" (list (list (+ cx (* 1.5 (/ 1000.0 sc))) (+ y-ft2 24.5)) (list (+ cx 2.0) (+ y-ft2 11.0))) nil)
  (dl-arrow "TEXT_LABELS" (+ cx 7.5) (+ y-ft2 21.0) (+ cx (* 0.5 (/ 1000.0 sc))) (+ y-ft2 24.5) 2.1 0.7)
  (dl-arrow "TEXT_LABELS" (+ cx 25.0) (+ y-ft2 21.5) (+ cx (* 1.5 (/ 1000.0 sc))) (+ y-ft2 24.5) 2.1 0.7)
  (dl-text "TEXT_LABELS" (- cx 42.0) (+ y-ft2 12.2) 2.9 "WEEP HOLES" 0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" (- cx 42.0) (+ y-ft2  7.8) 2.9 "(TYP.)"     0.0 0 0 0.84)

  ;; 100mm THK. LEVELLING COURSE (TYP.)
  (dl-poly "TEXT_LABELS" (list (list (+ xR 2.0) y-pcc) (list 276.0 318.5) (list 283.0 318.5)) nil)
  (dl-arrow "TEXT_LABELS" (+ xR 7.0) (- y-pcc 3.5) (+ xR 2.0) y-pcc 2.3 0.76)
  (dl-text "TEXT_LABELS" 284.5 319.2 2.95 "100mm THK. LEVELLING" 0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" 284.5 314.6 2.95 "COURSE (TYP.)"        0.0 0 0 0.84)

  ;; Section Title
  (dl-title-ul cx 298.5 6.8 "SECTION 1-1" "(SCALE 1:75)")
)

;; ----------------------------------------------------------------------------
;; 2. DETAIL-'A' (SCALE 1:75, GFC_DIM_75 = 50.737) — BOTTOM-LEFT OF SHEET 2
;; ----------------------------------------------------------------------------
(defun dl-draw-gad2-detailA ( / sc x-brg x-exp x-shL x-shR x-capL x-capR x-dwR x-dwL x-corL
                              x-girL x-girR x-apsL w-fm y-shB y-capB y-capT y-girB y-girT y-dckT y-frl
                              y-apsT y-apsB y-pccB y-corB y-corS fy xr-edge cxp ti tx)
  (setq sc     50.737
        x-shL  127.50
        x-shR  (+ x-shL (/ 1000.0 sc))    ;; 147.21 (1000mm shaft)
        x-brg  (* 0.5 (+ x-shL x-shR))    ;; 137.355
        x-exp  (- x-brg (/ 750.0 sc))     ;; 122.57 (750mm -> 14.78 mm)
        x-capL (- x-shL (/ 600.0 sc))     ;; 115.67 (600mm rear cap projection)
        x-capR (+ x-shR (/ 100.0 sc))     ;; 149.18 (100mm front cap projection; total 1700!)
        x-dwR  (- x-exp (/ 20.0 sc))      ;; 122.18 (half of 40mm exp gap)
        x-dwL  (- x-dwR (/ 300.0 sc))     ;; 116.27 (300mm dirt wall)
        x-corL (- x-dwL (/ 300.0 sc))     ;; 110.36 (300x300 corbel bracket)
        x-girL (+ x-exp (/ 20.0 sc))      ;; 122.97 (girder/deck end)
        x-girR 251.07                     ;; right break line of girder/deck
        x-apsL 47.29                      ;; left break line of approach slab
        w-fm   (/ 600.0 sc)               ;; 11.83  (600mm filter media)
        y-shB  103.62                     ;; bottom break line of abutment shaft
        y-capB 145.65
        y-capT (+ y-capB (/ 600.0 sc))    ;; 157.48 (600mm cap depth)
        y-girB (+ y-capT (/ 350.0 sc))    ;; 164.38 (350 MIN pedestal + bearing)
        y-girT (+ y-girB (/ 2800.0 sc))   ;; 219.57 (2800mm PSC girder)
        y-dckT (+ y-girT (/ 220.0 sc))    ;; 223.91 (220mm deck slab)
        y-frl  (+ y-dckT (/ 65.0 sc)))    ;; 225.19 (65mm wearing course)

  ;; Centerlines of Exp. Joint & Bearing
  (dl-ltype-line "SECTION_CENTER" "CENTER" x-exp 212.0 x-exp 264.0)
  (dl-ltype-line "SECTION_CENTER" "CENTER" x-brg 140.0 x-brg 254.0)
  (dl-cl-symbol "TEXT_LABELS" (- x-exp 1.8) 267.0 2.8)
  (dl-text "TEXT_LABELS" (+ x-exp 3.2) 266.4 2.75 "OF EXP. JOINT" 0.0 0 0 0.84)
  (dl-cl-symbol "TEXT_LABELS" (- x-brg 1.8) 257.0 2.8)
  (dl-text "TEXT_LABELS" (+ x-brg 3.2) 256.4 2.75 "OF BEARING" 0.0 0 0 0.84)

  ;; ---- ABUTMENT SHAFT, CAP (600+1000+100=1700), DIRT WALL (300) & CORBEL (300x300) ----
  (dl-line "CONCRETE" x-shL y-shB x-shL y-capB)
  (dl-line "CONCRETE" x-shR y-shB x-shR y-capB)
  (dl-break-h "CONCRETE_HIDDEN" (- x-shL 14.0) (+ x-shR 5.0) y-shB)

  (setq y-apsT y-frl
        y-apsB (- y-apsT (/ 300.0 sc))    ;; 219.28
        y-pccB (- y-apsB (/ 150.0 sc))    ;; 216.32
        y-corB (- y-apsB (/ 300.0 sc))    ;; 213.37
        y-corS (- y-corB (/ 300.0 sc)))   ;; 207.46

  (dl-poly "CONCRETE"
    (list
      (list x-capL y-capB)
      (list x-capR y-capB)
      (list x-capR y-capT)
      (list x-dwR  y-capT)
      (list x-dwR  y-frl)
      (list x-dwL  y-frl)
      (list x-dwL  y-apsB)
      (list x-corL y-apsB)
      (list x-corL y-corB)
      (list x-capL y-corS)
    )
    T)

  ;; Strip seal / elastomeric expansion joint block at top of 40mm gap
  (dl-rect "BEARING_STOPPER" (- x-dwR 1.8) (- y-frl 2.5) (+ x-girL 1.8) y-frl)
  (dl-line "BEARING_STOPPER" (- x-dwR 1.8) (- y-frl 2.5) (+ x-girL 1.8) y-frl)
  (dl-line "BEARING_STOPPER" (- x-dwR 1.8) y-frl (+ x-girL 1.8) (- y-frl 2.5))

  ;; ---- 300 THK. RCC APPROACH SLAB + 150 THK. LEVELING COURSE ----
  (dl-line "BEARING_STOPPER" (- x-dwL 0.35) y-apsB (- x-dwL 0.35) y-apsT)
  (dl-rect "CONCRETE" x-apsL y-apsB (- x-dwL 0.35) y-apsT)
  (dl-rect "CONCRETE" x-apsL y-pccB x-corL y-apsB)
  (dl-pcc-hatch x-apsL y-pccB x-corL y-apsB)
  (dl-break-v "CONCRETE_HIDDEN" x-apsL (- y-pccB 3.0) (+ y-apsT 3.0))

  ;; ---- 600mm THK. FILTER MEDIA (PACKED POLYGONAL COBBLESTONE MASONRY) ----
  (dl-poly "EARTH_FILTER"
    (list
      (list (- x-corL w-fm) y-pccB)
      (list x-corL y-pccB)
      (list x-corL y-corB)
      (list x-capL y-corS)
      (list x-capL y-capB)
      (list x-shL  y-capB)
      (list x-shL  y-shB)
      (list (- x-shL w-fm) y-shB)
      (list (- x-shL w-fm) (- y-capB 3.0))
      (list (- x-capL w-fm) y-capB)
      (list (- x-capL w-fm) y-corS)
      (list (- x-corL w-fm) y-corB)
    )
    T)
  ;; Honeycomb polygonal stones (leaving a clean white pocket at y=123..131 for the 600 dim!)
  (setq fy (+ y-shB 2.2))
  (while (< fy (- y-pccB 1.5))
    (if (or (< fy 123.0) (> fy 131.5))
      (progn
        (setq xr-edge
          (cond
            ((< fy y-capB) x-shL)
            ((< fy y-corS) x-capL)
            (T             x-corL)
          )
        )
        (foreach off '(2.1 5.9 9.7)
          (setq cxp (- xr-edge off))
          (dl-poly "HATCH"
            (list
              (list (- cxp 1.55) (- fy 0.75))
              (list (+ cxp 0.10) (- fy 1.45))
              (list (+ cxp 1.65) (- fy 0.65))
              (list (+ cxp 1.50) (+ fy 0.85))
              (list (- cxp 0.15) (+ fy 1.40))
              (list (- cxp 1.65) (+ fy 0.70))
            )
            T)
        )
      )
    )
    (setq fy (+ fy 3.15))
  )

  ;; ---- SPHERICAL BEARING + PEDESTAL + HATCHED SEISMIC STOPPER + PSC GIRDER + DECK ----
  (dl-rect "BEARING_STOPPER" (+ x-dwR 0.4) y-capT (- x-brg 6.8) (+ y-capT 14.5))
  (dl-hatch-rect-45 "HATCH"  (+ x-dwR 0.4) y-capT (- x-brg 6.8) (+ y-capT 14.5) 1.35)
  (dl-draw-spherical-brg x-brg y-capT y-girB)

  (dl-rect "CONCRETE" x-girL y-girB x-girR y-girT)
  (dl-line "CONCRETE" x-girL (- y-girT 2.96) x-girR (- y-girT 2.96))
  (dl-line "CONCRETE" (+ x-girL 49.0) (+ y-girB 4.9) x-girR (+ y-girB 4.9))
  (dl-line "CONCRETE" (+ x-girL 28.0) y-girB (+ x-girL 49.0) (+ y-girB 4.9))
  ;; End-diaphragm lines over bearing & 9 vertical taper ribs
  (dl-line "CONCRETE" (- x-brg 3.5) y-girB (- x-brg 3.5) y-girT)
  (dl-line "CONCRETE" (+ x-brg 3.5) y-girB (+ x-brg 3.5) y-girT)
  (setq ti 0)
  (while (<= ti 8)
    (setq tx (+ x-girL 49.0 (* ti 4.4)))
    (dl-line "HATCH" tx (+ y-girB 4.9) tx (- y-girT 2.96))
    (setq ti (1+ ti))
  )
  (dl-rect "CONCRETE" x-girL y-girT x-girR y-dckT)
  (dl-rect "CONCRETE" x-girL y-dckT x-girR y-frl)
  (dl-break-v "CONCRETE_HIDDEN" x-girR (- y-girB 4.5) (+ y-frl 4.5))

  ;; ---- NATIVE DIMENSIONS ON DETAIL-'A' (GFC_DIM_75 = 50.737) ----
  (dl-dim-h "GFC_DIM_75" x-exp x-brg y-frl y-frl 245.5 "")
  ;; Approach slab 300 & PCC 150 on left
  (dl-dim-v "GFC_DIM_75" y-apsB y-apsT x-apsL x-apsL (+ x-apsL 11.5) "")
  (dl-dim-v "GFC_DIM_75" y-pccB y-apsB x-apsL x-apsL (- x-apsL 7.0) "")
  ;; Corbel 300 x 300 & Dirt wall 300
  (dl-dim-h "GFC_DIM_75" x-corL x-dwL y-apsT y-apsT (+ y-apsT 7.5) "")
  (dl-dim-h "GFC_DIM_75" x-dwL  x-dwR y-frl  y-frl  (+ y-frl 14.5) "")
  (dl-dim-v "GFC_DIM_75" y-corB y-apsB x-corL x-corL (- x-corL 14.5) "")
  (dl-dim-v "GFC_DIM_75" y-corS y-corB x-corL x-capL (- x-corL 21.0) "")

  ;; Deck Slab 220, Girder 2800, Bearing 350(MIN.) & Cap 600
  (dl-dim-v "GFC_DIM_75" y-girT y-dckT (- x-girR 16.0) (- x-girR 16.0) (- x-girR 16.0) "")
  (dl-dim-v "GFC_DIM_75" y-girB y-girT (- x-girR 23.4) (- x-girR 23.4) (- x-girR 23.4) "")
  ;; 350(MIN.) with horizontal text below girder soffit (matching Consultant Z4!)
  (dl-line  "DIMENSIONS" x-capR y-capT (+ x-capR 16.5) y-capT)
  (dl-line  "DIMENSIONS" (+ x-capR 14.0) (- y-capT 4.0) (+ x-capR 14.0) (+ y-girB 4.0))
  (dl-arrow "DIMENSIONS" (+ x-capR 14.0) (- y-capT 3.5) (+ x-capR 14.0) y-capT 1.8 0.56)
  (dl-arrow "DIMENSIONS" (+ x-capR 14.0) (+ y-girB 3.5) (+ x-capR 14.0) y-girB 1.8 0.56)
  (dl-text  "DIMENSIONS" (+ x-capR 16.2) (+ y-capT 2.2) 2.55 "350(MIN.)" 0.0 0 0 0.84)
  (dl-dim-v "GFC_DIM_75" y-capB y-capT x-capR x-capR (+ x-capR 7.5) "")

  ;; Cap & Stem Width: 600 + 1000 + 100 = 1700 cleanly across lower stem (100 label right of ext line!)
  (dl-dim-h "GFC_DIM_75" x-capL x-shL  y-capB 127.0 127.0 "")
  (dl-dim-h "GFC_DIM_75" x-shL  x-shR  127.0  127.0 127.0 "")
  (dl-line  "DIMENSIONS" x-capR y-capB x-capR 124.5)
  (dl-line  "DIMENSIONS" (- x-shR 4.0) 127.0 (+ x-capR 6.5) 127.0)
  (dl-arrow "DIMENSIONS" (+ x-capR 4.5) 127.0 x-capR 127.0 1.7 0.55)
  (dl-text  "DIMENSIONS" (+ x-capR 2.2) 126.2 2.45 "100" 0.0 0 0 0.84)
  (dl-dim-h "GFC_DIM_75" x-capL x-capR 127.0  124.5 117.5 "")

  ;; ---- CALLOUT LEADERS ON DETAIL-'A' ----
  (dl-poly "TEXT_LABELS" (list (list (- x-dwL 0.2) y-frl) (list 108.0 239.5) (list 98.0 239.5)) nil)
  (dl-arrow "TEXT_LABELS" 112.5 232.0 (- x-dwL 0.2) y-frl 2.2 0.72)
  (dl-text "TEXT_LABELS" 10.0 240.5 2.75 "10mm BITUMINOUS JOINT FILLER" 0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" 10.0 236.2 2.75 "WITH JOINT SEALING COMPOUND"  0.0 0 0 0.82)

  (dl-poly "TEXT_LABELS" (list (list 76.0 (- y-apsT 2.5)) (list 76.0 198.5) (list 66.0 198.5)) nil)
  (dl-text "TEXT_LABELS" 10.0 199.4 2.8 "300 THK. RCC"  0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" 10.0 195.0 2.8 "APPROACH SLAB" 0.0 0 0 0.84)

  (dl-poly "TEXT_LABELS" (list (list 86.0 (- y-apsB 1.4)) (list 86.0 184.5) (list 74.0 184.5)) nil)
  (dl-text "TEXT_LABELS" 10.0 185.4 2.8 "150 THK. LEVELING" 0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" 10.0 181.0 2.8 "COURSE"            0.0 0 0 0.84)

  (dl-text "TEXT_LABELS" (+ x-exp 3.0) 235.5 2.7 "40mm THK."       0.0 0 0 0.82)
  (dl-text "TEXT_LABELS" (+ x-exp 3.0) 231.2 2.7 "EXP. GAP (TYP.)" 0.0 0 0 0.82)

  (dl-poly "TEXT_LABELS" (list (list 188.0 y-frl) (list 188.0 250.5) (list 195.0 250.5)) nil)
  (dl-arrow "TEXT_LABELS" 188.0 (+ y-frl 5.5) 188.0 y-frl 2.2 0.72)
  (dl-text "TEXT_LABELS" 196.2 251.4 2.8 "65mm. THK."     0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" 196.2 247.0 2.8 "WEARING COURSE" 0.0 0 0 0.84)

  (dl-poly "TEXT_LABELS" (list (list 200.0 (- y-dckT 2.0)) (list 200.0 237.5) (list 207.0 237.5)) nil)
  (dl-arrow "TEXT_LABELS" 200.0 (+ y-dckT 3.5) 200.0 (- y-dckT 1.8) 2.2 0.72)
  (dl-text "TEXT_LABELS" 208.2 238.4 2.8 "CAST-IN-SITU" 0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" 208.2 234.0 2.8 "DECK SLAB"    0.0 0 0 0.84)

  (dl-text "TEXT_LABELS" (+ x-girL 19.5) (+ y-girB 35.0) 2.85 "PRECAST" 0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" (+ x-girL 19.5) (+ y-girB 30.6) 2.85 "PSC"     0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" (+ x-girL 19.5) (+ y-girB 26.2) 2.85 "GIRDER"  0.0 0 0 0.84)

  (dl-poly "TEXT_LABELS" (list (list (+ x-brg 5.5) (- y-girB 1.4)) (list 174.0 137.0) (list 182.0 137.0)) nil)
  (dl-arrow "TEXT_LABELS" (+ x-brg 10.5) (- y-girB 5.0) (+ x-brg 5.5) (- y-girB 1.4) 2.2 0.72)
  (dl-text "TEXT_LABELS" 183.2 137.8 2.85 "SPHERICAL" 0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" 183.2 133.4 2.85 "BEARING"   0.0 0 0 0.84)

  (dl-line "TEXT_LABELS" x-shR 111.0 182.0 111.0)
  (dl-arrow "TEXT_LABELS" (+ x-shR 6.0) 111.0 x-shR 111.0 2.3 0.75)
  (dl-text "TEXT_LABELS" 183.2 111.8 2.85 "RCC WALL TYPE" 0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" 183.2 107.4 2.85 "ABUTMENT"      0.0 0 0 0.84)

  (dl-line "TEXT_LABELS" (- x-shL w-fm) 111.0 105.0 111.0)
  (dl-arrow "TEXT_LABELS" (- (- x-shL w-fm) 6.0) 111.0 (- x-shL w-fm) 111.0 2.3 0.75)
  (dl-text "TEXT_LABELS" 62.0 111.8 2.85 "600mm THK."   0.0 0 0 0.84)
  (dl-text "TEXT_LABELS" 62.0 107.4 2.85 "FILTER MEDIA" 0.0 0 0 0.84)

  ;; Detail Title
  (dl-title-ul 135.0 87.5 5.6 "DETAIL- 'A'" "(SCALE 1:75)")
)

;; ----------------------------------------------------------------------------
;; 3. COMPLETE NOTES:- (ALL 21 OFFICIAL NOTES AT x = 569.6 .. 826.0)
;; ----------------------------------------------------------------------------
(defun dl-draw-gad2-notes ( / xn yn gad2-notes ny item rcol)
  (setq xn 569.58 yn 557.50)
  (dl-text "VIEW_TITLES" xn yn 5.6 "NOTES:-" 0.0 0 0 0.88)
  (dl-line "VIEW_TITLES" xn (- yn 1.3) (+ xn 35.5) (- yn 1.3))

  (setq gad2-notes
    (list
      '(0.0  "1.  ALL DIMENSIONS ARE IN MILLIMETERS & LEVELS IN METERS UNLESS OTHERWISE" "" 0.0)
      '(8.2  "MENTIONED. ONLY WRITTEN DIMENSIONS ARE TO BE FOLLOWED. NO DIMENSION IS TO BE" "" 0.0)
      '(8.2  "SCALED." "" 0.0)
      '(0.0  "2.  PROPOSED STRUCTURE IS DESIGNED IN ACCORDANCE WITH PROVISION OF CLAUSE 204" "" 0.0)
      '(8.2  "AND 205 OF IRC:6-2017 FOR MOST SEVERE LOADING OF:" "" 0.0)
      '(12.5 "ONE LANE OF CLASS A OR 1 LANE 70R SHALL BE APPLIED OVER THE STRUCTURE" "BULLET" 0.0)
      '(12.5 "AS PER IRC-6-2017 CLAUSE" "" 0.0)
      '(12.5 "204.3." "" 0.0)
      '(12.5 "ONE LANE OF SV LOADING IN ACCORDANCE WITH CLAUSE 204.5 OF IRC 6-2017." "BULLET" 0.0)
      '(0.0  "3.  CONCRETE SHALL BE DESIGN MIX WITH A MINIMUM 28 DAYS CHARACTERISTIC STRENGTH ON" "" 0.0)
      '(8.2  "150mm CUBES AS FOLLOWS :-" "" 0.0)
      '(8.2  "PRECAST PSC GIRDER"                      "-50 MPa" 126.0)
      '(8.2  "RCC CAST-IN-SITU DECK SLAB"              "-40 MPa" 126.0)
      '(8.2  "SUBSTRUCTURE"                            "-35 MPa" 126.0)
      '(8.2  "PILE & PILE CAP"                         "-35 MPa" 126.0)
      '(8.2  "RCC RETURN WALL & RETAINING WALL"        "-35 MPa" 126.0)
      '(8.2  "RCC CRASH BARRIER"                       "-40 MPa" 126.0)
      '(8.2  "RCC APPROACH SLAB"                       "-30 MPa" 126.0)
      '(8.2  "PEDESTAL & SEISMIC STOPPER"              "-40 MPa" 126.0)
      '(8.2  "LEVELING COURSE UNDER APPROACH SLAB"     "-15 MPa" 126.0)
      '(8.2  "LEVELING COURSE UNDER FOUNDATION"        "-10 MPa" 126.0)
      '(0.0  "4.  THE REINFORCING BARS SHALL BE OF THERMO MECHANICALLY TREATED (TMT) HYSD" "" 0.0)
      '(8.2  "BARS (GRADE DESIGNATION Fe-550D). CONFORMING TO IS:1786 STANDARDS." "" 0.0)
      '(0.0  "5.  PRESTRESSING STEEL SHALL BE STRESS RELIEVED LOW RELAXATION STRANDS" "" 0.0)
      '(8.2  "CONFORMING TO IS:14268." "" 0.0)
      '(0.0  "6.  THE BACKFILL BEHIND THE ABUTMENT, RETURN WALLS, MEDIAN WALLS, RETAINING WALLS" "" 0.0)
      '(8.2  "AND WING WALLS SHALL CONFIRM TO SPECIFICATION IN APPENDIX-8 OF IRC:78-2024" "" 0.0)
      '(8.2  "WITH PROVISION OF PROPER DRAINAGE. BACK FILL SHALL HAVE PROPERTIES C=0, %%c>=35%%d," "" 0.0)
      '(8.2  "d=20%%d & gd=20 kN/m3." "" 0.0)
      '(0.0  "7.  THE EXPOSURE CONDITION FOR THE BRIDGE IS SEVERE AS PER TABLE 14.1 OF IRC 112" "" 0.0)
      '(8.2  ": 2020. WATER/CEMENT RATIO, CEMENT CONTENT, COVER AND OTHER DURABILITY" "" 0.0)
      '(8.2  "CONSIDERATIONS SHALL BE DONE ACCORDINGLY." "" 0.0)
      '(0.0  "8.  CLEAR COVER TO OUTER MOST STEEL SHALL BE AS UNDER:-" "" 0.0)
      '(8.2  "a) FOR SUPER STRUCTURE"                  "-45mm" 96.0)
      '(8.2  "b) FOR FOUNDATION"                       "-75mm" 96.0)
      '(8.2  "c) FOR SUBSTRUCTURE:"                    ""      0.0)
      '(8.2  "i)  EARTH FACE"                          "-75mm" 96.0)
      '(8.2  "ii) NON EARTH FACE"                      "-50mm" 96.0)
      '(0.0  "9.  65mm THK. WEARING COURSE COMPRISING OF 40mm THK. ASPHALTIC CONCRETE OVER" "" 0.0)
      '(8.2  "LAID WITH 25mm THK. MASTIC ASPHALT SHALL BE PROVIDED AS PER SECTION 2702 OF" "" 0.0)
      '(8.2  "MORT&H SPECIFICATIONS." "" 0.0)
      '(0.0  "10. SPHERICAL BEARING SHALL BE PROVIDED AS PER IRC:83-2018 (PART III)" "" 0.0)
      '(0.0  "11. EXPANSION JOINTS SHALL BE PROVIDED AS PER PROVISION OF IRC:-SP-69-2011." "" 0.0)
      '(0.0  "12. DRAINAGE SPOUTS SHALL BE PROVIDED AS PER SECTION 2705 OF MORT&H" "" 0.0)
      '(8.2  "SPECIFICATIONS." "" 0.0)
      '(0.0  "13. 100mm DIA WEEP HOLES AT 1000mm C/C BOTH HORIZONTALLY AND VERTICALLY SHALL" "" 0.0)
      '(8.2  "BE PROVIDED IN STAGGERED MANNER IN VERTICAL WALLS AT A SLOPE OF 1 VERTICAL" "" 0.0)
      '(8.2  "TO 20 HORIZONTAL TOWARDS THE DRAINING FACE." "" 0.0)
      '(0.0  "14. WATER USED IN CONCRETING & CURING SHALL CONFIRM TO CLAUSE 18.4.5 OF IRC :" "" 0.0)
      '(8.2  "112-2020." "" 0.0)
      '(0.0  "15. EXPANSION GAP SHOWN IN THE GAD ARE TENTATIVE AND SHALL BE AS PER DETAILED" "" 0.0)
      '(8.2  "DESIGN." "" 0.0)
      '(0.0  "16. THE BRIDGE IS DESIGNED FOR SEISMIC ZONE-IV." "" 0.0)
      '(0.0  "17. ACTUAL LOAD TEST SHALL BE CARRIED ON A TEST PILE AS PER STANDARD" "" 0.0)
      '(8.2  "SPECIFICATION TO DETERMINE SAFE VERTICAL & LATERAL CAPACITY OF PILE. IT SHALL" "" 0.0)
      '(8.2  "HOWEVER BE ENSURED THAT IT IS NOT LESS THAN DESIGN WORKING LOAD." "" 0.0)
      '(0.0  "18. THIS DRAWING SHALL BE READ IN CONJUNCTION WITH RELEVANT HIGHWAY DRAWING. FRL" "" 0.0)
      '(8.2  "& CAMBER, SUPER ELEVATION AT PARTICULAR LOCATION SHALL BE VERIFIED WITH THE" "" 0.0)
      '(8.2  "HIGHWAY DRAWINGS." "" 0.0)
      '(0.0  "19. LEVELS, DIMENSIONS & TYPE OF FOUNDATION SHOWN IN GAD IS TENTATIVE & WILL BE" "" 0.0)
      '(8.2  "MODIFIED ACCORDINGLY AFTER DETAILED HYDRAULIC CALCULATION, HIGHWAY PLAN &" "" 0.0)
      '(8.2  "PROFILE & GEOTECH INVESTIGATION." "" 0.0)
      '(0.0  "20. SOIL BEARING CAPACITY ASSUMED IN DESIGN AT PROPOSED FOUNDING LEVEL IS 35t/m2." "" 0.0)
      '(8.2  "THIS SHALL BE GOT CONFIRMED BEFORE EXECUTION OF WORK AT SITE." "" 0.0)
      '(0.0  "21. THE DETAILS OF INSPECTION PLATFORM (LADDER) AT ALL PIER LOCATION, REFER TO THE" "" 0.0)
      '(8.2  "MISCELLANEOUS DRAWINGS." "" 0.0)
    )
  )

  (setq ny (- yn 8.2))
  (foreach item gad2-notes
    (if (= (caddr item) "BULLET")
      (dl-dot-on "NOTES" (+ xn 9.5) (+ ny 1.3) 0.80)
    )
    (dl-text "NOTES" (+ xn (car item)) ny 2.85 (cadr item) 0.0 0 0 0.78)
    (setq rcol (caddr item))
    (if (and (> (strlen rcol) 0) (/= rcol "BULLET"))
      (dl-text "NOTES" (+ xn (cadddr item)) ny 2.85 rcol 0.0 0 0 0.80)
    )
    (setq ny (- ny 5.65))
  )
)

;; ----------------------------------------------------------------------------
;; 4. MASTER COMMANDS: GADSH2  and  DLSD
;; ----------------------------------------------------------------------------
(defun c:GADSH2 ( / *error* old-cmd old-osm old-fil old-lay old-col old-lt old-lts)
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

  (dl-setup-layers-and-styles '(("GFC_DIM_75" 50.737)))
  (dl-draw-gad2-section11)
  (dl-draw-gad2-detailA)
  (dl-draw-gad2-notes)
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
  (princ "\n[Design Line] GAD Sheet 2 (GADSH2) generated successfully.")
  (princ)
)

(defun c:DLSD () (c:GADSH2))

(princ "\n======================================================================")
(princ "\n DESIGN LINE AutoLISP Loaded: GAD02_45M_SPAN_PSC_GIRDER_GAD_SH2.lsp")
(princ "\n Type  GADSH2  (or  DLSD ) and press ENTER to generate GAD Sheet 2.")

;;; --- Zero-Click AutoCAD Vector PDF Plotter (Type PDFNOW or PDFCOLOR) ---
(vl-load-com)
(setq *DL_ACTIVE_SHEET* "GAD02_45M_SPAN_PSC_GIRDER_GAD_SH2")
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
