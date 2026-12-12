"use strict";
const GRADE_NAMES = ["No DR", "Mild", "Moderate", "Severe", "Proliferative DR"];
const GRADE_COLORS = ["#22c55e", "#84cc16", "#f59e0b", "#f97316", "#ef4444"];
const FEATURE_LABELS = {age: "Age", sex: "Sex", dm_duration: "Diabetes duration", hba1c: "HbA1c", sbp: "Systolic BP", bmi: "BMI"};
const $ = (id) => document.getElementById(id);
let currentFile = null;

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
}
function toast(msg, ok) {
  const t = $("toast"); t.textContent = msg; t.className = "toast" + (ok ? " ok" : ""); t.hidden = false;
  clearTimeout(toast._t); toast._t = setTimeout(() => (t.hidden = true), 3800);
}
async function api(url, opts) {
  const r = await fetch(url, opts);
  if (!r.ok) {
    let msg = "Something went wrong";
    try { msg = (await r.json()).detail || msg; } catch (e) {}
    throw new Error(msg);
  }
  return r.json();
}

/* ---------- theme ---------- */
function applyTheme(t) { document.documentElement.dataset.theme = t; try { localStorage.setItem("theme", t); } catch (e) {} }
(function () {
  let t = "dark"; try { t = localStorage.getItem("theme") || "dark"; } catch (e) {}
  applyTheme(t);
})();
$("themeBtn").onclick = () => applyTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");

/* ---------- navigation ---------- */
function showView(v) {
  document.querySelectorAll(".view").forEach((s) => s.classList.toggle("active", s.id === "view-" + v));
  document.querySelectorAll(".tab").forEach((b) => b.classList.toggle("active", b.dataset.view === v));
  if (v === "history") loadHistory();
  if (v === "dashboard") loadStats();
  window.scrollTo({top: 0, behavior: "smooth"});
}
document.querySelectorAll(".tab").forEach((b) => (b.onclick = () => showView(b.dataset.view)));

/* ---------- upload ---------- */
function setFile(f) {
  if (!f) return;
  if (!f.type.startsWith("image/")) return toast("Please choose an image file");
  currentFile = f;
  $("preview").src = URL.createObjectURL(f); $("preview").hidden = false;
  $("dropEmpty").hidden = true; $("clearImg").hidden = false;
}
$("file").onchange = (e) => setFile(e.target.files[0]);
$("clearImg").onclick = () => {
  currentFile = null; $("file").value = ""; $("preview").hidden = true; $("dropEmpty").hidden = false; $("clearImg").hidden = true;
};
const drop = $("drop");
["dragenter", "dragover"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("over"); }));
["dragleave", "drop"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove("over"); }));
drop.addEventListener("drop", (e) => setFile(e.dataTransfer.files[0]));

/* ---------- analyze ---------- */
$("analyzeBtn").onclick = async () => {
  if (!currentFile) return toast("Upload a retinal image first");
  const fd = new FormData();
  fd.append("image", currentFile);
  ["patient_name", "age", "sex", "dm_duration", "hba1c", "sbp", "bmi", "notes"].forEach((k) => fd.append(k, $(k).value));
  const btn = $("analyzeBtn"); btn.disabled = true; btn.querySelector(".spin").hidden = false; btn.querySelector(".lbl").textContent = "Analyzing…";
  try {
    const rec = await api("/api/predict", {method: "POST", body: fd});
    const box = $("result"); box.innerHTML = '<div class="card result">' + resultHTML(rec) + "</div>";
    wireResult(box, rec);
    box.scrollIntoView({behavior: "smooth", block: "start"});
  } catch (e) { toast(e.message); }
  finally { btn.disabled = false; btn.querySelector(".spin").hidden = true; btn.querySelector(".lbl").textContent = "Analyze image"; }
};

