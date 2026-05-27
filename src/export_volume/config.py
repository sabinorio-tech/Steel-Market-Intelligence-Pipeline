from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


try:
    from dotenv import load_dotenv
except ModuleNotFoundError:
    load_dotenv = None


DEFAULT_REPORTERS = {
    "276": "Germany",
    "40": "Austria",
    "752": "Sweden",
    "56": "Belgium",
    "380": "Italy",
    "156": "China",
    "410": "South Korea",
    "392": "Japan",
    "792": "Turkey",
    "699": "India",
    "724": "Spain",
    "842": "USA",
    "76": "Brazil",
    "364": "Iran",
    "251": "France",
}
DEFAULT_HS_CODES = ("7208", "7209", "7210", "7211", "7212", "7213", "7214", "7215", "7216")
DEFAULT_YEARS = (2019, 2020, 2021, 2022, 2023)


@dataclass(frozen=True)
class ExportVolumeSettings:
    comtrade_api_key: str | None
    comtrade_base_url: str
    reporters: dict[str, str]
    years: tuple[int, ...]
    hs_codes: tuple[str, ...]
    raw_output_path: Path
    diagnostics_output_path: Path
    fact_output_path: Path
    detail_output_path: Path
    summary_output_path: Path
    legacy_detail_output_path: Path | None
    legacy_summary_output_path: Path | None
    log_path: Path
    request_timeout_seconds: int = 120
    use_cached_raw: bool = False


def _parse_reporters(value: str | None) -> dict[str, str]:
    if not value:
        return DEFAULT_REPORTERS.copy()

    reporters: dict[str, str] = {}
    for item in value.split(","):
        item = item.strip()
        if not item:
            continue
        if ":" not in item:
            raise ValueError(
                "COMTRADE_REPORTERS must use 'code:name' pairs, "
                "for example '276:Germany,40:Austria,752:Sweden,156:China'."
            )
        code, name = item.split(":", 1)
        reporters[code.strip()] = name.strip()
    return reporters


def _parse_years(value: str | None) -> tuple[int, ...]:
    if not value:
        return DEFAULT_YEARS
    return tuple(int(year.strip()) for year in value.split(",") if year.strip())


def _parse_hs_codes(value: str | None) -> tuple[str, ...]:
    if not value:
        return DEFAULT_HS_CODES
    return tuple(code.strip() for code in value.split(",") if code.strip())


def _raw_output_path(value: str | None) -> Path:
    raw_path = Path(value or "data/raw/comtrade")
    if raw_path.suffix:
        return raw_path
    return raw_path / "steel_exports_volume_raw.csv"


def _optional_path(value: str | None, default: str, enabled: bool) -> Path | None:
    if not enabled:
        return None
    return Path(value or default)


def load_settings(env_path: Path | str = ".env") -> ExportVolumeSettings:
    """Load export volume pipeline settings from .env/environment variables."""
    if load_dotenv is not None:
        load_dotenv(env_path)

    write_legacy = os.getenv("COMTRADE_WRITE_LEGACY_OUTPUTS", "false").lower() in {"1", "true", "yes"}
    raw_output_path = _raw_output_path(os.getenv("COMTRADE_RAW_OUTPUT_PATH"))

    return ExportVolumeSettings(
        comtrade_api_key=os.getenv("COMTRADE_API_KEY") or None,
        comtrade_base_url=os.getenv("COMTRADE_BASE_URL", "https://comtradeapi.un.org").rstrip("/"),
        reporters=_parse_reporters(os.getenv("COMTRADE_REPORTERS")),
        years=_parse_years(os.getenv("COMTRADE_YEARS")),
        hs_codes=_parse_hs_codes(os.getenv("COMTRADE_HS_CODES")),
        raw_output_path=raw_output_path,
        diagnostics_output_path=raw_output_path.with_name(raw_output_path.stem + "_diagnostics.csv"),
        fact_output_path=Path(
            os.getenv("COMTRADE_FACT_OUTPUT_PATH", "data/processed/export_volume/fact_steel_export_volume.csv")
        ),
        detail_output_path=Path(
            os.getenv("COMTRADE_DETAIL_OUTPUT_PATH", "data/processed/export_volume/steel_exports_volume_kpi.csv")
        ),
        summary_output_path=Path(
            os.getenv("COMTRADE_SUMMARY_OUTPUT_PATH", "data/processed/export_volume/steel_share_change_volume_kpi.csv")
        ),
        # Temporary compatibility outputs for older analyst paths. Disabled by default so
        # production runs only write final CSVs under data/processed/.
        legacy_detail_output_path=_optional_path(
            os.getenv("COMTRADE_LEGACY_DETAIL_OUTPUT_PATH"),
            "data/steel_exports_volume_kpi.csv",
            write_legacy,
        ),
        legacy_summary_output_path=_optional_path(
            os.getenv("COMTRADE_LEGACY_SUMMARY_OUTPUT_PATH"),
            "data/steel_share_change_volume_kpi.csv",
            write_legacy,
        ),
        log_path=Path(os.getenv("COMTRADE_LOG_PATH", "logs/comtrade_export_volume.log")),
        request_timeout_seconds=int(os.getenv("COMTRADE_REQUEST_TIMEOUT_SECONDS", "120")),
        use_cached_raw=os.getenv("COMTRADE_USE_CACHED_RAW", "false").lower() in {"1", "true", "yes"},
    )
