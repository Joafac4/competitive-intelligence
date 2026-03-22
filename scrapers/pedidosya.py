"""PedidosYa scraper – extracts pricing, delivery, and promo data from pedidosya.com.mx."""

from __future__ import annotations

import re

from scrapers.base import BaseScraper
from models.metrics import RestaurantMetrics


class PedidosYaScraper(BaseScraper):
    PLATFORM = "pedidosya"
    BASE_URL = "https://www.pedidosya.com.mx"

    async def _dismiss_popups(self) -> None:
        for text in ("Aceptar", "Cerrar", "Entendido", "OK", "No gracias"):
            try:
                btn = self.page.locator(f'button:has-text("{text}")').first
                if await btn.count() > 0:
                    await btn.click(timeout=3_000)
                    await self.random_delay(0.3, 0.5)
            except Exception:
                pass

    async def set_location(self, address: str, lat: float, lng: float) -> None:
        await self.update_geolocation(lat, lng)

        # PedidosYa accepts lat/lng directly in the URL
        restaurants_url = f"{self.BASE_URL}/restaurantes?lat={lat}&lng={lng}"
        await self.page.goto(restaurants_url, wait_until="domcontentloaded")
        await self.random_delay(2, 4)
        await self._dismiss_popups()

        if "/restaurantes" not in self.page.url:
            await self.page.goto(self.BASE_URL, wait_until="domcontentloaded")
            await self.random_delay(2, 4)
            await self._dismiss_popups()

            addr_input = self.page.locator(
                'input[placeholder*="dirección"], '
                'input[placeholder*="ubicación"], '
                'input[placeholder*="dónde"], '
                'input[placeholder*="Escrib"], '
                'input[placeholder*="Ingres"], '
                'input[type="text"]:visible, '
                'input[type="search"]:visible'
            ).first

            if await addr_input.count() > 0:
                await addr_input.click()
                await self.random_delay(0.5, 1)
                await addr_input.fill("")
                await addr_input.type(address, delay=40)
                await self.random_delay(2, 4)

                suggestion = self.page.locator(
                    '[role="option"], [class*="suggestion"], '
                    '[class*="autocomplete"] li, ul li >> visible=true'
                ).first
                if await suggestion.count() > 0:
                    await suggestion.click()
                    await self.random_delay(2, 3)
                else:
                    await addr_input.press("Enter")
                    await self.random_delay(2, 3)

                for confirm_text in ("Confirmar", "Continuar", "Buscar", "Ver restaurantes"):
                    confirm = self.page.locator(f'button:has-text("{confirm_text}")').first
                    if await confirm.count() > 0:
                        await confirm.click()
                        await self.random_delay(1, 2)
                        break

    async def search_restaurant(self, query: str) -> bool:
        search_input = None
        for sel in (
            'input[placeholder*="Buscar"]',
            'input[placeholder*="buscar"]',
            'input[placeholder*="restaurante"]',
            'input[placeholder*="¿Qué"]',
            'input[data-test*="search"]',
            '#searchInput',
            'input[type="search"]:visible',
        ):
            el = self.page.locator(sel).first
            if await el.count() > 0:
                search_input = el
                break

        if search_input is None:
            for icon_sel in (
                '[data-test*="search"]',
                'a[href*="search"]',
                'button[aria-label*="Buscar"]',
                '[class*="search-icon"]',
                '[class*="search"] button',
            ):
                icon = self.page.locator(icon_sel).first
                if await icon.count() > 0:
                    await icon.click()
                    await self.random_delay(1, 2)
                    break

            search_input = self.page.locator(
                'input[placeholder*="Buscar"], '
                'input[placeholder*="buscar"], '
                'input[type="search"]:visible, '
                'input[type="text"]:visible'
            ).first

        if await search_input.count() == 0:
            await self.screenshot(f"no_search_input_{query}")
            return False

        await search_input.click()
        await self.random_delay(0.3, 0.5)
        await search_input.fill("")
        await search_input.type(query, delay=50)
        await self.random_delay(2, 4)

        await search_input.press("Enter")
        await self.random_delay(3, 5)

        for selector in (
            'a[href*="/restaurante/"]',
            'a[href*="/restaurant/"]',
            'a[href*="/tienda/"]',
            'a[href*="/store/"]',
            '[data-test*="restaurant"] a',
            '[data-test*="store"] a',
            '[class*="restaurant-card"] a',
            '[class*="store-card"] a',
            '[class*="shop-card"] a',
        ):
            store_link = self.page.locator(selector).first
            if await store_link.count() > 0:
                await store_link.click()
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

        store_name = await self.safe_text('h1')
        if store_name:
            metrics.restaurant_name = store_name.split("\n")[0].strip()

        item_el = self.page.locator(
            '[class*="item-name"], [class*="product-name"], '
            '[class*="menu-item"] h3, [class*="menu-item"] h4, '
            '[data-test*="product-name"]'
        ).first
        if await item_el.count() == 0:
            item_names = await self.safe_texts('h3')
            item_names = [n for n in item_names if 3 < len(n) < 60]
            if item_names:
                metrics.item_name = item_names[0]
        else:
            metrics.item_name = (await item_el.inner_text()).strip()

        price_els = self.page.locator('text=/^\\$\\s*\\d/')
        price_count = await price_els.count()
        for i in range(min(price_count, 20)):
            txt = (await price_els.nth(i).inner_text()).strip()
            parsed = self._parse_price(txt)
            if parsed and parsed > 1:
                metrics.item_price = parsed
                break

        fee_text = await self.safe_text('text=/[Ee]nvío|[Dd]elivery/')
        if fee_text:
            metrics.delivery_fee = self._parse_delivery_fee(fee_text)

        eta_els = self.page.locator('text=/\\d+\\s*min/')
        if await eta_els.count() > 0:
            eta_text = (await eta_els.first.inner_text()).strip()
            match = re.search(r"(\d+)", eta_text)
            if match:
                metrics.eta_minutes = int(match.group(1))

        promo_els = self.page.locator('text=/descuento|[Gg]ratis|2x1|[Pp]romo/i')
        count = await promo_els.count()
        for i in range(min(count, 5)):
            try:
                txt = (await promo_els.nth(i).inner_text()).strip()
                if len(txt) < 120:
                    metrics.promotions.append(txt)
            except Exception:
                pass

        return metrics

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
