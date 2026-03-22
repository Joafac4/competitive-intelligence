from scrapers.uber_eats import UberEatsScraper
from scrapers.rappi import RappiScraper
from scrapers.didi_food import DidiScraper
from scrapers.pedidosya import PedidosYaScraper

SCRAPER_REGISTRY = {
    "uber": UberEatsScraper,
    "rappi": RappiScraper,
    "didi": DidiScraper,
    "pedidosya": PedidosYaScraper,
}
