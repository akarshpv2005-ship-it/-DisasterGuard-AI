
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

file_path = (
    ROOT / "datasets" / "flood" /
    "precipitation_variables_indofloods.csv"
)

df = pd.read_csv(file_path)

print("\nPRECIPITATION DATASET")
print("=" * 60)

print("\nShape:", df.shape)

print("\nColumn names:")
print(df.columns.tolist())

print("\nFirst 10 records:")
print(df.head(10).to_string(index=False))

print("\nData types:")
print(df.dtypes.to_string())

print("\nMissing values:")
print(df.isnull().sum().to_string())
