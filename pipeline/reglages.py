"""Compare des réglages du modèle, en choisissant SANS regarder l'année de test.

Validation : apprentissage jusqu'à N-2, évaluation sur N-1. Le meilleur réglage est ensuite
mesuré une seule fois sur l'année N, comme le réglage par défaut.

python -m pipeline.reglages
"""
import json

from pipeline import config
from pipeline.train import FAMILLES, REGLAGES, charger_ventes, evaluer


def main() -> None:
    ventes = charger_ventes()
    derniere = int(ventes["date_mutation"].dt.year.max())
    familles = tuple(FAMILLES)

    validation = {
        nom: evaluer(ventes, familles, nom, annee_test=derniere - 1) for nom in REGLAGES
    }
    meilleur = min(validation, key=lambda n: validation[n]["modele"]["erreur_mediane_pct"])

    lignes = [
        f"| Réglage | Erreur médiane sur {derniere - 1} (%) | Erreur moyenne (€/m²) |",
        "|---|---|---|",
    ]
    for nom, mesure in validation.items():
        m = mesure["modele"]
        etoile = " (meilleur)" if nom == meilleur else ""
        lignes.append(f"| {nom}{etoile} | {m['erreur_mediane_pct']} | {m['mae_euros_m2']} |")

    final = {nom: evaluer(ventes, familles, nom) for nom in {"defaut", meilleur}}
    lignes += ["", f"Mesure finale sur {derniere}, une seule fois :", "",
               "| Réglage | Erreur médiane (%) | Moins de 20 % (%) | Erreur moyenne (€/m²) |",
               "|---|---|---|---|"]
    for nom, mesure in final.items():
        m = mesure["modele"]
        lignes.append(f"| {nom} | {m['erreur_mediane_pct']} | {m['part_a_moins_de_20_pct']} "
                      f"| {m['mae_euros_m2']} |")

    config.REPORTS.mkdir(exist_ok=True)
    (config.REPORTS / "reglages.md").write_text("\n".join(lignes) + "\n", encoding="utf-8")
    (config.REPORTS / "reglages.json").write_text(
        json.dumps({"validation": validation, "final": final}, indent=2)
    )
    print("\n".join(lignes))


if __name__ == "__main__":
    main()
