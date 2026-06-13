import os

# Домены
MY_DOMAIN = os.environ.get("MY_DOMAIN", "your-domain.com")
TARGET_DOMAIN = "viagogo.com"

# Пути
PROXIES_FILE = os.path.join(os.path.dirname(__file__), "proxies.txt")
COOKIES_DIR = os.path.join(os.path.dirname(__file__), "cookies")
STRIPE_PAGE_FILE = os.path.join(os.path.dirname(__file__), "stripe_page.html")

# Checkout paths
CHECKOUT_PATHS = [
    "/secure/buy/checkout",
    "/checkout",
    "/buy/checkout",
]

# Лимиты прокси
PROXY_POOL_SIZE = 20
REQUEST_DELAY_MIN = 3
REQUEST_DELAY_MAX = 5
RATE_LIMIT_COOLDOWN = 30 * 60
HOURLY_REQUEST_LIMIT = 30
BAN_THRESHOLD = 2

# Лимиты сессий
SESSION_IDLE_TIMEOUT = 60 * 60
SESSION_MAX_LIFETIME = 8 * 60 * 60

# Сервер
SERVER_PORT = 8080
MAX_RESPONSE_SIZE = 10 * 1024 * 1024

# Health-check
HEALTHCHECK_INTERVAL = 5 * 60
HEALTHCHECK_PROXY_COUNT = 3
MIN_ACTIVE_PROXY_RATIO = 0.25

# Таймауты
CONNECT_TIMEOUT = 30
READ_TIMEOUT = 60

# Профили браузера
BROWSER_PROFILES = [
    {
        "impersonate": "chrome124",
        "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "accept_language": "en-US,en;q=0.9",
        "sec_ch_ua": '"Chromium";v="124", "Google Chrome";v="124", "Not-A.Brand";v="99"',
        "sec_ch_ua_platform": '"Windows"',
        "sec_ch_ua_mobile": "?0",
    },
    {
        "impersonate": "chrome123",
        "user_agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
        "accept_language": "en-GB,en;q=0.8",
        "sec_ch_ua": '"Google Chrome";v="123", "Chromium";v="123", "Not-A.Brand";v="24"',
        "sec_ch_ua_platform": '"macOS"',
        "sec_ch_ua_mobile": "?0",
    },
    {
        "impersonate": "safari17_0",
        "user_agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
        "accept_language": "en-US,en;q=0.9",
        "sec_ch_ua": "",
        "sec_ch_ua_platform": "",
        "sec_ch_ua_mobile": "",
    },
    {
        "impersonate": "chrome124",
        "user_agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "accept_language": "de-DE,de;q=0.9,en;q=0.8",
        "sec_ch_ua": '"Chromium";v="124", "Google Chrome";v="124", "Not-A.Brand";v="99"',
        "sec_ch_ua_platform": '"Linux"',
        "sec_ch_ua_mobile": "?0",
    },
    {
        "impersonate": "chrome123",
        "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36 Edg/123.0.0.0",
        "accept_language": "fr-FR,fr;q=0.9,en;q=0.7",
        "sec_ch_ua": '"Microsoft Edge";v="123", "Chromium";v="123", "Not-A.Brand";v="24"',
        "sec_ch_ua_platform": '"Windows"',
        "sec_ch_ua_mobile": "?0",
    },
]