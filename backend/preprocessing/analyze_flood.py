
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]

file_path = BASE_DIR / "datasets" / "processed" / "flood_merged.csv"

df = pd.read_csv(file_path)

print("Dataset Shape:", df.shape)

print("\nTarget Distribution:")
print(df["Flood Type"].value_counts())

print("\nMissing Percentage:")
missing = (df.isnull().mean() * 100).sort_values(ascending=False)

print(missing[missing > 0].round(2).to_string())

print("\nColumns with 100% Missing Values:")
print(missing[missing == 100].index.tolist())

print("\nDuplicate Rows:", df.duplicated().sum())

print("\nData Types:")
print(df.dtypes.value_counts())

print("\nFlood Dataset Analysis Completed!")
