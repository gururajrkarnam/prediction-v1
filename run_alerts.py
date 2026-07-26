"""
run_alerts.py — checks your saved alert rules and sends notifications.

This is a SEPARATE script from the Streamlit app on purpose: Streamlit only
runs code while your browser tab is open. To get alerts even when you're not
looking at the app, you need something that runs on its own schedule —
that's what this script is for.

USAGE (manual, one-off run):
    python run_alerts.py

USAGE (scheduled, e.g. every 15 minutes during market hours):
    See the "Scheduling on Windows" section in README.md — it uses Windows
    Task Scheduler to run this script automatically.

Each rule is only alerted ONCE PER DAY (tracked in alert_state.json) so you
don't get spammed every time the scheduler runs while a condition stays true.
"""

from datetime import date

from utils import fetch_data, add_indicators, evaluate_conditions
from alerts_utils import (
    load_config,
    load_alert_rules,
    load_alert_state,
    save_alert_state,
    send_alert,
)


def main():
    config = load_config()
    rules = load_alert_rules()
    state = load_alert_state()
    today_str = date.today().isoformat()

    if not rules:
        print("No alert rules configured. Add some from the Alerts page in the app first.")
        return

    if not config:
        print("⚠️ No notification channels configured yet (Telegram/email). "
              "Rules will be checked, but nothing will be sent. "
              "Set this up from the Alerts page in the app.")

    for i, rule in enumerate(rules):
        rule_key = f"rule_{i}_{rule['ticker']}"
        already_alerted_today = state.get(rule_key) == today_str

        print(f"Checking: {rule['name']} ({rule['ticker']})...")

        try:
            df = fetch_data(rule["ticker"], period="6mo", interval="1d")
            if df.empty:
                print(f"  ⚠️ No data returned for {rule['ticker']}, skipping.")
                continue

            df = add_indicators(df)
            latest = df.iloc[-1]

            if evaluate_conditions(latest, rule["conditions"]):
                if already_alerted_today:
                    print(f"  ✅ Condition met, but already alerted today — skipping to avoid spam.")
                else:
                    message = f"🔔 {rule['name']} triggered for {rule['ticker']} (Close: {latest['Close']:.2f})"
                    print(f"  🔔 TRIGGERED: {message}")
                    results = send_alert(config, message)
                    for channel, ok, err in results:
                        print(f"     {channel}: {'sent' if ok else f'FAILED - {err}'}")
                    state[rule_key] = today_str
            else:
                print("  ⚪ Not triggered.")
                # Reset so a fresh trigger tomorrow (or later today, if the
                # condition goes false then true again) will alert again.
                if rule_key in state:
                    del state[rule_key]

        except Exception as e:
            print(f"  ❌ Error checking {rule['ticker']}: {e}")

    save_alert_state(state)
    print("Done.")


if __name__ == "__main__":
    main()
