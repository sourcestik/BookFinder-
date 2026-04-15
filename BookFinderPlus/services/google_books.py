from utils.http_client import get_json

BASE_URL = "https://www.googleapis.com/books/v1"


def _safe_request(url, params=None, timeout=8):
    return get_json(url, params=params, timeout=timeout, cache_ttl=300)


def _extract_isbn(volume_info):
    for item in volume_info.get("industryIdentifiers", []) or []:
        if item.get("identifier"):
            return item.get("identifier")
    return ""


def _parse_book(item):
    volume_info = item.get("volumeInfo", {})
    image_links = volume_info.get("imageLinks", {})

    authors = volume_info.get("authors") or ["Unknown Author"]

    thumbnail = image_links.get("thumbnail") or image_links.get("smallThumbnail")
    if thumbnail and thumbnail.startswith("http://"):
        thumbnail = "https://" + thumbnail[len("http://") :]

    return {
        "source": "google_books",
        "source_id": item.get("id", ""),
        "title": volume_info.get("title", "Unknown Title"),
        "author": ", ".join(authors),
        "description": volume_info.get("description", "No description available."),
        "rating": volume_info.get("averageRating"),
        "thumbnail": thumbnail,
        "isbn": _extract_isbn(volume_info),
        "categories": volume_info.get("categories") or [],
    }


def _build_query(query, search_type="title"):
    mapping = {
        "title": "intitle",
        "author": "inauthor",
        "isbn": "isbn",
    }
    prefix = mapping.get(search_type, "intitle")
    return f"{prefix}:{query}" if query else query


def search_books(query, search_type="title", max_results=12, timeout=8):
    params = {
        "q": _build_query(query, search_type),
        "maxResults": max_results,
        "printType": "books",
    }

    data = _safe_request(f"{BASE_URL}/volumes", params=params, timeout=timeout)
    items = data.get("items", []) or []
    return [_parse_book(item) for item in items]


def get_book_details(book_id, timeout=8):
    if not book_id:
        return None
    data = _safe_request(f"{BASE_URL}/volumes/{book_id}", timeout=timeout)
    if not data:
        return None
    return _parse_book(data)


def get_similar_books(seed, current_title="", max_results=6, timeout=8):
    if not seed:
        return []

    params = {
        "q": f"{seed}",
        "maxResults": max_results + 2,
        "printType": "books",
    }

    data = _safe_request(f"{BASE_URL}/volumes", params=params, timeout=timeout)
    items = data.get("items", []) or []

    current_title = (current_title or "").strip().lower()
    books = []
    for item in items:
        parsed = _parse_book(item)
        if parsed["title"].strip().lower() == current_title:
            continue
        books.append(parsed)
        if len(books) >= max_results:
            break
    return books
