"""Compare le modèle de base à chaque famille de colonnes ajoutée seule, puis à toutes.

python -m pipeline.experiences
"""
import json

from pipeline import config
from pipeline.train import FAMILLES, charger_ventes, evaluer


def main() -> None:
    ventes = charger_ventes()
    essais = [()] + [(f,) for f in FAMILLES] + [tuple(FAMILLES)]
    lignes, resultats = [], []
    for familles in essais:
        mesure = evaluer(ventes, familles)
        resultats.append(mesure)
        m = mesure["modele"]
        lignes.append(
            f"| {' + '.join(familles) or 'base (référence)'} | {m['erreur_mediane_pct']} "
            f"| {m['part_a_moins_de_20_pct']} | {m['mae_euros_m2']} |"
        )
    base = resultats[0]["baseline_mediane_commune"]
    tableau = [
        "| Colonnes ajoutées | Erreur médiane (%) | Moins de 20 % (%) | Erreur moyenne (€/m²) |",
        "|---|---|---|---|",
        f"| médiane commune (baseline) | {base['erreur_mediane_pct']} "
        f"| {base['part_a_moins_de_20_pct']} | {base['mae_euros_m2']} |",
        *lignes,
    ]
    config.REPORTS.mkdir(exist_ok=True)
    (config.REPORTS / "experiences.md").write_text("\n".join(tableau) + "\n", encoding="utf-8")
    (config.REPORTS / "experiences.json").write_text(json.dumps(resultats, indent=2))
    print("\n".join(tableau))


if __name__ == "__main__":
    main()
