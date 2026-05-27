# Architecture

This project follows a modular ETL pattern. Each business domain has its own folder under `src/`, with separate configuration, downloading or extraction, transformation, validation, and pipeline orchestration code.

## Ingestion

The ingestion layer collects source data from public market and trade datasets:

- `src/export_volume/downloader.py` fetches annual steel export totals from UN Comtrade.
- `src/tradeflow/downloader.py` fetches bilateral steel trade rows from UN Comtrade and can enrich European flows through Eurostat COMEXT.
- `src/steel_price/downloader.py` and `src/steel_price/sources/` collect benchmark steel price inputs from public price sources.
- `src/demand_by_sector/downloader.py` discovers and downloads World Steel Association annual report PDFs.

Local source files are written under `data/raw/` during private execution. That folder is ignored in the public repository because it can contain large third-party files and API extracts.

## Transformation

The transformation layer converts raw source formats into analytical tables:

- Trade data is normalized into exporter, destination, year, HS code, volume, value, and market-share fields.
- Export volumes are aggregated into annual kilotonne metrics and cohort-level shares.
- HHI inputs are converted from market-share facts into annual concentration scores.
- Steel prices are normalized to metric-tonne units and converted into EUR benchmark fields.
- Sector demand rows are standardized into sector share percentages and fractions.

Transformers live in `transformer.py` files inside each domain package.

## Validation

Each pipeline validates important assumptions before writing final outputs:

- Required columns are present.
- Expected years, reporters, sectors, or HS codes are represented.
- Numeric KPI fields are non-null where required.
- Market shares and HHI values stay within expected analytical ranges.
- Extracted PDF or API rows meet minimum coverage thresholds.

Validation logic lives in each domain's `validator.py` file.

## Output Generation

Private pipeline runs write full generated outputs under `data/processed/`. That directory is ignored for the public repository.

The public repository includes small safe examples under `data/processed_examples/`:

- `trade_flow_sample.csv`
- `export_volume_kpi_sample.csv`
- `market_share_sample.csv`
- `hhi_output_sample.csv`
- `steel_price_benchmark_sample.csv`
- `demand_by_sector_sample.csv`

These samples demonstrate final schemas and KPI calculations without publishing large raw datasets.

## Processed Datasets

The private processed layer is designed around reusable fact-style CSV outputs:

- `fact_steel_export_volume.csv`: annual exporter volume, cohort totals, market share, and growth.
- `bilateral_steel_trade_global.csv`: exporter-to-destination trade flows by HS code.
- `fact_export_market_share_by_country.csv`: exporter share and HHI contribution by year.
- `steel_export_hhi_by_year.csv`: annual market concentration score and concentration band.
- `fact_steel_price_levels.csv`: benchmark price levels normalized by product, region, currency, and metric tonne.
- `fact_steel_demand_by_sector.csv`: steel demand distribution by year and sector.

## Orchestration

`main.py` is the command-line entrypoint. Running `python main.py` executes the full ETL flow in dependency order:

1. Steel price benchmarking.
2. Export volume KPI generation.
3. HHI concentration calculation.
4. Bilateral trade-flow KPI generation.
5. Demand-by-sector extraction.

The optional `python main.py upload` command uploads selected processed CSVs to private Azure Blob Storage when local credentials are configured.
