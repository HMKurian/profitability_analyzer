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

import yfinance as yf
import numpy as np
import pandas as pd

app = FastAPI()

Base.metadata.create_all(bind=engine)

app.include_router(company_router)
app.include_router(market_router)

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
# Helpers
# ------------------------
def safe_sum(series):
    if series is None or len(series) == 0:
        return 0.0
    return float(series.sum())

def get_ttm(series):
    """
    Compute Trailing Twelve Months (TTM) sum from a list/Series of quarterly data.
    Returns None if data is insufficient or invalid.
    """
    if series is None or len(series) == 0:
        return None

    # Filter out invalid entries
    values = [v for v in series if v is not None and not pd.isna(v)]

    if len(values) == 0:
        return None

    # Use last 4 valid quarters if possible
    ttm_values = values[-4:] if len(values) >= 4 else values

    # Check revenue cannot be negative
    ttm_sum = sum(ttm_values)
    return ttm_sum if ttm_sum != 0 else None


def trend_direction(values):
    if len(values) < 2:
        return "Unknown"
    slope = np.polyfit(range(len(values)), values, 1)[0]
    if slope > 0:
        return "Improving"
    elif slope < 0:
        return "Worsening"
    return "Flat"

def cash_runway_quarters(cash, quarterly_burn):
    if quarterly_burn >= 0:
        return float("inf")
    return abs(cash / quarterly_burn)

# ------------------------
# Core analysis
# ------------------------
def analyze_company(ticker: str):
    stock = yf.Ticker(ticker)

    income_q = stock.quarterly_financials.T
    cashflow_q = stock.quarterly_cashflow.T
    balance = stock.balance_sheet.T
    print("Total Revenue Qs:", income_q.get("Total Revenue", []))
    print("Net Income Qs:", income_q.get("Net Income", []))
    print("Operating Income Qs:", income_q.get("Operating Income", []))
    print("Operating CF Qs:", cashflow_q.get("Operating Cash Flow", []))
    print("Free CF Qs:", cashflow_q.get("Free Cash Flow", []))

    # --- TTM metrics ---
    revenue = get_ttm(income_q.get("Total Revenue", []))
    net_income = get_ttm(income_q.get("Net Income", []))
    operating_income = get_ttm(income_q.get("Operating Income", []))
    operating_cf = get_ttm(cashflow_q.get("Operating Cash Flow", []))
    free_cf = get_ttm(cashflow_q.get("Free Cash Flow", []))

    # if revenue is None or revenue <= 0:
    #     net_margin = None
    #     operating_margin = None
    # else:
    #     net_margin = net_income / revenue * 100
    #     operating_margin = operating_income / revenue * 100

    net_margin = net_income / revenue * 100 if revenue else None
    operating_margin = operating_income / revenue * 100 if revenue else None

    profitable = bool(net_income > 0 and operating_cf > 0)

    # ------------------------
    # Red Flags
    # ------------------------
    red_flags = []

    if net_income < 0 and operating_cf < 0:
        red_flags.append("Negative net income and negative operating cash flow")

    if net_income > 0 and operating_cf < 0:
        red_flags.append("Accounting profits not supported by cash flow")

    if net_margin < 0:
        red_flags.append("Negative net margin")

    if free_cf < 0:
        red_flags.append("Negative free cash flow")

    # ------------------------
    # Trend Analysis
    # ------------------------
    trends = []

    net_income_q = income_q.get("Net Income", pd.Series()).dropna().values[-4:]
    revenue_q = income_q.get("Total Revenue", pd.Series()).dropna().values[-4:]
    op_margin_q = (
        income_q.get("Operating Income", pd.Series())
        / income_q.get("Total Revenue", pd.Series())
    ).dropna().values[-4:]

    trajectory = trend_direction(net_income_q)

    if trajectory == "Improving":
        trends.append("Net losses are shrinking over recent quarters")
    elif trajectory == "Worsening":
        trends.append("Net losses are increasing over recent quarters")

    if len(revenue_q) >= 2 and revenue_q[-1] > revenue_q[0]:
        trends.append("Revenue is growing")

    if len(op_margin_q) >= 2 and op_margin_q[-1] > op_margin_q[0]:
        trends.append("Operating margins improving")

    # ------------------------
    # Cash Runway
    # ------------------------
    cash = float(balance.get("Cash And Cash Equivalents", pd.Series([0])).iloc[0])
    quarterly_burn = free_cf / 4 if free_cf != 0 else 0
    runway = cash_runway_quarters(cash, quarterly_burn)

    # ------------------------
    # Turnaround Signals
    # ------------------------
    turnaround_signals = []

    if not profitable and trajectory == "Improving":
        turnaround_signals.append("Losses are narrowing")

    if len(revenue_q) >= 2 and revenue_q[-1] > revenue_q[0]:
        turnaround_signals.append("Revenue growth despite unprofitability")

    if len(op_margin_q) >= 2 and op_margin_q[-1] > op_margin_q[0]:
        turnaround_signals.append("Improving operating efficiency")

    if runway >= 6:
        turnaround_signals.append("Sufficient cash runway to continue operations")

    # ------------------------
    # Profitability Score (trustworthiness)
    # ------------------------
    profitability_score = 50
    profitability_score += 25 if net_income > 0 else -25
    profitability_score += 20 if operating_cf > 0 else -20
    if net_margin > 0:
        profitability_score += min(net_margin, 10)
    profitability_score = max(0, min(100, profitability_score))

    # ------------------------
    # Potential Score (trajectory-based)
    # ------------------------
    potential_score = 0
    if len(revenue_q) >= 2 and revenue_q[-1] > revenue_q[0]:
        potential_score += 30
    if trajectory == "Improving":
        potential_score += 30
    if len(op_margin_q) >= 2 and op_margin_q[-1] > op_margin_q[0]:
        potential_score += 20
    if runway >= 6:
        potential_score += 20

    potential_score = min(100, potential_score)

    if potential_score >= 70:
        potential_label = "Strong Turnaround Signals"
    elif potential_score >= 40:
        potential_label = "Moderate Turnaround Signals"
    else:
        potential_label = "Low Turnaround Signals"

    # ------------------------
    # Confidence
    # ------------------------
    confidence = "High"
    if len(income_q) < 4 or len(cashflow_q) < 4:
        confidence = "Medium"
    if revenue == 0:
        confidence = "Low"

    explanation = (
        "Company is profitable with positive cash flow"
        if profitable
        else "Company is currently unprofitable based on trailing financials"
    )

    return {
        "ticker": ticker.upper(),

        # High-level classification
        "profitable": profitable,
        "trajectory": trajectory,

        # Raw financial facts (cached)
        "metrics": {
            "revenue_ttm": revenue,
            "net_income_ttm": net_income,
            "operating_income_ttm": operating_income,
            "operating_cash_flow_ttm": operating_cf,
            "free_cash_flow_ttm": free_cf,
        },

        # Derived ratios (computed on the spot)
        "ratios": {
            "net_margin": float(net_margin) if net_margin is not None else None,
            "operating_margin": float(operating_margin) if operating_margin is not None else None,
        },

        # Liquidity analysis
        "runway": {
            "cash_runway_quarters": float(runway)
            if runway not in (None, float("inf"))
            else None
        },

        # Explanation layer
        "explanation": explanation,

        # Diagnostics
        "red_flags": red_flags,
        "trends": trends,
        "turnaround_signals": turnaround_signals,

        # Scoring
        "scores": {
            "profitability_score": profitability_score,
            "potential_score": potential_score,
            "potential_label": potential_label,
            "confidence": confidence,
        }
    }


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