"""
Stock Viewer - Phase 4a: Alerts

Configure Telegram/email delivery, and define rules like
"AAPL: RSI < 30" that you want to be notified about.

⚠️ IMPORTANT: This page lets you check your rules manually (the "Check Now"
button) and test your notification setup. But it does NOT run in the
background while your browser is closed — Streamlit only runs when the
app is open. For alerts that fire even when you're not looking at the app,
see run_alerts.py and the scheduling instructions in the README.
"""

import pandas as pd
import streamlit as st

from utils import load_watchlist, fetch_data, add_indicators, INDICATOR_OPTIONS, OPERATOR_OPTIONS, evaluate_conditions
from alerts_utils import load_config, save_config, load_alert_rules, save_alert_rules, send_alert

st.set_page_config(page_title="Alerts", layout="wide")
st.title("🔔 Alerts")

if "alert_config" not in st.session_state:
    st.session_state.alert_config = load_config()

if "alert_rules" not in st.session_state:
    st.session_state.alert_rules = load_alert_rules()

# ---------------------------------------------------------
# SECTION 1 - NOTIFICATION SETUP
# ---------------------------------------------------------
st.subheader("1. Notification setup")

tab_telegram, tab_email = st.tabs(["📱 Telegram", "📧 Email"])

with tab_telegram:
    st.markdown(
        "**One-time setup:**\n"
        "1. In Telegram, message **@BotFather** → send `/newbot` → follow "
        "the prompts → copy the **bot token** it gives you.\n"
        "2. Send any message to your new bot (search its username and say hi).\n"
        "3. Open this URL in your browser (replace `<TOKEN>`): "
        "`https://api.telegram.org/bot<TOKEN>/getUpdates` — find `\"chat\":{\"id\":` "
        "in the response, that number is your **chat ID**."
    )
    bot_token = st.text_input(
        "Bot token", value=st.session_state.alert_config.get("telegram_bot_token", ""), type="password"
    )
    chat_id = st.text_input("Chat ID", value=st.session_state.alert_config.get("telegram_chat_id", ""))

    if st.button("💾 Save Telegram settings"):
        st.session_state.alert_config["telegram_bot_token"] = bot_token
        st.session_state.alert_config["telegram_chat_id"] = chat_id
        save_config(st.session_state.alert_config)
        st.success("Saved.")

    if st.button("Send test Telegram message"):
        results = send_alert(st.session_state.alert_config, "✅ Test alert from Stock Viewer")
        for channel, ok, err in results:
            if channel == "Telegram":
                st.success("Sent!") if ok else st.error(f"Failed: {err}")

with tab_email:
    st.markdown(
        "**For Gmail:** use smtp.gmail.com, port 587, and an "
        "[App Password](https://myaccount.google.com/apppasswords) "
        "(not your normal Gmail password — Gmail blocks regular passwords for this)."
    )
    smtp_host = st.text_input("SMTP host", value=st.session_state.alert_config.get("smtp_host", "smtp.gmail.com"))
    smtp_port = st.number_input("SMTP port", value=int(st.session_state.alert_config.get("smtp_port", 587)))
    smtp_user = st.text_input("Your email address", value=st.session_state.alert_config.get("smtp_user", ""))
    smtp_password = st.text_input("App password", value=st.session_state.alert_config.get("smtp_password", ""), type="password")
    email_to = st.text_input("Send alerts to", value=st.session_state.alert_config.get("email_to", ""))

    if st.button("💾 Save Email settings"):
        st.session_state.alert_config.update(
            {
                "smtp_host": smtp_host,
                "smtp_port": smtp_port,
                "smtp_user": smtp_user,
                "smtp_password": smtp_password,
                "email_to": email_to,
            }
        )
        save_config(st.session_state.alert_config)
        st.success("Saved.")

    if st.button("Send test email"):
        results = send_alert(st.session_state.alert_config, "Test alert from Stock Viewer")
        for channel, ok, err in results:
            if channel == "Email":
                st.success("Sent!") if ok else st.error(f"Failed: {err}")

st.divider()

# ---------------------------------------------------------
# SECTION 2 - ALERT RULES
# ---------------------------------------------------------
st.subheader("2. Alert rules")
st.caption("Each rule watches ONE stock for a condition. Multiple conditions in a rule are combined with AND.")

watchlist = load_watchlist()

if "new_rule_conditions" not in st.session_state:
    st.session_state.new_rule_conditions = [{"left": "RSI", "op": "<", "right_type": "number", "right": 30}]

