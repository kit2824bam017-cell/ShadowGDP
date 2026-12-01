from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

import httpx
import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("POSTGRES_HOST", "127.0.0.1")
os.environ.setdefault("DB_CONNECT_TIMEOUT", "1")

from app.main import app  # noqa: E402
from app.services.system_service import clear_system_events  # noqa: E402


class SyncASGIClient:
    """In-process synchronous ASGI test client backed by httpx.ASGITransport.

    Avoids opening loopback socketpairs so tests run reliably inside
    network-restricted sandboxes as well as standard local environments.
    """

    def __init__(self, asgi_app) -> None:
        self._app = asgi_app

    def request(self, method: str, url: str, **kwargs) -> httpx.Response:
        async def _send() -> httpx.Response:
            transport = httpx.ASGITransport(app=self._app)
            async with httpx.AsyncClient(
                transport=transport, base_url="http://testserver"
            ) as async_client:
                return await async_client.request(method, url, **kwargs)

        return asyncio.run(_send())

    def get(self, url: str, **kwargs) -> httpx.Response:
        return self.request("GET", url, **kwargs)


@pytest.fixture()
def client() -> SyncASGIClient:
    clear_system_events()
    return SyncASGIClient(app)
