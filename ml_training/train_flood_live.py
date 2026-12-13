import json, urllib.request
import numpy as np, pandas as pd, joblib
from pathlib import Path
from sklearn.model_selection import train_test_split
from sklearn.metrics import (accuracy_score, precision_score, recall_score,
                             f1_score, roc_auc_score, confusion_matrix)
from xgboost import XGBClassifier

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "backend" / "models" / "trained"
OUT.mkdir(parents=True, exist_ok=True)

FEATURES = [f"T{i}d" for i in range(1, 11)] + ["month"]

df = pd.read_csv(BASE / "datasets" / "processed" / "flood_binary.csv")
X = df[FEATURES]
y = df["flood"]
print("Rows:", len(df), "| flood=1:", int(y.sum()), "| flood=0:", int((y == 0).sum()))

X_tr, X_te, y_tr, y_te = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y)

model = XGBClassifier(
    n_estimators=200, max_depth=4, learning_rate=0.05,
    subsample=0.8, colsample_bytree=0.8,
    eval_metric="logloss", random_state=42, n_jobs=-1)
model.fit(X_tr, y_tr)

pred = model.predict(X_te)
prob = model.predict_proba(X_te)[:, 1]
print("\n=== TEST RESULTS ===")
print("Accuracy :", round(accuracy_score(y_te, pred) * 100, 2), "%")
print("Precision:", round(precision_score(y_te, pred), 4))
print("Recall   :", round(recall_score(y_te, pred), 4))
print("F1       :", round(f1_score(y_te, pred), 4))
print("ROC-AUC  :", round(roc_auc_score(y_te, prob), 4))
print("Confusion matrix [[TN FP],[FN TP]]:\n", confusion_matrix(y_te, pred))

print("\n=== FEATURE IMPORTANCE ===")
imp = pd.Series(model.feature_importances_, index=FEATURES).sort_values(ascending=False)
print(imp.round(4).to_string())

joblib.dump(model, OUT / "flood_live_model.pkl")
json.dump(FEATURES, open(OUT / "flood_live_features.json", "w"))
print("\nSaved:", OUT / "flood_live_model.pkl")

# ---------- REAL CHECK: Kochi 2018 ----------
print("\n=== KOCHI 2018 CHECK (Kerala flood = Aug 15-17) ===")
try:
    url = ("https://archive-api.open-meteo.com/v1/archive?latitude=9.93&longitude=76.27"
           "&start_date=2018-01-01&end_date=2018-08-31"
           "&daily=precipitation_sum&timezone=Asia%2FKolkata")
    with urllib.request.urlopen(url, timeout=60) as r:
        d = json.load(r)["daily"]
    kc = pd.DataFrame({"date": pd.to_datetime(d["time"]),
                       "p": d["precipitation_sum"]}).fillna(0)
    cum = np.cumsum(kc["p"].values)
    for day in ["2018-02-15", "2018-06-15", "2018-08-08", "2018-08-12",
                "2018-08-15", "2018-08-17", "2018-08-20"]:
        ts = pd.Timestamp(day)
        i = kc.index[kc["date"] == ts][0]
        row = {f"T{k}d": cum[i] - cum[i - k] for k in range(1, 11)}
        row["month"] = ts.month
        pr = model.predict_proba(pd.DataFrame([row])[FEATURES])[0][1]
        print(day, "| T3d =", round(row["T3d"], 1), "mm | T10d =", round(row["T10d"], 1),
              "mm | flood risk =", round(pr * 100, 1), "%")
except Exception as e:
    print("Kochi check failed:", e)
