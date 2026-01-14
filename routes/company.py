from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
import yfinance as yf

from models import FinancialCache
from db import get_db

router = APIRouter(prefix="/company")

CACHE_TTL = timedelta(hours=24)

def safe_get(df, key):
    """Safely get first value from DataFrame row, return None if missing"""
    if df is None or key not in df.index:
        return None
    return df.loc[key].iloc[0]

@router.get("/{ticker}")
def get_company(ticker: str, db: Session = Depends(get_db)):
    ticker = ticker.upper()
    cached = db.query(FinancialCache).filter_by(ticker=ticker).first()

    if cached:
        if datetime.utcnow() - cached.last_fetched_at < CACHE_TTL:
            return {
                "source": "database",
                "data": cached.data
            }

    stock = yf.Ticker(ticker)

    data = {
        "ticker": ticker,
        "metrics": {
            "revenue_ttm": safe_get(stock.financials, "Total Revenue") or 0,
            "net_income_ttm": safe_get(stock.financials, "Net Income") or 0,
            "operating_income_ttm": safe_get(stock.financials, "Operating Income"),
            "operating_cash_flow_ttm": safe_get(stock.cashflow, "Total Cash from Operating Activities"),
            "free_cash_flow_ttm": safe_get(stock.cashflow, "Free Cash Flow"),
        },
        "fetched_at": datetime.utcnow().isoformat()
    }

    if cached:
        cached.data = data
        cached.last_fetched_at = datetime.utcnow()
    else:
        db.add(FinancialCache(
            ticker=ticker, 
            data=data, 
            last_fetched_at=datetime.utcnow()
        ))

    db.commit()

    return {
        "source": "fresh",
        "data": data
    }
