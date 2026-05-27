from __future__ import annotations

import argparse
import logging
from pathlib import Path

import pandas as pd

from .config import TradeflowSettings, load_settings
from .downloader import TradeflowDownloadError, fetch_comtrade_rows, fetch_eurostat_rows
from .transformer import build_tradeflow_kpi
from .validator import validate_tradeflow_kpi


def configure_logging(log_path: Path) -> logging.Logger:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("tradeflow")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S%z",
    )
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    file_handler = logging.FileHandler(log_path)
    file_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)
    logger.addHandler(file_handler)
    return logger


def _write_csv(df: pd.DataFrame, path: Path, logger: logging.Logger) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8-sig")
    logger.info("csv_written path=%s rows=%s", path, len(df))


def _load_existing_outputs(settings: TradeflowSettings, logger: logging.Logger) -> Path:
    """Validate and keep the latest processed tradeflow outputs when live refresh is unavailable."""
    required_paths = [
        settings.global_csv_output_path,
        settings.austria_output_path,
    ]
    missing_paths = [path for path in required_paths if not path.exists()]
    if missing_paths:
        raise FileNotFoundError(f"Cannot fall back to existing tradeflow outputs; missing: {missing_paths}")

    global_kpi = pd.read_csv(settings.global_csv_output_path)
    validate_tradeflow_kpi(global_kpi, logger)
    logger.warning("using_existing_tradeflow_outputs output=%s rows=%s", settings.global_csv_output_path, len(global_kpi))
    return settings.global_csv_output_path


def load_or_fetch_raw(settings: TradeflowSettings, logger: logging.Logger) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load cached raw source rows or fetch from APIs."""
    if (
        settings.use_cached_raw
        and settings.raw_comtrade_output_path.exists()
        and settings.raw_eurostat_output_path.exists()
    ):
        logger.info("loading_cached_tradeflow_raw")
        return (
            pd.read_csv(settings.raw_comtrade_output_path),
            pd.read_csv(settings.raw_eurostat_output_path),
        )

    comtrade_raw = fetch_comtrade_rows(settings, logger)
    eurostat_raw = fetch_eurostat_rows(settings, logger)
    _write_csv(comtrade_raw, settings.raw_comtrade_output_path, logger)
    _write_csv(eurostat_raw, settings.raw_eurostat_output_path, logger)
    return comtrade_raw, eurostat_raw


def run_pipeline(settings: TradeflowSettings | None = None) -> Path:
    """Run the end-to-end bilateral steel tradeflow KPI pipeline."""
    settings = settings or load_settings()
    logger = configure_logging(settings.log_path)
    logger.info(
        "pipeline_start reporters=%s years=%s hs_codes=%s fetch_eurostat=%s",
        list(settings.reporters.values()),
        list(settings.years),
        list(settings.hs_codes),
        settings.fetch_eurostat,
    )

    try:
        comtrade_raw, eurostat_raw = load_or_fetch_raw(settings, logger)
    except TradeflowDownloadError as exc:
        logger.error("tradeflow_refresh_failed error=%s", exc)
        if settings.use_existing_outputs_on_failure:
            return _load_existing_outputs(settings, logger)
        raise

    logger.info("raw_loaded comtrade_rows=%s eurostat_rows=%s", len(comtrade_raw), len(eurostat_raw))

    comtrade_kpi = build_tradeflow_kpi(comtrade_raw, pd.DataFrame())
    global_kpi = build_tradeflow_kpi(comtrade_raw, eurostat_raw)
    validate_tradeflow_kpi(comtrade_kpi, logger)
    validate_tradeflow_kpi(global_kpi, logger)

    _write_csv(
        comtrade_kpi[comtrade_kpi["exporter_country"] == "Austria"].sort_values("market_share_pct", ascending=False),
        settings.austria_output_path,
        logger,
    )
    _write_csv(global_kpi, settings.global_csv_output_path, logger)

    logger.info("pipeline_end output=%s rows=%s", settings.global_csv_output_path, len(global_kpi))
    return settings.global_csv_output_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the bilateral steel tradeflow KPI pipeline.")
    parser.add_argument("--env-path", type=Path, default=Path(".env"), help="Path to .env file.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    run_pipeline(load_settings(args.env_path))


if __name__ == "__main__":
    main()
