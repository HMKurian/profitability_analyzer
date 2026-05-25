import numpy as np
import pandas as pd
import yfinance as yf

#safe_sum helps to avoid crashes like AttributeError: 'NoneType', and ValueError from adding empty data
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

def get_revenue_ttm(series):
    if series is None or len(series) == 0:
        return None

    values = [v for v in series if v is not None and not pd.isna(v)]
    if len(values) == 0:
        return None

    ttm_values = values[-4:] if len(values) >= 4 else values
    ttm_sum = sum(ttm_values)

    # Revenue must be positive to be meaningful
    if ttm_sum <= 0:
        return None

    return ttm_sum

def trend_direction(net_income_q, revenue_q):
    net_income_q = np.array([v for v in net_income_q if v is not None and not np.isnan(v)])
    revenue_q = np.array([v for v in revenue_q if v is not None and not np.isnan(v)])

    if len(net_income_q) < 2 or len(revenue_q) < 2:
        return "Unknown"

    ni_slope = np.polyfit(range(len(net_income_q)), net_income_q, 1)[0]
    rev_slope = np.polyfit(range(len(revenue_q)), revenue_q, 1)[0]

    if ni_slope > 0 and rev_slope > 0:
        return "Improving"
    elif ni_slope < 0 and rev_slope < 0:
        return "Worsening"
    else:
        return "Stable"

    

def cash_runway_quarters(cash, quarterly_burn):
    if quarterly_burn >= 0:
        return {
            "quarters": None,
            "status": "Cash Generative"
        }

    return {
        "quarters": round(abs(cash / quarterly_burn), 2),
        "status": "Burning Cash"
    }
def recommendation_score(metrics, runway, trajectory, red_flags, turnaround_signals, net_margin, operating_margin):
    score = 0

    # --- Profitability Strength (40%) ---
    if metrics.get("net_income_ttm", 0) > 0:
        score += 20
    if metrics.get("operating_income_ttm", 0) > 0:
        score += 10
    if net_margin and net_margin > 10:
        score += 5
    if operating_margin and operating_margin > 10:
        score += 5

    # Cap at 40
    score = min(score, 40)

    # --- Cash & Sustainability (35%) ---
    if metrics.get("operating_cash_flow_ttm", 0) > 0:
        score += 15
    if metrics.get("free_cash_flow_ttm", 0) > 0:
        score += 10
    if runway.get("quarters") is not None and runway["quarters"] >= 8:
        score += 10

    # Cap at 75% for this + previous section if needed (optional)

    # --- Trajectory & Risk (25%) ---
    if trajectory == "Improving":
        score += 10
    elif trajectory == "Stable":
        score += 5
    elif trajectory == "Worsening":
        score -= 10

    score -= 5 * len(red_flags or [])
    if turnaround_signals:
        score += 5

    # Ensure score is between 0-100
    score = max(0, min(100, score))

    # Map to recommendation label
    if score >= 70:
        label = "Strong"
    elif score >= 40:
        label = "Moderate"
    else:
        label = "Weak"

    return {"score": score, "recommendation": label}


