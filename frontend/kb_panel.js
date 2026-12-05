/* Design Line Smart Bridge v3.0 — Indexed SQLite FTS5 Knowledge Base Workspace Panel */
(function () {
  "use strict";

  const kbState = {
    stats: null,
    docs: [],
    requests: [],
    hits: null,
    searchQuery: "",
    category: "All",
    addMode: "upload", // "upload" | "note"
    loading: false,
  };

  function hEsc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, c => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[c]));
  }

  async function apiJson(url, opts) {
    const r = await fetch(url, opts);
    if (!r.ok) {
      let msg = `HTTP ${r.status}`;
      try { const j = await r.json(); msg = j.detail || msg; } catch (_) {}
      throw new Error(msg);
    }
    return await r.json();
  }

  async function refreshAll() {
    const [st, dc, rq] = await Promise.all([
      apiJson("/api/kb/stats"),
      apiJson("/api/kb/documents"),
      apiJson("/api/kb/requests"),
    ]);
    kbState.stats = st;
    kbState.docs = dc.documents || [];
    kbState.requests = rq.requests || [];
    if (window.DL_BRIDGE && typeof window.DL_BRIDGE.refreshKbBadge === "function") {
      window.DL_BRIDGE.refreshKbBadge(st);
    }
  }

  async function showDocModal(docId) {
    try {
      const doc = await apiJson(`/api/kb/documents/${encodeURIComponent(docId)}`);
      const ov = document.createElement("div");
      ov.className = "dl-modal";
      const chunksHtml = (doc.chunks || []).map(c => `
        <div class="dl-chunk-box">
          <div style="display:flex;justify-content:space-between;gap:8px;font-size:12px">
            <strong>${hEsc(c.section_heading)}</strong>
            <span class="mono" style="color:var(--ink2)">Chunk #${c.chunk_index + 1} (${c.char_len} chars)</span>
          </div>
          <pre>${hEsc(c.content)}</pre>
        </div>
      `).join("");
      ov.innerHTML = `
        <div class="dl-modal-card">
          <div class="dl-modal-hdr">
            <div>
              <strong>${hEsc(doc.title)}</strong>
              <div style="font-size:12px;color:var(--ink2)">${hEsc(doc.category)} ${doc.code_ref ? "· " + hEsc(doc.code_ref) : ""} · ${doc.chunk_count} indexed chunks</div>
            </div>
            <button type="button" class="m-btn sm" id="dl-modal-close">Close</button>
          </div>
          <div class="dl-modal-body">${chunksHtml || "<p>No indexed chunks.</p>"}</div>
        </div>
      `;
      const closeDocModal = () => {
        document.removeEventListener("keydown", onEsc);
        ov.remove();
      };
      const onEsc = e => { if (e.key === "Escape") closeDocModal(); };
      document.addEventListener("keydown", onEsc);
      ov.onclick = e => { if (e.target === ov || e.target.id === "dl-modal-close") closeDocModal(); };
      document.body.appendChild(ov);
    } catch (e) {
      if (typeof toast === "function") toast("Could not load document: " + e.message);
    }
  }

  function renderPanel(container) {
    if (!container) return;
    const st = kbState.stats || { doc_count: 0, chunk_count: 0, pending_requests: 0, categories: {} };
    const pendingReqs = (kbState.requests || []).filter(r => r.status === "pending");
    const cats = ["All", "Schedule of Rates (SOR)", "Report Reference", "Super Instruction", "Permanent AI Master", "IRC Code", "Bridge Type Guide", "MIDAS Manual", "Project Docs", "Verified Run", "User Reference"];
    const filteredDocs = kbState.docs.filter(d => kbState.category === "All" || d.category === kbState.category);

    let html = `<div class="midas-wrap">`;

    // Card 1: KB Stats + Category Filters + Live Search
    html += `<div class="m-card">
      <h3>
        <span>Engineering Knowledge Base &amp; IRC Codes</span>
        <span class="m-controls" style="margin:0">
          <button type="button" class="m-btn sm" id="kb-reindex-btn">Reindex All</button>
        </span>
      </h3>
      <p class="m-sub">Searchable Indian IRC Codes, MIDAS Civil NX Guides, Rebar Standards, and your uploaded project documents used by the AI Assistant.</p>
      <dl class="m-kv-list">
        <div class="m-kv"><dt>Documents</dt><dd>${st.doc_count}</dd></div>
        <div class="m-kv"><dt>Indexed Sections</dt><dd>${st.chunk_count}</dd></div>
        <div class="m-kv"><dt>Active Filter</dt><dd>${hEsc(kbState.category)}</dd></div>
      </dl>
      <div class="dl-kb-search-bar" style="margin-top:12px">
        <input type="text" id="kb-search-input" placeholder="Search IRC clauses, deflection limits, scour depth, bearings, rebar rules..." value="${hEsc(kbState.searchQuery)}">
        <button type="button" class="m-btn primary" id="kb-search-btn">Search Index</button>
        ${kbState.hits !== null ? `<button type="button" class="m-btn" id="kb-clear-search">Clear</button>` : ""}
      </div>
      <div class="m-controls" style="margin-top:8px;gap:6px">
        ${cats.map(c => `<button type="button" class="dl-pill-filter ${kbState.category === c ? "is-active" : ""}" data-kb-cat="${hEsc(c)}">${hEsc(c)}</button>`).join("")}
      </div>`;

    if (kbState.hits !== null) {
      html += `<div style="margin-top:12px"><strong>Search Results (${kbState.hits.length})</strong>`;
      if (kbState.hits.length === 0) {
        html += `<p class="m-sub" style="margin-top:6px">No matching indexed passages found for <code>${hEsc(kbState.searchQuery)}</code>. Add the document or paste a note below!</p>`;
      } else {
        html += kbState.hits.map(h => `
          <div class="dl-kb-hit">
            <div style="display:flex;justify-content:space-between;gap:8px;align-items:baseline;flex-wrap:wrap">
              <strong>${hEsc(h.title)}</strong>
              <span class="m-badge ok">Score ${h.score} · ${hEsc(h.category)}</span>
            </div>
            <div style="font-size:12px;color:var(--ink2);margin:2px 0 4px">${hEsc(h.section_heading)}${h.code_ref ? " · " + hEsc(h.code_ref) : ""}</div>
            <div style="font-size:12.5px">${h.snippet}</div>
            <div style="margin-top:6px"><button type="button" class="linkbtn kb-view-doc" data-doc-id="${hEsc(h.doc_id)}">Inspect full indexed chunks</button></div>
          </div>
        `).join("");
      }
      html += `</div>`;
    }
    html += `</div>`;

    // Card 2: Pending AI Knowledge Requests (Human-in-the-loop gap fulfillment)
    if (pendingReqs.length > 0) {
      html += `<div class="m-card" id="kb-requests-box">
        <h3><span>AI Requested Knowledge (${pendingReqs.length} Pending)</span><span class="m-badge warn">Action Requested by AI</span></h3>
        <p class="m-sub">When the AI encounters specialized IRC codes or project-specific reports not yet indexed, it creates a request here so you can supply the exact reference.</p>
        ${pendingReqs.map(r => `
          <div class="dl-kb-req-card" data-req-id="${hEsc(r.req_id)}">
            <div style="display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap">
              <strong>${hEsc(r.code_or_doc)} — ${hEsc(r.topic)}</strong>
              <span class="m-badge warn">${hEsc(r.category)}</span>
            </div>
            <p style="margin:4px 0 8px;font-size:12.5px">${hEsc(r.reason)}</p>
            <div class="m-controls" style="margin-top:0">
              <button type="button" class="m-btn sm primary kb-fulfill-upload" data-req-id="${hEsc(r.req_id)}" data-title="${hEsc(r.topic)}" data-code="${hEsc(r.code_or_doc)}" data-cat="${hEsc(r.category)}">Upload File for Request</button>
              <button type="button" class="m-btn sm kb-fulfill-note" data-req-id="${hEsc(r.req_id)}" data-title="${hEsc(r.topic)}" data-code="${hEsc(r.code_or_doc)}" data-cat="${hEsc(r.category)}">Paste Note for Request</button>
              <button type="button" class="m-btn sm kb-dismiss-req" data-req-id="${hEsc(r.req_id)}">Dismiss</button>
            </div>
            <div class="kb-req-inline-slot"></div>
          </div>
        `).join("")}
      </div>`;
    }

    // Card 3: Add Reference Document or Technical Note
    html += `<div class="m-card">
      <h3><span>Add Knowledge to Index</span><span class="m-badge">PDF / DOCX / XLSX / CSV / MD / TXT</span></h3>
      <div class="dl-kb-tabs">
        <button type="button" class="m-btn sm ${kbState.addMode === "upload" ? "primary" : ""}" id="kb-mode-upload">Upload Document File</button>
        <button type="button" class="m-btn sm ${kbState.addMode === "note" ? "primary" : ""}" id="kb-mode-note">Paste Code Clause / Project Note</button>
      </div>`;

    if (kbState.addMode === "upload") {
      html += `<form id="kb-upload-form" class="m-controls" style="align-items:flex-end">
        <div class="m-ctrl" style="flex:1;min-width:220px"><label for="kb-up-file">File (.pdf, .docx, .xlsx, .csv, .md, .txt)</label><input type="file" id="kb-up-file" accept=".pdf,.docx,.xlsx,.xlsm,.csv,.md,.txt" required></div>
        <div class="m-ctrl"><label for="kb-up-title">Document Title (optional)</label><input type="text" id="kb-up-title" placeholder="e.g. IRC:SP:114 Seismic Provisions"></div>
        <div class="m-ctrl"><label for="kb-up-code">Code / Report Ref</label><input type="text" id="kb-up-code" placeholder="e.g. IRC:SP:114-2018"></div>
        <div class="m-ctrl"><label for="kb-up-cat">Category</label>
          <select id="kb-up-cat">
            <option>Schedule of Rates (SOR)</option><option>Report Reference</option><option>User Reference</option><option>IRC Code</option><option>IS Standard</option><option>Project Data</option><option>Project Rates</option><option>MIDAS Manual</option>
          </select>
        </div>
        <button type="submit" class="m-btn primary">Upload &amp; Index</button>
      </form>`;
    } else {
      html += `<form id="kb-note-form" style="display:flex;flex-direction:column;gap:8px">
        <div class="m-controls" style="margin-top:0">
          <div class="m-ctrl" style="flex:1;min-width:220px"><label for="kb-nt-title">Title</label><input type="text" id="kb-nt-title" placeholder="e.g. Borehole BH-1 Strata & SBC Summary" required></div>
          <div class="m-ctrl"><label for="kb-nt-code">Code / Report Ref</label><input type="text" id="kb-nt-code" placeholder="e.g. BH-01 / PWD SOR"></div>
          <div class="m-ctrl"><label for="kb-nt-cat">Category</label>
            <select id="kb-nt-cat">
              <option>Report Reference</option><option>Schedule of Rates (SOR)</option><option>Project Data</option><option>IRC Code</option><option>Project Standard</option><option>Project Rates</option><option>User Reference</option>
            </select>
          </div>
        </div>
        <div class="m-ctrl"><label for="kb-nt-body">Markdown / Engineering Content</label><textarea id="kb-nt-body" rows="4" placeholder="Paste clauses, borehole SBC values, or project specifications..." required></textarea></div>
        <div><button type="submit" class="m-btn primary">Save &amp; Index Note</button></div>
      </form>`;
    }
    html += `</div>`;

    // Card 4: Indexed Documents Library
    html += `<div class="m-card">
      <h3><span>Indexed Document Library (${filteredDocs.length})</span><span class="m-sub" style="margin:0">Built-in + User References</span></h3>
      <div class="m-table-scroll"><table class="m-table">
        <tr><th>Title</th><th>Category</th><th>Code / Ref</th><th>Chunks</th><th>Source</th><th>Action</th></tr>
        ${filteredDocs.map(d => {
          const isSuper = d.category === "Super Instruction";
          const isPerm = d.category === "Permanent AI Master";
          return `<tr style="${isSuper ? "background:var(--amberSoft)" : (isPerm ? "background:var(--greenSoft)" : "")}">
          <td><b>${isSuper ? "⚡ " : (isPerm ? "📌 " : "")}${hEsc(d.title)}</b>${isSuper ? `<div style="font-size:11px;color:#b45309;margin-top:2px;font-weight:700">Supreme User Override — Overrides all default instructions</div>` : (isPerm ? `<div style="font-size:11px;color:var(--green);margin-top:2px">Pinned permanently at top of AI context (Prefix-Cached Master Manual)</div>` : "")}</td>
          <td><span class="m-badge ${isSuper ? "warn" : (isPerm || d.added_by === "user" ? "ok" : "")}">${hEsc(d.category)}</span></td>
          <td class="mono" style="font-size:12px">${hEsc(d.code_ref || "-")}</td>
          <td class="mono">${d.chunk_count}</td>
          <td style="white-space:nowrap">${hEsc(isSuper ? "Supreme Top" : (isPerm ? "Pinned Top" : (d.added_by === "user" ? "User Added" : "Built-In")))}</td>
          <td style="white-space:nowrap">
            <button type="button" class="linkbtn kb-view-doc" data-doc-id="${hEsc(d.doc_id)}">Inspect</button>
            ${d.added_by === "user" ? ` · <button type="button" class="linkbtn kb-del-doc" style="color:var(--red)" data-doc-id="${hEsc(d.doc_id)}">Delete</button>` : ""}
          </td>
        </tr>`;
        }).join("") || `<tr><td colspan="6" style="color:var(--ink2)">No documents match category filter.</td></tr>`}
      </table></div>
    </div>`;

    html += `</div>`;
    container.innerHTML = html;

    // Bind events cleanly
    const reBtn = container.querySelector("#kb-reindex-btn");
    if (reBtn) reBtn.onclick = async () => {
      await apiJson("/api/kb/reindex", { method: "POST" });
      await refreshAll();
      renderPanel(container);
      if (typeof toast === "function") toast("Knowledge Base reindexed cleanly.");
    };

    const sInput = container.querySelector("#kb-search-input");
    const runSearch = async () => {
      kbState.searchQuery = sInput ? sInput.value : "";
      if (!kbState.searchQuery.trim()) {
        kbState.hits = null;
        renderPanel(container);
        return;
      }
      const res = await apiJson(`/api/kb/search?q=${encodeURIComponent(kbState.searchQuery)}&category=${encodeURIComponent(kbState.category)}`);
      kbState.hits = res.hits || [];
      renderPanel(container);
    };
    const sBtn = container.querySelector("#kb-search-btn");
    if (sBtn) sBtn.onclick = runSearch;
    if (sInput) sInput.onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); runSearch(); } };
    const clrBtn = container.querySelector("#kb-clear-search");
    if (clrBtn) clrBtn.onclick = () => { kbState.searchQuery = ""; kbState.hits = null; renderPanel(container); };

    container.querySelectorAll("[data-kb-cat]").forEach(b => {
      b.onclick = () => { kbState.category = b.dataset.kbCat; renderPanel(container); };
    });

    const mUp = container.querySelector("#kb-mode-upload");
    const mNt = container.querySelector("#kb-mode-note");
    if (mUp) mUp.onclick = () => { kbState.addMode = "upload"; renderPanel(container); };
    if (mNt) mNt.onclick = () => { kbState.addMode = "note"; renderPanel(container); };

    const upForm = container.querySelector("#kb-upload-form");
    if (upForm) upForm.onsubmit = async e => {
      e.preventDefault();
      const fEl = container.querySelector("#kb-up-file");
      if (!fEl || !fEl.files || !fEl.files[0]) return;
      const fd = new FormData();
      fd.append("file", fEl.files[0]);
      fd.append("title", container.querySelector("#kb-up-title").value || "");
      fd.append("code_ref", container.querySelector("#kb-up-code").value || "");
      fd.append("category", container.querySelector("#kb-up-cat").value || "User Reference");
      try {
        await apiJson("/api/kb/upload", { method: "POST", body: fd });
        await refreshAll();
        renderPanel(container);
        if (typeof toast === "function") toast("Uploaded & indexed into Knowledge Base.");
      } catch (err) {
        if (typeof toast === "function") toast("Upload failed: " + err.message);
      }
    };

    const ntForm = container.querySelector("#kb-note-form");
    if (ntForm) ntForm.onsubmit = async e => {
      e.preventDefault();
      try {
        await apiJson("/api/kb/add-note", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            title: container.querySelector("#kb-nt-title").value,
            code_ref: container.querySelector("#kb-nt-code").value,
            category: container.querySelector("#kb-nt-cat").value,
            content: container.querySelector("#kb-nt-body").value,
          }),
        });
        await refreshAll();
        renderPanel(container);
        if (typeof toast === "function") toast("Saved & indexed Knowledge Note.");
      } catch (err) {
        if (typeof toast === "function") toast("Note failed: " + err.message);
      }
    };

    container.querySelectorAll(".kb-view-doc").forEach(b => {
      b.onclick = () => showDocModal(b.dataset.docId);
    });
    container.querySelectorAll(".kb-del-doc").forEach(b => {
      b.onclick = async () => {
        try {
          await apiJson(`/api/kb/documents/${encodeURIComponent(b.dataset.docId)}`, { method: "DELETE" });
          await refreshAll();
          renderPanel(container);
          if (typeof toast === "function") toast("Deleted user document from Knowledge Base.");
        } catch (err) {
          if (typeof toast === "function") toast(err.message);
        }
      };
    });
    container.querySelectorAll(".kb-dismiss-req").forEach(b => {
      b.onclick = async () => {
        await apiJson(`/api/kb/requests/${encodeURIComponent(b.dataset.reqId)}/status`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ status: "dismissed" }),
        });
        await refreshAll();
        renderPanel(container);
      };
    });

    container.querySelectorAll(".kb-fulfill-upload, .kb-fulfill-note").forEach(b => {
      b.onclick = () => {
        const card = b.closest(".dl-kb-req-card");
        const slot = card && card.querySelector(".kb-req-inline-slot");
        if (!slot) return;
        const reqId = b.dataset.reqId;
        const defTitle = `${b.dataset.code} — ${b.dataset.title}`;
        const defCode = b.dataset.code;
        const defCat = b.dataset.cat || "User Reference";
        if (b.classList.contains("kb-fulfill-upload")) {
          slot.innerHTML = `<div class="dl-gap-form">
            <input type="file" class="req-up-file" accept=".pdf,.docx,.xlsx,.xlsm,.csv,.md,.txt">
            <div style="display:flex;gap:6px"><button type="button" class="m-btn sm primary req-up-go">Upload &amp; Fulfill</button><button type="button" class="m-btn sm req-cancel">Cancel</button></div>
          </div>`;
          slot.querySelector(".req-cancel").onclick = () => { slot.innerHTML = ""; };
          slot.querySelector(".req-up-go").onclick = async () => {
            const f = slot.querySelector(".req-up-file").files[0];
            if (!f) return;
            const fd = new FormData();
            fd.append("file", f);
            fd.append("title", defTitle);
            fd.append("code_ref", defCode);
            fd.append("category", defCat);
            fd.append("request_id", reqId);
            await apiJson("/api/kb/upload", { method: "POST", body: fd });
            await refreshAll();
            renderPanel(container);
            if (typeof toast === "function") toast("Request fulfilled and indexed!");
          };
        } else {
          slot.innerHTML = `<div class="dl-gap-form">
            <textarea class="req-nt-txt" rows="3" placeholder="Paste rules, SBC values, or specification text for ${hEsc(defCode)}..."></textarea>
            <div style="display:flex;gap:6px"><button type="button" class="m-btn sm primary req-nt-go">Save Note &amp; Fulfill</button><button type="button" class="m-btn sm req-cancel">Cancel</button></div>
          </div>`;
          slot.querySelector(".req-cancel").onclick = () => { slot.innerHTML = ""; };
          slot.querySelector(".req-nt-go").onclick = async () => {
            const txt = slot.querySelector(".req-nt-txt").value.trim();
            if (!txt) return;
            await apiJson("/api/kb/add-note", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ title: defTitle, code_ref: defCode, category: defCat, content: txt, request_id: reqId }),
            });
            await refreshAll();
            renderPanel(container);
            if (typeof toast === "function") toast("Request fulfilled and indexed!");
          };
        }
      };
    });
  }

  window.DL_KB_PANEL = {
    async mount(container) {
      renderPanel(container);
      try {
        await refreshAll();
        renderPanel(container);
      } catch (e) {
        container.innerHTML = `<div class="m-card"><p class="err">Failed to load Knowledge Base: ${hEsc(e.message)}</p></div>`;
      }
    },
    refreshStats: refreshAll,
    openDocumentModal: showDocModal,
    setCategory(cat) {
      kbState.category = cat || "All";
    },
  };
})();
