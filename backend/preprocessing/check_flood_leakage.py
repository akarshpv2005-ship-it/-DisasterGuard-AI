import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

file_path = ROOT / "datasets" / "processed" / "flood_candidate.csv"

df = pd.read_csv(file_path)

print("\nFLOOD DATASET FEATURE CHECK")
print("=" * 60)

columns_to_check = [
    "Start Date",
    "End Date",
    "Peak FL Date",
    "Event Duration (days)",
    "Recession Time (day)",
    "Annual Precipitation",
    "Peak Discharge Q",
    "Flood Volume"
]

for column in columns_to_check:
    if column in df.columns:
        print(f"\n{column}")
        print("Data type:", df[column].dtype)
        print("Missing values:", df[column].isnull().sum())
        print("Sample values:")
        print(df[column].head(5).to_list())

print("\nDataset shape:", df.shape)