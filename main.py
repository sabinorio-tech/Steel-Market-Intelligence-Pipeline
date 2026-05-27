from __future__ import annotations

import sys


def main() -> None:
    command = sys.argv[1] if len(sys.argv) > 1 else "all"

    if command == "all":
        from src.demand_by_sector.pipeline import run_pipeline as run_demand_by_sector
        from src.export_volume.pipeline import run_pipeline as run_export_volume
        from src.hhi_exports.pipeline import run_pipeline as run_hhi_exports
        from src.steel_price.pipeline import run_pipeline as run_steel_price
        from src.tradeflow.pipeline import run_pipeline as run_tradeflow

        # Run the analytical ETL stages in dependency order.
        run_steel_price()
        run_export_volume()
        run_hhi_exports()
        run_tradeflow()
        run_demand_by_sector()
        return

    if command == "upload":
        from src.blob_upload import upload_final_csvs

        # Optional delivery step for private Azure Blob Storage deployments.
        upload_final_csvs()
        return

    if command == "steel-price":
        from src.steel_price.pipeline import main as steel_price_main

        sys.argv = [sys.argv[0], *sys.argv[2:]]
        steel_price_main()
        return

    if command == "export-volume":
        from src.export_volume.pipeline import main as export_volume_main

        sys.argv = [sys.argv[0], *sys.argv[2:]]
        export_volume_main()
        return

    if command == "tradeflow":
        from src.tradeflow.pipeline import main as tradeflow_main

        sys.argv = [sys.argv[0], *sys.argv[2:]]
        tradeflow_main()
        return

    if command == "hhi-exports":
        from src.hhi_exports.pipeline import main as hhi_exports_main

        sys.argv = [sys.argv[0], *sys.argv[2:]]
        hhi_exports_main()
        return

    if command == "demand-by-sector":
        from src.demand_by_sector.pipeline import main as demand_by_sector_main

        sys.argv = [sys.argv[0], *sys.argv[2:]]
        demand_by_sector_main()
        return

    # Backward compatibility: `python main.py --local-pdf ...` still runs steel-price.
    if command.startswith("-"):
        from src.steel_price.pipeline import main as steel_price_main

        steel_price_main()
        return

    valid = "all, steel-price, export-volume, tradeflow, hhi-exports, demand-by-sector, upload"
    raise SystemExit(f"Unknown pipeline '{command}'. Expected one of: {valid}")


if __name__ == "__main__":
    main()
