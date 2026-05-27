from __future__ import annotations

import logging
import re
from pathlib import Path

import pandas as pd

from .downloader import worldsteel_pdf_filename


try:
    import pdfplumber
except ModuleNotFoundError:
    pdfplumber = None


def extract_sector_rows_from_pdf(
    pdf_path: Path,
    year: int,
    sectors: tuple[str, ...],
    source_name: str,
    logger: logging.Logger,
) -> list[dict[str, object]]:
    """Extract sector percentage shares from one World Steel Association annual report PDF."""
    if pdfplumber is None:
        raise RuntimeError("pdfplumber is required for PDF extraction but is not installed.")

    rows: list[dict[str, object]] = []
    with pdfplumber.open(pdf_path) as pdf:
        for page_number, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            if "Steel use by sector" not in text:
                continue

            percentages = [int(value) for value in re.findall(r"(\d+)%", text)]
            if len(percentages) < len(sectors):
                logger.debug(
                    "sector_page_found_but_percentages_missing file=%s year=%s page=%s percentages=%s",
                    pdf_path,
                    year,
                    page_number,
                    percentages,
                )
                continue

            # Worldsteel lists the seven chart labels in this fixed visual order.
            for sector, share_pct in zip(sectors, percentages[: len(sectors)]):
                rows.append(
                    {
                        "year": year,
                        "sector": sector,
                        "share_pct": share_pct,
                        "source": source_name,
                        "source_file": pdf_path.name,
                        "source_page": page_number,
                    }
                )
            break

    logger.info("pdf_extracted file=%s year=%s rows=%s", pdf_path, year, len(rows))
    return rows


def extract_sector_rows_from_pdfs(
    pdf_dir: Path,
    years: tuple[int, ...],
    sectors: tuple[str, ...],
    source_name: str,
    logger: logging.Logger,
) -> pd.DataFrame:
    """Extract all configured annual sector rows from local Worldsteel PDFs."""
    rows: list[dict[str, object]] = []
    if not pdf_dir.exists():
        logger.warning("pdf_dir_missing path=%s", pdf_dir)
        return pd.DataFrame()

    for year in years:
        pdf_path = pdf_dir / worldsteel_pdf_filename(year)
        if not pdf_path.exists():
            logger.warning("pdf_missing year=%s path=%s", year, pdf_path)
            continue
        rows.extend(extract_sector_rows_from_pdf(pdf_path, year, sectors, source_name, logger))

    return pd.DataFrame(rows)
