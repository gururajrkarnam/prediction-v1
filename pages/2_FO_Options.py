"""
Stock Viewer - Phase 3: F&O / Options Chain

Options chain viewer with OI, IV, PCR, and max pain for NSE index/stock options.
Uses the `nse` Python library (see nse_options.py for details/caveats).
"""

import pandas as pd
import streamlit as st
import plotly.graph_objects as go

from nse_options import (
    INDEX_SYMBOLS,
    get_raw_option_chain,
    get_expiry_dates,
    get_compiled_chain,
    compiled_chain_to_dataframe,
)

st.set_page_config(page_title="F&O - Options Chain", layout="wide")
st.title("⚙️ F&O — Options Chain")

# ---------------------------------------------------------
# SIDEBAR - SYMBOL SELECTION
# ---------------------------------------------------------
st.sidebar.header("Options Chain Settings")

symbol_type = st.sidebar.radio("Type", ["Index", "Stock"])

if symbol_type == "Index":
    symbol = st.sidebar.selectbox("Index", INDEX_SYMBOLS)
    is_index = True
else:
    symbol = st.sidebar.text_input("Stock symbol (NSE, no .NS suffix)", placeholder="RELIANCE").strip().upper()
    is_index = False

fetch_clicked = st.sidebar.button("🔄 Fetch / Refresh Option Chain", type="primary")

st.sidebar.caption(
    "Data is cached for 60 seconds. Avoid clicking refresh too rapidly — "
    "NSE may temporarily block requests that come too fast."
)

# ---------------------------------------------------------
# FETCH RAW DATA (to get list of expiries)
# ---------------------------------------------------------
if "fo_raw_data" not in st.session_state:
    st.session_state.fo_raw_data = None

if fetch_clicked and symbol:
    with st.spinner(f"Fetching option chain for {symbol}..."):
        try:
            raw = get_raw_option_chain(symbol, is_index)
            st.session_state.fo_raw_data = raw
            st.session_state.fo_symbol = symbol
            st.session_state.fo_is_index = is_index
        except Exception as e:
            st.error(
                f"Couldn't fetch option chain for {symbol}: {e}\n\n"
                "This can happen if NSE is temporarily rate-limiting requests, "
                "or if the symbol doesn't have F&O contracts available. "
                "Wait a bit and try again."
            )
            st.session_state.fo_raw_data = None

# ---------------------------------------------------------
# MAIN DISPLAY
# ---------------------------------------------------------
if not symbol:
    st.info("Enter a stock symbol in the sidebar, then click Fetch.")
elif st.session_state.fo_raw_data is None:
    st.info("Click '🔄 Fetch / Refresh Option Chain' in the sidebar to load data.")
