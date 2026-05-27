from __future__ import annotations

import argparse
import logging
import shutil
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from .config import Settings, load_settings
from .downloader import download_pdf
from .extractor import extract_benchmark_prices
from .sources.steelonthenet import fetch_monthly_prices
from .sources.steelorbis import fetch_live_prices
from .transformer import transform_steelonthenet_to_curated_schema, transform_to_curated_schema
from .utils import configure_logging, sha256_file
from .validator import (
    validate_curated_prices,
    validate_steelonthenet_prices,
    validate_steelorbis_live_prices,
)


def prepare_pdf(
    settings: Settings,
    logger: logging.Logger,
    local_pdf_path: Path | None = None,
) -> Path:
    """Download the source PDF or use a supplied local PDF for reproducible runs."""
    if local_pdf_path is not None:
        if not local_pdf_path.exists():
            raise FileNotFoundError(f"Local PDF not found: {local_pdf_path}")
        settings.raw_pdf_path.parent.mkdir(parents=True, exist_ok=True)
        if local_pdf_path.resolve() != settings.raw_pdf_path.resolve():
            shutil.copy2(local_pdf_path, settings.raw_pdf_path)
        logger.info("local_pdf_loaded source_path=%s raw_path=%s", local_pdf_path, settings.raw_pdf_path)
        return settings.raw_pdf_path

    return download_pdf(
        url=settings.steelbenchmarker_history_url,
        output_path=settings.raw_pdf_path,
        timeout_seconds=settings.request_timeout_seconds,
        retries=settings.request_retries,
        logger=logger,
    )


def run_pipeline(
    settings: Settings | None = None,
    local_pdf_path: Path | None = None,
) -> Path:
    """Run the steel price ingestion pipeline across historical and live sources."""
    settings = settings or load_settings()
    logger = configure_logging(settings.log_dir)
    logger.info(
        "ingestion_start source_url=%s output_path=%s live_output_path=%s started_at=%s",
        settings.steelbenchmarker_history_url,
        settings.curated_output_path,
        settings.live_output_path,
        datetime.now(timezone.utc).isoformat(),
    )

    pdf_path = prepare_pdf(settings, logger, local_pdf_path)
    logger.info("raw_pdf_ready path=%s sha256=%s", pdf_path, sha256_file(pdf_path))

    extracted_df = extract_benchmark_prices(pdf_path, logger)
    curated_df = transform_to_curated_schema(
        extracted_df,
        usd_to_eur_rate=settings.usd_to_eur_rate,
        hsla_premium_eur_per_tonne=settings.hsla_premium_eur_per_tonne,
    )
    validate_curated_prices(curated_df, settings.minimum_extracted_rows, logger)

    historical_frames = [curated_df]
    if settings.include_steelonthenet_history:
        monthly_df = fetch_monthly_prices(
            url=settings.steelonthenet_prices_url,
            timeout_seconds=settings.request_timeout_seconds,
            retries=settings.request_retries,
            logger=logger,
        )
        validate_steelonthenet_prices(monthly_df, logger)
        monthly_curated_df = transform_steelonthenet_to_curated_schema(
            monthly_df,
            usd_to_eur_rate=settings.usd_to_eur_rate,
            hsla_premium_eur_per_tonne=settings.hsla_premium_eur_per_tonne,
        )
        historical_frames.append(monthly_curated_df)
        logger.info("steelonthenet_curated_rows rows=%s", len(monthly_curated_df))

    curated_df = (
        curated_df
        if len(historical_frames) == 1
        else pd.concat(historical_frames, ignore_index=True)
    )
    curated_df = curated_df.sort_values(
        ["date", "region", "basis", "product", "unit_label", "source"],
        kind="mergesort",
    ).reset_index(drop=True)
    validate_curated_prices(curated_df, settings.minimum_extracted_rows, logger)

    settings.curated_output_path.parent.mkdir(parents=True, exist_ok=True)
    curated_df.to_csv(settings.curated_output_path, index=False)

    if settings.include_steelorbis_live:
        live_df = fetch_live_prices(
            base_url=settings.steelorbis_base_url,
            reports=settings.steelorbis_reports,
            timeout_seconds=settings.request_timeout_seconds,
            retries=settings.request_retries,
            logger=logger,
        )
        validate_steelorbis_live_prices(live_df, logger)
        settings.live_output_path.parent.mkdir(parents=True, exist_ok=True)
        live_df.to_csv(settings.live_output_path, index=False)
        logger.info(
            "live_ingestion_end rows=%s output_path=%s",
            len(live_df),
            settings.live_output_path,
        )

    logger.info(
        "ingestion_end rows=%s output_path=%s completed_at=%s",
        len(curated_df),
        settings.curated_output_path,
        datetime.now(timezone.utc).isoformat(),
    )
    return settings.curated_output_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download, extract, validate, and curate SteelBenchmarker benchmark prices."
    )
    parser.add_argument(
        "--env-path",
        type=Path,
        default=Path(".env"),
        help="Path to the environment configuration file.",
    )
    parser.add_argument(
        "--local-pdf",
        type=Path,
        help="Use a local PDF instead of downloading from the configured URL.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    settings = load_settings(args.env_path)
    run_pipeline(settings=settings, local_pdf_path=args.local_pdf)


if __name__ == "__main__":
    main()
