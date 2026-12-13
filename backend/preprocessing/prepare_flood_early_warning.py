
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

input_path = ROOT / "datasets" / "processed" / "flood_candidate.csv"
output_path = ROOT / "datasets" / "processed" / "flood_early_warning_candidate.csv"

df = pd.read_csv(input_path)

print("Original dataset shape:", df.shape)

# Remove target and features that may only be known
# during or after a recorded flood event.
remove_columns = [
    "End Date",
    "Peak FL Date",
    "Event Duration (days)",
    "Recession Time (day)",
    "Peak Discharge Q",
    "Peak Discharge Date",
    "Flood Volume"
]

df = df.drop(columns=remove_columns, errors="ignore")

# Keep Start Date for now; it will be reviewed separately.
df.to_csv(output_path, index=False)

print("New dataset shape:", df.shape)
print("Remaining columns:")
print(df.columns.tolist())

print("\nSaved:", output_path)
