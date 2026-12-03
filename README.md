# Design Line Smart Bridge (`v6.31.0`)

Professional Indian IRC / MoRTH Bridge Preliminary Design, 3D BIM & Rebar Template Studio, MIDAS Civil NX Automation, 2D AutoCAD R2018 Drawing Composer, Jammu/Multi-State SOR Detailed Bridge Cost Estimate Studio, and Specialist AI Suite.

---

## Key Modules & Directory Structure

- `app/` — FastAPI backend server (`server.py`), IRC engineering report generator (`design_report_generator.py`, `design_report_deep_calc.py`), Jammu/Multi-State KB SOR engine (`sor_rate_engine.py`), 7-sheet live-formula estimate engine (`bridge_estimate_engine.py`), consistent Report & Estimate AI (`report_ai_architect.py`), Main Bridge AI Copilot (`ai_copilot.py`), Rebar Studio & AI Architect (`rebar_studio_engine.py`, `rebar_spray_engine.py`, `rebar_ai_architect.py`), Custom Drawing Sheet Composer (`custom_sheet_composer.py`, `custom_sheet_store.py`), 2D/3D DXF engines, and SQLite FTS5 Knowledge Base (`kb_index.py`).
- `backend/` — MIDAS Civil NX Open API connector and closed-loop FEA verification runner.
- `gfc_engine/` — Formal CAD drafting primitives (`formal_cad.py`).
- `frontend/` — Interactive Stage-1 bridge design workspace, Three.js 3D BIM & X-Ray rebar viewer, full-screen 2D+3D CAD Rebar Template Maker, full-page Custom Sheet Studio, Jammu SOR Estimate & Report AI Studio, Knowledge Base UI, and AI Copilot panel.
- `assets/` — Self-contained Stage-1 base engine HTML and desktop app icon.
- `knowledge_base/seed_corpus/` — Seeded IRC/MoRTH reference documents and Jammu SOR / Haryana HSR rate schedules (auto-indexed into SQLite on first launch).
- `tests/` — Comprehensive automated regression test suite (`pytest`).
- `installer/` — Portable Windows setup wizard builder.
- `Dockerfile` & `docker-compose.yml` — Production multi-worker cloud container setup.

---

## Quick Start — Local Windows / Linux PC

```bash
# 1. Install Python 3.12+ dependencies
pip install -r requirements.txt

# 2. (Optional) Configure AI keys via `.env` (copy from `.env.example`) or inside App Settings UI

# 3. Start local server
python -m uvicorn app.server:app --host 127.0.0.1 --port 8769 --proxy-headers
```

Open **http://127.0.0.1:8769** in Chrome or Edge.

---

## Production Cloud Deployment (Docker Compose)

1. Copy `.env.example` to `.env` on the Linux VPS and fill in your API keys, `DL_SESSION_SECRET`, and `DL_ADMIN_EMAIL`.
2. Start the production container:
   ```bash
   docker compose build bridge-app
   docker compose up -d
   ```
3. Verify health:
   ```bash
   curl http://127.0.0.1:8769/api/health
   ```

---

## Automatic Live Deployment (`main` → Live Site)

Every push or merge to the `main` branch automatically updates the live production site (**https://bridge.aakalaninfra.com**):

1. **Auto-Detection (~20s):** The production VPS polls `origin/main` via a read-only GitHub Deploy Key (`dl-git-autodeploy.timer`).
2. **Safety Gate:** Runs Python compilation check (`python3 -m compileall -q app backend gfc_engine`) before replacing production files — broken syntax never crashes the live site.
3. **Zero-Data-Loss Docker Rebuild:** Updates clean source folders (`app/`, `backend/`, `gfc_engine/`, `frontend/`, `assets/`, `knowledge_base/seed_corpus/`, `Dockerfile`, `requirements.txt`) while preserving production `.env`, tunnel token, and `/data` databases untouched, rebuilds `bridge-app`, and verifies `GET /api/health` returns `200 OK`.

> **Tip:** To deploy safely without disrupting live users during heavy development, work on a feature branch (e.g., `git checkout -b feature/my-change`) and merge into `main` when ready to go live!

---

## Collaborator Workflow (Clone, Edit & Auto-Update Live Site)

```bash
# 1. Clone the private repository
git clone https://github.com/aryanmoonddigitalstore/design-line-smart-bridge.git
cd design-line-smart-bridge

# 2. Pull latest changes before editing
git pull origin main

# 3. Make your updates, test locally, then commit & push to main
git add .
git commit -m "Describe your improvement"
git push origin main
```

Within **20–90 seconds** of pushing to `main`, the production server automatically pulls the new commit, validates Python syntax, rebuilds Docker, verifies `/api/health`, and updates **https://bridge.aakalaninfra.com** live.

---

## Running Automated Tests

```bash
python -m pytest tests/test_smart_bridge_v4.py -k "test_v6_31 or test_v6_30 or test_v6_0" -s
```
