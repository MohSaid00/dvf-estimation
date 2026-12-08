"""Télécharge un fichier DVF par année vers la zone brute."""
import argparse
import urllib.request

from pipeline import config, storage


def nom_fichier(annee: int, departement: str) -> str:
    return f"{annee}/{departement}.csv.gz"


def main(forcer: bool = False) -> None:
    for annee in config.ANNEES:
        nom = nom_fichier(annee, config.DEPARTEMENT)
        if storage.existe(config.RAW_URI, nom) and not forcer:
            print(f"déjà présent : {nom}")
            continue
        url = f"{config.BASE_URL}/{annee}/departements/{config.DEPARTEMENT}.csv.gz"
        print(f"téléchargement : {url}")
        with urllib.request.urlopen(url, timeout=120) as reponse:
            storage.ecrire(config.RAW_URI, nom, reponse.read())


if __name__ == "__main__":
    parseur = argparse.ArgumentParser(description=__doc__)
    parseur.add_argument("--forcer", action="store_true", help="retélécharger")
    main(parseur.parse_args().forcer)
