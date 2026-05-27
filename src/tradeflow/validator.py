from __future__ import annotations

import logging

import pandas as pd

from .transformer import ALLOWED_SOURCES, FINAL_COLUMNS


class TradeflowValidationError(RuntimeError):
    """Raised when tradeflow KPI validation fails."""


def validate_tradeflow_kpi(df: pd.DataFrame, logger: logging.Logger) -> None:
    """Validate final tradeflow KPI shape and core math."""
    failures: list[str] = []
    missing = sorted(set(FINAL_COLUMNS) - set(df.columns))
    if missing:
        failures.append(f"missing final columns: {missing}")

    invalid_sources = sorted(set(df["source"].dropna()) - ALLOWED_SOURCES) if "source" in df.columns else []
    if invalid_sources:
        failures.append(f"unexpected sources: {invalid_sources}")

    duplicate_keys = ["source", "exporter_country", "destination_country", "year", "cmdCode"]
    duplicates = df[df.duplicated(duplicate_keys, keep=False)]
    if not duplicates.empty:
        failures.append("duplicate KPI grain rows")
        logger.error("duplicate_tradeflow_rows sample=%s", duplicates.head(20).to_dict("records"))

    for column in ["total_tonnes", "total_kt", "total_value_usd", "market_share_pct"]:
        numeric = pd.to_numeric(df[column], errors="coerce")
        if column != "market_share_pct" and numeric.isna().any():
            failures.append(f"{column} contains non-numeric values")
        if column in {"total_tonnes", "total_kt"} and (numeric < 0).any():
            failures.append(f"{column} contains negative values")

    kt_delta = (pd.to_numeric(df["total_kt"], errors="coerce") - pd.to_numeric(df["total_tonnes"], errors="coerce") / 1000).abs()
    if (kt_delta > 0.000001).any():
        failures.append("total_kt is not total_tonnes / 1000")

    share = pd.to_numeric(df["market_share_pct"], errors="coerce")
    non_null_share = share.dropna()
    if (~non_null_share.between(0, 100)).any():
        failures.append("market_share_pct outside 0-100")

    share_sums = (
        df.assign(market_share_pct=share)
        .dropna(subset=["market_share_pct"])
        .groupby(["source", "destination_country", "year", "cmdCode"])["market_share_pct"]
        .sum()
    )
    bad_share_sums = share_sums[(share_sums - 100).abs() > 1.0]
    if not bad_share_sums.empty:
        failures.append("market shares do not sum approximately to 100 for some destination/year/HS groups")
        logger.error("bad_share_sums sample=%s", bad_share_sums.head(20).to_dict())

    if failures:
        for failure in failures:
            logger.error("tradeflow_validation_failure detail=%s", failure)
        raise TradeflowValidationError("; ".join(failures))

    logger.info("tradeflow_validation_success rows=%s sources=%s", len(df), df["source"].value_counts().to_dict())
