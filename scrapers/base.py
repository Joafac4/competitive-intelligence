"""Abstract base scraper with stealth, delays, and structured output."""

from __future__ import annotations

import asyncio
import os
import random
from abc import ABC, abstractmethod
from datetime import datetime, timezone

import pandas as pd
from playwright.async_api import Browser, BrowserContext, Page, async_playwright

from config import settings
from models.metrics import RestaurantMetrics
from models.store import StoreEntry


class BaseScraper(ABC):
    """Base class all platform scrapers inherit from.

    Handles browser lifecycle, stealth config, random delays,
    and the collect -> DataFrame -> CSV pipeline.
    """

    PLATFORM: str = "base"

    def __init__(self, headless: bool = settings.HEADLESS) -> None:
        self._headless = headless
        self._playwright = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None
        self.page: Page | None = None
        self.results: list[RestaurantMetrics] = []

    async def start(self) -> None:
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(headless=self._headless)
        self._context = await self._browser.new_context(
            viewport=settings.VIEWPORT,
            locale="es-MX",
            timezone_id="America/Mexico_City",
            geolocation={"latitude": 19.4284, "longitude": -99.1556},
            permissions=["geolocation"],
        )
        # Prevent bot detection by hiding the webdriver flag
        await self._context.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )
        self.page = await self._context.new_page()
        self.page.set_default_timeout(settings.SELECTOR_TIMEOUT)
        self.page.set_default_navigation_timeout(settings.NAVIGATION_TIMEOUT)

    async def stop(self) -> None:
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()

    async def __aenter__(self):
        await self.start()
        return self

    async def __aexit__(self, *exc):
        await self.stop()

    async def update_geolocation(self, lat: float, lng: float) -> None:
        """Update browser geolocation for the current context."""
        await self._context.set_geolocation({"latitude": lat, "longitude": lng})

    async def random_delay(self, low: float | None = None, high: float | None = None) -> None:
        low = low or settings.MIN_DELAY
        high = high or settings.MAX_DELAY
        await asyncio.sleep(random.uniform(low, high))

    async def safe_text(self, selector: str, timeout: int = 5_000) -> str | None:
        """Return inner text of first match, or None if missing."""
        try:
            el = self.page.locator(selector).first
            await el.wait_for(timeout=timeout)
            return (await el.inner_text()).strip()
        except Exception:
            return None

    async def safe_texts(self, selector: str) -> list[str]:
        """Return inner text of all matches."""
        try:
            elements = self.page.locator(selector)
            count = await elements.count()
            return [
                (await elements.nth(i).inner_text()).strip()
                for i in range(count)
            ]
        except Exception:
            return []

    async def screenshot(self, name: str) -> None:
        """Save a debug screenshot to the output directory."""
        try:
            path = os.path.join(settings.OUTPUT_DIR, "screenshots")
            os.makedirs(path, exist_ok=True)
            await self.page.screenshot(
                path=os.path.join(path, f"{self.PLATFORM}_{name}.png"),
                full_page=False,
            )
        except Exception:
            pass

    @abstractmethod
    async def set_location(self, address: str, lat: float, lng: float) -> None:
        """Navigate to the platform and set the delivery address."""

    @abstractmethod
    async def search_restaurant(self, query: str) -> bool:
        """Search for a restaurant. Return True if found."""

    @abstractmethod
    async def extract_metrics(self, restaurant_name: str, address: str) -> RestaurantMetrics:
        """Extract pricing, ETA, and promo data from the current page."""

    @abstractmethod
    async def get_store_name(self) -> str | None:
        """Return the restaurant name from the current store page."""

    async def extract_menu_items(self) -> list[tuple[str, float]]:
        """Scan page for all visible (item_name, price) pairs.

        Default implementation looks for common patterns. Scrapers can
        override for platform-specific extraction.
        """
        import re
        items: list[tuple[str, float]] = []
        try:
            price_els = self.page.locator('text=/^\\$\\s*\\d/')
            count = await price_els.count()
            for i in range(min(count, 40)):
                el = price_els.nth(i)
                price_text = (await el.inner_text()).strip()
                match = re.search(r"\$\s*([\d,.]+)", price_text)
                if not match:
                    continue
                price = float(match.group(1).replace(",", ""))
                if price < 2:
                    continue

                # Walk up to find the item name near this price
                name = None
                for tag in ("h3", "h4", "span", "p", "div"):
                    sibling = el.locator(f"xpath=ancestor::*[1]//{tag}")
                    if await sibling.count() > 0:
                        candidate = (await sibling.first.inner_text()).strip()
                        if 2 < len(candidate) < 80 and "$" not in candidate:
                            name = candidate
                            break
                if name and not any(name == n for n, _ in items):
                    items.append((name, price))
        except Exception:
            pass
        return items

    @staticmethod
    def match_target_items(
        menu_items: list[tuple[str, float]],
        targets: list[str],
    ) -> list[tuple[str, str, float]]:
        """Match menu items against target product names.

        Returns list of (target_name, actual_name, price) for matches found.
        Uses case-insensitive substring matching.
        """
        matches: list[tuple[str, str, float]] = []
        used_targets: set[str] = set()
        for target in targets:
            target_lower = target.lower()
            for item_name, price in menu_items:
                if target_lower in item_name.lower() or item_name.lower() in target_lower:
                    if target not in used_targets:
                        matches.append((target, item_name, price))
                        used_targets.add(target)
                        break
        return matches

    async def scrape(
        self,
        locations: list[dict],
        restaurant_queries: list[str],
    ) -> pd.DataFrame:
        """Main entry point: iterate locations × restaurants, collect metrics."""
        consecutive_loc_failures = 0

        for loc in locations:
            try:
                await self.set_location(loc["address"], loc["lat"], loc["lng"])
                await self.random_delay(1, 2)
                consecutive_loc_failures = 0
            except Exception as e:
                consecutive_loc_failures += 1
                print(f"[{self.PLATFORM}] Location failed ({loc['address'][:40]}…): {e}")
                await self.screenshot(f"loc_fail_{consecutive_loc_failures}")
                if consecutive_loc_failures >= 3:
                    print(f"[{self.PLATFORM}] 3 consecutive location failures, stopping.")
                    break
                continue

            for query in restaurant_queries:
                try:
                    found = await self.search_restaurant(query)
                    if not found:
                        self.results.append(
                            RestaurantMetrics(
                                platform=self.PLATFORM,
                                restaurant_name=query,
                                address_query=loc["address"],
                                available=False,
                                error="not_found",
                            )
                        )
                        continue
                    await self.random_delay(1, 2)
                    metrics = await self.extract_metrics(query, loc["address"])
                    self.results.append(metrics)
                except Exception as e:
                    print(f"[{self.PLATFORM}] Error scraping '{query}': {e}")
                    self.results.append(
                        RestaurantMetrics(
                            platform=self.PLATFORM,
                            restaurant_name=query,
                            address_query=loc["address"],
                            available=False,
                            error=str(e)[:200],
                        )
                    )
                await self.random_delay(1, 2)

        return self.to_dataframe()

    async def discover(
        self,
        locations: list[dict],
        restaurant_queries: list[str],
    ) -> list[StoreEntry]:
        """Phase 1: search for restaurants and capture their direct URLs."""
        entries: list[StoreEntry] = []
        consecutive_loc_failures = 0

        for loc in locations:
            try:
                await self.set_location(loc["address"], loc["lat"], loc["lng"])
                await self.random_delay(1, 2)
                consecutive_loc_failures = 0
            except Exception as e:
                consecutive_loc_failures += 1
                print(f"[{self.PLATFORM}] Location failed ({loc['address'][:40]}…): {e}")
                await self.screenshot(f"discover_loc_fail_{consecutive_loc_failures}")
                if consecutive_loc_failures >= 3:
                    print(f"[{self.PLATFORM}] 3 consecutive location failures, stopping.")
                    break
                continue

            for query in restaurant_queries:
                try:
                    found = await self.search_restaurant(query)
                    if not found:
                        print(f"[{self.PLATFORM}] '{query}' not found at {loc['address'][:40]}…")
                        continue
                    await self.random_delay(1, 2)

                    store_url = self.page.url
                    store_name = await self.get_store_name() or query

                    entry = StoreEntry(
                        platform=self.PLATFORM,
                        restaurant_query=query,
                        restaurant_name=store_name,
                        store_url=store_url,
                        address_query=loc["address"],
                        lat=loc["lat"],
                        lng=loc["lng"],
                        discovered_at=datetime.now(timezone.utc).isoformat(),
                    )
                    entries.append(entry)
                    print(f"[{self.PLATFORM}] Discovered: {store_name} -> {store_url}")
                except Exception as e:
                    print(f"[{self.PLATFORM}] Error discovering '{query}': {e}")
                await self.random_delay(1, 2)

        return entries

    async def scrape_direct(
        self,
        store_entries: list[StoreEntry],
        target_items: list[str] | None = None,
    ) -> pd.DataFrame:
        """Phase 2: scrape metrics by navigating directly to saved store URLs.

        If target_items is provided, scans the menu for specific products
        and creates one row per matched item (e.g., "Big Mac", "McTrio").
        Otherwise falls back to extracting the first item found.
        """
        # Set location once per unique address so ETA and fees are accurate
        last_address = None
        for entry in store_entries:
            try:
                if entry.address_query != last_address:
                    await self.set_location(entry.address_query, entry.lat, entry.lng)
                    await self.random_delay(1, 2)
                    last_address = entry.address_query

                await self.page.goto(entry.store_url, wait_until="domcontentloaded")
                await self.random_delay(2, 4)

                base_metrics = await self.extract_metrics(entry.restaurant_name, entry.address_query)
                base_metrics.restaurant_query = entry.restaurant_query

                if target_items:
                    menu = await self.extract_menu_items()
                    matches = self.match_target_items(menu, target_items)
                    if matches:
                        for target_name, actual_name, price in matches:
                            m = RestaurantMetrics(
                                platform=base_metrics.platform,
                                restaurant_name=base_metrics.restaurant_name,
                                address_query=base_metrics.address_query,
                                restaurant_query=entry.restaurant_query,
                                item_name=actual_name,
                                item_price=price,
                                delivery_fee=base_metrics.delivery_fee,
                                service_fee=base_metrics.service_fee,
                                eta_minutes=base_metrics.eta_minutes,
                                promotions=base_metrics.promotions,
                                available=True,
                            )
                            self.results.append(m)
                    else:
                        # No target items matched — keep original with what was found
                        self.results.append(base_metrics)
                else:
                    self.results.append(base_metrics)

            except Exception as e:
                print(f"[{self.PLATFORM}] Error scraping '{entry.restaurant_name}' at {entry.store_url}: {e}")
                self.results.append(
                    RestaurantMetrics(
                        platform=self.PLATFORM,
                        restaurant_name=entry.restaurant_name,
                        address_query=entry.address_query,
                        restaurant_query=entry.restaurant_query,
                        available=False,
                        error=str(e)[:200],
                    )
                )
            await self.random_delay(1, 2)

        return self.to_dataframe()

    def to_dataframe(self) -> pd.DataFrame:
        return pd.DataFrame([r.to_dict() for r in self.results])

    def export_csv(self, path: str | None = None) -> str:
        path = path or os.path.join(settings.OUTPUT_DIR, settings.OUTPUT_FILE)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        df = self.to_dataframe()
        df.to_csv(path, index=False, encoding="utf-8-sig")
        print(f"[{self.PLATFORM}] Exported {len(df)} rows -> {path}")
        return path
