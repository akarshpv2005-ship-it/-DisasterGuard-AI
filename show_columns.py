import os, pandas as pd, json

for root, _, files in os.walk("datasets"):
    for f in files:
        p = os.path.join(root, f)
        if f.endswith(".csv"):
            df = pd.read_csv(p, nrows=3, encoding="latin1", low_memory=False)
            print(f"\n=== {p} ===\n{list(df.columns)}")
        elif f.endswith(".geojson"):
            g = json.load(open(p, encoding="utf-8"))
            print(f"\n=== {p} ===\n{list(g['features'][0]['properties'].keys())}")
