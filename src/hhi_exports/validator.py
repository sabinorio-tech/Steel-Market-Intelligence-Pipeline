from __future__ import annotations

import logging

import pandas as pd

from .transformer import COUNTRY_COLUMNS, HHI_COLUMNS


class HhiExportValidationError(RuntimeError):
    """Raised when HHI export KPI validation fails."""


def validate_country_exports(country_exports: pd.DataFrame, logger: logging.Logger) -> None:
    failures: list[str] = []
    missing = sorted(set(COUNTRY_COLUMNS) - set(country_exports.columns))
    if missing:
        failures.append(f"missing country columns: {missing}")

    duplicate = country_exports[country_exports.duplicated(["year", "exporter_country"], keep=False)]
    if not duplicate.empty:
        failures.append("duplicate year/exporter rows")
        logger.error("duplicate_country_exports sample=%s", duplicate.head(20).to_dict("records"))

    for column in ["export_kt", "covered_export_total_kt", "market_share_fraction", "market_share_pct", "hhi_contribution"]:
        numeric = pd.to_numeric(country_exports[column], errors="coerce")
        if numeric.isna().any():
            failures.append(f"{column} contains non-numeric values")
        if (numeric < 0).any():
            failures.append(f"{column} contains negative values")

    share_sums = country_exports.groupby("year")["market_share_pct"].sum().round(2)
    bad_share_sums = share_sums[~share_sums.between(99.99, 100.01)]
    if not bad_share_sums.empty:
        failures.append("market shares do not sum to 100% by year")
        logger.error("bad_share_sums rows=%s", bad_share_sums.to_dict())

    if failures:
        raise HhiExportValidationError("; ".join(failures))

    logger.info("country_export_validation_success rows=%s", len(country_exports))


def validate_hhi_by_year(hhi_by_year: pd.DataFrame, logger: logging.Logger) -> None:
    failures: list[str] = []
    missing = sorted(set(HHI_COLUMNS) - set(hhi_by_year.columns))
    if missing:
        failures.append(f"missing HHI columns: {missing}")

    if hhi_by_year["year"].duplicated().any():
        failures.append("duplicate yearly HHI rows")

    hhi = pd.to_numeric(hhi_by_year["hhi"], errors="coerce")
    if hhi.isna().any():
        failures.append("hhi contains non-numeric values")
    if (~hhi.between(0, 10000)).any():
        failures.append("hhi outside 0-10000")

    if failures:
        raise HhiExportValidationError("; ".join(failures))

    logger.info("hhi_validation_success rows=%s", len(hhi_by_year))
