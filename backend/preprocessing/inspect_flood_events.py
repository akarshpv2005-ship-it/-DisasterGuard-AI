
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

file_path = (
    ROOT / "datasets" / "flood" /
    "floodevents_indofloods.csv"
)

df = pd.read_csv(file_path)

print("\nFLOOD EVENTS DATASET")
print("=" * 60)

print("\nShape:", df.shape)

print("\nColumn names:")
print(df.columns.tolist())

print("\nFirst 5 records:")
print(df.head().to_string(index=False))

print("\nData types:")
print(df.dtypes.to_string())

# Check event identifiers
for col in ["EventID", "Start Date", "Flood Type"]:
    if col in df.columns:
        print(f"\n{col} information:")
        print("Unique values:", df[col].nunique())
        print(df[col].head().to_list())

if "EventID" in df.columns:
    gauge_ids = df["EventID"].astype(str).str.rsplit("-", n=1).str[0]
    print("\nUnique gauge stations:", gauge_ids.nunique())
