"""Reconcile disclosed reserves; deliberately does not infer available liquidity."""
import argparse
import csv
import json
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def reconcile(positions_path, metadata_path):
    meta = json.loads(Path(metadata_path).read_text(encoding="utf-8"))
    if meta["currency"] != "USD":
        raise ValueError("Expected USD")
    as_of = datetime.fromisoformat(meta["as_of_utc"].replace("Z", "+00:00")).date()
    locations, categories, seen = defaultdict(int), defaultdict(int), set()
    with Path(positions_path).open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            ident = row["position_id"]
            if not ident or ident in seen:
                raise ValueError(f"Missing or duplicate position_id: {ident}")
            seen.add(ident)
            value = int(row["fair_value_usd"])
            kind = row["asset_type"]
            if kind not in {"treasury", "overnight_reverse_repo", "cash", "net_settlement_adjustment"}:
                raise ValueError(f"Unknown asset class: {kind}")
            if row["reserve_location"] not in {"circle_reserve_fund", "other_reserves"}:
                raise ValueError("Unknown reserve location")
            if value < 0 and kind != "net_settlement_adjustment":
                raise ValueError(f"Negative asset value: {ident}")
            if kind == "treasury":
                if not row["maturity_date"] or date.fromisoformat(row["maturity_date"]) <= as_of:
                    raise ValueError(f"Invalid treasury maturity: {ident}")
            if row["provenance"] != "disclosed":
                raise ValueError("Public snapshot must contain disclosed figures only")
            locations[row["reserve_location"]] += value
            categories[kind] += value
    total = sum(locations.values())
    checks = {
        "total_matches": total == meta["reported_reserves_usd"],
        "fund_matches": locations["circle_reserve_fund"] == meta["reported_fund_net_assets_usd"],
        "other_matches": locations["other_reserves"] == meta["reported_other_net_assets_usd"],
    }
    if not all(checks.values()):
        raise ValueError(f"Reserve reconciliation failed: {checks}")
    circulation = meta["reported_circulation_usd"]
    if circulation <= 0:
        raise ValueError("Reported circulation must be positive")
    return {
        "as_of_utc": meta["as_of_utc"],
        "position_count": len(seen),
        "reserve_usd": total,
        "reported_circulation_usd": circulation,
        "disclosed_reserve_surplus_usd": total - circulation,
        "disclosed_coverage_pct": str((Decimal(total) / Decimal(circulation) * 100).quantize(Decimal("0.0001"))),
        "by_location_usd": dict(locations),
        "by_category_usd": dict(categories),
        "checks": checks,
        "simulation_ready": False,
        "available_cash_usd": None,
        "warning": "Look-through fair values and disclosure-defined circulation only; operational access, payable claims and cash timing are unverified."
    }

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--positions", type=Path, default=ROOT / "data/public/usdc_2026-04-30_positions.csv")
    parser.add_argument("--metadata", type=Path, default=ROOT / "data/public/usdc_2026-04-30_metadata.json")
    args = parser.parse_args()
    print(json.dumps(reconcile(args.positions, args.metadata), indent=2))
