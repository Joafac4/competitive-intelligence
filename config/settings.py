"""Global configuration for the scraping system."""

import os

# DiDi Food credentials
DIDI_PHONE = os.environ.get("DIDI_PHONE", "")
DIDI_PASSWORD = os.environ.get("DIDI_PASSWORD", "")

# Delay range (seconds) between actions to avoid detection
MIN_DELAY = 1.5
MAX_DELAY = 3.5

# Page-level timeouts (milliseconds)
NAVIGATION_TIMEOUT = 45_000
SELECTOR_TIMEOUT = 20_000

# Browser settings
HEADLESS = True
VIEWPORT = {"width": 1280, "height": 800}

OUTPUT_DIR = "output"
OUTPUT_FILE = "competitor_data.csv"
