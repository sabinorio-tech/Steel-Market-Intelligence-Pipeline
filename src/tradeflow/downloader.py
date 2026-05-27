from __future__ import annotations

import logging
import time
from typing import Any

import pandas as pd
import requests

from .config import TradeflowSettings
from .regions import normalize_country_name


try:
    import comtradeapicall
except ModuleNotFoundError:
    comtradeapicall = None


class TradeflowDownloadError(RuntimeError):
    """Raised when tradeflow source downloads fail."""


CN8_TO_HS4_DESC = {
    "7208": "Iron or non-alloy steel; flat-rolled products, width 600mm or more, hot-rolled, not clad, plated or coated",
    "7209": "Iron or non-alloy steel; flat-rolled products, width 600mm or more, cold-rolled, not clad, plated or coated",
    "7210": "Iron or non-alloy steel; flat-rolled products, width 600mm or more, clad, plated or coated",
    "7213": "Iron or non-alloy steel; bars and rods, hot-rolled, in irregularly wound coils",
    "7214": "Iron or non-alloy steel; bars and rods, not further worked than forged, hot-rolled, hot-drawn or hot-extruded",
    "7215": "Iron or non-alloy steel; other bars and rods",
    "7216": "Iron or non-alloy steel; angles, shapes and sections",
}


def fetch_comtrade_rows(settings: TradeflowSettings, logger: logging.Logger) -> pd.DataFrame:
    """Fetch bilateral UN Comtrade rows by reporter and year."""
    if comtradeapicall is None:
        raise TradeflowDownloadError("comtradeapicall is not installed.")

    frames: list[pd.DataFrame] = []
    hs_codes = ",".join(settings.hs_codes)
    empty_or_failed_requests = 0

    for year in settings.years:
        for reporter_code, reporter_name in settings.reporters.items():
            logger.info("comtrade_request_start reporter=%s year=%s", reporter_name, year)
            try:
                df = comtradeapicall.getFinalData(
                    subscription_key=settings.comtrade_api_key,
                    typeCode="C",
                    freqCode="A",
                    clCode="HS",
                    period=str(year),
                    reporterCode=reporter_code,
                    cmdCode=hs_codes,
                    flowCode="X",
                    partnerCode=None,
                    partner2Code=None,
                    customsCode=None,
                    motCode=None,
                    maxRecords=100000,
                    format_output="JSON",
                    aggregateBy=None,
                    breakdownMode="classic",
                    countOnly=None,
                    includeDesc=True,
                )
            except Exception as exc:  # comtradeapicall raises several client-specific exceptions.
                logger.warning("comtrade_request_failed reporter=%s year=%s error=%s", reporter_name, year, exc)
                empty_or_failed_requests += 1
                if (
                    settings.use_existing_outputs_on_failure
                    and not frames
                    and empty_or_failed_requests >= settings.max_empty_comtrade_requests_before_fallback
                ):
                    raise TradeflowDownloadError(
                        f"No Comtrade rows after {empty_or_failed_requests} requests; using existing output fallback."
                    ) from exc
                continue

            if df is not None and not df.empty:
                frames.append(df)
                empty_or_failed_requests = 0
                logger.info("comtrade_request_complete reporter=%s year=%s rows=%s", reporter_name, year, len(df))
            else:
                logger.warning("comtrade_no_data reporter=%s year=%s", reporter_name, year)
                empty_or_failed_requests += 1
                if (
                    settings.use_existing_outputs_on_failure
                    and not frames
                    and empty_or_failed_requests >= settings.max_empty_comtrade_requests_before_fallback
                ):
                    raise TradeflowDownloadError(
                        f"No Comtrade rows after {empty_or_failed_requests} requests; using existing output fallback."
                    )

            if settings.comtrade_sleep_seconds:
                time.sleep(settings.comtrade_sleep_seconds)

    if not frames:
        raise TradeflowDownloadError("No Comtrade rows returned.")

    raw_df = pd.concat(frames, ignore_index=True)
    raw_df["source"] = "UN Comtrade"
    return raw_df


def _eurostat_dimension_lookup(data: dict[str, Any], dimension_id: str) -> tuple[dict[int, str], dict[str, str]]:
    """Return index-to-code and code-to-label lookups for an SDMX-JSON dimension."""
    category = data.get("dimension", {}).get(dimension_id, {}).get("category", {})
    index_by_code = category.get("index", {})
    labels_by_code = category.get("label", {})
    code_by_index = {idx: code for code, idx in index_by_code.items()}
    return code_by_index, labels_by_code


