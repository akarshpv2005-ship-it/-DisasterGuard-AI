
from pathlib import Path
import pandas as pd
from sklearn.metrics import accuracy_score
from sklearn.dummy import DummyClassifier

ROOT = Path(__file__).resolve().parents[2]

path = ROOT / "datasets" / "processed" / "flood_early_warning_with_gauge.csv"

df = pd.read_csv(path)
df["Start Date"] = pd.to_datetime(df["Start Date"], errors="coerce")
df = df.dropna(subset=["Start Date", "Flood Type"])

df["Year"] = df["Start Date"].dt.year

train = df[df["Year"] <= 2015].copy()
test = df[(df["Year"] >= 2016) & (df["Year"] <= 2020)].copy()

# Baseline: always predicts the most common training class
baseline = DummyClassifier(strategy="most_frequent")
baseline.fit(train[["Year"]], train["Flood Type"])

predictions = baseline.predict(test[["Year"]])

print("===== BASELINE MODEL =====")
print("Baseline accuracy:", round(
    accuracy_score(test["Flood Type"], predictions) * 100, 2
), "%")

print("\n===== TARGET DISTRIBUTION =====")
print("Training:")
print(train["Flood Type"].value_counts())

print("\nTesting:")
print(test["Flood Type"].value_counts())

print("\n===== POSSIBLE FEATURE REVIEW =====")

feature_columns = [
    col for col in df.columns
    if col not in ["Flood Type", "EventID", "GaugeID", "Start Date", "Year"]
]

for col in feature_columns:
    name = col.lower()

    if any(word in name for word in [
        "peak", "duration", "recession", "discharge",
        "flood volume", "hdi", "gdp", "event"
    ]):
        print(col)
