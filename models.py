from sqlalchemy import Column, String, DateTime, JSON
from datetime import datetime
from database import Base

class FinancialCache(Base):
    __tablename__ = "financial_cache"

    ticker = Column(String, primary_key=True, index=True)
    data = Column(JSON, nullable=False)
    last_fetched_at = Column(DateTime, default=datetime.utcnow)

    