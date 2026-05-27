from __future__ import annotations

import logging
import time
from typing import Any

import pandas as pd
import requests

from .config import ExportVolumeSettings


class ComtradeDownloadError(RuntimeError):
    """Raised when Comtrade API fetches fail."""


def _endpoint(settings: ExportVolumeSettings) -> str:
    if settings.comtrade_api_key:
        return f"{settings.comtrade_base_url}/data/v1/get/C/A/HS"
    return f"{settings.comtrade_base_url}/public/v1/preview/C/A/HS"


def _params(
    settings: ExportVolumeSettings,
    reporter_code: str,
    year: int,
    count_only: bool,
) -> dict[str, Any]:
    params: dict[str, Any] = {
        "reportercode": reporter_code,
        "flowCode": "X",
        "period": str(year),
        "cmdCode": ",".join(settings.hs_codes),
        "partnerCode": "0",
        "partner2Code": None,
        "motCode": None,
        "customsCode": None,
        "format": "JSON",
        "aggregateBy": None,
        "breakdownMode": "classic",
        "countOnly": count_only,
        "includeDesc": True,
    }
    if not count_only:
        params["maxRecords"] = 100000
    if settings.comtrade_api_key:
        params["subscription-key"] = settings.comtrade_api_key
    return {key: value for key, value in params.items() if value is not None}


def _request_json(
    settings: ExportVolumeSettings,
    reporter_code: str,
    year: int,
    count_only: bool,
) -> dict[str, Any]:
    last_response_text = ""
    for attempt in range(1, 6):
        response = requests.get(
            _endpoint(settings),
            params=_params(settings, reporter_code, year, count_only),
            timeout=settings.request_timeout_seconds,
        )
        if response.status_code == 200:
            return response.json()

        last_response_text = response.text[:500]
        if response.status_code == 429 and attempt < 5:
            retry_after = response.headers.get("Retry-After")
            try:
                sleep_seconds = float(retry_after) if retry_after else attempt
            except ValueError:
                sleep_seconds = attempt
            time.sleep(max(sleep_seconds, 1.0))
            continue

        raise ComtradeDownloadError(
            f"Comtrade request failed status={response.status_code} body={last_response_text}"
        )

    raise ComtradeDownloadError(f"Comtrade request failed after retries body={last_response_text}")


def fetch_count(settings: ExportVolumeSettings, reporter_code: str, year: int) -> int | None:
    """Fetch expected row count for a scoped country-year Comtrade request."""
    payload = _request_json(settings, reporter_code, year, count_only=True)
    count = payload.get("count")
    return int(count) if count is not None else None


def fetch_country_year(
    settings: ExportVolumeSettings,
    reporter_code: str,
    country: str,
    year: int,
) -> pd.DataFrame:
    """Fetch one reporter/year World-total export result set."""
    payload = _request_json(settings, reporter_code, year, count_only=False)
    rows = payload.get("data") or []
    df = pd.json_normalize(rows)
    if df.empty:
        return df
    df["expected_country"] = country
    df["expected_reporter_code"] = reporter_code
    df["expected_year"] = year
    return df


def fetch_comtrade_rows(
    settings: ExportVolumeSettings,
    logger: logging.Logger,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fetch Comtrade data using small country-year requests to avoid truncation."""
    frames: list[pd.DataFrame] = []
    diagnostics: list[dict[str, object]] = []

    for reporter_code, country in settings.reporters.items():
        for year in settings.years:
            logger.info("api_request_start country=%s reporter_code=%s year=%s", country, reporter_code, year)
            api_count = fetch_count(settings, reporter_code, year)
            df = fetch_country_year(settings, reporter_code, country, year)
            returned_rows = len(df)
            looks_truncated = api_count is not None and returned_rows < api_count
            diagnostics.append(
                {
                    "country": country,
                    "reporter_code": reporter_code,
                    "year": year,
                    "api_count": api_count,
                    "returned_rows": returned_rows,
                    "looks_truncated": looks_truncated,
                }
            )
            logger.info(
                "api_request_complete country=%s year=%s api_count=%s returned_rows=%s truncated=%s",
                country,
                year,
                api_count,
                returned_rows,
                looks_truncated,
            )
            if not df.empty:
                frames.append(df)

    if not frames:
        raise ComtradeDownloadError("No Comtrade rows returned.")

    return pd.concat(frames, ignore_index=True), pd.DataFrame(diagnostics)
