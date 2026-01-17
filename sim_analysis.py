import yfinance as yf
import pandas as pd
import numpy as np
import time
import pytz
from datetime import datetime, time as dtime

# -----------------------------
# CONFIG
# -----------------------------

CHECK_INTERVAL = 30
TOP_N_TRENDS = 10   # show trends only for top N buy scores

BLOCKS = "▁▂▃▄▅▆▇█"

# ~100 Fortune 500 / mega-cap stocks
FORTUNE_500 = {
    "AAPL": "Apple Inc.",
    "MSFT": "Microsoft Corp.",
    "GOOGL": "Alphabet Inc.",
    "AMZN": "Amazon.com Inc.",
    "META": "Meta Platforms Inc.",
    "NVDA": "NVIDIA Corp.",
    "TSLA": "Tesla Inc.",
    "JPM": "JPMorgan Chase & Co.",
    "V": "Visa Inc.",
    "MA": "Mastercard Inc.",
    "WMT": "Walmart Inc.",
    "COST": "Costco Wholesale Corp.",
    "HD": "Home Depot Inc.",
    "KO": "Coca-Cola Co.",
    "PEP": "PepsiCo Inc.",
    "DIS": "Walt Disney Co.",
    "NFLX": "Netflix Inc.",
    "CSCO": "Cisco Systems Inc.",
    "INTC": "Intel Corp.",
    "AMD": "Advanced Micro Devices",
    "IBM": "IBM Corp.",
    "ORCL": "Oracle Corp.",
    "CRM": "Salesforce Inc.",
    "ADBE": "Adobe Inc.",
    "BAC": "Bank of America",
    "WFC": "Wells Fargo",
    "GS": "Goldman Sachs",
    "MS": "Morgan Stanley",
    "UNH": "UnitedHealth Group",
    "CVX": "Chevron Corp.",
    "XOM": "Exxon Mobil",
    "PFE": "Pfizer Inc.",
    "MRK": "Merck & Co.",
    "ABBV": "AbbVie Inc.",
    "LLY": "Eli Lilly",
    "AVGO": "Broadcom Inc.",
    "QCOM": "Qualcomm Inc.",
    "TXN": "Texas Instruments",
    "NKE": "Nike Inc.",
    "MCD": "McDonald's",
    "UPS": "UPS",
    "CAT": "Caterpillar",
    "BA": "Boeing",
    "GE": "General Electric",
    "NOW": "ServiceNow",
    "PLTR": "Palantir",
    "SHOP": "Shopify",
    "UBER": "Uber Technologies",
    "ABNB": "Airbnb",
    "BLK": "BlackRock",
    "AXP": "American Express",
    "VZ": "Verizon",
    "TMUS": "T-Mobile",
    "RTX": "RTX Corp.",
    "LMT": "Lockheed Martin",
    "AMAT": "Applied Materials",
    "MU": "Micron Technology"
}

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

    avg_gain = gain.rolling(period).mean()
    avg_loss = loss.rolling(period).mean()

    rs = avg_gain / avg_loss
    rsi = 100 - (100 / (1 + rs))
    return rsi.iloc[-1]

def compute_scores(hist):
    close = hist["Close"]

    if len(close) < 50:
        return 50, 50

    sma_10 = close.rolling(10).mean().iloc[-1]
    sma_30 = close.rolling(30).mean().iloc[-1]
    rsi = compute_rsi(close)
    momentum = close.iloc[-1] - close.iloc[-10]

    buy = 0
    sell = 0

    if rsi < 30:
        buy += 40
    elif rsi > 70:
        sell += 40

    if sma_10 > sma_30:
        buy += 30
    else:
        sell += 30

    if momentum > 0:
        buy += 30
    else:
        sell += 30

    return min(buy, 100), min(sell, 100)

# -----------------------------
# SPARKLINE UTILS
# -----------------------------

def sparkline(data, max_points=20):
    if len(data) == 0:
        return ""

    if len(data) > max_points:
        chunks = np.array_split(data, max_points)
        data = [c.mean() for c in chunks]

    min_v = min(data)
    max_v = max(data)

    if max_v == min_v:
        return BLOCKS[0] * len(data)

    scaled = [
        int((v - min_v) / (max_v - min_v) * (len(BLOCKS) - 1))
        for v in data
    ]

    return "".join(BLOCKS[i] for i in scaled)

def get_trends(ticker):
    stock = yf.Ticker(ticker)
    return {
        "7d": stock.history(period="7d")["Close"],
        "30d": stock.history(period="1mo")["Close"],
        "6mo": stock.history(period="6mo")["Close"],
        "1y": stock.history(period="1y")["Close"],
    }

# -----------------------------
# DATA FETCH
# -----------------------------

def fetch_data():
    rows = []

    for ticker, company in FORTUNE_500.items():
        try:
            stock = yf.Ticker(ticker)
            hist = stock.history(period="2d", interval="1m")

            if hist.empty:
                continue

            price = round(hist["Close"].iloc[-1], 2)
            buy, sell = compute_scores(hist)

            rows.append({
                "Ticker": ticker,
                "Company": company,
                "Live Price ($)": price,
                "Buy Score": buy,
                "Sell Score": sell
            })

        except Exception as e:
            print(f"[ERROR] {ticker}: {e}")

    df = pd.DataFrame(rows)
    df.sort_values(by=["Buy Score", "Sell Score"], ascending=[False, True], inplace=True)
    return df.reset_index(drop=True)

# -----------------------------
# MAIN LOOP
# -----------------------------

def main():
    print("📈 US Stock Market Live Crawler (Ranked + Trendlines)\n")
    ran_once = False

    while True:
        open_now = is_us_market_open()

        if open_now or not ran_once:
            print(f"\n🕒 Market {'OPEN' if open_now else 'CLOSED (one crawl)'}")
            print(datetime.now(pytz.timezone("US/Eastern")), "\n")

            df = fetch_data()
            print(df.to_string(index=False))

            # 🔥 TRENDLINES (Top N)
            print("\n📊 Price Trends (Top Buy Scores)\n")

            for _, row in df.head(TOP_N_TRENDS).iterrows():
                ticker = row["Ticker"]
                print(f"{ticker} — {row['Company']}")
                print(f"Price: ${row['Live Price ($)']} | Buy: {row['Buy Score']} | Sell: {row['Sell Score']}")

                try:
                    trends = get_trends(ticker)
                    for period, prices in trends.items():
                        line = sparkline(prices.values)
                        print(f"{period:<4}: {line}")
                except Exception:
                    print("Trend unavailable")

                print()

            ran_once = True

        time.sleep(CHECK_INTERVAL)

# -----------------------------
# ENTRY
# -----------------------------

if __name__ == "__main__":
    main()
