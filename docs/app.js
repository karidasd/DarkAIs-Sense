/* DarkAIs-Sense — Frontend SPA (zero-build, GitHub Pages ready) */

let DATA = null;
let curLang = localStorage.getItem('ds_lang') || 'en';
let curMarketHeatmap = 'ALL';
let sortState = { key: 'score', dir: -1 };
let selectedPortId = 'ranking';
let portChart = null;
let builderChart = null;
let modalChart = null;
let chatHistory = [];
let builderRows = [
  { ticker: 'NVDA', weight: 20 },
  { ticker: 'MSFT', weight: 20 },
  { ticker: 'ETE.AT', weight: 20 },
  { ticker: 'OPAP.AT', weight: 15 },
  { ticker: 'METLEN.AT', weight: 10 },
  { ticker: 'GC=F', weight: 15 },
];

const PROVIDER_DEFAULTS = {
  gemini: { model: 'gemini-2.0-flash', url: 'https://generativelanguage.googleapis.com/v1beta/openai/chat/completions' },
  groq: { model: 'llama-3.3-70b-versatile', url: 'https://api.groq.com/openai/v1/chat/completions' },
  openrouter: { model: 'google/gemini-2.0-flash-001', url: 'https://openrouter.ai/api/v1/chat/completions' },
  openai: { model: 'gpt-4o-mini', url: 'https://api.openai.com/v1/chat/completions' },
  ollama: { model: 'qwen2.5:7b', url: 'http://localhost:11434/v1/chat/completions' },
};

