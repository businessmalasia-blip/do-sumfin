import asyncio
import logging
import random
import signal
import time
from urllib.parse import urlparse

from curl_cffi import requests as curl_requests

from config import (
    PROXIES_FILE,
    PROXY_POOL_SIZE,
    REQUEST_DELAY_MIN,
    REQUEST_DELAY_MAX,
    RATE_LIMIT_COOLDOWN,
    HOURLY_REQUEST_LIMIT,
    BAN_THRESHOLD,
    HEALTHCHECK_INTERVAL,
    HEALTHCHECK_PROXY_COUNT,
    MIN_ACTIVE_PROXY_RATIO,
    TARGET_DOMAIN,
    CONNECT_TIMEOUT,
)

logger = logging.getLogger("proxy_pool")


class Proxy:
    def __init__(self, host: str, port: int, username: str, password: str):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.proxy_url = f"socks5://{username}:{password}@{host}:{port}"
        self.asn = None

        self.request_count = 0
        self.hour_start = time.time()
        self.rate_limited_at = None
        self.rate_limit_count = 0
        self.banned = False
        self.warmed_up = False
        self.last_used = 0
        self.fail_count = 0

    def reset_hourly_counter(self):
        now = time.time()
        if now - self.hour_start >= 3600:
            self.request_count = 0
            self.hour_start = now

    def can_use(self) -> bool:
        if self.banned:
            return False
        if self.rate_limited_at:
            if time.time() - self.rate_limited_at < RATE_LIMIT_COOLDOWN:
                return False
            self.rate_limited_at = None
        self.reset_hourly_counter()
        if self.request_count >= HOURLY_REQUEST_LIMIT:
            return False
        if self.last_used and time.time() - self.last_used < REQUEST_DELAY_MIN:
            return False
        return True

    def mark_used(self):
        self.last_used = time.time()
        self.request_count += 1

    def mark_rate_limited(self):
        self.rate_limit_count += 1
        if self.rate_limit_count >= BAN_THRESHOLD:
            self.banned = True
            logger.warning(f"Proxy {self.host}:{self.port} BANNED")
        else:
            self.rate_limited_at = time.time()
            logger.info(f"Proxy {self.host}:{self.port} rate-limited (strike {self.rate_limit_count}/{BAN_THRESHOLD})")

    def mark_banned(self):
        self.banned = True

    def mark_fail(self):
        self.fail_count += 1


class ProxyPool:
    def __init__(self):
        self.proxies: list[Proxy] = []
        self.index = 0
        self._lock = asyncio.Lock()
        self._healthcheck_task = None

    def load_proxies(self):
        new_proxies = []
        try:
            with open(PROXIES_FILE, "r") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    parts = line.split(":")
                    if len(parts) == 4:
                        host, port, user, pwd = parts
                        proxy = Proxy(host, int(port), user, pwd)
                        new_proxies.append(proxy)
        except FileNotFoundError:
            logger.error(f"Proxies file not found: {PROXIES_FILE}")
            return

        asn_counts = {}
        for p in new_proxies[:PROXY_POOL_SIZE]:
            subnet = ".".join(p.host.split(".")[:3])
            asn_counts[subnet] = asn_counts.get(subnet, 0) + 1

        dominant_asn = max(asn_counts, key=asn_counts.get) if asn_counts else None
        if dominant_asn and asn_counts[dominant_asn] > PROXY_POOL_SIZE * 0.6:
            logger.warning(f"ASN WARNING: {asn_counts[dominant_asn]} proxies from {dominant_asn}")

        self.proxies = new_proxies[:PROXY_POOL_SIZE]
        logger.info(f"Loaded {len(self.proxies)} proxies")

    async def get_available(self) -> Proxy | None:
        selected_proxy = None
        async with self._lock:
            if not self.proxies:
                self.load_proxies()
            if not self.proxies:
                return None

            start_idx = self.index
            for _ in range(len(self.proxies)):
                proxy = self.proxies[self.index]
                self.index = (self.index + 1) % len(self.proxies)
                if proxy.can_use():
                    proxy.mark_used()
                    selected_proxy = proxy
                    break

        # CRITICAL FIX: Sleep OUTSIDE lock
        if selected_proxy:
            delay = random.uniform(REQUEST_DELAY_MIN, REQUEST_DELAY_MAX)
            await asyncio.sleep(delay)
            return selected_proxy

        # All in cooldown
        async with self._lock:
            min_wait = float("inf")
            for p in self.proxies:
                if p.rate_limited_at and not p.banned:
                    wait = RATE_LIMIT_COOLDOWN - (time.time() - p.rate_limited_at)
                    if wait < min_wait:
                        min_wait = wait
        if min_wait > 0 and min_wait < 30:
            logger.info(f"All proxies busy, waiting {min_wait:.1f}s")
            await asyncio.sleep(min_wait + 1)
            return await self.get_available()

        return None

    def mark_rate_limited(self, proxy: Proxy):
        proxy.mark_rate_limited()

    def mark_banned(self, proxy: Proxy):
        proxy.mark_banned()

    def mark_fail(self, proxy: Proxy):
        proxy.mark_fail()

    def get_stats(self) -> dict:
        total = len(self.proxies)
        active = sum(1 for p in self.proxies if p.can_use())
        banned = sum(1 for p in self.proxies if p.banned)
        in_cooldown = sum(1 for p in self.proxies if p.rate_limited_at and not p.banned)
        return {"total": total, "active": active, "banned": banned, "cooldown": in_cooldown}

    async def healthcheck(self):
        while True:
            await asyncio.sleep(HEALTHCHECK_INTERVAL)
            if not self.proxies:
                continue
            sample = random.sample(self.proxies, min(HEALTHCHECK_PROXY_COUNT, len(self.proxies)))
            for proxy in sample:
                if proxy.banned:
                    continue
                try:
                    resp = await asyncio.to_thread(
                        curl_requests.get,
                        f"https://www.{TARGET_DOMAIN}/",
                        proxy=proxy.proxy_url,
                        timeout=CONNECT_TIMEOUT,
                    )
                    if resp.status_code in (200, 301, 302, 403):
                        logger.debug(f"Healthcheck OK {proxy.host}:{proxy.port} → {resp.status_code}")
                    elif resp.status_code in (429, 1015):
                        proxy.mark_rate_limited()
                    else:
                        proxy.mark_fail()
                except Exception as e:
                    logger.warning(f"Healthcheck FAIL {proxy.host}:{proxy.port}: {e}")
                    proxy.mark_fail()

            stats = self.get_stats()
            active_ratio = stats["active"] / max(stats["total"], 1)
            if active_ratio < MIN_ACTIVE_PROXY_RATIO:
                logger.critical(f"LOW PROXY AVAILABILITY: {active_ratio:.0%}")

    async def start_healthcheck(self):
        self._healthcheck_task = asyncio.create_task(self.healthcheck())

    async def stop(self):
        if self._healthcheck_task:
            self._healthcheck_task.cancel()

    def handle_sighup(self):
        logger.info("SIGHUP received, reloading proxies...")
        self.load_proxies()


pool = ProxyPool()