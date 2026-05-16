import os
import finnhub
from dotenv import load_dotenv


load_dotenv()
FINNHUB_API_KEY = os.getenv("FINNHUB_API_KEY")

finnhub_client = finnhub.Client(api_key=FINNHUB_API_KEY)
#print(finnhub_client.symbol_lookup('clover'))

#print(finnhub_client.recommendation_trends('CLOV'))
#print(finnhub_client.company_news('AAPL', _from="2026-05-14", to="2026-05-16"))
#print(finnhub_client.earnings_calendar(_from="2026-05-16", to="2027-05-16", symbol="AAPL", international=False))

#print(finnhub_client.stock_insider_transactions('AAPL', '2026-4-14', '2026-05-14'))

print(finnhub_client.company_peers('AAPL'))



