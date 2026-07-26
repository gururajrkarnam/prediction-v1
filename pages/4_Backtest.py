"""
Stock Viewer - Phase 4b: Backtest

Simulates a simple long-only strategy: buy when your entry rule is true,
sell when your exit rule is true. Shows hypothetical results so you can
sanity-check a strategy idea against history before trusting it with real
money — this is NOT a guarantee of future performance.

Mechanics, so results aren't unrealistically optimistic:
- Signals are evaluated on each day's CLOSE, and trades execute at the
  NEXT day's OPEN (you can't actually trade on the same close you just saw).
- Only one position at a time (fully invested or fully in cash).
- No transaction costs/slippage modeled — real results would be somewhat
  worse than shown here.
"""

import pandas as pd
import streamlit as st
import plotly.graph_objects as go

from utils import load_watchlist, fetch_data, add_indicators, INDICATOR_OPTIONS, OPERATOR_OPTIONS, evaluate_conditions

st.set_page_config(page_title="Backtest", layout="wide")
st.title("🧪 Backtest")

st.caption(
    "⚠️ Hypothetical, historical results only. Past performance of a rule "
    "does not predict future results. This is a sanity-check tool, not "
    "investment advice."
)

# ---------------------------------------------------------
# INPUTS
# ---------------------------------------------------------
watchlist = load_watchlist()
col_a, col_b, col_c = st.columns(3)
with col_a:
    ticker = st.selectbox("Stock", watchlist)
with col_b:
    period = st.selectbox("Backtest period", ["1y", "2y", "3y", "5y"], index=1)
with col_c:
    starting_capital = st.number_input("Starting capital (₹)", value=100000, step=10000)

if "entry_conditions" not in st.session_state:
    st.session_state.entry_conditions = [{"left": "RSI", "op": "<", "right_type": "number", "right": 30}]
if "exit_conditions" not in st.session_state:
    st.session_state.exit_conditions = [{"left": "RSI", "op": ">", "right_type": "number", "right": 70}]


def render_condition_editor(conditions: list, key_prefix: str):
    for i, cond in enumerate(conditions):
        c1, c2, c3, c4 = st.columns([3, 1.5, 1.5, 2])
        with c1:
            left_label = st.selectbox(
                "Indicator", list(INDICATOR_OPTIONS.keys()),
                index=list(INDICATOR_OPTIONS.values()).index(cond["left"]),
                key=f"{key_prefix}_left_{i}",
            )
            cond["left"] = INDICATOR_OPTIONS[left_label]
        with c2:
            cond["op"] = st.selectbox("Op", OPERATOR_OPTIONS, index=OPERATOR_OPTIONS.index(cond["op"]), key=f"{key_prefix}_op_{i}")
        with c3:
            cond["right_type"] = st.selectbox("vs", ["number", "indicator"], key=f"{key_prefix}_rtype_{i}")
        with c4:
            if cond["right_type"] == "number":
                cond["right"] = st.number_input(
                    "Value", value=float(cond["right"]) if isinstance(cond["right"], (int, float)) else 0.0,
                    key=f"{key_prefix}_rval_{i}",
                )
            else:
                right_label = st.selectbox("Indicator", list(INDICATOR_OPTIONS.keys()), key=f"{key_prefix}_rind_{i}")
                cond["right"] = INDICATOR_OPTIONS[right_label]


st.subheader("Entry rule (buy when true)")
render_condition_editor(st.session_state.entry_conditions, "entry")
if st.button("+ Add entry condition"):
    st.session_state.entry_conditions.append({"left": "Close", "op": ">", "right_type": "indicator", "right": "SMA50"})
    st.rerun()

st.subheader("Exit rule (sell when true)")
render_condition_editor(st.session_state.exit_conditions, "exit")
if st.button("+ Add exit condition"):
    st.session_state.exit_conditions.append({"left": "Close", "op": "<", "right_type": "indicator", "right": "SMA50"})
    st.rerun()

st.divider()

