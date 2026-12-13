import json, shutil
import pandas as pd, joblib
from pathlib import Path
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, recall_score, precision_score, roc_auc_score
from xgboost import XGBClassifier

D = Path("backend/models/trained")
for f in ["flood_live_model.pkl", "flood_live_features.json"]:
    shutil.copy(D / f, D / (f + ".bak"))

FEATURES = [f"T{i}d" for i in range(1, 11)]
df = pd.read_csv("datasets/processed/flood_binary.csv")
X, y = df[FEATURES], df["flood"]
X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)

model = XGBClassifier(
    n_estimators=200, max_depth=3, learning_rate=0.05,
    subsample=0.8, colsample_bytree=0.8,
    monotone_constraints="(" + ",".join(["1"] * len(FEATURES)) + ")",
    eval_metric="logloss", random_state=42, n_jobs=-1)
model.fit(X_tr, y_tr)

pred = model.predict(X_te)
prob = model.predict_proba(X_te)[:, 1]
print("Accuracy :", round(accuracy_score(y_te, pred) * 100, 2), "%")
print("Precision:", round(precision_score(y_te, pred), 4))
print("Recall   :", round(recall_score(y_te, pred), 4))
print("ROC-AUC  :", round(roc_auc_score(y_te, prob), 4))

joblib.dump(model, D / "flood_live_model.pkl")
json.dump(FEATURES, open(D / "flood_live_features.json", "w"))

print("\nSteady rain check:")
for mm in [0, 1, 2, 5, 10, 20, 40, 60]:
    row = {f"T{k}d": mm * k for k in range(1, 11)}
    p = model.predict_proba(pd.DataFrame([row])[FEATURES])[0][1]
    print(f"{mm:>3} mm/day -> {p * 100:.1f}%")

from backend.services.flood_live import predict_flood as pf
print()
for name, (la, lo) in {"Kochi": (9.9312, 76.2673), "Wayanad": (11.6854, 76.1320), "Jaisalmer": (26.9157, 70.9083)}.items():
    r = pf(la, lo)
    print(name, r["risk_percent"], r["level"], r["rain_mm"])
