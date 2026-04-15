import os
from datetime import timedelta
from pathlib import Path


class Config:
    BASE_DIR = Path(__file__).resolve().parent
    DATABASE_DIR = BASE_DIR / "database"

    USERS_FILE = DATABASE_DIR / "users.xlsx"
    WATCHLIST_FILE = DATABASE_DIR / "watchlist.xlsx"

    SECRET_KEY = os.getenv("SECRET_KEY", "change-this-in-production")
    DEBUG = os.getenv("FLASK_DEBUG", "0") == "1"

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)
    SEND_FILE_MAX_AGE_DEFAULT = 86400
    TEMPLATES_AUTO_RELOAD = False

    REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "8"))

    GOOGLE_BOOKS_API_URL = "https://www.googleapis.com/books/v1"
    OPEN_LIBRARY_SEARCH_URL = "https://openlibrary.org/search.json"
    OPEN_LIBRARY_WORKS_URL = "https://openlibrary.org/works"
