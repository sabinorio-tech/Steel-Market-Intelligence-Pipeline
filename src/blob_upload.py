from __future__ import annotations

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except ModuleNotFoundError:
    load_dotenv = None


DEFAULT_BLOB_PREFIX = ""
PROCESSED_DATA_DIR = Path("data/processed")

FINAL_CSV_PATHS = (
    Path("data/processed/steel_prices/fact_steel_price_levels.csv"),
    Path("data/processed/steel_prices/fact_steel_live_prices.csv"),
    Path("data/processed/steel_prices/fact_steel_price_indices.csv"),
    Path("data/processed/steel_prices/fact_scrap_prices.csv"),
    Path("data/processed/export_volume/fact_steel_export_volume.csv"),
    Path("data/processed/export_volume/steel_exports_volume_kpi.csv"),
    Path("data/processed/export_volume/steel_share_change_volume_kpi.csv"),
    Path("data/processed/hhi_exports/fact_export_market_share_by_country.csv"),
    Path("data/processed/hhi_exports/steel_export_hhi_by_year.csv"),
    Path("data/processed/hhi_exports/hhi_contribution_timeline.csv"),
    Path("data/processed/trade_flows/bilateral_steel_trade_global.csv"),
    Path("data/processed/trade_flows/austria_market_share.csv"),
    Path("data/processed/demand_by_sector/fact_steel_demand_by_sector.csv"),
)


def _load_env(env_path: Path | str) -> None:
    if load_dotenv is not None:
        load_dotenv(env_path)


def _normalize_prefix(prefix: str) -> str:
    cleaned = prefix.strip().strip("/")
    if not cleaned:
        return ""
    return f"{cleaned}/"


def upload_final_csvs(
    csv_paths: tuple[Path, ...] = FINAL_CSV_PATHS,
    env_path: Path | str = ".env",
) -> bool:
    """Upload final CSV outputs to Azure Blob Storage."""
    _load_env(env_path)

    connection_string = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
    container_name = os.getenv("AZURE_CONTAINER_NAME")
    blob_prefix = _normalize_prefix(os.getenv("AZURE_BLOB_PREFIX", DEFAULT_BLOB_PREFIX))

    if not connection_string:
        print("[blob upload] ERROR: AZURE_STORAGE_CONNECTION_STRING is not set. Skipping upload.")
        return False

    if not container_name:
        print("[blob upload] ERROR: AZURE_CONTAINER_NAME is not set. Skipping upload.")
        return False

    try:
        from azure.core.exceptions import AzureError
        from azure.storage.blob import BlobServiceClient
    except ModuleNotFoundError as exc:
        print(f"[blob upload] ERROR: Missing Azure dependency: {exc}. Run pip install -r requirements.txt.")
        return False

    try:
        blob_service_client = BlobServiceClient.from_connection_string(connection_string)
        container_client = blob_service_client.get_container_client(container_name)
    except (AzureError, ValueError) as exc:
        print(f"[blob upload] ERROR: Could not connect to Azure Blob Storage: {exc}")
        return False

    uploaded_count = 0
    failed_count = 0
    skipped_count = 0

    print(f"[blob upload] Uploading CSV files to container '{container_name}' under '{blob_prefix}'.")

    for csv_path in csv_paths:
        if not csv_path.exists():
            print(f"[blob upload] WARNING: Missing file skipped: {csv_path}")
            skipped_count += 1
            continue

        try:
            relative_blob_path = csv_path.relative_to(PROCESSED_DATA_DIR)
        except ValueError:
            relative_blob_path = Path(csv_path.name)

        blob_name = f"{blob_prefix}{relative_blob_path.as_posix()}"

        try:
            with csv_path.open("rb") as csv_file:
                container_client.upload_blob(name=blob_name, data=csv_file, overwrite=True)
        except (AzureError, OSError) as exc:
            print(f"[blob upload] ERROR: Failed to upload {csv_path} -> {blob_name}: {exc}")
            failed_count += 1
            continue

        print(f"[blob upload] SUCCESS: Uploaded {csv_path} -> {blob_name}")
        uploaded_count += 1

    print(
        "[blob upload] Finished: "
        f"{uploaded_count} uploaded, {skipped_count} skipped, {failed_count} failed."
    )
    return failed_count == 0
