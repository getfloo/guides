# Validate a Parquet artifact before import

From the repo root, run `uv run --no-project --python 3.12 --with pyarrow==19.0.1 python parquet-schema/check.py`. Expect a quantity type error and exactly one subsequently accepted row. The script cleans up its local files and runs no hosted sandbox.
