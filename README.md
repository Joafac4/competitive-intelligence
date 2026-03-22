# Rappi Competitive Intelligence System

Automated scraping system that collects pricing, delivery fees, ETAs, and promotions from food delivery platforms in Mexico to generate actionable competitive insights.

## Platforms

| Platform | Status | Auth Required |
|----------|--------|---------------|
| **Rappi** | Working | No |
| **Uber Eats** | Working | No |
| **DiDi Food** | Ready | Yes (phone + password in `.env`) |

## Metrics Collected

- **Item price** — Price of comparable items (Big Mac, Starbucks drinks, Domino's pizza)
- **Delivery fee** — Shipping cost before discounts
- **Service fee** — Platform commission
- **ETA** — Estimated delivery time in minutes
- **Promotions** — Active discounts, coupons, offers
- **Availability** — Whether the restaurant is open/closed
- **Total price** — Final price the user pays (item + delivery + service fees)

## Quick Start

```bash
# 1. Install dependencies
uv sync
playwright install chromium

# 2. (Optional) Set DiDi credentials
cp .env.example .env
# Edit .env with your DIDI_PHONE and DIDI_PASSWORD

# 3. Discover store URLs (run once)
python main.py --discover -l 5 -r "McDonald's,Starbucks,Domino's Pizza" -s uber,rappi

# 4. Scrape using saved URLs (run as many times as needed)
python main.py -s uber,rappi

# 5. View insights
python -m analysis.insights

# 6. Launch interactive dashboard (in Spanish)
streamlit run dashboard.py
```

## CLI Reference

```bash
python main.py [OPTIONS]

Options:
  -l, --locations N        Number of locations to scrape (default: all 20)
  -r, --restaurants LIST   Comma-separated restaurant names
                           (default: "McDonald's,Starbucks,Domino's Pizza")
  -s, --scrapers LIST      Comma-separated scrapers: uber, rappi, didi, pedidosya
                           (default: uber, rappi, didi)
  --headless               Run browsers without visible window
  --discover               Phase 1: discover store URLs and save to stores.json
  --no-cache               Skip stores.json, search every time
  --stores-file PATH       Custom path for stores.json (default: config/stores.json)
```

### Examples

```bash
# Quick test: 1 location, 1 restaurant, 1 scraper
python main.py -l 1 -r "McDonald's" -s rappi

# Full run: 20 locations, 3 restaurants, all scrapers
python main.py -l 20

# Headless mode (CI/cron jobs)
python main.py --headless -l 5 -s uber,rappi
```

## Architecture

```
rappi-scraper/
├── main.py                 # CLI entry point
├── scrapers/               # One file per platform
│   ├── __init__.py         # SCRAPER_REGISTRY
│   ├── base.py             # BaseScraper: browser lifecycle, discover/scrape pipeline
│   ├── uber_eats.py
│   ├── rappi.py
│   ├── didi_food.py
│   └── pedidosya.py
├── models/
│   ├── metrics.py          # RestaurantMetrics dataclass
│   └── store.py            # StoreEntry dataclass (discovered URLs)
├── config/
│   ├── settings.py         # Timeouts, delays, credentials
│   ├── locations.py        # 20 addresses across 8 Mexican cities
│   └── stores.json         # Cached store URLs (Phase 1 output)
├── analysis/
│   ├── data.py             # Data loading, city detection, CSV export
│   └── insights.py         # Business insights and comparative analysis
├── dashboard.py            # Streamlit interactive dashboard (Spanish UI)
├── stores.py               # save/load store entries
├── output/                 # Generated CSVs and screenshots
├── .env                    # DiDi credentials (not committed)
└── pyproject.toml
```

## Two-Phase Scraping

The system uses a two-phase approach for reliability:

**Phase 1 — Discovery** (`--discover`)
- Searches for restaurants on each platform
- Saves direct store page URLs to `config/stores.json`
- Run once, or when adding new restaurants/locations

**Phase 2 — Scraping** (default)
- Navigates directly to saved URLs (no search needed)
- 100% success rate, 3x faster than searching
- Run as many times as needed for monitoring

```
Phase 1:  set_location() -> search_restaurant() -> capture page URL -> stores.json
Phase 2:  set_geolocation() -> goto(store_url) -> extract_metrics() -> CSV
```

## Analysis & Dashboard

### Console insights
```bash
python -m analysis.insights
```
Generates a comparative report with 7 analyses:
- Price comparison by platform
- Delivery fee comparison
- ETA comparison
- Price by geographic zone
- Availability rate
- Promotions summary
- Total price (item + fees) comparison

### Interactive dashboard
```bash
streamlit run dashboard.py
```
Streamlit dashboard (in Spanish) with:
- KPI cards (records, platforms, cities, success rate)
- 5 interactive Plotly charts (bar, box, pie, stacked bar)
- Top 5 actionable insights with finding/impact/recommendation
- Full data table

## Adding a New Scraper

1. Create `scrapers/my_platform.py` inheriting from `BaseScraper`
2. Implement 4 methods:
   - `set_location(address, lat, lng)` — Set delivery address
   - `search_restaurant(query)` — Search and navigate to store page
   - `extract_metrics(name, address)` — Extract pricing/ETA/promos
   - `get_store_name()` — Read store name from current page
3. Add it to `SCRAPER_REGISTRY` in `scrapers/__init__.py`
4. Run: `python main.py -s my_platform`

## Adding New Restaurants or Locations

**Restaurants:** pass them via CLI, no code changes needed:
```bash
python main.py --discover -r "Burger King,KFC,Subway" -s uber,rappi
```

**Locations:** add entries to `config/locations.py`:
```python
{"address": "Av. Example 123, Colonia, Ciudad, CP", "lat": 19.1234, "lng": -99.5678},
```

## Geographic Coverage

20 addresses across 8 Mexican cities:

| City | Addresses | Zones |
|------|-----------|-------|
| CDMX | 5 | Reforma, Insurgentes, Polanco, Roma Norte, Universidad |
| Monterrey | 4 | San Pedro, Del Valle, Tecnologico, Valle del Mirador |
| Guadalajara | 4 | Vallarta, Patria, Lopez Mateos, Monraz |
| Puebla | 2 | Huexotitla, Centro |
| Queretaro | 2 | Centro Sur, Tecnologico |
| Merida | 1 | Centro |
| Cancun | 1 | Zona Hotelera |
| Tijuana | 1 | Aviacion |

## Known Limitations

- **DiDi Food requires authentication** — Unlike Rappi and Uber Eats (publicly browsable), DiDi Food redirects to a login page. The scraper supports automatic login via `.env` credentials, but a DiDi account is required.
- **Service fee is rarely visible** — Most platforms only show the service fee at checkout, not on the store page. This field is often null in the output.
- **Item extraction is not product-specific** — The scraper captures the first menu item and price on the store page, not a specific product (e.g., "Big Mac"). Comparing the exact same item across platforms requires navigating into product detail pages, which is a planned improvement.
- **Rappi geolocation fallback** — Rappi's location picker UI changes frequently. The scraper falls back to the browser geolocation API, which works for search results but may not reflect the exact address.
- **Selector fragility** — Web scrapers depend on DOM structure, which platforms change without notice. Selectors may need periodic updates.

## Ethical Considerations

- **Rate limiting** — Random delays (1.5–3.5s) between all actions to avoid overloading servers.
- **Sequential execution** — One browser at a time, no parallel requests to the same platform.
- **Stealth config** — Webdriver flag is hidden to avoid bot detection, but no aggressive anti-detection measures (no proxy rotation, no CAPTCHA solving).
- **No account abuse** — DiDi login uses legitimate credentials; no fake accounts.
- **Public data only** — All scraped data is publicly visible to any user browsing the platform. No authentication-gated data is extracted (except DiDi, which requires a regular user account).
- **robots.txt** — Rappi and Uber Eats robots.txt were reviewed. The scraper accesses the same pages a normal user would visit.

## Tech Stack

- **Playwright** — Browser automation with stealth config
- **Pandas** — Data processing and CSV export
- **Streamlit + Plotly** — Interactive dashboard and visualizations
- **python-dotenv** — Credential management
