import logging
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from config import USER_AGENT, SOCIAL_DOMAINS, BLOCKED_DOMAINS
from db import upsert_article

log = logging.getLogger(__name__)

SKIP_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".mp4", ".mp3", ".pdf"}


def _classify(domain):
    bare = domain.lstrip("www.")
    if bare in SOCIAL_DOMAINS or domain in SOCIAL_DOMAINS:
        return "social"
    return "article"


def scrape_site(site_config):
    """Fetch a site's homepage, extract and classify external links from main content.

    Args:
        site_config: dict with keys 'id', 'name', 'url', 'skip_domains', 'link_filter'.
    """
    site_url = site_config["url"]
    site_id = site_config["id"]
    skip_domains = set(site_config.get("skip_domains", []))
    link_filter = site_config.get("link_filter", "external")

    log.info("Scraping %s (%s)", site_config["name"], site_url)
    resp = requests.get(site_url, headers={"User-Agent": USER_AGENT}, timeout=15)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "lxml")

    # Try to find the main content area
    content = (
        soup.find("main")
        or soup.find("div", {"id": "content"})
        or soup.find("div", {"class": "site-content"})
        or soup.find("div", {"id": "primary"})
        or soup.body
    )

    seen = set()
    results = []

    for a_tag in content.find_all("a", href=True):
        url = a_tag["href"].strip()
        if not url.startswith("http"):
            continue

        parsed = urlparse(url)
        domain = parsed.netloc.lower()

        # Skip domains that belong to the site itself
        if domain in skip_domains:
            continue

        # If link_filter is "external", skip internal links based on site URL domain
        if link_filter == "external":
            site_domain = urlparse(site_url).netloc.lower()
            if domain == site_domain:
                continue

        if any(url.lower().endswith(ext) for ext in SKIP_EXTENSIONS):
            continue
        if url in seen:
            continue
        seen.add(url)

        title = a_tag.get_text(strip=True)[:200] or domain
        if not title or len(title) < 3:
            title = domain

        category = _classify(domain)
        results.append((url, title, category, domain, site_id))

    log.info("Found %d links (%d articles, %d social) from %s",
             len(results),
             sum(1 for r in results if r[2] == "article"),
             sum(1 for r in results if r[2] == "social"),
             site_config["name"])
    return results


def ingest_links(links):
    """Save scraped links to the database, mark blocked domains as skipped."""
    for url, title, category, domain, site_id in links:
        upsert_article(url, title, category, domain, site_id)

    # Mark blocked domains as skipped in bulk
    from db import _connect, _lock
    with _lock:
        conn = _connect()
        for domain in BLOCKED_DOMAINS:
            conn.execute("""
                UPDATE articles SET fetch_status = 'skipped'
                WHERE domain = ? AND fetch_status = 'pending'
            """, (domain,))
        conn.commit()
        conn.close()
