
import pandas as pd
import joblib

from pathlib import Path
from sklearn.model_selection import GroupShuffleSplit
from sklearn.preprocessing import LabelEncoder, OneHotEncoder
from sklearn.impute import SimpleImputer
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix
)
from xgboost import XGBClassifier

ROOT = Path(__file__).resolve().parents[2]

DATA_PATH = (
    ROOT / "datasets" / "processed" /
    "flood_early_warning_with_gauge.csv"
)

SAVE_DIR = ROOT / "backend" / "models" / "trained"
SAVE_DIR.mkdir(parents=True, exist_ok=True)

# 1. Load dataset
df = pd.read_csv(DATA_PATH)

print("Dataset shape:", df.shape)

# 2. Separate target and gauge groups
y = df["Flood Type"]
groups = df["GaugeID"]

# Remove target and identifiers from model inputs
X = df.drop(
    columns=["Flood Type", "EventID", "GaugeID", "Start Date"],
    errors="ignore"
)

# 3. Encode target
label_encoder = LabelEncoder()
y_encoded = label_encoder.fit_transform(y)

print("\nClasses:", label_encoder.classes_)

# 4. Separate numerical and categorical columns
numerical_columns = X.select_dtypes(
    include=["int64", "float64"]
).columns.tolist()

categorical_columns = X.select_dtypes(
    include=["object", "category", "bool"]
).columns.tolist()

# 5. Preprocessing
numerical_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median"))
])

categorical_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("encoder", OneHotEncoder(handle_unknown="ignore"))
])

preprocessor = ColumnTransformer([
    ("num", numerical_pipeline, numerical_columns),
    ("cat", categorical_pipeline, categorical_columns)
])

# 6. Split by gauge station
splitter = GroupShuffleSplit(
    n_splits=1,
    test_size=0.20,
    random_state=42
)

train_idx, test_idx = next(
    splitter.split(X, y_encoded, groups=groups)
)

X_train = X.iloc[train_idx]
X_test = X.iloc[test_idx]

y_train = y_encoded[train_idx]
y_test = y_encoded[test_idx]

print("\nTraining records:", len(X_train))
print("Testing records:", len(X_test))

print(
    "Training gauges:",
    groups.iloc[train_idx].nunique()
)

print(
    "Testing gauges:",
    groups.iloc[test_idx].nunique()
)

# Confirm no station overlap
train_gauges = set(groups.iloc[train_idx])
test_gauges = set(groups.iloc[test_idx])

print("Gauge overlap:", len(train_gauges.intersection(test_gauges)))

# 7. Fit preprocessing
X_train_processed = preprocessor.fit_transform(X_train)
X_test_processed = preprocessor.transform(X_test)

# 8. Train XGBoost
model = XGBClassifier(
    n_estimators=150,
    max_depth=4,
    learning_rate=0.05,
    subsample=0.8,
    colsample_bytree=0.8,
    eval_metric="logloss",
    random_state=42,
    n_jobs=-1,
    tree_method="hist"
)

model.fit(X_train_processed, y_train)

# 9. Predictions
y_pred = model.predict(X_test_processed)

# 10. Evaluation
print("\n===== GAUGE-SEPARATED FLOOD MODEL =====")

print(
    "\nAccuracy:",
    round(accuracy_score(y_test, y_pred) * 100, 2),
    "%"
)

print("\nClassification Report:")
print(
    classification_report(
        y_test,
        y_pred,
        labels=[0, 1],
        target_names=label_encoder.classes_,
        zero_division=0
    )
)

print("\nConfusion Matrix:")
print(confusion_matrix(y_test, y_pred, labels=[0, 1]))

# 11. Save separate artifacts
joblib.dump(model, SAVE_DIR / "flood_group_model.pkl")
joblib.dump(preprocessor, SAVE_DIR / "flood_group_preprocessor.pkl")
joblib.dump(label_encoder, SAVE_DIR / "flood_group_label_encoder.pkl")

print("\nModel and preprocessing files saved successfully!")
