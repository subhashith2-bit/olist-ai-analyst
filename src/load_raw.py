import duckdb
import pathlib

RAW = pathlib.Path("data/raw")

if not RAW.is_dir():
    raise FileNotFoundError(f"Raw data directory not found: {RAW}")

csv_files = list(RAW.glob("*.csv"))

if len(csv_files) != 9:
    raise RuntimeError(
        f"Expected 9 CSV files, found {len(csv_files)} in {RAW}"
    )

con = duckdb.connect("olist.duckdb")

for f in sorted(csv_files):
    name = f.stem.replace("olist_", "").replace("_dataset", "")

    con.execute(
        f"""
        CREATE OR REPLACE TABLE raw_{name} AS
        SELECT *
        FROM read_csv_auto('{f.as_posix()}')
        """
    )

    n = con.execute(
        f"SELECT COUNT(*) FROM raw_{name}"
    ).fetchone()[0]

    print(f"raw_{name}: {n:,} rows")