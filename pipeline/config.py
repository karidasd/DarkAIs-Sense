"""Universe and runtime configuration for DarkAIs-Sense."""

from __future__ import annotations

import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT_DIR / "docs"
DATA_DIR = DOCS_DIR / "data"
SNAPSHOT_PATH = DATA_DIR / "snapshot.json"
HISTORY_PATH = DATA_DIR / "history.json"

# Market universe: 20 US (S&P 500) + 12 ATHEX (Greece) + 4 Gold/Commodities/ETFs = 36 assets
UNIVERSE: list[dict] = [
    # --- US Large Cap (S&P 500) ---
    {"ticker": "AAPL", "name": "Apple Inc.", "market": "US", "sector": "Technology", "currency": "USD"},
    {"ticker": "MSFT", "name": "Microsoft Corp.", "market": "US", "sector": "Technology", "currency": "USD"},
    {"ticker": "NVDA", "name": "NVIDIA Corp.", "market": "US", "sector": "Technology", "currency": "USD"},
    {"ticker": "AMZN", "name": "Amazon.com Inc.", "market": "US", "sector": "Consumer Discretionary", "currency": "USD"},
    {"ticker": "GOOGL", "name": "Alphabet Inc.", "market": "US", "sector": "Communication Services", "currency": "USD"},
    {"ticker": "META", "name": "Meta Platforms Inc.", "market": "US", "sector": "Communication Services", "currency": "USD"},
    {"ticker": "TSLA", "name": "Tesla Inc.", "market": "US", "sector": "Consumer Discretionary", "currency": "USD"},
    {"ticker": "BRK-B", "name": "Berkshire Hathaway", "market": "US", "sector": "Financials", "currency": "USD"},
    {"ticker": "AVGO", "name": "Broadcom Inc.", "market": "US", "sector": "Technology", "currency": "USD"},
    {"ticker": "JPM", "name": "JPMorgan Chase & Co.", "market": "US", "sector": "Financials", "currency": "USD"},
    {"ticker": "V", "name": "Visa Inc.", "market": "US", "sector": "Financials", "currency": "USD"},
    {"ticker": "LLY", "name": "Eli Lilly & Co.", "market": "US", "sector": "Healthcare", "currency": "USD"},
    {"ticker": "UNH", "name": "UnitedHealth Group", "market": "US", "sector": "Healthcare", "currency": "USD"},
    {"ticker": "XOM", "name": "Exxon Mobil Corp.", "market": "US", "sector": "Energy", "currency": "USD"},
    {"ticker": "MA", "name": "Mastercard Inc.", "market": "US", "sector": "Financials", "currency": "USD"},
    {"ticker": "COST", "name": "Costco Wholesale", "market": "US", "sector": "Consumer Staples", "currency": "USD"},
    {"ticker": "HD", "name": "Home Depot Inc.", "market": "US", "sector": "Consumer Discretionary", "currency": "USD"},
    {"ticker": "PG", "name": "Procter & Gamble", "market": "US", "sector": "Consumer Staples", "currency": "USD"},
    {"ticker": "JNJ", "name": "Johnson & Johnson", "market": "US", "sector": "Healthcare", "currency": "USD"},
    {"ticker": "NFLX", "name": "Netflix Inc.", "market": "US", "sector": "Communication Services", "currency": "USD"},
    # --- ATHEX (Greece) ---
    {"ticker": "EEE.AT", "name": "Coca-Cola HBC", "market": "ATHEX", "sector": "Consumer Staples", "currency": "EUR"},
    {"ticker": "ETE.AT", "name": "National Bank of Greece", "market": "ATHEX", "sector": "Financials", "currency": "EUR"},
    {"ticker": "EUROB.AT", "name": "Eurobank Holdings", "market": "ATHEX", "sector": "Financials", "currency": "EUR"},
    {"ticker": "ALPHA.AT", "name": "Alpha Services & Holdings", "market": "ATHEX", "sector": "Financials", "currency": "EUR"},
    {"ticker": "TPEIR.AT", "name": "Piraeus Financial", "market": "ATHEX", "sector": "Financials", "currency": "EUR"},
    {"ticker": "OPAP.AT", "name": "OPAP S.A.", "market": "ATHEX", "sector": "Consumer Discretionary", "currency": "EUR"},
    {"ticker": "HTO.AT", "name": "OTE Telecom", "market": "ATHEX", "sector": "Communication Services", "currency": "EUR"},
    {"ticker": "PPC.AT", "name": "Public Power Corp (DEI)", "market": "ATHEX", "sector": "Utilities", "currency": "EUR"},
    {"ticker": "METLEN.AT", "aliases": ["MYTIL.AT"], "name": "Metlen Energy & Metals", "market": "ATHEX", "sector": "Industrials", "currency": "EUR"},
    {"ticker": "BELA.AT", "name": "Jumbo S.A.", "market": "ATHEX", "sector": "Consumer Discretionary", "currency": "EUR"},
    {"ticker": "MOH.AT", "name": "Motor Oil Hellas", "market": "ATHEX", "sector": "Energy", "currency": "EUR"},
    {"ticker": "ELPE.AT", "name": "HELLENiQ ENERGY", "market": "ATHEX", "sector": "Energy", "currency": "EUR"},
    # --- Gold, Commodities & Core ETFs ---
    {"ticker": "GC=F", "name": "Gold Futures (XAU)", "market": "GOLD_ETF", "sector": "Precious Metals", "currency": "USD"},
    {"ticker": "SI=F", "name": "Silver Futures (XAG)", "market": "GOLD_ETF", "sector": "Precious Metals", "currency": "USD"},
    {"ticker": "SPY", "name": "SPDR S&P 500 ETF", "market": "GOLD_ETF", "sector": "Index ETF", "currency": "USD"},
    {"ticker": "QQQ", "name": "Invesco QQQ Trust", "market": "GOLD_ETF", "sector": "Index ETF", "currency": "USD"},
]

