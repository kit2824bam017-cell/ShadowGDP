from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from typing import Any

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from data_engine.core.exceptions import DownloadError


@dataclass(frozen=True)
class DownloadResponse:
    url: str
    content: bytes
    mime_type: str | None
    status_code: int
    etag: str | None
    last_modified: str | None


class SafeHttpDownloader:
    """HTTP client with timeouts, retries, rate limiting, and size/MIME guards."""

    def __init__(
        self,
        timeout_seconds: int = 60,
        retry_limit: int = 3,
        max_bytes: int = 100 * 1024 * 1024,
        rate_limit_delay: float = 0.5,
        verify_ssl: bool = True,
    ) -> None:
        self.timeout_seconds = timeout_seconds
        self.retry_limit = retry_limit
        self.max_bytes = max_bytes
        self.rate_limit_delay = rate_limit_delay
        self.verify_ssl = verify_ssl
        self._headers = {
            "User-Agent": "SHADOWGDP-DataPulse/0.2 (+https://github.com/shadowgdp)"
        }

    def fetch_bytes(
        self,
        url: str,
        *,
        allowed_mime_prefixes: tuple[str, ...] | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> DownloadResponse:
        if self.rate_limit_delay > 0:
            time.sleep(self.rate_limit_delay)

        @retry(
            stop=stop_after_attempt(self.retry_limit),
            wait=wait_exponential(multiplier=1, min=1, max=16),
            retry=retry_if_exception_type((httpx.TransportError, httpx.TimeoutException, DownloadError)),
            reraise=True,
        )
        def _attempt() -> DownloadResponse:
            headers = {**self._headers, **(extra_headers or {})}
            with httpx.Client(
                timeout=self.timeout_seconds,
                follow_redirects=True,
                verify=self.verify_ssl,
                headers=headers,
            ) as client:
                resp = client.get(url)
                if resp.status_code >= 500 or resp.status_code == 429:
                    raise DownloadError(f"Transient HTTP {resp.status_code} from {url}")
                if resp.status_code >= 400:
                    raise DownloadError(f"HTTP {resp.status_code} fetching {url}")

                content = resp.content
                if len(content) > self.max_bytes:
                    raise DownloadError(
                        f"Asset from {url} exceeded max size ({len(content)} > {self.max_bytes} bytes)"
                    )

                mime = (resp.headers.get("content-type") or "").split(";")[0].strip().lower() or None
                if allowed_mime_prefixes and mime:
                    if not any(mime.startswith(p) for p in allowed_mime_prefixes):
                        raise DownloadError(
                            f"Unexpected MIME type {mime!r} from {url}"
                        )

                return DownloadResponse(
                    url=str(resp.url),
                    content=content,
                    mime_type=mime,
                    status_code=resp.status_code,
                    etag=resp.headers.get("etag"),
                    last_modified=resp.headers.get("last-modified"),
                )

        try:
            return _attempt()
        except Exception as exc:
            if isinstance(exc, DownloadError):
                raise
            raise DownloadError(f"Failed downloading {url}: {exc}") from exc

    async def fetch_bytes_async(
        self,
        url: str,
        *,
        allowed_mime_prefixes: tuple[str, ...] | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> DownloadResponse:
        if self.rate_limit_delay > 0:
            await asyncio.sleep(self.rate_limit_delay)

        headers = {**self._headers, **(extra_headers or {})}
        last_exc: Exception | None = None
        for attempt in range(self.retry_limit):
            try:
                async with httpx.AsyncClient(
                    timeout=self.timeout_seconds,
                    follow_redirects=True,
                    verify=self.verify_ssl,
                    headers=headers,
                ) as client:
                    resp = await client.get(url)
                    if resp.status_code >= 500 or resp.status_code == 429:
                        raise DownloadError(f"Transient HTTP {resp.status_code} from {url}")
                    if resp.status_code >= 400:
                        raise DownloadError(f"HTTP {resp.status_code} fetching {url}")

                    content = resp.content
                    if len(content) > self.max_bytes:
                        raise DownloadError(
                            f"Asset exceeded max size ({len(content)} bytes)"
                        )
                    mime = (resp.headers.get("content-type") or "").split(";")[0].strip().lower() or None
                    if allowed_mime_prefixes and mime:
                        if not any(mime.startswith(p) for p in allowed_mime_prefixes):
                            raise DownloadError(f"Unexpected MIME {mime!r} from {url}")
                    return DownloadResponse(
                        url=str(resp.url),
                        content=content,
                        mime_type=mime,
                        status_code=resp.status_code,
                        etag=resp.headers.get("etag"),
                        last_modified=resp.headers.get("last-modified"),
                    )
            except (httpx.TransportError, httpx.TimeoutException, DownloadError) as exc:
                last_exc = exc
                if attempt + 1 < self.retry_limit:
                    await asyncio.sleep(min(2**attempt, 16))
        raise DownloadError(f"Failed downloading {url}: {last_exc}") from last_exc
