from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor

from flask import Flask, flash, redirect, render_template, request, session, url_for

from config import Config
from models.user_model import UserModel
from models.watchlist_model import WatchlistModel
from scrapers import (
    amazon_scraper,
    flipkart_scraper,
    googlebooks_scraper,
    openlibrary_scraper,
    web_search_scraper,
)
from services import google_books, openlibrary, pdf_detector
from utils.helpers import (
    compact_book_payload,
    decode_book_ref,
    dedupe_books,
    encode_book_ref,
    initialize_storage,
    login_required,
    validate_email,
    validate_password,
)
from utils.cache import default_cache
from utils.price_compare import combine_price_offers


app = Flask(__name__)
app.config.from_object(Config)

initialize_storage(Config)

user_model = UserModel(Config.USERS_FILE)
watchlist_model = WatchlistModel(Config.WATCHLIST_FILE)


@app.template_filter("shorten")
def shorten_text(text, length=160):
    text = str(text or "")
    if len(text) <= length:
        return text
    return text[: length - 3].rstrip() + "..."


def current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    return user_model.get_user_by_id(user_id)


def attach_book_refs(books):
    enriched = []
    for book in books:
        payload = compact_book_payload(book)
        book["book_ref"] = encode_book_ref(payload)
        enriched.append(book)
    return enriched


def safe_next_url(target):
    if not target:
        return None

    parsed_target = urlparse(target)
    parsed_host = urlparse(request.host_url)

    if not parsed_target.netloc:
        return target
    if parsed_target.netloc == parsed_host.netloc:
        return target
    return None


def scrape_prices(query):
    if not query:
        return []

    cache_key = ("scrape_prices", query.strip().lower())
    cached = default_cache.get(cache_key)
    if cached is not None:
        return cached

    scraper_fns = [
        openlibrary_scraper.search_prices,
        amazon_scraper.search_prices,
        flipkart_scraper.search_prices,
        googlebooks_scraper.search_prices,
        web_search_scraper.search_prices,
    ]

    offer_groups = []
    with ThreadPoolExecutor(max_workers=len(scraper_fns)) as executor:
        futures = [executor.submit(fn, query, Config.REQUEST_TIMEOUT) for fn in scraper_fns]
        for future in futures:
            try:
                offer_groups.append(future.result() or [])
            except Exception:
                offer_groups.append([])

    offers = combine_price_offers(*offer_groups)
    default_cache.set(cache_key, offers, ttl=240)
    return offers


def get_book_by_payload(payload):
    source = payload.get("source")
    source_id = payload.get("source_id")

    if source == "google_books" and source_id:
        details = google_books.get_book_details(source_id, timeout=Config.REQUEST_TIMEOUT)
        if details:
            return details

    if source == "open_library" and source_id:
        details = openlibrary.get_book_details(source_id, timeout=Config.REQUEST_TIMEOUT)
        if details:
            details["author"] = payload.get("author") or details.get("author")
            details["isbn"] = payload.get("isbn") or details.get("isbn")
            return details

    return payload


def user_recommendations(user_id):
    recommendations = []
    seen = set()

    watchlist_books = watchlist_model.get_watchlist(user_id)[:4]
    recent_searches = user_model.get_recent_searches(user_id)[:4]

    seeds = []
    for item in watchlist_books:
        if item.get("author") and item["author"] != "Unknown Author":
            seeds.append(item["author"])
        elif item.get("title"):
            seeds.append(item["title"])

    seeds.extend(recent_searches)

    for seed in seeds:
        similar = google_books.get_similar_books(seed, max_results=3, timeout=Config.REQUEST_TIMEOUT)
        for book in similar:
            key = (book.get("title", "").lower(), book.get("author", "").lower())
            if key in seen:
                continue
            seen.add(key)
            recommendations.append(book)
            if len(recommendations) >= 8:
                return attach_book_refs(recommendations)

    return attach_book_refs(recommendations)


@app.context_processor
def inject_globals():
    return {
        "logged_in": bool(session.get("user_id")),
        "session_username": session.get("username"),
    }


