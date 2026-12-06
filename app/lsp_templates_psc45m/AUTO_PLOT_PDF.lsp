;;; ============================================================================
;;; AUTO_PLOT_PDF.lsp — Zero-Click / Zero-Dialog AutoCAD to A1 Vector PDF Plotter
;;; Design Line Consultancy Services / Aaklan Infra
;;;
;;; HOW TO USE IN AUTOCAD:
;;;   1. Load once via APPLOAD -> select AUTO_PLOT_PDF.lsp
;;;   2. Type PDFNOW   + Enter -> Instant Black & White (monochrome.ctb) A1 PDF
;;;   3. Type PDFCOLOR + Enter -> Instant Colored Layer (acad.ctb) A1 PDF
;;;
;;; ZERO dialog boxes, ZERO button clicks. Saves directly into:
;;;   C:\Users\LAPTOP PC\Downloads\PSC_45m_Complete_15_AutoLISP_Drawings\05_AutoCAD_Direct_PDFs\
;;; ============================================================================

(vl-load-com)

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
    (if (and msg (not (wcmatch (strcase msg) "*BREAK*,*CANCEL*,*EXIT*")))
      (princ (strcat "\n[AutoPlot Error]: " msg))
    )
    (princ)
  )

  (setvar "CMDECHO" 0)
  (setvar "FILEDIA" 0)
  (setvar "CMDDIA" 0)
  (setvar "BACKGROUNDPLOT" 0)
  (if (= (getvar "TILEMODE") 0)
    (setvar "TILEMODE" 1)
  )

  (setq out_dir "C:/Users/LAPTOP PC/Downloads/PSC_45m_Complete_15_AutoLISP_Drawings/05_AutoCAD_Direct_PDFs")
  (vl-mkdir "C:/Users/LAPTOP PC/Downloads/PSC_45m_Complete_15_AutoLISP_Drawings")
  (vl-mkdir out_dir)

  (setq base_name
    (cond
      ((and (boundp '*DL_ACTIVE_SHEET*) *DL_ACTIVE_SHEET* (> (strlen *DL_ACTIVE_SHEET*) 0))
       *DL_ACTIVE_SHEET*)
      (T (vl-filename-base (getvar "DWGNAME")))
    )
  )

  (setq out_pdf (strcat out_dir "/" base_name suffix ".pdf"))
  ;; Delete previous unlocked PDF so -PLOT never asks overwrite confirmation;
  ;; if open/locked in a PDF viewer, append a timestamp automatically.
  (if (findfile out_pdf)
    (if (not (vl-file-delete out_pdf))
      (progn
        (setq ts (rtos (* 1000000.0 (rem (getvar "CDATE") 1.0)) 2 0))
        (setq out_pdf (strcat out_dir "/" base_name suffix "_" ts ".pdf"))
      )
    )
  )

  (command "_.ZOOM" "_E")
  (command "_.-PLOT"
    "_Y"                                        ; Detailed plot configuration? [Yes/No]
    "Model"                                     ; Layout name
    "DWG To PDF.pc3"                            ; Built-in AutoCAD vector PDF driver
    "ISO full bleed A1 (841.00 x 594.00 MM)"    ; Exact A1 bleedless sheet
    "_M"                                        ; Paper units: Millimeters
    "_L"                                        ; Orientation: Landscape
    "_N"                                        ; Plot upside down: No
    "_E"                                        ; Plot area: Extents
    "_F"                                        ; Plot scale: Fit
    "_C"                                        ; Plot offset: Center
    "_Y"                                        ; Plot with plot styles: Yes
    ctb_name                                    ; Plot style table ("monochrome.ctb" / "acad.ctb")
    "_Y"                                        ; Plot with lineweights: Yes
    "_A"                                        ; Shade plot: As displayed
    out_pdf                                     ; Output PDF path (no dialog!)
    "_N"                                        ; Save changes to page setup: No
    "_Y"                                        ; Proceed with plot: Yes
  )

  (setvar "FILEDIA" old_fd)
  (setvar "CMDDIA" old_cd)
  (setvar "BACKGROUNDPLOT" old_bg)
  (setvar "CMDECHO" old_ce)

  (princ (strcat "\n[SUCCESS] Saved AutoCAD Vector PDF -> " out_pdf "\n"))
  (princ)
)

;; Command 1: Crisp Black & White GFC PDF (monochrome.ctb)
(defun c:PDFNOW ()
  (dl:silent-plot-pdf "monochrome.ctb" "_BW")
)

;; Command 2: Full Colored Layer PDF (acad.ctb)
(defun c:PDFCOLOR ()
  (dl:silent-plot-pdf "acad.ctb" "_COLOR")
)

(princ "\n[AutoPlot Ready] Type PDFNOW (Black & White PDF) or PDFCOLOR (Colored PDF) — zero clicks needed.\n")
(princ)
