"""Serves the SuperData GLEIF terminal dashboard — Refinitiv Eikon aesthetic."""
from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter(tags=["dashboard"])

_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SUPERDATA | GLEIF Entity Intelligence</title>
<style>
/* ── Reset & base ─────────────────────────────────────────────────────────── */
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
:root {
  --bg:        #070b12;
  --bg2:       #0d1421;
  --bg3:       #111d2e;
  --bg4:       #162033;
  --border:    #1e2d42;
  --border2:   #253650;
  --orange:    #f26522;
  --orange2:   #ff8c4a;
  --blue:      #1890c8;
  --blue2:     #4db8e8;
  --green:     #00c875;
  --red:       #e84040;
  --yellow:    #f5a623;
  --text:      #c8d8e8;
  --text2:     #8aa0b8;
  --text3:     #566a82;
  --mono:      'Consolas', 'Courier New', monospace;
  --sans:      -apple-system, 'Segoe UI', sans-serif;
}
html, body { height: 100%; background: var(--bg); color: var(--text); font-family: var(--sans); font-size: 13px; overflow: hidden; }

/* ── Header ───────────────────────────────────────────────────────────────── */
#header {
  display: flex; align-items: center; gap: 0;
  height: 38px; background: var(--bg2);
  border-bottom: 1px solid var(--border);
  flex-shrink: 0;
}
#header .logo {
  display: flex; align-items: center; height: 38px;
  padding: 0 16px; background: var(--orange);
  font-weight: 700; font-size: 14px; letter-spacing: .08em;
  color: #fff; white-space: nowrap; cursor: default;
}
#header .logo span { font-weight: 300; margin-left: 4px; opacity: .85; }
#header .title {
  padding: 0 20px; font-size: 12px; font-weight: 600;
  letter-spacing: .1em; text-transform: uppercase; color: var(--blue2);
  border-right: 1px solid var(--border); height: 100%; display: flex; align-items: center;
}
#header .header-stats { display: flex; gap: 0; height: 100%; margin-left: auto; }
.hstat {
  display: flex; flex-direction: column; justify-content: center;
  padding: 0 14px; border-left: 1px solid var(--border);
  line-height: 1.2; min-width: 80px;
}
.hstat .hv { font-size: 13px; font-weight: 700; color: var(--orange); font-family: var(--mono); }
.hstat .hl { font-size: 9px; text-transform: uppercase; letter-spacing: .06em; color: var(--text3); margin-top: 1px; }
#api-dot { display: inline-block; width: 7px; height: 7px; border-radius: 50%; background: var(--red); margin-right: 5px; }
#header .ts { font-size: 10px; color: var(--text3); padding: 0 12px; font-family: var(--mono); border-left: 1px solid var(--border); white-space: nowrap; }

/* ── Toolbar ──────────────────────────────────────────────────────────────── */
#toolbar {
  display: flex; align-items: center; gap: 8px;
  height: 34px; background: var(--bg3); border-bottom: 1px solid var(--border);
  padding: 0 10px; flex-shrink: 0;
}
#toolbar label { font-size: 10px; text-transform: uppercase; letter-spacing: .06em; color: var(--text3); }
#search-box {
  height: 24px; padding: 0 8px; background: var(--bg); border: 1px solid var(--border2);
  color: var(--text); font-size: 12px; font-family: var(--mono); width: 220px;
  outline: none;
}
#search-box:focus { border-color: var(--blue); }
#search-box::placeholder { color: var(--text3); }
.tb-select {
  height: 24px; padding: 0 6px; background: var(--bg); border: 1px solid var(--border2);
  color: var(--text); font-size: 11px; outline: none; cursor: pointer;
}
#row-count { font-size: 11px; color: var(--text3); font-family: var(--mono); margin-left: auto; }
.tb-btn {
  height: 24px; padding: 0 10px; background: var(--bg4); border: 1px solid var(--border2);
  color: var(--text2); font-size: 11px; cursor: pointer; letter-spacing: .03em;
}
.tb-btn:hover { background: var(--border2); color: var(--text); }
.tb-sep { width: 1px; height: 18px; background: var(--border); }

