"""
Stock Viewer - Signal Dashboard

Combines the indicators from earlier phases (RSI, MACD, moving averages)
into one consolidated view per watchlist stock, so you don't have to check
separate tabs. Also shows what has historically happened after similar
readings for that specific stock.

⚠️ READ THIS: This dashboard shows CURRENT signal readings and HISTORICAL
odds. It is NOT a prediction of future price or timing. A pattern
repeating 70% of the time in the past does not mean it will repeat this
time — markets change, and past patterns can and do stop working without
warning. Use this to understand what's true right now and what has
happened before, not what will definitely happen next.
"""

import pandas as pd
import streamlit as st

from utils import (
    load_watchlist,
    fetch_data_batch,
    add_indicators,
    add_forward_returns,
    historical_condition_stats,
)

st.set_page_config(page_title="Signal Dashboard", layout="wide")
st.title("📊 Signal Dashboard")

st.warning(
    "This shows **current signal readings** and **historical odds for this "
    "specific stock** — not a prediction of future price or exact timing. "
    "Historical patterns can and do fail to repeat. Nothing here should be "
    "read as 'this will happen' — only 'here's what's true now, and what "
    "happened after similar readings before.'"
)

# ---------------------------------------------------------
# SETTINGS
# ---------------------------------------------------------
st.sidebar.header("Dashboard Settings")
lookahead = st.sidebar.slider("Historical lookahead window (trading days)", 5, 20, 10)
period = st.sidebar.selectbox("History used for stats", ["1y", "2y", "3y"], index=1)

watchlist = load_watchlist()

if not watchlist:
    st.info("Your watchlist is empty — add stocks from the Chart Viewer page first.")

# ---------------------------------------------------------
# PER-STOCK SIGNAL SUMMARY
# ---------------------------------------------------------
if watchlist:
    with st.spinner(f"Analyzing {len(watchlist)} stocks..."):
        data_by_ticker = fetch_data_batch(watchlist, period=period, interval="1d")

for ticker in watchlist:
    df = data_by_ticker.get(ticker, pd.DataFrame())

    if df.empty:
        st.warning(
            f"No data available for {ticker} right now. This is usually a "
            f"temporary Yahoo Finance hiccup — try clicking elsewhere in the "
            f"app and coming back, or wait a minute and refresh."
        )
        continue

    df = add_indicators(df)
    df = add_forward_returns(df, days=lookahead)
    latest = df.iloc[-1]
    fwd_col = f"FwdReturn_{lookahead}"

    # -----------------------------------------------------
    # DETERMINE EACH SIGNAL'S CURRENT STATE
    # -----------------------------------------------------
    signals = {}

    if pd.isna(latest["RSI"]):
        signals["RSI"] = ("Not enough data", None)
    elif latest["RSI"] < 30:
        signals["RSI"] = (f"Oversold ({latest['RSI']:.0f})", True)
    elif latest["RSI"] > 70:
        signals["RSI"] = (f"Overbought ({latest['RSI']:.0f})", False)
    else:
        signals["RSI"] = (f"Neutral ({latest['RSI']:.0f})", None)

    if pd.isna(latest["MACD"]) or pd.isna(latest["Signal"]):
        signals["MACD"] = ("Not enough data", None)
    else:
        macd_bullish = latest["MACD"] > latest["Signal"]
        signals["MACD"] = ("Bullish crossover" if macd_bullish else "Bearish crossover", macd_bullish)

    if pd.isna(latest["SMA50"]):
        signals["Price vs SMA50"] = ("Not enough data", None)
    else:
        sma50_bullish = latest["Close"] > latest["SMA50"]
        signals["Price vs SMA50"] = ("Above (bullish)" if sma50_bullish else "Below (bearish)", sma50_bullish)

    if pd.isna(latest["SMA200"]):
        signals["Price vs SMA200"] = ("Not enough data yet", None)
    else:
        sma200_bullish = latest["Close"] > latest["SMA200"]
        signals["Price vs SMA200"] = ("Above (bullish)" if sma200_bullish else "Below (bearish)", sma200_bullish)

    bullish_count = sum(1 for _, v in signals.values() if v is True)
    bearish_count = sum(1 for _, v in signals.values() if v is False)
    total_directional = bullish_count + bearish_count
    neutral_count = len(signals) - total_directional

    if total_directional > 0:
        score_label = f"{bullish_count}/{total_directional} bullish"
    else:
        score_label = "No clear signals"

    # -----------------------------------------------------
    # DISPLAY
    # -----------------------------------------------------
    with st.expander(f"**{ticker}** — ₹{latest['Close']:.2f} — {score_label}", expanded=False):
        cols = st.columns(4)
        for i, (name, (label, is_bullish)) in enumerate(signals.items()):
            if is_bullish is True:
                icon = "🟢"
            elif is_bullish is False:
                icon = "🔴"
            else:
                icon = "⚪"
            cols[i].metric(f"{icon} {name}", label)

        st.markdown("---")
        st.markdown(f"**Historical odds for {ticker} specifically** (last {period}, looking {lookahead} trading days ahead):")

        any_stats_shown = False

        if not pd.isna(latest["RSI"]):
            if latest["RSI"] < 30:
                mask = df["RSI"] < 30
                stats = historical_condition_stats(df, mask, fwd_col)
                if stats["count"] > 0:
                    any_stats_shown = True
                    st.write(
                        f"- RSI has been this oversold **{stats['count']} times** before. "
                        f"Afterward, price was up an average of **{stats['avg_return']}%** over "
                        f"the next {lookahead} trading days, and was positive **{stats['win_rate']}%** of those times."
                    )
            elif latest["RSI"] > 70:
                mask = df["RSI"] > 70
                stats = historical_condition_stats(df, mask, fwd_col)
                if stats["count"] > 0:
                    any_stats_shown = True
                    st.write(
                        f"- RSI has been this overbought **{stats['count']} times** before. "
                        f"Afterward, price was up an average of **{stats['avg_return']}%** over "
                        f"the next {lookahead} trading days, and was positive **{stats['win_rate']}%** of those times."
                    )

        if not any_stats_shown:
            st.caption(
                "No strong historical pattern to show right now (RSI is neutral, "
                "or too few past occurrences in the selected period)."
            )

        st.caption(
            "⚠️ These are historical averages for this one stock over a limited "
            "window — not statistically robust guarantees, and not a forecast."
        )

st.divider()
st.caption(
    "⚠️ This tool is for personal analysis only. It does not provide investment "
    "advice, price predictions, or timing recommendations of any kind."
)
