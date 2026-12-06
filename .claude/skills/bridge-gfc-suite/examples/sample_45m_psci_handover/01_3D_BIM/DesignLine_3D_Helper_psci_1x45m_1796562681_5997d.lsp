;; ============================================================================
;; DESIGN LINE CONSULTANCY SERVICES PVT LTD — DESIGN LINE SMART BRIDGE 3D AUTOCAD HELPER (.LSP)
;; Bridge : PSCI (1 Span(s), L=45.00 m, W=8.40 m)
;; DXF Mode: CONCRETE + ACTIVE REBAR  |  Units: 1:1 Millimeters ($INSUNITS = 4)
;; ============================================================================
;; How to Use in AutoCAD:
;;   1. Open the exported Pure 3D Bridge .DXF in AutoCAD.
;;   2. Type APPLOAD (or drag-and-drop this .LSP file into AutoCAD).
;;   3. Run any helper command below:
;;      - DL_SOLID        : Convert all 3D Concrete MESHes to watertight 3DSOLIDs
;;                          (ready for SECTIONPLANE, FLATSHOT, VIEWBASE, MASSPROP).
;;      - DL_VIEWS        : Set clean 3D Isometric view + X-Ray / Conceptual style.
;;      - DL_CUT          : Place a live transverse SECTIONPLANE at Mid-Span (X=22500 mm).
;;      - DL_REBAR_TOGGLE : Toggle all REBAR_* layers ON / OFF cleanly.
;; ============================================================================

(defun c:DL_SOLID (/ ss old_smc)
  (setq old_smc (getvar "SMOOTHMESHCONVERT"))
  (setvar "SMOOTHMESHCONVERT" 3)
  (setq ss (ssget "X" '((0 . "MESH") (8 . "CONC_*,BEARINGS"))))
  (if ss
    (progn
      (princ (strcat "\n[Design Line] Converting " (itoa (sslength ss)) " concrete 3D MESH objects to watertight 3DSOLIDs..."))
      (command "_.CONVTOSOLID" ss "")
      (princ "\n[Design Line] Done! Concrete is now 3DSOLID — ready for SECTIONPLANE, FLATSHOT, VIEWBASE & MASSPROP.")
    )
    (princ "\n[Design Line] No concrete MESH entities found (already 3DSOLID or empty).")
  )
  (if old_smc (setvar "SMOOTHMESHCONVERT" old_smc))
  (princ)
)

(defun c:DL_VIEWS ()
  (command "_.-VIEW" "_SEISO")
  (command "_.ZOOM" "_E")
  (command "_.VSCURRENT" "_X")
  (princ "\n[Design Line] 3D SE-Isometric View + X-Ray Visual Style applied.")
  (princ)
)

(defun c:DL_CUT (/ p1 p2)
  (setq p1 (list 22500.0 -5460.0 0.0))
  (setq p2 (list 22500.0 5460.0 0.0))
  (command "_.SECTIONPLANE" p1 p2)
  (princ "\n[Design Line] Live transverse SECTIONPLANE placed at Mid-Span X = 22500 mm. Select plane -> Live Section to drag.")
  (princ)
)

(defun c:DL_REBAR_TOGGLE (/ tbl lyr lname is_off)
  (setq is_off nil)
  (setq lyr (tblnext "LAYER" T))
  (while lyr
    (setq lname (strcase (cdr (assoc 2 lyr))))
    (if (wcmatch lname "REBAR_*")
      (if (< (cdr (assoc 62 lyr)) 0) (setq is_off T))
    )
    (setq lyr (tblnext "LAYER"))
  )
  (if is_off
    (progn
      (command "_.-LAYER" "_ON" "REBAR_*" "")
      (princ "\n[Design Line] All REBAR_* layers turned ON.")
    )
    (progn
      (command "_.-LAYER" "_OFF" "REBAR_*" "")
      (princ "\n[Design Line] All REBAR_* layers turned OFF (Concrete-Only View).")
    )
  )
  (princ)
)

(princ "\n==================================================================")
(princ "\n Design Line Smart Bridge 3D AutoCAD Helper Loaded (CONCRETE + ACTIVE REBAR)")
(princ "\n Commands: DL_SOLID | DL_VIEWS | DL_CUT | DL_REBAR_TOGGLE")
(princ "\n==================================================================")
(princ)
