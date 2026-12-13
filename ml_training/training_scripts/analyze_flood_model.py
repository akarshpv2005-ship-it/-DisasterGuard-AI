import joblib
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

model = joblib.load(
    ROOT / "backend/models/trained/flood_model.pkl"
)

preprocessor = joblib.load(
    ROOT / "backend/models/trained/flood_preprocessor.pkl"
)

# Get feature names after preprocessing
feature_names = preprocessor.get_feature_names_out()

# Get feature importance
importance = model.feature_importances_

# Create a DataFrame
importance_df = pd.DataFrame({
    "Feature": feature_names,
    "Importance": importance
})

# Sort by importance
importance_df = importance_df.sort_values(
    by="Importance",
    ascending=False
)

print("\nTOP 15 IMPORTANT FLOOD FEATURES")
print(importance_df.head(15).to_string(index=False))

# Save results
importance_df.to_csv(
    ROOT / "datasets/processed/flood_feature_importance.csv",
    index=False
)

print("\nFeature importance saved successfully!")