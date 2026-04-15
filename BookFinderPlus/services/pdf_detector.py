from services import google_books
from utils.http_client import get_json


ARCHIVE_SEARCH_URL = "https://archive.org/advancedsearch.php"
GUTENDEX_URL = "https://gutendex.com/books"


def _safe_get(url, params=None, timeout=8):
    return get_json(url, params=params, timeout=timeout, cache_ttl=600)


def _google_books_pdf(book):
    if book.get("source") != "google_books" or not book.get("source_id"):
        return []

    data = _safe_get(f"{google_books.BASE_URL}/volumes/{book['source_id']}")
    access = data.get("accessInfo", {})
    links = []

    web_reader = access.get("webReaderLink")
    if web_reader:
        links.append(
            {
                "label": "Read on Google Books",
                "url": web_reader,
                "platform": "Google Books",
            }
        )

    pdf_info = access.get("pdf", {})
    if pdf_info.get("isAvailable") and pdf_info.get("acsTokenLink"):
        links.append(
            {
                "label": "Google Books PDF Access",
                "url": pdf_info.get("acsTokenLink"),
                "platform": "Google Books",
            }
        )

    return links


def _openlibrary_pdf(book):
    if book.get("source") != "open_library" or not book.get("source_id"):
        return []

    work_id = book["source_id"]
    return [
        {
            "label": "Read on Open Library",
            "url": f"https://openlibrary.org/works/{work_id}",
            "platform": "Open Library",
        }
    ]


def _archive_pdf(book):
    isbn = (book.get("isbn") or "").strip()
    title = (book.get("title") or "").strip()

    query = f"isbn:{isbn}" if isbn else title
    if not query:
        return []

    params = {
        "q": query,
        "fl[]": ["identifier", "title"],
        "rows": 3,
        "page": 1,
        "output": "json",
    }

    data = _safe_get(ARCHIVE_SEARCH_URL, params=params)
    docs = data.get("response", {}).get("docs", []) or []

    links = []
    for doc in docs:
        identifier = doc.get("identifier")
        if not identifier:
            continue
        links.append(
            {
                "label": f"View on Archive.org ({identifier})",
                "url": f"https://archive.org/details/{identifier}",
                "platform": "Archive.org",
            }
        )
    return links


def _gutenberg_pdf(book):
    title = (book.get("title") or "").strip()
    if not title:
        return []

    data = _safe_get(GUTENDEX_URL, params={"search": title})
    results = data.get("results", []) or []

    links = []
    for item in results[:3]:
        formats = item.get("formats", {})
        pdf_url = formats.get("application/pdf")
        html_url = formats.get("text/html")

        if pdf_url:
            links.append(
                {
                    "label": f"Download PDF ({item.get('title', 'Project Gutenberg')})",
                    "url": pdf_url,
                    "platform": "Project Gutenberg",
                }
            )
        elif html_url:
            links.append(
                {
                    "label": f"Read Free ({item.get('title', 'Project Gutenberg')})",
                    "url": html_url,
                    "platform": "Project Gutenberg",
                }
            )
    return links


def detect_pdf_links(book):
    links = []
    seen = set()

    for detector in (_google_books_pdf, _openlibrary_pdf, _archive_pdf, _gutenberg_pdf):
        for link in detector(book):
            key = (link.get("platform"), link.get("url"))
            if key in seen:
                continue
            seen.add(key)
            links.append(link)

    return links
