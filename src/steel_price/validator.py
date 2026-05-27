from __future__ import annotations

import logging

import pandas as pd

from .transformer import CURATED_COLUMNS


ALLOWED_PRODUCTS = {"HRC", "HRB", "CRC", "Plate", "Rebar"}
ALLOWED_REGIONS = {"USA", "China", "Western Europe", "World Export"}
STEELONTHENET_COLUMNS = ["date", "product_type", "price_usd_per_tonne", "source"]
STEELORBIS_LIVE_COLUMNS = [
    "observation_date",
    "product_type",
    "region",
    "benchmark",
    "price",
    "currency",
    "source",
    "retrieved_at",
]
HRC_CRC_PRODUCTS = {"HRC", "CRC"}


class ValidationError(RuntimeError):
    """Raised when curated SteelBenchmarker data fails quality checks."""


def _failures_for_nulls(df: pd.DataFrame, columns: list[str]) -> list[str]:
    failures = []
    for column in columns:
        missing_count = int(df[column].isna().sum())
        if missing_count:
            failures.append(f"{column} has {missing_count} missing values")
    return failures


def validate_curated_prices(
    df: pd.DataFrame,
    minimum_rows: int,
    logger: logging.Logger,
) -> None:
    """Validate schema, required fields, allowed values, and row count."""
    failures: list[str] = []

    if list(df.columns) != CURATED_COLUMNS:
        failures.append(f"schema mismatch expected={CURATED_COLUMNS} actual={list(df.columns)}")

    if len(df) <= minimum_rows:
        failures.append(f"extracted rows {len(df)} is not greater than minimum threshold {minimum_rows}")

    if not df.empty:
        failures.extend(_failures_for_nulls(df, ["date", "region", "product"]))

        price_numeric = pd.to_numeric(df["price_amount"], errors="coerce")
        invalid_price_count = int(price_numeric.isna().sum())
        if invalid_price_count:
            failures.append(f"price_amount has {invalid_price_count} non-numeric or missing values")

        normalized_price_numeric = pd.to_numeric(df["price_amount_per_metric_tonne"], errors="coerce")
        invalid_normalized_price_count = int(normalized_price_numeric.isna().sum())
        if invalid_normalized_price_count:
            failures.append(
                "price_amount_per_metric_tonne has "
                f"{invalid_normalized_price_count} non-numeric or missing values"
            )

        eur_price_numeric = pd.to_numeric(df["price_amount_eur_per_metric_tonne"], errors="coerce")
        invalid_eur_price_count = int(eur_price_numeric.isna().sum())
        if invalid_eur_price_count:
            failures.append(
                "price_amount_eur_per_metric_tonne has "
                f"{invalid_eur_price_count} non-numeric or missing values"
            )

        invalid_products = sorted(set(df["product"].dropna()) - ALLOWED_PRODUCTS)
        if invalid_products:
            failures.append(f"unexpected products found: {invalid_products}")

        invalid_regions = sorted(set(df["region"].dropna()) - ALLOWED_REGIONS)
        if invalid_regions:
            failures.append(f"unexpected regions found: {invalid_regions}")

        non_positive_count = int((price_numeric <= 0).sum())
        if non_positive_count:
            failures.append(f"price_amount has {non_positive_count} non-positive values")

        duplicate_key = ["date", "region", "product", "basis", "unit_label", "source"]
        duplicate_count = int(df.duplicated(duplicate_key).sum())
        if duplicate_count:
            failures.append(f"duplicate curated price rows found: {duplicate_count}")

    if failures:
        for failure in failures:
            logger.error("validation_failure detail=%s", failure)
        raise ValidationError("; ".join(failures))

    logger.info(
        "validation_success rows=%s products=%s regions=%s",
        len(df),
        sorted(df["product"].unique()),
        sorted(df["region"].unique()),
    )


