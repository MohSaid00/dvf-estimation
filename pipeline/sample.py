"""Fabrique des données FICTIVES au format DVF, avec ses pièges, pour les tests."""
import csv
import gzip
import io
import random

from pipeline import config, storage
from pipeline.extract import nom_fichier
from pipeline.schema import COLONNES

# code, nom, prix moyen au m², longitude, latitude (valeurs inventées)
COMMUNES = [
    ("31901", "Fictiville", 3800, 1.44, 43.60),
    ("31902", "Exemple-sur-Garonne", 3000, 1.35, 43.57),
    ("31903", "Saint-Test", 2300, 1.20, 43.45),
    ("31904", "Démo-les-Bains", 1700, 0.75, 43.10),
]


def _mutation(alea: random.Random, annee: int, i: int) -> list[dict]:
    code, nom, prix, lon, lat = alea.choice(COMMUNES)
    maison = alea.random() < 0.4
    surface = alea.randint(70, 180) if maison else alea.randint(18, 100)
    terrain = alea.randint(100, 900) if maison else None
    hausse = 1 + 0.03 * (annee - 2022)
    valeur = round(
        surface * prix * hausse * (1.05 if maison else 1.0) * alea.lognormvariate(0, 0.15)
        + (terrain or 0) * 60
    )
    base = dict.fromkeys(COLONNES, "")
    base.update(
        id_mutation=f"{annee}-{i}",
        date_mutation=f"{annee}-{alea.randint(1, 12):02d}-{alea.randint(1, 28):02d}",
        numero_disposition="000001",
        nature_mutation="Vente",
        valeur_fonciere=str(valeur),
        code_commune=code,
        code_postal=f"31{code[-3:]}",
        nombre_lots="1" if not maison else "0",
        lot1_surface_carrez=str(surface - 2) if not maison and alea.random() < 0.5 else "",
        nom_commune=nom,
        code_departement="31",
        id_parcelle=f"{code}000AB{i:04d}",
        type_local="Maison" if maison else "Appartement",
        surface_reelle_bati=str(surface),
        nombre_pieces_principales=str(max(1, surface // 22)),
        surface_terrain=str(terrain or ""),
        longitude=f"{lon + alea.gauss(0, 0.01):.6f}",
        latitude=f"{lat + alea.gauss(0, 0.01):.6f}",
    )
    lignes = [base]
    tirage = alea.random()
    if tirage < 0.20:  # piège 1 : une dépendance répète la valeur foncière
        lignes.append({**base, "type_local": "Dépendance", "surface_reelle_bati": ""})
    elif tirage < 0.28:  # piège 2 : même logement répété (plusieurs natures de culture)
        lignes.append({**base, "nature_culture": "jardins", "surface_terrain": "50"})
    elif tirage < 0.33:  # piège 3 : deux logements pour un seul prix
        lignes.append({**base, "surface_reelle_bati": str(surface + 11)})
    elif tirage < 0.36:  # piège 4 : vente sur plan
        base["nature_mutation"] = "Vente en l'état futur d'achèvement"
    elif tirage < 0.38:  # piège 5 : valeur symbolique
        base["valeur_fonciere"] = "1"
    return lignes


def contenu(annee: int, mutations: int = 1500, graine: int = 0) -> bytes:
    alea = random.Random(graine + annee)
    texte = io.StringIO()
    ecrivain = csv.DictWriter(texte, fieldnames=COLONNES, lineterminator="\n")
    ecrivain.writeheader()
    for i in range(mutations):
        ecrivain.writerows(_mutation(alea, annee, i))
    return gzip.compress(texte.getvalue().encode(), mtime=0)


def main() -> None:
    # Dossier séparé obligatoire : ne jamais mélanger fictif et réel
    if "sample" not in config.RAW_URI:
        raise SystemExit("Utiliser DVF_RAW_URI=data/sample (données fictives).")
    for annee in config.ANNEES:
        storage.ecrire(config.RAW_URI, nom_fichier(annee, config.DEPARTEMENT), contenu(annee))
    print(f"Données FICTIVES écrites dans {config.RAW_URI}")


if __name__ == "__main__":
    main()