MACRO_BENCHMARKS: list[dict] = [
    {"id": "SP500", "ticker": "^GSPC", "name": "S&P 500", "kind": "index"},
    {"id": "NDX", "ticker": "^NDX", "name": "Nasdaq 100", "kind": "index"},
    {"id": "ATHEX", "ticker": "GD.AT", "aliases": ["^ATG"], "name": "ATHEX General", "kind": "index"},
    {"id": "GOLD", "ticker": "GC=F", "name": "Gold (USD/oz)", "kind": "commodity"},
    {"id": "DXY", "ticker": "DX-Y.NYB", "name": "US Dollar (DXY)", "kind": "fx"},
    {"id": "US10Y", "ticker": "^TNX", "name": "US 10Y Yield (%)", "kind": "rate"},
    {"id": "VIX", "ticker": "^VIX", "name": "CBOE VIX", "kind": "volatility"},
    {"id": "EURUSD", "ticker": "EURUSD=X", "name": "EUR / USD", "kind": "fx"},
]

# RSS feeds for the Macro Agent (zero API key required)
MACRO_RSS_FEEDS: list[str] = [
    "https://feeds.reuters.com/reuters/businessNews",
    "https://feeds.finance.yahoo.com/rss/2.0/headline?s=%5EGSPC&region=US&lang=en-US",
    "https://www.federalreserve.gov/feeds/press_monetary.xml",
    "https://www.ecb.europa.eu/rss/press.html",
]

# LLM defaults (auto-detected by available API key or LLM_PROVIDER env var)
DEFAULT_MODELS = {
    "gemini": os.getenv("LLM_MODEL", "gemini-2.0-flash"),
    "groq": os.getenv("LLM_MODEL", "llama-3.3-70b-versatile"),
    "openrouter": os.getenv("LLM_MODEL", "google/gemini-2.0-flash-001"),
    "openai": os.getenv("LLM_MODEL", "gpt-4o-mini"),
    "ollama": os.getenv("LLM_MODEL", "qwen2.5:7b"),
}

RISK_FREE_RATE = 0.042  # ~4.2% annualized
TX_COST_BPS = 0.001     # 0.1% transaction cost per rebalance (matches MarketSenseAI paper)
