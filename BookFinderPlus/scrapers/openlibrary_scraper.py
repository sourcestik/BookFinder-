from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from utils.http_client import get_text


def search_prices(query, timeout=8, max_items=3):
    if not query:
        return []

    url = f"https://openlibrary.org/search?q={quote_plus(query)}"

    try:
        html = get_text(url, timeout=timeout, cache_ttl=300)
        if not html:
            return []

        soup = BeautifulSoup(html, "html.parser")
        cards = soup.select("li.searchResultItem")

        results = []
        for card in cards[:max_items]:
            title_el = card.select_one("h3 a")
            status_el = card.select_one("span.cta-text")
            if not title_el:
                continue

            href = title_el.get("href", "")
            link = f"https://openlibrary.org{href}" if href.startswith("/") else href

            results.append(
                {
                    "platform": "Open Library",
                    "title": title_el.get_text(strip=True),
                    "format": "Ebook / Borrow",
                    "price_text": "Free / Borrow",
                    "price_value": 0.0,
                    "availability": status_el.get_text(strip=True) if status_el else "Check availability",
                    "link": link,
                }
            )

        return results
    except Exception:
        return []
