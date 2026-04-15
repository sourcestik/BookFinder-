from utils.helpers import parse_price
from utils.http_client import get_json


API_URL = "https://www.googleapis.com/books/v1/volumes"


def _saleability_text(value):
    mapping = {
        "FOR_SALE": "For sale",
        "FOR_PREORDER": "Pre-order",
        "FREE": "Free",
        "NOT_FOR_SALE": "Not for sale",
    }
    return mapping.get(str(value or "").upper(), "Check listing")


def _to_offer(item):
    volume_info = item.get("volumeInfo", {}) or {}
    sale_info = item.get("saleInfo", {}) or {}

    title = volume_info.get("title", "Google Books listing")
    is_ebook = bool(sale_info.get("isEbook")) or bool(volume_info.get("isEbook"))
    offer_format = "Ebook" if is_ebook else "Print"

    retail = sale_info.get("retailPrice") or {}
    listed = sale_info.get("listPrice") or {}
    chosen_price = retail if retail.get("amount") is not None else listed
    amount = chosen_price.get("amount")
    currency = chosen_price.get("currencyCode", "USD")

    if amount is not None:
        price_text = f"{currency} {amount}"
        price_value = parse_price(amount)
    elif str(sale_info.get("saleability", "")).upper() == "FREE":
        price_text = "Free"
        price_value = 0.0
    else:
        price_text = "Not listed"
        price_value = None

    link = sale_info.get("buyLink") or volume_info.get("infoLink") or "https://books.google.com"
    availability = _saleability_text(sale_info.get("saleability"))

    return {
        "platform": "Google Books",
        "title": title,
        "format": offer_format,
        "price_text": price_text,
        "price_value": price_value,
        "availability": availability,
        "link": link,
    }


def _search(query, timeout=8, max_results=10, filter_type=None):
    params = {
        "q": query,
        "printType": "books",
        "maxResults": max_results,
    }
    if filter_type:
        params["filter"] = filter_type

    try:
        data = get_json(API_URL, params=params, timeout=timeout, cache_ttl=300)
    except Exception:
        return []

    items = data.get("items", []) or []
    return [_to_offer(item) for item in items]


def search_prices(query, timeout=8, max_items=5):
    if not query:
        return []

    merged = []
    seen = set()

    for group in (
        _search(query, timeout=timeout, max_results=max_items * 2, filter_type=None),
        _search(query, timeout=timeout, max_results=max_items * 2, filter_type="ebooks"),
    ):
        for offer in group:
            key = (
                offer.get("title", "").strip().lower(),
                offer.get("format", "").strip().lower(),
                offer.get("price_text", "").strip().lower(),
                offer.get("link", ""),
            )
            if key in seen:
                continue
            seen.add(key)
            merged.append(offer)
            if len(merged) >= max_items:
                return merged

    return merged
