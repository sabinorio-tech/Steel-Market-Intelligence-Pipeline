from __future__ import annotations

import logging

import pandas as pd

from .transformer import PROCESSED_COLUMNS


class DemandBySectorValidationError(RuntimeError):
    """Raised when demand-by-sector KPI validation fails."""


def validate_sector_dataset(
    df: pd.DataFrame,
    expected_years: tuple[int, ...],
    expected_sectors: tuple[str, ...],
    logger: logging.Logger,
) -> None:
    failures: list[str] = []

    missing = sorted(set(PROCESSED_COLUMNS) - set(df.columns))
    if missing:
        failures.append(f"missing columns: {missing}")

    if df.empty:
        failures.append("dataset is empty")

    duplicate = df[df.duplicated(["year", "sector"], keep=False)]
    if not duplicate.empty:
        failures.append("duplicate year/sector rows")
        logger.error("duplicate_sector_rows sample=%s", duplicate.head(20).to_dict("records"))

    year_values = set(pd.to_numeric(df["year"], errors="coerce").dropna().astype(int))
    missing_years = sorted(set(expected_years) - year_values)
    if missing_years:
        logger.warning("missing_configured_years years=%s", missing_years)

    sector_counts = df.groupby("year")["sector"].nunique()
    bad_counts = sector_counts[sector_counts != len(expected_sectors)]
    if not bad_counts.empty:
        failures.append(f"unexpected sector count by year: {bad_counts.to_dict()}")

    expected_sector_set = set(expected_sectors)
    for year, year_df in df.groupby("year"):
        missing_sectors = sorted(expected_sector_set - set(year_df["sector"]))
        if missing_sectors:
            failures.append(f"{year} missing sectors: {missing_sectors}")

    share_pct = pd.to_numeric(df["share_pct"], errors="coerce")
    if share_pct.isna().any():
        failures.append("share_pct contains non-numeric values")
    if (~share_pct.between(0, 100)).any():
        failures.append("share_pct outside 0-100")

    share_sums = df.groupby("year")["share_pct"].sum().round(4)
    bad_sums = share_sums[~share_sums.between(99.9, 100.1)]
    if not bad_sums.empty:
        failures.append(f"sector shares do not sum to 100%: {bad_sums.to_dict()}")

    if failures:
        raise DemandBySectorValidationError("; ".join(failures))

    logger.info("sector_validation_success rows=%s years=%s", len(df), sorted(year_values))

