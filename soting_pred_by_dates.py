import pandas as pd

INPUT_FILE = "Pred.xlsx"          # adaptez le nom/chemin si besoin
OUTPUT_FILE = "Pred_sorted.xlsx"

df = pd.read_excel(INPUT_FILE, dtype=str, keep_default_na=False)
df.columns = df.columns.str.strip()

# Conversion en vraies dates pour un tri chronologique correct
df["_date"] = pd.to_datetime(df["publication_date"], errors="coerce")

# Tri décroissant : date la plus récente en premier, dates invalides à la fin
df = df.sort_values("_date", ascending=False, na_position="last", kind="stable")

nb_invalides = df["_date"].isna().sum()
df = df.drop(columns="_date")

df.to_excel(OUTPUT_FILE, index=False)
print(f"{len(df)} lignes triées -> {OUTPUT_FILE}")
if nb_invalides:
    print(f"Attention : {nb_invalides} ligne(s) avec une date illisible, placées à la fin.")
