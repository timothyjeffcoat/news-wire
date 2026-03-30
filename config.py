import json
import os

DATABASE_PATH = os.path.join(os.path.dirname(__file__), "news.db")
SITES_JSON_PATH = os.path.join(os.path.dirname(__file__), "sites.json")

SCRAPE_INTERVAL_MINUTES = 10
FETCH_DELAY_SECONDS = 1.0
FETCH_TIMEOUT_SECONDS = 10

FLASK_HOST = "127.0.0.1"
FLASK_PORT = 5000

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)


def load_sites():
    """Load site configurations from sites.json."""
    with open(SITES_JSON_PATH, "r") as f:
        return json.load(f)


SITES = load_sites()

SOCIAL_DOMAINS = {
    "x.com", "twitter.com", "youtube.com", "youtu.be",
    "instagram.com", "truthsocial.com", "rumble.com",
    "tiktok.com",
}

BLOCKED_DOMAINS = {
    "www.cnbc.com", "cnbc.com",
    "www.politico.com", "politico.com",
    "nypost.com", "www.nypost.com",
    "www.nytimes.com", "nytimes.com",
    "www.dailymail.co.uk", "dailymail.co.uk",
}

SUMMARIZER_MODEL = "facebook/bart-large-cnn"
SUMMARIZER_MAX_INPUT_WORDS = 800
SUMMARIZER_MAX_LENGTH = 80
SUMMARIZER_MIN_LENGTH = 20