# ---------------------------------------------------------
# RUN BACKTEST
# ---------------------------------------------------------
if st.button("▶️ Run Backtest", type="primary"):
    with st.spinner(f"Fetching data and running backtest for {ticker}..."):
        # Fetch extra history before the period so indicators (like SMA200)
        # have valid values from the start of the actual backtest window.
        fetch_period = {"1y": "2y", "2y": "3y", "3y": "5y", "5y": "10y"}[period]
        df = fetch_data(ticker, period=fetch_period, interval="1d")

        if df.empty:
            st.error(f"No data for {ticker}.")
        else:
            df = add_indicators(df)

            # Trim to the actual requested backtest window (keep indicator warm-up before it)
            cutoff_map = {"1y": 252, "2y": 504, "3y": 756, "5y": 1260}
            trading_days = cutoff_map[period]
            backtest_df = df.iloc[-trading_days:].copy()

            # ---------------------------------------------------------
            # SIMULATE TRADES
            # ---------------------------------------------------------
            in_position = False
            entry_price = None
            entry_date = None
            trades = []
            equity_curve = []
            cash = starting_capital
            shares = 0

            rows = list(backtest_df.itertuples())

            for idx in range(len(rows) - 1):  # -1 because we act on NEXT day's open
                row = rows[idx]
                next_row = rows[idx + 1]

                row_dict = {
                    "Close": row.Close, "SMA20": row.SMA20, "SMA50": row.SMA50,
                    "SMA200": row.SMA200, "RSI": row.RSI, "MACD": row.MACD,
                    "Signal": row.Signal, "Volume": row.Volume,
                }

                if not in_position:
                    if evaluate_conditions(row_dict, st.session_state.entry_conditions):
                        entry_price = next_row.Open
                        entry_date = next_row.Index
                        shares = cash / entry_price if entry_price else 0
                        cash = 0
                        in_position = True
                else:
                    if evaluate_conditions(row_dict, st.session_state.exit_conditions):
                        exit_price = next_row.Open
                        exit_date = next_row.Index
                        cash = shares * exit_price
                        trade_return_pct = (exit_price - entry_price) / entry_price * 100
                        trades.append(
                            {
                                "Entry Date": entry_date.date(),
                                "Entry Price": round(entry_price, 2),
                                "Exit Date": exit_date.date(),
                                "Exit Price": round(exit_price, 2),
                                "Return %": round(trade_return_pct, 2),
                                "Holding Days": (exit_date - entry_date).days,
                            }
                        )
                        shares = 0
                        in_position = False

                # Track portfolio value each day (mark-to-market)
                portfolio_value = cash if not in_position else shares * row.Close
                equity_curve.append({"Date": row.Index, "Equity": portfolio_value})

            # If still in a position at the end, mark it as "open" using last close
            if in_position:
                last_close = rows[-1].Close
                open_trade_value = shares * last_close
                unrealized_pct = (last_close - entry_price) / entry_price * 100
                st.info(
                    f"Note: a position opened on {entry_date.date()} is still open "
                    f"at the end of the backtest window (unrealized return: {unrealized_pct:.2f}%)."
                )
            else:
                open_trade_value = cash

            equity_df = pd.DataFrame(equity_curve)

            # Buy & hold benchmark for comparison
            bh_shares = starting_capital / backtest_df.iloc[0]["Close"]
            equity_df["BuyHold"] = bh_shares * backtest_df["Close"].reset_index(drop=True).iloc[: len(equity_df)]

            # ---------------------------------------------------------
            # METRICS
            # ---------------------------------------------------------
            final_value = open_trade_value
            total_return_pct = (final_value - starting_capital) / starting_capital * 100
            bh_final = equity_df["BuyHold"].iloc[-1] if not equity_df.empty else starting_capital
            bh_return_pct = (bh_final - starting_capital) / starting_capital * 100

            num_trades = len(trades)
            wins = [t for t in trades if t["Return %"] > 0]
            win_rate = (len(wins) / num_trades * 100) if num_trades else 0
            avg_return = (sum(t["Return %"] for t in trades) / num_trades) if num_trades else 0

            # Max drawdown
            if not equity_df.empty:
                running_max = equity_df["Equity"].cummax()
                drawdown = (equity_df["Equity"] - running_max) / running_max * 100
                max_dd = drawdown.min()
            else:
                max_dd = 0

            col1, col2, col3, col4 = st.columns(4)
            col1.metric("Strategy Return", f"{total_return_pct:.1f}%", f"vs Buy&Hold {bh_return_pct:.1f}%")
            col2.metric("Number of Trades", num_trades)
            col3.metric("Win Rate", f"{win_rate:.0f}%")
            col4.metric("Max Drawdown", f"{max_dd:.1f}%")

            st.divider()

            # ---------------------------------------------------------
            # EQUITY CURVE CHART
            # ---------------------------------------------------------
            st.subheader("Equity Curve: Strategy vs Buy & Hold")
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=equity_df["Date"], y=equity_df["Equity"], name="Strategy", line=dict(color="steelblue")))
            fig.add_trace(go.Scatter(x=equity_df["Date"], y=equity_df["BuyHold"], name="Buy & Hold", line=dict(color="gray", dash="dash")))
            fig.update_layout(height=450, xaxis_title="Date", yaxis_title="Portfolio Value (₹)")
            st.plotly_chart(fig, use_container_width=True)

            # ---------------------------------------------------------
            # TRADE LOG
            # ---------------------------------------------------------
            st.subheader(f"Trade Log ({num_trades} completed trades)")
            if trades:
                st.dataframe(pd.DataFrame(trades), use_container_width=True)
            else:
                st.info("No completed trades in this period — try a longer period or looser conditions.")
