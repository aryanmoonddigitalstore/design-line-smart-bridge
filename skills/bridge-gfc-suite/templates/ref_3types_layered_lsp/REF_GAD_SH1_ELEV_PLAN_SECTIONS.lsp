;; ============================================================================
;; DESIGN LINE CONSULTANCY — PARAMETRIC BRIDGE TEMPLATE: REF-GAD-SH1
;; ROLE    : General Arrangement Drawing Sheet-1 (Elevation + Half-Top/Half-Bot Plan + Quarter-Cone Pitching + Girder Sections)
;; FAMILIES: psci, tbeam, splate, sbox, box, slab
;; SOURCES : GAD Plan & Elevation Sections for 3/4/5-Girder.dxf | 01/02 PSC Girder GAD.dxf | 001 RCC General Arrangements.dxf | 01 ASTRA_IRC_GENERAL ARRANGEMENT OF COMPOSITE BRIDGE.dxf
;; COMMAND : REFGADSH1
;; ============================================================================

;; ============================================================================
;; BRIDGE-GFC-SUITE — REUSABLE BRIDGE CAD PRIMITIVES LIBRARY (LAYER 2)
;; Compatible with AutoCAD (APPLOAD) and standalone `lsp_compiler.py`
;; ============================================================================

(defun dl-ensure-ltypes ()
  (if (not (tblsearch "LTYPE" "DASHED"))
    (entmake
      (list
        '(0 . "LTYPE") '(100 . "AcDbSymbolTableRecord") '(100 . "AcDbLinetypeTableRecord")
        '(2 . "DASHED") '(70 . 0) '(3 . "Dashed __ __ __") '(72 . 65) '(73 . 2) '(40 . 3.0)
        '(49 . 2.0) '(74 . 0) '(49 . -1.0) '(74 . 0)
      )
    )
  )
  (if (not (tblsearch "LTYPE" "CENTER"))
    (entmake
      (list
        '(0 . "LTYPE") '(100 . "AcDbSymbolTableRecord") '(100 . "AcDbLinetypeTableRecord")
        '(2 . "CENTER") '(70 . 0) '(3 . "Center ____ _ ____") '(72 . 65) '(73 . 4) '(40 . 8.0)
        '(49 . 4.5) '(74 . 0) '(49 . -1.0) '(74 . 0) '(49 . 1.5) '(74 . 0) '(49 . -1.0) '(74 . 0)
      )
    )
  )
)

(defun dl-make-layer (name col ltype lw)
  (if (not (tblsearch "LAYER" name))
    (entmake
      (list
        '(0 . "LAYER") '(100 . "AcDbSymbolTableRecord") '(100 . "AcDbLayerTableRecord")
        (cons 2 name) '(70 . 0) (cons 62 col) (cons 6 ltype) (cons 370 lw)
      )
    )
    (command "_.LAYER" "_C" (itoa col) name "_LT" ltype name "_LW" (/ (float lw) 100.0) name "")
  )
)

(defun dl-line (lay x1 y1 x2 y2)
  (entmake
    (list '(0 . "LINE") (cons 8 lay) '(62 . 256)
      (list 10 (float x1) (float y1) 0.0)
      (list 11 (float x2) (float y2) 0.0)
    )
  )
)

(defun dl-poly (lay pts closed)
  (entmake
    (append
      (list '(0 . "LWPOLYLINE") '(100 . "AcDbEntity") (cons 8 lay) '(62 . 256)
        '(100 . "AcDbPolyline") (cons 90 (length pts)) (cons 70 (if closed 1 0)) '(43 . 0.0)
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
    (list '(0 . "CIRCLE") (cons 8 lay) '(62 . 256)
      (list 10 (float cx) (float cy) 0.0) (cons 40 (float r))
    )
  )
)

(defun dl-hexagon (lay cx cy r)
  (setq hpts
    (list
      (list (+ cx r) cy)
      (list (+ cx (* 0.5 r)) (+ cy (* 0.866025 r)))
      (list (- cx (* 0.5 r)) (+ cy (* 0.866025 r)))
      (list (- cx r) cy)
      (list (- cx (* 0.5 r)) (- cy (* 0.866025 r)))
      (list (+ cx (* 0.5 r)) (- cy (* 0.866025 r)))
    )
  )
  (dl-poly lay hpts T)
)

(defun dl-pill-box (lay cx cy r)
  (dl-rect lay (- cx (* 1.35 r)) (- cy (* 0.82 r)) (+ cx (* 1.35 r)) (+ cy (* 0.82 r)))
)

(defun dl-dot-on (lay cx cy r)
  (entmake
    (list
      '(0 . "LWPOLYLINE") '(100 . "AcDbEntity") (cons 8 lay) '(62 . 256)
      '(100 . "AcDbPolyline") '(90 . 2) '(70 . 1) (cons 43 (float r))
      (list 10 (float (- cx (* 0.5 r))) (float cy)) '(42 . 1.0)
      (list 10 (float (+ cx (* 0.5 r))) (float cy)) '(42 . 1.0)
    )
  )
)

(defun dl-solid3 (lay x1 y1 x2 y2 x3 y3)
  (entmake
    (list
      '(0 . "SOLID") (cons 8 lay) '(62 . 256)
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
      (list '(0 . "TEXT") (cons 8 lay) '(62 . 256) '(7 . "DL_ROMANS")
        (cons 10 pt) (cons 40 (float h)) (cons 41 (float wid)) (cons 50 rot-rad) (cons 1 txt)
      )
    )
    (entmake
      (list '(0 . "TEXT") (cons 8 lay) '(62 . 256) '(7 . "DL_ROMANS")
        (cons 10 pt) (cons 11 pt) (cons 40 (float h)) (cons 41 (float wid))
        (cons 50 rot-rad) (cons 72 halign) (cons 73 valign) (cons 1 txt)
      )
    )
  )
)

(defun dl-title-ul (cx y h txt)
  (dl-text "VIEW_TITLES" cx y h txt 0.0 1 0 0.90)
  (setq halfw (* 0.43 h (strlen txt)))
  (dl-line "VIEW_TITLES" (- cx halfw) (- y (* 0.32 h)) (+ cx halfw) (- y (* 0.32 h)))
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
      (dl-solid3 lay xtip ytip
        (+ bx (* 0.5 awid px)) (+ by (* 0.5 awid py))
        (- bx (* 0.5 awid px)) (- by (* 0.5 awid py))
      )
    )
  )
)

