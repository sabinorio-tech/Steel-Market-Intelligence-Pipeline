from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


try:
    from dotenv import load_dotenv
except ModuleNotFoundError:
    load_dotenv = None


@dataclass(frozen=True)
class HhiExportSettings:
    export_volume_input_path: Path
    country_output_path: Path
    hhi_output_path: Path
    timeline_output_path: Path
    legacy_raw_output_path: Path | None
    log_path: Path
    source_label: str = "UN Comtrade via export-volume KPI"
    timeline_countries: tuple[str, ...] = (
        "China",
        "Japan",
        "South Korea",
        "Germany",
        "Austria",
        "Sweden",
    )


def load_settings(env_path: Path | str = ".env") -> HhiExportSettings:
    """Load HHI export pipeline settings from .env/environment variables."""
    if load_dotenv is not None:
        load_dotenv(env_path)

    write_legacy = os.getenv("HHI_EXPORTS_WRITE_LEGACY_RAW", "false").lower() in {"1", "true", "yes"}
    legacy_path = Path(os.getenv("HHI_EXPORTS_LEGACY_RAW_OUTPUT_PATH", "data/raw/hhi_steel_exports.csv"))

    return HhiExportSettings(
        export_volume_input_path=Path(
            os.getenv(
                "HHI_EXPORTS_EXPORT_VOLUME_INPUT_PATH",
                "data/processed/export_volume/fact_steel_export_volume.csv",
            )
        ),
        country_output_path=Path(
            os.getenv(
                "HHI_EXPORTS_COUNTRY_OUTPUT_PATH",
                "data/processed/hhi_exports/fact_export_market_share_by_country.csv",
            )
        ),
        hhi_output_path=Path(
            os.getenv("HHI_EXPORTS_OUTPUT_PATH", "data/processed/hhi_exports/steel_export_hhi_by_year.csv")
        ),
        timeline_output_path=Path(
            os.getenv(
                "HHI_EXPORTS_TIMELINE_OUTPUT_PATH",
                "data/processed/hhi_exports/hhi_contribution_timeline.csv",
            )
        ),
        legacy_raw_output_path=legacy_path if write_legacy else None,
        log_path=Path(os.getenv("HHI_EXPORTS_LOG_PATH", "logs/hhi_exports.log")),
        source_label=os.getenv("HHI_EXPORTS_SOURCE_LABEL", "UN Comtrade via export-volume KPI"),
        timeline_countries=tuple(
            country.strip()
            for country in os.getenv(
                "HHI_EXPORTS_TIMELINE_COUNTRIES",
                "China,Japan,South Korea,Germany,Austria,Sweden",
            ).split(",")
            if country.strip()
        ),
    )
