from fastapi import FastAPI
from fastapi import Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from database import engine
from models import Base
from db import get_db
from routes.company import router as company_router
from fastapi.middleware.cors import CORSMiddleware
from routes.market import router as market_router

from routes.description import router as description_router
from services.test import peer_comparisons, earnings_calendar, insider_transactions, company_news
from scraper.description import description


import yfinance as yf
import numpy as np
import pandas as pd

app = FastAPI()

Base.metadata.create_all(bind=engine)

app.include_router(company_router)
app.include_router(market_router)
app.include_router(description_router)

@app.get("/")
def root():
    return {"message": "Financial Analysis API is running."}
# ------------------------
# CORS (for Next.js)
# ------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ------------------------
# API Route
# ------------------------
import time
@app.get("/company/{ticker}")
async def company(ticker: str):
    try:
        return analyze_company(ticker)
    except Exception as e:
        return {"error": str(e)}

@app.get("/market/tickers")
def get_market_tickers():
    return [
        "AAPL",
        "MSFT",
        "TSLA",
        "NVDA",
        "GOOGL",
        "AMZN",
        "META",
    ]


@app.api_route("/ping", methods=["GET", "HEAD"])
def ping():
    return {"status": "ok"}


@app.api_route("/warmup", methods=["GET", "HEAD"])
def warmup(db: Session = Depends(get_db)):
    result = db.execute(text("SELECT 1")).scalar()
    return {"db_result": result}


@app.get('/test')
def test():
    return {'message': 'backend is working'}

@app.get('/peer_comparisons')
def get_peer_comparisons(ticker: str):
    return peer_comparisons(ticker)

@app.get('/earnings_calendar')
def get_earnings_calendar(ticker: str):
    return earnings_calendar(ticker)

@app.get('/insider_transactions')
def get_insider_transactions(ticker: str):
    return insider_transactions(ticker)

@app.get('/company_news')
def get_company_news(ticker: str):
    return company_news(ticker)

@app.get('/description')
def get_description(ticker:str):
    result = description(ticker)
    return {"description": result}


