
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

input_path = (
    ROOT / "datasets" / "processed" /
    "flood_early_warning_candidate.csv"
)

output_path = (
    ROOT / "datasets" / "processed" /
    "flood_early_warning_v2.csv"
)

df = pd.read_csv(input_path)

print("Before removing leakage features:", df.shape)

# Remove features that describe the flood after it has started
remove_columns = [
    "Peak Flood Level (m)",
    "Num Peak FL",
    "Time to Peak (days)"
]

df = df.drop(columns=remove_columns, errors="ignore")

print("\nAfter removing features:", df.shape)

# Check rainfall features
rainfall_columns = [
    f"T{i}d" for i in range(1, 11)
]

print("\nRAINFALL FEATURE CHECK")

for col in rainfall_columns:
    if col in df.columns:
        print(f"\n{col}")
        print("Missing:", df[col].isnull().sum())
        print("Minimum:", df[col].min())
        print("Maximum:", df[col].max())
        print("Mean:", df[col].mean())

df.to_csv(output_path, index=False)

print("\nNew dataset saved successfully:")
print(output_path)
