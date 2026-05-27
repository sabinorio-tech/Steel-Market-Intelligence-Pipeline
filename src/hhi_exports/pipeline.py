from __future__ import annotations

import argparse
import logging
from pathlib import Path

import pandas as pd

from .config import HhiExportSettings, load_settings
from .transformer import build_country_export_shares, build_hhi_by_year, build_hhi_contribution_timeline
from .validator import validate_country_exports, validate_hhi_by_year


def configure_logging(log_path: Path) -> logging.Logger:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("hhi_exports")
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


def run_pipeline(settings: HhiExportSettings | None = None) -> tuple[Path, Path]:
    """Run export-market share and HHI calculation from export-volume KPI rows."""
    settings = settings or load_settings()
    logger = configure_logging(settings.log_path)
    logger.info("pipeline_start input=%s source=%s", settings.export_volume_input_path, settings.source_label)

    if not settings.export_volume_input_path.exists():
        raise FileNotFoundError(f"Missing export volume KPI export: {settings.export_volume_input_path}")

    export_volume = pd.read_csv(settings.export_volume_input_path)
    logger.info("export_volume_loaded rows=%s", len(export_volume))

    country_exports = build_country_export_shares(export_volume)
    hhi_by_year = build_hhi_by_year(country_exports, settings.source_label)
    timeline = build_hhi_contribution_timeline(country_exports, settings.timeline_countries)
    validate_country_exports(country_exports, logger)
    validate_hhi_by_year(hhi_by_year, logger)

    _write_csv(country_exports, settings.country_output_path, logger)
    _write_csv(hhi_by_year, settings.hhi_output_path, logger)
    _write_csv(timeline, settings.timeline_output_path, logger)
    if settings.legacy_raw_output_path is not None:
        _write_csv(country_exports, settings.legacy_raw_output_path, logger)

    logger.info(
        "pipeline_end country_output=%s hhi_output=%s timeline_output=%s",
        settings.country_output_path,
        settings.hhi_output_path,
        settings.timeline_output_path,
    )
    return settings.country_output_path, settings.hhi_output_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the export-market HHI KPI pipeline.")
    parser.add_argument("--env-path", type=Path, default=Path(".env"), help="Path to .env file.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    run_pipeline(load_settings(args.env_path))


if __name__ == "__main__":
    main()
