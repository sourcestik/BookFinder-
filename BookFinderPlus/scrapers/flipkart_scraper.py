from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from utils.helpers import parse_price
from utils.http_client import get_text


HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Connection": "keep-alive",
    "Referer": "https://www.flipkart.com/",
}

TITLE_SELECTORS = ["div.KzDlHZ", "a.wjcEIp", "a.s1Q9rs", "div._4rR01T"]
PRICE_SELECTORS = ["div.Nx9bqj", "div._30jeq3", "div._1_WHN1"]
LINK_SELECTORS = ["a.CGtC98", "a.wjcEIp", "a.s1Q9rs", "a._1fQZEK"]


def _first_text(card, selectors):
    for selector in selectors:
        el = card.select_one(selector)
        if el:
            return el.get_text(strip=True)
    return ""


def _first_href(card, selectors):
    for selector in selectors:
        el = card.select_one(selector)
        if el and el.get("href"):
            return el.get("href")
    return ""


def _detect_format(text):
    content = str(text or "").lower()
    if "ebook" in content or "e-book" in content or "kindle" in content:
        return "Ebook"
    if "hardcover" in content:
        return "Hardcover"
    if "paperback" in content:
        return "Paperback"
    return "Print"


def _extract_jsonld_offers(soup, max_items=5):
    offers = []
    seen = set()
    for script in soup.select('script[type="application/ld+json"]'):
        raw = script.string or script.get_text(strip=True)
        if not raw or "Product" not in raw:
            continue

        try:
            import json

            payload = json.loads(raw)
        except Exception:
            continue

        queue = payload if isinstance(payload, list) else [payload]
        for item in queue:
            if not isinstance(item, dict):
                continue
            item_type = str(item.get("@type", "")).lower()
            if "product" not in item_type:
                continue

            title = item.get("name") or item.get("headline") or ""
            item_offers = item.get("offers")
            if isinstance(item_offers, dict):
                item_offers = [item_offers]
            if not isinstance(item_offers, list):
                item_offers = []

            for offer in item_offers:
                if not isinstance(offer, dict):
                    continue
                price = offer.get("price")
                if price is None:
                    continue
                price_text = f"INR {price}"
                link = offer.get("url") or item.get("url") or "https://www.flipkart.com/"
                key = (title.lower(), str(price), link)
                if key in seen:
                    continue
                seen.add(key)
                offers.append(
                    {
                        "platform": "Flipkart",
                        "title": title or "Book listing",
                        "format": _detect_format(title),
                        "price_text": price_text,
                        "price_value": parse_price(price_text),
                        "availability": "Available",
                        "link": link,
                    }
                )
                if len(offers) >= max_items:
                    return offers
    return offers


def search_prices(query, timeout=8, max_items=5):
    if not query:
        return []

    url = (
        "https://www.flipkart.com/search"
        f"?q={quote_plus(query)}+book&marketplace=FLIPKART&as-show=on&as=off"
    )

    try:
        html = get_text(url, headers=HEADERS, timeout=timeout, cache_ttl=180)
        if not html:
            return []

        if "captcha" in html.lower() or "access denied" in html.lower():
            return []

        soup = BeautifulSoup(html, "html.parser")
        cards = soup.select("div.tUxRFH, div._1AtVbE")

        results = []
        seen = set()
        for card in cards[: max_items * 3]:
            title = _first_text(card, TITLE_SELECTORS)
            price_text = _first_text(card, PRICE_SELECTORS)
            href = _first_href(card, LINK_SELECTORS)

            if not title or not href:
                continue

            link = f"https://www.flipkart.com{href}" if href.startswith("/") else href
            if price_text and "inr" not in price_text.lower() and "\u20b9" not in price_text:
                price_text = f"INR {price_text}"
            key = (title.lower(), link, str(price_text).lower())
            if key in seen:
                continue
            seen.add(key)

            results.append(
                {
                    "platform": "Flipkart",
                    "title": title,
                    "format": _detect_format(title),
                    "price_text": price_text or "Not listed",
                    "price_value": parse_price(price_text),
                    "availability": "Available" if price_text else "Check product page",
                    "link": link,
                }
            )

            if len(results) >= max_items:
                break

        if len(results) < max_items:
            for item in _extract_jsonld_offers(soup, max_items=max_items - len(results)):
                key = (item["title"].lower(), item["link"], item["price_text"].lower())
                if key in seen:
                    continue
                seen.add(key)
                results.append(item)

        return results
    except Exception:
        return []
