
from pathlib import Path
import pandas as pd
import joblib

from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OneHotEncoder, LabelEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix
)

from xgboost import XGBClassifier


# 1. Project paths
ROOT = Path(__file__).resolve().parents[2]

DATA_PATH = ROOT / "datasets" / "processed" / "flood_early_warning_with_gauge.csv"

MODEL_DIR = ROOT / "backend" / "models" / "trained"
MODEL_DIR.mkdir(parents=True, exist_ok=True)


# 2. Load dataset
df = pd.read_csv(DATA_PATH)

print("Dataset shape:", df.shape)
print("Available years:", df["Start Date"].min(), "to", df["Start Date"].max())


# 3. Convert date
df["Start Date"] = pd.to_datetime(df["Start Date"], errors="coerce")

df = df.dropna(subset=["Start Date", "Flood Type"]).copy()

df["Year"] = df["Start Date"].dt.year


# 4. Chronological split
train_df = df[df["Year"] <= 2015].copy()
test_df = df[(df["Year"] >= 2016) & (df["Year"] <= 2020)].copy()

print("\nTraining records:", len(train_df))
print("Testing records:", len(test_df))

print("\nTraining year range:")
print(train_df["Year"].min(), "-", train_df["Year"].max())

print("\nTesting year range:")
print(test_df["Year"].min(), "-", test_df["Year"].max())


# 5. Separate features and target
drop_columns = [
    "Flood Type",
    "EventID",
    "GaugeID",
    "Start Date",
    "Year"
]

X_train = train_df.drop(columns=drop_columns, errors="ignore")
X_test = test_df.drop(columns=drop_columns, errors="ignore")
# Remove GDP and HDI features for comparison
remove_features = [
    col for col in X_train.columns
    if "GDP" in col.upper() or "HDI" in col.upper()
]

print("\nRemoving GDP and HDI features:")
print(remove_features)

X_train = X_train.drop(columns=remove_features, errors="ignore")
X_test = X_test.drop(columns=remove_features, errors="ignore")

print("\nRemaining features:", X_train.shape[1])

y_train = train_df["Flood Type"]
y_test = test_df["Flood Type"]


# 6. Encode target
label_encoder = LabelEncoder()

y_train = label_encoder.fit_transform(y_train)

# Transform test labels using the training encoder
known_classes = set(label_encoder.classes_)
unknown_classes = set(y_test.unique()) - known_classes

if unknown_classes:
    raise ValueError(f"Unknown target classes in test data: {unknown_classes}")

y_test = label_encoder.transform(y_test)

print("\nClasses:", label_encoder.classes_)


# 7. Identify numerical and categorical features
numeric_columns = X_train.select_dtypes(include="number").columns.tolist()

categorical_columns = X_train.select_dtypes(
    include=["object", "category", "str"]
).columns.tolist()

print("\nNumerical features:", len(numeric_columns))
print("Categorical features:", len(categorical_columns))


# 8. Preprocessing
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


# 9. Fit preprocessing only on training data
X_train_processed = preprocessor.fit_transform(X_train)
X_test_processed = preprocessor.transform(X_test)


# 10. Train XGBoost model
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


# 11. Predictions
y_pred = model.predict(X_test_processed)


# 12. Evaluation
accuracy = accuracy_score(y_test, y_pred)

print("\n===== CHRONOLOGICAL FLOOD MODEL =====")

print(f"\nAccuracy: {accuracy * 100:.2f}%")

print("\nClassification Report:")

print(classification_report(
    y_test,
    y_pred,
    labels=[0, 1],
    target_names=label_encoder.classes_,
    zero_division=0
))

print("\nConfusion Matrix:")
print(confusion_matrix(y_test, y_pred, labels=[0, 1]))


# 13. Save model and preprocessing files
joblib.dump(model, MODEL_DIR / "flood_time_model.pkl")

joblib.dump(
    preprocessor,
    MODEL_DIR / "flood_time_preprocessor.pkl"
)

joblib.dump(
    label_encoder,
    MODEL_DIR / "flood_time_label_encoder.pkl"
)

print("\nModel and preprocessing files saved successfully!")
