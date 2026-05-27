from __future__ import annotations

import logging
import time

import pandas as pd
import requests
from bs4 import BeautifulSoup


SOURCE_NAME = "SteelOnTheNet"
EXPECTED_PRODUCTS = ("HRC", "CRC")
OUTPUT_COLUMNS = ["date", "product_type", "price_usd_per_tonne", "source"]
REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/125.0 Safari/537.36"
    )
}


class SteelOnTheNetError(RuntimeError):
    """Raised when SteelOnTheNet extraction fails."""


def _get_html(url: str, timeout_seconds: int, retries: int, logger: logging.Logger) -> str:
    last_error: Exception | None = None

    for attempt in range(1, retries + 1):
        try:
            response = requests.get(url, headers=REQUEST_HEADERS, timeout=timeout_seconds)
            response.raise_for_status()
            logger.info(
                "steelonthenet_download_success attempt=%s status_code=%s bytes=%s",
                attempt,
                response.status_code,
                len(response.text),
            )
            return response.text
        except requests.RequestException as exc:
            last_error = exc
            logger.warning("steelonthenet_download_failed attempt=%s error=%s", attempt, exc)
            if attempt < retries:
                time.sleep(min(2**attempt, 10))

    raise SteelOnTheNetError(f"Failed to download SteelOnTheNet page: {last_error}")


def _find_price_table(soup: BeautifulSoup) -> list[list[str]]:
    for table in soup.find_all("table"):
        rows: list[list[str]] = []
        for tr in table.find_all("tr"):
            cells = [cell.get_text(" ", strip=True) for cell in tr.find_all(["th", "td"])]
            if cells:
                rows.append(cells)

        if not rows:
            continue

        header = rows[0]
        if {"Year", "Month", "HRC", "CRC"}.issubset(header):
            return rows

    raise SteelOnTheNetError("Could not find the World Steel Prices HRC/CRC table")


def _rows_to_wide_dataframe(rows: list[list[str]]) -> pd.DataFrame:
    header = rows[0]
    records = [row[: len(header)] for row in rows[1:] if len(row) >= len(header)]
    df = pd.DataFrame(records, columns=header)

    required_columns = ["Year", "Month", *EXPECTED_PRODUCTS]
    missing = sorted(set(required_columns) - set(df.columns))
    if missing:
        raise SteelOnTheNetError(f"Missing expected table columns: {missing}")

    return df[required_columns].copy()


def normalize_price_table(wide_df: pd.DataFrame) -> pd.DataFrame:
    """Normalize the monthly SteelOnTheNet wide table into HRC/CRC long form."""
    df = wide_df.copy()
    df["year"] = pd.to_numeric(df["Year"], errors="coerce").astype("Int64")
    df["month"] = pd.to_numeric(df["Month"], errors="coerce").astype("Int64")
    df["date"] = pd.to_datetime(
        df["year"].astype(str) + "-" + df["month"].astype(str) + "-01",
        errors="coerce",
    )

    long_df = df.melt(
        id_vars=["date"],
        value_vars=list(EXPECTED_PRODUCTS),
        var_name="product_type",
        value_name="price_usd_per_tonne",
    )
    long_df["price_usd_per_tonne"] = pd.to_numeric(
        long_df["price_usd_per_tonne"],
        errors="coerce",
    )
    long_df["source"] = SOURCE_NAME

    return (
        long_df[OUTPUT_COLUMNS]
        .sort_values(["date", "product_type"], kind="mergesort")
        .reset_index(drop=True)
    )


def fetch_monthly_prices(
    url: str,
    timeout_seconds: int,
    retries: int,
    logger: logging.Logger,
) -> pd.DataFrame:
    """Download and normalize monthly global HRC/CRC benchmark prices."""
    html = _get_html(url, timeout_seconds, retries, logger)
    soup = BeautifulSoup(html, "html.parser")
    rows = _find_price_table(soup)
    wide_df = _rows_to_wide_dataframe(rows)
    df = normalize_price_table(wide_df)
    logger.info(
        "steelonthenet_extraction_complete rows=%s min_date=%s max_date=%s",
        len(df),
        df["date"].min(),
        df["date"].max(),
    )
    return df
