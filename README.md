# News Wire

A personal news mirror that scrapes link aggregator sites, summarizes articles with AI, and serves a newspaper-style local page.

## Features

- **Multi-site scraping** -- add any link aggregator via `sites.json`, no code changes needed
- **AI summaries** -- 2-sentence summaries via Claude API, BART transformer, or extractive fallback
- **Background updates** -- scrapes every 10 minutes, summarizes new articles automatically
- **Newspaper layout** -- articles with summaries in main column, social posts in sidebar
- **Site filtering** -- tab-based filtering when monitoring multiple sites
- **Graceful degradation** -- blocked sites marked as such, failed fetches don't break anything

## Quick Start

```bash
pip install flask requests beautifulsoup4 lxml nltk transformers torch python-dotenv

# Optional: add your Anthropic API key for best-quality summaries
cp .env.example .env
# Edit .env and add your ANTHROPIC_API_KEY

python3 app.py
# Open http://localhost:5000
```

## Adding Sites

Edit `sites.json` to add any link aggregator:

```json
{
  "id": "drudge",
  "name": "Drudge Report",
  "url": "https://drudgereport.com/",
  "enabled": true,
  "scrape_interval_minutes": 15,
  "link_filter": "external",
  "skip_domains": ["drudgereport.com"]
}
```

## Summarization Tiers

Articles are summarized using a fallback chain:

1. **Claude API** (Haiku) -- best quality, requires `ANTHROPIC_API_KEY`
2. **BART transformer** -- local model, no API key needed, slower on CPU
3. **Extractive** -- first 2 sentences of the article
4. **Meta description** -- from the page's HTML meta tags

## Endpoints

- `GET /` -- main page (optional `?site=cfp` to filter by site)
- `GET /refresh` -- trigger an immediate scrape cycle (30s cooldown)
- `GET /status` -- JSON stats (article counts, scraper state)

## OpenClaw + Telegram Integration

The `openclaw/` directory (not included in this repo) contains a workspace for delivering daily news digests to Telegram via [OpenClaw](https://openclaw.com). See the skills in `openclaw/news-workspace/skills/` for the pattern.

## Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `ANTHROPIC_API_KEY` | -- | Enables Claude API summaries |
| `FLASK_SECRET_KEY` | random | Flask session signing key |

## Security

- SSRF protection: blocks fetches to private/loopback/link-local IPs
- Binds to `127.0.0.1` only (localhost)
- CSP headers: `script-src 'none'`
- Rate-limited refresh endpoint
- Parameterized SQL queries throughout
- Jinja2 auto-escaping on all rendered content

## License

MIT
