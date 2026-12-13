
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

features_path = (
    ROOT / "datasets" / "processed" /
    "flood_early_warning_v2.csv"
)

events_path = (
    ROOT / "datasets" / "flood" /
    "floodevents_indofloods.csv"
)

output_path = (
    ROOT / "datasets" / "processed" /
    "flood_early_warning_with_gauge.csv"
)

# Load both datasets
df = pd.read_csv(features_path)
events = pd.read_csv(events_path)

# Verify that both files have matching records
if len(df) != len(events):
    raise ValueError("Row counts do not match. Check the dataset merge.")

if not (
    df["Start Date"].astype(str).reset_index(drop=True)
    == events["Start Date"].astype(str).reset_index(drop=True)
).all():
    raise ValueError("Start dates do not match. Do not merge by row order.")

if not (
    df["Flood Type"].astype(str).reset_index(drop=True)
    == events["Flood Type"].astype(str).reset_index(drop=True)
).all():
    raise ValueError("Flood labels do not match. Do not merge by row order.")

# Recover event and gauge information
df["EventID"] = events["EventID"].values

df["GaugeID"] = (
    df["EventID"].astype(str)
    .str.rsplit("-", n=1)
    .str[0]
)

# Convert dates
df["Start Date"] = pd.to_datetime(
    df["Start Date"],
    errors="coerce"
)

print("\nGAUGE-AWARE DATASET")
print("=" * 50)

print("Dataset shape:", df.shape)
print("Unique gauges:", df["GaugeID"].nunique())

print("\nDate range:")
print("First date:", df["Start Date"].min())
print("Last date:", df["Start Date"].max())

print("\nFlood class distribution:")
print(df["Flood Type"].value_counts())

print("\nEvents per gauge (top 10):")
print(df["GaugeID"].value_counts().head(10))

# Save
df.to_csv(output_path, index=False)

print("\nSaved successfully:")
print(output_path)