def analyze_company(ticker: str):
    stock = yf.Ticker(ticker)

    income_q = stock.quarterly_financials.T
    cashflow_q = stock.quarterly_cashflow.T
    balance = stock.balance_sheet.T
    # --- TTM metrics ---
    revenue = get_revenue_ttm(income_q.get("Total Revenue", []))
    net_income = get_ttm(income_q.get("Net Income", []))
    operating_income = get_ttm(income_q.get("Operating Income", []))
    operating_cf = get_ttm(cashflow_q.get("Operating Cash Flow", []))
    free_cf = get_ttm(cashflow_q.get("Free Cash Flow", []))


    net_margin = (net_income / revenue * 100) if revenue else None
    operating_margin = (operating_income / revenue * 100) if revenue else None

    profitable = bool(net_income > 0 and operating_cf > 0)
    #print(profitable)


    # ------------------------
    # Red Flags
    # ------------------------
    red_flags = []

    if revenue is None:
        red_flags.append("Revenue not reported or company is pre-revenue")
        
    if net_income is not None and operating_cf is not None:
        if net_income < 0 and operating_cf < 0:
            red_flags.append("Negative net income and negative operating cash flow")
        elif net_income > 0 and operating_cf < 0:
            red_flags.append("Accounting profits not supported by cash flow")

    if net_margin is not None and net_margin < 0:
        red_flags.append("Negative net margin")

    if free_cf is not None and free_cf < 0:
        red_flags.append("Negative free cash flow")
    # ------------------------
    # Trend Analysis
    # ------------------------
    trends = []

    # Last 4 quarters
    net_income_q = income_q.get("Net Income", pd.Series()).dropna().values[-4:]
    revenue_q = income_q.get("Total Revenue", pd.Series()).dropna().values[-4:]
    op_margin_q = (
        income_q.get("Operating Income", pd.Series())
        / income_q.get("Total Revenue", pd.Series())
    ).dropna().values[-4:]

    
    
    # Determine trajectory using net income, revenue
    trajectory = trend_direction(net_income_q, revenue_q)

    extreme_loss = (
        net_income is not None
        and revenue is not None
        and revenue > 0
        and net_income / revenue < -1  # loss > 100% of revenue
    )
    
    if trajectory == "Improving":
        if extreme_loss:
            trends.append("Company is unprofitable despite slight improvement")
        else:
            trends.append("Net losses are shrinking over recent quarters")
    elif trajectory == "Worsening":
        trends.append("Net losses are increasing over recent quarters")
    else:
        trends.append("Financial performance is stable")

    # Revenue growth
    if len(revenue_q) >= 2 and revenue_q[-1] > revenue_q[0]:
        if not profitable:
            trends.append("Revenue is growing despite unprofitability")
        else:
            trends.append("Revenue is growing")

    # Operating margin improvement
    if len(op_margin_q) >= 2 and op_margin_q[-1] > op_margin_q[0]:
        if not profitable:
            trends.append("Operating margins improving despite unprofitability")
        else:
            trends.append("Operating margins improving")

    

    # ------------------------
    # Cash Runway
    # ------------------------
    cash = float(balance.get("Cash And Cash Equivalents", pd.Series([0])).iloc[0])
    quarterly_burn = (free_cf / 4) if free_cf is not None else 0
    runway = cash_runway_quarters(cash, quarterly_burn)

    # ------------------------
    # Turnaround Signals
    # ------------------------
    turnaround_signals = []

    if not profitable and trajectory == "Improving":
        turnaround_signals.append("Losses are narrowing")

    if not profitable and len(revenue_q) >= 2 and revenue_q[-1] > revenue_q[0]:
        turnaround_signals.append("Revenue growth despite unprofitability")

    if len(op_margin_q) >= 2 and op_margin_q[-1] > op_margin_q[0]:
        turnaround_signals.append("Improving operating efficiency")

    if runway["quarters"] is not None and runway["quarters"] >= 6:
        turnaround_signals.append("Sufficient cash runway to continue operations")

    

    explanation = (
        "Company is profitable with positive cash flow"
        if profitable
        else "Company is currently unprofitable based on trailing financials"
    )
    recommendation = recommendation_score(
        metrics={
            "net_income_ttm": net_income,
            "operating_income_ttm": operating_income,
            "operating_cash_flow_ttm": operating_cf,
            "free_cash_flow_ttm": free_cf
        },
        runway=runway,
        trajectory=trajectory,
        red_flags=red_flags,
        turnaround_signals=turnaround_signals,
        net_margin=net_margin,
        operating_margin=operating_margin
    )

    return {
        "ticker": ticker.upper(),
        "profitable": profitable,
        "trajectory": trajectory,

        # Raw financial metrics
        "metrics": {
            "revenue_ttm": revenue or 0,
            "net_income_ttm": net_income or 0,
            "operating_income_ttm": operating_income or 0,
            "operating_cash_flow_ttm": operating_cf or 0,
            "free_cash_flow_ttm": free_cf or 0,
        },

        # Ratios
        "ratios": {
            "net_margin": net_margin,
            "operating_margin": operating_margin,
        },

        # Runway
        "runway": {
            "cash_runway_quarters": runway
        },

        # Explanation
        "explanation": explanation,

        # Diagnostics
        "red_flags": red_flags,
        "trends": trends,
        "turnaround_signals": turnaround_signals,
        "recommendation": recommendation

    }


#print(analyze_company("AAPL"))