const fmt = (v, d = 2, suffix = '') => (v === null || v === undefined || Number.isNaN(v)) ? '—' : `${Number(v).toFixed(d)}${suffix}`;
const fmtPct = (v, d = 2) => (v === null || v === undefined || Number.isNaN(v)) ? '—' : `${v >= 0 ? '+' : ''}${Number(v).toFixed(d)}%`;
const fmtPrice = (v, cur) => (v === null || v === undefined) ? '—' : `${cur === 'EUR' ? '€' : '$'}${Number(v).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

function scoreClass(score) {
  if (score >= 2) return 'bg-up';
  if (score <= -2) return 'bg-dn';
  return 'bg-neu';
}

function scoreColorBg(score) {
  const s = Math.max(-10, Math.min(10, score || 0));
  if (s >= 0) {
    const a = 0.28 + (s / 10) * 0.62;
    return `rgba(16, 185, 129, ${a.toFixed(2)})`;
  }
  const a = 0.28 + (Math.abs(s) / 10) * 0.62;
  return `rgba(239, 68, 68, ${a.toFixed(2)})`;
}

function marketLabel(m) {
  return m === 'GOLD_ETF' ? 'Gold/ETF' : m;
}

function switchView(name) {
  document.querySelectorAll('.view').forEach((el) => el.classList.remove('active'));
  document.querySelectorAll('.nav-tab').forEach((el) => el.classList.toggle('active', el.dataset.view === name));
  const target = document.getElementById(`view-${name}`);
  if (target) target.classList.add('active');
  if (name === 'portfolios') renderPortfolios();
  if (name === 'builder') renderBuilder();
  window.scrollTo({ top: 0, behavior: 'smooth' });
}

function toggleTheme() {
  const isLight = document.body.classList.toggle('light');
  localStorage.setItem('ds_theme', isLight ? 'light' : 'dark');
  document.getElementById('theme-btn').textContent = isLight ? '🌙' : '☀️';
  if (document.getElementById('view-portfolios').classList.contains('active')) renderPortfolios();
  if (document.getElementById('view-builder').classList.contains('active')) renderBuilder();
}

function setLang(lang) {
  curLang = lang;
  localStorage.setItem('ds_lang', lang);
  document.body.classList.toggle('el', lang === 'el');
  document.documentElement.lang = lang;
  document.getElementById('btn-en').classList.toggle('active', lang === 'en');
  document.getElementById('btn-el').classList.toggle('active', lang === 'el');
  if (DATA) renderAll();
}

/* ---------- Boot ---------- */
async function init() {
  if (localStorage.getItem('ds_theme') === 'light') {
    document.body.classList.add('light');
    document.getElementById('theme-btn').textContent = '🌙';
  }
  loadLLMSettings();
  document.body.classList.toggle('el', curLang === 'el');
  document.getElementById('btn-en').classList.toggle('active', curLang === 'en');
  document.getElementById('btn-el').classList.toggle('active', curLang === 'el');

  try {
    const resp = await fetch(`data/snapshot.json?t=${Date.now()}`);
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    DATA = await resp.json();
  } catch (err) {
    document.getElementById('ticker-strip').innerHTML = `<span class="dn">Failed to load data/snapshot.json (${esc(err.message)}). Run the pipeline or serve via HTTP.</span>`;
    return;
  }

  if (DATA.mode === 'seed') {
    const sb = document.getElementById('seed-banner');
    if (sb) sb.classList.add('show');
  }

  populateSectorFilter();
  renderAll();
}

/* ---------- Quick Global Search & Shortcuts ---------- */
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') { closeModal(); closeQuickSearch(); }
  if (e.key === '/' && !['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName)) {
    const qs = document.getElementById('quick-search');
    if (qs) { e.preventDefault(); qs.focus(); }
  }
});

function onQuickSearch() {
  const box = document.getElementById('quick-results');
  const q = (document.getElementById('quick-search')?.value || '').trim().toLowerCase();
  if (!q || !DATA) { box.classList.remove('open'); return; }
  const hits = (DATA.stocks || []).filter((s) => s.ticker.toLowerCase().includes(q) || s.name.toLowerCase().includes(q)).slice(0, 7);
  if (!hits.length) {
    box.innerHTML = `<div class="qr-item" style="color:var(--muted);cursor:default;">No matches</div>`;
  } else {
    box.innerHTML = hits.map((s) => `
      <div class="qr-item" onmousedown="openStock('${esc(s.ticker)}');document.getElementById('quick-search').value='';closeQuickSearch();">
        <div><strong>${esc(s.ticker)}</strong> <span style="color:var(--muted);font-size:0.74rem;">${esc(s.name)}</span></div>
        <span class="score-pill ${scoreClass(s.score)}">${s.score >= 0 ? '+' : ''}${s.score.toFixed(1)}</span>
      </div>
    `).join('');
  }
  box.classList.add('open');
}

function closeQuickSearch() {
  document.getElementById('quick-results')?.classList.remove('open');
}

function populateSectorFilter() {
  const sel = document.getElementById('f-sector');
  const sectors = [...new Set(DATA.stocks.map((s) => s.sector))].sort();
  sel.innerHTML = `<option value="ALL">All Sectors</option>` + sectors.map((s) => `<option value="${esc(s)}">${esc(s)}</option>`).join('');
}

function renderAll() {
  renderTicker();
  renderOverview();
  renderScreener();
  if (document.getElementById('view-portfolios').classList.contains('active')) renderPortfolios();
  if (document.getElementById('view-builder').classList.contains('active')) renderBuilder();
}

/* ---------- Ticker Strip ---------- */
function renderTicker() {
  const el = document.getElementById('ticker-strip');
  el.innerHTML = (DATA.benchmarks || []).map((b) => {
    const cls = (b.ret_1d || 0) >= 0 ? 'bg-up' : 'bg-dn';
    const val = b.kind === 'rate' ? fmt(b.price, 2, '%') : fmt(b.price, 2);
    return `<div class="tk-item"><span class="tk-name">${esc(b.name)}</span><span class="tk-val">${val}</span><span class="tk-chg ${cls}">${fmtPct(b.ret_1d)}</span></div>`;
  }).join('');
}

/* ---------- Overview ---------- */
function renderOverview() {
  const isEl = curLang === 'el';
  const stocks = DATA.stocks || [];
  document.getElementById('meta-updated').textContent = (DATA.updated_at || '').replace('T', ' ').replace('Z', ' UTC');
  document.getElementById('meta-count').textContent = stocks.length;
  document.getElementById('meta-engine').textContent = DATA.mode === 'seed' ? 'Seed Preview (Run Actions for live data)' : (DATA.llm_provider === 'none' ? 'Quant Heuristic (Add API key for LLM)' : `${DATA.llm_provider} (${DATA.llm_model})`);

  // Featured signal in hero overlay + animated flow diagram
  const top = stocks[0];
  if (top) {
    document.getElementById('feat-ticker').textContent = `${top.ticker} · ${top.name}`;
    const sc = document.getElementById('feat-score');
    sc.textContent = `${top.score >= 0 ? '+' : ''}${top.score.toFixed(1)} / 10`;
    sc.className = `alpha-score ${scoreClass(top.score)}`;
    document.getElementById('feat-label').textContent = `${isEl ? top.signal_el : top.signal_en} · ${isEl ? 'Κλικ για ανάλυση →' : 'Click to inspect →'}`;
    document.getElementById('featured-signal-box').onclick = () => openStock(top.ticker);

    const ft = document.getElementById('flow-ticker');
    if (ft) {
      ft.textContent = `${top.ticker} · ${top.name}`;
      const fsc = document.getElementById('flow-score');
      fsc.textContent = `${top.score >= 0 ? '+' : ''}${top.score.toFixed(1)} / 10`;
      fsc.className = `alpha-score ${scoreClass(top.score)}`;
      document.getElementById('flow-sig').textContent = isEl ? top.signal_el : top.signal_en;
      const rat = isEl ? top.rationale_el : top.rationale_en;
      document.getElementById('flow-rat').textContent = rat.length > 125 ? `${rat.slice(0, 125)}…` : rat;
      document.getElementById('flow-output-box').onclick = () => openStock(top.ticker);

      const sFmt = (v) => (v == null ? '—' : `${v >= 0 ? '+' : ''}${Number(v).toFixed(2)}`);
      document.getElementById('fl-news').textContent = `Sentiment ${sFmt(top.agents?.news?.sentiment)}`;
      document.getElementById('fl-fund').textContent = `Sentiment ${sFmt(top.agents?.fundamentals?.sentiment)}`;
      document.getElementById('fl-price').textContent = `Sentiment ${sFmt(top.agents?.price?.sentiment)}`;
      document.getElementById('fl-macro').textContent = `Regime: ${DATA.macro?.regime || 'Neutral'}`;
    }
  }
  document.getElementById('pipe-regime-tag').textContent = `${DATA.macro?.regime || 'Neutral'} Regime`;

  // KPIs
  const avgScore = stocks.length ? stocks.reduce((a, s) => a + s.score, 0) / stocks.length : 0;
  const bullish = stocks.filter((s) => s.score >= 2).length;
  const neutral = stocks.filter((s) => s.score > -2 && s.score < 2).length;
  const bearish = stocks.filter((s) => s.score <= -2).length;
  const bestPort = [...(DATA.portfolios || [])].sort((a, b) => (b.return_pct || 0) - (a.return_pct || 0))[0];
  const athexAvg = stocks.filter((s) => s.market === 'ATHEX');
  const athexScore = athexAvg.length ? athexAvg.reduce((a, s) => a + s.score, 0) / athexAvg.length : 0;
  const pct = (n) => (stocks.length ? (n / stocks.length) * 100 : 0).toFixed(1);

  document.getElementById('kpi-row').innerHTML = `
    <div class="card"><div class="kpi-label">${isEl ? 'Μέσο Sense Score' : 'Avg Sense Score'}</div><div class="kpi-val ${avgScore >= 0 ? 'up' : 'dn'}">${avgScore >= 0 ? '+' : ''}${avgScore.toFixed(2)}</div><div class="kpi-sub">${isEl ? 'Κλίμακα -10 έως +10 (screening)' : 'Scale -10 to +10 (screening)'}</div></div>
    <div class="card"><div class="kpi-label">${isEl ? 'Κατανομή Σημάτων' : 'Signal Breadth'}</div><div class="kpi-val">${bullish} <span style="font-size:0.9rem;color:var(--muted);">/ ${neutral} / ${bearish}</span></div><div class="dist-bar"><div class="dist-seg" style="width:${pct(bullish)}%;background:var(--pos);"></div><div class="dist-seg" style="width:${pct(neutral)}%;background:var(--neu);"></div><div class="dist-seg" style="width:${pct(bearish)}%;background:var(--neg);"></div></div></div>
    <div class="card"><div class="kpi-label">${isEl ? 'ATHEX Μέσο Score' : 'ATHEX Avg Score'}</div><div class="kpi-val ${athexScore >= 0 ? 'up' : 'dn'}">${athexScore >= 0 ? '+' : ''}${athexScore.toFixed(2)}</div><div class="kpi-sub">${athexAvg.length} ${isEl ? 'ελληνικές μετοχές' : 'Greek equities'}</div></div>
    <div class="card"><div class="kpi-label">${isEl ? 'Κορυφαίο Portfolio (1Y*)' : 'Best Portfolio (1Y*)'}</div><div class="kpi-val up">${bestPort ? fmtPct(bestPort.return_pct, 1) : '—'}</div><div class="kpi-sub">${bestPort ? esc(isEl ? bestPort.name_el : bestPort.name_en) : '—'}</div></div>
  `;

  // Macro banner
  const m = DATA.macro || {};
  const rCls = m.regime === 'Risk-On' ? 'bg-up' : (m.regime === 'Risk-Off' ? 'bg-dn' : 'bg-neu');
  const drivers = (isEl ? m.key_drivers_el : m.key_drivers_en) || [];
  document.getElementById('macro-banner').innerHTML = `
    <div class="regime-badge ${rCls}">${esc(m.regime || 'Neutral')}<div style="font-size:0.74rem;margin-top:2px;">${m.sentiment >= 0 ? '+' : ''}${fmt(m.sentiment, 2)}</div></div>
    <div>
      <p style="margin:0 0 8px;font-size:0.9rem;">${esc(isEl ? m.summary_el : m.summary_en)}</p>
      <div style="display:flex;flex-wrap:wrap;gap:6px;">${drivers.map((d) => `<span class="mkt-tag">${esc(d)}</span>`).join('')}</div>
    </div>
  `;

  renderHeatmap(curMarketHeatmap);

  const renderList = (arr, id) => {
    document.getElementById(id).innerHTML = arr.map((s) => `
      <div class="sig-row" onclick="openStock('${esc(s.ticker)}')">
        <div>
          <div class="sig-tk">${esc(s.ticker)} <span class="mkt-tag">${marketLabel(s.market)}</span></div>
          <div class="sig-nm">${esc(s.name)} · ${fmtPrice(s.metrics?.price, s.currency)} <span class="${(s.metrics?.ret_1d || 0) >= 0 ? 'up' : 'dn'}">${fmtPct(s.metrics?.ret_1d, 1)}</span></div>
        </div>
        <span class="score-pill ${scoreClass(s.score)}">${s.score >= 0 ? '+' : ''}${s.score.toFixed(1)} · ${esc(isEl ? s.signal_el : s.signal_en)}</span>
      </div>
    `).join('');
  };
  renderList(stocks.slice(0, 5), 'top-signals');
  renderList([...stocks].reverse().slice(0, 5), 'bot-signals');
}

function renderHeatmap(market, btn) {
  curMarketHeatmap = market;
  if (btn) {
    document.querySelectorAll('.hm-filter').forEach((b) => b.classList.remove('active'));
    btn.classList.add('active');
  }
  const list = (DATA.stocks || []).filter((s) => market === 'ALL' || s.market === market);
  document.getElementById('heatmap').innerHTML = list.map((s) => `
    <div class="hm-cell" style="background:${scoreColorBg(s.score)};" onclick="openStock('${esc(s.ticker)}')" title="${esc(s.name)}">
      <div class="hm-tk"><span>${esc(s.ticker)}</span><span style="font-size:0.65rem;opacity:0.8;">${s.market === 'GOLD_ETF' ? 'ETF' : s.market}</span></div>
      <div class="hm-sc">${s.score >= 0 ? '+' : ''}${s.score.toFixed(1)} / 10</div>
      <div class="hm-chg">1M: ${fmtPct(s.metrics?.ret_1m, 1)}</div>
    </div>
  `).join('');
}

/* ---------- Screener ---------- */
function getSortVal(s, key) {
  switch (key) {
    case 'ticker': return s.ticker;
    case 'price': return s.metrics?.price ?? -Infinity;
    case 'ret_1d': return s.metrics?.ret_1d ?? -Infinity;
    case 'ret_1m': return s.metrics?.ret_1m ?? -Infinity;
    case 'score': return s.score ?? -Infinity;
    case 'news': return s.agents?.news?.sentiment ?? -Infinity;
    case 'fund': return s.agents?.fundamentals?.sentiment ?? -Infinity;
    case 'price_s': return s.agents?.price?.sentiment ?? -Infinity;
    case 'sharpe': return s.metrics?.sharpe ?? -Infinity;
    case 'pe': return s.fundamentals?.pe_ratio ?? 99999;
    default: return s.score;
  }
}

function sortScreener(key) {
  if (sortState.key === key) sortState.dir *= -1;
  else sortState = { key, dir: key === 'ticker' ? 1 : -1 };
  renderScreener();
}

function renderScreener() {
  const isEl = curLang === 'el';
  const q = (document.getElementById('f-search').value || '').trim().toLowerCase();
  const mkt = document.getElementById('f-market').value;
  const sec = document.getElementById('f-sector').value;
  const sig = document.getElementById('f-signal').value;

  let rows = (DATA.stocks || []).filter((s) => {
    if (mkt !== 'ALL' && s.market !== mkt) return false;
    if (sec !== 'ALL' && s.sector !== sec) return false;
    if (sig !== 'ALL' && s.signal_en !== sig) return false;
    if (q && !s.ticker.toLowerCase().includes(q) && !s.name.toLowerCase().includes(q)) return false;
    return true;
  });

  rows.sort((a, b) => {
    const va = getSortVal(a, sortState.key);
    const vb = getSortVal(b, sortState.key);
    if (typeof va === 'string') return va.localeCompare(vb) * sortState.dir;
    return (va - vb) * sortState.dir;
  });

  const sentFmt = (v) => `<span class="${v > 0.1 ? 'up' : (v < -0.1 ? 'dn' : '')}">${v >= 0 ? '+' : ''}${fmt(v, 2)}</span>`;

  document.getElementById('screener-body').innerHTML = rows.map((s) => `
    <tr onclick="openStock('${esc(s.ticker)}')">
      <td><strong>${esc(s.ticker)}</strong> <span style="color:var(--muted);font-size:0.78rem;">${esc(s.name)}</span></td>
      <td><span class="mkt-tag">${marketLabel(s.market)}</span></td>
      <td class="num">${fmtPrice(s.metrics?.price, s.currency)}</td>
      <td class="num ${(s.metrics?.ret_1d || 0) >= 0 ? 'up' : 'dn'}">${fmtPct(s.metrics?.ret_1d)}</td>
      <td class="num ${(s.metrics?.ret_1m || 0) >= 0 ? 'up' : 'dn'}">${fmtPct(s.metrics?.ret_1m)}</td>
      <td class="num"><span class="score-pill ${scoreClass(s.score)}">${s.score >= 0 ? '+' : ''}${s.score.toFixed(1)}</span></td>
      <td>${esc(isEl ? s.signal_el : s.signal_en)}</td>
      <td class="num">${sentFmt(s.agents?.news?.sentiment ?? 0)}</td>
      <td class="num">${sentFmt(s.agents?.fundamentals?.sentiment ?? 0)}</td>
      <td class="num">${sentFmt(s.agents?.price?.sentiment ?? 0)}</td>
      <td class="num">${fmt(s.metrics?.sharpe, 2)}</td>
      <td class="num">${fmt(s.fundamentals?.pe_ratio, 1)}</td>
    </tr>
  `).join('') || `<tr><td colspan="12" style="text-align:center;color:var(--muted);padding:24px;">No matching assets.</td></tr>`;
}

/* ---------- Stock Detail Modal ---------- */
function openStock(ticker) {
  const s = (DATA.stocks || []).find((x) => x.ticker === ticker);
  if (!s) return;
  const isEl = curLang === 'el';
  const m = s.metrics || {};
  const f = s.fundamentals || {};

  document.getElementById('modal-content').innerHTML = `
    <div class="modal-top">
      <div>
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
          <h2 style="margin:0;">${esc(s.ticker)} — ${esc(s.name)}</h2>
          <span class="mkt-tag">${marketLabel(s.market)}</span>
          <span class="mkt-tag">${esc(s.sector)}</span>
        </div>
        <div style="margin-top:6px;font-size:1.15rem;font-weight:800;">
          ${fmtPrice(m.price, s.currency)}
          <span class="${(m.ret_1d || 0) >= 0 ? 'up' : 'dn'}" style="font-size:0.9rem;margin-left:8px;">1D ${fmtPct(m.ret_1d)}</span>
          <span class="${(m.ret_1m || 0) >= 0 ? 'up' : 'dn'}" style="font-size:0.9rem;margin-left:8px;">1M ${fmtPct(m.ret_1m)}</span>
          <span class="${(m.ret_1y || 0) >= 0 ? 'up' : 'dn'}" style="font-size:0.9rem;margin-left:8px;">1Y ${fmtPct(m.ret_1y)}</span>
        </div>
      </div>
      <div style="display:flex;align-items:center;gap:10px;">
        <span class="score-pill ${scoreClass(s.score)}" style="font-size:0.95rem;padding:6px 14px;">${s.score >= 0 ? '+' : ''}${s.score.toFixed(1)} · ${esc(isEl ? s.signal_el : s.signal_en)}</span>
        <button class="icon-btn" onclick="closeModal()">✕</button>
      </div>
    </div>

    <div class="card" style="border-left:4px solid var(--primary-bright);margin-bottom:14px;">
      <div class="sec-kicker">${isEl ? 'Σύνθεση Sense Engine (μόνο για screening)' : 'Sense Engine Synthesis (screening only)'}</div>
      <div class="gauge-track"><div class="gauge-pin" style="left:${((Math.max(-10, Math.min(10, s.score)) + 10) / 20) * 100}%;"></div></div>
      <div style="display:flex;justify-content:space-between;font-size:0.68rem;color:var(--muted);margin-bottom:8px;"><span>-10</span><span>0</span><span>+10</span></div>
      <p style="margin:0;font-size:0.9rem;">${esc(isEl ? s.rationale_el : s.rationale_en)}</p>
    </div>

    <div class="chart-box" style="height:210px;"><canvas id="modal-chart"></canvas></div>

    <div class="agent-tabs">
      <button class="agent-tab active" onclick="showAgentTab('${esc(s.ticker)}','news',this)">📰 News (${fmt(s.agents?.news?.sentiment, 2)})</button>
      <button class="agent-tab" onclick="showAgentTab('${esc(s.ticker)}','fundamentals',this)">📑 Fundamentals (${fmt(s.agents?.fundamentals?.sentiment, 2)})</button>
      <button class="agent-tab" onclick="showAgentTab('${esc(s.ticker)}','price',this)">📈 Price (${fmt(s.agents?.price?.sentiment, 2)})</button>
      <button class="agent-tab" onclick="showAgentTab('${esc(s.ticker)}','macro',this)">🌍 Macro (${fmt(s.agents?.macro?.sentiment, 2)})</button>
    </div>
    <div class="card" id="agent-tab-body" style="font-size:0.88rem;"></div>

    <div class="metric-grid">
      <div class="m-tile"><small>Volatility</small><strong>${fmt(m.volatility, 1, '%')}</strong></div>
      <div class="m-tile"><small>Sharpe</small><strong>${fmt(m.sharpe, 2)}</strong></div>
      <div class="m-tile"><small>Sortino</small><strong>${fmt(m.sortino, 2)}</strong></div>
      <div class="m-tile"><small>Max DD</small><strong class="dn">${fmt(m.max_drawdown, 1, '%')}</strong></div>
      <div class="m-tile"><small>Beta</small><strong>${fmt(m.beta, 2)}</strong></div>
      <div class="m-tile"><small>RSI (14)</small><strong>${fmt(m.rsi_14, 1)}</strong></div>
      <div class="m-tile"><small>P/E</small><strong>${fmt(f.pe_ratio, 1)}</strong></div>
      <div class="m-tile"><small>Rev Growth</small><strong>${f.revenue_growth != null ? fmtPct(f.revenue_growth * 100, 1) : '—'}</strong></div>
    </div>

    ${(s.news && s.news.length) ? `
      <h4 style="margin:18px 0 8px;">${isEl ? 'Πρόσφατες Ειδήσεις' : 'Recent Headlines'}</h4>
      <div>${s.news.map((n) => `<div class="news-item"><a href="${esc(n.link || '#')}" target="_blank" rel="noopener">${esc(n.title)}</a><small>${esc(n.publisher || '')} ${esc(n.date || '')}</small></div>`).join('')}</div>
    ` : ''}
  `;

  showAgentTab(s.ticker, 'news');
  document.getElementById('stock-modal').classList.add('open');

  // Price line chart
  if (modalChart) modalChart.destroy();
  const series = m.series || [];
  const ctx = document.getElementById('modal-chart').getContext('2d');
  const isUp = series.length > 1 ? series[series.length - 1].c >= series[0].c : true;
  modalChart = new Chart(ctx, {
    type: 'line',
    data: {
      labels: series.map((p) => p.d.slice(5)),
      datasets: [{
        data: series.map((p) => p.c),
        borderColor: isUp ? '#10b981' : '#ef4444',
        backgroundColor: isUp ? 'rgba(16,185,129,0.12)' : 'rgba(239,68,68,0.12)',
        fill: true, tension: 0.25, pointRadius: 0, borderWidth: 2,
      }],
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { ticks: { color: '#94a3b8', maxTicksLimit: 8 }, grid: { display: false } },
        y: { ticks: { color: '#94a3b8' }, grid: { color: 'rgba(148,163,184,0.12)' } },
      },
    },
  });
}

function showAgentTab(ticker, key, btn) {
  if (btn) {
    btn.parentElement.querySelectorAll('.agent-tab').forEach((b) => b.classList.remove('active'));
    btn.classList.add('active');
  }
  const s = (DATA.stocks || []).find((x) => x.ticker === ticker);
  const ag = s?.agents?.[key] || {};
  const isEl = curLang === 'el';
  document.getElementById('agent-tab-body').innerHTML = `
    <p style="margin:0;">${esc(isEl ? ag.summary_el : ag.summary_en)}</p>
    <div style="margin-top:8px;font-size:0.72rem;color:var(--muted);">Source: <strong>${esc(ag.source || 'quant-heuristic')}</strong></div>
  `;
}

function openFeaturedAgent(agentKey) {
  const top = (DATA?.stocks || [])[0];
  if (!top) return;
  openStock(top.ticker);
  const idxMap = { news: 0, fundamentals: 1, price: 2, macro: 3 };
  const btn = document.querySelectorAll('#modal-content .agent-tab')[idxMap[agentKey] || 0];
  showAgentTab(top.ticker, agentKey, btn);
}

function closeModal() {
  document.getElementById('stock-modal').classList.remove('open');
}

/* ---------- Indicative Portfolios ---------- */
function renderPortfolios() {
  const isEl = curLang === 'el';
  const ports = DATA.portfolios || [];
  if (!ports.length) return;
  if (!ports.find((p) => p.id === selectedPortId)) selectedPortId = ports[0].id;

  document.getElementById('port-cards').innerHTML = ports.map((p) => `
    <div class="card port-card ${p.id === selectedPortId ? 'selected' : ''}" onclick="selectedPortId='${p.id}';renderPortfolios();">
      <div class="sec-kicker">${p.id.toUpperCase()}</div>
      <h3 style="margin:2px 0 6px;">${esc(isEl ? p.name_el : p.name_en)}</h3>
      <p style="font-size:0.8rem;color:var(--muted);margin:0 0 12px;">${esc(isEl ? p.desc_el : p.desc_en)}</p>
      <div style="display:flex;gap:16px;font-size:0.82rem;">
        <div><small style="color:var(--muted);display:block;">1Y Return</small><strong class="${p.return_pct >= 0 ? 'up' : 'dn'}">${fmtPct(p.return_pct, 1)}</strong></div>
        <div><small style="color:var(--muted);display:block;">Sharpe</small><strong>${fmt(p.sharpe, 2)}</strong></div>
        <div><small style="color:var(--muted);display:block;">Max DD</small><strong class="dn">${fmt(p.max_drawdown, 1, '%')}</strong></div>
      </div>
    </div>
  `).join('');

  const active = ports.find((p) => p.id === selectedPortId);
  document.getElementById('port-chart-title').textContent = `${isEl ? active.name_el : active.name_en} — 1Y vs S&P 500 (=100)`;

  document.getElementById('port-holdings').innerHTML = (active.holdings || []).map((h) => `
    <div class="holding-bar" style="cursor:pointer;" onclick="openStock('${esc(h.ticker)}')">
      <strong style="width:92px;">${esc(h.ticker)}</strong>
      <div class="holding-track"><div class="holding-fill" style="width:${Math.min(100, h.weight * 4)}%;"></div></div>
      <span style="width:48px;text-align:right;font-variant-numeric:tabular-nums;">${h.weight.toFixed(1)}%</span>
    </div>
  `).join('');

  if (portChart) portChart.destroy();
  const curve = active.curve || [];
  const ctx = document.getElementById('port-chart').getContext('2d');
  const datasets = [{
    label: isEl ? active.name_el : active.name_en,
    data: curve.map((pt) => pt.v),
    borderColor: '#6366f1', backgroundColor: 'rgba(99,102,241,0.14)', fill: true, tension: 0.25, pointRadius: 0, borderWidth: 2.2,
  }];
  if (curve.some((pt) => pt.b != null)) {
    datasets.push({
      label: 'S&P 500', data: curve.map((pt) => pt.b),
      borderColor: '#94a3b8', borderDash: [5, 4], fill: false, tension: 0.25, pointRadius: 0, borderWidth: 1.6,
    });
  }
  portChart = new Chart(ctx, {
    type: 'line',
    data: { labels: curve.map((pt) => pt.d.slice(5)), datasets },
    options: {
      responsive: true, maintainAspectRatio: false,
      plugins: { legend: { labels: { color: '#94a3b8' } } },
      scales: {
        x: { ticks: { color: '#94a3b8', maxTicksLimit: 8 }, grid: { display: false } },
        y: { ticks: { color: '#94a3b8' }, grid: { color: 'rgba(148,163,184,0.12)' } },
      },
    },
  });
}

/* ---------- Portfolio Builder ---------- */
function renderBuilder() {
  const tickers = (DATA.stocks || []).map((s) => s.ticker);
  document.getElementById('builder-rows').innerHTML = builderRows.map((row, i) => `
    <div class="builder-row">
      <select class="select" onchange="builderRows[${i}].ticker=this.value;updateBuilderStats();">
        ${tickers.map((t) => `<option value="${esc(t)}" ${t === row.ticker ? 'selected' : ''}>${esc(t)}</option>`).join('')}
      </select>
      <input class="input" type="number" min="0" max="100" step="1" value="${row.weight}" oninput="builderRows[${i}].weight=Number(this.value)||0;updateBuilderStats();"/>
      <button class="icon-btn" onclick="builderRows.splice(${i},1);renderBuilder();">✕</button>
    </div>
  `).join('');
  updateBuilderStats();
}

function addBuilderRow() {
  const unused = (DATA.stocks || []).find((s) => !builderRows.some((r) => r.ticker === s.ticker));
  builderRows.push({ ticker: unused ? unused.ticker : (DATA.stocks[0]?.ticker || 'AAPL'), weight: 10 });
  renderBuilder();
}

function updateBuilderStats() {
  const total = builderRows.reduce((a, r) => a + (Number(r.weight) || 0), 0);
  const sumEl = document.getElementById('builder-sum');
  sumEl.textContent = `Total weight: ${total.toFixed(1)}% ${Math.abs(total - 100) > 0.1 ? '(auto-normalized in diagnostics)' : '✓'}`;

  let wScore = 0, wRet1Y = 0, wVol = 0, wSharpe = 0;
  const byMarket = { US: 0, ATHEX: 0, GOLD_ETF: 0 };
  for (const r of builderRows) {
    const w = total > 0 ? r.weight / total : 0;
    const s = (DATA.stocks || []).find((x) => x.ticker === r.ticker);
    if (!s) continue;
    wScore += w * (s.score || 0);
    wRet1Y += w * (s.metrics?.ret_1y || 0);
    wVol += w * (s.metrics?.volatility || 0);
    wSharpe += w * (s.metrics?.sharpe || 0);
    byMarket[s.market] = (byMarket[s.market] || 0) + w * 100;
  }

  document.getElementById('builder-kpis').innerHTML = `
    <div class="m-tile"><small>Weighted Sense Score</small><strong class="${wScore >= 0 ? 'up' : 'dn'}">${wScore >= 0 ? '+' : ''}${wScore.toFixed(2)} / 10</strong></div>
    <div class="m-tile"><small>Est. 1Y Return</small><strong class="${wRet1Y >= 0 ? 'up' : 'dn'}">${fmtPct(wRet1Y, 1)}</strong></div>
    <div class="m-tile"><small>Avg Volatility</small><strong>${fmt(wVol, 1, '%')}</strong></div>
    <div class="m-tile"><small>Avg Sharpe</small><strong>${fmt(wSharpe, 2)}</strong></div>
  `;

  if (builderChart) builderChart.destroy();
  const ctx = document.getElementById('builder-chart').getContext('2d');
  builderChart = new Chart(ctx, {
    type: 'doughnut',
    data: {
      labels: ['US', 'ATHEX', 'Gold / ETFs'],
      datasets: [{ data: [byMarket.US, byMarket.ATHEX, byMarket.GOLD_ETF], backgroundColor: ['#6366f1', '#38bdf8', '#f59e0b'], borderWidth: 0 }],
    },
    options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'right', labels: { color: '#94a3b8' } } } },
  });
}

function exportBuilderCSV() {
  const csv = 'ticker,weight\n' + builderRows.map((r) => `${r.ticker},${r.weight}`).join('\n');
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv' }));
  a.download = 'darkais-sense-portfolio.csv';
  a.click();
}

function importBuilderCSV(ev) {
  const file = ev.target.files?.[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    const lines = String(reader.result || '').trim().split(/\r?\n/).slice(1);
    const parsed = [];
    for (const ln of lines) {
      const [t, w] = ln.split(',').map((x) => x.trim());
      if (t && !Number.isNaN(Number(w))) parsed.push({ ticker: t.toUpperCase(), weight: Number(w) });
    }
    if (parsed.length) { builderRows = parsed; renderBuilder(); }
  };
  reader.readAsText(file);
}

/* ---------- SenseGPT Copilot (BYOK) ---------- */
function loadLLMSettings() {
  const prov = localStorage.getItem('ds_llm_provider') || 'gemini';
  const model = localStorage.getItem('ds_llm_model') || PROVIDER_DEFAULTS[prov].model;
  const key = localStorage.getItem('ds_llm_key') || '';
  document.getElementById('llm-provider').value = prov;
  document.getElementById('llm-model').value = model;
  document.getElementById('llm-key').value = key;
}

function onProviderChange() {
  const prov = document.getElementById('llm-provider').value;
  document.getElementById('llm-model').value = PROVIDER_DEFAULTS[prov].model;
  saveLLMSettings();
}

function saveLLMSettings() {
  localStorage.setItem('ds_llm_provider', document.getElementById('llm-provider').value);
  localStorage.setItem('ds_llm_model', document.getElementById('llm-model').value);
  localStorage.setItem('ds_llm_key', document.getElementById('llm-key').value);
}

function usePrompt(text) {
  document.getElementById('chat-input').value = text;
  sendChat();
}

function formatBotText(raw) {
  return esc(raw)
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/^\s*[-*]\s+(.+)$/gm, '• $1')
    .replace(/\n/g, '<br/>');
}

function appendMsg(role, text) {
  const box = document.getElementById('chat-msgs');
  const div = document.createElement('div');
  div.className = `msg ${role}`;
  if (role === 'bot') div.innerHTML = formatBotText(text);
  else div.textContent = text;
  box.appendChild(div);
  box.scrollTop = box.scrollHeight;
  return div;
}

function buildCompactContext() {
  const compactStocks = (DATA.stocks || []).map((s) => ({
    t: s.ticker, m: s.market, sec: s.sector, px: s.metrics?.price, cur: s.currency,
    r1d: s.metrics?.ret_1d, r1m: s.metrics?.ret_1m, r1y: s.metrics?.ret_1y,
    sc: s.score, sig: s.signal_en, sh: s.metrics?.sharpe, dd: s.metrics?.max_drawdown, pe: s.fundamentals?.pe_ratio,
    news: s.agents?.news?.sentiment, fund: s.agents?.fundamentals?.sentiment, price_ag: s.agents?.price?.sentiment,
    rat: s.rationale_en,
  }));
  return JSON.stringify({
    updated_at: DATA.updated_at,
    macro: { regime: DATA.macro?.regime, sentiment: DATA.macro?.sentiment, summary: DATA.macro?.summary_en },
    benchmarks: (DATA.benchmarks || []).map((b) => ({ name: b.name, px: b.price, r1d: b.ret_1d, r1m: b.ret_1m })),
    user_builder_portfolio: builderRows,
    stocks: compactStocks,
  });
}

async function sendChat() {
  const inp = document.getElementById('chat-input');
  const text = inp.value.trim();
  if (!text) return;
  inp.value = '';
  saveLLMSettings();

  appendMsg('user', text);
  const prov = document.getElementById('llm-provider').value;
  const model = document.getElementById('llm-model').value.trim();
  const key = document.getElementById('llm-key').value.trim();

  if (prov !== 'ollama' && !key) {
    appendMsg('bot', curLang === 'el'
      ? 'Για να απαντήσει το SenseGPT με LLM, βάλε ένα δωρεάν API key (Gemini ή Groq) στο αριστερό πλαίσιο ή επίλεξε Ollama (τοπικά). Μένει μόνο στον browser σου.'
      : 'To run SenseGPT, paste a free Gemini or Groq API key in the left panel (or pick local Ollama). Your key stays strictly in your browser.');
    return;
  }

  const thinking = appendMsg('bot', 'Thinking…');
  const sendBtn = document.getElementById('chat-send');
  sendBtn.disabled = true;

  const sysPrompt = `You are SenseGPT, the bilingual (English & Greek) AI equity copilot inside DarkAIs-Sense.
