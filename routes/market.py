from fastapi import APIRouter
from services.stock_price import get_stock_price

router = APIRouter(prefix="/market")

WATCHLIST = ["AAPL", "TSLA", "GOOGL", "AMZN", "MSFT", "META", "DOW", "CLSK", "NVDA", "NFLX"]

from services.stock_price import API_CALL_COUNTER, get_stock_price

@router.get("/tickers")
def get_market_tickers():
    results = []

    for symbol in WATCHLIST:
        price_data = get_stock_price(symbol)

        if "error" in price_data:
            continue

        results.append({
            "ticker": symbol,
            "price": price_data["price"],
            "change_percent": price_data["change_percent"]
        })

    #print("FINNHUB API CALLS THIS REQUEST:", API_CALL_COUNTER)

    return results