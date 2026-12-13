
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]

input_file = BASE_DIR / "datasets" / "processed" / "flood_merged.csv"

df = pd.read_csv(input_file)

print("Original Shape:", df.shape)

# Remove columns with more than 50% missing values
missing_percentage = df.isnull().mean() * 100

columns_to_remove = missing_percentage[
    missing_percentage > 50
].index.tolist()

df = df.drop(columns=columns_to_remove)

# Remove identifier and possible data leakage columns
leakage_columns = [
    "EventID",
    "GaugeID",
    "Flood Volume (cumec)",
    "Peak Discharge Date",
    "Peak Discharge Q (cumec)"
]

df = df.drop(
    columns=[col for col in leakage_columns if col in df.columns]
)

print("\nRemoved Columns:")
print(columns_to_remove + [
    col for col in leakage_columns
    if col in pd.read_csv(input_file, nrows=0).columns
])

print("\nRemaining Shape:", df.shape)

print("\nRemaining Missing Values:")
print(
    df.isnull().sum()
    .sort_values(ascending=False)
    .head(15)
)

print("\nTarget Distribution:")
print(df["Flood Type"].value_counts())

output_dir = BASE_DIR / "datasets" / "processed"
output_file = output_dir / "flood_candidate.csv"

df.to_csv(output_file, index=False)

print("\nCandidate dataset saved successfully!")
print(output_file)
