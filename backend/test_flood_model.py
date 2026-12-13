import joblib
import pandas as pd
from pathlib import Path

# Load trained model files
BASE_DIR = Path(__file__).resolve().parent

model = joblib.load(
    BASE_DIR / "models" / "trained" / "flood_model.pkl"
)

preprocessor = joblib.load(
    BASE_DIR / "models" / "trained" / "flood_preprocessor.pkl"
)

label_encoder = joblib.load(
    BASE_DIR / "models" / "trained" / "flood_label_encoder.pkl"
)

# Load the original dataset
DATA_PATH = BASE_DIR.parent / "datasets" / "processed" / "flood_candidate.csv"
df = pd.read_csv(DATA_PATH)

# Select one existing record for testing
sample = df.drop(
    columns=[
        "Flood Type",
        "Start Date",
        "End Date",
        "Peak FL Date"
    ],
    errors="ignore"
).iloc[[0]].copy()

# Apply the same date feature engineering used during training
start_date = pd.to_datetime(df.loc[[0], "Start Date"])

sample["Start_Month"] = start_date.dt.month.values
sample["Start_Year"] = start_date.dt.year.values
sample["Start_Day"] = start_date.dt.day.values

# Transform and predict
sample_processed = preprocessor.transform(sample)

prediction = model.predict(sample_processed)
probabilities = model.predict_proba(sample_processed)

predicted_label = label_encoder.inverse_transform(prediction)[0]

print("\n----- FLOOD PREDICTION RESULT -----")
print("Predicted Flood Category:", predicted_label)

for label, probability in zip(
    label_encoder.classes_,
    probabilities[0]
):
    print(f"{label}: {probability * 100:.2f}%")