from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable

import pandas as pd


try:
    import pdfplumber
except ModuleNotFoundError:
    pdfplumber = None

try:
    import fitz
except ModuleNotFoundError:
    fitz = None


DATE_RE = re.compile(r"^\d{1,2}-[A-Za-z]{3}-\d{2,4}$")
MISSING_VALUES = {"na", "n/a", "-", ""}

PRODUCT_TRIPLETS = (
    ("HRB", 0),
    ("CRC", 3),
    ("Plate", 6),
    ("Rebar", 9),
)


@dataclass(frozen=True)
class PageSpec:
    page_index: int
    source_page: int
    region: str
    basis: str
    unit_label: str
    source_file: str
    include_products: tuple[str, ...] = ("HRB", "CRC", "Plate", "Rebar")


PAGE_SPECS: tuple[PageSpec, ...] = (
    PageSpec(8, 9, "USA", "FOB mill", "USD per Net Ton", "usa_fob_net_ton.csv"),
    PageSpec(9, 10, "USA", "FOB mill", "USD per Metric Tonne", "usa_fob_metric_tonne.csv"),
    PageSpec(11, 12, "China", "Ex-works", "USD per Metric Tonne", "china_exworks_metric_tonne.csv"),
    PageSpec(
        12,
        13,
        "Western Europe",
        "Ex-works",
        "USD per Metric Tonne",
        "western_europe_hrb_metric_tonne.csv",
        ("HRB",),
    ),
    PageSpec(
        14,
        15,
        "World Export",
        "FOB the Port of Export",
        "USD per Metric Tonne",
        "world_export_hrb_metric_tonne.csv",
        ("HRB",),
    ),
)


def parse_date(value: str) -> str | None:
    """Normalize SteelBenchmarker date strings to YYYY-MM-DD."""
    text = value.strip()
    if not DATE_RE.match(text):
        return None

    for fmt in ("%d-%b-%y", "%d-%b-%Y"):
        try:
            return datetime.strptime(text, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def parse_number(value: str) -> float | None:
    """Parse a price, absolute change, or percent change token."""
    text = str(value).strip().lower().replace(",", "").replace("%", "")
    if text in MISSING_VALUES:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def split_lines(text: str) -> list[str]:
    """Split page text into non-empty cleaned lines."""
    return [line.strip() for line in text.splitlines() if line.strip()]


def extract_text_with_pdfplumber(pdf_path: Path, page_index: int) -> str:
    """Extract text from a PDF page using pdfplumber."""
    if pdfplumber is None:
        raise RuntimeError("pdfplumber is not installed")

    with pdfplumber.open(pdf_path) as pdf:
        if page_index < 0 or page_index >= len(pdf.pages):
            raise IndexError(f"Page index {page_index} is out of range for {pdf_path}")
        return pdf.pages[page_index].extract_text() or ""


def extract_text_with_pymupdf(pdf_path: Path, page_index: int) -> str:
    """Extract text from a PDF page using PyMuPDF as a local fallback."""
    if fitz is None:
        raise RuntimeError("PyMuPDF is not installed")

    with fitz.open(pdf_path) as doc:
        if page_index < 0 or page_index >= len(doc):
            raise IndexError(f"Page index {page_index} is out of range for {pdf_path}")
        return doc.load_page(page_index).get_text("text")


def load_page_lines(pdf_path: Path, page_index: int, logger: logging.Logger) -> list[str]:
    """Load page text lines, preferring pdfplumber and falling back to PyMuPDF."""
    try:
        text = extract_text_with_pdfplumber(pdf_path, page_index)
        if text.strip():
            return split_lines(text)
        logger.warning("pdfplumber_empty_text page_index=%s", page_index)
    except Exception as exc:
        logger.warning("pdfplumber_failed page_index=%s error=%s", page_index, exc)

    text = extract_text_with_pymupdf(pdf_path, page_index)
    return split_lines(text)


def iter_table_blocks(lines: Iterable[str]) -> Iterable[tuple[int, str, list[str]]]:
    """Yield source row index, normalized date, and the next 12 product tokens."""
    line_list = list(lines)
    for row_index, line in enumerate(line_list):
        date_value = parse_date(line)
        if date_value is None:
            continue

        product_tokens = line_list[row_index + 1 : row_index + 13]
        if len(product_tokens) < 12:
            continue

        yield row_index, date_value, product_tokens


def extract_page_rows(spec: PageSpec, lines: Iterable[str]) -> list[dict[str, object]]:
    """Extract normalized raw records from one configured benchmark page."""
    rows: list[dict[str, object]] = []

    for row_index, date_value, tokens in iter_table_blocks(lines):
        for product, token_start in PRODUCT_TRIPLETS:
            if product not in spec.include_products:
                continue

            price_amount = parse_number(tokens[token_start])
            if price_amount is None:
                continue

            rows.append(
                {
                    "date": date_value,
                    "region": spec.region,
                    "product": product,
                    "product_category": "Finished Steel",
                    "basis": spec.basis,
                    "unit_label": spec.unit_label,
                    "price_amount": price_amount,
                    "abs_change_amount": parse_number(tokens[token_start + 1]),
                    "pct_change": parse_number(tokens[token_start + 2]),
                    "source": "SteelBenchmarker",
                    "source_page": spec.source_page,
                    "source_row_index": row_index,
                    "source_file": spec.source_file,
                }
            )

    return rows


def extract_benchmark_prices(pdf_path: Path, logger: logging.Logger) -> pd.DataFrame:
    """Extract all configured SteelBenchmarker benchmark pricing pages."""
    all_rows: list[dict[str, object]] = []

    for spec in PAGE_SPECS:
        lines = load_page_lines(pdf_path, spec.page_index, logger)
        rows = extract_page_rows(spec, lines)
        if not rows and fitz is not None:
            logger.warning(
                "extraction_empty_with_primary_parser page=%s region=%s fallback=PyMuPDF",
                spec.source_page,
                spec.region,
            )
            lines = split_lines(extract_text_with_pymupdf(pdf_path, spec.page_index))
            rows = extract_page_rows(spec, lines)
        logger.info(
            "extraction_page_complete region=%s page=%s rows=%s source_file=%s",
            spec.region,
            spec.source_page,
            len(rows),
            spec.source_file,
        )
        all_rows.extend(rows)

    df = pd.DataFrame(all_rows)
    logger.info("extraction_complete total_rows=%s", len(df))
    return df
