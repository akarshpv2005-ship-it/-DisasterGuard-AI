import pandas as pd
df = pd.read_csv("datasets/processed/flood_candidate.csv")
print("Rows:", len(df))
print("\nFlood Type counts:\n", df["Flood Type"].value_counts())
print("\nT1d-T10d describe:\n", df[[f"T{i}d" for i in range(1,11)]].describe().T[["count","min","mean","max"]])
print("\nSample rows:\n", df[["Start Date"]+[f"T{i}d" for i in range(1,11)]].head(5).to_string())
