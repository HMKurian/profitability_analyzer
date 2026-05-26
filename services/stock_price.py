
API_CALL_COUNTER = 0
#stock price fetching + caching + TTL
import os
import requests
import pytz
from time import time
from dotenv import load_dotenv
from datetime import datetime, time as dt_time

load_dotenv()


CACHE = {}
TTL_OPEN = 30
TTL_CLOSED = 600
MAX_CACHE_SIZE = 1000



def is_market_open():
    ny_tz = pytz.timezone('America/New_York')
    now = datetime.now(ny_tz)

    if now.weekday() >= 5:
        return False

    market_open = dt_time(hour=9, minute=30)
    market_close = dt_time(hour=16, minute=0)

    return market_open <= now.time() <= market_close


FINNHUB_API_KEY = os.getenv("FINNHUB_API_KEY")


def fetch_price_from_finnhub(symbol: str):
    global API_CALL_COUNTER
    API_CALL_COUNTER += 1
    symbol = symbol.upper()
    url = f"https://finnhub.io/api/v1/quote?symbol={symbol}&token={FINNHUB_API_KEY}"
    response = requests.get(url)
    response.raise_for_status()
    data = response.json()
    return {
        "price": data["c"],
        "change": data["c"] - data['pc'],
        "change_percent": ((data['c'] - data['pc']) / data['pc']) * 100,
        "last_updated": time()
    }

def get_stock_price(symbol: str):
    symbol = symbol.upper()
    now = time()

    MARKET_OPEN = is_market_open()
    ttl = TTL_OPEN if MARKET_OPEN else TTL_CLOSED
    if symbol in CACHE:
        cached_data = CACHE[symbol]
        if now - cached_data["last_updated"] < ttl:
            return {**cached_data, "market_open": MARKET_OPEN}
    try:
        price_data = fetch_price_from_finnhub(symbol)

        if len(CACHE) >= MAX_CACHE_SIZE:
            oldest = min(CACHE.items(), key=lambda x: x[1]["last_updated"])[0]
            del CACHE[oldest]
        CACHE[symbol] = price_data
        return {**price_data, "market_open": MARKET_OPEN}
    except Exception as e:
        if symbol in CACHE:
            return {**CACHE[symbol], "market_open": MARKET_OPEN}
        else:
            return {"error": f"Failed to fetch price for {symbol}: {str(e)}","market_open": MARKET_OPEN}
