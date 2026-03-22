"""Rappi scraper – extracts pricing, delivery, and promo data from rappi.com.mx."""

from __future__ import annotations

import json
import re

from scrapers.base import BaseScraper
from models.metrics import RestaurantMetrics


class RappiScraper(BaseScraper):
    PLATFORM = "rappi"
    BASE_URL = "https://www.rappi.com.mx"

    async def _dismiss_popups(self) -> None:
        for text in ("Aceptar", "Cerrar", "No gracias", "Ahora no"):
            try:
                btn = self.page.locator(f'button:has-text("{text}")').first
                if await btn.count() > 0:
                    await btn.click(timeout=3_000)
                    await self.random_delay(0.3, 0.5)
            except Exception:
                pass

    async def set_location(self, address: str, lat: float, lng: float) -> None:
        await self.update_geolocation(lat, lng)

        await self.page.goto(self.BASE_URL, wait_until="domcontentloaded")
        await self.random_delay(2, 4)
        await self._dismiss_popups()

        for geo_text in ("Usa tu ubicación actual", "Usar ubicación", "Mi ubicación"):
            use_loc = self.page.get_by_text(geo_text).first
            if await use_loc.count() > 0:
                await use_loc.click()
                await self.random_delay(2, 3)
                await self._dismiss_popups()
                for confirm_text in ("Confirmar", "Guardar", "Aceptar", "Listo", "Continuar"):
                    confirm = self.page.locator(f'button:has-text("{confirm_text}")').first
                    if await confirm.count() > 0:
                        await confirm.click()
                        await self.random_delay(1, 2)
                        break
                return

        addr_input = self.page.locator(
            'input[placeholder*="dirección"], '
            'input[placeholder*="ubicación"], '
            'input[placeholder*="dónde"], '
            'input[data-qa="address-input"], '
            'input[type="text"]:visible'
        ).first
        if await addr_input.count() > 0:
            await addr_input.click()
            await self.random_delay(0.3, 0.5)
            await addr_input.fill("")
            await addr_input.type(address, delay=40)
            await self.random_delay(2, 3)
            suggestion = self.page.locator(
                '[role="option"], [class*="suggestion"], [class*="autocomplete"] li, ul li >> visible=true'
            ).first
            if await suggestion.count() > 0:
                await suggestion.click()
                await self.random_delay(1, 2)
            for confirm_text in ("Confirmar", "Guardar", "Aceptar", "Continuar"):
                confirm = self.page.locator(f'button:has-text("{confirm_text}")').first
                if await confirm.count() > 0:
                    await confirm.click()
                    await self.random_delay(1, 2)
                    break
            return

        # Geolocation API alone may be enough for search results
        print(f"[{self.PLATFORM}] Could not set location via UI, proceeding with geolocation API")

    async def search_restaurant(self, query: str) -> bool:
        from urllib.parse import quote
        encoded_query = quote(query)
        search_url = f"{self.BASE_URL}/search?store_type=all&query={encoded_query}"
        await self.page.goto(search_url, wait_until="domcontentloaded")
        await self.random_delay(3, 5)
        await self._dismiss_popups()

        for selector in (
            'a[href*="/restaurantes/"]',
            'a[href*="/tiendas/"]',
            'a[href*="/stores/"]',
            '[data-qa*="store"] a',
            '[class*="store-card"] a',
            '[class*="restaurant"] a',
        ):
            store_link = self.page.locator(selector).first
            if await store_link.count() > 0:
                await store_link.click()
                await self.random_delay(2, 3)
                return True

        all_links = self.page.locator('a[href*="/"]')
        count = await all_links.count()
        for i in range(min(count, 30)):
            href = await all_links.nth(i).get_attribute("href") or ""
            if any(kw in href for kw in ("/restaurantes/", "/tiendas/", "/stores/")):
                await all_links.nth(i).click()
                await self.random_delay(2, 3)
                return True

        await self.screenshot(f"search_no_results_{query}")
        return False

    async def get_store_name(self) -> str | None:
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

        # JSON-LD is the most reliable data source on Rappi
        jsonld = await self._extract_jsonld()
        if jsonld:
            metrics = self._parse_jsonld(jsonld, metrics)
            if metrics.item_price is not None:
                return metrics

        store_name = await self.safe_text('h1')
        if store_name:
            metrics.restaurant_name = store_name.split("\n")[0].strip()

        item_names = await self.safe_texts('h3')
        # Filter out section headers which tend to be very short or long
        item_names = [n for n in item_names if 3 < len(n) < 60]
        if item_names:
            metrics.item_name = item_names[0]

        price_els = self.page.locator('text=/^\\$\\s*\\d/')
        price_count = await price_els.count()
        for i in range(min(price_count, 20)):
            txt = (await price_els.nth(i).inner_text()).strip()
            parsed = self._parse_price(txt)
            if parsed and parsed > 1:
                metrics.item_price = parsed
                break

        fee_text = await self.safe_text('text=/[Ee]nv[ií]o/', timeout=3_000)
        if fee_text:
            metrics.delivery_fee = self._parse_delivery_fee(fee_text)

        svc_text = await self.safe_text('text=/[Cc]omisi[oó]n|[Ss]ervicio|[Cc]argo/', timeout=3_000)
        if svc_text:
            match = re.search(r"\$\s*([\d,.]+)", svc_text)
            if match:
                metrics.service_fee = float(match.group(1).replace(",", ""))

        eta_text = await self.safe_text('text=/\\d+\\s*min/')
        if eta_text:
            match = re.search(r"(\d+)", eta_text)
            if match:
                metrics.eta_minutes = int(match.group(1))

        promos = await self.safe_texts('text=/descuento|[Gg]ratis|2x1|[Pp]romo/i')
        metrics.promotions = [p for p in promos if len(p) < 120][:5]

        return metrics

    async def _extract_jsonld(self) -> dict | None:
        try:
            scripts = self.page.locator('script[type="application/ld+json"]')
            count = await scripts.count()
            for i in range(count):
                text = await scripts.nth(i).inner_text()
                data = json.loads(text)
                if isinstance(data, dict) and data.get("@type") == "Restaurant":
                    return data
                if isinstance(data, list):
                    for item in data:
                        if isinstance(item, dict) and item.get("@type") == "Restaurant":
                            return item
        except Exception:
            pass
        return None

    def _parse_jsonld(self, data: dict, metrics: RestaurantMetrics) -> RestaurantMetrics:
        try:
            return self._parse_jsonld_inner(data, metrics)
        except Exception:
            return metrics

    def _parse_jsonld_inner(self, data: dict, metrics: RestaurantMetrics) -> RestaurantMetrics:
        metrics.restaurant_name = data.get("name", metrics.restaurant_name)

        for key in ("potentialAction", "offers"):
            val = data.get(key)
            if not val:
                continue
            items = val if isinstance(val, list) else [val]
            for item in items:
                if not isinstance(item, dict):
                    continue
                spec = item.get("priceSpecification", {})
                if isinstance(spec, list):
                    for s in spec:
                        if isinstance(s, dict) and "DeliveryCharge" in s.get("@type", ""):
                            metrics.delivery_fee = float(s.get("price", 0))
                elif isinstance(spec, dict) and "price" in spec:
                    metrics.delivery_fee = float(spec["price"])

        menu = data.get("hasMenu", {})
        if isinstance(menu, list):
            menu = menu[0] if menu else {}
        if not isinstance(menu, dict):
            menu = {}
        sections = menu.get("hasMenuSection", [])
        if isinstance(sections, list) and sections:
            sec = sections[0]
            if not isinstance(sec, dict):
                return metrics
            items = sec.get("hasMenuItem", [])
            if isinstance(items, list) and items:
                first = items[0]
                if not isinstance(first, dict):
                    return metrics
                metrics.item_name = first.get("name")
                offers = first.get("offers", {})
                if isinstance(offers, dict) and "price" in offers:
                    metrics.item_price = float(offers["price"])

        return metrics

    async def extract_menu_items(self) -> list[tuple[str, float]]:
        """Extract all menu items from Rappi using JSON-LD structured data."""
        items: list[tuple[str, float]] = []
        jsonld = await self._extract_jsonld()
        if not jsonld:
            return await super().extract_menu_items()

        menu = jsonld.get("hasMenu", {})
        if isinstance(menu, list):
            menu = menu[0] if menu else {}
        if not isinstance(menu, dict):
            return items

        for section in (menu.get("hasMenuSection", []) or []):
            if not isinstance(section, dict):
                continue
            for item in (section.get("hasMenuItem", []) or []):
                if not isinstance(item, dict):
                    continue
                name = item.get("name")
                offers = item.get("offers", {})
                if isinstance(offers, dict) and "price" in offers and name:
                    try:
                        price = float(offers["price"])
                        if price > 1:
                            items.append((name, price))
                    except (ValueError, TypeError):
                        pass
        return items

    @staticmethod
    def _parse_price(text: str) -> float | None:
        match = re.search(r"\$\s*([\d,.]+)", text)
        if match:
            return float(match.group(1).replace(",", ""))
        return None

    @staticmethod
    def _parse_delivery_fee(text: str) -> float:
        if "gratis" in text.lower() or "free" in text.lower():
            return 0.0
        match = re.search(r"\$\s*([\d,.]+)", text)
        if match:
            return float(match.group(1).replace(",", ""))
        return 0.0
