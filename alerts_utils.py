"""
Alert utilities: sending Telegram/email messages, and storing your alert
config + rules locally.

⚠️ SECURITY NOTE: alert_config.json stores your Telegram bot token and/or
email password in plain text on your own computer. That's fine for personal,
local use, but never commit this file to a public GitHub repo or share it.
"""

import json
import os
import smtplib
from email.mime.text import MIMEText

import requests

CONFIG_FILE = "alert_config.json"
ALERTS_FILE = "alerts.json"
ALERT_STATE_FILE = "alert_state.json"  # tracks what's already been alerted today


# ---------------------------------------------------------
# CONFIG STORAGE (Telegram/email credentials)
# ---------------------------------------------------------
def load_config() -> dict:
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r") as f:
            return json.load(f)
    return {}


def save_config(cfg: dict):
    with open(CONFIG_FILE, "w") as f:
        json.dump(cfg, f, indent=2)


# ---------------------------------------------------------
# ALERT RULE STORAGE
# ---------------------------------------------------------
def load_alert_rules() -> list:
    if os.path.exists(ALERTS_FILE):
        with open(ALERTS_FILE, "r") as f:
            return json.load(f)
    return []


def save_alert_rules(rules: list):
    with open(ALERTS_FILE, "w") as f:
        json.dump(rules, f, indent=2)


# ---------------------------------------------------------
# ALERT STATE (avoid sending the same alert repeatedly on every check)
# ---------------------------------------------------------
def load_alert_state() -> dict:
    if os.path.exists(ALERT_STATE_FILE):
        with open(ALERT_STATE_FILE, "r") as f:
            return json.load(f)
    return {}


def save_alert_state(state: dict):
    with open(ALERT_STATE_FILE, "w") as f:
        json.dump(state, f, indent=2)


# ---------------------------------------------------------
# SENDING
# ---------------------------------------------------------
def send_telegram(bot_token: str, chat_id: str, message: str):
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    resp = requests.post(url, data={"chat_id": chat_id, "text": message}, timeout=10)
    resp.raise_for_status()
    return resp.json()


def send_email(smtp_host: str, smtp_port: int, smtp_user: str, smtp_password: str, to_email: str, subject: str, body: str):
    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = smtp_user
    msg["To"] = to_email
    with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
        server.starttls()
        server.login(smtp_user, smtp_password)
        server.sendmail(smtp_user, [to_email], msg.as_string())


def send_alert(cfg: dict, message: str):
    """Sends via whichever channels are configured (Telegram and/or email)."""
    results = []

    if cfg.get("telegram_bot_token") and cfg.get("telegram_chat_id"):
        try:
            send_telegram(cfg["telegram_bot_token"], cfg["telegram_chat_id"], message)
            results.append(("Telegram", True, None))
        except Exception as e:
            results.append(("Telegram", False, str(e)))

    if cfg.get("smtp_host") and cfg.get("smtp_user") and cfg.get("smtp_password") and cfg.get("email_to"):
        try:
            send_email(
                cfg["smtp_host"],
                int(cfg.get("smtp_port", 587)),
                cfg["smtp_user"],
                cfg["smtp_password"],
                cfg["email_to"],
                subject="Stock Viewer Alert",
                body=message,
            )
            results.append(("Email", True, None))
        except Exception as e:
            results.append(("Email", False, str(e)))

    return results
