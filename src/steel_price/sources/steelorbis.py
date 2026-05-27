from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from typing import Iterable
from urllib.parse import urljoin

import pandas as pd
import requests

from ..config import SteelOrbisReport


SOURCE_NAME = "SteelOrbis"
OUTPUT_COLUMNS = [
    "observation_date",
    "product_type",
    "region",
    "benchmark",
    "price",
    "currency",
    "source",
    "retrieved_at",
]
REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/125.0 Safari/537.36"
    )
}


class SteelOrbisError(RuntimeError):
    """Raised when a SteelOrbis public endpoint cannot be fetched or parsed."""


def _get_json(
    url: str,
    params: dict[str, object],
    timeout_seconds: int,
    retries: int,
    logger: logging.Logger,
) -> dict[str, object]:
    last_error: Exception | None = None

    for attempt in range(1, retries + 1):
        try:
            response = requests.get(
                url,
                params=params,
                headers=REQUEST_HEADERS,
                timeout=timeout_seconds,
            )
            response.raise_for_status()
            if not response.text.strip():
                raise SteelOrbisError("SteelOrbis endpoint returned an empty body")
            data = response.json()
            logger.info(
                "steelorbis_download_success attempt=%s report_id=%s status_code=%s",
                attempt,
                params.get("dprReportId"),
                response.status_code,
            )
            return data
        except (requests.RequestException, ValueError, SteelOrbisError) as exc:
            last_error = exc
            logger.warning(
                "steelorbis_download_failed attempt=%s report_id=%s error=%s",
                attempt,
                params.get("dprReportId"),
                exc,
            )
            if attempt < retries:
                time.sleep(min(2**attempt, 10))

    raise SteelOrbisError(f"Failed to fetch SteelOrbis endpoint: {last_error}")


def _parse_date(value: object) -> pd.Timestamp:
    return pd.to_datetime(str(value), format="%d/%m/%Y", errors="coerce")


def normalize_report_data(
    payload: dict[str, object],
    report: SteelOrbisReport,
    retrieved_at: datetime,
) -> pd.DataFrame:
    """Normalize one SteelOrbis daily graph payload into the live schema."""
    prices = payload.get("prices")
    if not isinstance(prices, list):
        raise SteelOrbisError(f"Missing prices array for SteelOrbis report {report.dpr_report_id}")

    rows: list[dict[str, object]] = []
    default_currency = payload.get("currency")

    for item in prices:
        if not isinstance(item, dict):
            continue

        rows.append(
            {
                "observation_date": _parse_date(item.get("dateForTable")),
                "product_type": report.product_type,
                "region": report.region,
                "benchmark": report.benchmark,
                "price": pd.to_numeric(item.get("price"), errors="coerce"),
                "currency": item.get("currency") or default_currency,
                "source": SOURCE_NAME,
                "retrieved_at": retrieved_at.isoformat(),
            }
        )

    return pd.DataFrame(rows, columns=OUTPUT_COLUMNS)


def fetch_live_prices(
    base_url: str,
    reports: Iterable[SteelOrbisReport],
    timeout_seconds: int,
    retries: int,
    logger: logging.Logger,
) -> pd.DataFrame:
    """Fetch recent public SteelOrbis daily graph history for configured reports."""
    endpoint = urljoin(base_url.rstrip("/") + "/", "steelmarket/market.do")
    retrieved_at = datetime.now(timezone.utc)
    frames: list[pd.DataFrame] = []

    for report in reports:
        payload = _get_json(
            endpoint,
            {"method": "getDailyPriceGraph", "dprReportId": report.dpr_report_id},
            timeout_seconds,
            retries,
            logger,
        )
        frame = normalize_report_data(payload, report, retrieved_at)
        frames.append(frame)

    if not frames:
        return pd.DataFrame(columns=OUTPUT_COLUMNS)

    df = pd.concat(frames, ignore_index=True)
    return df.sort_values(
        ["observation_date", "product_type", "region", "benchmark"],
        kind="mergesort",
    ).reset_index(drop=True)
