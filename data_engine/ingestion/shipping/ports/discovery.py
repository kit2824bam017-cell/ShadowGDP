from __future__ import annotations

import re
from datetime import date
from urllib.parse import unquote, urljoin

from bs4 import BeautifulSoup

from data_engine.core.contracts import DiscoveredAsset
from data_engine.ingestion.base.downloader import SafeHttpDownloader
from data_engine.preprocessing.dates import parse_month_year_text


class PortsReportDiscovery:
    """Discovers official monthly Major and Non-Major Port cargo PDFs from ShipMin TRW."""

    TRW_PUBLICATION_URL = "https://www.shipmin.gov.in/en/publication/trw-publication"

    def __init__(self, downloader: SafeHttpDownloader | None = None) -> None:
        self.downloader = downloader or SafeHttpDownloader()

    def discover(
        self,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        dataset_code: str | None = None,
        limit: int | None = None,
    ) -> list[DiscoveredAsset]:
        resp = self.downloader.fetch_bytes(
            self.TRW_PUBLICATION_URL,
            allowed_mime_prefixes=("text/html", "application/xhtml+xml"),
        )
        soup = BeautifulSoup(resp.content.decode("utf-8", errors="replace"), "html.parser")
        discovered: list[DiscoveredAsset] = []
        seen_urls: set[str] = set()

        for anchor in soup.find_all("a", href=True):
            href = anchor["href"].strip()
            if not href.lower().endswith((".pdf", ".xls", ".xlsx")):
                continue
            decoded_name = unquote(href.split("/")[-1])
            lower_name = decoded_name.lower()
            if "cargo" not in lower_name and "port" not in lower_name:
                continue

            is_non_major = "non-major" in lower_name or "non major" in lower_name
            ds_code = (
                "non_major_ports_monthly_cargo"
                if is_non_major
                else "major_ports_monthly_cargo"
            )
            if dataset_code and dataset_code != ds_code:
                continue

            full_url = urljoin(self.TRW_PUBLICATION_URL, href)
            if full_url in seen_urls:
                continue
            seen_urls.add(full_url)

            bounds = parse_month_year_text(decoded_name)
            p_start, p_end = bounds if bounds else (None, None)
            if p_start and p_end:
                if start_date and p_end < start_date:
                    continue
                if end_date and p_start > end_date:
                    continue

            mime = (
                "application/pdf"
                if lower_name.endswith(".pdf")
                else "application/vnd.ms-excel"
            )
            discovered.append(
                DiscoveredAsset(
                    source_code="ports",
                    dataset_code=ds_code,
                    source_url=full_url,
                    filename=re.sub(r"\s+", "_", decoded_name),
                    publication_date=p_end,
                    reference_period_start=p_start,
                    reference_period_end=p_end,
                    mime_type=mime,
                    metadata={
                        "port_category": "non_major" if is_non_major else "major",
                        "title": anchor.get_text(" ", strip=True) or decoded_name,
                    },
                )
            )

        if limit is not None:
            return discovered[:limit]
        return discovered
