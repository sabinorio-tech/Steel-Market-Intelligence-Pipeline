from __future__ import annotations

import logging
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

import requests


PDF_MAGIC = b"%PDF"


class PublicationLinkParser(HTMLParser):
    """Collect links and visible anchor text from a Worldsteel publication page."""

    def __init__(self) -> None:
        super().__init__()
        self.links: list[tuple[str, str]] = []
        self._current_href: str | None = None
        self._current_text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "a":
            return
        attrs_dict = {key.lower(): value for key, value in attrs}
        self._current_href = attrs_dict.get("href")
        self._current_text = []

    def handle_data(self, data: str) -> None:
        if self._current_href is not None:
            self._current_text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() != "a" or self._current_href is None:
            return
        text = " ".join(part.strip() for part in self._current_text if part.strip())
        self.links.append((self._current_href, text))
        self._current_href = None
        self._current_text = []


def worldsteel_pdf_filename(year: int) -> str:
    return f"world_steel_in_figures_{year}.pdf"


def _request(url: str, timeout_seconds: int, retries: int) -> requests.Response:
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            response = requests.get(url, timeout=timeout_seconds)
            if response.status_code == 200:
                return response
            last_error = RuntimeError(f"status={response.status_code}")
        except requests.RequestException as exc:
            last_error = exc

        if attempt < retries:
            time.sleep(min(2**attempt, 10))

    raise RuntimeError(f"request failed after {retries} attempts: {last_error}")


def find_publication_pdf_url(page_html: str, page_url: str) -> str | None:
    parser = PublicationLinkParser()
    parser.feed(page_html)

    for href, text in parser.links:
        if "download publication" in text.lower():
            return urljoin(page_url, href)

    for href, text in parser.links:
        href_lower = href.lower()
        text_lower = text.lower()
        if href_lower.endswith(".pdf") and "world" in text_lower and "steel" in text_lower:
            return urljoin(page_url, href)

    return None


def _validate_pdf(content: bytes) -> None:
    if not content.startswith(PDF_MAGIC):
        raise RuntimeError("downloaded content is not a PDF")


def download_worldsteel_pdfs(
    years: tuple[int, ...],
    output_dir: Path,
    page_url_template: str,
    timeout_seconds: int,
    retries: int,
    force_download: bool,
    logger: logging.Logger,
) -> tuple[list[int], dict[int, str]]:
    """Download World Steel in Figures PDFs, skipping cached files by default."""
    downloaded_or_cached: list[int] = []
    failed_years: dict[int, str] = {}
    output_dir.mkdir(parents=True, exist_ok=True)

    for year in years:
        output_path = output_dir / worldsteel_pdf_filename(year)
        if output_path.exists() and not force_download:
            logger.info("worldsteel_pdf_skipped_cached year=%s path=%s", year, output_path)
            downloaded_or_cached.append(year)
            continue

        page_url = page_url_template.format(year=year)
        logger.info("worldsteel_page_checked year=%s url=%s", year, page_url)

        try:
            page_response = _request(page_url, timeout_seconds, retries)
        except RuntimeError as exc:
            failed_years[year] = str(exc)
            logger.warning("worldsteel_page_failed year=%s url=%s error=%s", year, page_url, exc)
            continue

        pdf_url = find_publication_pdf_url(page_response.text, page_url)
        if not pdf_url:
            failed_years[year] = "no Download Publication link found"
            logger.warning("worldsteel_pdf_link_missing year=%s url=%s", year, page_url)
            continue

        logger.info("worldsteel_pdf_url_found year=%s url=%s", year, pdf_url)

        try:
            pdf_response = _request(pdf_url, timeout_seconds, retries)
            _validate_pdf(pdf_response.content)
            output_path.write_bytes(pdf_response.content)
        except RuntimeError as exc:
            failed_years[year] = str(exc)
            logger.warning("worldsteel_pdf_download_failed year=%s url=%s error=%s", year, pdf_url, exc)
            continue

        logger.info(
            "worldsteel_pdf_downloaded year=%s bytes=%s path=%s",
            year,
            len(pdf_response.content),
            output_path,
        )
        downloaded_or_cached.append(year)

    if failed_years:
        logger.warning("worldsteel_failed_years years=%s", failed_years)
    return downloaded_or_cached, failed_years
