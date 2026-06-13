import asyncio
import logging
import random
import time

from curl_cffi import requests as curl_requests

from config import CONNECT_TIMEOUT, TARGET_DOMAIN

logger = logging.getLogger("proxy_warmup")


WARMUP_SITES = [
    "https://www.wikipedia.org/",
    "https://www.google.com/search?q=viagogo+tickets",
    f"https://www.{TARGET_DOMAIN}/",
    f"https://www.{TARGET_DOMAIN}/sports-tickets",
    f"https://www.{TARGET_DOMAIN}/concert-tickets",
]


async def warmup_proxy(proxy):
    logger.info(f"Warming up {proxy.host}:{proxy.port}")
    try:
        for i, url in enumerate(WARMUP_SITES):
            if i > 0:
                await asyncio.sleep(random.uniform(10, 30))
            resp = await asyncio.to_thread(
                curl_requests.get,
                url,
                proxy=proxy.proxy_url,
                impersonate="chrome124",
                timeout=CONNECT_TIMEOUT,
            )
            logger.debug(f"Warmup step {i+1}/{len(WARMUP_SITES)} {proxy.host}:{proxy.port} → {resp.status_code}")
            # Save cookies if any
            if resp.cookies:
                proxy.warmed_up = True
        logger.info(f"Warmup complete: {proxy.host}:{proxy.port}")
    except Exception as e:
        logger.warning(f"Warmup failed {proxy.host}:{proxy.port}: {e}")


async def warmup_all(proxies: list):
    tasks = [warmup_proxy(p) for p in proxies if not p.warmed_up]
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)