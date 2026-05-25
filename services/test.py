import os
import finnhub
import requests
from dotenv import load_dotenv


load_dotenv()
FINNHUB_API_KEY = os.getenv("FINNHUB_API_KEY")

#finnhub_client = finnhub.Client(api_key=FINNHUB_API_KEY)

#low priority for now
#print(finnhub_client.symbol_lookup('clover'))


#buy/sell/hold recommendations
#print(finnhub_client.recommendation_trends('CLOV'))

#company news
#print(finnhub_client.company_news('AAPL', _from="2026-05-14", to="2026-05-16"))

#future and past earnings date
#print(finnhub_client.earnings_calendar(_from="2026-05-16", to="2027-05-16", symbol="AAPL", international=False))

#insider transactions (transactions code based)
#print(finnhub_client.stock_insider_transactions('AAPL', '2026-4-14', '2026-05-14'))

#company competitions
#print(finnhub_client.company_peers('AAPL', grouping='industry'))


# url = 'https://finnhub.io/api/v1/stock/peers'
# params = {
#     'symbol' : 'AAPL',
#     'grouping' : 'sector',
#     'token' : FINNHUB_API_KEY

# }

# response = requests.get(url, params=params)

# print(response.json())



import requests
from services.analysis import analyze_company

def peer_comparisons(ticker):
    url = 'https://finnhub.io/api/v1/stock/peers'

    params = {
        'symbol': ticker,
        'grouping': 'sector',
        'token': FINNHUB_API_KEY
    }

    response = requests.get(url, params=params)
    peers = response.json()

    results = []

    for peer in peers:
        
        if peer == ticker:
            continue

        analysis = analyze_company(peer)

        results.append({
            "ticker": peer,
            "net_margin": analysis["ratios"]["net_margin"]
        })

        if len(results) == 3:
            break
        

    return results
    # response.json()




#print(peer_comparisons('CLOV'))

from datetime import datetime, timedelta

def earnings_calendar(ticker):
    url = 'https://finnhub.io/api/v1/calendar/earnings'
    today = datetime.today()
    
    # --- Future earnings: today → 6 months ahead ---
    future_params = {
        'symbol': ticker,
        'from': today.strftime('%Y-%m-%d'),
        'to': (today + timedelta(days=180)).strftime('%Y-%m-%d'),
        'token': FINNHUB_API_KEY
    }

    # --- Past earnings: 3 months back → today ---
    past_params = {
        'symbol': ticker,
        'from': (today - timedelta(days=90)).strftime('%Y-%m-%d'),
        'to': today.strftime('%Y-%m-%d'),
        'token': FINNHUB_API_KEY
    }

    future_data = requests.get(url, params=future_params).json()
    past_data = requests.get(url, params=past_params).json()

    future_earnings = future_data.get('earningsCalendar', [])
    past_earnings = past_data.get('earningsCalendar', [])

    # Next upcoming earnings (earliest future date)
    next_earnings = future_earnings[0] if future_earnings else None

    # Most recent past earnings (latest past date)
    previous_earnings = past_earnings[-1] if past_earnings else None

    return {
        'next': next_earnings,      # has: date, epsEstimate, revenueEstimate, hour
        'previous': previous_earnings  # has: date, epsActual, revenueActual, quarter, year
    }



def insider_transactions(ticker):
    url = 'https://finnhub.io/api/v1/stock/insider-transactions'

    params = {
        'symbol': ticker, 
        'from': (datetime.today() - timedelta(days=90)).strftime('%Y-%m-%d'),
        'to': datetime.today().strftime('%Y-%m-%d'),
        'token': FINNHUB_API_KEY
    }
    response = requests.get(url, params=params) 
    data = response.json()
    symbol, buys, sells, net_shares, last_3 = parse_insider_transactions(data)

    return {
        "symbol": symbol,
        "summary": {
            "buys": len(buys),
            "sells": len(sells),
            "net_shares": net_shares
        },
        "recent_transactions": [
            {
                "name": t["name"],
                "type": "BUY" if t["change"] > 0 else "SELL",
                "shares": abs(t["change"]),
                "value": abs(t["change"]) * t["transactionPrice"] if t["transactionPrice"] else None,
                "date": t["transactionDate"]
            }
            for t in last_3
        ]
    }



MEANINGFUL_CODES = {"P", "S"}
 
 
def parse_insider_transactions(response):
    symbol = response.get("symbol", "N/A")
    raw = response.get("data", [])
    cutoff = datetime.today() - timedelta(days=180)  # 6-month window
 
    # Filter to meaningful codes only and within the last 6 months
    filtered = [
        t for t in raw
        if t.get("transactionCode") in MEANINGFUL_CODES
        and datetime.strptime(t["transactionDate"], "%Y-%m-%d") >= cutoff
    ]
 
    # --- Summary: buys, sells, net shares ---
    buys  = [t for t in filtered if t["change"] > 0]
    sells = [t for t in filtered if t["change"] < 0]
    net_shares = sum(t["change"] for t in filtered)
 
    # --- Last 3 transactions (most recent first) ---
    sorted_txns = sorted(filtered, key=lambda t: t["transactionDate"], reverse=True)
    last_3 = sorted_txns[:3]
 
    return symbol, buys, sells, net_shares, last_3
 
 
def format_value(change, price):
    if price is None or price == 0:
        return "N/A"
    return f"${abs(change * price):,.0f}"
 
 
def display_insider_activity(response):
    symbol, buys, sells, net_shares, last_3 = parse_insider_transactions(response)
 
    net_label = f"+{net_shares:,}" if net_shares >= 0 else f"{net_shares:,}"
 
    print("=" * 55)
    print(f"  Insider Activity — {symbol}  (last 6 months)")
    print("=" * 55)
    print(f"  🟢 {len(buys)} Buys    🔴 {len(sells)} Sells    Net shares: {net_label}")
    print("-" * 55)
 
    if not last_3:
        print("  No meaningful transactions found.")
    else:
        print(f"  {'Name':<22} {'Type':<6} {'Shares':>9} {'Value':>10}  {'Date'}")
        print("  " + "-" * 53)
        for t in last_3:
            name  = t["name"][:21]
            txn_type = "BUY" if t["change"] > 0 else "SELL"
            shares = f"{abs(t['change']):,}"
            value  = format_value(t["change"], t.get("transactionPrice"))
            date   = t["transactionDate"]
            print(f"  {name:<22} {txn_type:<6} {shares:>9} {value:>10}  {date}")
 
    print("=" * 55)



def company_news(ticker):
    url = 'https://finnhub.io/api/v1/company-news'

    params = {
        'symbol':ticker, 
        'from': (datetime.today() - timedelta(days=30)).strftime('%Y-%m-%d'),
        'to': datetime.today().strftime('%Y-%m-%d'),
        'token': FINNHUB_API_KEY
    }
    response = requests.get(url, params=params)

    return response.json()

