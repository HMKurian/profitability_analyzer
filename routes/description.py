from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime


from db import get_db
from models import CompanyDescription
from scraper.description import description

router = APIRouter(prefix='/description')

@router.get('/{ticker}')
def get_description(ticker:str, db:Session = Depends(get_db)):
    ticker = ticker.upper()

    cached = (db.query(CompanyDescription).filter_by(ticker=ticker).first())

    if cached:
        return {'ticker':ticker, 'description': cached.description}
    

    description_text = description(ticker) #scraping

    if not description_text:
        raise HTTPException(status_code=404, detail='Description not found')
    

    new_entry = CompanyDescription(ticker=ticker, description=description_text, updated_at=datetime.utcnow())

    db.add(new_entry)
    db.commit()

    return {
        'ticker':ticker, 
        'description':description_text, 
        
    }