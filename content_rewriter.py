import logging
import re
import json
from urllib.parse import urlparse, urljoin

from bs4 import BeautifulSoup

from config import MY_DOMAIN, TARGET_DOMAIN

logger = logging.getLogger("content_rewriter")

TARGET_PATTERN = re.compile(rf"https?://[^/]*{re.escape(TARGET_DOMAIN)}", re.IGNORECASE)
TARGET_PLAIN_PATTERN = re.compile(re.escape(TARGET_DOMAIN), re.IGNORECASE)
TARGET_COOKIE_DOMAIN = f".{TARGET_DOMAIN}"
MY_COOKIE_DOMAIN = f".{MY_DOMAIN}"


class ContentRewriter:
    def rewrite(self, body: bytes, content_type: str, base_url: str = "") -> bytes:
        if not body:
            return body

        text = body.decode("utf-8", errors="replace")

        if "text/html" in content_type:
            return self.rewrite_html(text, base_url).encode("utf-8")
        elif "text/css" in content_type:
            return self.rewrite_css(text).encode("utf-8")
        elif "application/javascript" in content_type or "text/javascript" in content_type:
            return self.rewrite_js(text).encode("utf-8")
        elif "application/json" in content_type:
            return self.rewrite_json(text).encode("utf-8")
        else:
            return TARGET_PATTERN.sub(f"https://{MY_DOMAIN}", text).encode("utf-8")

    def rewrite_html(self, html: str, base_url: str) -> str:
        soup = BeautifulSoup(html, "html.parser")

        # === CRITICAL FIX: Remove integrity and nonce ===
        for tag in soup.find_all(["script", "link"]):
            for attr in ["integrity", "nonce", "crossorigin"]:
                if tag.has_attr(attr):
                    del tag[attr]

        # URL attributes
        url_attrs = [
            "href", "src", "action", "data-url", "data-src", "data-href",
            "data-original", "data-original-url", "srcset", "content", "poster",
            "data-config", "data-options", "data-params", "data-asset-url",
        ]

        for tag in soup.find_all():
            for attr in url_attrs:
                if tag.has_attr(attr):
                    val = tag[attr]
                    if val and TARGET_DOMAIN in val:
                        new_val = self._rewrite_url(val)
                        tag[attr] = new_val

            # srcset: "url1 1x, url2 2x"
            if tag.has_attr("srcset"):
                vals = []
                for part in tag["srcset"].split(","):
                    part = part.strip()
                    if TARGET_DOMAIN in part:
                        url_part = part.split()[0] if " " in part else part
                        size_part = part[len(url_part):]
                        new_url = self._rewrite_url(url_part)
                        vals.append(new_url + size_part)
                    else:
                        vals.append(part)
                tag["srcset"] = ", ".join(vals)

            # style attribute
            if tag.has_attr("style") and TARGET_DOMAIN in tag["style"]:
                tag["style"] = self.rewrite_css(tag["style"])

        # Rewrite inline scripts
        for script in soup.find_all("script"):
            if script.string and TARGET_DOMAIN in script.string:
                script.string = self.rewrite_js(script.string)

        return str(soup)

    def rewrite_css(self, css: str) -> str:
        # url()
        def repl_url(match):
            url_content = match.group(1).strip().strip("\"'")
            if TARGET_DOMAIN in url_content:
                new_url = self._rewrite_url(url_content)
                return f"url({new_url})"
            return match.group(0)

        css = re.sub(r"url\(([^)]+)\)", repl_url, css)
        # @import
        css = re.sub(
            rf'@import\s+(?:url\()?\s*["\']?([^"\')\s]+)["\']?\s*\)?\s*;',
            lambda m: f'@import "{self._rewrite_url(m.group(1))}";' if TARGET_DOMAIN in m.group(1) else m.group(0),
            css,
        )
        return TARGET_PATTERN.sub(f"https://{MY_DOMAIN}", css)

    def rewrite_js(self, js: str) -> str:
        # String literals: single, double, template literals
        def repl_single_quoted(m):
            content = m.group(1)
            if TARGET_DOMAIN in content:
                return "'" + TARGET_PLAIN_PATTERN.sub(MY_DOMAIN, content) + "'"
            return m.group(0)

        def repl_double_quoted(m):
            content = m.group(1)
            if TARGET_DOMAIN in content:
                return '"' + TARGET_PLAIN_PATTERN.sub(MY_DOMAIN, content) + '"'
            return m.group(0)

        def repl_template_literal(m):
            content = m.group(1)
            if TARGET_DOMAIN in content:
                return "`" + TARGET_PLAIN_PATTERN.sub(MY_DOMAIN, content) + "`"
            return m.group(0)

        # Order: template literals first (backtick), then double, then single
        js = re.sub(r"`((?:[^`\\]|\\.)*)`", repl_template_literal, js)
        js = re.sub(r'"((?:[^"\\]|\\.)*)"', repl_double_quoted, js)
        js = re.sub(r"'((?:[^'\\]|\\.)*)'", repl_single_quoted, js)

        return js

    def rewrite_json(self, json_str: str) -> str:
        def replace_in_obj(obj):
            if isinstance(obj, str):
                return TARGET_PLAIN_PATTERN.sub(MY_DOMAIN, obj)
            elif isinstance(obj, dict):
                return {k: replace_in_obj(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [replace_in_obj(item) for item in obj]
            return obj

        try:
            data = json.loads(json_str)
            rewritten = replace_in_obj(data)
            return json.dumps(rewritten)
        except json.JSONDecodeError:
            return TARGET_PATTERN.sub(f"https://{MY_DOMAIN}", json_str)

    def _rewrite_url(self, url: str) -> str:
        return TARGET_PATTERN.sub(f"https://{MY_DOMAIN}", url)

    def rewrite_cookies(self, set_cookie_headers: list[str]) -> list[str]:
        rewritten = []
        for cookie_str in set_cookie_headers:
            # Domain rewrite
            new_cookie = re.sub(
                rf"domain=\.?{re.escape(TARGET_DOMAIN)}",
                f"domain={MY_COOKIE_DOMAIN}",
                cookie_str,
                flags=re.IGNORECASE,
            )
            rewritten.append(new_cookie)
        return rewritten

    def rewrite_response_headers(self, headers: dict) -> dict:
        new_headers = dict(headers)
        # Location
        if "Location" in new_headers:
            new_headers["Location"] = self._rewrite_url(new_headers["Location"])
        # CSP
        if "Content-Security-Policy" in new_headers:
            new_headers["Content-Security-Policy"] = TARGET_PATTERN.sub(
                f"https://{MY_DOMAIN}", new_headers["Content-Security-Policy"]
            )
        # Set-Cookie
        if "Set-Cookie" in new_headers:
            cookies = new_headers["Set-Cookie"]
            if isinstance(cookies, str):
                cookies = [cookies]
            new_headers["Set-Cookie"] = self.rewrite_cookies(cookies)
        # Access-Control
        if "Access-Control-Allow-Origin" in new_headers:
            new_headers["Access-Control-Allow-Origin"] = f"https://{MY_DOMAIN}"
        if "Access-Control-Allow-Credentials" in new_headers:
            new_headers["Access-Control-Allow-Credentials"] = "true"
        return new_headers


# Singleton
content_rewriter = ContentRewriter()