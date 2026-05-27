from __future__ import annotations

import pandas as pd


COUNTRY_COLUMNS = [
    "year",
    "rank",
    "exporter_country",
    "export_kt",
    "covered_export_total_kt",
    "market_share_fraction",
    "market_share_pct",
    "hhi_contribution",
    "hs_codes_count",
]

HHI_COLUMNS = [
    "year",
    "exporter_count",
    "covered_export_total_kt",
    "hhi",
    "concentration_band",
    "source",
]


def concentration_band(hhi: float) -> str:
    """Common HHI interpretation thresholds on the 0-10,000 scale."""
    if hhi < 1500:
        return "Unconcentrated"
    if hhi < 2500:
        return "Moderately concentrated"
    return "Highly concentrated"


def build_country_export_shares(export_volume: pd.DataFrame) -> pd.DataFrame:
    """Calculate exporter market share and HHI contribution from export-volume KPI rows."""
    required = {"country", "year", "export_volume_kt"}
    missing = sorted(required - set(export_volume.columns))
    if missing:
        raise ValueError(f"Export volume file missing required columns: {missing}")

    country_exports = export_volume[list(required)].copy()
    country_exports = country_exports.rename(
        columns={
            "country": "exporter_country",
            "export_volume_kt": "export_kt",
        }
    )
    country_exports["year"] = country_exports["year"].astype(int)
    country_exports["export_kt"] = pd.to_numeric(country_exports["export_kt"], errors="coerce").fillna(0)
    country_exports = country_exports[country_exports["export_kt"] > 0]

    country_exports["covered_export_total_kt"] = country_exports.groupby("year")["export_kt"].transform("sum")
    country_exports["market_share_fraction"] = (
        country_exports["export_kt"] / country_exports["covered_export_total_kt"]
    )
    country_exports["market_share_pct"] = (country_exports["market_share_fraction"] * 100).round(4)
    country_exports["hhi_contribution"] = (country_exports["market_share_fraction"] ** 2 * 10000).round(4)
    country_exports["hs_codes_count"] = pd.NA
    country_exports = country_exports.sort_values(
        ["year", "market_share_fraction"],
        ascending=[True, False],
    ).reset_index(drop=True)
    country_exports["rank"] = (
        country_exports.groupby("year")["market_share_fraction"].rank(method="first", ascending=False).astype(int)
    )
    return country_exports[COUNTRY_COLUMNS]


def build_hhi_by_year(
    country_exports: pd.DataFrame,
    source_label: str = "UN Comtrade via export-volume KPI",
) -> pd.DataFrame:
    """Aggregate country HHI contributions into yearly HHI totals."""
    hhi_by_year = (
        country_exports.groupby("year", as_index=False)
        .agg(
            exporter_count=("exporter_country", "nunique"),
            covered_export_total_kt=("export_kt", "sum"),
            hhi=("hhi_contribution", "sum"),
        )
    )
    hhi_by_year["hhi"] = hhi_by_year["hhi"].round(2)
    hhi_by_year["concentration_band"] = hhi_by_year["hhi"].map(concentration_band)
    hhi_by_year["source"] = source_label
    return hhi_by_year[HHI_COLUMNS]


def build_hhi_contribution_timeline(
    country_exports: pd.DataFrame,
    countries: tuple[str, ...],
) -> pd.DataFrame:
    """Build the notebook-style HHI contribution timeline for selected countries."""
    timeline = country_exports.pivot(
        index="year",
        columns="exporter_country",
        values="hhi_contribution",
    ).fillna(0)
    available_countries = [country for country in countries if country in timeline.columns]
    return timeline[available_countries].round(1).reset_index()
