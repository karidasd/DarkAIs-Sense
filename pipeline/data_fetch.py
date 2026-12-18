"""Market, fundamental, news, and macro data ingestion (zero-cost public sources)."""

from __future__ import annotations

import logging
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Any

import pandas as pd
import requests
import yfinance as yf

from .config import MACRO_RSS_FEEDS

log = logging.getLogger(__name__)
HTTP_HEADERS = {"User-Agent": "DarkAIs-Sense/1.0 (https://github.com/karidasd/DarkAIs-Sense)"}


def _safe_float(val: Any) -> float | None:
    try:
        if val is None or pd.isna(val):
            return None
        return float(val)
    except Exception:
        return None


def fetch_price_history(ticker: str, aliases: list[str] | None = None, period: str = "1y") -> tuple[str, pd.DataFrame]:
    """Fetch OHLCV history from Yahoo Finance, trying aliases if the primary fails."""
    candidates = [ticker] + (aliases or [])
    for sym in candidates:
        try:
            df = yf.Ticker(sym).history(period=period, auto_adjust=True)
            if df is not None and not df.empty and len(df) >= 5:
                df = df[["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Close"])
                df.index = pd.to_datetime(df.index).tz_localize(None)
                return sym, df
        except Exception as exc:
            log.debug("History fetch failed for %s: %s", sym, exc)
    return ticker, pd.DataFrame()


def fetch_fundamentals(symbol: str) -> dict[str, Any]:
    """Fetch compact fundamental snapshot via yfinance info (safe against missing keys)."""
    try:
        info = yf.Ticker(symbol).info or {}
    except Exception as exc:
        log.debug("Info fetch failed for %s: %s", symbol, exc)
        return {}

    return {
        "market_cap": _safe_float(info.get("marketCap")),
        "pe_ratio": _safe_float(info.get("trailingPE")),
        "forward_pe": _safe_float(info.get("forwardPE")),
        "pb_ratio": _safe_float(info.get("priceToBook")),
        "ps_ratio": _safe_float(info.get("priceToSalesTrailing12Months")),
        "ev_ebitda": _safe_float(info.get("enterpriseToEbitda")),
        "profit_margin": _safe_float(info.get("profitMargins")),
        "operating_margin": _safe_float(info.get("operatingMargins")),
        "roe": _safe_float(info.get("returnOnEquity")),
        "revenue_growth": _safe_float(info.get("revenueGrowth")),
        "earnings_growth": _safe_float(info.get("earningsGrowth")),
        "debt_to_equity": _safe_float(info.get("debtToEquity")),
        "free_cashflow": _safe_float(info.get("freeCashflow")),
        "dividend_yield": _safe_float(info.get("dividendYield")),
        "beta_reported": _safe_float(info.get("beta")),
        "fifty_two_week_high": _safe_float(info.get("fiftyTwoWeekHigh")),
        "fifty_two_week_low": _safe_float(info.get("fiftyTwoWeekLow")),
        "recommendation": info.get("recommendationKey"),
        "target_mean_price": _safe_float(info.get("targetMeanPrice")),
        "summary": (info.get("longBusinessSummary") or "")[:450],
    }


def fetch_ticker_news(symbol: str, limit: int = 8) -> list[dict[str, str]]:
    """Fetch latest headlines for a ticker using yfinance (with RSS fallback)."""
    items: list[dict[str, str]] = []
    try:
        raw = yf.Ticker(symbol).news or []
        for entry in raw[:limit]:
            content = entry.get("content") if isinstance(entry.get("content"), dict) else entry
            title = (content.get("title") or "").strip()
            if not title:
                continue
            pub_raw = content.get("pubDate") or entry.get("providerPublishTime")
            pub_str = ""
            if isinstance(pub_raw, (int, float)):
                pub_str = datetime.fromtimestamp(pub_raw, tz=timezone.utc).strftime("%Y-%m-%d")
            elif isinstance(pub_raw, str):
                pub_str = pub_raw[:10]
            provider = ""
            if isinstance(content.get("provider"), dict):
                provider = content["provider"].get("displayName", "")
            elif entry.get("publisher"):
                provider = str(entry["publisher"])
            link = ""
            if isinstance(content.get("canonicalUrl"), dict):
                link = content["canonicalUrl"].get("url", "")
            elif entry.get("link"):
                link = str(entry["link"])
            items.append({"title": title, "publisher": provider, "date": pub_str, "link": link})
    except Exception as exc:
        log.debug("News fetch failed for %s: %s", symbol, exc)

    if len(items) < 3:
        rss_url = f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={symbol}&region=US&lang=en-US"
        items.extend(_parse_rss(rss_url, limit=limit - len(items)))

    # Deduplicate by title
    seen: set[str] = set()
    unique: list[dict[str, str]] = []
    for it in items:
        key = it["title"].lower()
        if key not in seen:
            seen.add(key)
            unique.append(it)
    return unique[:limit]


def fetch_macro_headlines(limit: int = 16) -> list[dict[str, str]]:
    """Fetch macro & central bank headlines from public RSS feeds."""
    collected: list[dict[str, str]] = []
    for url in MACRO_RSS_FEEDS:
        collected.extend(_parse_rss(url, limit=6))
    seen: set[str] = set()
    unique: list[dict[str, str]] = []
    for it in collected:
        key = it["title"].lower()
        if key not in seen:
            seen.add(key)
            unique.append(it)
    return unique[:limit]


def _parse_rss(url: str, limit: int = 6) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    try:
        resp = requests.get(url, headers=HTTP_HEADERS, timeout=10)
        if resp.status_code != 200:
            return out
        root = ET.fromstring(resp.content)
        for item in root.findall(".//item")[:limit]:
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            pub = (item.findtext("pubDate") or "").strip()[:16]
            if title:
                out.append({"title": title, "publisher": "RSS", "date": pub, "link": link})
    except Exception:
        pass
    return out
