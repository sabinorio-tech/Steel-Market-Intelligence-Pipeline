from __future__ import annotations

import logging

import pandas as pd


class ExportVolumeValidationError(RuntimeError):
    """Raised when export volume KPI validation fails."""


def _expected_grid(countries: list[str], years: tuple[int, ...]) -> pd.MultiIndex:
    return pd.MultiIndex.from_product([countries, years], names=["country", "year"])


def validate_raw_rows(
    raw_df: pd.DataFrame,
    diagnostics_df: pd.DataFrame,
    reporters: dict[str, str],
    years: tuple[int, ...],
    hs_codes: tuple[str, ...],
    logger: logging.Logger,
) -> None:
    """Validate raw scoped Comtrade responses before transformation."""
    failures: list[str] = []
    countries = list(reporters.values())

    actual_grid = pd.MultiIndex.from_frame(
        raw_df[["expected_country", "expected_year"]]
        .drop_duplicates()
        .rename(columns={"expected_country": "country", "expected_year": "year"})
    )
    missing_grid = _expected_grid(countries, years).difference(actual_grid).to_frame(index=False)
    if not missing_grid.empty:
        logger.warning("missing_country_year_raw rows=%s", missing_grid.to_dict("records"))

    truncated = diagnostics_df[diagnostics_df["looks_truncated"] == True]  # noqa: E712
    if not truncated.empty:
        failures.append("one or more Comtrade responses look truncated")
        logger.error("truncated_responses rows=%s", truncated.to_dict("records"))

    code_coverage = (
        raw_df.assign(cmdCode=raw_df["cmdCode"].astype(str))
        .groupby(["expected_country", "expected_year"])["cmdCode"]
        .agg(lambda values: sorted(set(values)))
        .reset_index(name="returned_codes")
    )
    expected_codes = set(hs_codes)
    code_coverage["missing_codes"] = code_coverage["returned_codes"].apply(
        lambda codes: sorted(expected_codes - set(codes))
    )
    missing_codes = code_coverage[code_coverage["missing_codes"].str.len() > 0]
    if not missing_codes.empty:
        logger.warning("missing_hs_codes rows=%s", missing_codes.to_dict("records"))

    non_world = raw_df[raw_df["partnerCode"].astype(str) != "0"]
    if not non_world.empty:
        failures.append("non-world partner rows returned")
        logger.error(
            "non_world_partner rows=%s",
            non_world[["expected_country", "expected_year", "partnerCode", "partnerDesc"]]
            .drop_duplicates()
            .to_dict("records"),
        )

    non_exports = raw_df[raw_df["flowCode"].astype(str) != "X"]
    if not non_exports.empty:
        failures.append("non-export flow rows returned")
        logger.error("non_export_flow rows=%s", non_exports.to_dict("records"))

    net_weight = pd.to_numeric(raw_df["netWgt"], errors="coerce")
    missing_net_weight = raw_df[net_weight.isna()]
    if not missing_net_weight.empty:
        logger.warning(
            "missing_net_weight rows=%s",
            missing_net_weight[
                ["expected_country", "expected_year", "cmdCode", "qtyUnitAbbr", "qty", "netWgt"]
            ].to_dict("records"),
        )

    if failures:
        raise ExportVolumeValidationError("; ".join(failures))

    logger.info("raw_validation_success rows=%s", len(raw_df))


def validate_detail_kpi(
    detail_df: pd.DataFrame,
    reporters: dict[str, str],
    years: tuple[int, ...],
    logger: logging.Logger,
) -> None:
    """Validate final detailed KPI table."""
    failures: list[str] = []
    countries = list(reporters.values())

    expected_rows = len(countries) * len(years)
    if len(detail_df) != expected_rows:
        logger.warning("expected_detail_rows expected=%s actual=%s", expected_rows, len(detail_df))

    duplicates = detail_df[detail_df.duplicated(["country", "year"], keep=False)]
    if not duplicates.empty:
        failures.append("duplicate country-year rows")
        logger.error("duplicate_country_year rows=%s", duplicates.to_dict("records"))

    actual_grid = pd.MultiIndex.from_frame(detail_df[["country", "year"]].drop_duplicates())
    missing_grid = _expected_grid(countries, years).difference(actual_grid).to_frame(index=False)
    if not missing_grid.empty:
        logger.warning("missing_country_year_detail rows=%s", missing_grid.to_dict("records"))

    for column in ["export_volume_kt", "cohort_total_kt", "market_share_pct"]:
        numeric = pd.to_numeric(detail_df[column], errors="coerce")
        if numeric.isna().any():
            failures.append(f"{column} contains non-numeric values")

    if (pd.to_numeric(detail_df["export_volume_kt"], errors="coerce") < 0).any():
        failures.append("export_volume_kt contains negative values")

    share = pd.to_numeric(detail_df["market_share_pct"], errors="coerce")
    if (~share.between(0, 100)).any():
        failures.append("market_share_pct outside 0-100")

    first_year = min(years)
    yoy = pd.to_numeric(detail_df["yoy_growth_pct"], errors="coerce")
    first_country_year = detail_df.groupby("country")["year"].transform("min")
    unexpected_yoy_null = detail_df[(detail_df["year"] != first_country_year) & yoy.isna()]
    if not unexpected_yoy_null.empty:
        failures.append("yoy_growth_pct is null after first year")
        logger.error("unexpected_yoy_null rows=%s", unexpected_yoy_null.to_dict("records"))

    first_year_yoy = detail_df[detail_df["year"] == first_year]["yoy_growth_pct"]
    if first_year_yoy.notna().any():
        failures.append("yoy_growth_pct should be null for first year")

    share_sums = detail_df.groupby("year")["market_share_pct"].sum()
    bad_share_sums = share_sums[(share_sums - 100).abs() > 0.05]
    if not bad_share_sums.empty:
        failures.append("yearly market shares do not sum approximately to 100")
        logger.error("bad_share_sums rows=%s", bad_share_sums.to_dict())

    if failures:
        for failure in failures:
            logger.error("detail_validation_failure detail=%s", failure)
        raise ExportVolumeValidationError("; ".join(failures))

    logger.info("detail_validation_success rows=%s", len(detail_df))