@app.after_request
def add_cache_headers(response):
    if request.path.startswith("/static/"):
        response.headers["Cache-Control"] = "public, max-age=86400, immutable"
    return response


@app.route("/")
def index():
    genres = ["Fiction", "Tech", "Science", "Finance", "Psychology", "Programming"]
    trending_books = google_books.search_books("best seller books", max_results=8, timeout=Config.REQUEST_TIMEOUT)
    if not trending_books:
        trending_books = openlibrary.search_books("popular books", max_results=8, timeout=Config.REQUEST_TIMEOUT)
    trending_books = attach_book_refs(trending_books)

    return render_template(
        "index.html",
        title="BookFinder+",
        genres=genres,
        trending_books=trending_books,
    )


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not validate_email(email):
            flash("Enter a valid email address.", "danger")
            return render_template("signup.html", title="Create Account")

        if len(username) < 3:
            flash("Username must be at least 3 characters.", "danger")
            return render_template("signup.html", title="Create Account")

        if not validate_password(password):
            flash("Password must be at least 8 characters.", "danger")
            return render_template("signup.html", title="Create Account")

        ok, payload = user_model.create_user(email, username, password)
        if not ok:
            flash(str(payload), "danger")
            return render_template("signup.html", title="Create Account")

        if isinstance(payload, dict):
            session["user_id"] = payload.get("user_id")
            session["username"] = payload.get("username")
        session.permanent = True
        flash("Your account is ready. Welcome to BookFinder+.", "success")
        return redirect(url_for("index"))

    return render_template("signup.html", title="Create Account")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        identity = request.form.get("identity", "").strip()
        password = request.form.get("password", "")

        ok, payload = user_model.authenticate(identity, password)
        if not ok:
            flash(payload, "danger")
            return render_template("login.html", title="Login")

        if isinstance(payload, dict):
            session["user_id"] = payload["user_id"]
            session["username"] = payload["username"]
        session.permanent = True
        flash("Logged in successfully.", "success")
        return redirect(url_for("index"))

    return render_template("login.html", title="Login")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


@app.route("/search", methods=["GET", "POST"])
def search():
    if request.method == "POST":
        query = request.form.get("query", "").strip()
        search_type = request.form.get("search_type", "title")

        if not query:
            flash("Enter a title, author, or ISBN to search.", "warning")
            return redirect(url_for("index"))

        return redirect(url_for("search", query=query, search_type=search_type))

    query = request.args.get("query", "").strip()
    search_type = request.args.get("search_type", "title")
    if search_type not in {"title", "author", "isbn"}:
        search_type = "title"

    if not query or len(query) > 200:
        flash("Enter a title, author, or ISBN to search.", "warning")
        return redirect(url_for("index"))

    with ThreadPoolExecutor(max_workers=3) as executor:
        gb_future = executor.submit(
            google_books.search_books,
            query,
            search_type=search_type,
            max_results=12,
            timeout=Config.REQUEST_TIMEOUT,
        )
        ol_future = executor.submit(
            openlibrary.search_books,
            query,
            search_type=search_type,
            max_results=10,
            timeout=Config.REQUEST_TIMEOUT,
        )
        price_future = executor.submit(scrape_prices, query)

        try:
            gb_books = gb_future.result() or []
        except Exception:
            gb_books = []
        try:
            ol_books = ol_future.result() or []
        except Exception:
            ol_books = []
        try:
            price_offers = price_future.result() or []
        except Exception:
            price_offers = []

    books = dedupe_books(gb_books + ol_books)
    books = attach_book_refs(books)

    user_id = session.get("user_id")
    if user_id:
        user_model.add_recent_search(user_id, query)
        for book in books:
            book["saved"] = watchlist_model.is_book_saved(user_id, book)

    pdf_hits = []
    with ThreadPoolExecutor(max_workers=4) as executor:
        link_futures = {
            executor.submit(pdf_detector.detect_pdf_links, book): book for book in books[:4]
        }
        for future, book in link_futures.items():
            try:
                links = future.result() or []
            except Exception:
                links = []
            if links:
                pdf_hits.append(
                    {
                        "title": book.get("title"),
                        "author": book.get("author"),
                        "links": links,
                        "book_ref": book.get("book_ref"),
                    }
                )

    if not books:
        flash("No results found. Try a broader query.", "info")

    return render_template(
        "results.html",
        title=f"Search: {query}",
        query=query,
        search_type=search_type,
        books=books,
        price_offers=price_offers,
        pdf_hits=pdf_hits,
    )


