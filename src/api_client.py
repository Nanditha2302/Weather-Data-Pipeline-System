"""OpenWeatherMap client with timeouts, retries, exponential backoff and rate-limit handling."""
from __future__ import annotations

import logging
import time
from typing import Any, Callable, Dict, Optional

import requests

log = logging.getLogger("weather.api")


class APIError(Exception):
    """Raised when weather data could not be fetched."""


class OpenWeatherMapClient:
    BASE_URL = "https://api.openweathermap.org/data/2.5/weather"

    def __init__(self, api_key: str, timeout: int = 10, max_retries: int = 3,
                 backoff_base: float = 1.0, request_delay: float = 0.0,
                 session: Optional[requests.Session] = None,
                 sleep: Callable[[float], None] = time.sleep):
        if not api_key:
            raise APIError("OWM_API_KEY is not set (see .env.example)")
        self.api_key = api_key
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff_base = backoff_base
        self.request_delay = request_delay
        self.session = session or requests.Session()
        self._sleep = sleep
        self._first_call = True

    def _redact(self, text: str) -> str:
        return text.replace(self.api_key, "***")

    def fetch_current(self, city: str) -> Dict[str, Any]:
        """Return the raw OpenWeatherMap JSON for `city` (e.g. 'Mumbai,IN')."""
        if self.request_delay and not self._first_call:
            self._sleep(self.request_delay)
        self._first_call = False

        params = {"q": city, "appid": self.api_key, "units": "metric"}
        last_error = "unknown error"
        for attempt in range(self.max_retries + 1):
            wait = self.backoff_base * (2 ** attempt)
            try:
                resp = self.session.get(self.BASE_URL, params=params, timeout=self.timeout)
            except (requests.Timeout, requests.ConnectionError) as exc:
                last_error = self._redact(f"{type(exc).__name__}: {exc}")
                log.warning("API network error for %s (attempt %d/%d): %s",
                            city, attempt + 1, self.max_retries + 1, last_error)
                if attempt < self.max_retries:
                    self._sleep(wait)
                continue
            except requests.RequestException as exc:
                raise APIError(self._redact(f"Request failed for {city}: {exc}")) from exc

            code = resp.status_code
            if code == 200:
                try:
                    return resp.json()
                except ValueError as exc:
                    raise APIError(f"Invalid JSON returned for {city}") from exc
            if code == 401:
                raise APIError("Invalid API key (HTTP 401). New keys can take ~2h to activate.")
            if code == 404:
                raise APIError(f"City not found: {city}")
            if code == 429 or code >= 500:
                retry_after = resp.headers.get("Retry-After") if resp.headers else None
                if retry_after and str(retry_after).isdigit():
                    wait = max(wait, float(retry_after))
                last_error = f"HTTP {code}"
                log.warning("API returned %s for %s (attempt %d/%d)",
                            code, city, attempt + 1, self.max_retries + 1)
                if attempt < self.max_retries:
                    self._sleep(wait)
                continue
            raise APIError(f"Unexpected HTTP {code} for {city}")

        raise APIError(f"Giving up on {city} after {self.max_retries + 1} attempts ({last_error})")
