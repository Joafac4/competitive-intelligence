"""Entry point: run the competitive intelligence pipeline.

Usage examples:
    python main.py --discover -l 3 -r "McDonald's,Starbucks" -s uber,rappi
    python main.py -s uber,rappi
    python main.py --no-cache -l 3 -r "McDonald's" -s rappi
    python main.py --headless -l 5
"""

from __future__ import annotations

from dotenv import load_dotenv
load_dotenv()

import argparse
import asyncio
import os

import pandas as pd

from config import settings
from config.locations import LOCATIONS
from scrapers import SCRAPER_REGISTRY
from scrapers.uber_eats import UberEatsScraper
from scrapers.rappi import RappiScraper
from scrapers.didi_food import DidiScraper
from stores import save_stores, load_stores, DEFAULT_STORES_PATH

DEFAULT_RESTAURANTS = [
    "McDonald's",
    "Starbucks",
    "Domino's Pizza",
]
DEFAULT_SCRAPERS = [UberEatsScraper, RappiScraper, DidiScraper]

# Target items to search for on each restaurant page.
# When set, the scraper creates one row per matched item instead of
# just grabbing the first item found.
TARGET_ITEMS: dict[str, list[str]] = {
    "McDonald's": ["Big Mac", "McTrio", "McNuggets", "Combo", "Cuarto de Libra"],
    "Starbucks": ["Cappuccino", "Latte", "Frappuccino", "Americano"],
    "Domino's Pizza": ["Pepperoni", "Hawaiana", "Mediana", "Grande"],
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Competitive intelligence scraper for food delivery platforms in Mexico.",
    )
    parser.add_argument("--locations", "-l", type=int, default=None,
                        help="Number of locations to scrape (default: all 20).")
    parser.add_argument("--restaurants", "-r", type=str, default=None,
                        help='Comma-separated restaurant names.')
    parser.add_argument("--scrapers", "-s", type=str, default=None,
                        help=f"Comma-separated scrapers: {','.join(SCRAPER_REGISTRY.keys())}")
    parser.add_argument("--headless", action="store_true", default=False,
                        help="Run browsers without visible window.")
    parser.add_argument("--discover", action="store_true", default=False,
                        help="Phase 1: discover store URLs and save to stores.json.")
    parser.add_argument("--no-cache", action="store_true", default=False,
                        help="Ignore stores.json, use search-based scraping.")
    parser.add_argument("--stores-file", type=str, default=None,
                        help=f"Path to stores JSON file (default: {DEFAULT_STORES_PATH}).")
    return parser.parse_args()


def resolve_args(args: argparse.Namespace) -> tuple[list[dict], list[str], list[type], str]:
    """Parse CLI args into (locations, restaurants, scraper_classes, stores_path)."""
    locations = LOCATIONS[:args.locations] if args.locations else LOCATIONS
    restaurants = [r.strip() for r in args.restaurants.split(",")] if args.restaurants else DEFAULT_RESTAURANTS

    if args.scrapers:
        names = [n.strip().lower() for n in args.scrapers.split(",")]
        scrapers = []
        for name in names:
            if name not in SCRAPER_REGISTRY:
                raise ValueError(f"Unknown scraper '{name}'. Options: {', '.join(SCRAPER_REGISTRY.keys())}")
            scrapers.append(SCRAPER_REGISTRY[name])
    else:
        scrapers = DEFAULT_SCRAPERS

    stores_path = args.stores_file or DEFAULT_STORES_PATH
    return locations, restaurants, scrapers, stores_path


def print_config(phase: str, scrapers: list[type], headless: bool, **extra) -> None:
    print(f"\n{'='*60}")
    print(f"  {phase}")
    print(f"{'='*60}")
    for key, val in extra.items():
        print(f"  {key}: {val}")
    print(f"  Scrapers: {[s.PLATFORM for s in scrapers]}")
    print(f"  Headless: {headless}")
    print()