def validate_steelonthenet_prices(df: pd.DataFrame, logger: logging.Logger) -> None:
    """Validate normalized monthly HRC/CRC prices from SteelOnTheNet."""
    failures: list[str] = []

    if list(df.columns) != STEELONTHENET_COLUMNS:
        failures.append(f"schema mismatch expected={STEELONTHENET_COLUMNS} actual={list(df.columns)}")

    if df.empty:
        failures.append("SteelOnTheNet dataset is empty")
    else:
        failures.extend(_failures_for_nulls(df, ["date", "product_type", "source"]))

        dates = pd.to_datetime(df["date"], errors="coerce")
        invalid_date_count = int(dates.isna().sum())
        if invalid_date_count:
            failures.append(f"date has {invalid_date_count} invalid values")

        invalid_products = sorted(set(df["product_type"].dropna()) - HRC_CRC_PRODUCTS)
        if invalid_products:
            failures.append(f"unexpected SteelOnTheNet products found: {invalid_products}")

        prices = pd.to_numeric(df["price_usd_per_tonne"], errors="coerce")
        invalid_price_count = int(prices.isna().sum())
        if invalid_price_count:
            failures.append(f"price_usd_per_tonne has {invalid_price_count} invalid values")

        non_positive_count = int((prices <= 0).sum())
        if non_positive_count:
            failures.append(f"price_usd_per_tonne has {non_positive_count} non-positive values")

        duplicate_count = int(df.duplicated(["date", "product_type", "source"]).sum())
        if duplicate_count:
            failures.append(f"duplicate SteelOnTheNet rows found: {duplicate_count}")

    if failures:
        for failure in failures:
            logger.error("steelonthenet_validation_failure detail=%s", failure)
        raise ValidationError("; ".join(failures))

    logger.info(
        "steelonthenet_validation_success rows=%s products=%s",
        len(df),
        sorted(df["product_type"].unique()),
    )


def validate_steelorbis_live_prices(df: pd.DataFrame, logger: logging.Logger) -> None:
    """Validate normalized daily SteelOrbis live/recent price observations."""
    failures: list[str] = []

    if list(df.columns) != STEELORBIS_LIVE_COLUMNS:
        failures.append(f"schema mismatch expected={STEELORBIS_LIVE_COLUMNS} actual={list(df.columns)}")

    if df.empty:
        failures.append("SteelOrbis live dataset is empty")
    else:
        required = [
            "observation_date",
            "product_type",
            "region",
            "benchmark",
            "price",
            "currency",
            "source",
            "retrieved_at",
        ]
        failures.extend(_failures_for_nulls(df, required))

        dates = pd.to_datetime(df["observation_date"], errors="coerce")
        invalid_date_count = int(dates.isna().sum())
        if invalid_date_count:
            failures.append(f"observation_date has {invalid_date_count} invalid values")

        invalid_products = sorted(set(df["product_type"].dropna()) - HRC_CRC_PRODUCTS)
        if invalid_products:
            failures.append(f"unexpected SteelOrbis products found: {invalid_products}")

        prices = pd.to_numeric(df["price"], errors="coerce")
        invalid_price_count = int(prices.isna().sum())
        if invalid_price_count:
            failures.append(f"price has {invalid_price_count} invalid values")

        non_positive_count = int((prices <= 0).sum())
        if non_positive_count:
            failures.append(f"price has {non_positive_count} non-positive values")

        duplicate_key = ["observation_date", "product_type", "region", "benchmark", "source"]
        duplicate_count = int(df.duplicated(duplicate_key).sum())
        if duplicate_count:
            failures.append(f"duplicate SteelOrbis live rows found: {duplicate_count}")

    if failures:
        for failure in failures:
            logger.error("steelorbis_validation_failure detail=%s", failure)
        raise ValidationError("; ".join(failures))

    logger.info(
        "steelorbis_validation_success rows=%s products=%s regions=%s",
        len(df),
        sorted(df["product_type"].unique()),
        sorted(df["region"].unique()),
    )