def _decode_sdmx_position(flat_index: str, sizes: list[int]) -> list[int]:
    """Decode Eurostat flat value index into per-dimension positions."""
    value = int(flat_index)
    positions = []
    for size in reversed(sizes):
        positions.append(value % size)
        value //= size
    return list(reversed(positions))


def fetch_eurostat_bilateral(
    settings: TradeflowSettings,
    reporter: str,
    cn8_code: str,
    year: int,
    logger: logging.Logger,
) -> list[dict[str, object]]:
    """Fetch one reporter + one CN8 code + one year from Eurostat COMEXT."""
    url = f"{settings.eurostat_base_url}/{settings.eurostat_dataset}"
    params = {
        "freq": "A",
        "reporter": reporter,
        "product": cn8_code,
        "flow": "2",
        "time": str(year),
        "lang": "EN",
        "format": "JSON",
    }

    try:
        response = requests.get(url, params=params, timeout=settings.request_timeout_seconds)
        if response.status_code != 200:
            logger.warning("eurostat_request_failed reporter=%s cn8=%s year=%s status=%s", reporter, cn8_code, year, response.status_code)
            return []
        data = response.json()
    except Exception as exc:
        logger.warning("eurostat_request_error reporter=%s cn8=%s year=%s error=%s", reporter, cn8_code, year, exc)
        return []

    dim_ids = data.get("id", [])
    sizes = data.get("size", [])
    values = data.get("value", {})
    if not dim_ids or not sizes or not values:
        return []

    lookups = {dim_id: _eurostat_dimension_lookup(data, dim_id) for dim_id in dim_ids}
    hs4 = cn8_code[:4]
    records_by_key: dict[tuple[object, ...], dict[str, object]] = {}

    for flat_index, value in values.items():
        positions = _decode_sdmx_position(flat_index, sizes)
        decoded: dict[str, dict[str, str | None]] = {}
        measure_hint = ""
        for dim_id, pos in zip(dim_ids, positions):
            code_by_index, labels_by_code = lookups[dim_id]
            code = code_by_index.get(pos)
            label = labels_by_code.get(code, code)
            decoded[dim_id] = {"code": code, "label": label}
            text = f"{code} {label}".upper()
            if any(token in text for token in ["VALUE", "EUR", "QUANTITY", "KG"]):
                measure_hint = text

        partner_code = decoded.get("partner", {}).get("code")
        if partner_code in {None, "WORLD", "EXT_EU27_2020", "INT_EU27_2020"}:
            continue

        key = (
            reporter,
            normalize_country_name(decoded.get("reporter", {}).get("label", reporter)),
            partner_code,
            normalize_country_name(decoded.get("partner", {}).get("label", partner_code)),
            hs4,
            str(year),
        )
        record = records_by_key.setdefault(
            key,
            {
                "source": "Eurostat COMEXT",
                "reporterCode": key[0],
                "reporterDesc": key[1],
                "partnerCode": key[2],
                "partnerDesc": key[3],
                "cmdCode": key[4],
                "cmdDesc": CN8_TO_HS4_DESC.get(hs4, f"CN8 {cn8_code}"),
                "period": key[5],
                "primaryValue": pd.NA,
                "tonnes": pd.NA,
            },
        )

        if "KG" in measure_hint or "QUANTITY" in measure_hint:
            record["tonnes"] = float(value) / 1000
        elif "VALUE" in measure_hint or "EUR" in measure_hint:
            record["primaryValue"] = value
        else:
            record["primaryValue"] = value

    return list(records_by_key.values())


def fetch_eurostat_rows(settings: TradeflowSettings, logger: logging.Logger) -> pd.DataFrame:
    """Fetch Eurostat COMEXT rows for configured reporters, years, and CN8 codes."""
    if not settings.fetch_eurostat:
        logger.info("eurostat_fetch_disabled")
        return pd.DataFrame(
            columns=[
                "source",
                "reporterCode",
                "reporterDesc",
                "partnerCode",
                "partnerDesc",
                "cmdCode",
                "cmdDesc",
                "period",
                "primaryValue",
                "tonnes",
            ]
        )

    records: list[dict[str, object]] = []
    for year in settings.years:
        for reporter in settings.eurostat_reporters:
            for cn8_code in settings.cn8_codes:
                records.extend(fetch_eurostat_bilateral(settings, reporter, cn8_code, year, logger))
                if settings.eurostat_sleep_seconds:
                    time.sleep(settings.eurostat_sleep_seconds)
            logger.info("eurostat_reporter_complete reporter=%s year=%s total_records=%s", reporter, year, len(records))

    return pd.DataFrame(records)
