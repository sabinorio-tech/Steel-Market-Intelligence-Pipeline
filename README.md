# Steel Market Intelligence Pipeline

Automated ETL pipeline generating steel market intelligence KPIs from UN Comtrade and Eurostat trade datasets.

## Project Overview

This repository is a public portfolio version of a steel market data engineering project. It ingests international trade and steel market data, transforms it into clean analytical tables, validates the outputs, and generates KPI-ready CSV datasets for market intelligence analysis.

The project is designed to show practical junior data engineering skills: API ingestion, PDF/table extraction, modular Python pipelines, environment-based configuration, validation checks, and reproducible analytical outputs.

## Business Problem

Steel buyers, analysts, and strategy teams need a reliable view of how steel trade flows, exporter concentration, benchmark prices, and sector demand evolve over time. Raw public datasets are fragmented across APIs, PDFs, and web tables, which makes direct analysis slow and error-prone.

This pipeline standardizes those sources into reusable outputs that answer questions such as:

- Which countries dominate steel exports in the selected market cohort?
- How do export volumes and market shares change year over year?
- Are steel exports becoming more or less concentrated?
- How do benchmark steel prices compare across regions and product types?
- Which end-use sectors drive steel demand?

## Features

- Modular ETL pipelines with separate ingestion, transformation, validation, and output stages.
- UN Comtrade API ingestion for export volume and bilateral trade-flow analysis.
- Eurostat COMEXT integration path for European trade-flow enrichment.
- HHI concentration KPI generation from processed export-volume facts.
- Steel price benchmarking from public benchmark price sources.
- World Steel Association demand-by-sector extraction from annual report PDFs.
- Environment-based configuration through `.env.example`.
- Small safe public sample outputs under `data/processed_examples/`.

## Data Sources

- UN Comtrade API: steel export volumes and bilateral trade flows by reporter, partner, year, and HS code.
- Eurostat COMEXT: optional European trade-flow enrichment.
- SteelBenchmarker, SteelOnTheNet, and SteelOrbis public pages: steel price benchmarking inputs.
- World Steel Association annual reports: steel demand by end-use sector.

Raw source files are intentionally excluded from this public repository. The repo keeps only small example outputs that demonstrate schemas and KPI logic.

## Pipeline Architecture

The pipeline is organized by business domain:

1. `steel_price`: downloads or reads benchmark price inputs, extracts price rows, normalizes units, and writes price facts.
2. `export_volume`: fetches UN Comtrade export totals, validates raw coverage, and calculates annual export-volume KPIs.
3. `hhi_exports`: calculates exporter market share and Herfindahl-Hirschman Index values from export-volume facts.
4. `tradeflow`: builds bilateral steel trade-flow outputs across exporter, destination, year, HS code, and region.
5. `demand_by_sector`: extracts World Steel demand-by-sector shares and writes normalized sector facts.

More detail is available in [docs/architecture.md](docs/architecture.md).

## KPI Outputs

The main KPI outputs are:

- Trade flows: bilateral steel movements by source, exporter, destination, destination region, year, HS code, volume, value, and share.
- Export volume: annual exporter volume in kilotonnes, cohort total volume, market share, and year-over-year growth.
- Market share: exporter share of the selected steel-exporting country cohort, plus share change between start and end years.
- HHI concentration metrics: exporter market-share contributions and annual HHI scores on a 0 to 10,000 scale.
- Steel price benchmarking: product, region, benchmark basis, USD/EUR normalized price per metric tonne, and estimated HSLA premium.
- Demand by sector: annual steel-use share by sector, normalized as percentage and fraction.

## Technologies Used

- Python
- pandas
- requests
- python-dotenv
- BeautifulSoup
- pdfplumber and PyMuPDF
- UN Comtrade API
- Eurostat COMEXT API
- Azure Blob Storage upload helper, optional

## Example Outputs

Small safe CSV samples are included under `data/processed_examples/`:

- `trade_flow_sample.csv`
- `export_volume_kpi_sample.csv`
- `market_share_sample.csv`
- `hhi_output_sample.csv`
- `steel_price_benchmark_sample.csv`
- `demand_by_sector_sample.csv`

These files are schema demonstrations, not full raw datasets.

## Repository Structure

```text
steel-market-intelligence-pipeline/
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
├── main.py
├── docs/
│   └── architecture.md
├── sample_data/
│   └── README.md
├── screenshots/
│   └── .gitkeep
├── src/
│   ├── demand_by_sector/
│   ├── export_volume/
│   ├── hhi_exports/
│   ├── steel_price/
│   └── tradeflow/
└── data/
    └── processed_examples/
```

## How to Run

Create a virtual environment and install dependencies:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create local configuration:

```bash
cp .env.example .env
```

Run the full ETL workflow:

```bash
python main.py
```

Run one pipeline:

```bash
python main.py steel-price
python main.py export-volume
python main.py hhi-exports
python main.py tradeflow
python main.py demand-by-sector
```

Run the optional private Azure delivery step:

```bash
python main.py upload
```

The full live workflow may require API access, internet connectivity, and source availability. For portfolio review, the curated example outputs in `data/processed_examples/` show the expected analytical shape without publishing raw data.

## Project Status

Portfolio-ready public version. The repository has been sanitized to remove local secrets, logs, caches, raw datasets, exploratory notebooks, and large generated outputs. Future improvements could include automated tests, CI validation, and dashboard screenshots.

## My Contributions

- Designed the project structure around modular ETL domains.
- Built ingestion pipelines for trade, price, and sector-demand sources.
- Implemented transformation logic for analyst-ready KPI tables.
- Added validation checks for raw coverage, output schema, and KPI consistency.
- Generated export-volume, market-share, HHI, price benchmarking, and demand-by-sector outputs.
- Prepared this clean public version for portfolio and Partner's Day applications.
