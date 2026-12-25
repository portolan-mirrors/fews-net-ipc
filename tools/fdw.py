"""Polite HTTP client and constants for the FEWS NET Data Warehouse (FDW) API.

The API needs no login or key. Every request carries a generic User-Agent
that names this repository and nothing personal, waits between retries, and
honours Retry-After. Callers keep concurrency low (``MAX_WORKERS``).
"""

from __future__ import annotations

import gzip
import json
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://fdw.fews.net/api"
USER_AGENT = "portolan-mirror/1.0 (+https://github.com/portolan-mirrors/fews-net-ipc)"
MAX_WORKERS = 3
TIMEOUT_S = 180
RETRIES = 5


class HTTPFailure(RuntimeError):
    def __init__(self, url: str, status: int | None, detail: str):
        super().__init__(f"{url}: HTTP {status}: {detail}")
        self.url = url
        self.status = status


def url_for(path: str, **params: str) -> str:
    query = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
    return f"{API}/{path}" + (f"?{query}" if query else "")


def get_bytes(url: str, retries: int = RETRIES, timeout: int = TIMEOUT_S) -> bytes:
    """GET with exponential backoff. Raises HTTPFailure after the last try.

    A 4xx other than 429 is not retried: asking again will not change it.
    """
    last: HTTPFailure | None = None
    for attempt in range(retries):
        req = urllib.request.Request(
            url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"}
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read()
                if resp.headers.get("Content-Encoding") == "gzip":
                    body = gzip.decompress(body)
                return body
        except urllib.error.HTTPError as exc:
            last = HTTPFailure(url, exc.code, exc.reason)
            if 400 <= exc.code < 500 and exc.code != 429:
                raise last from exc
            wait = exc.headers.get("Retry-After") if exc.headers else None
            delay = float(wait) if wait and wait.isdigit() else 5 * 2**attempt
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            last = HTTPFailure(url, None, str(exc))
            delay = 5 * 2**attempt
        if attempt < retries - 1:
            time.sleep(min(delay, 120))
    assert last is not None
    raise last


def get_json(url: str, **kw):
    return json.loads(get_bytes(url, **kw))