/* ── Layout: grid + drawer ────────────────────────────────────────────────── */
#workspace {
  display: flex; height: calc(100vh - 72px); overflow: hidden;
}
#grid-panel { flex: 1; display: flex; flex-direction: column; min-width: 0; }
#drawer {
  width: 0; min-width: 0; overflow: hidden;
  border-left: 1px solid var(--border);
  background: var(--bg2); flex-shrink: 0;
  transition: width .18s ease; display: flex; flex-direction: column;
}
#drawer.open { width: 380px; min-width: 380px; }

/* ── Data grid ────────────────────────────────────────────────────────────── */
#grid-wrap { flex: 1; overflow: auto; }
#grid-wrap::-webkit-scrollbar { width: 8px; height: 8px; }
#grid-wrap::-webkit-scrollbar-track { background: var(--bg); }
#grid-wrap::-webkit-scrollbar-thumb { background: var(--border2); border-radius: 2px; }

table { width: 100%; border-collapse: collapse; table-layout: fixed; }
thead th {
  position: sticky; top: 0; z-index: 10;
  background: var(--bg3); border-bottom: 2px solid var(--orange);
  padding: 5px 8px; text-align: left;
  font-size: 10px; font-weight: 600; letter-spacing: .07em;
  text-transform: uppercase; color: var(--text3);
  white-space: nowrap; cursor: pointer; user-select: none;
}
thead th:hover { color: var(--text2); background: var(--bg4); }
thead th.sorted-asc::after  { content: ' ▲'; color: var(--orange); }
thead th.sorted-desc::after { content: ' ▼'; color: var(--orange); }

