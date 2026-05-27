from __future__ import annotations

import logging

import pandas as pd


DETAIL_COLUMNS = [
    "country",
    "year",
    "export_volume_kt",
    "cohort_total_kt",
    "market_share_pct",
    "yoy_growth_pct",
]


def transform_export_volume(
    raw_df: pd.DataFrame,
    years: tuple[int, ...],
    logger: logging.Logger,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Transform raw Comtrade rows into detailed and share-change KPI tables."""
    required = {"expected_country", "expected_year", "cmdCode", "netWgt", "qty", "qtyUnitAbbr"}
    missing = sorted(required - set(raw_df.columns))
    if missing:
        raise ValueError(f"Raw Comtrade data missing required columns: {missing}")

    steel_df = raw_df[list(required)].copy()
    steel_df = steel_df.rename(
        columns={
            "expected_country": "country",
            "expected_year": "year",
            "cmdCode": "hs_code",
            "netWgt": "net_weight_kg",
            "qtyUnitAbbr": "qty_unit",
        }
    )
    steel_df["year"] = steel_df["year"].astype(int)
    steel_df = steel_df[steel_df["year"].isin(years)].copy()
    steel_df["net_weight_kg"] = pd.to_numeric(steel_df["net_weight_kg"], errors="coerce")
    steel_df["qty"] = pd.to_numeric(steel_df["qty"], errors="coerce")

    use_qty_fallback = (
        steel_df["net_weight_kg"].isna()
        & steel_df["qty_unit"].eq("kg")
        & steel_df["qty"].notna()
    )
    if use_qty_fallback.any():
        logger.warning("using_qty_fallback rows=%s", int(use_qty_fallback.sum()))
        steel_df.loc[use_qty_fallback, "net_weight_kg"] = steel_df.loc[use_qty_fallback, "qty"]

    still_missing = steel_df["net_weight_kg"].isna()
    if still_missing.any():
        logger.warning(
            "missing_weight_treated_as_zero rows=%s details=%s",
            int(still_missing.sum()),
            steel_df.loc[still_missing, ["country", "year", "hs_code", "qty_unit"]].to_dict("records"),
        )
        steel_df["net_weight_kg"] = steel_df["net_weight_kg"].fillna(0)

    unsupported_units = steel_df["qty_unit"].eq("N/A")
    if unsupported_units.any():
        logger.warning(
            "dropping_unsupported_quantity_unit rows=%s unit=N/A",
            int(unsupported_units.sum()),
        )
        steel_df = steel_df[~unsupported_units].copy()

    detail = (
        steel_df.groupby(["country", "year"], as_index=False)["net_weight_kg"]
        .sum()
        .assign(export_volume_kt=lambda df: (df["net_weight_kg"] / 1_000_000).round(3))
        .drop(columns=["net_weight_kg"])
        .sort_values(["country", "year"])
        .reset_index(drop=True)
    )
    detail["cohort_total_kt"] = detail.groupby("year")["export_volume_kt"].transform("sum").round(3)
    detail["market_share_pct"] = (detail["export_volume_kt"] / detail["cohort_total_kt"] * 100).round(2)
    detail["yoy_growth_pct"] = (
        detail.sort_values(["country", "year"])
        .groupby("country")["export_volume_kt"]
        .pct_change()
        .mul(100)
        .round(2)
    )
    detail = detail[DETAIL_COLUMNS]

    first_year = min(years)
    last_year = max(years)
    first = detail[detail["year"] == first_year][["country", "market_share_pct"]].rename(
        columns={"market_share_pct": f"share_{first_year}"}
    )
    last = detail[detail["year"] == last_year][["country", "market_share_pct"]].rename(
        columns={"market_share_pct": f"share_{last_year}"}
    )
    summary = (
        first.merge(last, on="country", how="inner")
        .assign(change_pp=lambda df: (df[f"share_{last_year}"] - df[f"share_{first_year}"]).round(2))
        .sort_values("change_pp", ascending=False)
        .reset_index(drop=True)
    )

    return detail, summary
