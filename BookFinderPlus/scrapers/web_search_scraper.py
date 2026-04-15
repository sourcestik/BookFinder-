import json
from urllib.parse import parse_qs, quote_plus, unquote, urlparse

from bs4 import BeautifulSoup

from utils.helpers import parse_price
from utils.http_client import get_text


SEARCH_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

ALLOWED_MERCHANTS = {
    "amazon.",
    "flipkart.",
    "bookswagon.",
    "kobo.",
    "barnesandnoble.",
    "abebooks.",
    "booktopia.",
    "waterstones.",
    "bookdepository.",
    "play.google.",
}

DOMAIN_LABELS = {
    "amazon": "Amazon",
    "flipkart": "Flipkart",
    "bookswagon": "Bookswagon",
    "kobo": "Kobo",
    "barnesandnoble": "Barnes & Noble",
    "abebooks": "AbeBooks",
    "booktopia": "Booktopia",
    "waterstones": "Waterstones",
    "bookdepository": "Book Depository",
    "google": "Google Play Books",
}


def _safe_get(url, timeout):
    return get_text(url, headers=SEARCH_HEADERS, timeout=timeout, cache_ttl=240)


def _format_from_text(text):
    content = str(text or "").lower()
    if "ebook" in content or "e-book" in content or "kindle" in content or "epub" in content:
        return "Ebook"
    if "hardcover" in content:
        return "Hardcover"
    if "paperback" in content:
        return "Paperback"
    return "Print"


def _availability_from_value(value):
    text = str(value or "")
    if "/" in text:
        text = text.rsplit("/", 1)[-1]
    text = text.replace("_", " ").strip()
    return text.title() if text else "Check product page"


def _domain_label(url):
    host = urlparse(url).netloc.lower()
    for key, label in DOMAIN_LABELS.items():
        if key in host:
            return label
    return host.replace("www.", "") or "Web Store"


def _is_allowed(url):
    host = urlparse(url).netloc.lower()
    if not host:
        return False
    return any(merchant in host for merchant in ALLOWED_MERCHANTS)


def _flatten_jsonld(node):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _flatten_jsonld(value)
    elif isinstance(node, list):
        for item in node:
            yield from _flatten_jsonld(item)


def _extract_product_offers(page_url, soup, max_items=3):
    offers = []
    seen = set()
    for script in soup.select('script[type="application/ld+json"]'):
        raw = script.string or script.get_text(strip=True)
        if not raw:
            continue

        try:
            payload = json.loads(raw)
        except Exception:
            continue

        for node in _flatten_jsonld(payload):
            if not isinstance(node, dict):
                continue
            node_type = str(node.get("@type", "")).lower()
            if "product" not in node_type:
                continue

            title = node.get("name") or node.get("headline") or ""
            product_url = node.get("url") or page_url
            product_format = _format_from_text(f"{title} {node.get('bookFormat', '')}")
            raw_offers = node.get("offers")
            if isinstance(raw_offers, dict):
                raw_offers = [raw_offers]
            if not isinstance(raw_offers, list):
                raw_offers = []

            for item in raw_offers:
                if not isinstance(item, dict):
                    continue
                price = item.get("price")
                if price in (None, ""):
                    continue

                currency = item.get("priceCurrency") or "USD"
                price_text = f"{currency} {price}"
                availability = _availability_from_value(item.get("availability"))
                link = item.get("url") or product_url
                key = (title.lower(), link, str(price).strip(), currency)
                if key in seen:
                    continue
                seen.add(key)

                offers.append(
                    {
                        "platform": _domain_label(link),
                        "title": title or "Book listing",
                        "format": product_format,
                        "price_text": price_text,
                        "price_value": parse_price(price),
                        "availability": availability,
                        "link": link,
                    }
                )

                if len(offers) >= max_items:
                    return offers

    if offers:
        return offers

    price_meta = soup.select_one('meta[property="product:price:amount"]')
    if not price_meta:
        return []
    price_value = price_meta.get("content", "")
    if not price_value:
        return []
    currency_meta = soup.select_one('meta[property="product:price:currency"]')
    currency = currency_meta.get("content", "USD") if currency_meta else "USD"
    title = (soup.title.string or "").strip() if soup.title else "Book listing"
    return [
        {
            "platform": _domain_label(page_url),
            "title": title,
            "format": _format_from_text(title),
            "price_text": f"{currency} {price_value}",
            "price_value": parse_price(price_value),
            "availability": "Available",
            "link": page_url,
        }
    ]


def _merchant_urls_from_search(query, timeout=8, max_links=6):
    search_url = f"https://duckduckgo.com/html/?q={quote_plus(query + ' book price ebook')}"
    html = _safe_get(search_url, timeout=timeout)
    if not html:
        return []

    soup = BeautifulSoup(html, "html.parser")
    urls = []
    seen = set()
    for anchor in soup.select("a.result__a, a[href]"):
        href = anchor.get("href", "")
        if not href:
            continue
        if href.startswith("/l/?") or "duckduckgo.com/l/?" in href:
            parsed = urlparse(href)
            redirect_target = parse_qs(parsed.query).get("uddg", [""])[0]
            href = unquote(redirect_target) if redirect_target else ""
        if href.startswith("//"):
            href = f"https:{href}"
        if not href.startswith("http"):
            continue
        if not _is_allowed(href):
            continue
        if href in seen:
            continue
        seen.add(href)
        urls.append(href)
        if len(urls) >= max_links:
            break
    return urls


def search_prices(query, timeout=8, max_items=5):
    if not query:
        return []

    merchant_urls = _merchant_urls_from_search(query, timeout=timeout)
    if not merchant_urls:
        return []

    merged = []
    seen = set()

    for url in merchant_urls:
        page_html = _safe_get(url, timeout=timeout)
        if not page_html:
            continue
        soup = BeautifulSoup(page_html, "html.parser")
        for offer in _extract_product_offers(url, soup, max_items=3):
            key = (
                offer.get("platform", "").lower(),
                offer.get("title", "").lower(),
                offer.get("price_text", "").lower(),
                offer.get("link", ""),
            )
            if key in seen:
                continue
            seen.add(key)
            merged.append(offer)
            if len(merged) >= max_items:
                return merged

    return merged
