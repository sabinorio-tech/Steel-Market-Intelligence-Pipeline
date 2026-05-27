from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


try:
    from dotenv import load_dotenv
except ModuleNotFoundError:  # Keeps local execution possible before requirements are installed.
    load_dotenv = None


DEFAULT_HISTORY_URL = "https://steelbenchmarker.com/history.pdf"
DEFAULT_STEELONTHENET_PRICES_URL = "https://www.steelonthenet.com/prices/steel-prices.html"
DEFAULT_STEELORBIS_BASE_URL = "https://www.steelorbis.com"
DEFAULT_RAW_OUTPUT_DIR = Path("data/raw/steelbenchmarker")
DEFAULT_CURATED_OUTPUT_PATH = Path("data/processed/steel_prices/fact_steel_price_levels.csv")
DEFAULT_LIVE_OUTPUT_PATH = Path("data/processed/steel_prices/fact_steel_live_prices.csv")
DEFAULT_LOG_DIR = Path("logs")


@dataclass(frozen=True)
class SteelOrbisReport:
    dpr_report_id: int
    product_type: str
    region: str
    benchmark: str


DEFAULT_STEELORBIS_REPORTS: tuple[SteelOrbisReport, ...] = (
    SteelOrbisReport(13, "HRC", "China", "FOB China"),
    SteelOrbisReport(16, "HRC", "EU", "Ex-works EU"),
    SteelOrbisReport(17, "HRC", "US", "Ex-works US"),
    SteelOrbisReport(14, "HRC", "CIS", "FOB CIS"),
    SteelOrbisReport(15, "HRC", "Turkey", "CFR Turkey"),
    SteelOrbisReport(19, "CRC", "China", "FOB China"),
    SteelOrbisReport(21, "CRC", "EU", "Ex-works EU"),
    SteelOrbisReport(20, "CRC", "CIS", "FOB CIS"),
    SteelOrbisReport(35, "CRC", "Turkey", "Ex-works Turkey"),
)


@dataclass(frozen=True)
class Settings:
    steelbenchmarker_history_url: str
    steelonthenet_prices_url: str
    steelorbis_base_url: str
    steelorbis_reports: tuple[SteelOrbisReport, ...]
    raw_output_dir: Path
    raw_pdf_path: Path
    curated_output_path: Path
    live_output_path: Path
    log_dir: Path
    usd_to_eur_rate: float
    hsla_premium_eur_per_tonne: float
    include_steelonthenet_history: bool = True
    include_steelorbis_live: bool = True
    request_timeout_seconds: int = 30
    request_retries: int = 3
    minimum_extracted_rows: int = 100


def _as_bool(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def load_settings(env_path: Path | str = ".env") -> Settings:
    """Load pipeline settings from .env/environment variables."""
    if load_dotenv is not None:
        load_dotenv(env_path)

    raw_output_dir = Path(os.getenv("RAW_OUTPUT_DIR", str(DEFAULT_RAW_OUTPUT_DIR)))
    raw_pdf_name = os.getenv("STEELBENCHMARKER_RAW_FILENAME", "steelbenchmarker.pdf")

    return Settings(
        steelbenchmarker_history_url=os.getenv(
            "STEELBENCHMARKER_HISTORY_URL",
            DEFAULT_HISTORY_URL,
        ),
        steelonthenet_prices_url=os.getenv(
            "STEELONTHENET_PRICES_URL",
            DEFAULT_STEELONTHENET_PRICES_URL,
        ),
        steelorbis_base_url=os.getenv("STEELORBIS_BASE_URL", DEFAULT_STEELORBIS_BASE_URL),
        steelorbis_reports=DEFAULT_STEELORBIS_REPORTS,
        raw_output_dir=raw_output_dir,
        raw_pdf_path=raw_output_dir / raw_pdf_name,
        curated_output_path=Path(
            os.getenv("CURATED_OUTPUT_PATH", str(DEFAULT_CURATED_OUTPUT_PATH))
        ),
        live_output_path=Path(
            os.getenv("STEEL_LIVE_OUTPUT_PATH", str(DEFAULT_LIVE_OUTPUT_PATH))
        ),
        log_dir=Path(os.getenv("LOG_DIR", str(DEFAULT_LOG_DIR))),
        usd_to_eur_rate=float(os.getenv("USD_TO_EUR_RATE", "0.92")),
        hsla_premium_eur_per_tonne=float(os.getenv("HSLA_PREMIUM_EUR_PER_TONNE", "140")),
        include_steelonthenet_history=_as_bool(
            os.getenv("INCLUDE_STEELONTHENET_HISTORY", "true")
        ),
        include_steelorbis_live=_as_bool(os.getenv("INCLUDE_STEELORBIS_LIVE", "true")),
        request_timeout_seconds=int(os.getenv("REQUEST_TIMEOUT_SECONDS", "30")),
        request_retries=int(os.getenv("REQUEST_RETRIES", "3")),
        minimum_extracted_rows=int(os.getenv("MINIMUM_EXTRACTED_ROWS", "100")),
    )