/* ---------- result rendering ---------- */
function resultHTML(r) {
  const g = r.grade, col = GRADE_COLORS[g], pct = Math.round(r.confidence * 1000) / 10;
  const C = 2 * Math.PI * 54, off = C * (1 - r.confidence);
  const probs = Object.entries(r.probs).map(([k, v], i) =>
    `<div class="bar"><span>${esc(k)}</span><div class="track"><div class="fill" style="width:${(v * 100).toFixed(1)}%;background:${GRADE_COLORS[i]}"></div></div><b>${(v * 100).toFixed(1)}%</b></div>`).join("");
  const shapEntries = Object.entries(r.shap || {});
  const maxAbs = Math.max(1e-12, ...shapEntries.map(([, v]) => Math.abs(v)));
  const shap = shapEntries.map(([k, v]) => {
    const w = (Math.abs(v) / maxAbs) * 50, pos = v >= 0;
    return `<div class="shap-row"><span>${FEATURE_LABELS[k] || esc(k)}</span><div class="shap-track"><div class="shap-fill" style="${pos ? "left:50%" : "right:50%"};width:${w}%;background:${pos ? "#f97316" : "#38bdf8"}"></div></div><b>${v >= 0 ? "+" : ""}${v.toFixed(4)}</b></div>`;
  }).join("");
  const sexTxt = r.sex === 1 ? "Male" : r.sex === 0 ? "Female" : "-";
  const v = (x, u = "") => (x === null || x === undefined ? "-" : x + u);
  return `
    ${r.mode === "demo" ? '<div class="note" style="color:#f87171;margin:0 0 12px"><b>DEMO MODE:</b> model weights were not found, so this result is a placeholder.</div>' : ""}
    <div class="res-head">
      <div class="ring"><svg width="132" height="132" viewBox="0 0 132 132"><circle cx="66" cy="66" r="54" fill="none" stroke="rgba(148,160,192,.2)" stroke-width="11"/>
        <circle cx="66" cy="66" r="54" fill="none" stroke="${col}" stroke-width="11" stroke-linecap="round" stroke-dasharray="${C}" stroke-dashoffset="${off}"/></svg>
        <div class="val"><div>${pct}%<small>confidence</small></div></div></div>
      <div><span class="gchip" style="background:${col}">GRADE ${g}</span><h2>${esc(r.label)}</h2><p class="advice">${esc(r.advice)}</p></div>
      <div class="actions"><a class="btn primary" href="/api/records/${r.id}/report.pdf" target="_blank">Download PDF report</a>
        <button class="btn ghost" data-act="new" type="button">New scan</button></div>
    </div>
    <div class="cols">
      <div><div class="sec-title">Visual explanation (Grad-CAM)</div>
        <div class="seg" data-seg><button data-m="side" class="on" type="button">Side by side</button><button data-m="orig" type="button">Original</button><button data-m="heat" type="button">Heatmap</button></div>
        <div class="figs side" data-figs>
          <figure data-f="orig"><img src="${r.image_url}" alt="Fundus image"><figcaption>Original</figcaption></figure>
          <figure data-f="heat"><img src="${r.heatmap_url}" alt="Grad-CAM heatmap"><figcaption>Model focus</figcaption></figure>
        </div>
        <p class="note">Warmer colours mark the retinal regions that influenced the prediction most.</p></div>
      <div><div class="sec-title">Class probabilities</div>${probs}
        ${shap ? `<div class="sec-title">Clinical factors</div>${shap}<p class="note">Bars to the right raise the predicted-grade probability, bars to the left lower it.${r.clinical_note ? " " + esc(r.clinical_note) : ""}</p>` : ""}
        <div class="sec-title">Patient</div>
        <div class="meta"><div><span>Name</span>${esc(r.patient_name || "-")}</div><div><span>Age</span>${v(r.age)}</div><div><span>Sex</span>${sexTxt}</div>
          <div><span>Diabetes</span>${v(r.dm_duration, " y")}</div><div><span>HbA1c</span>${v(r.hba1c, " %")}</div><div><span>SBP</span>${v(r.sbp)}</div></div>
      </div>
    </div>
    <p class="note" style="margin-top:18px">${esc(r.disclaimer)}</p>`;
}
function wireResult(root, rec) {
  const figs = root.querySelector("[data-figs]");
  root.querySelectorAll("[data-seg] button").forEach((b) => (b.onclick = () => {
    root.querySelectorAll("[data-seg] button").forEach((x) => x.classList.toggle("on", x === b));
    const m = b.dataset.m;
    figs.className = "figs" + (m === "side" ? " side" : "");
    figs.querySelectorAll("figure").forEach((f) => (f.hidden = m !== "side" && f.dataset.f !== m));
  }));
  const n = root.querySelector('[data-act="new"]');
  if (n) n.onclick = () => { closeModal(); $("result").innerHTML = ""; $("clearImg").click(); window.scrollTo({top: 0, behavior: "smooth"}); };
}

