import math
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from services.analysis import analyze_from_metrics
from services.stock_price import get_stock_price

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
        
        data = {
            **cached.data,
            **derived,
            "source": "database"       
        }
    else:
        stock = yf.Ticker(ticker)

        metrics = {
            "revenue_ttm": safe_float(safe_get(stock.financials, "Total Revenue")),
            "net_income_ttm": safe_float(safe_get(stock.financials, "Net Income")),
            "operating_income_ttm": safe_float(safe_get(stock.financials, "Operating Income")),
            "operating_cash_flow_ttm": safe_float(safe_get(stock.cashflow, "Total Cash from Operating Activities")),
            "free_cash_flow_ttm": safe_float(safe_get(stock.cashflow, "Free Cash Flow")),
        }
        derived = analyze_from_metrics(ticker, metrics)
        data = {
            "ticker": ticker,
            "metrics": metrics,
            **derived,
            "fetched_at": now.isoformat(),
            "source": "fresh"
        }

        if cached:
            cached.data = {
                "ticker": ticker,
                "metrics": metrics,
                "fetched_at": now.isoformat()
            }
            cached.last_fetched_at = now
        else:
            db.add(FinancialCache(
                ticker=ticker,
                data={
                    "ticker": ticker,
                    "metrics": metrics,
                    "fetched_at": now.isoformat()
                },
                last_fetched_at=now
            ))
        db.commit()

        
    
    try:
        price_data = get_stock_price(ticker)
    except Exception as e:
        price_data = {"error": f"Could not fetch stock price: {str(e)}"}

    return {
        **data,
        "current_price": price_data
    }
