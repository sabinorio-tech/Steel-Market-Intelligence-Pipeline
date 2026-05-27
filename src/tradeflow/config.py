from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


try:
    from dotenv import load_dotenv
except ModuleNotFoundError:
    load_dotenv = None


DEFAULT_REPORTERS = {
    "40": "Austria",
    "276": "Germany",
    "380": "Italy",
    "56": "Belgium",
    "410": "South Korea",
    "156": "China",
    "392": "Japan",
    "792": "Turkey",
    "699": "India",
    "484": "Mexico",
    "764": "Thailand",
    "704": "Vietnam",
    "784": "UAE",
    "842": "USA",
    "76": "Brazil",
    "364": "Iran",
    "251": "France",
}
DEFAULT_HS_CODES = ("7208", "7209", "7210", "7211", "7212", "7213", "7214", "7215", "7216")
DEFAULT_YEARS = (2019, 2020, 2021, 2022, 2023)
DEFAULT_EUROSTAT_REPORTERS = ("AT", "DE", "FR", "IT", "ES", "BE", "NL", "PL", "CZ", "SK", "SE")
DEFAULT_CN8_CODES = (
    "72081000",
    "72082500",
    "72082600",
    "72082700",
    "72083600",
    "72083700",
    "72083800",
    "72083900",
    "72084000",
    "72085100",
    "72085200",
    "72085300",
    "72085400",
    "72089000",
    "72091500",
    "72091600",
    "72091700",
    "72091800",
    "72092500",
    "72092600",
    "72092700",
    "72092800",
    "72099000",
    "72101100",
    "72101200",
    "72102000",
    "72103000",
    "72104100",
    "72104900",
    "72105000",
    "72106100",
    "72106900",
    "72107000",
    "72109000",
    "72131000",
    "72139900",
    "72141000",
    "72149900",
    "72151000",
    "72159000",
    "72161000",
    "72169900",
)


@dataclass(frozen=True)
class TradeflowSettings:
    comtrade_api_key: str | None
    reporters: dict[str, str]
    years: tuple[int, ...]
    hs_codes: tuple[str, ...]
    eurostat_reporters: tuple[str, ...]
    cn8_codes: tuple[str, ...]
    eurostat_base_url: str
    eurostat_dataset: str
    raw_comtrade_output_path: Path
    raw_eurostat_output_path: Path
    global_csv_output_path: Path
    austria_output_path: Path
    log_path: Path
    request_timeout_seconds: int = 30
    comtrade_sleep_seconds: float = 10.0
    eurostat_sleep_seconds: float = 0.5
    use_cached_raw: bool = False
    fetch_eurostat: bool = True
    use_existing_outputs_on_failure: bool = True
    max_empty_comtrade_requests_before_fallback: int = 3


def _parse_reporters(value: str | None, default: dict[str, str]) -> dict[str, str]:
    if not value:
        return default.copy()
    reporters: dict[str, str] = {}
    for item in value.split(","):
        item = item.strip()
        if not item:
            continue
        if ":" not in item:
            raise ValueError("Reporter entries must use 'code:name' pairs.")
        code, name = item.split(":", 1)
        reporters[code.strip()] = name.strip()
    return reporters


def _parse_ints(value: str | None, default: tuple[int, ...]) -> tuple[int, ...]:
    if not value:
        return default
    return tuple(int(item.strip()) for item in value.split(",") if item.strip())


def _parse_strings(value: str | None, default: tuple[str, ...]) -> tuple[str, ...]:
    if not value:
        return default
    return tuple(item.strip() for item in value.split(",") if item.strip())


def load_settings(env_path: Path | str = ".env") -> TradeflowSettings:
    """Load tradeflow pipeline settings from .env/environment variables."""
    if load_dotenv is not None:
        load_dotenv(env_path)

    output_dir = Path(os.getenv("TRADEFLOW_OUTPUT_DIR", "data/processed/trade_flows"))
    raw_dir = Path(os.getenv("TRADEFLOW_RAW_DIR", "data/raw/tradeflow"))

    return TradeflowSettings(
        comtrade_api_key=os.getenv("API_KEY") or os.getenv("COMTRADE_API_KEY") or None,
        reporters=_parse_reporters(os.getenv("TRADEFLOW_REPORTERS"), DEFAULT_REPORTERS),
        years=_parse_ints(os.getenv("TRADEFLOW_YEARS"), DEFAULT_YEARS),
        hs_codes=_parse_strings(os.getenv("TRADEFLOW_HS_CODES"), DEFAULT_HS_CODES),
        eurostat_reporters=_parse_strings(os.getenv("TRADEFLOW_EUROSTAT_REPORTERS"), DEFAULT_EUROSTAT_REPORTERS),
        cn8_codes=_parse_strings(os.getenv("TRADEFLOW_CN8_CODES"), DEFAULT_CN8_CODES),
        eurostat_base_url=os.getenv(
            "TRADEFLOW_EUROSTAT_BASE_URL",
            "https://ec.europa.eu/eurostat/api/comext/dissemination/statistics/1.0/data",
        ).rstrip("/"),
        eurostat_dataset=os.getenv("TRADEFLOW_EUROSTAT_DATASET", "DS-045409"),
        raw_comtrade_output_path=Path(
            os.getenv("TRADEFLOW_RAW_COMTRADE_OUTPUT_PATH", raw_dir / "bilateral_tradeflow_comtrade_raw.csv")
        ),
        raw_eurostat_output_path=Path(
            os.getenv("TRADEFLOW_RAW_EUROSTAT_OUTPUT_PATH", raw_dir / "bilateral_tradeflow_eurostat_raw.csv")
        ),
        global_csv_output_path=Path(
            os.getenv("TRADEFLOW_GLOBAL_CSV_OUTPUT_PATH", output_dir / "bilateral_steel_trade_global.csv")
        ),
        austria_output_path=Path(
            os.getenv("TRADEFLOW_AUSTRIA_OUTPUT_PATH", output_dir / "austria_market_share.csv")
        ),
        log_path=Path(os.getenv("TRADEFLOW_LOG_PATH", "logs/tradeflow.log")),
        request_timeout_seconds=int(os.getenv("TRADEFLOW_REQUEST_TIMEOUT_SECONDS", "30")),
        comtrade_sleep_seconds=float(os.getenv("TRADEFLOW_COMTRADE_SLEEP_SECONDS", "10")),
        eurostat_sleep_seconds=float(os.getenv("TRADEFLOW_EUROSTAT_SLEEP_SECONDS", "0.5")),
        use_cached_raw=os.getenv("TRADEFLOW_USE_CACHED_RAW", "false").lower() in {"1", "true", "yes"},
        fetch_eurostat=os.getenv("TRADEFLOW_FETCH_EUROSTAT", "true").lower() in {"1", "true", "yes"},
        use_existing_outputs_on_failure=os.getenv("TRADEFLOW_USE_EXISTING_OUTPUTS_ON_FAILURE", "true").lower()
        in {"1", "true", "yes"},
        max_empty_comtrade_requests_before_fallback=int(
            os.getenv("TRADEFLOW_MAX_EMPTY_COMTRADE_REQUESTS_BEFORE_FALLBACK", "3")
        ),
    )
