import yfinance as yf
import pandas as pd
import numpy as np
import time
import pytz
import os
from datetime import datetime, time as dtime
from colorama import Fore, Style, init
from stocks import FORTUNE_500


init(autoreset=True)

# -----------------------------
# CONFIG
# -----------------------------

CHECK_INTERVAL = 30
TOP_N_TRENDS = 10
CSV_FILE = "stock_snapshot.csv"

BUY_ALERT_THRESHOLD = 85
PRICE_SPIKE_PCT = 3.0  # %

BLOCKS = "▁▂▃▄▅▆▇█"

# -----------------------------
# MARKET STATUS
# -----------------------------

def is_us_market_open():
    eastern = pytz.timezone("US/Eastern")
    now = datetime.now(eastern)
    if now.weekday() >= 5:
        return False
    return dtime(9, 30) <= now.time() <= dtime(16, 0)

# -----------------------------
# INDICATORS
# -----------------------------

def compute_rsi(series, period=14):
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    rs = gain.rolling(period).mean() / loss.rolling(period).mean()
    return (100 - 100 / (1 + rs)).iloc[-1]

def compute_scores(hist):
    close = hist["Close"]
    if len(close) < 30:
        return 50, 50

    sma10 = close.rolling(10).mean().iloc[-1]
    sma30 = close.rolling(30).mean().iloc[-1]
    rsi = compute_rsi(close)
    momentum = close.iloc[-1] - close.iloc[-5]

    buy = sell = 0
    if rsi < 30: buy += 40
    elif rsi > 70: sell += 40

    if sma10 > sma30: buy += 30
    else: sell += 30

    if momentum > 0: buy += 30
    else: sell += 30

    return min(buy, 100), min(sell, 100)

# -----------------------------
# SPARKLINES
# -----------------------------

def sparkline(data, max_points=20):
    if len(data) == 0:
        return ""
    if len(data) > max_points:
        data = [c.mean() for c in np.array_split(data, max_points)]

    lo, hi = min(data), max(data)
    if hi == lo:
        return BLOCKS[0] * len(data)

    return "".join(
        BLOCKS[int((v - lo) / (hi - lo) * (len(BLOCKS) - 1))]
        for v in data
    )

# -----------------------------
# DATA FETCH
# -----------------------------

def fetch_data():
    rows = []

    for ticker, company in FORTUNE_500.items():
        stock = yf.Ticker(ticker)
        hist = stock.history(period="2d", interval="1m")
        if hist.empty:
            continue

        price = hist["Close"].iloc[-1]
        prev = hist["Close"].iloc[-2]
        pct_change = (price - prev) / prev * 100

        buy, sell = compute_scores(hist)

        arrow = "▲" if price > prev else "▼"
        color = Fore.GREEN if buy > sell else Fore.RED

        rows.append({
            "Ticker": ticker,
            "Company": company,
            "Price": round(price, 2),
            "Buy Score": buy,
            "Sell Score": sell,
            "Arrow": arrow,
            "Color": color,
            "Pct Change": round(pct_change, 2),
        })

    df = pd.DataFrame(rows)
    df.sort_values(by=["Buy Score", "Sell Score"], ascending=[False, True], inplace=True)
    return df.reset_index(drop=True)

# -----------------------------
# ALERTS
# -----------------------------

def check_alerts(df):
    for _, r in df.iterrows():
        if r["Buy Score"] >= BUY_ALERT_THRESHOLD:
            print(Fore.YELLOW + f"⚠ BUY ALERT: {r['Ticker']} score {r['Buy Score']}")
        if abs(r["Pct Change"]) >= PRICE_SPIKE_PCT:
            print(Fore.MAGENTA + f"⚡ PRICE SPIKE: {r['Ticker']} {r['Pct Change']}%")

# -----------------------------
# CSV SAVE
# -----------------------------

def save_csv(df):
    df_out = df.copy()
    df_out["Timestamp"] = datetime.now()
    header = not os.path.exists(CSV_FILE)
    df_out.to_csv(CSV_FILE, mode="a", header=header, index=False)

# -----------------------------
# MAIN LOOP (LIVE DASHBOARD)
# -----------------------------

def main():
    ran_once = False

    while True:
        open_now = is_us_market_open()

        if open_now:
            # Only clear screen when market is open
            os.system("cls" if os.name == "nt" else "clear")

        print("📈 US Stock Monitor")
        print("Market:", "OPEN" if open_now else "CLOSED")
        print(datetime.now(), "\n")

        if open_now or not ran_once:
            df = fetch_data()
            save_csv(df)
            check_alerts(df)

            for _, r in df.iterrows():
                print(
                    r["Color"]
                    + f"{r['Ticker']:5} {r['Arrow']} "
                    + f"${r['Price']:>7}  "
                    + f"Buy:{r['Buy Score']:>3}  "
                    + f"Sell:{r['Sell Score']:>3}"
                )

            print("\n📊 Trends (Top Buy Scores)\n")
            for _, r in df.head(TOP_N_TRENDS).iterrows():
                hist = yf.Ticker(r["Ticker"]).history(period="1mo")["Close"]
                print(f"{r['Ticker']}: {sparkline(hist.values)}")

            ran_once = True

        time.sleep(CHECK_INTERVAL)

if __name__ == "__main__":
    main()
