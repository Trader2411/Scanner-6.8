from __future__ import annotations

import math
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Patch, Wedge
import numpy as np
import pandas as pd
import streamlit as st
from streamlit_autorefresh import st_autorefresh
import yfinance as yf


# ============================================================
# Scanner 6.5
# Fokus: 3-12 Wochen Trendfolge / Swing Trading
# Optik bewusst nah an 6.4
# ============================================================

APP_NAME = "Scanner 6.8 FULL PRO"
APP_SUBTITLE = (
    "Fear & Greed, globale Aktien, Rohstoffe, Trend-Scanner für 3-12 Wochen, "
    "klare Top-Setups, Watchlist, Portfolio und einfache Darstellung"
)

DEFAULT_PERIOD = "1y"
DEFAULT_INTERVAL = "1d"
MIN_HISTORY_BARS = 220
MAX_WORKERS = min(12, max(4, (os.cpu_count() or 8)))
REQUEST_SLEEP_SECONDS = 0.01

DATA_DIR = "data"
WATCHLIST_FILE = os.path.join(DATA_DIR, "watchlist_scanner_6_8_full_pro.csv")
PORTFOLIO_FILE = os.path.join(DATA_DIR, "portfolio_scanner_6_8_full_pro.csv")

AUTO_REFRESH_MINUTES = 5
AUTO_REFRESH_MS = AUTO_REFRESH_MINUTES * 60 * 1000

st_autorefresh(interval=AUTO_REFRESH_MS, key="scanner68fullpro_refresh")


# ============================================================
# Streamlit Setup
# ============================================================

