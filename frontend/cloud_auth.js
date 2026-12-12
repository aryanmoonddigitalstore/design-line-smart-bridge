/* Cloud Multi-User Login Gate, Per-User MIDAS Vault & Admin Subscription Portal (v6.5 — K-72).
 * Completely transparent / inert on Local PC (`cloud_mode === false`).
 * On Cloud VPS (`cloud_mode === true`), enforces subscription login, lets every subscriber store
 * ONLY their own personal MIDAS Civil NX MAPI-Key, hides server AI keys, and gives the Admin
 * a full Subscription Manager (Create / Extend / Suspend / AI Monthly Limits).
 */
(function () {
  "use strict";

  const state = {
    cloudMode: false,
    authenticated: true,
    user: null,
  };

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, c => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[c]));
  }

  async function api(url, opts) {
    const r = await fetch(url, opts);
    const txt = await r.text();
    let j = {};
    try { j = JSON.parse(txt); } catch (_) {}
    if (!r.ok) {
      throw new Error(j.detail || `HTTP ${r.status}`);
    }
    return j;
  }

  function injectStyles() {
    if (document.getElementById("dl-cloud-css")) return;
    const st = document.createElement("style");
    st.id = "dl-cloud-css";
    st.textContent = `
      #dl-cloud-login-overlay{position:fixed;inset:0;z-index:100000;background:linear-gradient(135deg,#0f2b46 0%,#0f5156 55%,#0f2b46 100%);display:flex;align-items:center;justify-content:center;padding:20px;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
      .dl-cl-card{width:100%;max-width:430px;background:#ffffff;border-radius:16px;box-shadow:0 24px 64px rgba(0,0,0,0.35);overflow:hidden;border:1px solid rgba(255,255,255,0.2)}
      .dl-cl-head{background:#0f2b46;color:#fff;padding:22px 24px 18px;text-align:center}
      .dl-cl-head h2{margin:0;font-size:19px;font-weight:800;letter-spacing:.2px}
      .dl-cl-head p{margin:6px 0 0;font-size:12px;color:#99f6e4}
      .dl-cl-body{padding:22px 24px 20px}
      .dl-cl-field{margin-bottom:13px}
      .dl-cl-field label{display:block;font-size:12px;font-weight:700;color:#334155;margin-bottom:5px}
      .dl-cl-field input,.dl-cl-field select{width:100%;box-sizing:border-box;padding:10px 12px;border:1px solid #cbd5e1;border-radius:8px;font-size:13.5px;color:#0f172a;background:#f8fafc}
      .dl-cl-field input:focus{outline:none;border-color:#0f766e;background:#fff;box-shadow:0 0 0 3px rgba(15,118,110,0.14)}
      .dl-cl-btn{width:100%;padding:11px 14px;border:none;border-radius:9px;background:#0f766e;color:#fff;font-size:14px;font-weight:700;cursor:pointer;transition:.15s}
      .dl-cl-btn:hover{background:#0d635c}
      .dl-cl-btn:disabled{opacity:.65;cursor:not-allowed}
      .dl-cl-err{margin:0 0 12px;padding:9px 11px;border-radius:8px;background:#fee2e2;color:#991b1b;font-size:12.5px;font-weight:600;display:none}
      .dl-cl-foot{padding:11px 20px 16px;text-align:center;font-size:11.5px;color:#64748b;border-top:1px solid #e2e8f0;background:#f8fafc}
      #dl-cloud-bar{display:inline-flex;align-items:center;gap:6px;flex-wrap:wrap;margin-left:8px;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
      .dl-cb-pill{display:inline-flex;align-items:center;gap:5px;padding:4px 9px;border-radius:999px;font-size:11.5px;font-weight:700;border:1px solid #cbd5e1;background:#f8fafc;color:#0f2b46}
      .dl-cb-btn{padding:4px 10px;border-radius:7px;font-size:11.5px;font-weight:700;cursor:pointer;border:1px solid #0f766e;background:#f0fdfa;color:#0f766e}
      .dl-cb-btn:hover{background:#ccfbf1}
      .dl-cb-btn.adm{border-color:#1e3a8a;background:#eff6ff;color:#1e3a8a}
      .dl-cb-btn.out{border-color:#cbd5e1;background:#fff;color:#475569}
      .dl-cm-backdrop{position:fixed;inset:0;z-index:99990;background:rgba(15,23,42,0.58);display:flex;align-items:center;justify-content:center;padding:16px;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
      .dl-cm-box{width:100%;max-width:560px;max-height:90vh;overflow:auto;background:#fff;border-radius:14px;box-shadow:0 24px 60px rgba(0,0,0,0.32);border:1px solid #cbd5e1}
      .dl-cm-box.wide{max-width:900px}
      .dl-cm-hd{display:flex;justify-content:space-between;align-items:center;padding:14px 18px;background:#0f2b46;color:#fff}
      .dl-cm-hd h3{margin:0;font-size:15px}
      .dl-cm-close{background:none;border:none;color:#cbd5e1;font-size:20px;cursor:pointer;line-height:1}
      .dl-cm-bd{padding:16px 18px}
      .dl-adm-tbl{width:100%;border-collapse:collapse;font-size:12px;margin-top:10px}
      .dl-adm-tbl th,.dl-adm-tbl td{border:1px solid #e2e8f0;padding:6px 8px;text-align:left}
      .dl-adm-tbl th{background:#0f2b46;color:#fff;font-size:11.5px}
      .dl-adm-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:8px;margin-bottom:10px}
      .dl-adm-tag{display:inline-block;padding:2px 7px;border-radius:999px;font-size:10.5px;font-weight:700}
      .dl-adm-tag.ok{background:#dcfce7;color:#166534}
      .dl-adm-tag.warn{background:#fef3c7;color:#92400e}
      .dl-adm-tag.bad{background:#fee2e2;color:#991b1b}
    `;
    document.head.appendChild(st);
  }

  function showLoginOverlay(msg) {
    injectStyles();
    let el = document.getElementById("dl-cloud-login-overlay");
    if (!el) {
      el = document.createElement("div");
      el.id = "dl-cloud-login-overlay";
      document.body.appendChild(el);
    }
    el.innerHTML = `
      <div class="dl-cl-card">
        <div class="dl-cl-head">
          <h2>🌉 Design Line Smart Bridge Cloud</h2>
          <p>Design Line Consultancy Services Pvt Ltd · IRC / MIDAS Civil NX / AutoCAD Studio</p>
        </div>
        <form class="dl-cl-body" id="dl-cl-form">
          <div class="dl-cl-err" id="dl-cl-err">${msg ? esc(msg) : ""}</div>
          <div class="dl-cl-field">
            <label for="dl-cl-email">Subscriber Email</label>
            <input type="email" id="dl-cl-email" required autocomplete="username" placeholder="engineer@company.com">
          </div>
          <div class="dl-cl-field">
            <label for="dl-cl-pass">Password</label>
            <input type="password" id="dl-cl-pass" required autocomplete="current-password" placeholder="Enter your password">
          </div>
          <button type="submit" class="dl-cl-btn" id="dl-cl-submit">Sign In to Bridge Studio</button>
        </form>
        <div class="dl-cl-foot">
          Use your own MIDAS Civil NX license via personal MAPI-Key after login.<br>
          Need a subscription? Contact <b>contact@aakalaninfra.com</b>
        </div>
      </div>
    `;
    if (msg) {
      const er = document.getElementById("dl-cl-err");
      if (er) er.style.display = "block";
    }
    const form = document.getElementById("dl-cl-form");
    form.onsubmit = async (ev) => {
      ev.preventDefault();
      const btn = document.getElementById("dl-cl-submit");
      const er = document.getElementById("dl-cl-err");
      er.style.display = "none";
      btn.disabled = true;
      btn.textContent = "Signing in...";
      try {
        const res = await api("/api/auth/login", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            email: document.getElementById("dl-cl-email").value.trim(),
            password: document.getElementById("dl-cl-pass").value,
          }),
        });
        state.authenticated = true;
        state.user = res.user;
        el.remove();
        window.location.reload();
      } catch (e) {
        er.textContent = e.message;
        er.style.display = "block";
        btn.disabled = false;
        btn.textContent = "Sign In to Bridge Studio";
      }
    };
  }

  function openMyMidasModal() {
    injectStyles();
    const u = state.user || {};
    const wrap = document.createElement("div");
    wrap.className = "dl-cm-backdrop";
    wrap.innerHTML = `
      <div class="dl-cm-box">
        <div class="dl-cm-hd">
          <h3>🔌 Connect Your Personal MIDAS Civil NX</h3>
          <button type="button" class="dl-cm-close" id="dl-mm-x">&times;</button>
        </div>
        <div class="dl-cm-bd">
          <p style="margin:0 0 10px;font-size:12.5px;color:#334155;line-height:1.45">
            Run <b>MIDAS Civil NX</b> on your own Windows PC → open a New Project → click
            <code>Apps → API → API Settings → Connect</code> → copy your <b>MAPI-Key</b> and paste it below.
            Your key is encrypted and private to your account only.
          </p>
          <div class="dl-cl-field">
            <label for="dl-mm-url">MIDAS Civil NX Base URL</label>
            <input type="text" id="dl-mm-url" name="midas_api_url_noautofill" autocomplete="off" data-lpignore="true" value="${esc(u.midas_base_url || "https://moa-engineers.midasit.com/civil")}">
          </div>
          <div class="dl-cl-field">
            <label for="dl-mm-key">Your Personal MAPI-Key ${u.midas_key_configured ? `<span style="color:#166534">(Saved: ${esc(u.midas_key_masked)})</span>` : "(Not set yet)"}</label>
            <input type="password" id="dl-mm-key" name="midas_mapi_key_noautofill" autocomplete="new-password" data-lpignore="true" placeholder="Paste your MAPI-Key (leave blank to keep existing)">
          </div>
          <div id="dl-mm-msg" style="font-size:12px;margin:8px 0;min-height:18px;font-weight:600"></div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:8px">
            <button type="button" class="dl-cl-btn" id="dl-mm-save" style="width:auto;padding:8px 16px">💾 Save My MAPI-Key</button>
            <button type="button" class="dl-cb-btn" id="dl-mm-test" style="padding:8px 14px">⚡ Test Live MIDAS Connection</button>
            ${u.midas_key_configured ? `<button type="button" class="dl-cb-btn out" id="dl-mm-clr" style="padding:8px 12px;margin-left:auto">Clear Key</button>` : ""}
          </div>
        </div>
      </div>
    `;
    document.body.appendChild(wrap);
    const close = () => wrap.remove();
    wrap.querySelector("#dl-mm-x").onclick = close;
    wrap.onclick = (e) => { if (e.target === wrap) close(); };

    const msgEl = wrap.querySelector("#dl-mm-msg");
    wrap.querySelector("#dl-mm-save").onclick = async () => {
      msgEl.style.color = "#334155";
      msgEl.textContent = "Saving encrypted MAPI-Key...";
      try {
        const res = await api("/api/user/midas", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            midas_base_url: wrap.querySelector("#dl-mm-url").value.trim(),
            midas_mapi_key: wrap.querySelector("#dl-mm-key").value.trim(),
          }),
        });
        state.user = res.user;
        renderCloudBar();
        if (window.DL_BRIDGE && window.DL_BRIDGE.refreshStatus) window.DL_BRIDGE.refreshStatus();
        msgEl.style.color = "#166534";
        msgEl.textContent = "✓ Saved securely! Now click 'Test Live MIDAS Connection'.";
      } catch (e) {
        msgEl.style.color = "#991b1b";
        msgEl.textContent = "Error: " + e.message;
      }
    };
    wrap.querySelector("#dl-mm-test").onclick = async () => {
      msgEl.style.color = "#334155";
      msgEl.textContent = "Testing connection to MIDAS Civil NX...";
      try {
        const res = await api("/api/user/midas/test", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            midas_base_url: wrap.querySelector("#dl-mm-url").value.trim(),
            midas_mapi_key: wrap.querySelector("#dl-mm-key").value.trim(),
          }),
        });
        if (res.ok) {
          msgEl.style.color = "#166534";
          msgEl.textContent = "✓ " + res.detail;
        } else if (res.key_verified) {
          msgEl.style.color = "#b45309";
          msgEl.textContent = "ℹ " + res.detail;
        } else {
          msgEl.style.color = "#991b1b";
          msgEl.textContent = "⚠ " + res.detail;
        }
        if (window.DL_BRIDGE && window.DL_BRIDGE.refreshStatus) window.DL_BRIDGE.refreshStatus();
      } catch (e) {
        msgEl.style.color = "#991b1b";
        msgEl.textContent = "Error: " + e.message;
      }
    };
    const clrBtn = wrap.querySelector("#dl-mm-clr");
    if (clrBtn) {
      clrBtn.onclick = async () => {
        const res = await api("/api/user/midas", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ clear_midas_key: true }),
        });
        state.user = res.user;
        renderCloudBar();
        if (window.DL_BRIDGE && window.DL_BRIDGE.refreshStatus) window.DL_BRIDGE.refreshStatus();
        close();
      };
    }
  }

  async function openAdminModal() {
    injectStyles();
    const wrap = document.createElement("div");
    wrap.className = "dl-cm-backdrop";
    wrap.innerHTML = `
      <div class="dl-cm-box wide">
        <div class="dl-cm-hd">
          <h3>👑 Subscription &amp; Subscriber Admin Panel</h3>
          <button type="button" class="dl-cm-close" id="dl-adm-x">&times;</button>
        </div>
        <div class="dl-cm-bd">
          <div style="background:#f8fafc;border:1px solid #cbd5e1;border-radius:10px;padding:12px;margin-bottom:12px">
            <b style="font-size:13px;color:#0f2b46;display:block;margin-bottom:8px">+ Add New Subscriber</b>
            <div class="dl-adm-grid">
              <div class="dl-cl-field" style="margin:0"><label>Email *</label><input type="email" id="dl-nu-email" placeholder="client@firm.com"></div>
              <div class="dl-cl-field" style="margin:0"><label>Full Name</label><input type="text" id="dl-nu-name" placeholder="Er. Name"></div>
              <div class="dl-cl-field" style="margin:0"><label>Company</label><input type="text" id="dl-nu-comp" placeholder="Consultancy"></div>
              <div class="dl-cl-field" style="margin:0"><label>Password (optional for Google)</label><input type="text" id="dl-nu-pass" placeholder="Leave blank for Google Sign-In"></div>
              <div class="dl-cl-field" style="margin:0"><label>Valid Until</label><input type="date" id="dl-nu-exp"></div>
              <div class="dl-cl-field" style="margin:0"><label>AI Limit / Month</label><input type="number" id="dl-nu-lim" value="250" min="0"></div>
            </div>
            <div style="display:flex;align-items:center;gap:10px">
              <button type="button" class="dl-cl-btn" id="dl-nu-add" style="width:auto;padding:7px 16px;font-size:12.5px">Create Subscriber</button>
              <span id="dl-adm-msg" style="font-size:12px;font-weight:600"></span>
            </div>
          </div>
          <div id="dl-adm-list">Loading subscribers...</div>
        </div>
      </div>
    `;
    document.body.appendChild(wrap);
    const close = () => wrap.remove();
    wrap.querySelector("#dl-adm-x").onclick = close;
    wrap.onclick = (e) => { if (e.target === wrap) close(); };

    // Default expiry +1 year
    const d1y = new Date(Date.now() + 365 * 86400000).toISOString().slice(0, 10);
    wrap.querySelector("#dl-nu-exp").value = d1y;
    const msgEl = wrap.querySelector("#dl-adm-msg");

    async function loadUsers() {
      const listEl = wrap.querySelector("#dl-adm-list");
      try {
        const res = await api("/api/admin/users");
        const users = res.users || [];
        listEl.innerHTML = `
          <table class="dl-adm-tbl">
            <tr><th>ID</th><th>User / Company</th><th>Role</th><th>Status</th><th>Expires</th><th>AI Usage</th><th>MIDAS</th><th>Actions</th></tr>
            ${users.map(u => `<tr>
              <td>#${u.id}</td>
              <td><b>${esc(u.full_name || u.email)}</b><br><span style="color:#64748b">${esc(u.email)}${u.company_name ? " · " + esc(u.company_name) : ""}</span></td>
              <td>${esc(u.role.toUpperCase())}</td>
              <td><span class="dl-adm-tag ${u.status === "active" && !u.is_expired ? "ok" : (u.status === "pending" ? "warn" : "bad")}">${u.is_expired ? "EXPIRED" : esc(u.status.toUpperCase())}</span></td>
              <td>${esc(u.expires_at)}</td>
              <td>${u.role === "admin" || u.ai_monthly_limit === 0 ? `${u.ai_used_month} / ∞` : `${u.ai_used_month} / ${u.ai_monthly_limit}`}</td>
              <td>${u.midas_key_configured ? "✓ Key Set" : "—"}</td>
              <td>
                ${u.role !== "admin" ? `
                  ${u.status === "pending" ? `<button type="button" class="dl-cb-btn" data-act="approve" data-uid="${u.id}">✓ Approve (1yr)</button>` : `<button type="button" class="dl-cb-btn out" data-act="toggle" data-uid="${u.id}" data-st="${u.status}">${u.status === "active" ? "Suspend" : "Activate"}</button>`}
                  <button type="button" class="dl-cb-btn" data-act="ext" data-uid="${u.id}">+30d</button>
                  <button type="button" class="dl-cb-btn out" data-act="del" data-uid="${u.id}" style="color:#991b1b">Del</button>
                ` : "<span style='color:#64748b'>Owner</span>"}
              </td>
            </tr>`).join("")}
          </table>
        `;
        listEl.querySelectorAll("button[data-act]").forEach(btn => {
          btn.onclick = async () => {
            const uid = Number(btn.dataset.uid);
            const act = btn.dataset.act;
            try {
              if (act === "approve") {
                const next1y = new Date(Date.now() + 365 * 86400000).toISOString().slice(0, 10);
                await api(`/api/admin/users/${uid}`, {
                  method: "PUT",
                  headers: { "Content-Type": "application/json" },
                  body: JSON.stringify({ status: "active", expires_at: next1y }),
                });
              } else if (act === "toggle") {
                await api(`/api/admin/users/${uid}`, {
                  method: "PUT",
                  headers: { "Content-Type": "application/json" },
                  body: JSON.stringify({ status: btn.dataset.st === "active" ? "suspended" : "active" }),
                });
              } else if (act === "ext") {
                const next30 = new Date(Date.now() + 30 * 86400000).toISOString().slice(0, 10);
                await api(`/api/admin/users/${uid}`, {
                  method: "PUT",
                  headers: { "Content-Type": "application/json" },
                  body: JSON.stringify({ expires_at: next30, status: "active" }),
                });
              } else if (act === "del") {
                if (!confirm("Delete this subscriber account?")) return;
                await api(`/api/admin/users/${uid}`, { method: "DELETE" });
              }
              loadUsers();
            } catch (e) {
              msgEl.style.color = "#991b1b";
              msgEl.textContent = e.message;
            }
          };
        });
      } catch (e) {
        listEl.textContent = "Failed to load users: " + e.message;
      }
    }

    wrap.querySelector("#dl-nu-add").onclick = async () => {
      msgEl.style.color = "#334155";
      msgEl.textContent = "Creating...";
      try {
        await api("/api/admin/users", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            email: wrap.querySelector("#dl-nu-email").value.trim(),
            full_name: wrap.querySelector("#dl-nu-name").value.trim(),
            company_name: wrap.querySelector("#dl-nu-comp").value.trim(),
            password: wrap.querySelector("#dl-nu-pass").value,
            expires_at: wrap.querySelector("#dl-nu-exp").value,
            ai_monthly_limit: Number(wrap.querySelector("#dl-nu-lim").value || 250),
          }),
        });
        wrap.querySelector("#dl-nu-email").value = "";
        wrap.querySelector("#dl-nu-name").value = "";
        wrap.querySelector("#dl-nu-pass").value = "";
        msgEl.style.color = "#166534";
        msgEl.textContent = "✓ Subscriber created!";
        loadUsers();
      } catch (e) {
        msgEl.style.color = "#991b1b";
        msgEl.textContent = e.message;
      }
    };
    loadUsers();
  }

  function renderCloudBar() {
    if (!state.cloudMode || !state.authenticated || !state.user) return;
    injectStyles();
    const u = state.user;
    // Keep main `#dl-settings-btn` visible in Cloud Mode so users can open 3D Component Shape Settings!
    const oldSet = document.getElementById("m-btn-settings");
    if (oldSet) oldSet.style.display = "none";
    const mainSet = document.getElementById("dl-settings-btn");
    if (mainSet) mainSet.style.display = "";
    const stBtn = document.getElementById("m-st-civil");
    if (stBtn) stBtn.onclick = openMyMidasModal;

    const desiredParent = document.getElementById("dl-hdr-cloud-slot") || document.getElementById("dl-journey") || document.querySelector(".hdr") || document.body;
    let host = document.getElementById("dl-cloud-bar");
    if (!host) {
      host = document.createElement("div");
      host.id = "dl-cloud-bar";
      desiredParent.appendChild(host);
    } else if (host.parentElement !== desiredParent && desiredParent !== document.body) {
      desiredParent.appendChild(host);
    }
    const aiTxt = (u.role === "admin" || u.ai_monthly_limit === 0) ? "AI: ∞" : `AI: ${u.ai_used_month}/${u.ai_monthly_limit}`;
    host.innerHTML = `
      <span class="dl-cb-pill">👤 ${esc(u.full_name || u.email)} · ${aiTxt}</span>
      <button type="button" class="dl-cb-btn" id="dl-cb-midas">🔌 My MIDAS${u.midas_key_configured ? " ✓" : ""}</button>
      ${u.role === "admin" ? `<button type="button" class="dl-cb-btn adm" id="dl-cb-admin">👑 Admin</button>` : ""}
      <button type="button" class="dl-cb-btn out" id="dl-cb-logout">Sign Out</button>
    `;
    host.querySelector("#dl-cb-midas").onclick = openMyMidasModal;
    const admBtn = host.querySelector("#dl-cb-admin");
    if (admBtn) admBtn.onclick = openAdminModal;
    host.querySelector("#dl-cb-logout").onclick = async () => {
      await fetch("/api/auth/logout", { method: "POST" });
      window.location.reload();
    };
  }

  async function bootCloudAuth() {
    try {
      const me = await api("/api/auth/me");
      state.cloudMode = Boolean(me.cloud_mode);
      state.authenticated = Boolean(me.authenticated);
      state.user = me.user || null;
      if (!state.cloudMode) return;
      if (!state.authenticated) {
        // Server renders the zero-flash standalone Firebase Google + Email login page directly on GET /
        if (window.location.pathname !== "/") window.location.replace("/");
        else showLoginOverlay("");
        return;
      }
      renderCloudBar();
      setTimeout(renderCloudBar, 1200);
    } catch (_) {}
  }

  window.DL_CLOUD_AUTH = {
    getState: () => Object.assign({}, state),
    openMyMidasModal,
    openAdminModal,
    refresh: bootCloudAuth,
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootCloudAuth);
  } else {
    bootCloudAuth();
  }
})();
