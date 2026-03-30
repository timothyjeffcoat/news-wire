import logging
import threading
import time

from config import SCRAPE_INTERVAL_MINUTES, FETCH_DELAY_SECONDS, SITES
from scraper import scrape_site, ingest_links
from fetcher import fetch_article
from summarizer import summarize
from db import get_pending_articles, update_article

log = logging.getLogger(__name__)


class BackgroundScraper:
    def __init__(self):
        self._stop_event = threading.Event()
        self._thread = None
        self.last_run = None
        self.running = False

    def start(self):
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        log.info("Background scraper started (default interval: %d min)", SCRAPE_INTERVAL_MINUTES)

    def stop(self):
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=5)

    def trigger_now(self):
        """Run a cycle immediately in a separate thread."""
        threading.Thread(target=self.run_cycle, daemon=True).start()

    def _loop(self):
        # Run immediately on start
        self.run_cycle()

        while not self._stop_event.is_set():
            self._stop_event.wait(timeout=SCRAPE_INTERVAL_MINUTES * 60)
            if not self._stop_event.is_set():
                self.run_cycle()

    def run_cycle(self):
        self.running = True
        try:
            log.info("=== Starting scrape cycle ===")

            # Step 1: Scrape all enabled sites and ingest links
            enabled_sites = [s for s in SITES if s.get("enabled", True)]
            for site_config in enabled_sites:
                try:
                    links = scrape_site(site_config)
                    ingest_links(links)
                except Exception as e:
                    log.error("Failed to scrape %s: %s", site_config.get("name", site_config["id"]), e)

            # Step 2: Fetch and summarize pending articles
            pending = get_pending_articles(limit=100)
            log.info("Processing %d pending articles", len(pending))

            for row in pending:
                article_id = row["id"]
                url = row["url"]
                domain = row["domain"]

                try:
                    text, meta_desc = fetch_article(url, domain)

                    if text is None and meta_desc is None:
                        update_article(article_id, None, None, None, "skipped")
                        log.info("  Skipped: %s", url[:80])
                        continue

                    summary, strategy = summarize(text, meta_desc)
                    status = "success" if summary else "failed"
                    update_article(article_id, text[:5000] if text else None,
                                   summary, strategy, status)
                    log.info("  %s (%s): %s", status, strategy or "none", url[:80])

                except Exception as e:
                    update_article(article_id, None, None, None, "failed")
                    log.warning("  Failed: %s - %s", url[:80], e)

                time.sleep(FETCH_DELAY_SECONDS)

            self.last_run = time.time()
            log.info("=== Scrape cycle complete ===")

        except Exception as e:
            log.error("Scrape cycle failed: %s", e)
        finally:
            self.running = False
