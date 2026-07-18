# Data Versioning & Lineage Workflow

RecoMart uses **Git** for code + small config/schema files, and **DVC** for
large binary data artifacts (`data/raw/`, `data/processed/`), so the
repo stays lightweight while every dataset version is still reproducibly tied
to a git commit.

## Why DVC over committing data directly

- Parquet/DB files are binary and would bloat git history
- DVC stores a content-hash pointer (`*.dvc` file) in git, and the actual
  bytes in a separate cache/remote — `git checkout <commit>` restores the
  pointer, `dvc checkout` restores the matching data

## What's tracked

| Path | Tracked by | Contents |
|---|---|---|
| `data/raw.dvc` | DVC (data in `.dvc/cache`, pointer in git) | Raw ingested parquet, partitioned by source/type/date |
| `data/processed.dvc` | DVC | Cleaned/prepared parquet from Task 5 |
| `data/features/recomart_features.db` | Git (small SQLite file) | Engineered feature warehouse |
| All `.py` scripts, `schema.sql`, `feature_store.yaml`, `definitions.py` | Git | Pipeline code and schema/config |

## Metadata tracked per version

Every ingestion run stamps records with:
- **source** — which system produced the data (`clickstream`, `catalog_api`)
- **dt=YYYY-MM-DD partition** — ingestion date
- **run timestamp in filename** — exact UTC ingestion time (see [raw/README.md](raw/README.md))
- **computed_at** column in engineered features — when the feature was derived

## Workflow to version a new data drop

```bash
# 1. Run ingestion (writes new partitioned files under data/raw/)
python dataCollectionIngestion/scripts/ingest_ratings.py
python dataCollectionIngestion/scripts/ingest_products.py

# 2. Re-run prep/feature steps (writes new files under data/processed/)
python dataPreparation/prepare_and_eda.py
python featureEngineeringTransformation/build_features.py

# 3. Snapshot the new data version with DVC
dvc add data/raw data/processed

# 4. Commit the updated pointer files + code changes to git
git add data/raw.dvc data/processed.dvc
git commit -m "Data refresh: <describe what changed>"
```

Any earlier data version can be restored with `git checkout <commit> -- data/raw.dvc && dvc checkout`.
