from __future__ import annotations

import argparse
import logging
from pathlib import Path

import pandas as pd

from .config import ExportVolumeSettings, load_settings
from .downloader import fetch_comtrade_rows
from .transformer import transform_export_volume
from .validator import validate_detail_kpi, validate_raw_rows


def configure_logging(log_path: Path) -> logging.Logger:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("comtrade_export_volume")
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
    df.to_csv(path, index=False)
    logger.info("csv_written path=%s rows=%s", path, len(df))


def load_or_fetch_raw(
    settings: ExportVolumeSettings,
    logger: logging.Logger,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    if settings.use_cached_raw and settings.raw_output_path.exists():
        logger.info("loading_cached_raw path=%s", settings.raw_output_path)
        raw_df = pd.read_csv(settings.raw_output_path)
        if settings.diagnostics_output_path.exists():
            diagnostics_df = pd.read_csv(settings.diagnostics_output_path)
        else:
            diagnostics_df = pd.DataFrame(
                {
                    "country": raw_df["expected_country"],
                    "reporter_code": raw_df["expected_reporter_code"],
                    "year": raw_df["expected_year"],
                    "api_count": pd.NA,
                    "returned_rows": pd.NA,
                    "looks_truncated": False,
                }
            ).drop_duplicates()
        return raw_df, diagnostics_df

    raw_df, diagnostics_df = fetch_comtrade_rows(settings, logger)
    _write_csv(raw_df, settings.raw_output_path, logger)
    _write_csv(diagnostics_df, settings.diagnostics_output_path, logger)
    return raw_df, diagnostics_df


def run_pipeline(settings: ExportVolumeSettings | None = None) -> tuple[Path, Path]:
    settings = settings or load_settings()
    logger = configure_logging(settings.log_path)

    logger.info(
        "pipeline_start countries=%s years=%s hs_codes=%s",
        list(settings.reporters.values()),
        list(settings.years),
        list(settings.hs_codes),
    )

    raw_df, diagnostics_df = load_or_fetch_raw(settings, logger)
    logger.info("raw_rows_loaded rows=%s", len(raw_df))

    validate_raw_rows(raw_df, diagnostics_df, settings.reporters, settings.years, settings.hs_codes, logger)
    detail_df, summary_df = transform_export_volume(raw_df, settings.years, logger)
    validate_detail_kpi(detail_df, settings.reporters, settings.years, logger)

    _write_csv(detail_df, settings.fact_output_path, logger)
    _write_csv(detail_df, settings.detail_output_path, logger)
    _write_csv(summary_df, settings.summary_output_path, logger)

    if settings.legacy_detail_output_path is not None:
        _write_csv(detail_df, settings.legacy_detail_output_path, logger)
    if settings.legacy_summary_output_path is not None:
        _write_csv(summary_df, settings.legacy_summary_output_path, logger)

    logger.info(
        "pipeline_end detail_output=%s summary_output=%s",
        settings.detail_output_path,
        settings.summary_output_path,
    )
    return settings.detail_output_path, settings.summary_output_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the UN Comtrade export volume KPI pipeline.")
    parser.add_argument("--env-path", type=Path, default=Path(".env"), help="Path to .env file.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    run_pipeline(load_settings(args.env_path))


if __name__ == "__main__":
    main()
