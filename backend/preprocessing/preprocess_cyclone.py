
import pandas as pd
from pathlib import Path

# Project paths
BASE_DIR = Path(__file__).resolve().parents[2]

INPUT_FILE = (
    BASE_DIR / "datasets" / "cyclone"
    / "ibtracs.NI.list.v04r01.csv"
)

OUTPUT_DIR = BASE_DIR / "datasets" / "processed"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_FILE = OUTPUT_DIR / "cyclone_cleaned.csv"

print("Loading cyclone dataset...")

# Read original dataset
df = pd.read_csv(INPUT_FILE, low_memory=False)

print("Original shape:", df.shape)

# Remove the first row containing measurement units
df = df.iloc[1:].copy()

# Select useful features for initial risk analysis
selected_columns = [
    "SID",
    "SEASON",
    "BASIN",
    "SUBBASIN",
    "NAME",
    "ISO_TIME",
    "NATURE",
    "LAT",
    "LON",
    "WMO_WIND",
    "WMO_PRES",
    "DIST2LAND",
    "STORM_SPEED",
    "STORM_DIR"
]

df = df[selected_columns].copy()

# Convert numerical columns
numeric_columns = [
    "SEASON", "LAT", "LON", "WMO_WIND",
    "WMO_PRES", "DIST2LAND", "STORM_SPEED",
    "STORM_DIR"
]

for col in numeric_columns:
    df[col] = pd.to_numeric(df[col], errors="coerce")

# Convert date column
df["ISO_TIME"] = pd.to_datetime(
    df["ISO_TIME"], errors="coerce", utc=True
)

# Remove records without essential location and time
df = df.dropna(
    subset=["ISO_TIME", "LAT", "LON"]
)

# Remove invalid geographical coordinates
df = df[
    df["LAT"].between(-90, 90)
    & df["LON"].between(-180, 180)
].copy()

# Save cleaned dataset
df.to_csv(OUTPUT_FILE, index=False)

print("\nCyclone preprocessing completed!")
print("Cleaned shape:", df.shape)
print("Saved to:", OUTPUT_FILE)

print("\nMissing values:")
print(df.isnull().sum())

print("\nFirst five cleaned records:")
print(df.head())
