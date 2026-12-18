"""Deterministic quantitative metrics & indicative portfolio construction.

All arithmetic is executed strictly in Python/NumPy/Pandas — never delegated to an LLM.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from .config import RISK_FREE_RATE, TX_COST_BPS


def _r(val: float | None, ndigits: int = 2) -> float | None:
    if val is None or np.isnan(val) or np.isinf(val):
        return None
    return round(float(val), ndigits)


def compute_rsi(close: pd.Series, period: int = 14) -> float | None:
    if len(close) < period + 2:
        return None
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(period).mean()
    loss = (-delta.clip(upper=0)).rolling(period).mean()
    last_loss = loss.iloc[-1]
    last_gain = gain.iloc[-1]
    if pd.isna(last_loss) or pd.isna(last_gain):
        return None
    if last_loss == 0:
        return 100.0
    rs = last_gain / last_loss
    return float(100 - (100 / (1 + rs)))


def compute_price_metrics(df: pd.DataFrame, benchmark_close: pd.Series | None = None) -> dict[str, Any]:
    """Compute returns, volatility, Sharpe, Sortino, max drawdown, beta, RSI, SMA50/200."""
    close = df["Close"].dropna()
    if len(close) < 5:
        return {}

    last = float(close.iloc[-1])

    def pct_over(days: int) -> float | None:
        if len(close) <= days:
            return None
        prev = float(close.iloc[-days - 1])
        return ((last / prev) - 1.0) * 100.0 if prev != 0 else None

    rets = close.pct_change().dropna()
    ann_factor = 252.0
    ann_vol = float(rets.std() * np.sqrt(ann_factor) * 100.0) if len(rets) > 10 else None
    ann_ret = float(((1.0 + rets.mean()) ** ann_factor - 1.0)) if len(rets) > 10 else None

    sharpe = None
    if ann_vol and ann_vol > 0 and ann_ret is not None:
        sharpe = (ann_ret - RISK_FREE_RATE) / (ann_vol / 100.0)

    downside = rets[rets < 0]
    sortino = None
    if len(downside) > 5 and ann_ret is not None:
        down_std = float(downside.std() * np.sqrt(ann_factor))
        if down_std > 0:
            sortino = (ann_ret - RISK_FREE_RATE) / down_std

    cum = (1.0 + rets).cumprod()
    peak = cum.cummax()
    dd = (cum / peak) - 1.0
    max_dd = float(dd.min() * 100.0) if len(dd) > 0 else None

    beta = None
    if benchmark_close is not None and len(benchmark_close) > 30:
        b_rets = benchmark_close.pct_change().dropna()
        aligned = pd.concat([rets, b_rets], axis=1, join="inner").dropna()
        if len(aligned) > 20:
            cov = np.cov(aligned.iloc[:, 0], aligned.iloc[:, 1])[0, 1]
            var = np.var(aligned.iloc[:, 1], ddof=1)
            if var > 0:
                beta = float(cov / var)

    sma50 = float(close.rolling(50).mean().iloc[-1]) if len(close) >= 50 else None
    sma200 = float(close.rolling(200).mean().iloc[-1]) if len(close) >= 200 else None
    rsi14 = compute_rsi(close, 14)

    # Compact series for frontend chart (last ~90 trading days)
    tail = close.tail(90)
    series = [{"d": idx.strftime("%Y-%m-%d"), "c": round(float(val), 2)} for idx, val in tail.items()]

    return {
        "price": _r(last, 2),
        "ret_1d": _r(pct_over(1), 2),
        "ret_1w": _r(pct_over(5), 2),
        "ret_1m": _r(pct_over(21), 2),
        "ret_3m": _r(pct_over(63), 2),
        "ret_1y": _r(pct_over(min(252, len(close) - 1)), 2),
        "volatility": _r(ann_vol, 2),
        "sharpe": _r(sharpe, 2),
        "sortino": _r(sortino, 2),
        "max_drawdown": _r(max_dd, 2),
        "beta": _r(beta, 2),
        "rsi_14": _r(rsi14, 1),
        "sma_50": _r(sma50, 2),
        "sma_200": _r(sma200, 2),
        "above_sma50": bool(sma50 is not None and last > sma50),
        "above_sma200": bool(sma200 is not None and last > sma200),
        "series": series,
    }


def _simulate_equity_curve(
    weights: dict[str, float],
    close_map: dict[str, pd.Series],
    benchmark_close: pd.Series | None = None,
) -> dict[str, Any]:
    """Build a 1Y static/monthly-rebalanced equity curve net of 0.1% transaction cost."""
    valid = {t: w for t, w in weights.items() if t in close_map and w > 0}
    if not valid:
        return {"return_pct": 0.0, "sharpe": 0.0, "max_drawdown": 0.0, "volatility": 0.0, "curve": []}

    total_w = sum(valid.values())
    w_vec = {t: w / total_w for t, w in valid.items()}

    prices = pd.DataFrame({t: close_map[t] for t in w_vec}).ffill().dropna()
    if len(prices) < 20:
        return {"return_pct": 0.0, "sharpe": 0.0, "max_drawdown": 0.0, "volatility": 0.0, "curve": []}

    rets = prices.pct_change().dropna()
    w_arr = np.array([w_vec[t] for t in rets.columns])
    port_rets = pd.Series(rets.values @ w_arr, index=rets.index)

    # Deduct entry & modest periodic turnover cost (0.1% per month approximation)
    monthly_drag = TX_COST_BPS / 21.0
    port_rets_net = port_rets - monthly_drag

    equity = 100.0 * (1.0 + port_rets_net).cumprod()
    total_ret = float((equity.iloc[-1] / 100.0 - 1.0) * 100.0)
    ann_vol = float(port_rets_net.std() * np.sqrt(252) * 100.0)
    ann_ret = float((1.0 + port_rets_net.mean()) ** 252 - 1.0)
    sharpe = (ann_ret - RISK_FREE_RATE) / (ann_vol / 100.0) if ann_vol > 0 else 0.0
    dd = (equity / equity.cummax()) - 1.0
    max_dd = float(dd.min() * 100.0)

    # Downsample to weekly points for compact JSON
    bench_eq = None
    if benchmark_close is not None:
        b = benchmark_close.reindex(equity.index).ffill().bfill()
        if len(b) == len(equity) and b.iloc[0] > 0:
            bench_eq = 100.0 * (b / b.iloc[0])

    step = max(1, len(equity) // 60)
    curve = []
    for i in range(0, len(equity), step):
        pt = {"d": equity.index[i].strftime("%Y-%m-%d"), "v": round(float(equity.iloc[i]), 2)}
        if bench_eq is not None:
            pt["b"] = round(float(bench_eq.iloc[i]), 2)
        curve.append(pt)
    if curve and curve[-1]["d"] != equity.index[-1].strftime("%Y-%m-%d"):
        pt = {"d": equity.index[-1].strftime("%Y-%m-%d"), "v": round(float(equity.iloc[-1]), 2)}
        if bench_eq is not None:
            pt["b"] = round(float(bench_eq.iloc[-1]), 2)
        curve.append(pt)

    return {
        "return_pct": _r(total_ret, 2),
        "volatility": _r(ann_vol, 2),
        "sharpe": _r(sharpe, 2),
        "max_drawdown": _r(max_dd, 2),
        "curve": curve,
    }


def _optimize_sharpe_weights(tickers: list[str], close_map: dict[str, pd.Series], max_weight: float = 0.20) -> dict[str, float]:
    """Long-only max-Sharpe weights via scipy.optimize (with inverse-vol fallback)."""
    avail = [t for t in tickers if t in close_map]
    if not avail:
        return {}
    prices = pd.DataFrame({t: close_map[t] for t in avail}).ffill().dropna()
    if len(prices) < 30 or prices.shape[1] < 2:
        return {t: round(1.0 / len(avail), 4) for t in avail}

    rets = prices.pct_change().dropna()
    mu = rets.mean().values * 252.0
    cov = rets.cov().values * 252.0 + np.eye(len(avail)) * 1e-4
    n = len(avail)
    cap = max(max_weight, 1.0 / n + 0.01)

    try:
        from scipy.optimize import minimize

        def neg_sharpe(w: np.ndarray) -> float:
            ret = float(w @ mu)
            vol = float(np.sqrt(w @ cov @ w))
            return -(ret - RISK_FREE_RATE) / (vol + 1e-9)

        w0 = np.ones(n) / n
        bounds = [(0.02, cap)] * n
        cons = ({"type": "eq", "fun": lambda w: np.sum(w) - 1.0},)
        res = minimize(neg_sharpe, w0, method="SLSQP", bounds=bounds, constraints=cons)
        if res.success and np.all(np.isfinite(res.x)):
            w = np.clip(res.x, 0, cap)
            w = w / w.sum()
            return {t: round(float(val), 4) for t, val in zip(avail, w)}
    except Exception:
        pass

    # Inverse-volatility fallback
    vols = np.sqrt(np.diag(cov))
    inv = 1.0 / np.clip(vols, 1e-4, None)
    inv = inv / inv.sum()
    return {t: round(float(val), 4) for t, val in zip(avail, inv)}


def build_indicative_portfolios(
    stocks: list[dict[str, Any]],
    close_map: dict[str, pd.Series],
    benchmark_close: pd.Series | None = None,
) -> list[dict[str, Any]]:
    """Build 3 indicative portfolios matching MarketSenseAI: Ranking, Sentiment, Optimization."""
    if not stocks:
        return []

    by_score = sorted(stocks, key=lambda s: s.get("score", 0.0), reverse=True)
    top_rank = by_score[:10]
    w_rank = {s["ticker"]: round(1.0 / len(top_rank), 4) for s in top_rank}

    # Sentiment: top 10 combining news + fundamentals sentiment
    by_sent = sorted(
        stocks,
        key=lambda s: (
            s.get("agents", {}).get("news", {}).get("sentiment", 0.0) * 0.55
            + s.get("agents", {}).get("fundamentals", {}).get("sentiment", 0.0) * 0.45
        ),
        reverse=True,
    )
    top_sent = by_sent[:10]
    raw_s = {
        s["ticker"]: max(0.15, 1.0 + s.get("agents", {}).get("news", {}).get("sentiment", 0.0))
        for s in top_sent
    }
    sum_s = sum(raw_s.values())
    w_sent = {t: round(v / sum_s, 4) for t, v in raw_s.items()}

    # Optimization: MPT max-Sharpe across top 12 composite-score candidates
    opt_pool = [s["ticker"] for s in by_score[:12]]
    w_opt = _optimize_sharpe_weights(opt_pool, close_map, max_weight=0.18)

    configs = [
        {
            "id": "ranking",
            "name_en": "Sense Ranking Top 10",
            "name_el": "Κορυφαίες 10 (Ranking)",
            "desc_en": "Equal-weighted basket of the 10 highest-scoring assets across US, ATHEX & Gold (net of 0.1% tx cost).",
            "desc_el": "Ισοσταθμισμένο καλάθι των 10 κορυφαίων assets σε US, ATHEX & Χρυσό (με 0,1% κόστος συναλλαγών).",
            "weights": w_rank,
        },
        {
            "id": "sentiment",
            "name_en": "Sentiment & Fundamentals Tilt",
            "name_el": "Στάθμιση Sentiment & Θεμελιωδών",
            "desc_en": "Tilts toward assets with the strongest combined News & Fundamentals agent sentiment scores.",
            "desc_el": "Εστιάζει στα assets με το ισχυρότερο συνδυαστικό sentiment ειδήσεων και θεμελιωδών.",
            "weights": w_sent,
        },
        {
            "id": "optimization",
            "name_en": "MPT Sharpe-Optimized",
            "name_el": "Βελτιστοποίηση Sharpe (MPT)",
            "desc_en": "Modern Portfolio Theory max-Sharpe allocation across top 12 candidates (18% single-asset cap).",
            "desc_el": "Κατανομή μέγιστου Sharpe (MPT) στους 12 κορυφαίους υποψηφίους (ανώτατο όριο 18% ανά asset).",
            "weights": w_opt,
        },
    ]

    result = []
    for cfg in configs:
        sim = _simulate_equity_curve(cfg["weights"], close_map, benchmark_close)
        holdings = sorted(
            [{"ticker": t, "weight": round(w * 100.0, 2)} for t, w in cfg["weights"].items()],
            key=lambda x: x["weight"],
            reverse=True,
        )
        result.append({
            "id": cfg["id"],
            "name_en": cfg["name_en"],
            "name_el": cfg["name_el"],
            "desc_en": cfg["desc_en"],
            "desc_el": cfg["desc_el"],
            "holdings": holdings,
            **sim,
        })
    return result
