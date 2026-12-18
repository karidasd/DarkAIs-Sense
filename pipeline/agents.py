"""Five specialized agents inspired by MarketSenseAI 2.0:
1. News Agent (daily)
2. Fundamentals Agent (quarterly)
3. Price Dynamics Agent (daily)
4. Macro Agent (daily)
5. Synthesis Engine (weekly / full) -> composite score (-10 to +10) & bilingual rationale

Each agent works with an LLM when configured, and falls back cleanly to a
transparent quantitative/lexicon heuristic so the pipeline works even at €0 with no key.
"""

from __future__ import annotations

import json
from typing import Any

from .llm import LLMClient

POS_WORDS = {
    "beat", "beats", "surge", "surges", "rally", "rallies", "upgrade", "upgraded", "record",
    "growth", "strong", "profit", "profits", "gain", "gains", "bullish", "outperform", "raises",
    "boost", "expand", "dividend", "buyback", "breakout", "soars", "approval", "deal", "ai",
}
NEG_WORDS = {
    "miss", "misses", "drop", "drops", "fall", "falls", "downgrade", "downgraded", "lawsuit",
    "loss", "losses", "weak", "cut", "cuts", "bearish", "underperform", "slump", "plunge",
    "risk", "warning", "investigation", "probe", "recall", "layoffs", "tariff", "inflation",
    "decline", "debt", "default", "delay", "fine", "crash", "selloff",
}


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(val)))


def classify_signal(score: float) -> tuple[str, str]:
    if score >= 5.5:
        return "Strong Upward", "Ισχυρή Ανοδική"
    if score >= 2.0:
        return "Upward", "Ανοδική"
    if score > -2.0:
        return "Neutral", "Ουδέτερη"
    if score > -5.5:
        return "Downward", "Καθοδική"
    return "Strong Downward", "Ισχυρή Καθοδική"


# --- 1. Macro Agent ---
def run_macro_agent(llm: LLMClient, benchmarks: list[dict[str, Any]], headlines: list[dict[str, str]]) -> dict[str, Any]:
    vix = next((b.get("price") for b in benchmarks if b["id"] == "VIX"), None)
    sp_1m = next((b.get("ret_1m") for b in benchmarks if b["id"] == "SP500"), None)
    dxy_1m = next((b.get("ret_1m") for b in benchmarks if b["id"] == "DXY"), None)
    us10y = next((b.get("price") for b in benchmarks if b["id"] == "US10Y"), None)
    gold_1m = next((b.get("ret_1m") for b in benchmarks if b["id"] == "GOLD"), None)

    if llm.enabled:
        sys_p = (
            "You are the Macro Agent of DarkAIs-Sense. Analyze macro indicators and headlines. "
            "Return strict JSON with keys: regime ('Risk-On'|'Neutral'|'Risk-Off'), sentiment (float -1.0 to 1.0), "
            "summary_en (2-3 crisp sentences), summary_el (2-3 crisp Greek sentences), "
            "key_drivers_en (array of 3 short strings), key_drivers_el (array of 3 short Greek strings)."
        )
        usr_p = json.dumps({
            "benchmarks": [{k: b.get(k) for k in ("name", "price", "ret_1d", "ret_1m")} for b in benchmarks],
            "headlines": [h["title"] for h in headlines[:12]],
        })
        out = llm.complete_json(sys_p, usr_p, max_tokens=650)
        if out and "sentiment" in out:
            return {
                "regime": str(out.get("regime", "Neutral")),
                "sentiment": round(_clamp(out.get("sentiment", 0.0), -1.0, 1.0), 2),
                "summary_en": str(out.get("summary_en", "")),
                "summary_el": str(out.get("summary_el", "")),
                "key_drivers_en": list(out.get("key_drivers_en", []))[:4],
                "key_drivers_el": list(out.get("key_drivers_el", []))[:4],
                "source": llm.provider,
            }

    # Heuristic fallback
    s = 0.0
    if vix is not None:
        s += 0.35 if vix < 16 else (-0.45 if vix > 24 else 0.0)
    if sp_1m is not None:
        s += _clamp(sp_1m / 12.0, -0.4, 0.4)
    if dxy_1m is not None:
        s += _clamp(-dxy_1m / 10.0, -0.2, 0.2)
    s = round(_clamp(s, -1.0, 1.0), 2)
    regime = "Risk-On" if s >= 0.2 else ("Risk-Off" if s <= -0.2 else "Neutral")

    vix_txt = f"VIX at {vix:.1f}" if vix is not None else "VIX unavailable"
    y10_txt = f"US 10Y at {us10y:.2f}%" if us10y is not None else "US 10Y unavailable"
    g_txt = f"Gold {gold_1m:+.1f}% (1M)" if gold_1m is not None else "Gold flat"

    return {
        "regime": regime,
        "sentiment": s,
        "summary_en": f"Current macro backdrop reads as {regime} (score {s:+.2f}) with {vix_txt} and {y10_txt}. {g_txt}; monitor central bank policy guidance and equity breadth.",
        "summary_el": f"Το μακροοικονομικό περιβάλλον χαρακτηρίζεται ως {regime} (σκορ {s:+.2f}) με {vix_txt} και {y10_txt}. {g_txt}· παρακολουθήστε τις αποφάσεις κεντρικών τραπεζών και το εύρος της αγοράς.",
        "key_drivers_en": [vix_txt, y10_txt, g_txt],
        "key_drivers_el": [vix_txt, y10_txt, g_txt],
        "source": "quant-heuristic",
    }