;; Style-switchable Bar Callout Leader + Tag Bubble ("circle" | "hexagon" | "pill_box")
(defun dl-bar-callout (tx ty bx by mark label bshape brad th)
  (dl-line "BAR_LABELS" tx ty bx by)
  (dl-arrow "BAR_LABELS" bx by tx ty 2.0 0.85)
  (if (= bshape "hexagon")
    (dl-hexagon "BAR_LABELS" bx by brad)
    (if (= bshape "pill_box")
      (dl-pill-box "BAR_LABELS" bx by brad)
      (dl-circle "BAR_LABELS" bx by brad)
    )
  )
  (dl-text "BAR_LABELS" bx by th mark 0.0 1 2 0.85)
  (if (> (strlen label) 0)
    (if (>= bx tx)
      (dl-text "TEXT_LABELS" (+ bx brad 1.4) by (* 0.88 th) label 0.0 0 2 0.85)
      (dl-text "TEXT_LABELS" (- bx brad 1.4) by (* 0.88 th) label 0.0 2 2 0.85)
    )
  )
)


;; ============================================================================
;; STANDARDIZED 17-LAYER INDIAN BRIDGE CAD SCHEMA (K-174)
;; ============================================================================
(defun dl-init-standard-bridge-layers ()
  (dl-ensure-ltypes)
  (dl-make-layer "BORDER"          7 "CONTINUOUS" 35)
  (dl-make-layer "TITLEBLOCK"      7 "CONTINUOUS" 25)
  (dl-make-layer "CONCRETE"        7 "CONTINUOUS" 35)
  (dl-make-layer "CONCRETE_HIDDEN" 8 "DASHED"     15)
  (dl-make-layer "STEEL_SECTION"   4 "CONTINUOUS" 35)
  (dl-make-layer "REBAR_MAIN"      1 "CONTINUOUS" 30)
  (dl-make-layer "REBAR_STIRRUP"   5 "CONTINUOUS" 20)
  (dl-make-layer "REBAR_DIST"      6 "CONTINUOUS" 18)
  (dl-make-layer "PT_CABLE"        2 "CONTINUOUS" 30)
  (dl-make-layer "BEARING_STOPPER" 30 "CONTINUOUS" 25)
  (dl-make-layer "EARTH_PITCHING"  8 "CONTINUOUS" 15)
  (dl-make-layer "HATCH"           8 "CONTINUOUS"  9)
  (dl-make-layer "CENTERLINE"      1 "CENTER"     13)
  (dl-make-layer "DIMENSIONS"      3 "CONTINUOUS" 13)
  (dl-make-layer "BAR_CALLOUT"     2 "CONTINUOUS" 15)
  (dl-make-layer "TEXT_LABELS"     7 "CONTINUOUS" 18)
  (dl-make-layer "VIEW_TITLES"     7 "CONTINUOUS" 25)
  (dl-make-layer "SCHEDULE_GRID"   3 "CONTINUOUS" 18)
)

(defun c:REFGADSH1 ()
  (setvar "CMDECHO" 0) (setvar "OSMODE" 0)
  (dl-init-standard-bridge-layers)
  (princ "\nTemplate REF-GAD-SH1 loaded with 17 standard bridge layers. Compile via ref_3types_lisp_vault.py with bridge_3d_handover.json.")
  (princ)
)
(princ)
