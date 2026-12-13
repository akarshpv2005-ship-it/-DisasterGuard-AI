
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
FLOOD_DIR = BASE_DIR / "datasets" / "flood"

# Load datasets
events = pd.read_csv(FLOOD_DIR / "floodevents_indofloods.csv")
catchment = pd.read_csv(
    FLOOD_DIR / "catchment_characteristics_indofloods.csv"
)
precipitation = pd.read_csv(
    FLOOD_DIR / "precipitation_variables_indofloods.csv"
)

print("Flood Events:", events.shape)
print("Catchment:", catchment.shape)
print("Precipitation:", precipitation.shape)

# Extract gauge ID from EventID
events["GaugeID"] = events["EventID"].str.rsplit("-", n=1).str[0]

# Merge event data with precipitation data
flood = pd.merge(
    events,
    precipitation,
    on="EventID",
    how="left"
)

# Merge catchment characteristics using GaugeID
flood = pd.merge(
    flood,
    catchment,
    on="GaugeID",
    how="left"
)

print("\nMerged dataset shape:", flood.shape)

# Check target variable
print("\nFlood Type distribution:")
print(flood["Flood Type"].value_counts(dropna=False))

# Check missing values
print("\nMissing values:")
print(flood.isnull().sum().sort_values(ascending=False).head(15))

# Save merged dataset
output_dir = BASE_DIR / "datasets" / "processed"
output_dir.mkdir(parents=True, exist_ok=True)

output_file = output_dir / "flood_merged.csv"
flood.to_csv(output_file, index=False)

print("\nFlood preprocessing completed!")
print("Saved to:", output_file)