def export_combined(results: list[pd.DataFrame]) -> None:
    """Combine dataframes and export to the combined CSV."""
    frames = [df for df in results if not df.empty]
    if not frames:
        print("No data collected from any platform.")
        return

    combined = pd.concat(frames, ignore_index=True)
    out_path = os.path.join(settings.OUTPUT_DIR, settings.OUTPUT_FILE)
    os.makedirs(settings.OUTPUT_DIR, exist_ok=True)
    combined.to_csv(out_path, index=False, encoding="utf-8-sig")
    print(f"\n{'='*60}")
    print(f"  Combined {len(combined)} rows -> {out_path}")
    print(f"  Platforms: {combined['platform'].unique().tolist()}")
    print(f"{'='*60}")


async def phase_discover(scrapers, locations, restaurants, headless, stores_path) -> None:
    """Phase 1: search for restaurants and save their direct URLs."""
    print_config("PHASE 1: DISCOVERY", scrapers, headless,
                 Locations=len(locations), Restaurants=restaurants, Stores=stores_path)

    all_entries = []
    for scraper_cls in scrapers:
        try:
            async with scraper_cls(headless=headless) as scraper:
                entries = await scraper.discover(locations, restaurants)
                all_entries.extend(entries)
        except Exception as e:
            print(f"[{scraper_cls.PLATFORM}] Discovery failed: {e}")

    if all_entries:
        save_stores(all_entries, stores_path)
        print(f"\nDiscovered {len(all_entries)} store URLs -> {stores_path}")
    else:
        print("No stores discovered.")


async def phase_direct(scrapers, headless, stores_path) -> None:
    """Phase 2: scrape metrics by navigating directly to saved store URLs."""
    all_stores = load_stores(stores_path)
    platform_to_cls = {s.PLATFORM: s for s in scrapers}

    stores_by_platform: dict[str, list] = {}
    for entry in all_stores:
        if entry.platform in platform_to_cls:
            stores_by_platform.setdefault(entry.platform, []).append(entry)

    if not stores_by_platform:
        print(f"No stores in {stores_path} for selected scrapers.")
        print("Run with --discover first, or use --no-cache.")
        return

    total = sum(len(v) for v in stores_by_platform.values())
    print_config("PHASE 2: DIRECT SCRAPING", scrapers, headless,
                 Stores=f"{total} from {stores_path}")

    # Build target items list from store entries' restaurant queries
    all_targets: list[str] = []
    for entries in stores_by_platform.values():
        for e in entries:
            if e.restaurant_query in TARGET_ITEMS:
                for item in TARGET_ITEMS[e.restaurant_query]:
                    if item not in all_targets:
                        all_targets.append(item)

    results = []
    for platform, entries in stores_by_platform.items():
        scraper_cls = platform_to_cls[platform]
        try:
            async with scraper_cls(headless=headless) as scraper:
                df = await scraper.scrape_direct(entries, target_items=all_targets or None)
                scraper.export_csv(os.path.join(settings.OUTPUT_DIR, f"{scraper.PLATFORM}.csv"))
                results.append(df)
        except Exception as e:
            print(f"[{scraper_cls.PLATFORM}] Scraper failed: {e}")
            results.append(pd.DataFrame())

    export_combined(results)


async def phase_search(scrapers, locations, restaurants, headless) -> None:
    """Fallback: search for restaurants each time (no cache)."""
    print_config("SCRAPING (search mode)", scrapers, headless,
                 Locations=len(locations), Restaurants=restaurants)

    results = []
    for scraper_cls in scrapers:
        try:
            async with scraper_cls(headless=headless) as scraper:
                df = await scraper.scrape(locations, restaurants)
                scraper.export_csv(os.path.join(settings.OUTPUT_DIR, f"{scraper.PLATFORM}.csv"))
                results.append(df)
        except Exception as e:
            print(f"[{scraper_cls.PLATFORM}] Scraper failed: {e}")
            results.append(pd.DataFrame())

    export_combined(results)


async def main() -> None:
    args = parse_args()
    locations, restaurants, scrapers, stores_path = resolve_args(args)

    if args.discover:
        await phase_discover(scrapers, locations, restaurants, args.headless, stores_path)
    elif not args.no_cache and os.path.exists(stores_path):
        await phase_direct(scrapers, args.headless, stores_path)
    else:
        await phase_search(scrapers, locations, restaurants, args.headless)


if __name__ == "__main__":
    asyncio.run(main())
