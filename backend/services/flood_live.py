import json, urllib.request
from pathlib import Path
import pandas as pd, joblib

MODEL_DIR = Path(__file__).resolve().parents[1] / "models" / "trained"
_model = joblib.load(MODEL_DIR / "flood_live_model.pkl")
_features = json.load(open(MODEL_DIR / "flood_live_features.json"))


def _level(p):
    return "High" if p >= 0.66 else "Medium" if p >= 0.33 else "Low"


def _rain_cap(t1, t3, t10):
    # IMD heavy rain = 64.5 mm/24h. Mazha cheruthaanenkil risk cap cheyyum.
    intensity = max(t1 / 64.5, t3 / 100.0, t10 / 200.0)
    return 0.10 + 0.90 * min(1.0, intensity) ** 1.5


def predict_flood(lat, lon):
    url = ("https://api.open-meteo.com/v1/forecast?"
           f"latitude={lat}&longitude={lon}"
           "&daily=precipitation_sum&past_days=10&forecast_days=1&timezone=auto")
    with urllib.request.urlopen(url, timeout=30) as r:
        d = json.load(r)["daily"]

    precipitation = d["precipitation_sum"][-10:]
    if len(precipitation) < 10 or any(value is None for value in precipitation):
        raise ValueError("Ten days of precipitation data are required.")
    rain = [float(value) for value in precipitation]
    dates = d["time"]
    row = {f"T{k}d": round(sum(rain[-k:]), 2) for k in range(1, 11)}

    model_prob = float(_model.predict_proba(pd.DataFrame([row])[_features])[0][1])
    cap = _rain_cap(row["T1d"], row["T3d"], row["T10d"])
    prob = min(model_prob, cap)
    return {
        "hazard": "flood",
        "risk_percent": round(prob * 100, 1),
        "level": _level(prob),
        "as_of": dates[-1],
        "rain_mm": {"today": row["T1d"], "last_3_days": row["T3d"], "last_10_days": row["T10d"]},
        "model_risk_percent": round(model_prob * 100, 1),
        "note": "Rainfall-based flood risk indicator",
    }
