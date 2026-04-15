import json
from datetime import datetime, timezone
from uuid import uuid4

import bcrypt
import pandas as pd

from utils.helpers import USER_COLUMNS, ensure_excel_file, safe_json_loads


class UserModel:
    def __init__(self, file_path):
        self.file_path = file_path
        ensure_excel_file(self.file_path, USER_COLUMNS)

    def _load(self):
        try:
            return pd.read_excel(self.file_path)
        except Exception:
            return pd.DataFrame(columns=USER_COLUMNS)

    def _save(self, df):
        df.to_excel(self.file_path, index=False)

    def create_user(self, email, username, password):
        email = (email or "").strip().lower()
        username = (username or "").strip()

        df = self._load()
        if not df.empty:
            existing_emails = df["email"].astype(str).str.lower()
            existing_users = df["username"].astype(str).str.lower()
            if email in existing_emails.values:
                return False, "Email is already registered."
            if username.lower() in existing_users.values:
                return False, "Username is already taken."

        password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
        user_id = uuid4().hex

        row = {
            "user_id": user_id,
            "email": email,
            "username": username,
            "password_hash": password_hash,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "recent_searches": json.dumps([]),
        }

        df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
        self._save(df)
        return True, row

    def authenticate(self, identity, password):
        identity = (identity or "").strip()
        df = self._load()
        if df.empty:
            return False, "Invalid credentials."

        candidates = df[
            (df["email"].astype(str).str.lower() == identity.lower())
            | (df["username"].astype(str).str.lower() == identity.lower())
        ]
        if candidates.empty:
            return False, "Invalid credentials."

        user = candidates.iloc[0].to_dict()
        stored_hash = str(user.get("password_hash", ""))

        try:
            valid = bcrypt.checkpw(password.encode("utf-8"), stored_hash.encode("utf-8"))
        except Exception:
            valid = False

        if not valid:
            return False, "Invalid credentials."
        return True, user

    def get_user_by_id(self, user_id):
        df = self._load()
        if df.empty:
            return None
        match = df[df["user_id"].astype(str) == str(user_id)]
        if match.empty:
            return None
        return match.iloc[0].to_dict()

    def add_recent_search(self, user_id, query, max_items=10):
        query = (query or "").strip()
        if not query:
            return

        df = self._load()
        if df.empty:
            return

        idx = df.index[df["user_id"].astype(str) == str(user_id)]
        if len(idx) == 0:
            return

        i = idx[0]
        history = safe_json_loads(df.at[i, "recent_searches"], [])
        history = [item for item in history if item.lower() != query.lower()]
        history.insert(0, query)
        df.at[i, "recent_searches"] = json.dumps(history[:max_items])
        self._save(df)

    def get_recent_searches(self, user_id):
        user = self.get_user_by_id(user_id)
        if not user:
            return []
        return safe_json_loads(user.get("recent_searches"), [])
