from __future__ import annotations

import re
from datetime import date, timedelta
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from data_engine.core.contracts import DiscoveredAsset
from data_engine.ingestion.base.downloader import SafeHttpDownloader
from data_engine.preprocessing.dates import parse_flexible_date, parse_month_year_text


class CeaReportDiscovery:
    """Discovers official Daily & Monthly Generation Excel reports from CEA / NPP."""

    PUBLISHED_REPORTS_URL = "https://npp.gov.in/publishedReports"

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
            self.PUBLISHED_REPORTS_URL,
            allowed_mime_prefixes=("text/html", "application/xhtml+xml"),
        )
        soup = BeautifulSoup(resp.content.decode("utf-8", errors="replace"), "html.parser")
        discovered: list[DiscoveredAsset] = []
        seen_urls: set[str] = set()

        for anchor in soup.find_all("a", href=True):
            href = anchor["href"].strip()
            if "/public-reports/cea/" not in href or not href.lower().endswith((".xls", ".xlsx")):
                continue

            full_url = urljoin(self.PUBLISHED_REPORTS_URL, href)
            if full_url in seen_urls:
                continue
            seen_urls.add(full_url)

            # Match DGR1 (All India / Regionwise overview) and DGR2 (Region/State/Station)
            dgr_match = re.search(r"/(dgr[12])-(\d{4}-\d{2}-\d{2})\.xls[x]?$", href, re.I)
            monthly_match = re.search(
                r"/(18_col_act-1)_(\d{4}-[A-Za-z]{3})\.xls[x]?$", href, re.I
            )

            if dgr_match:
                report_kind = dgr_match.group(1).lower()
                obs_date = parse_flexible_date(dgr_match.group(2))
                ds_code = (
                    "daily_generation_dgr1"
                    if report_kind == "dgr1"
                    else "daily_generation_dgr2"
                )
                if dataset_code and dataset_code != ds_code:
                    continue
                if start_date and obs_date and obs_date < start_date:
                    continue
                if end_date and obs_date and obs_date > end_date:
                    continue
                discovered.append(
                    DiscoveredAsset(
                        source_code="cea",
                        dataset_code=ds_code,
                        source_url=full_url,
                        filename=f"{report_kind}-{dgr_match.group(2)}.xls",
                        publication_date=obs_date,
                        reference_period_start=obs_date,
                        reference_period_end=obs_date,
                        mime_type="application/vnd.ms-excel",
                        metadata={"report_kind": report_kind},
                    )
                )
            elif monthly_match:
                period_token = monthly_match.group(2)
                bounds = parse_month_year_text(period_token.replace("-", " "))
                ds_code = "monthly_generation_18col"
                if dataset_code and dataset_code != ds_code:
                    continue
                if bounds:
                    p_start, p_end = bounds
                    if start_date and p_end < start_date:
                        continue
                    if end_date and p_start > end_date:
                        continue
                else:
                    p_start = p_end = None
                discovered.append(
                    DiscoveredAsset(
                        source_code="cea",
                        dataset_code=ds_code,
                        source_url=full_url,
                        filename=f"18_col_act-1_{period_token}.xls",
                        publication_date=p_end,
                        reference_period_start=p_start,
                        reference_period_end=p_end,
                        mime_type="application/vnd.ms-excel",
                        metadata={"report_kind": "18_col_act-1"},
                    )
                )

        # Optional historical date-URL probing for DGR2 when start_date/end_date backfill is requested
        if start_date and end_date and (not dataset_code or dataset_code == "daily_generation_dgr2"):
            cursor = end_date
            max_probe_days = limit or 14
            probed = 0
            while cursor >= start_date and probed < max_probe_days:
                dd_mm_yyyy = cursor.strftime("%d-%m-%Y")
                yyyy_mm_dd = cursor.strftime("%Y-%m-%d")
                candidate_url = f"https://npp.gov.in/public-reports/cea/daily/dgr/{dd_mm_yyyy}/dgr2-{yyyy_mm_dd}.xls"
                if candidate_url not in seen_urls:
                    seen_urls.add(candidate_url)
                    discovered.append(
                        DiscoveredAsset(
                            source_code="cea",
                            dataset_code="daily_generation_dgr2",
                            source_url=candidate_url,
                            filename=f"dgr2-{yyyy_mm_dd}.xls",
                            publication_date=cursor,
                            reference_period_start=cursor,
                            reference_period_end=cursor,
                            mime_type="application/vnd.ms-excel",
                            metadata={"report_kind": "dgr2", "probed_backfill": True},
                        )
                    )
                    probed += 1
                cursor -= timedelta(days=1)

        if limit is not None:
            return discovered[:limit]
        return discovered
