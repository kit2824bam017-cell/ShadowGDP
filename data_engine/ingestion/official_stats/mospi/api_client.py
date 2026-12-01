from __future__ import annotations

import json
import ssl
import time
from typing import Any
from urllib.parse import urlencode

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from data_engine.core.exceptions import DownloadError


def _create_mospi_ssl_context() -> ssl.SSLContext:
    """Create an SSL context compatible with MoSPI's TLS server configuration."""
    ctx = ssl.create_default_context()
    # MoSPI's public API endpoint requires legacy TLS renegotiation on OpenSSL 3.x
    ctx.options |= getattr(ssl, "OP_LEGACY_SERVER_CONNECT", 0x4)
    return ctx


class MospiApiClient:
    """Paginated REST client for MoSPI eSankhyiki (`https://api.mospi.gov.in`)."""

    BASE_URL = "https://api.mospi.gov.in"
    NAS_ENDPOINT = "/api/nas/getNASData"
    IIP_MONTHLY_ENDPOINT = "/api/iip/getIIPMonthly"

    def __init__(
        self,
        timeout_seconds: int = 45,
        retry_limit: int = 3,
        rate_limit_delay: float = 0.5,
    ) -> None:
        self.timeout_seconds = timeout_seconds
        self.retry_limit = retry_limit
        self.rate_limit_delay = rate_limit_delay
        self._headers = {
            "Accept": "application/json",
            "User-Agent": "SHADOWGDP-DataPulse/0.2",
        }

    def build_url(self, endpoint: str, params: dict[str, Any]) -> str:
        cleaned = {k: v for k, v in params.items() if v is not None}
        return f"{self.BASE_URL}{endpoint}?{urlencode(cleaned)}"

    def _fetch_page(self, endpoint: str, params: dict[str, Any]) -> dict[str, Any]:
        if self.rate_limit_delay > 0:
            time.sleep(self.rate_limit_delay)

        @retry(
            stop=stop_after_attempt(self.retry_limit),
            wait=wait_exponential(multiplier=1, min=1, max=16),
            retry=retry_if_exception_type((httpx.TransportError, httpx.TimeoutException, DownloadError)),
            reraise=True,
        )
        def _attempt() -> dict[str, Any]:
            ssl_ctx = _create_mospi_ssl_context()
            with httpx.Client(
                timeout=self.timeout_seconds,
                verify=ssl_ctx,
                headers=self._headers,
            ) as client:
                resp = client.get(f"{self.BASE_URL}{endpoint}", params=params)
                if resp.status_code >= 500 or resp.status_code == 429:
                    raise DownloadError(f"MoSPI transient HTTP {resp.status_code}")
                if resp.status_code >= 400:
                    raise DownloadError(f"MoSPI HTTP {resp.status_code}: {resp.text[:200]}")
                return resp.json()

        return _attempt()

    def fetch_all_pages(
        self,
        endpoint: str,
        params: dict[str, Any],
        *,
        max_pages: int = 20,
    ) -> bytes:
        """Fetch paginated MoSPI dataset pages and bundle them as one raw JSON snapshot."""
        first_page = self._fetch_page(endpoint, {**params, "page": 1})
        records = list(first_page.get("data") or [])
        meta = first_page.get("meta_data") or {}
        total_pages = min(int(meta.get("totalPages") or 1), max_pages)

        for page_num in range(2, total_pages + 1):
            next_page = self._fetch_page(endpoint, {**params, "page": page_num})
            records.extend(next_page.get("data") or [])

        bundle = {
            "endpoint": endpoint,
            "query_params": params,
            "meta_data": {**meta, "pages_fetched": total_pages, "total_extracted": len(records)},
            "msg": first_page.get("msg"),
            "statusCode": first_page.get("statusCode"),
            "data": records,
        }
        return json.dumps(bundle, indent=2, ensure_ascii=False).encode("utf-8")
