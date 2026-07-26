"""
Shared utilities: data fetching, indicator calculations, watchlist storage.
Used by both app.py (viewer) and pages/1_Screener.py (screener).
"""

import json
import os
import time

import pandas as pd
import streamlit as st
import yfinance as yf

WATCHLIST_FILE = "watchlist.json"
STRATEGIES_FILE = "strategies.json"
DEFAULT_WATCHLIST = ["RELIANCE.NS", "TCS.NS", "INFY.NS", "HDFCBANK.NS"]


# ---------------------------------------------------------
# WATCHLIST STORAGE
# ---------------------------------------------------------
def load_watchlist():
    if os.path.exists(WATCHLIST_FILE):
        with open(WATCHLIST_FILE, "r") as f:
            return json.load(f)
    return DEFAULT_WATCHLIST.copy()


def save_watchlist(watchlist):
    with open(WATCHLIST_FILE, "w") as f:
        json.dump(watchlist, f, indent=2)


# ---------------------------------------------------------
# SAVED STRATEGIES STORAGE (for the screener)
# ---------------------------------------------------------
def load_strategies():
    if os.path.exists(STRATEGIES_FILE):
        with open(STRATEGIES_FILE, "r") as f:
            return json.load(f)
    return {}


def save_strategies(strategies: dict):
    with open(STRATEGIES_FILE, "w") as f:
        json.dump(strategies, f, indent=2)


# ---------------------------------------------------------
# DATA FETCHING
# ---------------------------------------------------------
@st.cache_data(ttl=300)
def fetch_data(ticker: str, period: str, interval: str, max_retries: int = 3) -> pd.DataFrame:
    """
    Fetches data with retries, since Yahoo Finance intermittently rate-limits
    requests (returns an empty/invalid response instead of a clean error).
    This is a known, ongoing issue with Yahoo's side, not something wrong
    with your setup - retrying with a short delay usually resolves it.
    """
    last_error = None
    for attempt in range(max_retries):
        try:
            df = yf.download(ticker, period=period, interval=interval, progress=False, threads=False)
            if df.empty:
                last_error = "empty response"
            else:
                if isinstance(df.columns, pd.MultiIndex):
                    df.columns = df.columns.get_level_values(0)
                df.dropna(inplace=True)
                return df
        except Exception as e:
            last_error = str(e)

        if attempt < max_retries - 1:
            time.sleep(2 * (attempt + 1))  # 2s, then 4s

    return pd.DataFrame()  # give up after retries - caller shows "no data" message


@st.cache_data(ttl=3600)
def fetch_data_batch(tickers: list, period: str = "1y", interval: str = "1d", max_retries: int = 3) -> dict:
    """
    Downloads OHLCV data for many tickers, with retries per-ticker since
    Yahoo Finance intermittently rate-limits requests. Uses threads=False
    and a small delay between tickers to reduce the chance of triggering
    Yahoo's rate limiter in the first place (this is slower, but more
    reliable, than firing many parallel requests at once).
    """
    if not tickers:
        return {}

    result = {}
    for t in tickers:
        for attempt in range(max_retries):
            try:
                df = yf.download(t, period=period, interval=interval, progress=False, threads=False)
                if not df.empty:
                    if isinstance(df.columns, pd.MultiIndex):
                        df.columns = df.columns.get_level_values(0)
                    df.dropna(inplace=True)
                    if not df.empty:
                        result[t] = df
                    break
            except Exception:
                pass
            if attempt < max_retries - 1:
                time.sleep(1.5)
        time.sleep(0.3)  # small gap between tickers, be gentler on Yahoo's rate limiter

    return result


# ---------------------------------------------------------
# INDICATORS
# ---------------------------------------------------------
def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    df["SMA20"] = df["Close"].rolling(window=20).mean()
    df["SMA50"] = df["Close"].rolling(window=50).mean()
    df["SMA200"] = df["Close"].rolling(window=200).mean()

    delta = df["Close"].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.rolling(window=14).mean()
    avg_loss = loss.rolling(window=14).mean()
    rs = avg_gain / avg_loss
    df["RSI"] = 100 - (100 / (1 + rs))

    ema12 = df["Close"].ewm(span=12, adjust=False).mean()
    ema26 = df["Close"].ewm(span=26, adjust=False).mean()
    df["MACD"] = ema12 - ema26
    df["Signal"] = df["MACD"].ewm(span=9, adjust=False).mean()
    df["MACD_Hist"] = df["MACD"] - df["Signal"]

    return df


# ---------------------------------------------------------
# CONDITION BUILDING BLOCKS (shared by Screener, Alerts, Backtest)
# ---------------------------------------------------------
INDICATOR_OPTIONS = {
    "Price (Close)": "Close",
    "SMA 20": "SMA20",
    "SMA 50": "SMA50",
    "SMA 200": "SMA200",
    "RSI (14)": "RSI",
    "MACD": "MACD",
    "MACD Signal": "Signal",
    "Volume": "Volume",
}
OPERATOR_OPTIONS = [">", "<", ">=", "<=", "=="]


def evaluate_conditions(row, conditions: list) -> bool:
    """
    Evaluates a list of conditions (ANDed together) against one row of data
    (e.g. the latest row, or a row during a backtest loop).
    Each condition: {"left": "RSI", "op": "<", "right_type": "number"/"indicator", "right": 30}
    """
    for cond in conditions:
        left_val = row.get(cond["left"]) if hasattr(row, "get") else row[cond["left"]]

        if cond["right_type"] == "number":
            right_val = cond["right"]
        else:
            right_val = row.get(cond["right"]) if hasattr(row, "get") else row[cond["right"]]

        if pd.isna(left_val) or (right_val is not None and pd.isna(right_val)):
            return False

        op = cond["op"]
        if op == ">" and not (left_val > right_val):
            return False
        if op == "<" and not (left_val < right_val):
            return False
        if op == ">=" and not (left_val >= right_val):
            return False
        if op == "<=" and not (left_val <= right_val):
            return False
        if op == "==" and not (left_val == right_val):
            return False
    return True


# ---------------------------------------------------------
# HISTORICAL SIGNAL STATS (for the Dashboard - NOT prediction)
# ---------------------------------------------------------
def add_forward_returns(df: pd.DataFrame, days: int = 10) -> pd.DataFrame:
    """
    Adds a column showing what the return WAS, N days after each historical
    date. Used only to look backward ("what happened historically when this
    condition was true") - never to forecast forward.
    """
    df = df.copy()
    df[f"FwdReturn_{days}"] = df["Close"].shift(-days) / df["Close"] - 1
    return df


def historical_condition_stats(df: pd.DataFrame, mask: pd.Series, fwd_col: str) -> dict:
    """
    Given a boolean mask (e.g. df['RSI'] < 30) and a forward-return column,
    returns how often that condition occurred historically and what
    happened afterward on average. This describes the past only.
    """
    subset = df.loc[mask, fwd_col].dropna()
    if len(subset) == 0:
        return {"count": 0, "avg_return": None, "win_rate": None}
    return {
        "count": int(len(subset)),
        "avg_return": round(subset.mean() * 100, 2),
        "win_rate": round((subset > 0).mean() * 100, 1),
    }
