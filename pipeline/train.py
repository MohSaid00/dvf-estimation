"""Estime le prix au m² et le compare à une baseline, sur la dernière année.

Découpage temporel : on apprend sur le passé, on évalue sur l'année suivante.
La médiane par commune est calculée sur l'apprentissage seul (pas de fuite).
"""
import json

import joblib
import numpy as np
import pandas as pd
import psycopg
from sklearn.ensemble import HistGradientBoostingRegressor

from pipeline import config

VARIABLES = [
    "surface_bati", "pieces", "surface_terrain", "longitude", "latitude",
    "maison", "mois", "mediane_locale",
]


class Estimateur:
    """Médiane (commune, type) + correction apprise par gradient boosting."""

    def fit(self, ventes: pd.DataFrame) -> "Estimateur":
        self.medianes = ventes.groupby(["code_commune", "type_logement"])["prix_m2"].median()
        self.medianes_type = ventes.groupby("type_logement")["prix_m2"].median()
        self.centres = ventes.groupby("code_commune")[["longitude", "latitude"]].median()
        x = self._variables(ventes)
        ecart = np.log(ventes["prix_m2"].to_numpy() / x["mediane_locale"].to_numpy())
        self.modele = HistGradientBoostingRegressor(
            loss="absolute_error", learning_rate=0.05, max_iter=300,
            min_samples_leaf=40, random_state=0,
        ).fit(x, ecart)
        return self

    def baseline(self, ventes: pd.DataFrame) -> np.ndarray:
        cles = pd.MultiIndex.from_frame(ventes[["code_commune", "type_logement"]])
        locale = pd.Series(self.medianes.reindex(cles).to_numpy(), index=ventes.index)
        return locale.fillna(ventes["type_logement"].map(self.medianes_type)).to_numpy()

    def _variables(self, ventes: pd.DataFrame) -> pd.DataFrame:
        x = ventes.assign(
            maison=(ventes["type_logement"] == "Maison").astype(int),
            mois=ventes["date_mutation"].dt.year * 12 + ventes["date_mutation"].dt.month,
            mediane_locale=self.baseline(ventes),
        )
        return x[VARIABLES].astype(float)

    def predict(self, ventes: pd.DataFrame) -> np.ndarray:
        x = self._variables(ventes)
        return x["mediane_locale"].to_numpy() * np.exp(self.modele.predict(x))


def mesures(vrai: np.ndarray, estime: np.ndarray) -> dict:
    erreur = np.abs(estime - vrai) / vrai
    return {
        "erreur_mediane_pct": round(float(100 * np.median(erreur)), 2),
        "part_a_moins_de_20_pct": round(float(100 * np.mean(erreur <= 0.20)), 1),
        "mae_euros_m2": round(float(np.mean(np.abs(estime - vrai))), 1),
    }


def evaluer(ventes: pd.DataFrame) -> dict:
    annee_test = int(ventes["date_mutation"].dt.year.max())
    passe = ventes[ventes["date_mutation"].dt.year < annee_test]
    test = ventes[ventes["date_mutation"].dt.year == annee_test]
    if passe.empty:
        raise ValueError("Il faut au moins deux années de données.")
    estimateur = Estimateur().fit(passe)
    vrai = test["prix_m2"].to_numpy()
    return {
        "annee_test": annee_test,
        "ventes_apprentissage": len(passe),
        "ventes_test": len(test),
        "baseline_mediane_commune": mesures(vrai, estimateur.baseline(test)),
        "modele": mesures(vrai, estimateur.predict(test)),
    }


def charger_ventes() -> pd.DataFrame:
    with psycopg.connect(config.dsn()) as connexion:
        curseur = connexion.execute(
            "select * from analytics.fct_ventes order by date_mutation, id_mutation"
        )
        ventes = pd.DataFrame(curseur.fetchall(), columns=[c.name for c in curseur.description])
    numeriques = ["surface_bati", "pieces", "surface_terrain", "longitude", "latitude",
                  "valeur_fonciere", "prix_m2"]
    ventes[numeriques] = ventes[numeriques].apply(pd.to_numeric)
    ventes["date_mutation"] = pd.to_datetime(ventes["date_mutation"])
    return ventes


def main() -> None:
    ventes = charger_ventes()
    resultats = {"source": config.RAW_URI, **evaluer(ventes)}
    config.REPORTS.mkdir(exist_ok=True)
    (config.REPORTS / "metriques.json").write_text(json.dumps(resultats, indent=2))
    print(json.dumps(resultats, indent=2))
    # Après l'évaluation, le modèle servi apprend sur toutes les années.
    config.MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(Estimateur().fit(ventes), config.MODEL_PATH)


if __name__ == "__main__":
    # Passer par le module importé : sinon joblib enregistre "__main__.Estimateur",
    # que l'API ne saurait pas recharger.
    from pipeline.train import main as lancer

    lancer()
