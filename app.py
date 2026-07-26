"""
Stock Viewer - Phase 1
A personal-use tool to view candlestick charts with RSI, MACD, and moving averages
for stocks in your own watchlist.

Run with: streamlit run app.py
"""

from datetime import datetime

import pandas as pd
import streamlit as st
from plotly.subplots import make_subplots
import plotly.graph_objects as go

from utils import load_watchlist, save_watchlist, fetch_data, add_indicators

# ---------------------------------------------------------
# CONFIG
# ---------------------------------------------------------
st.set_page_config(page_title="Stock Viewer", layout="wide")

if "watchlist" not in st.session_state:
    st.session_state.watchlist = load_watchlist()


# ---------------------------------------------------------
# CHART BUILDING
# ---------------------------------------------------------
def build_chart(df: pd.DataFrame, ticker: str) -> go.Figure:
    fig = make_subplots(
        rows=4,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.03,
        row_heights=[0.5, 0.15, 0.175, 0.175],
        subplot_titles=(f"{ticker} - Price", "Volume", "RSI (14)", "MACD"),
    )

    # Candlestick
    fig.add_trace(
        go.Candlestick(
            x=df.index,
            open=df["Open"],
            high=df["High"],
            low=df["Low"],
            close=df["Close"],
            name="Price",
        ),
        row=1,
        col=1,
    )

    # Moving averages overlay
    fig.add_trace(
        go.Scatter(x=df.index, y=df["SMA20"], line=dict(width=1), name="SMA 20"),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(x=df.index, y=df["SMA50"], line=dict(width=1), name="SMA 50"),
        row=1,
        col=1,
    )

    # Volume
    colors = [
        "green" if c >= o else "red" for c, o in zip(df["Close"], df["Open"])
    ]
    fig.add_trace(
        go.Bar(x=df.index, y=df["Volume"], marker_color=colors, name="Volume"),
        row=2,
        col=1,
    )

    # RSI
    fig.add_trace(
        go.Scatter(x=df.index, y=df["RSI"], line=dict(color="purple"), name="RSI"),
        row=3,
        col=1,
    )
    fig.add_hline(y=70, line_dash="dash", line_color="red", row=3, col=1)
    fig.add_hline(y=30, line_dash="dash", line_color="green", row=3, col=1)

    # MACD
    fig.add_trace(
        go.Scatter(x=df.index, y=df["MACD"], line=dict(color="blue"), name="MACD"),
        row=4,
        col=1,
    )
    fig.add_trace(
        go.Scatter(x=df.index, y=df["Signal"], line=dict(color="orange"), name="Signal"),
        row=4,
        col=1,
    )
    fig.add_trace(
        go.Bar(x=df.index, y=df["MACD_Hist"], name="MACD Histogram", marker_color="gray"),
        row=4,
        col=1,
    )

    fig.update_layout(
        height=900,
        showlegend=True,
        xaxis_rangeslider_visible=False,
        margin=dict(l=40, r=40, t=40, b=20),
    )
    return fig


# ---------------------------------------------------------
# SIDEBAR - WATCHLIST MANAGEMENT
# ---------------------------------------------------------
st.sidebar.header("📋 Watchlist")

new_ticker = st.sidebar.text_input(
    "Add stock (NSE symbol, e.g. WIPRO)", placeholder="WIPRO"
)
if st.sidebar.button("Add to Watchlist"):
    if new_ticker:
        symbol = new_ticker.strip().upper()
        if not symbol.endswith(".NS"):
            symbol += ".NS"
        if symbol not in st.session_state.watchlist:
            st.session_state.watchlist.append(symbol)
            save_watchlist(st.session_state.watchlist)
            st.sidebar.success(f"Added {symbol}")
        else:
            st.sidebar.warning(f"{symbol} already in watchlist")

st.sidebar.divider()

selected_ticker = st.sidebar.radio("Your stocks", st.session_state.watchlist)

if st.sidebar.button("Remove selected stock"):
    st.session_state.watchlist.remove(selected_ticker)
    save_watchlist(st.session_state.watchlist)
    st.rerun()

st.sidebar.divider()
period = st.sidebar.selectbox(
    "Time period", ["1d","7d","1mo", "3mo", "6mo", "1y", "2y", "5y"], index=3
)
interval = st.sidebar.selectbox(
  #  "Interval", ["1d", "1wk", "1h", "15m"], index=0
    "Interval", ["1d", "1wk", "1h", "15m","5m","1m"], index=0
)

# ---------------------------------------------------------
# MAIN PANEL
# ---------------------------------------------------------
st.title("📈 Stock Viewer — Chart")
st.caption(f"Last refreshed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

if not st.session_state.watchlist:
    st.info("Add a stock symbol from the sidebar to get started.")
else:
    with st.spinner(f"Fetching data for {selected_ticker}..."):
        raw_df = fetch_data(selected_ticker, period, interval)

    if raw_df.empty:
        st.error(
            f"No data found for {selected_ticker}. "
            "Check the symbol is correct (NSE symbols need the .NS suffix)."
        )
    else:
        df = add_indicators(raw_df)

        latest = df.iloc[-1]
        prev = df.iloc[-2] if len(df) > 1 else latest
        change = latest["Close"] - prev["Close"]
        pct_change = (change / prev["Close"]) * 100 if prev["Close"] != 0 else 0

        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Last Price", f"₹{latest['Close']:.2f}", f"{change:.2f} ({pct_change:.2f}%)")
        col2.metric("Day High", f"₹{latest['High']:.2f}")
        col3.metric("Day Low", f"₹{latest['Low']:.2f}")
        col4.metric("RSI (14)", f"{latest['RSI']:.1f}" if not pd.isna(latest["RSI"]) else "N/A")

        fig = build_chart(df, selected_ticker)
        st.plotly_chart(fig, use_container_width=True)

        with st.expander("Show raw data table"):
            st.dataframe(df.tail(50).sort_index(ascending=False))

st.divider()
st.caption(
    "⚠️ This tool is for personal analysis only. It does not provide investment "
    "advice or recommendations of any kind."
)