@app.route("/book/<book_ref>")
def book_details(book_ref):
    payload = decode_book_ref(book_ref)
    if not payload:
        flash("Unable to load book details.", "danger")
        return redirect(url_for("index"))

    book = get_book_by_payload(payload)
    book["book_ref"] = encode_book_ref(compact_book_payload(book))

    seed = book.get("author") if book.get("author") not in (None, "Unknown Author") else book.get("title")
    with ThreadPoolExecutor(max_workers=3) as executor:
        prices_future = executor.submit(scrape_prices, book.get("title", ""))
        pdf_future = executor.submit(pdf_detector.detect_pdf_links, book)
        similar_future = executor.submit(
            google_books.get_similar_books,
            seed,
            current_title=book.get("title", ""),
            max_results=6,
            timeout=Config.REQUEST_TIMEOUT,
        )

        try:
            price_offers = prices_future.result() or []
        except Exception:
            price_offers = []
        try:
            pdf_links = pdf_future.result() or []
        except Exception:
            pdf_links = []
        try:
            similar_books = similar_future.result() or []
        except Exception:
            similar_books = []

    similar_books = attach_book_refs(similar_books)

    is_saved = False
    if session.get("user_id"):
        is_saved = watchlist_model.is_book_saved(session["user_id"], book)

    return render_template(
        "book.html",
        title=book.get("title", "Book Details"),
        book=book,
        price_offers=price_offers,
        pdf_links=pdf_links,
        similar_books=similar_books,
        is_saved=is_saved,
    )


@app.route("/watchlist")
@login_required
def watchlist():
    user_id = session["user_id"]
    items = watchlist_model.get_watchlist(user_id)
    for item in items:
        payload = {
            "title": item.get("title", ""),
            "author": item.get("author", ""),
            "description": item.get("description", ""),
            "rating": item.get("rating"),
            "thumbnail": item.get("thumbnail"),
            "source": item.get("source"),
            "source_id": item.get("source_id"),
            "isbn": item.get("isbn"),
        }
        item["book_ref"] = encode_book_ref(payload)
    return render_template("watchlist.html", title="Watchlist", items=items)


@app.route("/watchlist/add", methods=["POST"])
@login_required
def add_to_watchlist():
    book_ref = request.form.get("book_ref", "")
    payload = decode_book_ref(book_ref)

    if not payload:
        flash("Unable to save this book.", "danger")
        return redirect(request.referrer or url_for("index"))

    book = get_book_by_payload(payload)
    book["pdf_links"] = pdf_detector.detect_pdf_links(book)

    ok, message = watchlist_model.add_book(session["user_id"], book)
    flash(message if isinstance(message, str) else "Book added to your watchlist.", "success" if ok else "info")

    next_url = safe_next_url(request.form.get("next"))
    return redirect(next_url or request.referrer or url_for("watchlist"))


@app.route("/watchlist/remove/<item_id>", methods=["POST"])
@login_required
def remove_from_watchlist(item_id):
    removed = watchlist_model.remove_book(session["user_id"], item_id)
    flash("Removed from watchlist." if removed else "Item not found.", "info")
    return redirect(request.referrer or url_for("watchlist"))


@app.route("/account")
@login_required
def account():
    user = current_user()
    items = watchlist_model.get_watchlist(session["user_id"])
    recent_searches = user_model.get_recent_searches(session["user_id"])
    recommendations = user_recommendations(session["user_id"])

    return render_template(
        "account.html",
        title="Account",
        user=user,
        items=items,
        recent_searches=recent_searches,
        recommendations=recommendations,
    )


@app.errorhandler(404)
def not_found(_):
    return render_template("not_found.html", title="Not Found"), 404


@app.errorhandler(500)
def server_error(_):
    flash("Something went wrong. Please try again.", "danger")
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=Config.DEBUG)
