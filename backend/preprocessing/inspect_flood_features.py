
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]

file_path = BASE_DIR / "datasets" / "processed" / "flood_candidate.csv"

df = pd.read_csv(file_path)

categorical_columns = df.select_dtypes(
    include=["object", "str"]
).columns

print("Categorical columns:", len(categorical_columns))

for col in categorical_columns:
    print("\nColumn:", col)
    print("Unique values:", df[col].nunique())
    print("Top values:")
    print(df[col].value_counts().head(10))

print("\nNumerical columns:",
      len(df.select_dtypes(include=["number"]).columns))

print("\nFeature inspection completed!")
