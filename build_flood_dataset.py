import pandas as pd, numpy as np, json, time, urllib.request

rng = np.random.default_rng(42)
cols = [f"T{i}d" for i in range(1, 11)]

pos = pd.read_csv("datasets/processed/flood_candidate.csv")
pos["Start Date"] = pd.to_datetime(pos["Start Date"], errors="coerce")
pos = pos[["Start Date"] + cols].dropna().copy()
pos["flood"] = 1
pos["month"] = pos["Start Date"].dt.month
month_pool = pos["month"].values

CITIES = {
 "Delhi":(28.61,77.21),"Mumbai":(19.08,72.88),"Kolkata":(22.57,88.36),"Chennai":(13.08,80.27),
 "Bengaluru":(12.97,77.59),"Hyderabad":(17.39,78.49),"Ahmedabad":(23.02,72.57),"Pune":(18.52,73.86),
 "Jaipur":(26.91,75.79),"Lucknow":(26.85,80.95),"Patna":(25.59,85.14),"Bhopal":(23.26,77.41),
 "Nagpur":(21.15,79.09),"Guwahati":(26.14,91.74),"Bhubaneswar":(20.30,85.82),
 "Thiruvananthapuram":(8.52,76.94),"Kochi":(9.93,76.27),"Kozhikode":(11.25,75.78),
 "Mangalore":(12.91,74.86),"Visakhapatnam":(17.69,83.22),"Ranchi":(23.34,85.31),
 "Raipur":(21.25,81.63),"Dehradun":(30.32,78.03),"Shimla":(31.10,77.17),"Srinagar":(34.08,74.80),
 "Chandigarh":(30.73,76.78),"Varanasi":(25.32,83.00),"Surat":(21.17,72.83),"Indore":(22.72,75.86),
 "Coimbatore":(11.02,76.96),"Madurai":(9.93,78.12),"Vijayawada":(16.51,80.65),"Agartala":(23.83,91.28),
 "Imphal":(24.82,93.94),"Shillong":(25.57,91.88),"Gangtok":(27.33,88.61),"Jodhpur":(26.29,73.02),
 "Amritsar":(31.63,74.87),"Panaji":(15.50,73.83),"Cuttack":(20.46,85.88),"Darbhanga":(26.15,85.90),
 "Kottayam":(9.59,76.52),"Idukki":(9.85,76.97),"Wayanad":(11.69,76.13),
}

def fetch(lat, lon):
    url = ("https://archive-api.open-meteo.com/v1/archive?"
           f"latitude={lat}&longitude={lon}&start_date=2010-01-01&end_date=2020-12-31"
           "&daily=precipitation_sum&timezone=Asia%2FKolkata")
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                d = json.load(r)["daily"]
            return pd.DataFrame({"date": pd.to_datetime(d["time"]), "p": d["precipitation_sum"]}).fillna(0)
        except Exception as e:
            print("  retry", attempt + 1, e)
            time.sleep(5 * (attempt + 1))
    return None

neg_rows = []
PER_CITY = 70
for name, (lat, lon) in CITIES.items():
    print("Fetching", name, flush=True)
    df = fetch(lat, lon)
    if df is None:
        print("  skipped", name); continue
    df["month"] = df["date"].dt.month
    p = df["p"].values
    cum = np.cumsum(p)
    for _ in range(PER_CITY):
        m = rng.choice(month_pool)
        idxs = df.index[(df["month"] == m) & (df.index >= 10)].values
        i = rng.choice(idxs)
        row = {"Start Date": df["date"].iloc[i], "month": m}
        for k in range(1, 11):
            row[f"T{k}d"] = cum[i] - (cum[i - k] if i - k >= 0 else 0)
        neg_rows.append(row)
    time.sleep(1)

neg = pd.DataFrame(neg_rows)
neg["flood"] = 0
out = pd.concat([pos, neg], ignore_index=True)
out.to_csv("datasets/processed/flood_binary.csv", index=False)
print("\nSaved datasets/processed/flood_binary.csv")
print(out["flood"].value_counts())
print(out.groupby("flood")[["T1d", "T3d", "T10d"]].mean())
