# Deployment Guide

## Render

1. Push project to GitHub.
2. In Render, create a new **Web Service** from the repository.
3. Set:
   - Runtime: `Python 3`
   - Build command: `pip install -r requirements.txt`
   - Start command: `gunicorn app:app`
4. Add environment variable:
   - `SECRET_KEY` = strong random string
5. Deploy.

## Railway

1. Create a new Railway project and connect the GitHub repo.
2. Railway auto-detects Python app.
3. Ensure start command is:
   - `gunicorn app:app`
4. Add environment variable:
   - `SECRET_KEY`
5. Deploy.

## PythonAnywhere

1. Upload project or clone from GitHub.
2. Create a virtualenv and install dependencies:
   - `pip install -r requirements.txt`
3. Create a new **Web App** (manual Flask config).
4. Point WSGI file to your app object:
   - `from app import app as application`
5. Set environment variable `SECRET_KEY` in WSGI config or dashboard.
6. Reload the web app.

## Production Checklist

- Set `SECRET_KEY` to a strong value.
- Keep `FLASK_DEBUG=0` in production.
- Monitor scraper reliability and timeout settings.
- Back up `database/*.xlsx` regularly.
