import logging
import os
import time

from dotenv import load_dotenv
load_dotenv()

from flask import Flask, render_template, redirect, url_for, jsonify, request

from config import FLASK_HOST, FLASK_PORT, SITES
from db import init_db, get_articles_for_display, get_stats
from scheduler import BackgroundScraper

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    datefmt="%H:%M:%S",
)

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", os.urandom(32))

# Security headers
@app.after_request
def set_security_headers(response):
    if request.path.startswith("/pointcast") or request.path.startswith("/api/"):
        csp = "default-src 'self'; script-src 'self'; style-src 'self'"
    else:
        csp = "default-src 'self'; script-src 'none'; style-src 'self'"
    response.headers["Content-Security-Policy"] = csp
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    return response

# Simple rate limiting for /refresh
_last_refresh = 0

scraper = BackgroundScraper()


@app.route("/")
def index():
    site_id = request.args.get("site")
    articles, social = get_articles_for_display(site_id=site_id)
    stats = get_stats(site_id=site_id)
    return render_template(
        "index.html",
        articles=articles,
        social=social,
        stats=stats,
        sites=SITES,
        current_site=site_id,
    )


@app.route("/refresh")
def refresh():
    global _last_refresh
    now = time.time()
    if now - _last_refresh < 30:
        return redirect(url_for("index"))
    _last_refresh = now
    scraper.trigger_now()
    return redirect(url_for("index"))


@app.route("/pointcast")
def pointcast():
    return render_template("pointcast.html", sites=SITES)


@app.route("/api/articles")
def api_articles():
    site_id = request.args.get("site")
    limit = min(int(request.args.get("limit", 100)), 200)
    articles, social = get_articles_for_display(site_id=site_id, limit=limit)
    return jsonify({
        "articles": [dict(a) for a in articles],
        "social": [dict(s) for s in social],
        "stats": get_stats(site_id=site_id),
        "sites": [s for s in SITES if s.get("enabled", True)],
    })


@app.route("/status")
def status():
    stats = get_stats()
    stats["scraper_running"] = scraper.running
    stats["last_run"] = scraper.last_run
    return jsonify(stats)


if __name__ == "__main__":
    init_db()
    scraper.start()
    app.run(host=FLASK_HOST, port=FLASK_PORT, debug=False)
