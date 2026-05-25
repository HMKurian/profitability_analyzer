from sqlalchemy import Column, String, Integer, DateTime, JSON 
from sqlalchemy.ext.declarative import declarative_base
import os
from datetime import datetime

Base = declarative_base()

class FinancialCache(Base):
    __tablename__ = "financial_cache"

    id = Column(Integer, primary_key=True, index=True)
    ticker = Column(String, unique=True, index=True, nullable=False)
    data = Column(JSON, nullable=False)
    last_fetched_at = Column(DateTime, default=datetime.utcnow)


class CompanyDescription(Base):
    __tablename__ = 'company_description'

    ticker = Column(String, primary_key=True)
    description = Column(String)
    updated_at = Column(DateTime)