/* ---------- history ---------- */
const chip = (g) => `<span class="gchip" style="background:${GRADE_COLORS[g]};padding:3px 12px;font-size:.75rem">G${g} ${GRADE_NAMES[g]}</span>`;
async function loadHistory() {
  const q = $("search").value.trim();
  const body = $("historyBody");
  try {
    const rows = await api("/api/records?q=" + encodeURIComponent(q));
    if (!rows.length) { body.innerHTML = '<div class="empty">No scans yet. Analyze an image to see it here.</div>'; return; }
    body.innerHTML = `<table><thead><tr><th></th><th>Patient</th><th>Date</th><th>Result</th><th>Confidence</th><th></th></tr></thead><tbody>` +
      rows.map((r) => `<tr data-id="${r.id}"><td><img class="thumb" src="${r.image_url}" alt=""></td><td><b>${esc(r.patient_name || "Unnamed")}</b></td>
        <td>${esc(r.created_at)}</td><td>${chip(r.grade)}</td><td>${(r.confidence * 100).toFixed(1)}%</td>
        <td><div class="row-actions"><a href="/api/records/${r.id}/report.pdf" target="_blank" data-stop>PDF</a><button data-del="${r.id}" type="button">Delete</button></div></td></tr>`).join("") +
      "</tbody></table>";
    body.querySelectorAll("tbody tr").forEach((tr) => (tr.onclick = (e) => { if (!e.target.closest("[data-stop],[data-del]")) openRecord(tr.dataset.id); }));
    body.querySelectorAll("[data-del]").forEach((b) => (b.onclick = async () => {
      if (!confirm("Delete this scan record?")) return;
      try { await api("/api/records/" + b.dataset.del, {method: "DELETE"}); toast("Record deleted", true); loadHistory(); } catch (e) { toast(e.message); }
    }));
  } catch (e) { body.innerHTML = '<div class="empty">' + esc(e.message) + "</div>"; }
}
let searchT; $("search").oninput = () => { clearTimeout(searchT); searchT = setTimeout(loadHistory, 250); };

async function openRecord(id) {
  try {
    const rec = await api("/api/records/" + id);
    $("modalBody").innerHTML = resultHTML(rec); $("modal").hidden = false; wireResult($("modalBody"), rec);
  } catch (e) { toast(e.message); }
}
function closeModal() { $("modal").hidden = true; $("modalBody").innerHTML = ""; }
$("modalClose").onclick = closeModal;
$("modal").onclick = (e) => { if (e.target === $("modal")) closeModal(); };
document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeModal(); });

/* ---------- dashboard ---------- */
async function loadStats() {
  try {
    const s = await api("/api/stats");
    $("stats").innerHTML = [["Total scans", s.total], ["Referable (grade 2+)", s.referable + " (" + s.referable_pct + "%)"], ["Average confidence", s.avg_confidence + "%"]]
      .map(([k, v]) => `<div class="stat"><span>${k}</span><b>${v}</b></div>`).join("");
    const max = Math.max(1, ...s.distribution);
    $("dist").innerHTML = '<div class="vbars">' + s.distribution.map((n, i) =>
      `<div class="vb"><b>${n}</b><div class="col" style="height:${(n / max) * 82}%;background:${GRADE_COLORS[i]}"></div><small>G${i}<br>${GRADE_NAMES[i]}</small></div>`).join("") + "</div>";
  } catch (e) { toast(e.message); }
}

/* ---------- start ---------- */
(async function () {
  try {
    const s = await api("/api/status"), b = $("modeBadge"); b.hidden = false;
    if (s.mode === "demo") { b.textContent = "DEMO MODE"; b.title = "Model weights not found: results are placeholders"; }
    else { b.textContent = "Model active"; b.classList.add("ok"); }
  } catch (e) {}
})();
