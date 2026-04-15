# BookFinder+

BookFinder+ is a production-ready Flask web app for smart book discovery, price comparison, and open-access PDF detection.

## Features

- Signup/login with hashed passwords (`bcrypt`) and Flask sessions
- Search books by title, author, or ISBN
- Aggregated data from Google Books API + Open Library API
- Price comparison from scraper layer (Amazon, Flipkart, Open Library, Google Books web)
- Free access detection from Open Library, Archive.org, Gutenberg, and Google Books access info
- Watchlist system stored in Excel (`.xlsx`)
- Account dashboard with recent searches + personalized recommendations
- Modern responsive dark UI with glassmorphism, sticky nav, hover transitions, and scroll reveal animations

## Tech Stack

- Backend: Python, Flask, Requests, BeautifulSoup, Pandas, Bcrypt
- Frontend: HTML5, CSS3, Vanilla JavaScript, Jinja2
- Storage: Excel (`database/users.xlsx`, `database/watchlist.xlsx`)
- Deployment-ready: Render / Railway / PythonAnywhere

## Project Structure

```text
BookFinderPlus/
├── app.py
├── config.py
├── requirements.txt
├── Procfile
├── runtime.txt
├── services/
│   ├── google_books.py
│   ├── openlibrary.py
│   └── pdf_detector.py
├── scrapers/
│   ├── amazon_scraper.py
│   ├── flipkart_scraper.py
│   ├── googlebooks_scraper.py
│   └── openlibrary_scraper.py
├── models/
│   ├── user_model.py
│   └── watchlist_model.py
├── utils/
│   ├── helpers.py
│   └── price_compare.py
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── login.html
│   ├── signup.html
│   ├── results.html
│   ├── book.html
│   ├── account.html
│   ├── watchlist.html
│   └── not_found.html
├── static/
│   ├── css/style.css
│   ├── js/script.js
│   └── images/
└── database/
    ├── users.xlsx
    └── watchlist.xlsx
```

## Local Setup

1. Open terminal in project root:

```bash
cd BookFinderPlus
```

2. Create and activate virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

3. Install dependencies:

```bash
pip install -r requirements.txt
```

4. Optional: set environment variables:

```bash
export SECRET_KEY="replace-with-a-strong-secret"
export FLASK_DEBUG=1
```

5. Run app:

```bash
python app.py
```

6. Open in browser:

- `http://127.0.0.1:5000`

## Notes

- If `database/users.xlsx` and `database/watchlist.xlsx` do not exist, they are auto-created on startup.
- Scraping targets can change their HTML or block automated requests. The app fails gracefully and still returns API-based results.

## Security

- Password hashing with `bcrypt`
- Session-based authentication
- Input validation for signup and search
- Safe redirect handling for post-login/watchlist flows

## Deployment

See [DEPLOYMENT.md](./DEPLOYMENT.md) for Render, Railway, and PythonAnywhere steps.