with st.expander("➕ Add a new alert rule", expanded=len(st.session_state.alert_rules) == 0):
    rule_ticker = st.selectbox("Stock", watchlist, key="new_rule_ticker")
    rule_name = st.text_input("Rule name (optional)", placeholder="e.g. Oversold alert", key="new_rule_name")

    for i, cond in enumerate(st.session_state.new_rule_conditions):
        c1, c2, c3, c4 = st.columns([3, 1.5, 1.5, 2])
        with c1:
            left_label = st.selectbox(
                "Indicator", list(INDICATOR_OPTIONS.keys()),
                index=list(INDICATOR_OPTIONS.values()).index(cond["left"]), key=f"new_left_{i}"
            )
            cond["left"] = INDICATOR_OPTIONS[left_label]
        with c2:
            cond["op"] = st.selectbox("Operator", OPERATOR_OPTIONS, index=OPERATOR_OPTIONS.index(cond["op"]), key=f"new_op_{i}")
        with c3:
            cond["right_type"] = st.selectbox("Compare to", ["number", "indicator"], key=f"new_rtype_{i}")
        with c4:
            if cond["right_type"] == "number":
                cond["right"] = st.number_input("Value", value=float(cond["right"]) if isinstance(cond["right"], (int, float)) else 30.0, key=f"new_rval_{i}")
            else:
                right_label = st.selectbox("Indicator", list(INDICATOR_OPTIONS.keys()), key=f"new_rind_{i}")
                cond["right"] = INDICATOR_OPTIONS[right_label]

    if st.button("+ Add another condition to this rule"):
        st.session_state.new_rule_conditions.append({"left": "Close", "op": ">", "right_type": "indicator", "right": "SMA200"})
        st.rerun()

    if st.button("✅ Save this rule", type="primary"):
        new_rule = {
            "ticker": rule_ticker,
            "name": rule_name or f"{rule_ticker} rule",
            "conditions": st.session_state.new_rule_conditions,
        }
        st.session_state.alert_rules.append(new_rule)
        save_alert_rules(st.session_state.alert_rules)
        st.session_state.new_rule_conditions = [{"left": "RSI", "op": "<", "right_type": "number", "right": 30}]
        st.success("Rule saved.")
        st.rerun()

st.divider()
st.markdown("**Your saved rules:**")

if not st.session_state.alert_rules:
    st.info("No rules yet — add one above.")
else:
    for i, rule in enumerate(st.session_state.alert_rules):
        cond_text = " AND ".join(
            f"{c['left']} {c['op']} {c['right']}" for c in rule["conditions"]
        )
        col1, col2 = st.columns([5, 1])
        col1.write(f"**{rule['name']}** — {rule['ticker']}: {cond_text}")
        if col2.button("🗑️ Delete", key=f"del_rule_{i}"):
            st.session_state.alert_rules.pop(i)
            save_alert_rules(st.session_state.alert_rules)
            st.rerun()

st.divider()

# ---------------------------------------------------------
# SECTION 3 - CHECK NOW (manual trigger, while the app is open)
# ---------------------------------------------------------
st.subheader("3. Check rules now")
st.caption(
    "This checks your rules right now and sends an alert for anything that "
    "matches. For automatic checking even when the app isn't open, set up "
    "run_alerts.py on a schedule (see README)."
)

if st.button("▶️ Check Now", type="primary"):
    if not st.session_state.alert_rules:
        st.warning("No rules to check.")
    else:
        with st.spinner("Checking rules..."):
            for rule in st.session_state.alert_rules:
                df = fetch_data(rule["ticker"], period="1y", interval="1d")
                if df.empty:
                    st.warning(f"{rule['name']}: couldn't fetch data for {rule['ticker']}")
                    continue
                df = add_indicators(df)
                latest = df.iloc[-1]

                if evaluate_conditions(latest, rule["conditions"]):
                    message = f"🔔 {rule['name']} triggered for {rule['ticker']} (Close: {latest['Close']:.2f})"
                    st.success(message)
                    results = send_alert(st.session_state.alert_config, message)
                    for channel, ok, err in results:
                        if ok:
                            st.caption(f"✅ Sent via {channel}")
                        else:
                            st.caption(f"❌ {channel} failed: {err}")
                    if not results:
                        st.caption("No notification channels configured (see Section 1).")
                else:
                    st.write(f"⚪ {rule['name']}: not triggered")
