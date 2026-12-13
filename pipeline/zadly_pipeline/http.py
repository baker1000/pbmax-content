"""Polite HTTP client for Wikimedia APIs.

Follows the Wikimedia User-Agent policy (an informative UA with contact
information, set by the operator via ZADLY_PIPELINE_UA) and API etiquette:
requests in series, gzip, maxlag, and exponential backoff on 429 / maxlag.
"""
from __future__ import annotations

import os
import time

import requests

DEFAULT_UA = "ZadlyPackBuilder/0.1 (offline travel guide pack builder)"


def user_agent() -> str:
    ua = os.environ.get("ZADLY_PIPELINE_UA", "").strip()
    return f"{ua or DEFAULT_UA} python-requests/{requests.__version__}"


class Client:
    def __init__(self, min_interval: float = 1.0, max_tries: int = 6, session=None) -> None:
        self.session = session or requests.Session()
        self.session.headers.update({"User-Agent": user_agent(), "Accept-Encoding": "gzip"})
        self.min_interval = min_interval
        self.max_tries = max_tries
        self._last = 0.0

    def _wait(self) -> None:
        delay = self._last + self.min_interval - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        self._last = time.monotonic()

    def get(self, url: str, params: dict | None = None, timeout: float = 120) -> requests.Response:
        backoff = 5.0
        for attempt in range(self.max_tries):
            self._wait()
            try:
                r = self.session.get(url, params=params, timeout=timeout)
            except (requests.ConnectionError, requests.Timeout):
                # Runners sometimes fail to connect for a moment
                # ("Network is unreachable"): retry instead of giving up.
                if attempt == self.max_tries - 1:
                    raise
                time.sleep(backoff)
                backoff = min(backoff * 2, 300)
                continue
            lagged = r.headers.get("X-Database-Lag") or (
                r.ok and "application/json" in r.headers.get("Content-Type", "")
                and '"maxlag"' in r.text[:300]
            )
            if r.status_code in (429, 502, 503, 504) or lagged:
                retry = r.headers.get("Retry-After")
                time.sleep(float(retry) if retry and retry.isdigit() else backoff)
                backoff = min(backoff * 2, 300)
                continue
            r.raise_for_status()
            return r
        raise RuntimeError(f"giving up on {url} after {self.max_tries} tries")

    def get_json(self, url: str, params: dict | None = None) -> dict:
        return self.get(url, params).json()