# --- 2. News Agent (heuristic helper + LLM inside synthesis or standalone) ---
def _heuristic_news_sentiment(news: list[dict[str, str]]) -> float:
    if not news:
        return 0.0
    score = 0.0
    for item in news:
        words = set(w.strip(".,:;!?()[]'\"$%").lower() for w in item.get("title", "").split())
        pos = len(words & POS_WORDS)
        neg = len(words & NEG_WORDS)
        if pos or neg:
            score += (pos - neg) / (pos + neg)
    return round(_clamp(score / max(len(news), 1), -1.0, 1.0), 2)


# --- 3. Fundamentals Agent (heuristic helper) ---
def _heuristic_fundamentals_sentiment(f: dict[str, Any], market: str) -> float:
    if market == "GOLD_ETF" or not f:
        return 0.0
    s = 0.0
    pe = f.get("pe_ratio")
    if pe is not None and pe > 0:
        s += 0.25 if pe < 16 else (-0.25 if pe > 42 else 0.05)
    rg = f.get("revenue_growth")
    if rg is not None:
        s += _clamp(rg * 1.5, -0.35, 0.35)
    pm = f.get("profit_margin")
    if pm is not None:
        s += 0.2 if pm > 0.18 else (-0.2 if pm < 0.03 else 0.05)
    roe = f.get("roe")
    if roe is not None:
        s += 0.2 if roe > 0.18 else (-0.15 if roe < 0.05 else 0.05)
    return round(_clamp(s, -1.0, 1.0), 2)


# --- 4. Price Dynamics Agent (heuristic helper) ---
def _heuristic_price_sentiment(m: dict[str, Any]) -> float:
    if not m:
        return 0.0
    s = 0.0
    r1m = m.get("ret_1m")
    r3m = m.get("ret_3m")
    if r1m is not None:
        s += _clamp(r1m / 20.0, -0.35, 0.35)
    if r3m is not None:
        s += _clamp(r3m / 35.0, -0.3, 0.3)
    if m.get("above_sma50"):
        s += 0.15
    else:
        s -= 0.1
    if m.get("above_sma200"):
        s += 0.15
    else:
        s -= 0.1
    rsi = m.get("rsi_14")
    if rsi is not None:
        if rsi > 76:
            s -= 0.12  # mildly overbought
        elif rsi < 28:
            s += 0.10  # oversold bounce watch
    return round(_clamp(s, -1.0, 1.0), 2)


