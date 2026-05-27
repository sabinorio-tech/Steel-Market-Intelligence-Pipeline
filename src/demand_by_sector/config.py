from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


try:
    from dotenv import load_dotenv
except ModuleNotFoundError:
    load_dotenv = None


DEFAULT_YEARS = (2022, 2023, 2024, 2025)
DEFAULT_SECTORS = (
    "Building and infrastructure",
    "Electrical equipment",
    "Other transport",
    "Metal products",
    "Domestic appliances",
    "Automotive",
    "Mechanical equipment",
)


@dataclass(frozen=True)
class DemandBySectorSettings:
    pdf_dir: Path
    years: tuple[int, ...]
    sectors: tuple[str, ...]
    raw_output_path: Path
    processed_output_path: Path
    source_name: str
    log_path: Path
    page_url_template: str
    force_download: bool = False
    request_timeout_seconds: int = 30
    request_retries: int = 3
    use_existing_raw_fallback: bool = True


def _parse_years(value: str | None) -> tuple[int, ...]:
    if not value:
        return DEFAULT_YEARS
    return tuple(int(year.strip()) for year in value.split(",") if year.strip())


def _parse_sectors(value: str | None) -> tuple[str, ...]:
    if not value:
        return DEFAULT_SECTORS
    return tuple(sector.strip() for sector in value.split("|") if sector.strip())


def load_settings(env_path: Path | str = ".env") -> DemandBySectorSettings:
    """Load demand-by-sector settings from .env/environment variables."""
    if load_dotenv is not None:
        load_dotenv(env_path)

    return DemandBySectorSettings(
        pdf_dir=Path(os.getenv("DEMAND_BY_SECTOR_PDF_DIR", "data/raw/worldsteel")),
        years=_parse_years(os.getenv("DEMAND_BY_SECTOR_YEARS")),
        sectors=_parse_sectors(os.getenv("DEMAND_BY_SECTOR_SECTORS")),
        raw_output_path=Path(os.getenv("DEMAND_BY_SECTOR_RAW_OUTPUT_PATH", "data/raw/steel_use_by_sector.csv")),
        processed_output_path=Path(
            os.getenv("DEMAND_BY_SECTOR_OUTPUT_PATH", "data/processed/demand_by_sector/fact_steel_demand_by_sector.csv")
        ),
        source_name=os.getenv("DEMAND_BY_SECTOR_SOURCE_NAME", "World Steel Association annual report PDF"),
        log_path=Path(os.getenv("DEMAND_BY_SECTOR_LOG_PATH", "logs/demand_by_sector.log")),
        page_url_template=os.getenv(
            "DEMAND_BY_SECTOR_PAGE_URL_TEMPLATE",
            "https://worldsteel.org/data/world-steel-in-figures/world-steel-in-figures-{year}/",
        ),
        force_download=os.getenv("DEMAND_BY_SECTOR_FORCE_DOWNLOAD", "false").lower() in {"1", "true", "yes"},
        request_timeout_seconds=int(os.getenv("DEMAND_BY_SECTOR_REQUEST_TIMEOUT_SECONDS", "30")),
        request_retries=int(os.getenv("DEMAND_BY_SECTOR_REQUEST_RETRIES", "3")),
        use_existing_raw_fallback=os.getenv("DEMAND_BY_SECTOR_USE_RAW_FALLBACK", "true").lower()
        in {"1", "true", "yes"},
    )
