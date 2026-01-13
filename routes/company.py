from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
import yfinance as yf

from models import FinancialCache
from database import get_db

router = APIRouter(prefix="/company")

CACHE_TTL = timedelta(hours=24)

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
            "revenue_ttm": stock.financials.loc["Total Revenue"].iloc[0],
            "net_income_ttm": stock.financials.loc["Net Income"].iloc[0],
            "operating_cash_flow_ttm": stock.cashflow.loc["Total Cash from Operating Activities"].iloc[0],

        },
        "fetched_at": datetime.utcnow().isoformat()
    }

    if cached:
        cached.data = data
        cached.last_fetched_at = datetime.utcnow()
    else:
        db.add(FinancialCache(ticker=ticker, data=data, last_fetched_at=datetime.utcnow()
        ))

    db.commit()

    return {
        "source": "fresh",
        "data": data
    }