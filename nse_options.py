"""
NSE Option Chain utilities.

This uses the `nse` Python package (pip install nse[local]) — a maintained,
open-source library that handles NSE's cookie/session requirements and
tracks NSE's endpoint changes for you, rather than us maintaining our own
scraping code by hand.

IMPORTANT — still worth knowing:
This library is NOT an official NSE product. NSE offers no public developer
API for market data. The library works by replicating what a browser does
when you visit nseindia.com — so it can still occasionally break if NSE
changes its site, and NSE does rate-limit rapid requests (the library
throttles requests to 3/second automatically to help avoid this).

If this stops working reliably for you, the practical alternatives are:
- Paid data vendors (Kite Connect, Upstox, TrueData) with a proper
  supported API.
- Existing option-chain tools (Sensibull, Opstra, NSE's own website) if you
  just need to look something up rather than build your own pipeline.
"""

from datetime import datetime

import pandas as pd
import streamlit as st
from nse import NSE

# Index symbols this library supports for option chains (must be lowercase)
INDEX_SYMBOLS = ["NIFTY", "BANKNIFTY", "FINNIFTY", "NIFTYIT"]


def _nse_symbol(symbol: str, is_index: bool) -> str:
    """The library expects lowercase symbol names for indices, and the
    normal uppercase ticker for individual stocks."""
    return symbol.lower() if is_index else symbol.upper()


@st.cache_data(ttl=60)  # options data moves fast, but don't hammer NSE
def get_raw_option_chain(symbol: str, is_index: bool) -> dict:
    """Fetches the full raw option chain (all expiries) for a symbol."""
    nse_symbol = _nse_symbol(symbol, is_index)
    with NSE(download_folder=".") as nse:
        raw = nse.optionChain(nse_symbol)
    return raw


@st.cache_data(ttl=60)
def get_compiled_chain(symbol: str, is_index: bool, expiry_str: str) -> dict:
    """
    Fetches the option chain filtered to one expiry, with PCR, max pain,
    ATM strike, and per-strike CE/PE stats already calculated by the library.

    expiry_str must be in the same "DD-Mon-YYYY" format NSE uses,
    e.g. "26-Oct-2026" (this is exactly what get_expiry_dates() returns).
    """
    nse_symbol = _nse_symbol(symbol, is_index)
    expiry_date = datetime.strptime(expiry_str, "%d-%b-%Y")
    with NSE(download_folder=".") as nse:
        compiled = nse.compileOptionChain(nse_symbol, expiryDate=expiry_date)
    return compiled


def get_expiry_dates(raw_json: dict) -> list:
    return raw_json.get("records", {}).get("expiryDates", [])


def compiled_chain_to_dataframe(compiled: dict) -> pd.DataFrame:
    """
    Converts the library's `chain` dict (keyed by strike price as a string)
    into a flat DataFrame that's easy to display and chart.
    """
    rows = []
    for strike_str, row in compiled.get("chain", {}).items():
        ce = row.get("ce", {}) or {}
        pe = row.get("pe", {}) or {}
        rows.append(
            {
                "Strike": float(strike_str),
                "CE_OI": ce.get("oi", 0) or 0,
                "CE_ChgOI": ce.get("chg", 0) or 0,
                "CE_IV": ce.get("iv", 0) or 0,
                "CE_LTP": ce.get("last", 0) or 0,
                "PE_OI": pe.get("oi", 0) or 0,
                "PE_ChgOI": pe.get("chg", 0) or 0,
                "PE_IV": pe.get("iv", 0) or 0,
                "PE_LTP": pe.get("last", 0) or 0,
                "PCR": row.get("pcr", None),
            }
        )
    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values("Strike").reset_index(drop=True)
    return df
