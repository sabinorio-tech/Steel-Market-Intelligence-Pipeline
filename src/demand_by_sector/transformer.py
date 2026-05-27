from __future__ import annotations

import pandas as pd


RAW_COLUMNS = ["year", "sector", "share_pct"]
PROCESSED_COLUMNS = [
    "year",
    "sector",
    "share_pct",
    "share_fraction",
    "source",
    "source_file",
    "source_page",
]


def normalize_sector_dataset(df: pd.DataFrame, source_name: str) -> pd.DataFrame:
    """Normalize extracted or fallback sector rows into the final fact schema."""
    normalized = df.copy()
    for column, value in {
        "source": source_name,
        "source_file": pd.NA,
        "source_page": pd.NA,
    }.items():
        if column not in normalized.columns:
            normalized[column] = value

    normalized["year"] = pd.to_numeric(normalized["year"], errors="coerce").astype("Int64")
    normalized["share_pct"] = pd.to_numeric(normalized["share_pct"], errors="coerce")
    normalized["share_fraction"] = normalized["share_pct"] / 100
    normalized["sector"] = normalized["sector"].astype(str).str.strip()

    return normalized.sort_values(["year", "sector"]).reset_index(drop=True)[PROCESSED_COLUMNS]


def build_raw_export(df: pd.DataFrame) -> pd.DataFrame:
    """Keep the legacy raw CSV shape used by the original notebook."""
    return df[RAW_COLUMNS].copy()

