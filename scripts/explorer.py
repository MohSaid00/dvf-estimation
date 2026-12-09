"""Résumé de chaque colonne du fichier brut DVF : python explorer.py [fichier]"""
import sys

import pandas as pd

fichier = sys.argv[1] if len(sys.argv) > 1 else "data/raw/2025/31.csv.gz"
df = pd.read_csv(fichier, dtype=str)

lignes = []
for colonne in df.columns:
    serie = df[colonne]
    lignes.append({
        "colonne": colonne,
        "remplie_%": round(100 * serie.notna().mean(), 1),
        "valeurs_distinctes": serie.nunique(),
        "exemples": " | ".join(serie.dropna().unique()[:3])[:40],
    })

pd.set_option("display.width", 200, "display.max_rows", 100)
print(f"{len(df)} lignes, {len(df.columns)} colonnes\n")
print(pd.DataFrame(lignes).to_string(index=False))