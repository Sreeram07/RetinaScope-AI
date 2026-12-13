/* Customer home page. Uses the same customer-scoped APIs as Scan History. */
(() => {
  "use strict";

  const byId = (id) => document.getElementById(id);
  const escapeHTML = (value) => String(value ?? "").replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[ch]));

  async function getJSON(url) {
    const response = await fetch(url, { credentials: "same-origin" });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || "Could not load your dashboard.");
    return data;
  }

  function openView(view) {
    const tab = document.querySelector(`.tab[data-view="${view}"]`);
    if (tab) tab.click();
  }

  function renderRecent(records) {
    const target = byId("homeRecentScans");
    if (!records.length) {
      target.innerHTML = '<div class="empty">No scans yet. Start your first retinal image analysis to see it here.</div>';
      return;
    }

    target.innerHTML = `
      <div class="home-recent-list">
        ${records.slice(0, 5).map((record) => `
          <div class="home-recent-row">
            <div class="home-recent-info">
              <strong>${escapeHTML(record.patient_name || "Unnamed record")}</strong>
              <small>${escapeHTML(record.created_at || "Date unavailable")}</small>
            </div>
            <div class="home-recent-result">
              <span class="gchip">Grade ${escapeHTML(record.grade)} · ${escapeHTML(record.label || "Result")}</span>
              <small>${Number(record.confidence * 100).toFixed(1)}% confidence</small>
            </div>
          </div>
        `).join("")}
      </div>`;
  }

  async function loadCustomerHome() {
    const recent = byId("homeRecentScans");
    if (!recent) return;

    recent.innerHTML = '<div class="empty">Loading your recent scans…</div>';

    try {
      const [records, stats, meResponse] = await Promise.all([
        getJSON("/api/records"),
        getJSON("/api/stats"),
        getJSON("/api/me")
      ]);

      const name = meResponse.name || "there";
      byId("homeCustomerName").textContent = name;
      byId("homeTotalScans").textContent = stats.total ?? records.length;
      byId("homeReferableScans").textContent = stats.referable ?? "—";

      const latest = records[0];
      byId("homeLatestDate").textContent = latest?.created_at || "—";
      byId("homeLatestResult").textContent = latest
        ? `Grade ${latest.grade}: ${latest.label || "Screening result"}`
        : "No scans yet";

      renderRecent(records);
    } catch (error) {
      recent.innerHTML = `<div class="empty">${escapeHTML(error.message)}</div>`;
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    byId("homeAnalyzeBtn")?.addEventListener("click", () => openView("analyze"));
    byId("homeViewHistoryBtn")?.addEventListener("click", () => openView("history"));
  });

  // auth.js dispatches this only after a valid customer session is shown.
  window.addEventListener("customer-app-ready", loadCustomerHome);
  window.loadCustomerHome = loadCustomerHome;
})();