else:
    raw = st.session_state.fo_raw_data
    expiries = get_expiry_dates(raw)

    if not expiries:
        st.error("No expiry dates found — the symbol may not have active F&O contracts.")
    else:
        expiry = st.selectbox("Expiry date", expiries)

        with st.spinner("Calculating PCR and max pain..."):
            try:
                compiled = get_compiled_chain(
                    st.session_state.fo_symbol, st.session_state.fo_is_index, expiry
                )
            except Exception as e:
                st.error(f"Couldn't compile option chain: {e}")
                compiled = None

        if compiled:
            df = compiled_chain_to_dataframe(compiled)

            spot = compiled.get("underlying")
            atm = compiled.get("atm")
            max_pain = compiled.get("maxpain")
            pcr = compiled.get("pcr")
            max_coi_strike = compiled.get("maxCoi")
            max_poi_strike = compiled.get("maxPoi")

            col1, col2, col3, col4 = st.columns(4)
            col1.metric("Spot Price", f"₹{spot:.2f}" if spot else "N/A")
            col2.metric("ATM Strike", f"{atm:.0f}" if atm else "N/A")
            col3.metric("PCR (OI-based)", f"{pcr}" if pcr is not None else "N/A")
            col4.metric("Max Pain Strike", f"{max_pain:.0f}" if max_pain else "N/A")

            st.caption(
                f"Max Call OI strike: {max_coi_strike} · Max Put OI strike: {max_poi_strike} "
                f"· As of: {compiled.get('timestamp', 'N/A')}"
            )

            st.divider()

            if df.empty:
                st.warning("No option chain rows returned for this expiry.")
            else:
                # -----------------------------------------------------
                # OPTION CHAIN TABLE (highlight ATM row)
                # -----------------------------------------------------
                st.subheader("Option Chain")

                display_df = df[
                    ["CE_OI", "CE_ChgOI", "CE_IV", "CE_LTP", "Strike", "PE_LTP", "PE_IV", "PE_ChgOI", "PE_OI", "PCR"]
                ].rename(
                    columns={
                        "CE_OI": "CE OI",
                        "CE_ChgOI": "CE Chg OI",
                        "CE_IV": "CE IV",
                        "CE_LTP": "CE LTP",
                        "PE_LTP": "PE LTP",
                        "PE_IV": "PE IV",
                        "PE_ChgOI": "PE Chg OI",
                        "PE_OI": "PE OI",
                    }
                )

                def highlight_atm(row):
                    if atm and row["Strike"] == atm:
                        return ["background-color: #FFF3B0"] * len(row)
                    return [""] * len(row)

                st.dataframe(
                    display_df.style.apply(highlight_atm, axis=1),
                    use_container_width=True,
                    height=500,
                )

                st.divider()

                # -----------------------------------------------------
                # OI DISTRIBUTION CHART
                # -----------------------------------------------------
                st.subheader("Open Interest by Strike")
                fig_oi = go.Figure()
                fig_oi.add_trace(go.Bar(x=df["Strike"], y=df["CE_OI"], name="Call OI", marker_color="crimson"))
                fig_oi.add_trace(go.Bar(x=df["Strike"], y=df["PE_OI"], name="Put OI", marker_color="seagreen"))
                fig_oi.update_layout(barmode="group", height=400, xaxis_title="Strike", yaxis_title="Open Interest")
                st.plotly_chart(fig_oi, use_container_width=True)

                # -----------------------------------------------------
                # OI CHANGE CHART
                # -----------------------------------------------------
                st.subheader("Change in Open Interest by Strike")
                fig_chg = go.Figure()
                fig_chg.add_trace(go.Bar(x=df["Strike"], y=df["CE_ChgOI"], name="Call Chg OI", marker_color="crimson"))
                fig_chg.add_trace(go.Bar(x=df["Strike"], y=df["PE_ChgOI"], name="Put Chg OI", marker_color="seagreen"))
                fig_chg.update_layout(barmode="group", height=400, xaxis_title="Strike", yaxis_title="Change in OI")
                st.plotly_chart(fig_chg, use_container_width=True)

                # -----------------------------------------------------
                # PCR BY STRIKE CHART
                # -----------------------------------------------------
                st.subheader("Put-Call Ratio by Strike")
                fig_pcr = go.Figure()
                fig_pcr.add_trace(go.Bar(x=df["Strike"], y=df["PCR"], marker_color="steelblue"))
                fig_pcr.add_hline(y=1, line_dash="dash", line_color="gray")
                fig_pcr.update_layout(height=350, xaxis_title="Strike", yaxis_title="PCR")
                st.plotly_chart(fig_pcr, use_container_width=True)

                st.caption(
                    "⚠️ Max pain is the strike where option writers collectively lose "
                    "the least if price settles there at expiry. It's a widely watched "
                    "heuristic, not a prediction — treat it as one input, not a signal."
                )

st.divider()
st.caption(
    "⚠️ This tool is for personal analysis only. It does not provide investment "
    "advice or recommendations of any kind. Options trading carries significant risk."
)
