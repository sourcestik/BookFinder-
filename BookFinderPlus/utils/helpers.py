import base64
import json
import re
from functools import wraps
from typing import Any, Dict, List

import pandas as pd
from flask import flash, redirect, session, url_for


USER_COLUMNS = [
    "user_id",
    "email",
    "username",
    "password_hash",
    "created_at",
    "recent_searches",
]

WATCHLIST_COLUMNS = [
    "item_id",
    "user_id",
    "title",
    "author",
    "thumbnail",
    "description",
    "rating",
    "source",
    "source_id",
    "isbn",
    "pdf_links_json",
    "created_at",
]

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def ensure_excel_file(file_path, columns: List[str]) -> None:
    if file_path.exists():
        return

    df = pd.DataFrame(columns=columns)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_excel(file_path, index=False)


def initialize_storage(config_obj) -> None:
    ensure_excel_file(config_obj.USERS_FILE, USER_COLUMNS)
    ensure_excel_file(config_obj.WATCHLIST_FILE, WATCHLIST_COLUMNS)


def login_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)

    return wrapped


def validate_email(email: str) -> bool:
    return bool(EMAIL_RE.match(email or ""))


def validate_password(password: str) -> bool:
    return bool(password) and len(password) >= 8


def parse_price(value: Any):
    if value is None:
        return None

    text = str(value)
    text = re.sub(r"[^0-9.,]", "", text)
    if not text:
        return None

    text = text.replace(",", "")
    try:
        return float(text)
    except ValueError:
        return None


def encode_book_ref(book_payload: Dict[str, Any]) -> str:
    raw = json.dumps(book_payload, ensure_ascii=True)
    return base64.urlsafe_b64encode(raw.encode("utf-8")).decode("utf-8")


def decode_book_ref(encoded: str):
    try:
        raw = base64.urlsafe_b64decode(encoded.encode("utf-8")).decode("utf-8")
        data = json.loads(raw)
        if not isinstance(data, dict):
            return None
        return data
    except Exception:
        return None


def safe_json_loads(value: Any, default):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return default

    try:
        parsed = json.loads(value)
        return parsed
    except Exception:
        return default


def compact_book_payload(book: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "title": book.get("title", "Unknown Title"),
        "author": book.get("author", "Unknown Author"),
        "description": book.get("description", ""),
        "rating": book.get("rating"),
        "thumbnail": book.get("thumbnail"),
        "source": book.get("source"),
        "source_id": book.get("source_id"),
        "isbn": book.get("isbn"),
    }


def normalize_text(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def dedupe_books(books: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen = set()
    deduped = []
    for book in books:
        key = (
            normalize_text(book.get("title")).lower(),
            normalize_text(book.get("author")).lower(),
        )
        if key in seen:
            continue
        seen.add(key)
        deduped.append(book)
    return deduped
