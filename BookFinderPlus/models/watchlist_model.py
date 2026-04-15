import json
from datetime import datetime, timezone
from uuid import uuid4

import pandas as pd

from utils.helpers import WATCHLIST_COLUMNS, ensure_excel_file, safe_json_loads


class WatchlistModel:
    def __init__(self, file_path):
        self.file_path = file_path
        ensure_excel_file(self.file_path, WATCHLIST_COLUMNS)

    def _load(self):
        try:
            return pd.read_excel(self.file_path)
        except Exception:
            return pd.DataFrame(columns=WATCHLIST_COLUMNS)

    def _save(self, df):
        df.to_excel(self.file_path, index=False)

    def is_book_saved(self, user_id, book):
        df = self._load()
        if df.empty:
            return False

        user_df = df[df["user_id"].astype(str) == str(user_id)]
        if user_df.empty:
            return False

        source = str(book.get("source", ""))
        source_id = str(book.get("source_id", ""))

        if source and source_id:
            mask = (user_df["source"].astype(str) == source) & (user_df["source_id"].astype(str) == source_id)
            if not user_df[mask].empty:
                return True

        title = str(book.get("title", "")).strip().lower()
        author = str(book.get("author", "")).strip().lower()

        mask = (
            user_df["title"].astype(str).str.strip().str.lower() == title
        ) & (user_df["author"].astype(str).str.strip().str.lower() == author)
        return not user_df[mask].empty

    def add_book(self, user_id, book):
        df = self._load()

        if self.is_book_saved(user_id, book):
            return False, "Book is already in your watchlist."

        row = {
            "item_id": uuid4().hex,
            "user_id": str(user_id),
            "title": book.get("title", "Unknown Title"),
            "author": book.get("author", "Unknown Author"),
            "thumbnail": book.get("thumbnail", ""),
            "description": book.get("description", ""),
            "rating": book.get("rating", ""),
            "source": book.get("source", ""),
            "source_id": book.get("source_id", ""),
            "isbn": book.get("isbn", ""),
            "pdf_links_json": json.dumps(book.get("pdf_links", [])),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
        self._save(df)
        return True, row

    def remove_book(self, user_id, item_id):
        df = self._load()
        if df.empty:
            return False

        before = len(df)
        df = df[~((df["user_id"].astype(str) == str(user_id)) & (df["item_id"].astype(str) == str(item_id)))]
        after = len(df)
        if after == before:
            return False

        self._save(df)
        return True

    def get_watchlist(self, user_id):
        df = self._load()
        if df.empty:
            return []

        user_df = df[df["user_id"].astype(str) == str(user_id)].copy()
        if user_df.empty:
            return []

        user_df = user_df.sort_values(by="created_at", ascending=False)
        rows = user_df.to_dict(orient="records")
        for row in rows:
            for key, value in list(row.items()):
                if isinstance(value, float) and pd.isna(value):
                    row[key] = ""
            row["pdf_links"] = safe_json_loads(row.get("pdf_links_json"), [])
        return rows