# --- 5. Combined Multi-Agent Analysis + Synthesis (1 efficient structured LLM call per asset) ---
def analyze_asset(
    llm: LLMClient,
    meta: dict[str, Any],
    metrics: dict[str, Any],
    fundamentals: dict[str, Any],
    news: list[dict[str, str]],
    macro: dict[str, Any],
    prev_asset: dict[str, Any] | None = None,
    mode: str = "full",
) -> dict[str, Any]:
    """Run all 4 agent perspectives + synthesis engine for one asset.

    Uses a single structured multi-agent LLM call (to keep free-tier token/RPM usage minimal)
    and respects the batch schedule: in 'daily' mode, reuses cached quarterly fundamentals
    summary when available.
    """
    ticker = meta["ticker"]
    market = meta["market"]

    h_news = _heuristic_news_sentiment(news)
    h_fund = _heuristic_fundamentals_sentiment(fundamentals, market)
    h_price = _heuristic_price_sentiment(metrics)
    macro_s = float(macro.get("sentiment", 0.0))

    prev_fund_agent = (prev_asset or {}).get("agents", {}).get("fundamentals")
    reuse_fund = mode == "daily" and prev_fund_agent and prev_fund_agent.get("source") not in (None, "quant-heuristic")

    if llm.enabled:
        sys_p = (
            "You are the DarkAIs-Sense 5-Agent Equity Intelligence Engine (News, Fundamentals, Price Dynamics, Macro, Synthesis). "
            "Never invent numbers — only reference the exact metrics provided. Educational research only, not financial advice. "
            "Return STRICT JSON with keys: "
            "news_sentiment (-1..1), news_en (1-2 sentences), news_el (1-2 Greek sentences), "
            "fund_sentiment (-1..1), fund_en (1-2 sentences), fund_el (1-2 Greek sentences), "
            "price_sentiment (-1..1), price_en (1-2 sentences), price_el (1-2 Greek sentences), "
            "composite_score (float -10.0 to 10.0), rationale_en (2-3 crisp sentences synthesizing all 4 agents), "
            "rationale_el (2-3 crisp Greek sentences)."
        )
        compact_metrics = {k: metrics.get(k) for k in ("price", "ret_1d", "ret_1m", "ret_3m", "ret_1y", "volatility", "sharpe", "max_drawdown", "beta", "rsi_14", "above_sma50", "above_sma200")}
        compact_fund = {k: fundamentals.get(k) for k in ("pe_ratio", "forward_pe", "pb_ratio", "profit_margin", "roe", "revenue_growth", "debt_to_equity", "dividend_yield")}
        usr_p = json.dumps({
            "asset": {"ticker": ticker, "name": meta["name"], "market": market, "sector": meta["sector"]},
            "price_metrics": compact_metrics,
            "fundamentals": compact_fund,
            "headlines": [h["title"] for h in news[:6]],
            "macro_regime": macro.get("regime"),
            "macro_sentiment": macro_s,
            "macro_summary": macro.get("summary_en", ""),
        })
        out = llm.complete_json(sys_p, usr_p, max_tokens=900)
        if out and "composite_score" in out:
            score = round(_clamp(out.get("composite_score", 0.0), -10.0, 10.0), 1)
            sig_en, sig_el = classify_signal(score)
            fund_agent = prev_fund_agent if reuse_fund else {
                "sentiment": round(_clamp(out.get("fund_sentiment", h_fund), -1.0, 1.0), 2),
                "summary_en": str(out.get("fund_en", "")),
                "summary_el": str(out.get("fund_el", "")),
                "source": llm.provider,
            }
            return {
                "score": score,
                "signal_en": sig_en,
                "signal_el": sig_el,
                "rationale_en": str(out.get("rationale_en", "")),
                "rationale_el": str(out.get("rationale_el", "")),
                "agents": {
                    "news": {
                        "sentiment": round(_clamp(out.get("news_sentiment", h_news), -1.0, 1.0), 2),
                        "summary_en": str(out.get("news_en", "")),
                        "summary_el": str(out.get("news_el", "")),
                        "source": llm.provider,
                    },
                    "fundamentals": fund_agent,
                    "price": {
                        "sentiment": round(_clamp(out.get("price_sentiment", h_price), -1.0, 1.0), 2),
                        "summary_en": str(out.get("price_en", "")),
                        "summary_el": str(out.get("price_el", "")),
                        "source": llm.provider,
                    },
                    "macro": {
                        "sentiment": macro_s,
                        "summary_en": macro.get("summary_en", ""),
                        "summary_el": macro.get("summary_el", ""),
                        "source": macro.get("source", llm.provider),
                    },
                },
            }

    # --- Deterministic quantitative heuristic fallback (no API key required) ---
    w_news, w_fund, w_price, w_macro = (0.30, 0.0, 0.45, 0.25) if market == "GOLD_ETF" else (0.25, 0.30, 0.30, 0.15)
    raw_score = (h_news * w_news + h_fund * w_fund + h_price * w_price + macro_s * w_macro) * 10.0
    score = round(_clamp(raw_score, -10.0, 10.0), 1)
    sig_en, sig_el = classify_signal(score)

    r1m = metrics.get("ret_1m")
    rsi = metrics.get("rsi_14")
    pe = fundamentals.get("pe_ratio")
    rg = fundamentals.get("revenue_growth")

    news_en = f"Analyzed {len(news)} recent headlines; lexicon tone is {'positive' if h_news > 0.1 else ('cautious' if h_news < -0.1 else 'balanced')} ({h_news:+.2f})."
    news_el = f"Αναλύθηκαν {len(news)} πρόσφατες ειδήσεις· ο τόνος είναι {'θετικός' if h_news > 0.1 else ('επιφυλακτικός' if h_news < -0.1 else 'ουδέτερος')} ({h_news:+.2f})."

    if market == "GOLD_ETF":
        fund_en = "Macro/commodity ETF — traditional corporate P/E multiples do not apply; evaluated via macro & price dynamics."
        fund_el = "Εμπόρευμα/ETF — δεν εφαρμόζονται εταιρικοί δείκτες P/E· αξιολογείται μέσω macro και δυναμικής τιμών."
    else:
        pe_s = f"P/E {pe:.1f}" if pe is not None else "P/E n/a"
        rg_s = f"rev growth {rg * 100:+.1f}%" if rg is not None else "rev growth n/a"
        fund_en = f"Valuation & quality snapshot: {pe_s}, {rg_s}. Quantitative fundamental score: {h_fund:+.2f}."
        fund_el = f"Εικόνα αποτίμησης & ποιότητας: {pe_s}, αύξηση εσόδων {rg * 100:+.1f}%." if rg is not None else f"Εικόνα αποτίμησης: {pe_s}. Σκορ θεμελιωδών: {h_fund:+.2f}."

    trend_en = "above" if metrics.get("above_sma200") else "below"
    trend_el = "πάνω" if metrics.get("above_sma200") else "κάτω"
    r1m_s = f"{r1m:+.1f}%" if r1m is not None else "n/a"
    rsi_s = f"{rsi:.1f}" if rsi is not None else "n/a"
    price_en = f"1M return {r1m_s}, RSI(14) at {rsi_s}, trading {trend_en} its 200-day moving average."
    price_el = f"Απόδοση 1Μ {r1m_s}, RSI(14) στο {rsi_s}, διαπραγμάτευση {trend_el} από τον κινητό μέσο 200 ημερών."

    rat_en = f"{meta['name']} ({ticker}) scores {score:+.1f}/10 ({sig_en}) in a {macro.get('regime', 'Neutral')} macro regime. Price momentum is {h_price:+.2f}, news tone {h_news:+.2f}, and fundamentals {h_fund:+.2f}. Add an LLM API key in GitHub Secrets for deep narrative analysis."
    rat_el = f"Το {meta['name']} ({ticker}) συγκεντρώνει σκορ {score:+.1f}/10 ({sig_el}) σε καθεστώς {macro.get('regime', 'Neutral')}. Δυναμική τιμής {h_price:+.2f}, ειδήσεις {h_news:+.2f}, θεμελιώδη {h_fund:+.2f}. Προσθέστε API key (Gemini/Groq/OpenRouter) στα GitHub Secrets για πλήρη ανάλυση LLM."

    return {
        "score": score,
        "signal_en": sig_en,
        "signal_el": sig_el,
        "rationale_en": rat_en,
        "rationale_el": rat_el,
        "agents": {
            "news": {"sentiment": h_news, "summary_en": news_en, "summary_el": news_el, "source": "quant-heuristic"},
            "fundamentals": {"sentiment": h_fund, "summary_en": fund_en, "summary_el": fund_el, "source": "quant-heuristic"},
            "price": {"sentiment": h_price, "summary_en": price_en, "summary_el": price_el, "source": "quant-heuristic"},
            "macro": {"sentiment": macro_s, "summary_en": macro.get("summary_en", ""), "summary_el": macro.get("summary_el", ""), "source": macro.get("source", "quant-heuristic")},
        },
    }
