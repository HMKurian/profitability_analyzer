import requests
from bs4 import BeautifulSoup

def description(ticker):

    url = f'https://stockanalysis.com/stocks/{ticker}'
    headers = {
        'User-Agent' : 'Mozilla/5.0'
    }
    response = requests.get(url, headers=headers)

    if response.status_code != 200:
        return None

    soup = BeautifulSoup(response.text, 'html.parser')
    try: 
        about_div = soup.find('div', class_ = 'px-0.5 lg:px-0')
        paragraph = about_div.find('p').get_text(strip=True)
        sentences = paragraph.split('. ')
        first_two = '. '.join(sentences[:2])

        return first_two + '.'
    except Exception:
        return None
    