tbody tr {
  border-bottom: 1px solid var(--border);
  cursor: pointer; transition: background .08s;
}
tbody tr:hover { background: var(--bg3); }
tbody tr.selected { background: #0d2240 !important; border-left: 2px solid var(--orange); }
tbody tr.selected td:first-child { padding-left: 6px; }

td {
  padding: 4px 8px; font-size: 11px; white-space: nowrap;
  overflow: hidden; text-overflow: ellipsis; vertical-align: middle;
}
td.mono { font-family: var(--mono); }
td.dim  { color: var(--text3); }

/* ── Badges ───────────────────────────────────────────────────────────────── */
.badge {
  display: inline-block; padding: 1px 6px; border-radius: 2px;
  font-size: 10px; font-weight: 700; letter-spacing: .04em; font-family: var(--mono);
}
.b-active   { background: #002a12; color: var(--green);  border: 1px solid #004a20; }
.b-inactive { background: #2a0000; color: var(--red);    border: 1px solid #4a0000; }
.b-issued   { background: #002040; color: var(--blue2);  border: 1px solid #003870; }
.b-lapsed   { background: #2a1400; color: var(--yellow); border: 1px solid #4a2800; }
.b-cat      { background: var(--bg4); color: var(--text2); border: 1px solid var(--border2); }

/* ── Loading row ─────────────────────────────────────────────────────────── */
.loading-row td { text-align: center; color: var(--text3); padding: 40px; font-size: 12px; }
#spinner {
  display: inline-block; width: 12px; height: 12px; margin-right: 8px;
  border: 2px solid var(--border2); border-top-color: var(--orange);
  border-radius: 50%; animation: spin .7s linear infinite; vertical-align: middle;
}
@keyframes spin { to { transform: rotate(360deg); } }

/* ── Right drawer ─────────────────────────────────────────────────────────── */
#drawer-header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 0 12px; height: 38px; background: var(--bg3);
  border-bottom: 1px solid var(--border); flex-shrink: 0;
}
#drawer-title { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: .07em; color: var(--orange); }
#drawer-close {
  width: 24px; height: 24px; background: var(--bg4); border: 1px solid var(--border2);
  color: var(--text2); cursor: pointer; font-size: 14px; line-height: 1;
  display: flex; align-items: center; justify-content: center;
}
#drawer-close:hover { color: var(--text); background: var(--border2); }
#drawer-body { flex: 1; overflow-y: auto; padding: 12px; }
#drawer-body::-webkit-scrollbar { width: 6px; }
#drawer-body::-webkit-scrollbar-track { background: var(--bg2); }
#drawer-body::-webkit-scrollbar-thumb { background: var(--border2); }

.d-company-name { font-size: 15px; font-weight: 700; color: var(--text); margin-bottom: 4px; word-break: break-word; }
.d-lei { font-family: var(--mono); font-size: 11px; color: var(--blue2); letter-spacing: .04em; margin-bottom: 12px; }

.d-section { margin-bottom: 14px; }
.d-section-title {
  font-size: 9px; text-transform: uppercase; letter-spacing: .1em;
  color: var(--orange); font-weight: 700; border-bottom: 1px solid var(--border);
  padding-bottom: 4px; margin-bottom: 8px;
}
.d-row { display: flex; gap: 6px; margin-bottom: 5px; align-items: flex-start; }
.d-label { font-size: 10px; color: var(--text3); min-width: 120px; flex-shrink: 0; padding-top: 1px; }
.d-val { font-size: 11px; color: var(--text); font-family: var(--mono); word-break: break-word; flex: 1; }
.d-val.dim { color: var(--text3); }
.d-addr { font-size: 11px; color: var(--text); font-family: var(--mono); line-height: 1.7; }

/* ── Status bar ───────────────────────────────────────────────────────────── */
#statusbar {
  height: 20px; background: var(--bg3); border-top: 1px solid var(--border);
  display: flex; align-items: center; gap: 16px; padding: 0 10px; flex-shrink: 0;
  font-size: 10px; color: var(--text3); font-family: var(--mono);
}
#statusbar .sb-ok { color: var(--green); }
#statusbar .sb-err { color: var(--red); }
</style>
</head>
<body>

<!-- ── Header ─────────────────────────────────────────────────────────────── -->
<div id="header">
  <div class="logo">SUPERDATA<span>|</span></div>
  <div class="title">GLEIF Entity Intelligence Terminal</div>
  <div class="header-stats">
    <div class="hstat"><div class="hv" id="h-total">3,311,405</div><div class="hl">LEI Records</div></div>
    <div class="hstat"><div class="hv" id="h-countries">–</div><div class="hl">Countries</div></div>
    <div class="hstat"><div class="hv" id="h-active">–</div><div class="hl">Active</div></div>
    <div class="hstat"><div class="hv" id="h-size">–</div><div class="hl">File Size</div></div>
    <div class="ts">
      <span id="api-dot"></span><span id="api-status">API…</span>
      &nbsp;&nbsp;<span id="clock">--:--:--</span>
    </div>
  </div>
</div>

<!-- ── Toolbar ────────────────────────────────────────────────────────────── -->
<div id="toolbar">
  <label>Filter:</label>
  <input id="search-box" type="text" placeholder="Company name, LEI, jurisdiction…" autocomplete="off">
  <div class="tb-sep"></div>
  <label>Country:</label>
  <select class="tb-select" id="filter-country">
    <option value="">All Countries</option>
  </select>
  <label>Category:</label>
  <select class="tb-select" id="filter-category">
    <option value="">All Categories</option>
    <option value="GENERAL">GENERAL</option>
    <option value="FUND">FUND</option>
    <option value="BRANCH">BRANCH</option>
    <option value="SOLE_PROPRIETOR">SOLE PROPRIETOR</option>
    <option value="GOVT_ENTITY">GOVT ENTITY</option>
  </select>
  <label>Status:</label>
  <select class="tb-select" id="filter-status">
    <option value="">All Statuses</option>
    <option value="ACTIVE">ACTIVE</option>
    <option value="INACTIVE">INACTIVE</option>
  </select>
  <div class="tb-sep"></div>
  <button class="tb-btn" onclick="clearFilters()">Clear</button>
  <span id="row-count">Loading…</span>
</div>

<!-- ── Workspace ──────────────────────────────────────────────────────────── -->
<div id="workspace">
  <div id="grid-panel">
    <div id="grid-wrap">
      <table id="grid">
        <thead>
          <tr>
            <th style="width:148px" onclick="sortBy('lei')">LEI</th>
            <th style="width:230px" onclick="sortBy('name')">Legal Name</th>
            <th style="width:48px"  onclick="sortBy('country')">CC</th>
            <th style="width:110px" onclick="sortBy('city')">City</th>
            <th style="width:80px"  onclick="sortBy('jurisdiction')">Jurisdiction</th>
            <th style="width:100px" onclick="sortBy('category')">Category</th>
            <th style="width:80px"  onclick="sortBy('legal_form_code')">Form Code</th>
            <th style="width:72px"  onclick="sortBy('entity_status')">E.Status</th>
            <th style="width:80px"  onclick="sortBy('registration_status')">Reg Status</th>
            <th style="width:82px"  onclick="sortBy('created')">Created</th>
            <th style="width:82px"  onclick="sortBy('next_renewal_date')">Renewal</th>
            <th style="width:86px"  onclick="sortBy('managing_lou')">LOU</th>
            <th style="width:90px"  onclick="sortBy('registry_authority_id')">Registry ID</th>
          </tr>
        </thead>
        <tbody id="grid-body">
          <tr class="loading-row"><td colspan="13"><span id="spinner"></span>Fetching GLEIF sample — first load parses XML (~5s)…</td></tr>
        </tbody>
      </table>
    </div>
    <div id="statusbar">
      <span id="sb-rows">–</span>
      <span id="sb-selected" style="display:none">· <span class="sb-ok">1 row selected</span></span>
      <span id="sb-file">–</span>
      <span id="sb-source">Source: GLEIF Full LEI-CDF v3.1 · local file</span>
    </div>
  </div>

  <!-- ── Right drawer ─────────────────────────────────────────────────────── -->
  <div id="drawer">
    <div id="drawer-header">
      <span id="drawer-title">Entity Detail</span>
      <button id="drawer-close" onclick="closeDrawer()">✕</button>
    </div>
    <div id="drawer-body"></div>
  </div>
</div>

<script>
// ── State ──────────────────────────────────────────────────────────────────
let allRows = [];
let filtered = [];
let sortKey = '';
let sortDir = 1;
let selectedIdx = null;

// ── Helpers ────────────────────────────────────────────────────────────────
const $ = id => document.getElementById(id);
const api = path => fetch(path).then(r => r.json());
function esc(s) { return s ? String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;') : ''; }
function fmt(n) { return n==null?'–':Number(n).toLocaleString(); }

function statusBadge(s) {
  if (!s) return '<span class="dim">–</span>';
  const cls = s==='ACTIVE'?'b-active':s==='INACTIVE'?'b-inactive':'b-lapsed';
  return `<span class="badge ${cls}">${esc(s)}</span>`;
}
function regBadge(s) {
  if (!s) return '<span class="dim">–</span>';
  const cls = s==='ISSUED'?'b-issued':s==='LAPSED'?'b-lapsed':'b-cat';
  return `<span class="badge ${cls}">${esc(s)}</span>`;
}
function catBadge(s) {
  if (!s) return '–';
  return `<span class="badge b-cat">${esc(s)}</span>`;
}

function addrLine(a) {
  if (!a) return '<span class="dim">–</span>';
  const parts = [a.line1, a.line2, a.city, a.region, a.postal_code, a.country].filter(Boolean);
  return parts.map(esc).join('<br>');
}

function clockTick() {
  const t = new Date();
  $('clock').textContent = t.toLocaleTimeString('en-GB');
}

// ── API health ─────────────────────────────────────────────────────────────
async function checkHealth() {
  try {
    const h = await api('/health');
    const ok = h.status === 'ok';
    $('api-dot').style.background = ok ? '#00c875' : '#e84040';
    $('api-status').textContent = ok ? 'LIVE' : 'ERR';
  } catch {
    $('api-dot').style.background = '#e84040';
    $('api-status').textContent = 'DOWN';
  }
}

// ── Load GLEIF ─────────────────────────────────────────────────────────────
async function loadGleif() {
  try {
    const [info, rows] = await Promise.all([api('/gleif/info'), api('/gleif/sample')]);

    if (info.available) {
      $('h-size').textContent = info.size_gb + ' GB';
      $('sb-file').textContent = info.filename + ' · ' + (info.record_count_header/1e6).toFixed(2) + 'M records';
    }

    allRows = (rows || []).map(r => ({
      ...r,
      // flatten for display
      country:  (r.legal_address || {}).country || '',
      city:     (r.legal_address || {}).city    || '',
    }));

    // Populate country dropdown
    const countries = [...new Set(allRows.map(r=>r.country).filter(Boolean))].sort();
    const sel = $('filter-country');
    countries.forEach(c => {
      const o = document.createElement('option'); o.value = c; o.textContent = c;
      sel.appendChild(o);
    });

    // Stats from sample
    const active = allRows.filter(r=>r.entity_status==='ACTIVE').length;
    $('h-countries').textContent = countries.length;
    $('h-active').textContent = active + '/' + allRows.length;

    applyFilters();
  } catch(e) {
    $('grid-body').innerHTML = `<tr class="loading-row"><td colspan="13" style="color:var(--red)">Error loading GLEIF data: ${esc(String(e))}</td></tr>`;
  }
}

// ── Filter & render ────────────────────────────────────────────────────────
function applyFilters() {
  const q    = $('search-box').value.trim().toLowerCase();
  const cc   = $('filter-country').value;
  const cat  = $('filter-category').value;
  const stat = $('filter-status').value;

  filtered = allRows.filter(r => {
    if (cc   && r.country       !== cc)   return false;
    if (cat  && r.category      !== cat)  return false;
    if (stat && r.entity_status !== stat) return false;
    if (q) {
      const hay = [r.name, r.lei, r.jurisdiction, r.city, r.registry_authority_id,
                   r.registry_entity_id, r.managing_lou].filter(Boolean).join(' ').toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  if (sortKey) {
    filtered.sort((a,b) => {
      const av = (a[sortKey]||'').toString().toLowerCase();
      const bv = (b[sortKey]||'').toString().toLowerCase();
      return av < bv ? -sortDir : av > bv ? sortDir : 0;
    });
  }

  renderGrid();
}

function renderGrid() {
  $('row-count').textContent = filtered.length + ' of ' + allRows.length + ' records';
  $('sb-rows').textContent   = filtered.length + ' rows';

  if (!filtered.length) {
    $('grid-body').innerHTML = '<tr class="loading-row"><td colspan="13">No records match the current filters</td></tr>';
    return;
  }

  $('grid-body').innerHTML = filtered.map((r, i) => `
    <tr data-idx="${i}" onclick="selectRow(${i})" class="${selectedIdx===i?'selected':''}">
      <td class="mono dim" title="${esc(r.lei)}" style="font-size:10px">${esc((r.lei||'').slice(0,18))}</td>
      <td title="${esc(r.name)}" style="color:#ddeeff;font-weight:500">${esc(r.name||'–')}</td>
      <td class="mono" style="color:var(--blue2);font-weight:700">${esc(r.country||'–')}</td>
      <td class="dim" style="font-size:10px">${esc(r.city||'–')}</td>
      <td class="dim" style="font-size:10px">${esc(r.jurisdiction||'–')}</td>
      <td>${catBadge(r.category)}</td>
      <td class="mono dim" style="font-size:10px">${esc(r.legal_form_code||'–')}</td>
      <td>${statusBadge(r.entity_status)}</td>
      <td>${regBadge(r.registration_status)}</td>
      <td class="mono dim" style="font-size:10px">${esc(r.created||'–')}</td>
      <td class="mono" style="font-size:10px;color:${r.next_renewal_date?'var(--text)':'var(--text3)'}">${esc(r.next_renewal_date||'–')}</td>
      <td class="mono dim" style="font-size:10px" title="${esc(r.managing_lou)}">${esc((r.managing_lou||'–').slice(0,10))}</td>
      <td class="mono dim" style="font-size:10px">${esc(r.registry_authority_id||'–')}</td>
    </tr>`
  ).join('');
}

// ── Sort ───────────────────────────────────────────────────────────────────
function sortBy(key) {
  if (sortKey === key) { sortDir = -sortDir; }
  else { sortKey = key; sortDir = 1; }

  document.querySelectorAll('thead th').forEach(th => {
    th.classList.remove('sorted-asc','sorted-desc');
  });
  const idx = ['lei','name','country','city','jurisdiction','category','legal_form_code',
                'entity_status','registration_status','created','next_renewal_date','managing_lou','registry_authority_id'];
  const col = document.querySelectorAll('thead th')[idx.indexOf(key)];
  if (col) col.classList.add(sortDir===1?'sorted-asc':'sorted-desc');
  applyFilters();
}

// ── Clear filters ──────────────────────────────────────────────────────────
function clearFilters() {
  $('search-box').value = '';
  $('filter-country').value = '';
  $('filter-category').value = '';
  $('filter-status').value = '';
  applyFilters();
}

// ── Row select + drawer ────────────────────────────────────────────────────
function selectRow(i) {
  selectedIdx = i;
  document.querySelectorAll('#grid-body tr').forEach(tr => tr.classList.remove('selected'));
  const tr = document.querySelector(`#grid-body tr[data-idx="${i}"]`);
  if (tr) tr.classList.add('selected');
  $('sb-selected').style.display = '';
  openDrawer(filtered[i]);
}

function openDrawer(r) {
  const drawer = $('drawer');
  drawer.classList.add('open');

  const la = r.legal_address  || {};
  const hq = r.hq_address     || null;

  $('drawer-body').innerHTML = `
    <div class="d-company-name">${esc(r.name || '–')}</div>
    <div class="d-lei">${esc(r.lei || '–')}</div>

    <div class="d-section">
      <div class="d-section-title">Entity</div>
      <div class="d-row"><span class="d-label">Status</span><span class="d-val">${statusBadge(r.entity_status)}</span></div>
      <div class="d-row"><span class="d-label">Category</span><span class="d-val">${catBadge(r.category)}</span></div>
      <div class="d-row"><span class="d-label">Jurisdiction</span><span class="d-val">${esc(r.jurisdiction||'–')}</span></div>
      <div class="d-row"><span class="d-label">Legal Form Code</span><span class="d-val">${esc(r.legal_form_code||'–')}</span></div>
      <div class="d-row"><span class="d-label">Legal Form</span><span class="d-val ${r.legal_form?'':'dim'}">${esc(r.legal_form||'–')}</span></div>
      <div class="d-row"><span class="d-label">Created</span><span class="d-val">${esc(r.created||'–')}</span></div>
    </div>

    <div class="d-section">
      <div class="d-section-title">Legal Address</div>
      <div class="d-addr">${addrLine(la)}</div>
    </div>

    ${hq ? `
    <div class="d-section">
      <div class="d-section-title">Headquarters (differs from legal)</div>
      <div class="d-addr">${addrLine(hq)}</div>
    </div>` : ''}

    <div class="d-section">
      <div class="d-section-title">LEI Registration</div>
      <div class="d-row"><span class="d-label">Reg Status</span><span class="d-val">${regBadge(r.registration_status)}</span></div>
      <div class="d-row"><span class="d-label">Initial Reg Date</span><span class="d-val">${esc(r.initial_registration_date||'–')}</span></div>
      <div class="d-row"><span class="d-label">Last Updated</span><span class="d-val">${esc(r.last_updated||'–')}</span></div>
      <div class="d-row"><span class="d-label">Next Renewal</span><span class="d-val" style="${r.next_renewal_date?'color:var(--yellow)':''}">${esc(r.next_renewal_date||'–')}</span></div>
      <div class="d-row"><span class="d-label">Managing LOU</span><span class="d-val mono">${esc(r.managing_lou||'–')}</span></div>
      <div class="d-row"><span class="d-label">Validation Sources</span><span class="d-val">${esc(r.validation_sources||'–')}</span></div>
    </div>

    <div class="d-section">
      <div class="d-section-title">Registry Cross-Reference</div>
      <div class="d-row"><span class="d-label">Authority ID</span><span class="d-val mono">${esc(r.registry_authority_id||'–')}</span></div>
      <div class="d-row"><span class="d-label">Entity ID</span><span class="d-val mono" style="color:var(--blue2)">${esc(r.registry_entity_id||'–')}</span></div>
      <div class="d-row"><span class="d-label">Validation Auth ID</span><span class="d-val mono">${esc(r.validation_authority_id||'–')}</span></div>
      <div class="d-row"><span class="d-label">Validation Entity ID</span><span class="d-val mono">${esc(r.validation_authority_entity_id||'–')}</span></div>
    </div>
  `;
}

function closeDrawer() {
  $('drawer').classList.remove('open');
  selectedIdx = null;
  document.querySelectorAll('#grid-body tr').forEach(tr => tr.classList.remove('selected'));
  $('sb-selected').style.display = 'none';
}

// ── Filter listeners ───────────────────────────────────────────────────────
$('search-box').addEventListener('input', applyFilters);
$('filter-country').addEventListener('change', applyFilters);
$('filter-category').addEventListener('change', applyFilters);
$('filter-status').addEventListener('change', applyFilters);

// ── Init ───────────────────────────────────────────────────────────────────
clockTick();
setInterval(clockTick, 1000);
checkHealth();
setInterval(checkHealth, 15000);
loadGleif();
</script>
</body>
</html>"""


@router.get("/", response_class=HTMLResponse)
def dashboard():
    return HTMLResponse(_HTML)
