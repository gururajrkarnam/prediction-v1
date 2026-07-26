"""
Stock Viewer - Phase 2: Screener

Lets you build your own rules (e.g. "RSI < 30 AND Price > SMA200") and scan
a universe of stocks (your watchlist, the bundled NIFTY 50 list, or your own
custom list) to see which ones currently match.

Save/reuse strategies so you don't have to rebuild them every time.
"""

import os

import pandas as pd
import streamlit as st

from utils import (
    load_watchlist,
    fetch_data_batch,
    add_indicators,
    load_strategies,
    save_strategies,
)

st.set_page_config(page_title="Screener", layout="wide")
st.title("🔎 Stock Screener")

# ---------------------------------------------------------
# INDICATOR OPTIONS FOR THE RULE BUILDER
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

# ---------------------------------------------------------
# SESSION STATE INIT
# ---------------------------------------------------------
if "conditions" not in st.session_state:
    # Each condition: {"left": "RSI", "op": "<", "right_type": "number"/"indicator", "right": 30}
    st.session_state.conditions = [
        {"left": "RSI", "op": "<", "right_type": "number", "right": 30},
    ]

if "strategies" not in st.session_state:
    st.session_state.strategies = load_strategies()


# ---------------------------------------------------------
# SIDEBAR - CHOOSE UNIVERSE
# ---------------------------------------------------------
st.sidebar.header("🌐 Universe")
universe_source = st.sidebar.radio(
    "Scan which stocks?",
    ["My Watchlist", "Bundled NIFTY 50 list", "Upload custom CSV", "Paste symbols"],
)

universe = []

if universe_source == "My Watchlist":
    universe = load_watchlist()

elif universe_source == "Bundled NIFTY 50 list":
    csv_path = "universe_nifty50.csv"
    if os.path.exists(csv_path):
        universe = pd.read_csv(csv_path)["Symbol"].tolist()
    else:
        st.sidebar.error("universe_nifty50.csv not found in this folder.")

elif universe_source == "Upload custom CSV":
    uploaded = st.sidebar.file_uploader(
        "CSV with a 'Symbol' column (e.g. RELIANCE.NS per row)", type=["csv"]
    )
    if uploaded is not None:
        try:
            universe = pd.read_csv(uploaded)["Symbol"].tolist()
        except Exception:
            st.sidebar.error("Couldn't read that CSV — make sure it has a 'Symbol' column.")

elif universe_source == "Paste symbols":
    pasted = st.sidebar.text_area(
        "Comma-separated NSE symbols", placeholder="RELIANCE.NS, TCS.NS, INFY.NS"
    )
    if pasted:
        universe = [s.strip().upper() for s in pasted.split(",") if s.strip()]
        universe = [s if s.endswith(".NS") else s + ".NS" for s in universe]

st.sidebar.caption(f"Universe size: {len(universe)} stocks")
if universe_source == "Bundled NIFTY 50 list":
    st.sidebar.caption(
        "⚠️ Index composition changes periodically — edit universe_nifty50.csv "
        "yourself if you want it fully current."
    )

# ---------------------------------------------------------
# MAIN - RULE BUILDER
# ---------------------------------------------------------
st.subheader("1. Build your rule")

st.caption("All conditions below are combined with AND.")

conditions_to_remove = []

for i, cond in enumerate(st.session_state.conditions):
    c1, c2, c3, c4, c5 = st.columns([3, 1.5, 1.5, 3, 0.7])

    with c1:
        left_label = st.selectbox(
            "Indicator",
            list(INDICATOR_OPTIONS.keys()),
            index=list(INDICATOR_OPTIONS.values()).index(cond["left"]),
            key=f"left_{i}",
        )
        cond["left"] = INDICATOR_OPTIONS[left_label]

    with c2:
        cond["op"] = st.selectbox(
            "Operator", OPERATOR_OPTIONS, index=OPERATOR_OPTIONS.index(cond["op"]), key=f"op_{i}"
        )

    with c3:
        cond["right_type"] = st.selectbox(
            "Compare to",
            ["number", "indicator"],
            index=["number", "indicator"].index(cond["right_type"]),
            key=f"right_type_{i}",
        )

    with c4:
        if cond["right_type"] == "number":
            cond["right"] = st.number_input(
                "Value", value=float(cond["right"]) if isinstance(cond["right"], (int, float)) else 30.0,
                key=f"right_num_{i}",
            )
        else:
            default_indicator = cond["right"] if cond["right"] in INDICATOR_OPTIONS.values() else "SMA200"
            right_label = st.selectbox(
                "Indicator",
                list(INDICATOR_OPTIONS.keys()),
                index=list(INDICATOR_OPTIONS.values()).index(default_indicator),
                key=f"right_ind_{i}",
            )
            cond["right"] = INDICATOR_OPTIONS[right_label]

    with c5:
        st.write("")
        st.write("")
        if st.button("🗑️", key=f"remove_{i}"):
            conditions_to_remove.append(i)

