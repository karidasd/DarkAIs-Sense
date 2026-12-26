# DarkAIs-Sense — Multi-Agent Market Intelligence & SenseGPT

> **Predictive Investing with Generative AI — €0/month Open-Source Edition**  
> **Universe:** Top 20 US (S&P 500) • 12 ATHEX (Greece) • Gold, Silver & Core ETFs (36 assets total)  
> **Author:** [Dimitris Karydas (DarkAIs)](https://www.linkedin.com/in/dimitris-karydas-04638362/) • [Portfolio](https://karidasd.github.io/)

[![Live App](https://img.shields.io/badge/Live%20Dashboard-GitHub%20Pages-4f46e5?style=flat-square)](https://karidasd.github.io/DarkAIs-Sense/)
[![Languages](https://img.shields.io/badge/UI-EN%20%26%20%CE%95%CE%9B-38bdf8?style=flat-square)](https://karidasd.github.io/DarkAIs-Sense/)
[![Cost](https://img.shields.io/badge/Hosting-%E2%82%AC0%2Fmonth-10b981?style=flat-square)](https://karidasd.github.io/DarkAIs-Sense/)
[![License](https://img.shields.io/badge/License-MIT-f59e0b?style=flat-square)](LICENSE)
[![YouTube](https://img.shields.io/badge/YouTube-DarkAIs_Labs-FF0000?style=flat-square&logo=youtube&logoColor=white)](https://www.youtube.com/@DarkAIsLabs)
[![X](https://img.shields.io/badge/X-@darkaislabs-000000?style=flat-square&logo=x&logoColor=white)](https://x.com/darkaislabs)
[![Instagram](https://img.shields.io/badge/Instagram-@darkaislabs-E4405F?style=flat-square&logo=instagram&logoColor=white)](https://www.instagram.com/darkaislabs/)

![DarkAIs-Sense](docs/sense-hero.jpg)

---

## Transparency & Reliability (Τι εμπιστεύεσαι & τι όχι)

| Component | Reliability | Notes |
|---|---|---|
| **Prices, Returns (1D–1Y), RSI, SMA, Volatility, Sharpe, Sortino, Max DD, Beta** | ✅ Reliable | 100% deterministic Python/NumPy/Pandas on real Yahoo Finance (`yfinance`) data — not an LLM. (~15 min delay; some `.AT` tickers may occasionally miss fundamentals.) |
| **News & Macro Benchmarks (VIX, DXY, US10Y, Gold, ATHEX)** | ✅ Reliable | Real market series & official RSS feeds (Yahoo Finance, Fed, ECB, Reuters). |
| **Sense Score (`-10` to `+10`)** | ⚠️ Screening only | Without API key: simple transparent rule (momentum + P/E/growth + headline lexicon). With LLM key (Gemini/Groq): much smarter synthesis, reading headlines & key ratios — **not** full 10-K filings or Goldman Sachs reports. |
| **Indicative Portfolios (1Y curve)** | ⚠️ Not a forecast | v1 uses *today's* top-scoring assets evaluated over the *prior* 12 months (selection/look-ahead bias — not a strict walk-forward out-of-sample backtest). |

---

## Architecture (Inspired by MarketSenseAI 2.0)

Four specialized agents + deterministic Python quant engine + synthesis engine run on a **scheduled GitHub Actions batch** and publish `docs/data/snapshot.json` directly to **GitHub Pages**:

1. **News Agent** *(daily)* — Recent headlines & normalized sentiment (`-1.0` to `+1.0`).
2. **Fundamentals Agent** *(quarterly / full)* — Valuation & quality ratios (`P/E`, `P/B`, `ROE`, margins, growth).
3. **Price Dynamics Agent** *(daily)* — Strict Python/NumPy/Pandas metrics (`1D–1Y` returns, volatility, Sharpe, Sortino, max drawdown, beta, RSI-14, SMA50/200).
4. **Macro Agent** *(daily)* — S&P 500, Nasdaq 100, ATHEX General, Gold, DXY, US 10Y, VIX, EUR/USD + Fed/ECB RSS headlines → regime (`Risk-On` / `Neutral` / `Risk-Off`).
5. **Synthesis Engine** *(weekly / full)* — Explainable **`-10` to `+10`** composite Alpha Score, signal label & bilingual (EN/EL) rationale.
6. **SenseGPT Copilot (BYOK)** — Browser-side chat grounded in the latest snapshot + your custom Portfolio Builder holdings (supports **Gemini**, **Groq**, **OpenRouter**, **OpenAI**, and local **Ollama**; API key stays strictly in `localStorage`).

### Frontend Views (`docs/`)
- **Overview:** Hero with live pipeline diagram, KPI cards, Macro Pulse banner, interactive Universe Alpha Heatmap (US / ATHEX / Gold), Top/Bottom 5 signals.
- **AI Screener:** Multi-filter sortable table (market, sector, signal, search, agent sentiments, Sharpe, P/E).
- **Stock Detail Modal:** 90-day Chart.js price chart, synthesis rationale, 4-agent tabs, metrics & headlines.
- **Indicative Portfolios:** 3 backtested modes net of `0.1%` transaction cost — *Ranking Top 10*, *Sentiment & Fundamentals Tilt*, and *MPT Sharpe-Optimized* (`scipy.optimize`) vs S&P 500.
- **Portfolio Builder:** Custom allocation, weighted Sense Score/return/volatility/Sharpe, market doughnut chart, **CSV import/export**.
- **SenseGPT:** Bilingual BYOK AI copilot.

---

## Setup (3 Steps on GitHub)

1. **Enable GitHub Pages:** `Settings → Pages → Build and deployment → Deploy from a branch → main / /docs → Save`.
2. **Enable LLM narratives (optional — works without a key too!):** Add **one** free-tier API key under `Settings → Secrets and variables → Actions`:
   - `GEMINI_API_KEY` *(Google AI Studio — default `gemini-2.0-flash`)*
   - `GROQ_API_KEY` *(Groq — default `llama-3.3-70b-versatile`)*
   - `OPENROUTER_API_KEY` or `OPENAI_API_KEY`
3. **Run the first update:** `Actions → Update DarkAIs-Sense Signals → Run workflow`.

*(Optional: Without any API key, the pipeline runs in deterministic `quant-heuristic` mode using real Yahoo Finance prices, fundamentals & RSS headlines at €0.)*

---

## Local Run

```bash
python -m venv .venv
.venv\Scripts\activate   # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m pipeline.run_pipeline --mode full --no-llm
# Then serve docs/ locally:
python -m http.server 8000 --directory docs
```

## Disclaimer
**Educational & research purposes only.** Nothing in this repository constitutes financial, investment, or trading advice.
