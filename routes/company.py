import math
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from services.analysis import analyze_from_metrics

import yfinance as yf

from models import FinancialCache
from db import get_db

router = APIRouter(prefix="/company")

CACHE_TTL = timedelta(hours=24)


def safe_float(value):
    try:
        val = float(value)
        if math.isinf(val) or math.isnan(val):
            return 0.0
        return val
    except (TypeError, ValueError):
        return 0.0
    
    
def safe_get(df, key):
    """Safely get first value from DataFrame row, return None if missing"""
    if df is None or key not in df.index:
        return None
    return df.loc[key].iloc[0]

@router.get("/{ticker}")
def get_company(ticker: str, db: Session = Depends(get_db)):
    ticker = ticker.upper()
    now = datetime.utcnow()

    cached = db.query(FinancialCache).filter_by(ticker=ticker).first()
    
    if (cached and cached.data and "metrics" in cached.data and cached.last_fetched_at and now - cached.last_fetched_at < CACHE_TTL):
        metrics = cached.data["metrics"]
        derived = analyze_from_metrics(ticker, metrics)
        
        return {
            **cached.data,
            **derived,
            "source": "database"       
        }

    stock = yf.Ticker(ticker)

    metrics = {
        "revenue_ttm": safe_float(safe_get(stock.financials, "Total Revenue")),
        "net_income_ttm": safe_float(safe_get(stock.financials, "Net Income")),
        "operating_income_ttm": safe_float(safe_get(stock.financials, "Operating Income")),
        "operating_cash_flow_ttm": safe_float(safe_get(stock.cashflow, "Total Cash from Operating Activities")),
        "free_cash_flow_ttm": safe_float(safe_get(stock.cashflow, "Free Cash Flow")),
    }
    data = {
        "ticker": ticker,
        "metrics": metrics,
        "fetched_at": now.isoformat()
    }

    if cached:
        cached.data = data
        cached.last_fetched_at = now
    else:
        db.add(FinancialCache(
            ticker=ticker, 
            data=data, 
            last_fetched_at=now
        ))

    db.commit()

    derived = analyze_from_metrics(ticker, metrics)
    return {
        **data,
        **derived,
        "source": "fresh"
    }
