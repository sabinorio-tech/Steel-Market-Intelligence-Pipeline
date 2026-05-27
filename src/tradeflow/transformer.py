from __future__ import annotations

import pandas as pd

from .regions import destination_region, normalize_country_name


FINAL_COLUMNS = [
    "source",
    "exporter_country",
    "destination_country",
    "destination_region",
    "year",
    "cmdCode",
    "cmdDesc",
    "total_tonnes",
    "total_kt",
    "total_value_usd",
    "market_share_pct",
]

ALLOWED_SOURCES = {"UN Comtrade", "Eurostat COMEXT"}


def normalize_comtrade(raw_df: pd.DataFrame) -> pd.DataFrame:
    """Normalize raw UN Comtrade rows to the shared tradeflow schema."""
    required = {
        "source",
        "reporterCode",
        "reporterDesc",
        "partnerCode",
        "partnerDesc",
        "cmdCode",
        "cmdDesc",
        "period",
        "primaryValue",
        "netWgt",
    }
    missing = sorted(required - set(raw_df.columns))
    if missing:
        raise ValueError(f"Comtrade data missing required columns: {missing}")

    df = raw_df[list(required)].copy()
    df["tonnes"] = pd.to_numeric(df["netWgt"], errors="coerce") / 1000
    return df.drop(columns=["netWgt"])


def normalize_eurostat(raw_df: pd.DataFrame, columns: pd.Index) -> pd.DataFrame:
    """Align Eurostat rows to the normalized Comtrade columns."""
    df = raw_df.copy()
    for column in columns:
        if column not in df.columns:
            df[column] = pd.NA
    return df[list(columns)]


def build_tradeflow_kpi(comtrade_raw: pd.DataFrame, eurostat_raw: pd.DataFrame | None = None) -> pd.DataFrame:
    """Build final HS-level bilateral tradeflow KPI rows."""
    comtrade_clean = normalize_comtrade(comtrade_raw)
    eurostat_clean = normalize_eurostat(
        eurostat_raw if eurostat_raw is not None else pd.DataFrame(),
        comtrade_clean.columns,
    )
    combined_df = pd.concat([comtrade_clean, eurostat_clean], ignore_index=True)

    combined_df = combined_df[combined_df["source"].isin(ALLOWED_SOURCES)]
    combined_df = combined_df[~combined_df["partnerCode"].isin([0, 896, 899, "WORLD"])]
    combined_df = combined_df[combined_df["reporterCode"] != combined_df["partnerCode"]]
    combined_df["exporter_country"] = combined_df["reporterDesc"].map(normalize_country_name)
    combined_df["destination_country"] = combined_df["partnerDesc"].map(normalize_country_name)
    combined_df["destination_region"] = combined_df["destination_country"].map(destination_region)
    combined_df["year"] = combined_df["period"].astype(str)
    combined_df["primaryValue"] = pd.to_numeric(combined_df["primaryValue"], errors="coerce")
    combined_df["tonnes"] = pd.to_numeric(combined_df["tonnes"], errors="coerce")

    bilateral_agg = (
        combined_df.groupby(
            [
                "source",
                "exporter_country",
                "destination_country",
                "destination_region",
                "year",
                "cmdCode",
                "cmdDesc",
            ],
            dropna=False,
        )
        .agg(
            total_value_usd=("primaryValue", "sum"),
            total_tonnes=("tonnes", "sum"),
        )
        .reset_index()
    )
    bilateral_agg["total_kt"] = bilateral_agg["total_tonnes"] / 1000

    dest_totals = (
        bilateral_agg.groupby(["source", "destination_country", "year", "cmdCode"])["total_tonnes"]
        .sum()
        .rename("dest_total_tonnes")
        .reset_index()
    )
    result = bilateral_agg.merge(
        dest_totals,
        on=["source", "destination_country", "year", "cmdCode"],
        how="left",
    )
    result["market_share_pct"] = (result["total_tonnes"] / result["dest_total_tonnes"] * 100).round(2)
    return result[FINAL_COLUMNS].sort_values("total_tonnes", ascending=False).reset_index(drop=True)