Answer concisely in the SAME language the user asks in. Use ONLY the grounded numbers from the JSON context below — never fabricate prices or metrics.
Always note briefly that this is educational/research analysis, not financial advice.

SNAPSHOT_CONTEXT:
${buildCompactContext()}`;

  chatHistory.push({ role: 'user', content: text });
  const messages = [{ role: 'system', content: sysPrompt }, ...chatHistory.slice(-8)];

  try {
    const headers = { 'Content-Type': 'application/json', Authorization: `Bearer ${key || 'ollama'}` };
    if (prov === 'openrouter') {
      headers['HTTP-Referer'] = location.href;
      headers['X-Title'] = 'DarkAIs-Sense';
    }
    const resp = await fetch(PROVIDER_DEFAULTS[prov].url, {
      method: 'POST',
      headers,
      body: JSON.stringify({ model, messages, temperature: 0.3, max_tokens: 900 }),
    });
    if (!resp.ok) {
      const errTxt = await resp.text();
      throw new Error(`HTTP ${resp.status}: ${errTxt.slice(0, 180)}`);
    }
    const out = await resp.json();
    const reply = out.choices?.[0]?.message?.content || '(empty reply)';
    thinking.innerHTML = formatBotText(reply);
    chatHistory.push({ role: 'assistant', content: reply });
  } catch (err) {
    thinking.textContent = `Error (${prov}): ${err.message}`;
  } finally {
    sendBtn.disabled = false;
  }
}

init();
