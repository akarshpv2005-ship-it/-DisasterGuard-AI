
from pathlib import Path

BASE_DIR = Path(__file__).parent / "datasets"

folders = [
    "cyclone",
    "earthquake",
    "flood",
    "forest_fire",
    "landslide",
    "tsunami"
]

print("\n========== DATASET VERIFICATION ==========\n")

for folder in folders:
    folder_path = BASE_DIR / folder

    print(f"\n{folder.upper()}:")

    if not folder_path.exists():
        print("  Folder not found!")
        continue

    files = list(folder_path.iterdir())

    if not files:
        print("  No files found!")
        continue

    for file in files:
        if file.is_file():
            print(f"  {file.name} ({file.stat().st_size / 1024:.2f} KB)")

print("\n========== VERIFICATION COMPLETED ==========")

