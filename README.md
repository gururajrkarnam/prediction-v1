# Stock Viewer — Phase 1 Setup Guide (Beginner-Friendly)

This is a personal-use tool that shows candlestick charts with RSI, MACD,
moving averages, and volume for stocks in your own watchlist (NSE stocks).

It runs entirely on your own computer — no hosting, no signup, no cost.

---

## Step 1 — Install Python (if you don't have it)

1. Go to https://www.python.org/downloads/
2. Download Python 3.11 or 3.12 (avoid 3.13 for now — some libraries lag behind).
3. **Windows:** During install, check the box "Add Python to PATH" before clicking Install.
4. **Mac:** You can also use the installer from python.org, or `brew install python@3.11` if you have Homebrew.
5. Verify install by opening a terminal (Command Prompt / PowerShell on Windows,
   Terminal on Mac) and running:
   ```
   python --version
   ```
   You should see something like `Python 3.11.x`. (On some Macs/Linux you may
   need to type `python3` instead of `python`.)

## Step 2 — Get the project files

Unzip/copy the `stock-viewer` folder (containing `app.py`, `requirements.txt`,
this README) to somewhere easy to find, e.g. your Desktop.

## Step 3 — Open a terminal in that folder

- **Windows:** Open the `stock-viewer` folder in File Explorer, click the
  address bar, type `cmd`, press Enter.
- **Mac:** Right-click the `stock-viewer` folder → "New Terminal at Folder"
  (or open Terminal and `cd` into it).

## Step 4 — Create a virtual environment (keeps this project's packages separate from everything else on your computer)

```
python -m venv venv
```

Activate it:

- **Windows (Command Prompt):**
  ```
  venv\Scripts\activate
  ```
- **Mac/Linux:**
  ```
  source venv/bin/activate
  ```

You'll know it worked because your terminal prompt will now show `(venv)` at
the start of the line.

## Step 5 — Install the required packages

```
pip install -r requirements.txt
```

This installs Streamlit (the web app framework), yfinance (stock data),
pandas (data handling), and plotly (charts). It may take a minute or two.

## Step 6 — Run the app

```
streamlit run app.py
```

Your browser should automatically open to `http://localhost:8501` showing
the app. If it doesn't open automatically, copy that URL into your browser.

## Step 7 — Use it

- Use the sidebar to **add a stock** — just type the symbol (e.g. `WIPRO`,
  `TATASTEEL`, `HDFCBANK`) — the app automatically adds the `.NS` suffix
  needed for NSE stocks on Yahoo Finance.
- Click a stock in **"Your stocks"** to view its chart.
- Change the **time period** and **interval** from the sidebar dropdowns.
- Your watchlist is saved automatically to a file called `watchlist.json`
  in the same folder — it will still be there next time you run the app.

## Stopping the app

Go back to the terminal and press `Ctrl + C`.

## Running it again later

You don't need to repeat all the steps — just:
```
cd path/to/stock-viewer
venv\Scripts\activate      (Windows)
source venv/bin/activate   (Mac/Linux)
streamlit run app.py
```

---

## Troubleshooting

**"No data found for [symbol]"**
- Double check the NSE symbol is correct (search it on nseindia.com if unsure).
- Some symbols need special suffixes for indices — e.g. Nifty 50 is `^NSEI`,
  not a `.NS` stock.

**yfinance errors / no internet data**
- yfinance depends on Yahoo Finance being reachable — check your internet
  connection. Occasionally Yahoo changes its API slightly; if this breaks,
  running `pip install --upgrade yfinance` usually fixes it.

**"streamlit: command not found"**
- Make sure your virtual environment is activated (you should see `(venv)`
  in your terminal prompt) before running `streamlit run app.py`.

---

## Phase 4 — Alerts & Backtesting

### Alerts setup

1. Update `requirements.txt` and run `pip install -r requirements.txt` again
   (adds the `requests` package used to send Telegram messages).
2. Run the app, go to the **Alerts** page in the sidebar.
3. Set up Telegram and/or email under "1. Notification setup" — the page
   walks you through creating a Telegram bot if you choose that route.
4. Add one or more rules under "2. Alert rules" (e.g. "TCS: RSI < 30").
5. Click **"Check Now"** any time to manually check your rules and send
   alerts for anything that matches, while the app is open.

### Getting alerts even when the app/browser is closed

The Streamlit app only runs while it's open in your browser. To get alerts
in the background, you need `run_alerts.py` to run on its own schedule.

**Test it manually first:**
```
python run_alerts.py
```
This checks all your saved rules once and prints what it finds.

**Scheduling on Windows (so it runs automatically every 15 minutes):**

1. Press `Win + R`, type `taskschd.msc`, press Enter — this opens Task Scheduler.
2. Click **"Create Basic Task"** (right panel).
3. Name it e.g. "Stock Viewer Alerts", click Next.
4. Trigger: choose **"Daily"**, click Next, set a start time (e.g. 9:15 AM).
5. On the next screen, check **"Open the Properties dialog..."** before clicking Finish.
6. In Properties → **Triggers** tab → edit the trigger → check
   **"Repeat task every"** → set to **15 minutes** → **"for a duration of"** → **6 hours**
   (covers NSE market hours, adjust as you like).
7. Go to the **Actions** tab → edit the action:
   - Program/script: full path to your venv's python.exe, e.g.
     `D:\Stock Viewer\venv\Scripts\python.exe`
   - Add arguments: `run_alerts.py`
   - Start in: `D:\Stock Viewer` (your project folder — important, so it finds `alerts.json` etc.)
8. Click OK, save. You can right-click the task and "Run" to test it immediately.

### Backtesting

Go to the **Backtest** page in the sidebar. Pick a stock, set an entry rule
(when to buy) and exit rule (when to sell), then click **"Run Backtest"**.
You'll see the strategy's hypothetical performance vs. simply buying and
holding, a trade log, and key stats (win rate, max drawdown).

Remember: this shows what a rule *would have* done historically — it's a
sanity check, not a prediction of what it will do going forward.

