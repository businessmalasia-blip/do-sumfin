import asyncio
import logging
from typing import Optional

from curl_cffi import requests as curl_requests
from curl_cffi.requests import Response

from config import CONNECT_TIMEOUT, READ_TIMEOUT

logger = logging.getLogger("http_client")


class RateLimitError(Exception):
    pass


class UpstreamConnectionError(Exception):
    pass


class ViagogoClient:
    def __init__(self):
        pass

    async def _do_request(
        self,
        method: str,
        url: str,
        proxy_url: Optional[str] = None,
        cookies: Optional[dict] = None,
        headers: Optional[dict] = None,
        profile: Optional[dict] = None,
        data: Optional[bytes] = None,
    ) -> Response:
        loop = asyncio.get_event_loop()
        try:
            resp = await loop.run_in_executor(
                None,
                lambda: curl_requests.request(
                    method=method,
                    url=url,
                    proxy=proxy_url,
                    cookies=cookies or {},
                    headers=headers or {},
                    impersonate=profile.get("impersonate", "chrome124") if profile else "chrome124",
                    timeout=READ_TIMEOUT,
                    data=data,
                ),
            )
            return resp
        except Exception as e:
            raise UpstreamConnectionError(f"Request failed: {e}")

    async def get(
        self,
        url: str,
        proxy_url: Optional[str] = None,
        cookies: Optional[dict] = None,
        headers: Optional[dict] = None,
        profile: Optional[dict] = None,
    ) -> Response:
        resp = await self._do_request("GET", url, proxy_url, cookies, headers, profile)
        if resp.status_code in (429, 1015):
            raise RateLimitError(f"Rate limited: {resp.status_code}")
        return resp

    async def post(
        self,
        url: str,
        proxy_url: Optional[str] = None,
        cookies: Optional[dict] = None,
        headers: Optional[dict] = None,
        profile: Optional[dict] = None,
        data: Optional[bytes] = None,
    ) -> Response:
        resp = await self._do_request("POST", url, proxy_url, cookies, headers, profile, data)
        if resp.status_code in (429, 1015):
            raise RateLimitError(f"Rate limited: {resp.status_code}")
        return resp

    async def request(
        self,
        method: str,
        url: str,
        proxy_url: Optional[str] = None,
        cookies: Optional[dict] = None,
        headers: Optional[dict] = None,
        profile: Optional[dict] = None,
        data: Optional[bytes] = None,
    ) -> Response:
        resp = await self._do_request(method, url, proxy_url, cookies, headers, profile, data)
        if resp.status_code in (429, 1015):
            raise RateLimitError(f"Rate limited: {resp.status_code}")
        return resp


# Singleton
http_client = ViagogoClient()