st.set_page_config(
    page_title=APP_NAME,
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
<style>
:root {
    --card-bg: linear-gradient(180deg, #0f172a 0%, #111827 100%);
    --card-border: rgba(100, 116, 139, 0.22);
    --card-text: #ffffff;
    --card-soft: #cbd5e1;
    --green: #16a34a;
    --yellow: #d97706;
    --red: #dc2626;
    --blue: #2563eb;
    --gray: #475569;
    --soft-blue: #eff6ff;
}

.block-container {
    padding-top: 1rem;
    padding-bottom: 2rem;
    max-width: 1420px;
}

.title-main {
    font-size: 2.2rem;
    font-weight: 800;
    margin-bottom: 0.15rem;
}

.title-sub {
    font-size: 0.98rem;
    color: #475569;
    margin-bottom: 1rem;
}

.dark-card {
    background: var(--card-bg);
    border: 1px solid var(--card-border);
    border-radius: 18px;
    padding: 1rem;
    margin-bottom: 0.9rem;
    color: var(--card-text);
    box-shadow: 0 6px 20px rgba(15, 23, 42, 0.10);
}

.metric-label {
    font-size: 0.8rem;
    color: var(--card-soft);
    margin-bottom: 0.18rem;
}

.metric-value {
    font-size: 1.18rem;
    font-weight: 800;
    color: #ffffff;
}

.asset-symbol {
    font-size: 1.45rem;
    font-weight: 800;
    line-height: 1.1;
    margin-bottom: 0.15rem;
}

.asset-name {
    font-size: 0.98rem;
    color: #e2e8f0;
    margin-bottom: 0.25rem;
}

.asset-line {
    font-size: 0.92rem;
    line-height: 1.55;
    color: #f8fafc;
}

.link-inline {
    color: #93c5fd !important;
    text-decoration: none !important;
    font-weight: 700;
}
.link-inline:hover {
    text-decoration: underline !important;
}

.badge-green, .badge-yellow, .badge-red, .badge-blue, .badge-gray {
    display: inline-block;
    border-radius: 999px;
    padding: 0.22rem 0.62rem;
    color: white;
    font-size: 0.74rem;
    font-weight: 800;
}
.badge-green { background: var(--green); }
.badge-yellow { background: var(--yellow); }
.badge-red { background: var(--red); }
.badge-blue { background: var(--blue); }
.badge-gray { background: var(--gray); }

.small-note {
    color: #64748b;
    font-size: 0.86rem;
}

.soft-box {
    background: #eff6ff;
    color: #1e3a8a;
    border-radius: 12px;
    padding: 0.8rem 0.9rem;
    margin-top: 0.6rem;
    margin-bottom: 0.6rem;
    border: 1px solid #dbeafe;
}

.reason-list {
    margin-top: 0.45rem;
    color: #cbd5e1;
    font-size: 0.84rem;
    line-height: 1.45;
}

.signal-title {
    font-size: 1.02rem;
    font-weight: 800;
    color: #f8fafc;
    margin-bottom: 0.2rem;
}
</style>
""",
    unsafe_allow_html=True,
)


# ============================================================
# Daten / Universen
# ============================================================

BASE_STOCK_META = {
    "AAPL": {"name": "Apple", "wkn": "865985", "sector": "Technologie"},
    "MSFT": {"name": "Microsoft", "wkn": "870747", "sector": "Technologie"},
    "NVDA": {"name": "NVIDIA", "wkn": "918422", "sector": "Technologie"},
    "AMZN": {"name": "Amazon", "wkn": "906866", "sector": "Konsum zyklisch"},
    "META": {"name": "Meta Platforms", "wkn": "A1JWVX", "sector": "Kommunikation"},
    "GOOGL": {"name": "Alphabet", "wkn": "A14Y6F", "sector": "Kommunikation"},
    "TSLA": {"name": "Tesla", "wkn": "A1CX3T", "sector": "Konsum zyklisch"},
    "AVGO": {"name": "Broadcom", "wkn": "A2JG9Z", "sector": "Technologie"},
    "AMD": {"name": "Advanced Micro Devices", "wkn": "863186", "sector": "Technologie"},
    "NFLX": {"name": "Netflix", "wkn": "552484", "sector": "Kommunikation"},
    "PLTR": {"name": "Palantir Technologies", "wkn": "A2QA4J", "sector": "Technologie"},
    "CRWD": {"name": "CrowdStrike", "wkn": "A2PK2R", "sector": "Technologie"},
    "PANW": {"name": "Palo Alto Networks", "wkn": "A1JZ0Q", "sector": "Technologie"},
    "ANET": {"name": "Arista Networks", "wkn": "A11099", "sector": "Technologie"},
    "LLY": {"name": "Eli Lilly", "wkn": "858560", "sector": "Gesundheit"},
    "JPM": {"name": "JPMorgan Chase", "wkn": "850628", "sector": "Finanzen"},
    "XOM": {"name": "Exxon Mobil", "wkn": "852549", "sector": "Energie"},
    "CAT": {"name": "Caterpillar", "wkn": "850598", "sector": "Industrie"},
    "DE": {"name": "Deere", "wkn": "850866", "sector": "Industrie"},
    "UBER": {"name": "Uber Technologies", "wkn": "A2PHHG", "sector": "Technologie"},
    "SHOP": {"name": "Shopify", "wkn": "A14TJP", "sector": "Technologie"},
    "ARM": {"name": "Arm Holdings", "wkn": "A3EUCD", "sector": "Technologie"},
    "ASML": {"name": "ASML ADR", "wkn": "A1J4U4", "sector": "Technologie"},
    "NOW": {"name": "ServiceNow", "wkn": "A1JX4P", "sector": "Technologie"},
    "SAP.DE": {"name": "SAP", "wkn": "716460", "sector": "Technologie"},
    "SIE.DE": {"name": "Siemens", "wkn": "723610", "sector": "Industrie"},
    "ALV.DE": {"name": "Allianz", "wkn": "840400", "sector": "Finanzen"},
    "MUV2.DE": {"name": "Munich Re", "wkn": "843002", "sector": "Finanzen"},
    "RHM.DE": {"name": "Rheinmetall", "wkn": "703000", "sector": "Industrie"},
    "AIR.PA": {"name": "Airbus", "wkn": "938914", "sector": "Industrie"},
    "MC.PA": {"name": "LVMH", "wkn": "853292", "sector": "Konsum defensiv"},
    "SU.PA": {"name": "Schneider Electric", "wkn": "860180", "sector": "Industrie"},
    "OR.PA": {"name": "L'Oreal", "wkn": "853888", "sector": "Konsum defensiv"},
    "SAN.PA": {"name": "Sanofi", "wkn": "920657", "sector": "Gesundheit"},
    "ASML.AS": {"name": "ASML", "wkn": "A1J4U4", "sector": "Technologie"},
    "ADS.DE": {"name": "adidas", "wkn": "A1EWWW", "sector": "Konsum zyklisch"},
    "DTE.DE": {"name": "Deutsche Telekom", "wkn": "555750", "sector": "Kommunikation"},
    "BAS.DE": {"name": "BASF", "wkn": "BASF11", "sector": "Materialien"},
    "IFX.DE": {"name": "Infineon", "wkn": "623100", "sector": "Technologie"},
    "1211.HK": {"name": "BYD Company", "wkn": "A0M4W9", "sector": "Konsum zyklisch"},
    "BYDDY": {"name": "BYD Company ADR", "wkn": "A0M4W9", "sector": "Konsum zyklisch"},
}

COMMODITIES = {
    "GC=F": {"name": "Gold", "wkn": "-", "sector": "Rohstoffe"},
    "SI=F": {"name": "Silber", "wkn": "-", "sector": "Rohstoffe"},
    "HG=F": {"name": "Kupfer", "wkn": "-", "sector": "Rohstoffe"},
    "PL=F": {"name": "Platin", "wkn": "-", "sector": "Rohstoffe"},
    "PA=F": {"name": "Palladium", "wkn": "-", "sector": "Rohstoffe"},
    "CL=F": {"name": "WTI Rohöl", "wkn": "-", "sector": "Rohstoffe"},
    "BZ=F": {"name": "Brent Rohöl", "wkn": "-", "sector": "Rohstoffe"},
    "NG=F": {"name": "Erdgas", "wkn": "-", "sector": "Rohstoffe"},
}

BENCHMARK_OPTIONS = {
    "Alle": "ACWI",
    "ACWI": "ACWI",
    "S&P 500": "^GSPC",
    "Nasdaq 100": "^NDX",
    "Dow Jones": "^DJI",
    "DAX": "^GDAXI",
    "Euro Stoxx 50": "^STOXX50E",
    "MSCI World Proxy": "URTH",
}

WATCHLIST_COLUMNS = ["Name", "Symbol", "WKN", "Notiz"]
PORTFOLIO_COLUMNS = ["Symbol", "Name", "WKN", "Kaufdatum", "Kaufkurs", "Stueck", "Notiz"]


@dataclass
class MarketRegime:
    symbol: str
    price: Optional[float]
    sma50: Optional[float]
    sma200: Optional[float]
    momentum_1m: Optional[float]
    label: str
    risk_mode: str
    allow_new_positions: bool


def ensure_data_dir() -> None:
    os.makedirs(DATA_DIR, exist_ok=True)


def safe_float(value) -> Optional[float]:
    try:
        if value is None or pd.isna(value):
            return None
        return float(value)
    except Exception:
        return None


def fmt(value, digits: int = 2, suffix: str = "") -> str:
    if value is None or pd.isna(value):
        return "-"
    return f"{float(value):.{digits}f}{suffix}"


def clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, float(value)))


@st.cache_data(show_spinner=False, ttl=3600)
def get_usd_eur_rate() -> float:
    try:
        fx = yf.Ticker("EURUSD=X").history(period="10d", interval="1d", auto_adjust=False)
        fx = normalize_hist(fx)
        close = series_from_df(fx, "Close")
        value = safe_float(close.iloc[-1]) if not close.empty else None
        return value if value and value > 0 else 1.0
    except Exception:
        return 1.0


def infer_currency_from_symbol(symbol: str) -> str:
    symbol = normalize_symbol(symbol)
    eur_suffixes = (".DE", ".PA", ".AS", ".BR", ".MC", ".MI", ".HE", ".VI")
    if symbol.endswith(eur_suffixes):
        return "EUR"
    if symbol.endswith((".SW", ".L", ".ST", ".CO", ".OL", ".HK")):
        return "LOCAL"
    return "USD"


def price_to_eur(price: Optional[float], symbol: str) -> Optional[float]:
    if price is None:
        return None
    currency = infer_currency_from_symbol(symbol)
    if currency == "EUR":
        return price
    if currency == "USD":
        fx = get_usd_eur_rate()
        return price / fx if fx else price
    return price


def elite_rule_engine(row: pd.Series | Dict) -> Tuple[str, Dict[str, bool]]:
    score = safe_float(row.get("Score"))
    mom3 = safe_float(row.get("Momentum 3M %"))
    mom6 = safe_float(row.get("Momentum 6M %"))
    rs_score = safe_float(row.get("RS Score"))
    breakout = safe_float(row.get("Breakout %"))
    trend_ok = bool(row.get("Trend OK"))

    checks = {
        "Score": score is not None and score >= 75,
        "Momentum 3M": mom3 is not None and mom3 >= 10,
        "Momentum 6M": mom6 is not None and mom6 >= 20,
        "RS Score": rs_score is not None and rs_score >= 60,
        "Trend": trend_ok,
        "Breakout": breakout is not None and breakout > -2,
    }
    passed = sum(checks.values())
    if passed == 6:
        return "GRÜN", checks
    if passed >= 4:
        return "GELB", checks
    return "ROT", checks


def enrich_scan_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    result = df.copy()
    ampeln = []
    details = []
    for _, row in result.iterrows():
        ampel, checks = elite_rule_engine(row)
        ampeln.append(ampel)
        details.append(checks)
    result["Ampel"] = ampeln
    result["Rule Details"] = details
    result["Elite Top Pick"] = result["Ampel"].eq("GRÜN")
    ampel_rank = {"GRÜN": 0, "GELB": 1, "ROT": 2}
    result["Ampel Rank"] = result["Ampel"].map(ampel_rank).fillna(9)
    return result


def get_elite_top_picks(df: pd.DataFrame, top_n: int = 5) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    enriched = enrich_scan_dataframe(df)
    elite = enriched[enriched["Ampel"] == "GRÜN"].sort_values(
        ["Score", "Swing Score"], ascending=False
    )
    if not elite.empty:
        return elite.head(top_n).copy()
    return enriched.sort_values(
        ["Ampel Rank", "Score", "Swing Score"], ascending=[True, False, False]
    ).head(top_n).copy()


def render_elite_alerts(df: pd.DataFrame) -> None:
    if df is None or df.empty or "Ampel" not in df.columns:
        return
    elite = df[df["Ampel"] == "GRÜN"]
    if elite.empty:
        return
    symbols = ", ".join(elite["Symbol"].head(5).astype(str).tolist())
    st.markdown(
        f'<div class="soft-box"><b>🚀 Elite Top Picks gefunden:</b> {symbols}</div>',
        unsafe_allow_html=True,
    )


def ampel_badge_text(ampel: str) -> str:
    if ampel == "GRÜN":
        return '<span class="badge-green">Ampel Grün</span>'
    if ampel == "GELB":
        return '<span class="badge-yellow">Ampel Gelb</span>'
    if ampel == "ROT":
        return '<span class="badge-red">Ampel Rot</span>'
    return '<span class="badge-gray">Ampel -</span>'


def to_series(data) -> pd.Series:
    if isinstance(data, pd.DataFrame):
        if data.shape[1] == 0:
            return pd.Series(dtype=float)
        return pd.to_numeric(data.iloc[:, 0], errors="coerce")
    return pd.to_numeric(data, errors="coerce")


def build_wkn_link(wkn: str) -> str:
    if not wkn or wkn == "-":
        return "#"
    return f"https://www.onvista.de/suche?searchValue={wkn}"


def build_symbol_link(symbol: str) -> str:
    if not symbol:
        return "#"
    return f"https://finance.yahoo.com/quote/{symbol}"


def signal_badge(text: str) -> str:
    if text == "Kaufen":
        return '<span class="badge-green">Kaufen</span>'
    if text == "Watchlist":
        return '<span class="badge-yellow">Watchlist</span>'
    if text == "Halten":
        return '<span class="badge-blue">Halten</span>'
    if text == "Verkaufen":
        return '<span class="badge-red">Verkaufen</span>'
    if text == "Gewinne prüfen":
        return '<span class="badge-yellow">Gewinne prüfen</span>'
    return '<span class="badge-gray">Neutral</span>'


def metric_card(label: str, value: str) -> None:
    st.markdown(
        f"""
<div class="dark-card">
    <div class="metric-label">{label}</div>
    <div class="metric-value">{value}</div>
</div>
""",
        unsafe_allow_html=True,
    )


def normalize_hist(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()

    result = df.copy()

    if isinstance(result.columns, pd.MultiIndex):
        result.columns = [c[0] if isinstance(c, tuple) else c for c in result.columns]

    rename_map = {}
    for col in result.columns:
        low = str(col).strip().lower()
        if low == "open":
            rename_map[col] = "Open"
        elif low == "high":
            rename_map[col] = "High"
        elif low == "low":
            rename_map[col] = "Low"
        elif low == "close":
            rename_map[col] = "Close"
        elif low == "adj close":
            rename_map[col] = "Adj Close"
        elif low == "volume":
            rename_map[col] = "Volume"

    result = result.rename(columns=rename_map).sort_index()
    keep_cols = [c for c in ["Open", "High", "Low", "Close", "Adj Close", "Volume"] if c in result.columns]
    result = result[keep_cols].copy()

    for col in keep_cols:
        result[col] = pd.to_numeric(result[col], errors="coerce")

    if "Close" not in result.columns:
        return pd.DataFrame()

    result = result.dropna(subset=["Close"])
    return result

def normalize_symbol(symbol: str) -> str:
    return str(symbol).strip().upper()


def parse_symbol_text(text: str) -> List[str]:
    if not text:
        return []
    raw = text.replace("\n", ",").replace(";", ",").split(",")
    symbols = []
    seen = set()
    for item in raw:
        sym = normalize_symbol(item)
        if sym and sym not in seen:
            seen.add(sym)
            symbols.append(sym)
    return symbols


def merge_universes(*maps: Dict[str, Dict[str, str]]) -> Dict[str, Dict[str, str]]:
    result: Dict[str, Dict[str, str]] = {}
    for m in maps:
        for symbol, meta in m.items():
            result[normalize_symbol(symbol)] = {
                "name": meta.get("name", symbol),
                "wkn": meta.get("wkn", "-"),
                "sector": meta.get("sector", "Unbekannt"),
            }
    return result


def get_meta_for_symbol(symbol: str, fallback_name: Optional[str] = None) -> Dict[str, str]:
    symbol = normalize_symbol(symbol)
    if symbol in BASE_STOCK_META:
        return BASE_STOCK_META[symbol]
    if symbol in COMMODITIES:
        return COMMODITIES[symbol]
    return {"name": fallback_name or symbol, "wkn": "-", "sector": "Unbekannt"}


@st.cache_data(show_spinner=False, ttl=3600)
def fetch_sp500_universe() -> Dict[str, Dict[str, str]]:
    result = {}
    try:
        tables = pd.read_html("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies")
        df = tables[0]
        for _, row in df.iterrows():
            symbol = normalize_symbol(str(row.get("Symbol", "")).replace(".", "-"))
            name = str(row.get("Security", symbol)).strip()
            sector = str(row.get("GICS Sector", "Unbekannt")).strip()
            if symbol:
                meta = get_meta_for_symbol(symbol, name)
                result[symbol] = {
                    "name": meta.get("name", name),
                    "wkn": meta.get("wkn", "-"),
                    "sector": meta.get("sector", sector),
                }
    except Exception:
        pass
    return result


@st.cache_data(show_spinner=False, ttl=3600)
def fetch_nasdaq100_universe() -> Dict[str, Dict[str, str]]:
    result = {}
    try:
        tables = pd.read_html("https://en.wikipedia.org/wiki/Nasdaq-100")
        df = None
        for t in tables:
            cols = [str(c).lower() for c in t.columns]
            if any("ticker" in c for c in cols) and any("company" in c or "name" in c for c in cols):
                df = t
                break
        if df is not None:
            ticker_col = next(c for c in df.columns if "ticker" in str(c).lower())
            name_col = next(c for c in df.columns if "company" in str(c).lower() or "name" in str(c).lower())
            sector_col = next((c for c in df.columns if "gics" in str(c).lower() or "sector" in str(c).lower()), None)
            for _, row in df.iterrows():
                symbol = normalize_symbol(str(row.get(ticker_col, "")).replace(".", "-"))
                name = str(row.get(name_col, symbol)).strip()
                sector = str(row.get(sector_col, "Unbekannt")).strip() if sector_col else "Unbekannt"
                if symbol:
                    meta = get_meta_for_symbol(symbol, name)
                    result[symbol] = {
                        "name": meta.get("name", name),
                        "wkn": meta.get("wkn", "-"),
                        "sector": meta.get("sector", sector),
                    }
    except Exception:
        pass
    return result


@st.cache_data(show_spinner=False, ttl=3600)
def fetch_dax_universe() -> Dict[str, Dict[str, str]]:
    result = {}
    try:
        tables = pd.read_html("https://en.wikipedia.org/wiki/DAX")
        df = None
        for t in tables:
            cols = [str(c).lower() for c in t.columns]
            if any("ticker" in c or "symbol" in c for c in cols) and any("company" in c or "name" in c for c in cols):
                df = t
                break
        if df is not None:
            sym_col = next(c for c in df.columns if "ticker" in str(c).lower() or "symbol" in str(c).lower())
            name_col = next(c for c in df.columns if "company" in str(c).lower() or "name" in str(c).lower())
            sector_col = next((c for c in df.columns if "sector" in str(c).lower() or "industry" in str(c).lower()), None)
            for _, row in df.iterrows():
                symbol = normalize_symbol(str(row.get(sym_col, "")))
                if symbol and "." not in symbol:
                    symbol = f"{symbol}.DE"
                name = str(row.get(name_col, symbol)).strip()
                sector = str(row.get(sector_col, "Unbekannt")).strip() if sector_col else "Unbekannt"
                if symbol:
                    meta = get_meta_for_symbol(symbol, name)
                    result[symbol] = {
                        "name": meta.get("name", name),
                        "wkn": meta.get("wkn", "-"),
                        "sector": meta.get("sector", sector),
                    }
    except Exception:
        pass
    return result


def apply_suffix_if_missing(symbol: str, suffix: str) -> str:
    symbol = normalize_symbol(symbol).replace("/", "-")
    if not symbol:
        return ""
    if symbol.startswith("^") or "=" in symbol or "." in symbol:
        return symbol
    return f"{symbol}{suffix}" if suffix else symbol


def guess_europe_suffix(row: pd.Series, default_suffix: str = "") -> str:
    joined = " ".join(str(row.get(col, "")) for col in row.index).lower()
    mapping = [
        ("germany", ".DE"), ("france", ".PA"), ("netherlands", ".AS"), ("belgium", ".BR"),
        ("spain", ".MC"), ("italy", ".MI"), ("switzerland", ".SW"), ("sweden", ".ST"),
        ("denmark", ".CO"), ("finland", ".HE"), ("norway", ".OL"), ("austria", ".VI"),
    ]
    for key, suffix in mapping:
        if key in joined:
            return suffix
    return default_suffix


@st.cache_data(show_spinner=False, ttl=3600)
def fetch_stoxx600_universe() -> Dict[str, Dict[str, str]]:
    result = {}
    try:
        tables = pd.read_html("https://en.wikipedia.org/wiki/STOXX_Europe_600")
        df = None
        for t in tables:
            cols = [str(c).lower() for c in t.columns]
            if any("ticker" in c or "symbol" in c for c in cols) and any("company" in c or "name" in c for c in cols):
                df = t
                break
        if df is not None:
            sym_col = next(c for c in df.columns if "ticker" in str(c).lower() or "symbol" in str(c).lower())
            name_col = next(c for c in df.columns if "company" in str(c).lower() or "name" in str(c).lower())
            sector_col = next((c for c in df.columns if "sector" in str(c).lower() or "industry" in str(c).lower()), None)
            for _, row in df.iterrows():
                suffix = guess_europe_suffix(row)
                symbol = apply_suffix_if_missing(str(row.get(sym_col, "")).replace(".", "-"), suffix)
                name = str(row.get(name_col, symbol)).strip()
                sector = str(row.get(sector_col, "Unbekannt")).strip() if sector_col else "Unbekannt"
                if symbol:
                    meta = get_meta_for_symbol(symbol, name)
                    result[symbol] = {
                        "name": meta.get("name", name),
                        "wkn": meta.get("wkn", "-"),
                        "sector": meta.get("sector", sector),
                    }
    except Exception:
        pass
    return result


@st.cache_data(show_spinner=False, ttl=3600)
def fetch_ftse100_universe() -> Dict[str, Dict[str, str]]:
    result = {}
    try:
        tables = pd.read_html("https://en.wikipedia.org/wiki/FTSE_100_Index")
        df = None
        for t in tables:
            cols = [str(c).lower() for c in t.columns]
            if any("ticker" in c or "epic" in c for c in cols) and any("company" in c or "name" in c for c in cols):
                df = t
                break
        if df is not None:
            sym_col = next(c for c in df.columns if "ticker" in str(c).lower() or "epic" in str(c).lower())
            name_col = next(c for c in df.columns if "company" in str(c).lower() or "name" in str(c).lower())
            sector_col = next((c for c in df.columns if "sector" in str(c).lower() or "industry" in str(c).lower()), None)
            for _, row in df.iterrows():
                symbol = apply_suffix_if_missing(str(row.get(sym_col, "")).replace(".", "-"), ".L")
                name = str(row.get(name_col, symbol)).strip()
                sector = str(row.get(sector_col, "Unbekannt")).strip() if sector_col else "Unbekannt"
                if symbol:
                    meta = get_meta_for_symbol(symbol, name)
                    result[symbol] = {
                        "name": meta.get("name", name),
                        "wkn": meta.get("wkn", "-"),
                        "sector": meta.get("sector", sector),
                    }
    except Exception:
        pass
    return result


def fetch_global_stock_universe() -> Dict[str, Dict[str, str]]:
    merged = merge_universes(
        fetch_sp500_universe(),
        fetch_nasdaq100_universe(),
        fetch_stoxx600_universe(),
        fetch_ftse100_universe(),
        fetch_dax_universe(),
        BASE_STOCK_META,
    )
    return merged if merged else merge_universes(BASE_STOCK_META)


def build_selected_universe(universe_mode: str, watchlist_text: str) -> Dict[str, Dict[str, str]]:
    manual_watch = parse_symbol_text(watchlist_text)
    if universe_mode == "Klein: Basis-Aktien":
        return merge_universes(BASE_STOCK_META)
    if universe_mode == "Klein: Basis-Aktien + Rohstoffe":
        return merge_universes(BASE_STOCK_META, COMMODITIES)
    if universe_mode == "Groß: Globale Aktien":
        return fetch_global_stock_universe()
    if universe_mode == "Groß: Globale Aktien + Rohstoffe":
        return merge_universes(fetch_global_stock_universe(), COMMODITIES)
    if universe_mode == "Watchlist":
        return {sym: get_meta_for_symbol(sym, sym) for sym in manual_watch} if manual_watch else {}
    return merge_universes(BASE_STOCK_META, COMMODITIES)


@st.cache_data(show_spinner=False, ttl=600)
def load_history(symbol: str, period: str = DEFAULT_PERIOD, interval: str = DEFAULT_INTERVAL) -> pd.DataFrame:
    try:
        df = yf.download(
            tickers=symbol,
            period=period,
            interval=interval,
            auto_adjust=False,
            progress=False,
            threads=False,
        )
        return normalize_hist(df)
    except Exception:
        return pd.DataFrame()


def series_from_df(df: pd.DataFrame, column: str) -> pd.Series:
    if df is None or df.empty or column not in df.columns:
        return pd.Series(dtype=float)
    return to_series(df[column]).dropna()

def calc_sma(close: pd.Series, window: int) -> Optional[float]:
    s = to_series(close).dropna()
    if len(s) < window:
        return None
    return safe_float(s.rolling(window).mean().iloc[-1])


def calc_ema(close: pd.Series, window: int) -> Optional[float]:
    s = to_series(close).dropna()
    if len(s) < window:
        return None
    return safe_float(s.ewm(span=window, adjust=False).mean().iloc[-1])


def calc_momentum_pct(close: pd.Series, lookback: int) -> Optional[float]:
    s = to_series(close).dropna()
    if len(s) <= lookback:
        return None
    start = float(s.iloc[-lookback - 1])
    end = float(s.iloc[-1])
    if start == 0:
        return None
    return float(((end / start) - 1.0) * 100.0)


def calc_rsi(close: pd.Series, window: int = 14) -> Optional[float]:
    s = to_series(close).dropna()
    if len(s) < window + 1:
        return None
    delta = s.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / window, min_periods=window, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / window, min_periods=window, adjust=False).mean()
    loss_last = avg_loss.iloc[-1]
    if pd.isna(loss_last) or loss_last == 0:
        return 100.0
    rs = avg_gain.iloc[-1] / loss_last
    return safe_float(100 - (100 / (1 + rs)))


def calc_macd(close: pd.Series) -> Tuple[Optional[float], Optional[float], Optional[float]]:
    s = to_series(close).dropna()
    if len(s) < 35:
        return None, None, None
    ema12 = s.ewm(span=12, adjust=False).mean()
    ema26 = s.ewm(span=26, adjust=False).mean()
    macd_line = ema12 - ema26
    signal = macd_line.ewm(span=9, adjust=False).mean()
    hist = macd_line - signal
    return safe_float(macd_line.iloc[-1]), safe_float(signal.iloc[-1]), safe_float(hist.iloc[-1])


def calc_atr(df: pd.DataFrame, window: int = 14) -> Optional[float]:
    if df is None or df.empty or len(df) < window + 1:
        return None
    high = series_from_df(df, "High")
    low = series_from_df(df, "Low")
    close = series_from_df(df, "Close")
    if high.empty or low.empty or close.empty:
        return None
    prev_close = close.shift(1)
    tr = pd.concat(
        [(high - low).abs(), (high - prev_close).abs(), (low - prev_close).abs()],
        axis=1,
    ).max(axis=1)
    return safe_float(tr.rolling(window).mean().iloc[-1])


def calc_relative_strength(stock_close: pd.Series, bench_close: pd.Series, lookback: int = 63) -> Optional[float]:
    s = to_series(stock_close).rename("s")
    b = to_series(bench_close).rename("b")
    df = pd.concat([s, b], axis=1, join="inner").dropna()
    if len(df) <= lookback:
        return None
    s1 = df["s"].iloc[-lookback]
    s2 = df["s"].iloc[-1]
    b1 = df["b"].iloc[-lookback]
    b2 = df["b"].iloc[-1]
    if min(s1, s2, b1, b2) <= 0:
        return None
    diff = ((s2 / s1) - 1) - ((b2 / b1) - 1)
    return clamp(50 + diff * 250, 0, 100)


def calc_distance_to_52w_high(close: pd.Series) -> Optional[float]:
    s = to_series(close).dropna()
    if len(s) < 200:
        return None
    current = s.iloc[-1]
    high_52w = s.tail(252).max()
    if pd.isna(current) or pd.isna(high_52w) or high_52w == 0:
        return None
    return float(((current / high_52w) - 1.0) * 100.0)


def calc_volume_factor(df: pd.DataFrame, window: int = 20) -> Optional[float]:
    vol = series_from_df(df, "Volume")
    if len(vol) < window + 1:
        return None
    latest = vol.iloc[-1]
    avg = vol.tail(window).mean()
    if pd.isna(latest) or pd.isna(avg) or avg == 0:
        return None
    return float(latest / avg)


def calc_avg_dollar_volume(df: pd.DataFrame, window: int = 20) -> Optional[float]:
    close = series_from_df(df, "Close")
    volume = series_from_df(df, "Volume")
    if close.empty or volume.empty:
        return None
    joined = pd.concat([close.rename("c"), volume.rename("v")], axis=1).dropna()
    if len(joined) < window:
        return None
    return safe_float((joined["c"] * joined["v"]).tail(window).mean())


def calc_breakout_strength(close: pd.Series, lookback: int = 50) -> Optional[float]:
    s = to_series(close).dropna()
    if len(s) < lookback + 1:
        return None
    current = s.iloc[-1]
    prior_high = s.iloc[-lookback:-1].max()
    if pd.isna(current) or pd.isna(prior_high) or prior_high == 0:
        return None
    return float(((current / prior_high) - 1.0) * 100.0)


def normalize_linear(value: Optional[float], low: float, high: float) -> Optional[float]:
    if value is None or high == low:
        return None
    return clamp((value - low) / (high - low) * 100, 0, 100)


def score_rsi(rsi: Optional[float]) -> Optional[float]:
    if rsi is None:
        return None
    if 45 <= rsi <= 65:
        return 100
    if 40 <= rsi < 45:
        return 80
    if 65 < rsi <= 72:
        return 75
    if 30 <= rsi < 40:
        return 55
    if 72 < rsi <= 80:
        return 45
    return 20


def score_macd(macd_line: Optional[float], macd_signal: Optional[float]) -> Optional[float]:
    if macd_line is None or macd_signal is None:
        return None
    if macd_line > macd_signal and macd_line > 0:
        return 100
    if macd_line > macd_signal:
        return 75
    if macd_line < macd_signal and macd_line < 0:
        return 20
    return 40


def weighted_score(parts: Dict[str, Tuple[Optional[float], float]]) -> float:
    total_weight = 0.0
    weighted_sum = 0.0
    for _, (value, weight) in parts.items():
        if value is None:
            continue
        weighted_sum += float(value) * float(weight)
        total_weight += float(weight)
    if total_weight == 0:
        return 0.0
    return round(weighted_sum / total_weight, 2)


def classify_buy_signal(score: float, breakout_pct: Optional[float], macd_line: Optional[float], macd_signal: Optional[float]) -> str:
    bullish_macd = macd_line is not None and macd_signal is not None and macd_line > macd_signal
    breakout_ok = breakout_pct is not None and breakout_pct > -2.0
    if score >= 80 and bullish_macd and breakout_ok:
        return "Kaufen"
    if score >= 60:
        return "Watchlist"
    return "Neutral"


def analyze_market_regime(benchmark_symbol: str) -> MarketRegime:
    hist = load_history(benchmark_symbol)
    close = series_from_df(hist, "Close")
    if hist.empty or close.empty or len(close) < 200:
        return MarketRegime(benchmark_symbol, None, None, None, None, "Neutral", "Reduziert", False)

    price = safe_float(close.iloc[-1])
    sma50 = calc_sma(close, 50)
    sma200 = calc_sma(close, 200)
    momentum_1m = calc_momentum_pct(close, 21)

    bullish = (
        price is not None and sma50 is not None and sma200 is not None
        and price > sma50 > sma200
        and momentum_1m is not None and momentum_1m > 0
    )
    bearish = (
        price is not None and sma50 is not None and sma200 is not None
        and price < sma50 < sma200
        and momentum_1m is not None and momentum_1m < 0
    )

    if bullish:
        return MarketRegime(benchmark_symbol, price, sma50, sma200, momentum_1m, "Bullisch", "Normal", True)
    if bearish:
        return MarketRegime(benchmark_symbol, price, sma50, sma200, momentum_1m, "Bärisch", "Defensiv", False)
    return MarketRegime(benchmark_symbol, price, sma50, sma200, momentum_1m, "Neutral", "Reduziert", True)


def calculate_fear_greed_index(df: pd.DataFrame, market_regime: MarketRegime) -> Tuple[float, str]:
    if df is None or df.empty:
        return 50.0, "Neutral"

    above_sma_pct = float(df["Trend OK"].fillna(False).astype(bool).mean()) * 100.0 if "Trend OK" in df.columns else 50.0
    avg_score = safe_float(pd.to_numeric(df.get("Score"), errors="coerce").dropna().mean()) or 50.0
    avg_rsi = safe_float(pd.to_numeric(df.get("RSI"), errors="coerce").dropna().mean()) or 50.0
    avg_breakout = safe_float(pd.to_numeric(df.get("Breakout %"), errors="coerce").dropna().mean()) or 0.0
    avg_mom3 = safe_float(pd.to_numeric(df.get("Momentum 3M %"), errors="coerce").dropna().mean()) or 0.0

    regime_bonus = 50.0
    if market_regime.label == "Bullisch":
        regime_bonus = 75.0
    elif market_regime.label == "Bärisch":
        regime_bonus = 25.0

    fg_value = round(
        avg_score * 0.35
        + clamp(above_sma_pct, 0, 100) * 0.20
        + clamp(avg_rsi, 0, 100) * 0.10
        + clamp(50 + avg_breakout * 8, 0, 100) * 0.15
        + clamp(50 + avg_mom3 * 2.0, 0, 100) * 0.10
        + regime_bonus * 0.10,
        1,
    )

    if fg_value < 25:
        return fg_value, "Extreme Fear"
    if fg_value < 45:
        return fg_value, "Fear"
    if fg_value < 55:
        return fg_value, "Neutral"
    if fg_value < 75:
        return fg_value, "Greed"
    return fg_value, "Extreme Greed"

def draw_fear_greed_gauge(value: float):
    fig, ax = plt.subplots(figsize=(5.4, 3.2))
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")

    segments = [
        (180, 144, "#991b1b"),
        (144, 108, "#dc2626"),
        (108, 72, "#d97706"),
        (72, 36, "#16a34a"),
        (36, 0, "#166534"),
    ]

    for start, end, color in segments:
        wedge = Wedge((0, 0), 1.0, end, start, width=0.22, facecolor=color, edgecolor="white")
        ax.add_patch(wedge)

    angle = 180 - (value / 100) * 180
    needle = Wedge((0, 0), 0.78, angle - 1.6, angle + 1.6, width=0.78, facecolor="#0f172a", edgecolor="#0f172a")
    ax.add_patch(needle)
    ax.add_patch(Circle((0, 0), 0.06, color="#0f172a"))

    ax.text(0, -0.10, f"{value:.1f}", ha="center", va="center", fontsize=22, color="#111827", fontweight="bold")
    ax.text(0, -0.28, "Fear & Greed", ha="center", va="center", fontsize=11, color="#475569")
    ax.set_xlim(-1.1, 1.1)
    ax.set_ylim(-0.4, 1.1)
    ax.axis("off")
    return fig


def calc_stop_price(current_price: Optional[float], atr: Optional[float], sma50: Optional[float]) -> Optional[float]:
    if current_price is None or current_price <= 0:
        return None
    candidates = []
    if atr is not None and atr > 0:
        candidates.append(current_price - 2.0 * atr)
    if sma50 is not None and sma50 > 0:
        candidates.append(sma50)
    candidates.append(current_price * 0.92)
    candidates = [x for x in candidates if x is not None and x > 0 and x < current_price]
    return max(candidates) if candidates else current_price * 0.92


def calc_target_price(current_price: Optional[float], atr: Optional[float], rr_multiple: float = 2.5) -> Optional[float]:
    if current_price is None or current_price <= 0:
        return None
    if atr is None or atr <= 0:
        return current_price * 1.15
    return current_price + rr_multiple * atr


def calc_position_size(depot_value: float, risk_pct: float, entry_price: Optional[float], stop_price: Optional[float]) -> Tuple[Optional[int], Optional[float], Optional[float]]:
    if entry_price is None or stop_price is None:
        return None, None, None
    if entry_price <= 0 or stop_price <= 0 or stop_price >= entry_price:
        return None, None, None
    account_risk = depot_value * (risk_pct / 100.0)
    risk_per_share = entry_price - stop_price
    if risk_per_share <= 0:
        return None, None, None
    shares = math.floor(account_risk / risk_per_share)
    if shares <= 0:
        return 0, account_risk, risk_per_share
    position_value = shares * entry_price
    return shares, position_value, risk_per_share


def passes_liquidity_filter(hist: pd.DataFrame, min_price: float, min_avg_dollar_vol: float, apply_filter: bool) -> Tuple[bool, Optional[float], Optional[float]]:
    close = series_from_df(hist, "Close")
    if hist.empty or close.empty:
        return False, None, None
    price = safe_float(close.iloc[-1])
    avg_dollar_vol = calc_avg_dollar_volume(hist, 20)
    if not apply_filter:
        return True, price, avg_dollar_vol
    price_ok = price is not None and price >= min_price
    liquidity_ok = avg_dollar_vol is not None and avg_dollar_vol >= min_avg_dollar_vol
    return bool(price_ok and liquidity_ok), price, avg_dollar_vol


def analyze_symbol(symbol: str, meta: Dict[str, str], benchmark_close: pd.Series, market_regime: MarketRegime, min_price: float, min_avg_dollar_vol: float, apply_liquidity_filter: bool) -> Dict:
    hist = load_history(symbol)
    if hist.empty:
        return {"Symbol": symbol, "Name": meta["name"], "WKN": meta["wkn"], "Sector": meta.get("sector", "Unbekannt"), "Status": "Keine Daten"}

    passed, current_price, avg_dollar_vol = passes_liquidity_filter(hist, min_price, min_avg_dollar_vol, apply_liquidity_filter)
    if not passed:
        return {"Symbol": symbol, "Name": meta["name"], "WKN": meta["wkn"], "Sector": meta.get("sector", "Unbekannt"), "Status": "Liquidity Filter"}

    close = series_from_df(hist, "Close")
    if close.empty or len(close) < MIN_HISTORY_BARS:
        return {"Symbol": symbol, "Name": meta["name"], "WKN": meta["wkn"], "Sector": meta.get("sector", "Unbekannt"), "Status": "Zu wenig Historie"}

    price_eur = price_to_eur(current_price, symbol)

    sma50 = calc_sma(close, 50)
    sma200 = calc_sma(close, 200)
    ema21 = calc_ema(close, 21)
    momentum_1m = calc_momentum_pct(close, 21)
    momentum_3m = calc_momentum_pct(close, 63)
    momentum_6m = calc_momentum_pct(close, 126)
    rs_score = calc_relative_strength(close, benchmark_close, 63)
    rsi = calc_rsi(close, 14)
    macd_line, macd_signal, macd_hist = calc_macd(close)
    atr = calc_atr(hist, 14)
    dist_52w_high = calc_distance_to_52w_high(close)
    volume_factor = calc_volume_factor(hist, 20)
    breakout_pct = calc_breakout_strength(close, 50)

    trend_score = None
    if current_price is not None and sma50 is not None and sma200 is not None:
        trend_score = 0
        if current_price > sma50:
            trend_score += 50
        if sma50 > sma200:
            trend_score += 50

    momentum_score = normalize_linear(momentum_3m, -10, 35)
    momentum_6m_score = normalize_linear(momentum_6m, -15, 55)
    breakout_score = normalize_linear(breakout_pct, -8, 8)
    high_score = normalize_linear(dist_52w_high, -25, 0)
    volume_score = normalize_linear(volume_factor, 0.7, 2.0)
    rsi_score = score_rsi(rsi)
    macd_score = score_macd(macd_line, macd_signal)

    institutional_score = weighted_score({
        "trend": (trend_score, 0.24),
        "mom3": (momentum_score, 0.24),
        "mom6": (momentum_6m_score, 0.20),
        "rs": (rs_score, 0.22),
        "volume": (volume_score, 0.06),
        "high": (high_score, 0.04),
    })

    total_score = weighted_score({
        "trend": (trend_score, 0.22),
        "mom3": (momentum_score, 0.22),
        "mom6": (momentum_6m_score, 0.16),
        "rs": (rs_score, 0.16),
        "rsi": (rsi_score, 0.08),
        "macd": (macd_score, 0.08),
        "breakout": (breakout_score, 0.05),
        "high": (high_score, 0.02),
        "volume": (volume_score, 0.01),
    })

    stop_price = calc_stop_price(current_price, atr, sma50)
    target_price = calc_target_price(current_price, atr, rr_multiple=2.5)

    signal = classify_buy_signal(total_score, breakout_pct, macd_line, macd_signal)
    if market_regime.label == "Bärisch" and signal == "Kaufen":
        signal = "Watchlist"

    swing_score = weighted_score({
        "mom3": (momentum_score, 0.34),
        "mom6": (momentum_6m_score, 0.24),
        "trend": (trend_score, 0.20),
        "rs": (rs_score, 0.14),
        "rsi": (rsi_score, 0.04),
        "macd": (macd_score, 0.04),
    })

    return {
        "Symbol": symbol,
        "Name": meta["name"],
        "WKN": meta["wkn"],
        "Sector": meta.get("sector", "Unbekannt"),
        "Status": "OK",
        "Signal": signal,
        "Score": round(total_score, 2),
        "Institutionell Score": round(institutional_score, 2),
        "Swing Score": round(swing_score, 2),
        "Preis": current_price,
        "Preis EUR": price_eur,
        "SMA50": sma50,
        "SMA200": sma200,
        "EMA21": ema21,
        "Momentum 1M %": momentum_1m,
        "Momentum 3M %": momentum_3m,
        "Momentum 6M %": momentum_6m,
        "RS Score": rs_score,
        "RSI": rsi,
        "MACD": macd_line,
        "MACD Signal": macd_signal,
        "MACD Hist": macd_hist,
        "ATR": atr,
        "Distanz 52W Hoch %": dist_52w_high,
        "Volumen Faktor": volume_factor,
        "Durchschn. $ Volumen": avg_dollar_vol,
        "Breakout %": breakout_pct,
        "Stop": stop_price,
        "Ziel": target_price,
        "Trend OK": bool(current_price is not None and sma50 is not None and sma200 is not None and current_price > sma50 > sma200),
    }


def scan_universe(symbols_map: Dict[str, Dict[str, str]], benchmark_symbol: str, min_price: float, min_avg_dollar_vol: float, apply_liquidity_filter: bool) -> Tuple[pd.DataFrame, MarketRegime]:
    market_regime = analyze_market_regime(benchmark_symbol)
    benchmark_hist = load_history(benchmark_symbol)
    benchmark_close = series_from_df(benchmark_hist, "Close")

    symbols = list(symbols_map.items())
    total = len(symbols)
    progress = st.progress(0, text="Scanner startet ...")
    status_box = st.empty()
    rows: List[Dict] = []
    done = 0

    if total == 0:
        progress.empty()
        return pd.DataFrame(), market_regime

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futures = {
            ex.submit(analyze_symbol, symbol, meta, benchmark_close, market_regime, min_price, min_avg_dollar_vol, apply_liquidity_filter): (symbol, meta)
            for symbol, meta in symbols
        }
        for future in as_completed(futures):
            try:
                rows.append(future.result())
            except Exception:
                pass
            done += 1
            status_box.caption(f"Analysiere {done}/{total}")
            progress.progress(done / total, text=f"{done}/{total} Symbole verarbeitet")
            time.sleep(REQUEST_SLEEP_SECONDS)

    progress.empty()
    status_box.empty()

    df = pd.DataFrame(rows)
    if not df.empty and "Status" in df.columns:
        df = df[df["Status"] == "OK"].copy()

    if not df.empty and "Score" in df.columns:
        df["Score"] = pd.to_numeric(df["Score"], errors="coerce")
        df["Swing Score"] = pd.to_numeric(df["Swing Score"], errors="coerce")
        df["Institutionell Score"] = pd.to_numeric(df["Institutionell Score"], errors="coerce")
        df = df.dropna(subset=["Score"]).sort_values(["Score", "Swing Score"], ascending=False).reset_index(drop=True)

    return df, market_regime

def load_csv_table(path: str, columns: List[str]) -> pd.DataFrame:
    ensure_data_dir()
    if not os.path.exists(path):
        return pd.DataFrame(columns=columns)
    try:
        df = pd.read_csv(path)
    except Exception:
        return pd.DataFrame(columns=columns)
    for col in columns:
        if col not in df.columns:
            df[col] = None
    return df[columns].copy()


def save_csv_table(df: pd.DataFrame, path: str) -> None:
    ensure_data_dir()
    df.to_csv(path, index=False)


def load_watchlist_csv() -> pd.DataFrame:
    return load_csv_table(WATCHLIST_FILE, WATCHLIST_COLUMNS)


def save_watchlist_csv(df: pd.DataFrame) -> None:
    save_csv_table(df, WATCHLIST_FILE)


def load_portfolio_csv() -> pd.DataFrame:
    return load_csv_table(PORTFOLIO_FILE, PORTFOLIO_COLUMNS)


def save_portfolio_csv(df: pd.DataFrame) -> None:
    save_csv_table(df, PORTFOLIO_FILE)


def delete_portfolio_position_by_index(df: pd.DataFrame, index_to_delete: int) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame(columns=PORTFOLIO_COLUMNS)
    if index_to_delete not in df.index:
        return df.copy()
    return df.drop(index=index_to_delete).reset_index(drop=True)


def derive_portfolio_action(current_price: Optional[float], buy_price: Optional[float], sma50: Optional[float], ema21: Optional[float], momentum_1m: Optional[float], momentum_3m: Optional[float], stop_price: Optional[float], rsi: Optional[float], macd_line: Optional[float], macd_signal: Optional[float], market_regime: str) -> Tuple[str, List[str], int]:
    reasons: List[str] = []
    severity = 0
    if current_price is None or buy_price is None:
        return "Halten", reasons, severity

    hard_sell = False
    if stop_price is not None and current_price < stop_price:
        reasons.append("Kurs unter Stop")
        severity += 3
        hard_sell = True
    if sma50 is not None and current_price < sma50:
        reasons.append("Kurs unter SMA50")
        severity += 1
        if momentum_3m is not None and momentum_3m < 0:
            reasons.append("Momentum 3M negativ")
            severity += 2
            hard_sell = True
    if ema21 is not None and current_price < ema21:
        reasons.append("Kurs unter EMA21")
        severity += 1
    if momentum_1m is not None and momentum_1m < 0:
        reasons.append("Momentum 1M negativ")
        severity += 1
    if macd_line is not None and macd_signal is not None and macd_line < macd_signal:
        reasons.append("MACD unter Signallinie")
        severity += 1
        if momentum_3m is not None and momentum_3m < 0:
            hard_sell = True
    if rsi is not None and rsi < 45:
        reasons.append("RSI unter 45")
        severity += 1
    if market_regime == "Bärisch" and sma50 is not None and current_price < sma50:
        reasons.append("Schwäche in bärischem Markt")
        severity += 2
        hard_sell = True
    if rsi is not None and rsi > 78 and current_price > buy_price * 1.20 and not reasons:
        return "Gewinne prüfen", ["Starker Gewinn und RSI sehr hoch"], 1
    if not reasons:
        return "", [], 0
    return ("Verkaufen" if hard_sell or severity >= 3 else "Halten"), reasons, severity


def analyze_portfolio_positions(portfolio_df: pd.DataFrame, benchmark_symbol: str) -> pd.DataFrame:
    if portfolio_df is None or portfolio_df.empty:
        return pd.DataFrame()

    market_regime = analyze_market_regime(benchmark_symbol)
    rows = []

    for _, row in portfolio_df.iterrows():
        symbol = normalize_symbol(row.get("Symbol", ""))
        if not symbol:
            continue

        hist = load_history(symbol)
        close = series_from_df(hist, "Close")
        if close.empty:
            continue

        current_price = safe_float(close.iloc[-1])
        sma50 = calc_sma(close, 50)
        ema21 = calc_ema(close, 21)
        momentum_1m = calc_momentum_pct(close, 21)
        momentum_3m = calc_momentum_pct(close, 63)
        momentum_6m = calc_momentum_pct(close, 126)
        rsi = calc_rsi(close, 14)
        atr = calc_atr(hist, 14)
        macd_line, macd_signal, _ = calc_macd(close)
        stop_price = calc_stop_price(current_price, atr, sma50)

        buy_price = safe_float(row.get("Kaufkurs"))
        shares = safe_float(row.get("Stueck"))
        pnl_abs = (current_price - buy_price) * shares if None not in (current_price, buy_price, shares) else None
        pnl_pct = (((current_price / buy_price) - 1.0) * 100.0 if current_price and buy_price else None)
        position_value = (current_price * shares if None not in (current_price, shares) else None)

        action, reasons, severity = derive_portfolio_action(
            current_price, buy_price, sma50, ema21, momentum_1m, momentum_3m,
            stop_price, rsi, macd_line, macd_signal, market_regime.label
        )

        rows.append({
            "Symbol": symbol,
            "Name": row.get("Name", symbol),
            "WKN": row.get("WKN", "-"),
            "Kaufdatum": row.get("Kaufdatum", ""),
            "Kaufkurs": buy_price,
            "Aktuell": current_price,
            "Stueck": shares,
            "Positionswert": position_value,
            "P&L €": pnl_abs,
            "P&L %": pnl_pct,
            "SMA50": sma50,
            "EMA21": ema21,
            "Momentum 1M %": momentum_1m,
            "Momentum 3M %": momentum_3m,
            "Momentum 6M %": momentum_6m,
            "RSI": rsi,
            "MACD": macd_line,
            "MACD Signal": macd_signal,
            "Stop": stop_price,
            "Empfehlung": action,
            "Signal Gründe": " | ".join(reasons),
            "Signal Score": severity,
            "Notiz": row.get("Notiz", ""),
        })

    result = pd.DataFrame(rows)
    if not result.empty:
        result = result.sort_values(["Signal Score", "P&L €"], ascending=[False, False]).reset_index(drop=True)
    return result


def backtest_symbol(symbol: str, initial_capital: float = 10000.0) -> Tuple[pd.DataFrame, Dict]:
    hist = load_history(symbol, period="5y", interval="1d")
    if hist.empty or len(hist) < 260:
        return pd.DataFrame(), {}

    close = series_from_df(hist, "Close")
    high = series_from_df(hist, "High")
    low = series_from_df(hist, "Low")
    if close.empty or high.empty or low.empty:
        return pd.DataFrame(), {}

    df = pd.DataFrame(index=close.index)
    df["Close"] = close
    df["SMA50"] = close.rolling(50).mean()
    df["SMA200"] = close.rolling(200).mean()
    df["Momentum63"] = close.pct_change(63) * 100
    df["EMA12"] = close.ewm(span=12, adjust=False).mean()
    df["EMA26"] = close.ewm(span=26, adjust=False).mean()
    df["MACD"] = df["EMA12"] - df["EMA26"]
    df["MACDSignal"] = df["MACD"].ewm(span=9, adjust=False).mean()

    prev_close = close.shift(1)
    tr = pd.concat([(high - low).abs(), (high - prev_close).abs(), (low - prev_close).abs()], axis=1).max(axis=1)
    df["ATR"] = tr.rolling(14).mean()
    df = df.dropna().copy()

    cash = initial_capital
    shares = 0
    stop = None
    equity_curve = []

    for dt, row in df.iterrows():
        price = safe_float(row["Close"])
        sma50 = safe_float(row["SMA50"])
        sma200 = safe_float(row["SMA200"])
        mom63 = safe_float(row["Momentum63"])
        macd = safe_float(row["MACD"])
        macd_signal = safe_float(row["MACDSignal"])
        atr = safe_float(row["ATR"])

        buy_signal = (
            price is not None and sma50 is not None and sma200 is not None
            and mom63 is not None and macd is not None and macd_signal is not None
            and price > sma50 > sma200 and mom63 > 8 and macd > macd_signal
        )

        if shares == 0 and buy_signal and price > 0:
            shares = int(cash // price)
            if shares > 0:
                stop = max(price - 2 * atr, sma50) if atr is not None and sma50 is not None else price * 0.92
                cash -= shares * price
        elif shares > 0:
            if atr is not None and sma50 is not None and price is not None:
                stop = max(stop or 0, price - 2 * atr, sma50)
            exit_signal = False
            if stop is not None and price is not None and price < stop:
                exit_signal = True
            if sma50 is not None and price is not None and macd is not None and macd_signal is not None:
                if price < sma50 and macd < macd_signal:
                    exit_signal = True
            if exit_signal and price is not None:
                cash += shares * price
                shares = 0
                stop = None

        equity_curve.append({"Datum": dt, "Equity": cash + shares * (price or 0)})

    equity_df = pd.DataFrame(equity_curve)
    if equity_df.empty:
        return pd.DataFrame(), {}

    total_return = ((equity_df["Equity"].iloc[-1] / initial_capital) - 1) * 100
    running_max = equity_df["Equity"].cummax()
    drawdown = (equity_df["Equity"] / running_max - 1) * 100

    return equity_df, {
        "Startkapital": initial_capital,
        "Endkapital": round(float(equity_df["Equity"].iloc[-1]), 2),
        "Rendite %": round(float(total_return), 2),
        "Max Drawdown %": round(float(drawdown.min()), 2),
    }

def draw_backtest_chart(equity_df: pd.DataFrame, symbol: str):
    fig, ax = plt.subplots(figsize=(7, 3.2))
    ax.plot(equity_df["Datum"], equity_df["Equity"])
    ax.set_title(f"Backtest Equity Curve: {symbol}")
    ax.set_ylabel("Kapital")
    ax.grid(True, alpha=0.25)
    fig.tight_layout()
    return fig


def draw_momentum_heatmap(df: pd.DataFrame):
    if df is None or df.empty:
        return None
    heat_df = df[["Name", "Momentum 1M %", "Momentum 3M %", "Momentum 6M %"]].copy().head(5).set_index("Name")
    values = heat_df.values.astype(float)

    fig, ax = plt.subplots(figsize=(9.4, max(3.6, len(heat_df) * 0.72)))
    ax.imshow(values, aspect="auto", cmap="RdYlGn")
    ax.set_xticks(range(heat_df.shape[1]))
    ax.set_xticklabels(["Momentum 1M", "Momentum 3M", "Momentum 6M"])
    ax.set_yticks(range(len(heat_df.index)))
    ax.set_yticklabels(list(heat_df.index))
    ax.set_title("Momentum Heatmap Top 5 – längere Trends", pad=14)

    for i in range(values.shape[0]):
        for j in range(values.shape[1]):
            val = values[i, j]
            ax.text(j, i, "-" if pd.isna(val) else f"{val:.1f}%", ha="center", va="center", fontsize=9, color="black", fontweight="bold")

    legend_elements = [
        Patch(facecolor="#d73027", edgecolor="none", label="Rot = schwach / negativ"),
        Patch(facecolor="#fee08b", edgecolor="none", label="Gelb = neutral / Übergang"),
        Patch(facecolor="#1a9850", edgecolor="none", label="Grün = stark / positiv"),
    ]
    ax.legend(handles=legend_elements, loc="upper center", bbox_to_anchor=(0.5, -0.10), ncol=3, frameon=False)
    fig.tight_layout()
    return fig


def analyze_sector_rotation(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty or "Sector" not in df.columns:
        return pd.DataFrame()
    grouped = (
        df.copy().groupby("Sector", dropna=False)
        .agg(
            Anzahl=("Symbol", "count"),
            Sector_Score=("Swing Score", "mean"),
            Momentum_3M=("Momentum 3M %", "mean"),
            Momentum_6M=("Momentum 6M %", "mean"),
            RS_Score=("RS Score", "mean"),
            Trend_OK=("Trend OK", "mean"),
        )
        .reset_index()
    )
    grouped["Trend OK %"] = grouped["Trend_OK"].fillna(0) * 100
    grouped = grouped.drop(columns=["Trend_OK"]).rename(columns={
        "Sector": "Sektor",
        "Sector_Score": "Sector Score",
        "Momentum_3M": "Momentum 3M %",
        "Momentum_6M": "Momentum 6M %",
        "RS_Score": "RS Score",
    })
    return grouped.sort_values("Sector Score", ascending=False).reset_index(drop=True)


def build_position_sizing_table(df: pd.DataFrame, depot_value: float, risk_pct: float) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    result = df.copy()
    result["Stueck"], result["Positionswert"], result["Risiko/Aktie"] = zip(*[
        calc_position_size(depot_value, risk_pct, safe_float(row.get("Preis")), safe_float(row.get("Stop")))
        for _, row in result.iterrows()
    ])
    return result


def format_dataframe_for_display(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    result = df.copy()
    round_cols = [
        "Score", "Swing Score", "Institutionell Score", "Preis", "Preis EUR", "Stop", "Ziel",
        "Momentum 1M %", "Momentum 3M %", "Momentum 6M %",
        "RS Score", "RSI", "ATR", "Breakout %", "Distanz 52W Hoch %",
        "Volumen Faktor", "Durchschn. $ Volumen", "Positionswert", "Risiko/Aktie",
        "Sector Score", "Trend OK %", "Kaufkurs", "Aktuell", "P&L €", "P&L %"
    ]
    for col in round_cols:
        if col in result.columns:
            result[col] = pd.to_numeric(result[col], errors="coerce").round(2)
    return result


def render_asset_card(row: pd.Series) -> None:
    symbol = row.get("Symbol", "-")
    name = row.get("Name", "-")
    wkn = row.get("WKN", "-")
    symbol_link = build_symbol_link(str(symbol))
    wkn_link = build_wkn_link(str(wkn))
    badge = signal_badge(str(row.get("Signal", "-")))
    ampel_badge = ampel_badge_text(str(row.get("Ampel", "")))
    original_price = safe_float(row.get("Preis"))
    eur_price = safe_float(row.get("Preis EUR"))
    if eur_price is not None and original_price is not None and abs(eur_price - original_price) > 0.01:
        price_html = f"{fmt(eur_price)} € <span class=\"small-note\">/ {fmt(original_price)} USD</span>"
    elif eur_price is not None:
        price_html = f"{fmt(eur_price)} €"
    else:
        price_html = fmt(original_price)
    st.markdown(
        f"""
<div class="dark-card">
    <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:0.8rem;">
        <div>
            <div class="asset-symbol"><a class="link-inline" href="{symbol_link}" target="_blank">{symbol}</a></div>
            <div class="asset-name">{name}</div>
        </div>
        <div style="text-align:right;">{badge}<br><div style="margin-top:0.4rem;">{ampel_badge}</div></div>
    </div>
    <div class="asset-line">
        WKN: {"<a class='link-inline' href='" + wkn_link + "' target='_blank'>" + str(wkn) + "</a>" if wkn != "-" else "-"}<br>
        Score: <b>{fmt(row.get("Score"))}</b> |
        Swing: <b>{fmt(row.get("Swing Score"))}</b> |
        Inst.: <b>{fmt(row.get("Institutionell Score"))}</b><br>
        Preis: <b>{price_html}</b> |
        Stop: <b>{fmt(row.get("Stop"))}</b> |
        Ziel: <b>{fmt(row.get("Ziel"))}</b><br>
        Momentum 3M: <b>{fmt(row.get("Momentum 3M %"), suffix="%")}</b> |
        Momentum 6M: <b>{fmt(row.get("Momentum 6M %"), suffix="%")}</b><br>
        RS: <b>{fmt(row.get("RS Score"))}</b> |
        RSI: <b>{fmt(row.get("RSI"))}</b> |
        Breakout: <b>{fmt(row.get("Breakout %"), suffix="%")}</b>
    </div>
</div>
""",
        unsafe_allow_html=True,
    )


def render_portfolio_signal_card(row: pd.Series) -> None:
    symbol = row.get("Symbol", "-")
    name = row.get("Name", "-")
    wkn = row.get("WKN", "-")
    recommendation = row.get("Empfehlung", "Halten")
    symbol_link = build_symbol_link(str(symbol))
    wkn_link = build_wkn_link(str(wkn))
    badge = signal_badge(str(recommendation))
    reasons = [r.strip() for r in str(row.get("Signal Gründe", "")).split("|") if r.strip()]
    reasons_html = "<br>".join(f"• {r}" for r in reasons) if reasons else "• Keine akute Schwäche"

    st.markdown(
        f"""
<div class="dark-card">
    <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:0.8rem;">
        <div>
            <div class="asset-symbol"><a class="link-inline" href="{symbol_link}" target="_blank">{symbol}</a></div>
            <div class="asset-name">{name}</div>
            <div class="signal-title">Portfolio-Signal</div>
        </div>
        <div>{badge}</div>
    </div>
    <div class="asset-line">
        WKN: {"<a class='link-inline' href='" + wkn_link + "' target='_blank'>" + str(wkn) + "</a>" if wkn != "-" else "-"}<br>
        Kaufkurs: <b>{fmt(row.get("Kaufkurs"))}</b> |
        Aktuell: <b>{fmt(row.get("Aktuell"))}</b> |
        Stop: <b>{fmt(row.get("Stop"))}</b><br>
        P&L: <b>{fmt(row.get("P&L €"))} €</b> |
        P&L %: <b>{fmt(row.get("P&L %"), suffix="%")}</b><br>
        Momentum 1M: <b>{fmt(row.get("Momentum 1M %"), suffix="%")}</b> |
        Momentum 3M: <b>{fmt(row.get("Momentum 3M %"), suffix="%")}</b> |
        Momentum 6M: <b>{fmt(row.get("Momentum 6M %"), suffix="%")}</b><br>
        RSI: <b>{fmt(row.get("RSI"))}</b> |
        EMA21: <b>{fmt(row.get("EMA21"))}</b> |
        SMA50: <b>{fmt(row.get("SMA50"))}</b>
        <div class="reason-list">{reasons_html}</div>
    </div>
</div>
""",
        unsafe_allow_html=True,
    )


st.markdown(f'<div class="title-main">{APP_NAME}</div>', unsafe_allow_html=True)
st.markdown(f'<div class="title-sub">{APP_SUBTITLE}</div>', unsafe_allow_html=True)

with st.sidebar:
    st.button("Scanner starten", use_container_width=True)
    st.markdown("### Einstellungen")
    universe_mode = st.selectbox(
        "Universum",
        ["Klein: Basis-Aktien", "Klein: Basis-Aktien + Rohstoffe", "Groß: Globale Aktien", "Groß: Globale Aktien + Rohstoffe", "Watchlist"],
        index=3,
    )
    benchmark_label = st.selectbox("Benchmark / Markt", list(BENCHMARK_OPTIONS.keys()), index=0)
    benchmark_symbol = BENCHMARK_OPTIONS[benchmark_label]
    st.markdown("**Watchlist**")
    custom_symbols_text = st.text_area(
        "Eigene Symbole (Ticker, kommasepariert)",
        value="AAPL, MSFT, NVDA, SAP.DE, RHM.DE, 1211.HK",
        height=90,
    )
    top_n = st.slider("Top-Ergebnisse", 5, 30, 12, 1)
    min_score = st.slider("Mindset-Score", 0, 100, 60, 1)
    buy_only = st.checkbox("Nur Kaufsignale zeigen", value=False)
    with st.expander("Liquiditäts-Filter", expanded=True):
        apply_liquidity_filter = st.checkbox("Liquiditäts-Filter aktiv", value=True)
        min_price = st.number_input("Mindest-Preis", min_value=0.0, value=5.0, step=1.0)
        min_avg_dollar_vol_m = st.number_input("Mindest Ø Dollar-Volumen (Mio.)", min_value=0.0, value=20.0, step=1.0)
    st.markdown("---")
    depot_value = st.number_input("Depotgröße (€)", min_value=1000.0, value=10000.0, step=1000.0)
    risk_pct = st.slider("Risiko pro Trade (%)", 0.5, 5.0, 1.0, 0.1)

selected_universe = build_selected_universe(universe_mode, custom_symbols_text)
if not selected_universe:
    st.warning("Keine Symbole ausgewählt.")
    st.stop()

scan_df, market_regime = scan_universe(selected_universe, benchmark_symbol, min_price, min_avg_dollar_vol_m * 1_000_000, apply_liquidity_filter)
if scan_df.empty:
    st.warning("Keine gültigen Ergebnisse gefunden. Bitte Filter prüfen.")
    st.stop()

scan_df = enrich_scan_dataframe(scan_df)
scan_df = scan_df[scan_df["Score"] >= min_score].copy()
if buy_only:
    scan_df = scan_df[scan_df["Signal"] == "Kaufen"].copy()
if scan_df.empty:
    st.warning("Mit den aktuellen Filtern wurden keine Treffer gefunden.")
    st.stop()

display_df = format_dataframe_for_display(scan_df)
stocks_df = display_df[~display_df["Symbol"].astype(str).str.contains("=F", na=False)].copy()
commodities_df = display_df[display_df["Symbol"].astype(str).str.contains("=F", na=False)].copy()
fear_greed_value, fear_greed_label = calculate_fear_greed_index(stocks_df if not stocks_df.empty else display_df, market_regime)

elite_top_equities = get_elite_top_picks(stocks_df, top_n=5) if not stocks_df.empty else pd.DataFrame()
elite_top_equities_with_size = build_position_sizing_table(elite_top_equities, depot_value, risk_pct)
top_equities = stocks_df.sort_values(["Score", "Swing Score"], ascending=False).head(5).copy() if not stocks_df.empty else pd.DataFrame()
top_equities_with_size = build_position_sizing_table(top_equities, depot_value, risk_pct)
top_commodities = commodities_df.sort_values(["Swing Score", "Score"], ascending=False).head(5).copy() if not commodities_df.empty else pd.DataFrame()
further_setups = stocks_df.sort_values(["Score", "Swing Score"], ascending=False).head(top_n + 10).iloc[5:].copy() if len(stocks_df) > 5 else pd.DataFrame()
inst_momentum_df = display_df.sort_values(["Institutionell Score", "Score"], ascending=False).head(20).copy()
sector_rotation_df = analyze_sector_rotation(stocks_df)
portfolio_csv = load_portfolio_csv()
portfolio_analysis_df = format_dataframe_for_display(analyze_portfolio_positions(portfolio_csv, benchmark_symbol))
portfolio_signal_df = portfolio_analysis_df[portfolio_analysis_df["Empfehlung"].astype(str).isin(["Halten", "Verkaufen"])].copy() if not portfolio_analysis_df.empty else pd.DataFrame()

st.subheader("Marktüberblick")
col_gauge, col_metrics = st.columns([1.2, 1.6])
with col_gauge:
    st.pyplot(draw_fear_greed_gauge(fear_greed_value), use_container_width=True)
with col_metrics:
    r1 = st.columns(4)
    with r1[0]: metric_card("Fear & Greed", fmt(fear_greed_value))
    with r1[1]: metric_card("Sentiment", fear_greed_label)
    with r1[2]: metric_card("Marktregime", market_regime.label)
    with r1[3]: metric_card("Risk Mode", market_regime.risk_mode)
    r2 = st.columns(3)
    with r2[0]: metric_card("Benchmark", benchmark_label)
    with r2[1]: metric_card("Preis / SMA50", f"{fmt(market_regime.price)} / {fmt(market_regime.sma50)}")
    with r2[2]: metric_card("Momentum 1M", fmt(market_regime.momentum_1m, suffix="%"))

if market_regime.label == "Bullisch":
    st.markdown('<div class="soft-box">Markt ist konstruktiv. Trendfolge-Setups dürfen offensiver gehandelt werden.</div>', unsafe_allow_html=True)
elif market_regime.label == "Bärisch":
    st.markdown('<div class="soft-box">Markt ist defensiv. Neue Positionen eher kleiner halten und nur die stärksten Setups handeln.</div>', unsafe_allow_html=True)
else:
    st.markdown('<div class="soft-box">Markt ist neutral. Selektiv handeln und Positionen eher kleiner halten.</div>', unsafe_allow_html=True)

render_elite_alerts(scan_df)

if not elite_top_equities_with_size.empty and "Ampel" in elite_top_equities_with_size.columns and (elite_top_equities_with_size["Ampel"] == "GRÜN").any():
    st.subheader("🚀 Elite Top Picks – perfekte Setups")
    for _, row in elite_top_equities_with_size.iterrows():
        render_asset_card(row)

c1, c2 = st.columns(2)
with c1:
    st.subheader("Top 5 Aktien – 3 bis 12 Wochen")
    if top_equities_with_size.empty:
        st.info("Keine Aktien-Treffer vorhanden.")
    else:
        for _, row in top_equities_with_size.iterrows():
            render_asset_card(row)
with c2:
    st.subheader("Top 5 Rohstoffe")
    if top_commodities.empty:
        st.info("Keine Rohstoff-Treffer vorhanden.")
    else:
        for _, row in top_commodities.iterrows():
            render_asset_card(row)

st.subheader("Portfolio-Signale bei nachlassender Stärke")
if portfolio_signal_df.empty:
    st.markdown('<div class="soft-box">Aktuell keine Positionssignale mit verschlechterten Indikatoren.</div>', unsafe_allow_html=True)
else:
    signal_cols = st.columns(2)
    for idx, (_, row) in enumerate(portfolio_signal_df.iterrows()):
        with signal_cols[idx % 2]:
            render_portfolio_signal_card(row)

st.subheader("Momentum Heatmap")
heatmap_fig = draw_momentum_heatmap(top_equities if not top_equities.empty else stocks_df.head(5))
if heatmap_fig is not None:
    st.pyplot(heatmap_fig, use_container_width=True)

with st.expander("Weitere Top-Setups", expanded=True):
    if further_setups.empty:
        st.info("Keine weiteren Setups außerhalb der Top 5 gefunden.")
    else:
        st.dataframe(further_setups[["Signal", "Symbol", "Name", "WKN", "Score", "Swing Score", "Institutionell Score", "Preis", "Momentum 3M %", "Momentum 6M %", "RS Score", "RSI", "Breakout %"]], use_container_width=True, hide_index=True)

with st.expander("Top 20 institutionelles Momentum", expanded=False):
    st.dataframe(inst_momentum_df[["Signal", "Symbol", "Name", "WKN", "Institutionell Score", "Score", "Preis", "Momentum 3M %", "Momentum 6M %", "RS Score", "Durchschn. $ Volumen", "Breakout %"]], use_container_width=True, hide_index=True)

with st.expander("Sector Rotation", expanded=False):
    if sector_rotation_df.empty:
        st.info("Nicht genügend Sektordaten vorhanden.")
    else:
        st.dataframe(format_dataframe_for_display(sector_rotation_df), use_container_width=True, hide_index=True)

with st.expander("Backtest", expanded=False):
    backtest_candidates = top_equities["Symbol"].tolist() if not top_equities.empty else stocks_df["Symbol"].head(5).tolist()
    if backtest_candidates:
        backtest_symbol_selected = st.selectbox("Backtest Symbol", backtest_candidates, index=0, key="bt_symbol")
        equity_df, bt_stats = backtest_symbol(backtest_symbol_selected)
        if equity_df.empty or not bt_stats:
            st.info("Backtest aktuell nicht verfügbar.")
        else:
            bt_cols = st.columns(3)
            with bt_cols[0]: st.metric("Endkapital", f"{fmt(bt_stats.get('Endkapital'))} €")
            with bt_cols[1]: st.metric("Rendite", f"{fmt(bt_stats.get('Rendite %'))}%")
            with bt_cols[2]: st.metric("Max Drawdown", f"{fmt(bt_stats.get('Max Drawdown %'))}%")
            st.pyplot(draw_backtest_chart(equity_df, backtest_symbol_selected), use_container_width=True)

st.subheader("Watchlist")
watchlist_csv = load_watchlist_csv()
name_search = st.text_input("Nach Unternehmensnamen suchen", value="")
if not stocks_df.empty:
    search_df = stocks_df.copy()
    if name_search.strip():
        search_df = search_df[search_df["Name"].str.contains(name_search.strip(), case=False, na=False)]
    st.dataframe(search_df[["Symbol", "Name", "WKN", "Score", "Swing Score", "Signal"]].head(50), use_container_width=True, hide_index=True)
    add_symbol = st.selectbox("Symbol zur lokalen Watchlist hinzufügen", options=[""] + search_df["Symbol"].tolist()[:50], index=0, key="watch_add_select")
    if st.button("Zur Watchlist speichern"):
        if add_symbol:
            row = search_df[search_df["Symbol"] == add_symbol].iloc[0]
            new_row = pd.DataFrame([{"Name": row["Name"], "Symbol": row["Symbol"], "WKN": row["WKN"], "Notiz": ""}])
            watchlist_csv = pd.concat([watchlist_csv, new_row], ignore_index=True).drop_duplicates(subset=["Symbol"])
            save_watchlist_csv(watchlist_csv)
            st.success(f"{add_symbol} zur lokalen Watchlist gespeichert.")

st.subheader("Portfolio Manager")
portfolio_candidates = [""] + stocks_df["Symbol"].tolist()[:50] if not stocks_df.empty else [""]
selected_portfolio_symbol = st.selectbox("Gekaufte Aktie hinzufügen", options=portfolio_candidates, index=0, key="portfolio_add_symbol")
if selected_portfolio_symbol:
    selected_row = stocks_df[stocks_df["Symbol"] == selected_portfolio_symbol].iloc[0]
    st.markdown(f"**{selected_row['Symbol']}** – {selected_row['Name']} | WKN: {selected_row['WKN']}")

p1, p2, p3, p4 = st.columns(4)
with p1: buy_date_input = st.date_input("Kaufdatum")
with p2: buy_price_input = st.number_input("Kaufkurs", min_value=0.0, value=0.0, step=0.1)
with p3: shares_input = st.number_input("Stück", min_value=0.0, value=0.0, step=1.0)
with p4: note_input = st.text_input("Notiz", value="")

if st.button("Position speichern"):
    if selected_portfolio_symbol and buy_price_input > 0 and shares_input > 0:
        selected_row = stocks_df[stocks_df["Symbol"] == selected_portfolio_symbol].iloc[0]
        new_position = pd.DataFrame([{
            "Symbol": selected_row["Symbol"], "Name": selected_row["Name"], "WKN": selected_row["WKN"],
            "Kaufdatum": str(buy_date_input), "Kaufkurs": buy_price_input, "Stueck": shares_input, "Notiz": note_input,
        }])
        portfolio_csv = pd.concat([portfolio_csv, new_position], ignore_index=True)
        save_portfolio_csv(portfolio_csv)
        st.success(f"Position {selected_row['Symbol']} gespeichert.")

if portfolio_analysis_df.empty:
    st.markdown('<div class="soft-box">Noch keine Positionen im Portfolio gespeichert.</div>', unsafe_allow_html=True)
else:
    total_value = safe_float(portfolio_analysis_df["Positionswert"].sum())
    total_pnl_eur = safe_float(portfolio_analysis_df["P&L €"].sum())
    invested_capital = safe_float((portfolio_analysis_df["Kaufkurs"] * portfolio_analysis_df["Stueck"]).sum()) if {"Kaufkurs", "Stueck"}.issubset(portfolio_analysis_df.columns) else None
    total_pnl_pct = (total_pnl_eur / invested_capital) * 100.0 if invested_capital and total_pnl_eur is not None else None

    m1, m2, m3 = st.columns(3)
    with m1: st.metric("Portfolio-Wert", f"{fmt(total_value)} €")
    with m2: st.metric("P&L gesamt", f"{fmt(total_pnl_eur)} €")
    with m3: st.metric("P&L gesamt %", f"{fmt(total_pnl_pct, suffix='%')}")

    st.dataframe(portfolio_analysis_df[["Symbol", "Name", "WKN", "Kaufdatum", "Kaufkurs", "Aktuell", "Stueck", "Positionswert", "P&L €", "P&L %", "Momentum 3M %", "Momentum 6M %", "RSI", "Stop", "Empfehlung", "Notiz"]], use_container_width=True, hide_index=True)

    st.markdown("### 🗑 Position aus Portfolio löschen")
    delete_options = []
    for idx, row in portfolio_csv.reset_index().iterrows():
        original_index = int(row["index"])
        label = f"{row.get('Symbol', '-') } | Kaufdatum: {row.get('Kaufdatum', '-') } | Kaufkurs: {row.get('Kaufkurs', '-') } | Stück: {row.get('Stueck', '-') }"
        delete_options.append((label, original_index))

    if delete_options:
        selected_delete_label = st.selectbox(
            "Welche Position soll gelöscht werden?",
            options=[label for label, _ in delete_options],
            index=0,
            key="portfolio_delete_select",
        )
        selected_delete_index = next(idx for label, idx in delete_options if label == selected_delete_label)
        dc1, dc2 = st.columns([1, 1])
        with dc1:
            if st.button("Ausgewählte Position löschen", key="portfolio_delete_btn"):
                portfolio_csv = delete_portfolio_position_by_index(portfolio_csv, selected_delete_index)
                save_portfolio_csv(portfolio_csv)
                st.success("Position wurde gelöscht.")
                st.rerun()
        with dc2:
            if st.button("Gesamtes Portfolio leeren", key="portfolio_clear_btn"):
                save_portfolio_csv(pd.DataFrame(columns=PORTFOLIO_COLUMNS))
                st.success("Portfolio wurde geleert.")
                st.rerun()

st.markdown("---")
st.markdown(
    """
**Scanner-Logik 6.5**
- Ziel: starke Aktien für einen Anlagehorizont von ca. 3 bis 12 Wochen finden
- Trade-Score: Trend + Momentum + Relative Stärke + Timing
- Swing Score: stärker auf 3M / 6M Trendfokus ausgerichtet
- Fear & Greed bleibt erhalten, dient aber nur als Marktfilter
- Portfolio Manager überwacht gekaufte Aktien, zeigt P&L und gibt Verkaufssignale bei schwächer werdenden Indikatoren
"""
)