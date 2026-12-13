
import pandas as pd
from pathlib import Path

from sklearn.model_selection import train_test_split
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline

BASE_DIR = Path(__file__).resolve().parents[2]

file_path = BASE_DIR / "datasets" / "processed" / "flood_candidate.csv"

df = pd.read_csv(file_path)

# Convert Start Date into useful date features
df["Start Date"] = pd.to_datetime(
    df["Start Date"], errors="coerce"
)
date_features = pd.DataFrame({
    "Start_Month": df["Start Date"].dt.month,
    "Start_Year": df["Start Date"].dt.year,
    "Start_Day": df["Start Date"].dt.day
})

df = pd.concat([df, date_features], axis=1)
df = df.copy()

# Remove original date columns
df = df.drop(
    columns=["Start Date", "End Date", "Peak FL Date"],
    errors="ignore"
)

# Separate target and input features
X = df.drop("Flood Type", axis=1)
y = df["Flood Type"]

# Identify column types
numeric_columns = X.select_dtypes(
    include=["number"]
).columns.tolist()

categorical_columns = X.select_dtypes(
    include=["object", "str"]
).columns.tolist()

# Numerical preprocessing
numeric_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median"))
])

# Categorical preprocessing
categorical_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("encoder", OneHotEncoder(handle_unknown="ignore"))
])

# Combine pipelines
preprocessor = ColumnTransformer([
    ("num", numeric_pipeline, numeric_columns),
    ("cat", categorical_pipeline, categorical_columns)
])

# Split dataset
X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42,
    stratify=y
)

# Fit only on training data
X_train_processed = preprocessor.fit_transform(X_train)
X_test_processed = preprocessor.transform(X_test)

print("Training shape:", X_train_processed.shape)
print("Testing shape:", X_test_processed.shape)

print("\nCategorical columns:", categorical_columns)
print("Numerical columns:", len(numeric_columns))

print("\nTarget distribution:")
print(y.value_counts())

print("\nFlood preprocessing completed!")