for i in reversed(conditions_to_remove):
    st.session_state.conditions.pop(i)
    st.rerun()

if st.button("+ Add condition"):
    st.session_state.conditions.append(
        {"left": "Close", "op": ">", "right_type": "indicator", "right": "SMA200"}
    )
    st.rerun()

st.divider()

# ---------------------------------------------------------
# SAVE / LOAD STRATEGY
# ---------------------------------------------------------
st.subheader("2. Save or load a strategy")

col_a, col_b = st.columns(2)

with col_a:
    strategy_name = st.text_input("Strategy name", placeholder="e.g. Oversold Bounce")
    if st.button("💾 Save current rule as strategy"):
        if strategy_name:
            st.session_state.strategies[strategy_name] = st.session_state.conditions
            save_strategies(st.session_state.strategies)
            st.success(f"Saved '{strategy_name}'")
        else:
            st.warning("Give your strategy a name first.")

with col_b:
    if st.session_state.strategies:
        chosen = st.selectbox("Load a saved strategy", list(st.session_state.strategies.keys()))
        if st.button("📂 Load"):
            st.session_state.conditions = st.session_state.strategies[chosen]
            st.rerun()
    else:
        st.caption("No saved strategies yet.")

st.divider()

# ---------------------------------------------------------
# RUN SCREENER
# ---------------------------------------------------------
st.subheader("3. Run the screener")

if st.button("▶️ Run Screener", type="primary"):
    if not universe:
        st.error("Choose a universe with at least one stock first (see sidebar).")
    else:
        with st.spinner(f"Fetching and analyzing {len(universe)} stocks..."):
            data = fetch_data_batch(universe, period="1y", interval="1d")

        matches = []
        for ticker, df in data.items():
            if df.empty or len(df) < 20:
                continue
            df = add_indicators(df)
            latest = df.iloc[-1]

            # Evaluate all conditions (AND)
            passed = True
            for cond in st.session_state.conditions:
                left_val = latest.get(cond["left"])
                if cond["right_type"] == "number":
                    right_val = cond["right"]
                else:
                    right_val = latest.get(cond["right"])

                if pd.isna(left_val) or (right_val is not None and pd.isna(right_val)):
                    passed = False
                    break

                op = cond["op"]
                if op == ">" and not (left_val > right_val):
                    passed = False
                elif op == "<" and not (left_val < right_val):
                    passed = False
                elif op == ">=" and not (left_val >= right_val):
                    passed = False
                elif op == "<=" and not (left_val <= right_val):
                    passed = False
                elif op == "==" and not (left_val == right_val):
                    passed = False

                if not passed:
                    break

            if passed:
                matches.append(
                    {
                        "Symbol": ticker,
                        "Close": round(latest["Close"], 2),
                        "RSI": round(latest["RSI"], 1) if not pd.isna(latest["RSI"]) else None,
                        "SMA20": round(latest["SMA20"], 2) if not pd.isna(latest["SMA20"]) else None,
                        "SMA50": round(latest["SMA50"], 2) if not pd.isna(latest["SMA50"]) else None,
                        "SMA200": round(latest["SMA200"], 2) if not pd.isna(latest["SMA200"]) else None,
                        "MACD": round(latest["MACD"], 2) if not pd.isna(latest["MACD"]) else None,
                    }
                )

        st.session_state.last_results = matches

if "last_results" in st.session_state:
    matches = st.session_state.last_results
    st.markdown(f"### Results: {len(matches)} stock(s) matched")
    if matches:
        st.dataframe(pd.DataFrame(matches), use_container_width=True)
    else:
        st.info("No stocks in this universe currently match your rule.")

st.divider()
st.caption(
    "⚠️ This screener is for personal analysis only. It does not provide "
    "investment advice or recommendations of any kind."
)
