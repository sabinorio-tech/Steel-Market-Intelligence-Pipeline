from __future__ import annotations

import argparse
import logging
from pathlib import Path

import pandas as pd

from .config import DemandBySectorSettings, load_settings
from .downloader import download_worldsteel_pdfs
from .extractor import extract_sector_rows_from_pdfs
from .transformer import build_raw_export, normalize_sector_dataset
from .validator import validate_sector_dataset


def configure_logging(log_path: Path) -> logging.Logger:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("demand_by_sector")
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


def load_or_extract(settings: DemandBySectorSettings, logger: logging.Logger) -> pd.DataFrame:
    """Download and extract sector data from PDFs, falling back to existing raw CSV when enabled."""
    download_worldsteel_pdfs(
        years=settings.years,
        output_dir=settings.pdf_dir,
        page_url_template=settings.page_url_template,
        timeout_seconds=settings.request_timeout_seconds,
        retries=settings.request_retries,
        force_download=settings.force_download,
        logger=logger,
    )

    extracted = extract_sector_rows_from_pdfs(
        settings.pdf_dir,
        settings.years,
        settings.sectors,
        settings.source_name,
        logger,
    )
    if not extracted.empty:
        return extracted

    if settings.use_existing_raw_fallback and settings.raw_output_path.exists():
        logger.warning("loading_existing_raw_fallback path=%s", settings.raw_output_path)
        return pd.read_csv(settings.raw_output_path)

    raise FileNotFoundError(
        f"No sector rows extracted from PDFs in {settings.pdf_dir} and no fallback raw CSV available."
    )


def run_pipeline(settings: DemandBySectorSettings | None = None) -> tuple[Path, Path]:
    settings = settings or load_settings()
    logger = configure_logging(settings.log_path)
    logger.info(
        "pipeline_start pdf_dir=%s years=%s force_download=%s",
        settings.pdf_dir,
        list(settings.years),
        settings.force_download,
    )

    source_df = load_or_extract(settings, logger)
    sector_df = normalize_sector_dataset(source_df, settings.source_name)
    validate_sector_dataset(sector_df, settings.years, settings.sectors, logger)

    _write_csv(build_raw_export(sector_df), settings.raw_output_path, logger)
    _write_csv(sector_df, settings.processed_output_path, logger)

    logger.info("pipeline_end output=%s", settings.processed_output_path)
    return settings.raw_output_path, settings.processed_output_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the steel demand-by-sector KPI pipeline.")
    parser.add_argument("--env-path", type=Path, default=Path(".env"), help="Path to .env file.")
    parser.add_argument("--force-download", action="store_true", help="Refresh Worldsteel PDFs even if cached.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    settings = load_settings(args.env_path)
    if args.force_download:
        settings = DemandBySectorSettings(
            pdf_dir=settings.pdf_dir,
            years=settings.years,
            sectors=settings.sectors,
            raw_output_path=settings.raw_output_path,
            processed_output_path=settings.processed_output_path,
            source_name=settings.source_name,
            log_path=settings.log_path,
            page_url_template=settings.page_url_template,
            force_download=True,
            request_timeout_seconds=settings.request_timeout_seconds,
            request_retries=settings.request_retries,
            use_existing_raw_fallback=settings.use_existing_raw_fallback,
        )
    run_pipeline(settings)


if __name__ == "__main__":
    main()
