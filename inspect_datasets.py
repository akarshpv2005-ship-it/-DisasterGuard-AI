
import pandas as pd
import json
from pathlib import Path

BASE_DIR = Path(__file__).parent / "datasets"

print("\n========== DATASET EXPLORATION ==========\n")

# CSV datasets
csv_files = [
    ("Cyclone", "cyclone/ibtracs.NI.list.v04r01.csv"),
    ("Earthquake", "earthquake/earthquake.csv"),
    ("Flood Events", "flood/floodevents_indofloods.csv"),
    ("Flood Catchment", "flood/catchment_characteristics_indofloods.csv"),
    ("Flood Precipitation", "flood/precipitation_variables_indofloods.csv"),
    ("Forest Fire", "forest_fire/forestfires.csv"),
    ("Landslide", "landslide/landslide.csv")
]

for name, relative_path in csv_files:
    file_path = BASE_DIR / relative_path

    print(f"\n{'=' * 55}")
    print(f"DATASET: {name}")
    print("=" * 55)

    if not file_path.exists():
        print("File not found!")
        continue

    try:
        df = pd.read_csv(file_path, low_memory=False)

        print("Rows:", df.shape[0])
        print("Columns:", df.shape[1])
        print("\nColumn Names:")
        print(df.columns.tolist())

        print("\nFirst 5 Records:")
        print(df.head())

        print("\nMissing Values:")
        print(df.isnull().sum().head(20))

    except Exception as e:
        print("Error:", e)

# Tsunami GeoJSON
print("\n" + "=" * 55)
print("DATASET: TSUNAMI")
print("=" * 55)

tsunami_path = BASE_DIR / "tsunami" / "tsunami.geojson"

try:
    with open(tsunami_path, "r", encoding="utf-8") as file:
        data = json.load(file)

    df = pd.json_normalize(data["features"], sep="_")

    print("Rows:", df.shape[0])
    print("Columns:", df.shape[1])
    print("\nColumn Names:")
    print(df.columns.tolist())

    print("\nFirst 5 Records:")
    print(df.head())

except Exception as e:
    print("Error:", e)

print("\n========== EXPLORATION COMPLETED ==========")
