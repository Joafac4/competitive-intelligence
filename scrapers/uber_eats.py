"""Uber Eats scraper – MVP implementation with real selectors."""

from __future__ import annotations

import re

from scrapers.base import BaseScraper
from models.metrics import RestaurantMetrics


class UberEatsScraper(BaseScraper):
    PLATFORM = "uber_eats"
    BASE_URL = "https://www.ubereats.com/mx"

    async def _dismiss_overlays(self) -> None:
        """Dismiss cookie banners, promos, and any blocking overlays."""
        for text in ("Aceptar", "Accept", "Cerrar", "Close", "No gracias", "Got it"):
            try:
                btn = self.page.locator(f'button:has-text("{text}")').first
                if await btn.count() > 0:
                    await btn.click(timeout=3_000)
                    await self.random_delay(0.3, 0.5)
            except Exception:
                pass
        # Full-screen overlays can block all clicks if not removed
        try:
            await self.page.evaluate("""
                document.querySelectorAll('div').forEach(el => {
                    const style = window.getComputedStyle(el);
                    if (style.position === 'fixed' && style.zIndex > 100
                        && el.offsetWidth > window.innerWidth * 0.8
                        && el.offsetHeight > window.innerHeight * 0.8) {
                        el.remove();
                    }
                });
            """)
        except Exception:
            pass

    async def set_location(self, address: str, lat: float, lng: float) -> None:
        await self.update_geolocation(lat, lng)

        # Clear cookies so the homepage always shows the address input
        await self._context.clear_cookies()
        await self.page.goto(
            "https://www.ubereats.com/mx", wait_until="domcontentloaded"
        )
        await self.random_delay(2, 4)
        await self._dismiss_overlays()

        addr_input = self.page.locator(
            '#location-typeahead-home-input, '
            '#location-typeahead-input, '
            'input[placeholder*="dirección"], '
            'input[placeholder*="address"], '
            'input[placeholder*="Ingresa tu dirección"]'
        ).first

        if await addr_input.count() == 0:
            raise Exception("Could not find address input on homepage")

        await addr_input.click(force=True)
        await self.random_delay(0.3, 0.5)
        await addr_input.fill("")
        await addr_input.type(address, delay=50)
        await self.random_delay(2, 4)

        suggestion = self.page.locator(
            '[data-testid="location-result"], '
            '[role="option"], '
            '[class*="suggestion"], '
            'ul[role="listbox"] li'
        ).first
        if await suggestion.count() == 0:
            suggestion = self.page.locator('ul li >> visible=true').first

        if await suggestion.count() > 0:
            await suggestion.click()
        else:
            await addr_input.press("Enter")

        try:
            await self.page.wait_for_url("**/feed**", timeout=15_000)
        except Exception:
            await self.random_delay(3, 5)
        await self.random_delay(1, 2)
        await self._dismiss_overlays()

    async def _go_back_to_feed(self) -> None:
        if "/store/" in self.page.url:
            await self.page.go_back()
            await self.random_delay(1, 2)
        await self._dismiss_overlays()

    async def search_restaurant(self, query: str) -> bool:
        await self._go_back_to_feed()

        search_input = None
        for sel in (
            "#search-suggestions-typeahead-input",
            'input[placeholder*="Buscar"]',
            'input[placeholder*="buscar"]',
            'input[placeholder*="search"]',
            'input[placeholder*="Search"]',
            'input[role="combobox"]',
            'input[type="search"]:visible',
        ):
            el = self.page.locator(sel).first
            if await el.count() > 0:
                search_input = el
                break

        if search_input is None:
            for icon_sel in (
                '[data-testid*="search"]',
                'a[href*="search"]',
                'button[aria-label*="Buscar"]',
                'button[aria-label*="search"]',
            ):
                icon = self.page.locator(icon_sel).first
                if await icon.count() > 0:
                    await icon.click()
                    await self.random_delay(1, 2)
                    break
            search_input = self.page.locator(
                'input[placeholder*="Buscar"], input[placeholder*="search"], '
                'input[role="combobox"], input[type="text"]:visible'
            ).first

        if await search_input.count() == 0:
            await self.screenshot(f"no_search_input_{query}")
            return False

        await search_input.click(force=True)
        await self.random_delay(0.5, 1)
        await search_input.fill("")
        await search_input.type(query, delay=60)
        await self.random_delay(2, 4)

        suggestion = self.page.locator(
            '[data-testid="search-suggestion-result-store"]'
        ).first

        if await suggestion.count() == 0:
            await search_input.press("Enter")
            await self.random_delay(3, 5)
            store_card = self.page.locator('a[href*="/store/"]').first
            if await store_card.count() == 0:
                await self.screenshot(f"search_no_results_{query}")
                return False
            await store_card.click()
        else:
            await suggestion.click()

        try:
            await self.page.wait_for_url("**/store/**", timeout=15_000)
        except Exception:
            await self.random_delay(2, 3)
        await self.random_delay(1, 2)
        return True

    async def get_store_name(self) -> str | None:
        name = await self.safe_text('[data-testid="store-loaded"]')
        if not name:
            name = await self.safe_text('h1')
        if name:
            return name.split("\n")[0].strip()
        return None

    async def extract_metrics(self, restaurant_name: str, address: str) -> RestaurantMetrics:
        metrics = RestaurantMetrics(
            platform=self.PLATFORM,
            restaurant_name=restaurant_name,
            address_query=address,
        )

        store_header = await self.safe_text('[data-testid="store-loaded"]')
        if not store_header:
            store_header = await self.safe_text('h1')
        if store_header:
            metrics.restaurant_name = store_header.split("\n")[0].strip()

        first_item = self.page.locator(
            '[data-testid="item-thumbnail-label"], '
            '[data-testid*="menu-item"], '
            '[class*="menu-item"] span'
        ).first
        if await first_item.count() > 0:
            metrics.item_name = (await first_item.inner_text()).strip()

        # Skip "$$" style price-range indicators, find actual prices
        price_spans = self.page.locator('span:has-text("$")')
        price_count = await price_spans.count()
        for i in range(min(price_count, 20)):
            txt = (await price_spans.nth(i).inner_text()).strip()
            parsed = self._parse_price(txt)
            if parsed and parsed > 1:
                metrics.item_price = parsed
                break

        fee_text = await self.safe_text('text=/[Cc]osto de env/i')
        if not fee_text:
            for fee_sel in ('text=/[Ee]nv[ií]o.*\\$/i', 'text=/[Dd]elivery.*\\$/i',
                            'text=/\\$.*[Ee]nv[ií]o/i', 'text=/[Gg]ratis.*[Ee]nv/i'):
                fee_text = await self.safe_text(fee_sel, timeout=3_000)
                if fee_text:
                    break
        if fee_text:
            fee_val = self._parse_delivery_fee(fee_text)
            # Fees above $200 MXN are likely parse errors (picked up a product price)
            if fee_val <= 200:
                metrics.delivery_fee = fee_val
            else:
                metrics.delivery_fee = 0.0

        svc_text = await self.safe_text('text=/[Cc]omisi[oó]n|[Ss]ervice [Ff]ee|[Cc]argo por servicio/i', timeout=3_000)
        if svc_text:
            match = re.search(r"\$\s*([\d,.]+)", svc_text)
            if match:
                metrics.service_fee = float(match.group(1).replace(",", ""))

        # ETA can load asynchronously; try multiple patterns
        for eta_sel in (
            'text=/\\d+[–-]\\d+\\s*min/',   # "15–25 min" range format
            'text=/\\d+\\s*min/',             # "20 min" simple format
            '[data-testid*="time"]',
            '[data-testid*="eta"]',
        ):
            eta_el = self.page.locator(eta_sel).first
            if await eta_el.count() > 0:
                eta_text = (await eta_el.inner_text()).strip()
                # Extract first number from text like "15–25 min" or "20 min"
                match = re.search(r"(\d+)", eta_text)
                if match:
                    metrics.eta_minutes = int(match.group(1))
                    break

        promos = await self.safe_texts('[data-testid*="promo"], [data-testid*="offer"]')
        if not promos:
            promo_els = self.page.locator('text=/descuento|gratis|2x1|off|promo/i')
            count = await promo_els.count()
            for i in range(min(count, 5)):
                txt = (await promo_els.nth(i).inner_text()).strip()
                if len(txt) < 120:
                    promos.append(txt)
        metrics.promotions = promos

        return metrics

    @staticmethod
    def _parse_price(text: str) -> float | None:
        match = re.search(r"\$\s*([\d,.]+)", text)
        if match:
            return float(match.group(1).replace(",", ""))
        return None

    async def extract_menu_items(self) -> list[tuple[str, float]]:
        """Extract menu items from Uber Eats store page."""
        items: list[tuple[str, float]] = []
        try:
            # Uber Eats uses li elements with item labels and price spans
            item_els = self.page.locator('[data-testid="item-thumbnail-label"]')
            count = await item_els.count()
            for i in range(min(count, 30)):
                try:
                    item_el = item_els.nth(i)
                    name = (await item_el.inner_text()).strip()
                    if not name or len(name) < 2:
                        continue
                    # Find price in the same parent container
                    parent = item_el.locator("xpath=ancestor::li[1]")
                    if await parent.count() == 0:
                        parent = item_el.locator("xpath=ancestor::*[3]")
                    price_el = parent.locator('span:has-text("$")').first
                    if await price_el.count() > 0:
                        price_text = (await price_el.inner_text()).strip()
                        match = re.search(r"\$\s*([\d,.]+)", price_text)
                        if match:
                            price = float(match.group(1).replace(",", ""))
                            if price > 1:
                                items.append((name, price))
                except Exception:
                    continue
        except Exception:
            pass
        if not items:
            return await super().extract_menu_items()
        return items

    @staticmethod
    def _parse_delivery_fee(text: str) -> float:
        match = re.search(r"MXN\$?([\d,.]+)", text)
        if match:
            return float(match.group(1).replace(",", ""))
        if "0" in text:
            return 0.0
        return 0.0
