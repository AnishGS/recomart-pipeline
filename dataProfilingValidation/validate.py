"""
Data profiling & validation for RecoMart's raw ratings and products data.

Checks: missing values, duplicate entries, schema mismatch, range/format checks.
Reads the latest partition of each raw dataset and writes a JSON quality report
plus a human-readable Markdown summary under this folder.
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
REPORTS_DIR = PROJECT_ROOT / "data" / "reports" / "quality"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

RATINGS_SCHEMA = {"user_id": "int64", "item_id": "int64", "rating": "int64", "timestamp": "int64"}
PRODUCTS_SCHEMA = {
    "product_id": "int64", "title": "object", "release_date": "object",
    "category": "object", "genres": "object",
}


def latest_partition_file(source: str, data_type: str) -> Path:
    base = RAW_DIR / source / data_type
    partitions = sorted(base.glob("dt=*"))
    if not partitions:
        raise FileNotFoundError(f"No partitions found under {base}")
    latest = partitions[-1]
    files = sorted(latest.glob("*.parquet"))
    if not files:
        raise FileNotFoundError(f"No parquet files found under {latest}")
    return files[-1]


def check_schema(df: pd.DataFrame, expected: dict, name: str) -> dict:
    actual = {col: str(dtype) for col, dtype in df.dtypes.items()}
    missing_cols = sorted(set(expected) - set(actual))
    extra_cols = sorted(set(actual) - set(expected))
    type_mismatches = {
        col: {"expected": expected[col], "actual": actual[col]}
        for col in expected
        if col in actual and actual[col] != expected[col]
    }
    return {
        "dataset": name,
        "missing_columns": missing_cols,
        "extra_columns": extra_cols,
        "type_mismatches": type_mismatches,
        "schema_ok": not missing_cols and not type_mismatches,
    }


def check_missing_and_duplicates(df: pd.DataFrame) -> dict:
    return {
        "row_count": int(len(df)),
        "missing_values_by_column": {c: int(n) for c, n in df.isna().sum().items() if n > 0},
        "total_missing_cells": int(df.isna().sum().sum()),
        "duplicate_rows": int(df.duplicated().sum()),
    }


def check_ratings_ranges(df: pd.DataFrame) -> dict:
    issues = {}
    out_of_range = df[(df["rating"] < 1) | (df["rating"] > 5)]
    issues["rating_out_of_1_5"] = int(len(out_of_range))
    issues["negative_timestamp"] = int((df["timestamp"] < 0).sum())
    issues["duplicate_user_item_pairs"] = int(df.duplicated(subset=["user_id", "item_id"]).sum())
    return issues


def check_products_format(df: pd.DataFrame) -> dict:
    issues = {}
    issues["blank_title"] = int((df["title"].str.strip() == "").sum())
    bad_dates = df["release_date"].isna() | (df["release_date"].str.strip() == "")
    issues["missing_release_date"] = int(bad_dates.sum())
    issues["duplicate_product_id"] = int(df.duplicated(subset=["product_id"]).sum())
    return issues


def run() -> dict:
    ratings_path = latest_partition_file("clickstream", "ratings")
    products_path = latest_partition_file("catalog_api", "products")

    ratings = pd.read_parquet(ratings_path)
    products = pd.read_parquet(products_path)

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "ratings": {
            "source_file": str(ratings_path),
            "schema": check_schema(ratings, RATINGS_SCHEMA, "ratings"),
            "completeness": check_missing_and_duplicates(ratings),
            "range_checks": check_ratings_ranges(ratings),
        },
        "products": {
            "source_file": str(products_path),
            "schema": check_schema(products, PRODUCTS_SCHEMA, "products"),
            "completeness": check_missing_and_duplicates(products),
            "format_checks": check_products_format(products),
        },
    }
    return report


def to_markdown(report: dict) -> str:
    lines = [f"# RecoMart Data Quality Report", "", f"Generated: {report['generated_at']}", ""]
    for name in ("ratings", "products"):
        section = report[name]
        lines.append(f"## {name.capitalize()}")
        lines.append(f"- Source file: `{section['source_file']}`")
        schema = section["schema"]
        lines.append(f"- Schema OK: **{schema['schema_ok']}**")
        if schema["missing_columns"]:
            lines.append(f"  - Missing columns: {schema['missing_columns']}")
        if schema["type_mismatches"]:
            lines.append(f"  - Type mismatches: {schema['type_mismatches']}")
        comp = section["completeness"]
        lines.append(f"- Row count: {comp['row_count']}")
        lines.append(f"- Total missing cells: {comp['total_missing_cells']}")
        lines.append(f"- Duplicate rows: {comp['duplicate_rows']}")
        if comp["missing_values_by_column"]:
            lines.append(f"  - Missing by column: {comp['missing_values_by_column']}")
        extra_key = "range_checks" if name == "ratings" else "format_checks"
        lines.append(f"- {'Range' if name == 'ratings' else 'Format'} checks:")
        for k, v in section[extra_key].items():
            lines.append(f"  - {k}: {v}")
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    report = run()
    json_path = REPORTS_DIR / "data_quality_report.json"
    md_path = REPORTS_DIR / "data_quality_report.md"
    json_path.write_text(json.dumps(report, indent=2))
    md_path.write_text(to_markdown(report))
    print(f"Wrote {json_path}")
    print(f"Wrote {md_path}")

    schema_failures = [
        report[n]["schema"]["dataset"] for n in ("ratings", "products") if not report[n]["schema"]["schema_ok"]
    ]
    if schema_failures:
        print(f"SCHEMA VALIDATION FAILED for: {schema_failures}", file=sys.stderr)
        sys.exit(1)
