from utils.http_client import get_json

SEARCH_URL = "https://openlibrary.org/search.json"
WORKS_URL = "https://openlibrary.org/works"


def _safe_request(url, params=None, timeout=8):
    return get_json(url, params=params, timeout=timeout, cache_ttl=300)


def _to_cover_url(cover_id):
    if not cover_id:
        return ""
    return f"https://covers.openlibrary.org/b/id/{cover_id}-L.jpg"


def _parse_doc(doc):
    author_names = doc.get("author_name") or ["Unknown Author"]
    first_sentence = doc.get("first_sentence")
    if isinstance(first_sentence, list):
        description = first_sentence[0] if first_sentence else "No description available."
    elif isinstance(first_sentence, dict):
        description = first_sentence.get("value", "No description available.")
    else:
        description = first_sentence or "No description available."

    work_key = doc.get("key", "")
    source_id = work_key.replace("/works/", "") if work_key else ""

    return {
        "source": "open_library",
        "source_id": source_id,
        "title": doc.get("title", "Unknown Title"),
        "author": ", ".join(author_names),
        "description": description,
        "rating": doc.get("ratings_average"),
        "thumbnail": _to_cover_url(doc.get("cover_i")),
        "isbn": (doc.get("isbn") or [""])[0],
        "openlibrary_url": f"https://openlibrary.org{work_key}" if work_key else "",
    }


def search_books(query, search_type="title", max_results=10, timeout=8):
    field_map = {
        "title": "title",
        "author": "author",
        "isbn": "isbn",
    }

    params = {
        "q": query,
        "limit": max_results,
    }

    field = field_map.get(search_type)
    if field:
        params = {
            field: query,
            "limit": max_results,
        }

    data = _safe_request(SEARCH_URL, params=params, timeout=timeout)
    docs = data.get("docs", []) or []
    return [_parse_doc(doc) for doc in docs]


def get_book_details(work_id, timeout=8):
    if not work_id:
        return None

    data = _safe_request(f"{WORKS_URL}/{work_id}.json", timeout=timeout)
    if not data:
        return None

    description = data.get("description", "No description available.")
    if isinstance(description, dict):
        description = description.get("value", "No description available.")

    title = data.get("title", "Unknown Title")
    covers = data.get("covers") or []
    thumbnail = _to_cover_url(covers[0]) if covers else ""

    return {
        "source": "open_library",
        "source_id": work_id,
        "title": title,
        "author": "Unknown Author",
        "description": description,
        "rating": None,
        "thumbnail": thumbnail,
        "isbn": "",
        "openlibrary_url": f"https://openlibrary.org/works/{work_id}",
    }
