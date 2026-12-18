"""CLI entrypoint to update DarkAIs-Sense snapshot.json."""

from __future__ import annotations

import argparse
import json
import logging
import time
from datetime import datetime, timezone
from typing import Any

import pandas as pd

from .agents import analyze_asset, run_macro_agent
from .config import DATA_DIR, HISTORY_PATH, MACRO_BENCHMARKS, SNAPSHOT_PATH, UNIVERSE
from .data_fetch import fetch_fundamentals, fetch_macro_headlines, fetch_price_history, fetch_ticker_news
from .llm import LLMClient
from .quant import build_indicative_portfolios, compute_price_metrics

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("darkais-sense")


def _load_json(path) -> dict[str, Any]:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def main() -> None:
    parser = argparse.ArgumentParser(description="Run DarkAIs-Sense multi-agent pipeline")
    parser.add_argument("--mode", choices=["daily", "weekly", "quarterly", "full"], default="full")
    parser.add_argument("--limit", type=int, default=0, help="Limit number of assets (0 = all)")
    parser.add_argument("--no-llm", action="store_true", help="Force deterministic heuristic mode (no API calls)")
    parser.add_argument("--sleep", type=float, default=0.8, help="Delay between LLM requests (seconds)")
    args = parser.parse_args()

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    prev_snapshot = _load_json(SNAPSHOT_PATH)
    prev_by_ticker = {s["ticker"]: s for s in prev_snapshot.get("stocks", [])}

    llm = LLMClient(enabled=not args.no_llm)
    log.info("Starting pipeline | mode=%s | llm_provider=%s | model=%s", args.mode, llm.provider, llm.model or "heuristic")

    # 1. Fetch macro benchmarks
    benchmarks: list[dict[str, Any]] = []
    sp500_close: pd.Series | None = None
    for bm in MACRO_BENCHMARKS:
        sym, df = fetch_price_history(bm["ticker"], bm.get("aliases"), period="1y")
        m = compute_price_metrics(df) if not df.empty else {}
        if bm["id"] == "SP500" and not df.empty:
            sp500_close = df["Close"]
        benchmarks.append({
            "id": bm["id"],
            "ticker": sym,
            "name": bm["name"],
            "kind": bm["kind"],
            "price": m.get("price"),
            "ret_1d": m.get("ret_1d"),
            "ret_1m": m.get("ret_1m"),
            "ret_3m": m.get("ret_3m"),
            "ret_1y": m.get("ret_1y"),
        })

    # 2. Macro Agent
    macro_headlines = fetch_macro_headlines(limit=16)
    macro = run_macro_agent(llm, benchmarks, macro_headlines)
    macro["headlines"] = macro_headlines[:8]
    log.info("Macro regime: %s (%.2f)", macro.get("regime"), macro.get("sentiment", 0.0))

    # 3. Assets loop
    universe = UNIVERSE[: args.limit] if args.limit > 0 else UNIVERSE
    stocks: list[dict[str, Any]] = []
    close_map: dict[str, pd.Series] = {}

    for i, meta in enumerate(universe, start=1):
        ticker = meta["ticker"]
        log.info("[%d/%d] Processing %s (%s)", i, len(universe), ticker, meta["market"])
        sym, df = fetch_price_history(ticker, meta.get("aliases"), period="1y")
        if df.empty:
            log.warning("Skipping %s — no price data", ticker)
            continue

        close_map[ticker] = df["Close"]
        metrics = compute_price_metrics(df, benchmark_close=sp500_close)

        prev_asset = prev_by_ticker.get(ticker)
        if args.mode == "daily" and prev_asset and prev_asset.get("fundamentals"):
            fundamentals = prev_asset["fundamentals"]
        else:
            fundamentals = fetch_fundamentals(sym) if meta["market"] != "GOLD_ETF" else {}

        news = fetch_ticker_news(sym, limit=6)
        analysis = analyze_asset(
            llm=llm,
            meta=meta,
            metrics=metrics,
            fundamentals=fundamentals,
            news=news,
            macro=macro,
            prev_asset=prev_asset,
            mode=args.mode,
        )

        # Keep existing compact score history
        score_hist = list((prev_asset or {}).get("score_history", []))
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        if not score_hist or score_hist[-1].get("d") != today:
            score_hist.append({"d": today, "s": analysis["score"]})
        else:
            score_hist[-1]["s"] = analysis["score"]
        score_hist = score_hist[-26:]  # ~6 months of weekly snapshots

        stocks.append({
            "ticker": ticker,
            "symbol_resolved": sym,
            "name": meta["name"],
            "market": meta["market"],
            "sector": meta["sector"],
            "currency": meta["currency"],
            **analysis,
            "metrics": metrics,
            "fundamentals": fundamentals,
            "news": news[:5],
            "score_history": score_hist,
        })

        if llm.enabled and args.sleep > 0:
            time.sleep(args.sleep)

    # Sort descending by composite score
    stocks.sort(key=lambda s: s.get("score", 0.0), reverse=True)

    # 4. Indicative Portfolios (Ranking, Sentiment, MPT Sharpe)
    portfolios = build_indicative_portfolios(stocks, close_map, benchmark_close=sp500_close)

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    snapshot = {
        "updated_at": now_iso,
        "mode": args.mode,
        "llm_provider": llm.provider,
        "llm_model": llm.model if llm.enabled else "quant-heuristic",
        "asset_count": len(stocks),
        "benchmarks": benchmarks,
        "macro": macro,
        "stocks": stocks,
        "portfolios": portfolios,
    }
    SNAPSHOT_PATH.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("Wrote %s (%d assets, %d portfolios)", SNAPSHOT_PATH, len(stocks), len(portfolios))

    # Append summary to lightweight history.json
    hist = _load_json(HISTORY_PATH)
    runs = list(hist.get("runs", []))
    runs.append({"date": now_iso[:10], "mode": args.mode, "regime": macro.get("regime"), "assets": len(stocks), "provider": llm.provider})
    HISTORY_PATH.write_text(json.dumps({"runs": runs[-90:]}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
