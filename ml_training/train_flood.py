print("FLOOD TRAINING SCRIPT STARTED!", flush=True)
import pandas as pd
import numpy as np
import joblib
import time

from pathlib import Path

from sklearn.model_selection import train_test_split
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder, LabelEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline

from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    precision_score,
    recall_score,
    f1_score
)

from xgboost import XGBClassifier


# ==========================================
# STEP 1: PROJECT PATH
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[2]

DATA_FILE = (
    BASE_DIR / "datasets" / "processed" / "flood_candidate.csv"
)

OUTPUT_DIR = (
    BASE_DIR / "backend" / "models" / "trained"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

print("\n====================================", flush=True)
print(" FLOOD SEVERITY CLASSIFICATION MODEL", flush=True)
print("====================================", flush=True)


# ==========================================
# STEP 2: LOAD DATASET
# ==========================================

print("\nSTEP 1: Loading flood dataset...", flush=True)

df = pd.read_csv(DATA_FILE)

print("Dataset loaded successfully!", flush=True)
print("Original dataset shape:", df.shape, flush=True)


# ==========================================
# STEP 3: DATE PREPROCESSING
# ==========================================

print("\nSTEP 2: Processing date features...", flush=True)

df["Start Date"] = pd.to_datetime(
    df["Start Date"],
    errors="coerce"
)

date_features = pd.DataFrame({
    "Start_Month": df["Start Date"].dt.month,
    "Start_Year": df["Start Date"].dt.year,
    "Start_Day": df["Start Date"].dt.day
})

df = pd.concat([df, date_features], axis=1).copy()

df = df.drop(
    columns=[
        "Start Date",
        "End Date",
        "Peak FL Date"
    ],
    errors="ignore"
)

print("Date processing completed!", flush=True)


# ==========================================
# STEP 4: SEPARATE FEATURES AND TARGET
# ==========================================

print("\nSTEP 3: Separating features and target...", flush=True)

X = df.drop("Flood Type", axis=1)
y = df["Flood Type"]

label_encoder = LabelEncoder()
y = label_encoder.fit_transform(y)

print("Features shape:", X.shape, flush=True)
print("Target classes:", label_encoder.classes_, flush=True)


# ==========================================
# STEP 5: IDENTIFY COLUMN TYPES
# ==========================================

print("\nSTEP 4: Identifying numerical and categorical columns...", flush=True)

numeric_columns = X.select_dtypes(
    include=["number"]
).columns.tolist()

categorical_columns = X.select_dtypes(
    include=["object", "str"]
).columns.tolist()

print("Numerical columns:", len(numeric_columns), flush=True)
print("Categorical columns:", len(categorical_columns), flush=True)


# ==========================================
# STEP 6: BUILD PREPROCESSING PIPELINE
# ==========================================

print("\nSTEP 5: Building preprocessing pipeline...", flush=True)

numeric_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median"))
])

categorical_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("encoder", OneHotEncoder(handle_unknown="ignore"))
])

preprocessor = ColumnTransformer([
    ("num", numeric_pipeline, numeric_columns),
    ("cat", categorical_pipeline, categorical_columns)
])


# ==========================================
# STEP 7: TRAIN TEST SPLIT
# ==========================================

print("\nSTEP 6: Splitting dataset...", flush=True)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42,
    stratify=y
)

print("Training records:", len(X_train), flush=True)
print("Testing records:", len(X_test), flush=True)


# ==========================================
# STEP 8: TRANSFORM DATA
# ==========================================

print("\nSTEP 7: Applying preprocessing...", flush=True)

X_train_processed = preprocessor.fit_transform(X_train)
X_test_processed = preprocessor.transform(X_test)

print("Preprocessing completed!", flush=True)
print("Training shape:", X_train_processed.shape, flush=True)
print("Testing shape:", X_test_processed.shape, flush=True)


# ==========================================
# STEP 9: BUILD XGBOOST MODEL
# ==========================================

print("\nSTEP 8: Creating XGBoost model...", flush=True)

model = XGBClassifier(
    n_estimators=100,
    max_depth=4,
    learning_rate=0.05,
    subsample=0.8,
    colsample_bytree=0.8,
    eval_metric="logloss",
    random_state=42,
    n_jobs=-1,
    tree_method="hist",
    verbosity=1
)

print("XGBoost model created!", flush=True)


# ==========================================
# STEP 10: TRAIN MODEL
# ==========================================

print("\nSTEP 9: Model training started...", flush=True)

start_time = time.time()

model.fit(
    X_train_processed,
    y_train,
    verbose=False
)

end_time = time.time()

print("Model training completed!", flush=True)
print(
    "Training time:",
    round(end_time - start_time, 2),
    "seconds",
    flush=True
)


# ==========================================
# STEP 11: MAKE PREDICTIONS
# ==========================================

print("\nSTEP 10: Making predictions...", flush=True)

y_pred = model.predict(X_test_processed)

print("Predictions completed!", flush=True)


# ==========================================
# STEP 12: MODEL EVALUATION
# ==========================================

print("\n====================================", flush=True)
print(" MODEL EVALUATION RESULTS", flush=True)
print("====================================", flush=True)

accuracy = accuracy_score(y_test, y_pred)

precision = precision_score(
    y_test, y_pred, zero_division=0
)

recall = recall_score(
    y_test, y_pred, zero_division=0
)

f1 = f1_score(
    y_test, y_pred, zero_division=0
)

print("\nAccuracy:", round(accuracy * 100, 2), "%", flush=True)
print("Precision:", round(precision, 4), flush=True)
print("Recall:", round(recall, 4), flush=True)
print("F1 Score:", round(f1, 4), flush=True)

print("\nClassification Report:", flush=True)

print(
    classification_report(
        y_test,
        y_pred,
        target_names=label_encoder.classes_,
        zero_division=0
    ),
    flush=True
)

print("\nConfusion Matrix:", flush=True)

print(
    confusion_matrix(y_test, y_pred),
    flush=True
)


# ==========================================
# STEP 13: SAVE MODEL
# ==========================================

print("\nSTEP 11: Saving trained model...", flush=True)

joblib.dump(
    model,
    OUTPUT_DIR / "flood_model.pkl"
)

joblib.dump(
    preprocessor,
    OUTPUT_DIR / "flood_preprocessor.pkl"
)

joblib.dump(
    label_encoder,
    OUTPUT_DIR / "flood_label_encoder.pkl"
)

print("\n====================================", flush=True)
print(" FLOOD MODEL TRAINING COMPLETED!", flush=True)
print("====================================", flush=True)

print("\nSaved files:", flush=True)
print(OUTPUT_DIR / "flood_model.pkl", flush=True)
print(OUTPUT_DIR / "flood_preprocessor.pkl", flush=True)
print(OUTPUT_DIR / "flood_label_encoder.pkl", flush=True)
