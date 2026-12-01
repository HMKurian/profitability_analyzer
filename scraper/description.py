import re

import requests
from bs4 import BeautifulSoup


def first_three_sentences(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    sentences = re.split(r"(?<=[.!?])\s+", text)
    return " ".join(sentences[:3])


def description(ticker: str) -> str | None:
    ticker = ticker.strip().upper()
    if not re.fullmatch(r"[A-Z0-9.-]{1,16}", ticker):
        return None

    url = f"https://stockanalysis.com/stocks/{ticker.lower()}/"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }

    try:
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
    except requests.RequestException as exc:
        print(f"Request failed: {exc}")
        return None

    soup = BeautifulSoup(response.text, "html.parser")

    for heading in soup.find_all(["h2", "h3"]):
        if re.search(
            rf"\babout\s+{re.escape(ticker)}\b",
            heading.get_text(" ", strip=True),
            re.IGNORECASE,
        ):
            paragraph = heading.parent.find("p")
            if paragraph:
                text = " ".join(paragraph.stripped_strings)
                return first_three_sentences(text)

    for attrs in ({"property": "og:description"}, {"name": "description"}):
        meta = soup.find("meta", attrs=attrs)
        if meta and meta.get("content"):
            return first_three_sentences(meta["content"])

    print(f"No description found for {ticker}")
    return None