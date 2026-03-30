import ipaddress
import logging
import socket
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from config import USER_AGENT, FETCH_TIMEOUT_SECONDS, BLOCKED_DOMAINS

log = logging.getLogger(__name__)


def _is_safe_url(url):
    """Reject URLs that resolve to private/loopback/link-local IPs (SSRF protection)."""
    try:
        hostname = urlparse(url).hostname
        if not hostname:
            return False
        addrs = socket.getaddrinfo(hostname, None)
        for family, _, _, _, sockaddr in addrs:
            ip = ipaddress.ip_address(sockaddr[0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
                log.warning("Blocked SSRF attempt to private IP: %s -> %s", url[:80], ip)
                return False
        return True
    except (socket.gaierror, ValueError):
        return False


def fetch_article(url, domain):
    """Fetch article content. Returns (text, meta_description) or raises."""
    if domain in BLOCKED_DOMAINS or domain.lstrip("www.") in BLOCKED_DOMAINS:
        return None, None

    if not _is_safe_url(url):
        return None, None

    resp = requests.get(
        url,
        headers={"User-Agent": USER_AGENT},
        timeout=FETCH_TIMEOUT_SECONDS,
        allow_redirects=True,
    )
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "lxml")

    # Extract meta description
    meta_desc = None
    for tag in soup.find_all("meta"):
        if tag.get("property") in ("og:description", "description") or \
           tag.get("name") in ("description", "og:description"):
            meta_desc = tag.get("content", "").strip()
            if meta_desc:
                break

    # Remove non-content elements
    for tag in soup.find_all(["script", "style", "nav", "header", "footer",
                               "aside", "form", "iframe", "noscript"]):
        tag.decompose()

    # Try <article> first, then <main>, then <body>
    content_el = soup.find("article") or soup.find("main") or soup.find("body")
    if content_el is None:
        return None, meta_desc

    text = content_el.get_text(separator=" ", strip=True)

    # Basic cleanup: collapse whitespace
    text = " ".join(text.split())

    if len(text) < 50:
        return None, meta_desc

    return text, meta_desc
