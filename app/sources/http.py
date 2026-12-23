import time
from typing import Any

import httpx

from app.config import USER_AGENT

DEFAULT_HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
    "Accept": "text/html,application/json,application/xhtml+xml;q=0.9,*/*;q=0.8",
}


class FetchError(RuntimeError):
    pass


def post(url: str, *, json: dict[str, Any] | None = None, headers: dict[str, str] | None = None, timeout: float = 25) -> httpx.Response:
    merged = dict(headers) if headers else dict(DEFAULT_HEADERS)
    last_error = "falha de rede"
    with httpx.Client(follow_redirects=True, timeout=timeout, headers=merged) as client:
        for attempt in range(3):
            try:
                response = client.post(url, json=json)
                if response.status_code in {429, 503}:
                    time.sleep(1.5 * (attempt + 1))
                    last_error = f"HTTP {response.status_code}"
                    continue
                if response.status_code >= 400:
                    raise FetchError(f"HTTP {response.status_code}")
                return response
            except FetchError:
                raise
            except Exception as exc:  # noqa: BLE001
                last_error = str(exc)
                time.sleep(0.8 * (attempt + 1))
    raise FetchError(last_error)


def get(url: str, *, params: dict[str, Any] | None = None, headers: dict[str, str] | None = None, timeout: float = 25) -> httpx.Response:
    merged = dict(DEFAULT_HEADERS)
    if headers:
        merged.update(headers)
    last_error = "falha de rede"
    with httpx.Client(follow_redirects=True, timeout=timeout, headers=merged) as client:
        for attempt in range(3):
            try:
                response = client.get(url, params=params)
                if response.status_code in {429, 503}:
                    time.sleep(1.5 * (attempt + 1))
                    last_error = f"HTTP {response.status_code}"
                    continue
                if response.status_code >= 400:
                    raise FetchError(f"HTTP {response.status_code}")
                return response
            except FetchError:
                raise
            except Exception as exc:  # noqa: BLE001
                last_error = str(exc)
                time.sleep(0.8 * (attempt + 1))
    raise FetchError(last_error)
