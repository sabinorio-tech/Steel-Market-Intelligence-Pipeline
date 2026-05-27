from __future__ import annotations

import pandas as pd


CURATED_COLUMNS = [
    "date",
    "region",
    "product",
    "product_category",
    "basis",
    "currency",
    "unit_mass",
    "unit_label",
    "price_amount",
    "abs_change_amount",
    "pct_change",
    "normalized_unit_mass",
    "normalized_unit_label",
    "price_amount_per_metric_tonne",
    "abs_change_amount_per_metric_tonne",
    "usd_to_eur_rate",
    "price_amount_eur_per_metric_tonne",
    "abs_change_amount_eur_per_metric_tonne",
    "hsla_premium_eur_per_tonne",
    "estimated_hsla_price_eur_per_metric_tonne",
    "source",
    "source_page",
    "source_row_index",
    "source_file",
]


UNIT_MASS_BY_LABEL = {
    "USD per Metric Tonne": "Metric Tonne",
    "USD per Net Ton": "Net Ton",
    "USD per Gross Ton": "Gross Ton",
}


METRIC_TONNES_PER_UNIT = {
    "Metric Tonne": 1.0,
    "Net Ton": 0.90718474,
    "Gross Ton": 1.0160469088,
}


ROUND_2_COLUMNS = [
    "price_amount",
    "abs_change_amount",
    "pct_change",
    "price_amount_per_metric_tonne",
    "abs_change_amount_per_metric_tonne",
    "price_amount_eur_per_metric_tonne",
    "abs_change_amount_eur_per_metric_tonne",
    "hsla_premium_eur_per_tonne",
    "estimated_hsla_price_eur_per_metric_tonne",
]


STEELONTHENET_CURATED_DEFAULTS = {
    "region": "World Export",
    "product_category": "Finished Steel",
    "basis": "Global average FOB export",
    "currency": "USD",
    "unit_label": "USD per Metric Tonne",
    "abs_change_amount": None,
    "pct_change": None,
    "source_page": None,
    "source_row_index": None,
    "source_file": "steelonthenet_world_steel_prices_html_table",
}


def transform_to_curated_schema(
    raw_df: pd.DataFrame,
    usd_to_eur_rate: float,
    hsla_premium_eur_per_tonne: float,
) -> pd.DataFrame:
    """Clean and normalize extracted rows into the analyst-ready fact schema."""
    df = raw_df.copy()
    if df.empty:
        return pd.DataFrame(columns=CURATED_COLUMNS)

    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    df["currency"] = df.get("currency", "USD")
    df["unit_mass"] = df["unit_label"].map(UNIT_MASS_BY_LABEL)

    for column in ["price_amount", "abs_change_amount", "pct_change", "source_page", "source_row_index"]:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    unit_factor = df["unit_mass"].map(METRIC_TONNES_PER_UNIT)
    df["normalized_unit_mass"] = "Metric Tonne"
    df["normalized_unit_label"] = df["currency"].astype(str) + " per Metric Tonne"
    df["price_amount_per_metric_tonne"] = df["price_amount"] / unit_factor
    df["abs_change_amount_per_metric_tonne"] = df["abs_change_amount"] / unit_factor
    df["usd_to_eur_rate"] = usd_to_eur_rate
    df["price_amount_eur_per_metric_tonne"] = df["price_amount_per_metric_tonne"] * usd_to_eur_rate
    df["abs_change_amount_eur_per_metric_tonne"] = (
        df["abs_change_amount_per_metric_tonne"] * usd_to_eur_rate
    )
    df["hsla_premium_eur_per_tonne"] = hsla_premium_eur_per_tonne
    df["estimated_hsla_price_eur_per_metric_tonne"] = (
        df["price_amount_eur_per_metric_tonne"] + hsla_premium_eur_per_tonne
    )
    df[ROUND_2_COLUMNS] = df[ROUND_2_COLUMNS].round(2)

    df = df[CURATED_COLUMNS]
    return df.sort_values(
        ["date", "region", "basis", "product", "unit_label"],
        kind="mergesort",
    ).reset_index(drop=True)


def transform_steelonthenet_to_curated_schema(
    monthly_df: pd.DataFrame,
    usd_to_eur_rate: float,
    hsla_premium_eur_per_tonne: float,
) -> pd.DataFrame:
    """Map monthly SteelOnTheNet HRC/CRC benchmarks into the existing fact schema."""
    if monthly_df.empty:
        return pd.DataFrame(columns=CURATED_COLUMNS)

    df = monthly_df.rename(
        columns={
            "product_type": "product",
            "price_usd_per_tonne": "price_amount",
        }
    ).copy()
    for column, value in STEELONTHENET_CURATED_DEFAULTS.items():
        df[column] = value

    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    df["unit_mass"] = "Metric Tonne"
    df["normalized_unit_mass"] = "Metric Tonne"
    df["normalized_unit_label"] = "USD per Metric Tonne"
    df["price_amount_per_metric_tonne"] = df["price_amount"]
    df["abs_change_amount_per_metric_tonne"] = None
    df["usd_to_eur_rate"] = usd_to_eur_rate
    df["price_amount_eur_per_metric_tonne"] = df["price_amount"] * usd_to_eur_rate
    df["abs_change_amount_eur_per_metric_tonne"] = None
    df["hsla_premium_eur_per_tonne"] = hsla_premium_eur_per_tonne
    df["estimated_hsla_price_eur_per_metric_tonne"] = (
        df["price_amount_eur_per_metric_tonne"] + hsla_premium_eur_per_tonne
    )

    for column in ROUND_2_COLUMNS:
        df[column] = pd.to_numeric(df[column], errors="coerce").round(2)

    return (
        df[CURATED_COLUMNS]
        .sort_values(["date", "product", "source"], kind="mergesort")
        .reset_index(drop=True)
    )
