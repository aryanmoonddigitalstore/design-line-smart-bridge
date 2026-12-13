/* Design Line Smart Bridge Suite — Executive Start-Screen Module Launcher (v6.85.0 — K-237).
 * Separates National & Highway Road Bridges, Foot Over Bridges (FOB) & Skywalks, and future
 * extensible bridge modules cleanly on startup without modifying the protected base HTML.
 */
(function () {
  "use strict";

  const BRIDGE_MODULES = [
    {
      id: "road",
      status: "active",
      icon: "🛣️",
      badge: "12 BRIDGE TYPES · IRC & MIDAS",
      title: "National & Highway Road Bridges",
      subtitle:
        "Complete highway bridge design suite: PSC I-Girder, RCC T-Beam, Composite Steel Plate & Box Girder, PSC Box, Solid Slab, Box Culvert, Steel Truss, Tied Arch, Cable-Stayed, Extradosed & Suspension.",
      highlights: [
        "IRC:6 / IRC:112 / IRC:24 / IRC:78 / IRC:SP:114",
        "MIDAS Civil NX Live 3D FEA + Dual Steel Check",
        "3D BIM Model, Rebar Studio & 55 Templates",
        "Standard 2D GAD, 3D→2D GAD & GFC CAD + BOQ",
      ],
      cta: "Open National Road Bridges →",
      btnId: "dl-launch-road",
      accent: "#0284c7",
      bgTint: "linear-gradient(145deg,#ffffff 0%,#f0f9ff 100%)",
      borderTint: "#bae6fd",
    },
    {
      id: "fob",
      status: "active",
      icon: "🚶",
      badge: "STANDALONE SUITE · IRC:103 & MIDAS",
      title: "Foot Over Bridges (FOB) & Skywalks",
      subtitle:
        "Dedicated pedestrian crossing & urban skywalk design suite: Tubular Warren/Pratt/Howe Truss, Plate & Box Girder, Bowstring Arch, Cable-Stayed, Composite & PSC FOBs with Stairs, 1:12–1:20 Ramps, Escalators & Glass Lifts.",
      highlights: [
        "IRC:103-2022 · IRC:6 Cl.206/222 · IS:800 · IS:875 · IS:1893",
        "MIDAS Civil NX Live 3D FEA + Eigenvalue Modal Vibration (fv ≥ 5 Hz, fh ≥ 2.5 Hz)",
        "Interactive 3D WebGL FOB Viewer + Pure 3D DXF Export",
        "GFC + Shop Fabrication CAD (BP/CP/Splice), RCDC/Pile Foundations, 10-Sheet BOQ & DBR",
      ],
      cta: "Open Foot Over Bridges (FOB) →",
      btnId: "dl-launch-fob",
      accent: "#0f766e",
      bgTint: "linear-gradient(145deg,#ffffff 0%,#f0fdfa 100%)",
      borderTint: "#99f6e4",
    },
  ];

  const FUTURE_MODULES = [
    {
      id: "rob",
      icon: "🚂",
      title: "Railway Over Bridges (ROB) & IRS Girders",
      codes: "IRS Steel Bridge Code · RDSO 25kV OHE · Bowstring & Composite ROB",
    },
    {
      id: "canal",
      icon: "🌊",
      title: "Canal Bridges, VRBs & Aqueducts",
      codes: "IRC + IS:456 · Hydraulic Freeboard · Canal Bank Abutments",
    },
    {
      id: "viaduct",
      icon: "🚇",
      title: "Urban Flyovers & Metro Viaducts",
      codes: "Segmental Box / U-Girder · Cantilever & Portal Piers",
    },
  ];

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function injectLauncherCss() {
    if (document.getElementById("dl-suite-launcher-css")) return;
    const st = document.createElement("style");
    st.id = "dl-suite-launcher-css";
    st.textContent = `
      #dl-suite-launcher{
        position:fixed;inset:0;z-index:99985;
        background:radial-gradient(circle at 12% 10%,#e0f2fe 0%,#f8fafc 46%,#ecfeff 100%);
        overflow-y:auto;display:none;flex-direction:column;
        font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:#0f172a;
      }
      #dl-suite-launcher.is-open{display:flex}
      .dl-sl-wrap{max-width:1180px;width:100%;margin:auto;padding:28px 24px 36px;box-sizing:border-box}
      .dl-sl-hero{
        display:flex;align-items:center;justify-content:space-between;gap:16px;flex-wrap:wrap;
        background:linear-gradient(135deg,#0f2b46 0%,#134e4a 100%);color:#fff;
        padding:22px 28px;border-radius:16px;box-shadow:0 12px 32px rgba(15,43,70,.18);margin-bottom:24px;
      }
      .dl-sl-hero h1{margin:0;font-size:24px;font-weight:800;letter-spacing:-.2px}
      .dl-sl-hero p{margin:5px 0 0;color:#cbd5e1;font-size:13px}
      .dl-sl-pill{background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.25);color:#99f6e4;padding:6px 12px;border-radius:999px;font-size:11.5px;font-weight:700}
      .dl-sl-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px;margin-bottom:22px}
      .dl-sl-card{
        border-radius:16px;padding:22px 24px;border:1.5px solid #cbd5e1;
        box-shadow:0 8px 24px rgba(15,23,42,.07);display:flex;flex-direction:column;gap:12px;
        transition:transform .16s ease,box-shadow .16s ease;cursor:pointer;
      }
      .dl-sl-card:hover{transform:translateY(-3px);box-shadow:0 16px 36px rgba(15,23,42,.13)}
      .dl-sl-card-top{display:flex;align-items:center;justify-content:space-between;gap:10px}
      .dl-sl-ico{font-size:32px;line-height:1}
      .dl-sl-badge{font-size:10.5px;font-weight:800;letter-spacing:.45px;padding:4px 10px;border-radius:999px;background:#0f2b46;color:#fff}
      .dl-sl-card h2{margin:0;font-size:20px;font-weight:800;color:#0f2b46}
      .dl-sl-sub{margin:0;font-size:13px;line-height:1.5;color:#334155}
      .dl-sl-list{margin:4px 0 8px;padding:0;list-style:none;display:flex;flex-direction:column;gap:6px}
      .dl-sl-list li{font-size:12.2px;color:#1e293b;display:flex;align-items:flex-start;gap:7px;line-height:1.35}
      .dl-sl-list li::before{content:"✓";color:#0f766e;font-weight:900;flex:0 0 auto}
      .dl-sl-cta{
        margin-top:auto;width:100%;padding:12px 16px;border:none;border-radius:10px;
        color:#fff;font-size:14px;font-weight:800;cursor:pointer;letter-spacing:.2px;
        box-shadow:0 4px 12px rgba(15,23,42,.16);transition:filter .15s ease;
      }
      .dl-sl-cta:hover{filter:brightness(1.08)}
      .dl-sl-future{
        background:#fff;border:1px solid #cbd5e1;border-radius:14px;padding:14px 18px;
      }
      .dl-sl-future-hd{display:flex;align-items:center;justify-content:space-between;margin-bottom:10px}
      .dl-sl-future-hd h3{margin:0;font-size:12.5px;text-transform:uppercase;letter-spacing:.6px;color:#475569}
      .dl-sl-fgrid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
      .dl-sl-fcard{background:#f8fafc;border:1px dashed #cbd5e1;border-radius:10px;padding:10px 12px;opacity:.88}
      .dl-sl-fcard b{display:block;font-size:12.5px;color:#0f2b46;margin-bottom:3px}
      .dl-sl-fcard span{font-size:11px;color:#64748b;line-height:1.35;display:block}
      .dl-sl-ftag{display:inline-block;margin-top:6px;font-size:9.5px;font-weight:800;color:#0369a1;background:#e0f2fe;padding:2px 7px;border-radius:999px}
      #dl-btn-suite-home{
        background:#0f2b46;color:#fff;border:1px solid #1e3a5f;border-radius:7px;
        padding:5px 10px;font-size:11.5px;font-weight:700;cursor:pointer;margin-right:6px;
      }
      #dl-btn-suite-home:hover{background:#1e3a5f}
      @media (max-width:860px){.dl-sl-grid,.dl-sl-fgrid{grid-template-columns:1fr}}
    `;
    document.head.appendChild(st);
  }

  function ensureLauncherEl() {
    injectLauncherCss();
    let el = document.getElementById("dl-suite-launcher");
    if (el) return el;
    el = document.createElement("div");
    el.id = "dl-suite-launcher";
    el.innerHTML = `
      <div class="dl-sl-wrap">
        <div class="dl-sl-hero">
          <div>
            <h1>🌉 Design Line Smart Bridge Engineering Suite</h1>
            <p>Aaklan Infra Consultancy · Multi-Discipline Bridge Analysis, MIDAS Civil NX FEA, 3D BIM &amp; AutoCAD GFC Platform</p>
          </div>
          <div class="dl-sl-pill">Select Bridge Section to Begin</div>
        </div>
        <div class="dl-sl-grid">
          ${BRIDGE_MODULES.map(
            (m) => `
            <div class="dl-sl-card" data-launch-mod="${esc(m.id)}" style="background:${m.bgTint};border-color:${m.borderTint}">
              <div class="dl-sl-card-top">
                <span class="dl-sl-ico">${m.icon}</span>
                <span class="dl-sl-badge" style="background:${m.accent}">${esc(m.badge)}</span>
              </div>
              <h2>${esc(m.title)}</h2>
              <p class="dl-sl-sub">${esc(m.subtitle)}</p>
              <ul class="dl-sl-list">
                ${m.highlights.map((h) => `<li>${esc(h)}</li>`).join("")}
              </ul>
              <button type="button" class="dl-sl-cta" id="${esc(m.btnId)}" style="background:${m.accent}">${esc(m.cta)}</button>
            </div>`
          ).join("")}
        </div>
        <div class="dl-sl-future">
          <div class="dl-sl-future-hd">
            <h3>Extensible Bridge Modules Registry — Upcoming Sections</h3>
            <span style="font-size:11px;color:#64748b;font-weight:600">Modular plug-in architecture · Zero cross-module interference</span>
          </div>
          <div class="dl-sl-fgrid">
            ${FUTURE_MODULES.map(
              (fm) => `
              <div class="dl-sl-fcard">
                <b>${fm.icon} ${esc(fm.title)}</b>
                <span>${esc(fm.codes)}</span>
                <span class="dl-sl-ftag">ROADMAP MODULE</span>
              </div>`
            ).join("")}
          </div>
        </div>
      </div>
    `;
    document.body.appendChild(el);

    el.querySelectorAll("[data-launch-mod]").forEach((card) => {
      card.addEventListener("click", () => {
        const mod = card.getAttribute("data-launch-mod");
        if (mod === "road") openRoadBridges();
        else if (mod === "fob") openFOB();
      });
    });
    const bRoad = el.querySelector("#dl-launch-road");
    if (bRoad) bRoad.onclick = (e) => { e.stopPropagation(); openRoadBridges(); };
    const bFob = el.querySelector("#dl-launch-fob");
    if (bFob) bFob.onclick = (e) => { e.stopPropagation(); openFOB(); };
    return el;
  }

  function openLauncher() {
    const el = ensureLauncherEl();
    if (window.DL_FOB_STUDIO && typeof window.DL_FOB_STUDIO.close === "function") {
      window.DL_FOB_STUDIO.close();
    }
    el.classList.add("is-open");
    try { history.replaceState(null, "", "#launcher"); } catch (_) {}
  }

  function openRoadBridges() {
    const el = document.getElementById("dl-suite-launcher");
    if (el) el.classList.remove("is-open");
    if (window.DL_FOB_STUDIO && typeof window.DL_FOB_STUDIO.close === "function") {
      window.DL_FOB_STUDIO.close();
    }
    try { history.replaceState(null, "", "#road"); } catch (_) {}
    // Ensure stage-1 canvas & 2D sketch refresh cleanly on entry
    setTimeout(() => {
      try { if (typeof window.calc === "function") window.calc(); } catch (_) {}
    }, 60);
  }

  function openFOB() {
    const el = document.getElementById("dl-suite-launcher");
    if (el) el.classList.remove("is-open");
    try { history.replaceState(null, "", "#fob"); } catch (_) {}
    if (window.DL_FOB_STUDIO && typeof window.DL_FOB_STUDIO.open === "function") {
      window.DL_FOB_STUDIO.open();
    } else {
      setTimeout(() => {
        if (window.DL_FOB_STUDIO && typeof window.DL_FOB_STUDIO.open === "function") {
          window.DL_FOB_STUDIO.open();
        }
      }, 250);
    }
  }

  function injectTopBarSwitcher() {
    if (document.getElementById("dl-btn-suite-home")) return;
    const host =
      document.querySelector(".hdr .act") ||
      document.querySelector("#dl-btn-fob-studio")?.parentElement ||
      document.querySelector("header") ||
      document.querySelector(".topbar");
    if (!host) return;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.id = "dl-btn-suite-home";
    btn.title = "Switch between National Road Bridges, Foot Over Bridges (FOB), and upcoming modules";
    btn.textContent = "🏠 All Modules";
    btn.onclick = () => openLauncher();
    const fobBtn = document.getElementById("dl-btn-fob-studio");
    if (fobBtn && fobBtn.parentElement === host) {
      host.insertBefore(btn, fobBtn);
    } else {
      host.prepend(btn);
    }
  }

  function boot() {
    ensureLauncherEl();
    // Inject switcher pill once Road Bridge header is initialized
    injectTopBarSwitcher();
    setTimeout(injectTopBarSwitcher, 600);
    setTimeout(injectTopBarSwitcher, 1800);

    const hash = String(window.location.hash || "").toLowerCase();
    const qs = new URLSearchParams(window.location.search || "");
    const modQ = String(qs.get("module") || "").toLowerCase();

    if (hash === "#fob" || modQ === "fob") {
      openFOB();
    } else if (hash === "#road" || modQ === "road") {
      openRoadBridges();
    } else {
      openLauncher();
    }
  }

  window.DL_BRIDGE_MODULES = BRIDGE_MODULES;
  window.DL_SUITE_LAUNCHER = {
    openLauncher,
    openRoadBridges,
    openFOB,
    modules: BRIDGE_MODULES,
    futureModules: FUTURE_MODULES,
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
