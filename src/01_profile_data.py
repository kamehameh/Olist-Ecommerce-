"""Profile all Olist CSV files and save inventory/missingness reports."""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "outputs" / "tables"
OUT.mkdir(parents=True, exist_ok=True)

if not RAW.exists():
    raise FileNotFoundError(f"Raw data folder not found: {RAW}")

csv_files = sorted(RAW.glob("*.csv"))
if not csv_files:
    raise FileNotFoundError(
        f"No CSV files found in {RAW}. Extract the Olist ZIP into data/raw/."
    )

inventory, missingness = [], []

for path in csv_files:
    # Read once for an accurate row/column profile. Olist files fit comfortably in memory.
    df = pd.read_csv(path)
    inventory.append({
        "dataset": path.name,
        "rows": len(df),
        "columns": len(df.columns),
        "duplicate_rows": int(df.duplicated().sum()),
        "memory_mb": round(df.memory_usage(deep=True).sum() / 1024**2, 2)
    })
    for col in df.columns:
        missingness.append({
            "dataset": path.name,
            "column": col,
            "missing_count": int(df[col].isna().sum()),
            "missing_pct": round(df[col].isna().mean() * 100, 2),
            "dtype": str(df[col].dtype)
        })

inventory_df = pd.DataFrame(inventory).sort_values("rows", ascending=False)
missing_df = pd.DataFrame(missingness).sort_values(
    ["dataset", "missing_pct"], ascending=[True, False]
)

inventory_df.to_csv(OUT / "dataset_inventory.csv", index=False)
missing_df.to_csv(OUT / "missingness_profile.csv", index=False)

print("\nDATASET INVENTORY")
print(inventory_df.to_string(index=False))
print("\nTop missingness rows")
print(missing_df[missing_df["missing_count"] > 0].head(25).to_string(index=False))
print(f"\nSaved reports to: {OUT}")
