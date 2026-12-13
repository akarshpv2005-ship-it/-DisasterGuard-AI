import json, pandas as pd, joblib
from pathlib import Path
D = Path("backend/models/trained")
m = joblib.load(D / "flood_live_model.pkl")
F = json.load(open(D / "flood_live_features.json"))

df = pd.read_csv("datasets/processed/flood_binary.csv")
print("Positives (flood=1) rainfall percentiles:")
print(df[df.flood == 1][["T1d", "T3d", "T10d"]].quantile([.05, .10, .25, .50]).round(1))
print("\nNegatives (flood=0) rainfall percentiles:")
print(df[df.flood == 0][["T1d", "T3d", "T10d"]].quantile([.50, .75, .90, .95]).round(1))

print("\nModel risk for steady rain (mm per day), month=8 and month=11:")
for mm_per_day in [0, 1, 2, 5, 10, 20, 40, 60]:
    out = []
    for month in (8, 11):
        row = {f"T{k}d": mm_per_day * k for k in range(1, 11)}
        row["month"] = month
        p = m.predict_proba(pd.DataFrame([row])[F])[0][1]
        out.append(round(p * 100, 1))
    print(f"{mm_per_day:>3} mm/day -> Aug {out[0]}% | Nov {out[1]}%")
