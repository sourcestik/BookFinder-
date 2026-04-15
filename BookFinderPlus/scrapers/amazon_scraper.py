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
}

TITLE_SELECTORS = [
    "h2 span",
    "h2 a span",
    "span.a-size-medium.a-color-base.a-text-normal",
    "span.a-size-base-plus.a-color-base.a-text-normal",
]
PRICE_SELECTORS = [
    "span.a-price span.a-offscreen",
    "span.a-price.a-text-price span.a-offscreen",
    "span.a-price-whole",
    "span.a-color-price",
]
LINK_SELECTORS = [
    "h2 a.a-link-normal",
    "a.a-link-normal.s-line-clamp-2",
]


def _first_text(card, selectors):
    for selector in selectors:
        el = card.select_one(selector)
        if el:
            text = el.get_text(" ", strip=True)
            if text:
                return text
    return ""


def _first_href(card, selectors):
    for selector in selectors:
        el = card.select_one(selector)
        href = (el or {}).get("href", "") if el else ""
        if href:
            return href
    return ""


def _detect_format(title, card_text):
    content = f"{title} {card_text}".lower()
    if "kindle" in content or "ebook" in content or "e-book" in content:
        return "Ebook"
    if "hardcover" in content:
        return "Hardcover"
    if "paperback" in content:
        return "Paperback"
    return "Print"


def search_prices(query, timeout=8, max_items=5):
    if not query:
        return []

    urls = [
        f"https://www.amazon.in/s?k={quote_plus(query)}+book",
        f"https://www.amazon.in/s?k={quote_plus(query)}+kindle+edition&i=digital-text",
    ]
    seen = set()
    merged = []

    for url in urls:
        try:
            html = get_text(url, headers=HEADERS, timeout=timeout, cache_ttl=180)
            if not html:
                continue

            if "captcha" in html.lower() or "robot check" in html.lower():
                continue

            soup = BeautifulSoup(html, "html.parser")
            cards = soup.select("div[data-component-type='s-search-result']")

            for card in cards[: max_items * 4]:
                title = _first_text(card, TITLE_SELECTORS)
                href = _first_href(card, LINK_SELECTORS)
                price_raw = _first_text(card, PRICE_SELECTORS)

                if not title or not href:
                    continue

                link = f"https://www.amazon.in{href}" if href.startswith("/") else href
                card_text = card.get_text(" ", strip=True)
                offer_format = _detect_format(title, card_text)

                price_text = price_raw if price_raw else "Not listed"
                if price_raw and "inr" not in price_text.lower() and "\u20b9" not in price_text:
                    price_text = f"INR {price_text}"

                key = (
                    title.strip().lower(),
                    link,
                    price_text.strip().lower(),
                    offer_format.lower(),
                )
                if key in seen:
                    continue
                seen.add(key)

                merged.append(
                    {
                        "platform": "Amazon",
                        "title": title,
                        "format": offer_format,
                        "price_text": price_text,
                        "price_value": parse_price(price_text),
                        "availability": "Available" if price_raw else "Check product page",
                        "link": link,
                    }
                )
                if len(merged) >= max_items:
                    return merged
        except Exception:
            continue

    return merged
