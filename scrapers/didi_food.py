"""DiDi Food scraper – extracts pricing, delivery, and promo data from didi-food.com."""

from __future__ import annotations

import json
import re

from config import settings
from scrapers.base import BaseScraper
from models.metrics import RestaurantMetrics


class DidiScraper(BaseScraper):
    PLATFORM = "didi_food"
    BASE_URL = "https://www.didi-food.com/es-MX"

    def __init__(self, headless: bool = settings.HEADLESS) -> None:
        super().__init__(headless=headless)
        self._logged_in = False

    async def _dismiss_popups(self) -> None:
        for text in ("Aceptar", "Cerrar", "OK", "Entendido", "Permitir", "Ahora no"):
            try:
                btn = self.page.locator(f'button:has-text("{text}")').first
                if await btn.count() > 0:
                    await btn.click(timeout=3_000)
                    await self.random_delay(0.3, 0.5)
            except Exception:
                pass

    async def _login(self) -> None:
        """Log in to DiDi Food using phone + password from settings."""
        if self._logged_in:
            return
        phone = settings.DIDI_PHONE
        password = settings.DIDI_PASSWORD
        if not phone or not password:
            print(f"[{self.PLATFORM}] No credentials in .env (DIDI_PHONE, DIDI_PASSWORD), skipping login")
            return

        await self.page.goto(self.BASE_URL, wait_until="domcontentloaded")
        await self.random_delay(2, 3)
        await self._dismiss_popups()

        if "/feed" in self.page.url:
            self._logged_in = True
            return

        for login_text in ("Iniciar", "Ingresar", "Log in", "Entrar"):
            login_btn = self.page.get_by_text(re.compile(login_text, re.IGNORECASE)).first
            if await login_btn.count() > 0:
                await login_btn.click()
                await self.random_delay(1, 2)
                break

        pwd_tab = self.page.get_by_text(re.compile(r"contrase[nñ]a", re.IGNORECASE)).first
        if await pwd_tab.count() > 0:
            await pwd_tab.click()
            await self.random_delay(0.5, 1)

        phone_input = self.page.locator(
            'input[placeholder*="tel"], '
            'input[placeholder*="Tel"], '
            'input[placeholder*="mero"], '
            'input[type="tel"]'
        ).first
        if await phone_input.count() > 0:
            await phone_input.click()
            await phone_input.fill(phone)
            await self.random_delay(0.5, 1)

        pwd_input = self.page.locator(
            'input[type="password"], '
            'input[placeholder*="contrase"], '
            'input[placeholder*="Contrase"]'
        ).first
        if await pwd_input.count() > 0:
            await pwd_input.click()
            await pwd_input.fill(password)
            await self.random_delay(0.5, 1)

        checkbox = self.page.locator('input[type="checkbox"]').first
        if await checkbox.count() > 0:
            try:
                await checkbox.check()
                await self.random_delay(0.3, 0.5)
            except Exception:
                pass

        for submit_text in ("Iniciar", "Ingresar", "Entrar", "Log in"):
            submit_btn = self.page.locator(f'button:has-text("{submit_text}")').first
            if await submit_btn.count() > 0:
                await submit_btn.click()
                await self.random_delay(3, 5)
                break

        await self.random_delay(2, 3)
        await self._dismiss_popups()
        self._logged_in = True
        print(f"[{self.PLATFORM}] Login completed")

    async def set_location(self, address: str, lat: float, lng: float) -> None:
        await self.update_geolocation(lat, lng)

        await self._login()

        location_data = json.dumps({
            "latitude": lat,
            "longitude": lng,
            "address": address,
            "name": address[:50],
        })

        if "didi-food.com" not in self.page.url:
            await self.page.goto(self.BASE_URL, wait_until="domcontentloaded")
            await self.random_delay(2, 3)
            await self._dismiss_popups()

        await self.page.evaluate(
            f"localStorage.setItem('pl', '{location_data}')"
        )

        await self.page.goto(
            f"{self.BASE_URL}/food/feed/", wait_until="domcontentloaded"
        )
        await self.random_delay(2, 4)
        await self._dismiss_popups()

        if "/feed" not in self.page.url:
            await self._set_location_via_ui(address)

    async def _set_location_via_ui(self, address: str) -> None:
        """Fallback: type address into the UI input."""
        addr_input = self.page.locator(
            'input[placeholder*="dirección"], '
            'input[placeholder*="ubicación"], '
            'input[placeholder*="dónde"], '
            'input[placeholder*="Escrib"], '
            'input[placeholder*="Ingres"], '
            'input[type="text"]:visible, '
            'input[type="search"]:visible'
        ).first

        if await addr_input.count() == 0:
            for btn_text in ("dirección", "ubicación", "Detectar"):
                btn = self.page.get_by_text(re.compile(btn_text, re.IGNORECASE)).first
                if await btn.count() > 0:
                    await btn.click()
                    await self.random_delay(1, 2)
                    break
            addr_input = self.page.locator(
                'input[type="text"]:visible, input[type="search"]:visible'
            ).first

        if await addr_input.count() == 0:
            print(f"[{self.PLATFORM}] Could not find address input, proceeding with localStorage location")
            return

        await addr_input.click(force=True)
        await self.random_delay(0.3, 0.5)
        await addr_input.fill("")
        await addr_input.type(address, delay=40)
        await self.random_delay(2, 4)

        suggestion = self.page.locator(
            '[role="option"], [class*="suggestion"], '
            '[class*="autocomplete"] li, [class*="prediction"], '
            'ul li >> visible=true'
        ).first
        if await suggestion.count() > 0:
            await suggestion.click()
            await self.random_delay(2, 3)
        else:
            await addr_input.press("Enter")
            await self.random_delay(2, 3)

        for confirm_text in ("Confirmar", "Guardar", "Continuar", "Buscar"):
            confirm = self.page.locator(f'button:has-text("{confirm_text}")').first
            if await confirm.count() > 0:
                await confirm.click()
                await self.random_delay(1, 2)
                break

    async def search_restaurant(self, query: str) -> bool:
        search_input = self.page.get_by_placeholder(
            re.compile(r"buscar|búsqueda|search", re.IGNORECASE)
        ).first

        if await search_input.count() == 0:
            search_input = self.page.locator(
                'input[type="text"]:visible, input[type="search"]:visible'
            ).first

        if await search_input.count() == 0:
            for icon_sel in (
                '[class*="search-icon"]',
                '[class*="search"] svg',
                'a[href*="search"]',
                'button[aria-label*="search"]',
                'button[aria-label*="Buscar"]',
            ):
                icon = self.page.locator(icon_sel).first
                if await icon.count() > 0:
                    await icon.click(force=True)
                    await self.random_delay(1, 2)
                    break
            search_input = self.page.locator(
                'input[type="text"]:visible, input[type="search"]:visible'
            ).first

        if await search_input.count() == 0:
            await self.screenshot(f"no_search_input_{query}")
            return False

        await search_input.click(force=True)
        await self.random_delay(0.3, 0.5)
        await search_input.fill("")
        await search_input.type(query, delay=50)
        await self.random_delay(2, 4)

        await search_input.press("Enter")
        await self.random_delay(3, 5)

        for selector in (
            'a[href*="/food/store/"]',
            'a[href*="/store/"]',
            'a[href*="/restaurante/"]',
            '[class*="store-card"] a',
            '[class*="shop-card"] a',
            '[class*="restaurant"] a',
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
        if not name:
            name = await self.safe_text('[class*="shop-name"], [class*="store-name"]')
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
        if not store_name:
            store_name = await self.safe_text(
                '[class*="shop-name"], [class*="store-name"]'
            )
        if store_name:
            metrics.restaurant_name = store_name.split("\n")[0].strip()

        status = await self.safe_text('[class*="shop-status"], [class*="store-status"]', timeout=2_000)
        if status and ("cerrado" in status.lower() or "fuera" in status.lower()):
            metrics.available = False

        item_el = self.page.locator(
            '[class*="item-name"], [class*="product-name"], '
            '[class*="food-name"], [class*="goods-name"]'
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

        fee_text = await self.safe_text('text=/[Ee]nv[ií]o/i', timeout=3_000)
        if fee_text:
            metrics.delivery_fee = self._parse_delivery_fee(fee_text)

        svc_text = await self.safe_text(
            'text=/[Cc]omisi[oó]n|[Ss]ervicio|[Cc]argo/', timeout=3_000
        )
        if svc_text:
            match = re.search(r"\$\s*([\d,.]+)", svc_text)
            if match:
                metrics.service_fee = float(match.group(1).replace(",", ""))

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
