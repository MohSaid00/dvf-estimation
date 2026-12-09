"""Estime le prix au m² et le compare à une baseline, sur la dernière année.

Découpage temporel : on apprend sur le passé, on évalue sur l'année suivante.
La médiane par commune est calculée sur l'apprentissage seul (pas de fuite).
"""
import json
import os

import joblib
import numpy as np
import pandas as pd
import psycopg
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.neighbors import KDTree

from pipeline import config

BASE = [
    "surface_bati", "pieces", "surface_terrain", "longitude", "latitude",
    "maison", "mois", "mediane_locale",
]
# Familles de colonnes à tester une par une (voir pipeline/experiences.py)
FAMILLES = {
    "code_postal": ["code_postal"],
    "lots": ["nombre_lots", "surface_carrez"],
    "annexes": ["nb_dependances"],
    "voisins": ["voisins_mediane", "voisins_ratio", "voisins_rayon_km"],
}
# Réglages du gradient boosting comparés par pipeline/reglages.py
PARAMS_DEFAUT = {
    "loss": "absolute_error", "learning_rate": 0.05, "max_iter": 300,
    "min_samples_leaf": 40, "random_state": 0, "categorical_features": "from_dtype",
}
REGLAGES = {
    "defaut": {},
    "plus_d_arbres": {"learning_rate": 0.03, "max_iter": 800},
    "arbres_petits": {"max_leaf_nodes": 15, "max_iter": 600},
    "arbres_grands": {"max_leaf_nodes": 63, "min_samples_leaf": 80},
    "regularise": {"l2_regularization": 1.0, "min_samples_leaf": 100, "max_iter": 500},
    "erreur_quadratique": {"loss": "squared_error"},
}
K_VOISINS = 20      # nombre de ventes voisines prises en compte
KM_PAR_DEGRE = 111.2
CATEGORIELLES = {"code_postal"}


class Estimateur:
    """Médiane (commune, type) + correction apprise par gradient boosting."""

    def __init__(self, familles: tuple[str, ...] = (), reglage: str = "defaut"):
        self.familles = tuple(familles)
        self.reglage = reglage
        self.variables = BASE + [v for f in self.familles for v in FAMILLES[f]]

    def fit(self, ventes: pd.DataFrame) -> "Estimateur":
        if "code_postal" in self.variables:
            self.codes_postaux = sorted(ventes["code_postal"].dropna().unique())
        self.medianes = ventes.groupby(["code_commune", "type_logement"])["prix_m2"].median()
        self.medianes_type = ventes.groupby("type_logement")["prix_m2"].median()
        self.centres = ventes.groupby("code_commune")[["longitude", "latitude"]].median()
        if "voisins" in self.familles:
            self._ajuster_voisins(ventes)
        x = self._variables(ventes, soi=True)
        ecart = np.log(ventes["prix_m2"].to_numpy() / x["mediane_locale"].to_numpy())
        parametres = {**PARAMS_DEFAUT, **REGLAGES[self.reglage]}
        self.modele = HistGradientBoostingRegressor(**parametres).fit(x, ecart)
        return self

    def baseline(self, ventes: pd.DataFrame) -> np.ndarray:
        cles = pd.MultiIndex.from_frame(ventes[["code_commune", "type_logement"]])
        locale = pd.Series(self.medianes.reindex(cles).to_numpy(), index=ventes.index)
        return locale.fillna(ventes["type_logement"].map(self.medianes_type)).to_numpy()

    def _xy(self, df: pd.DataFrame) -> np.ndarray:
        """Longitude et latitude en kilomètres (les distances deviennent comparables)."""
        return np.column_stack([
            df["longitude"].to_numpy() * KM_PAR_DEGRE * self._cos,
            df["latitude"].to_numpy() * KM_PAR_DEGRE,
        ])

    def _ajuster_voisins(self, ventes: pd.DataFrame) -> None:
        """Un arbre de recherche par type de logement : on compare maisons avec maisons."""
        self._cos = float(np.cos(np.radians(ventes["latitude"].median())))
        self.arbres = {}
        for type_logement, groupe in ventes.dropna(subset=["longitude", "latitude"]).groupby(
            "type_logement"
        ):
            self.arbres[type_logement] = (KDTree(self._xy(groupe)), groupe["prix_m2"].to_numpy())

    def _voisins(self, ventes: pd.DataFrame, soi: bool) -> pd.DataFrame:
        """Prix médian au m² des K ventes les plus proches, et rayon qui les contient.

        soi=True : les ventes sont celles de l'apprentissage. Chacune se retrouve parmi ses
        propres voisines, on la retire : sinon son prix servirait à prédire son prix.
        """
        mediane = np.full(len(ventes), np.nan)
        rayon = np.full(len(ventes), np.nan)
        valide = ventes[["longitude", "latitude"]].notna().all(axis=1)
        for type_logement, (arbre, prix) in self.arbres.items():
            masque = ((ventes["type_logement"] == type_logement) & valide).to_numpy()
            if not masque.any():
                continue
            k = min(K_VOISINS, len(prix) - int(soi))
            distances, indices = arbre.query(self._xy(ventes[masque]), k=k + int(soi))
            if soi:
                # Même sous-ensemble, même ordre : la i-ème vente est le point i de l'arbre
                a_retirer = indices == np.arange(len(indices))[:, None]
                # Absente des k+1 plus proches (égalités) : on retire simplement la plus lointaine
                a_retirer[~a_retirer.any(axis=1), -1] = True
                indices = indices[~a_retirer].reshape(len(indices), k)
                distances = distances[~a_retirer].reshape(len(distances), k)
            mediane[masque] = np.median(prix[indices], axis=1)
            rayon[masque] = distances[:, -1]
        return pd.DataFrame({"voisins_mediane": mediane, "voisins_rayon_km": rayon},
                            index=ventes.index)

    def _variables(self, ventes: pd.DataFrame, soi: bool = False) -> pd.DataFrame:
        x = ventes.assign(
            maison=(ventes["type_logement"] == "Maison").astype(int),
            mois=ventes["date_mutation"].dt.year * 12 + ventes["date_mutation"].dt.month,
            mediane_locale=self.baseline(ventes),
        )
        if "voisins" in self.familles:
            voisins = self._voisins(ventes, soi)
            x["voisins_mediane"] = voisins["voisins_mediane"]
            x["voisins_rayon_km"] = voisins["voisins_rayon_km"]
            x["voisins_ratio"] = x["voisins_mediane"] / x["mediane_locale"]
        # Colonne absente (ex. API) : valeur manquante, que le modèle sait traiter
        x = x.reindex(columns=self.variables)
        for colonne in self.variables:
            if colonne in CATEGORIELLES:
                # Code postal jamais vu à l'apprentissage : traité comme manquant
                x[colonne] = pd.Categorical(x[colonne], categories=self.codes_postaux)
            else:
                x[colonne] = x[colonne].astype(float)
        return x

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


def evaluer(
    ventes: pd.DataFrame,
    familles: tuple[str, ...] = (),
    reglage: str = "defaut",
    annee_test: int | None = None,
) -> dict:
    """Apprend sur les années avant annee_test (par défaut la dernière) et évalue sur celle-ci."""
    annee_test = annee_test or int(ventes["date_mutation"].dt.year.max())
    passe = ventes[ventes["date_mutation"].dt.year < annee_test]
    test = ventes[ventes["date_mutation"].dt.year == annee_test]
    if passe.empty:
        raise ValueError("Il faut au moins deux années de données.")
    estimateur = Estimateur(familles, reglage).fit(passe)
    vrai = test["prix_m2"].to_numpy()
    return {
        "familles": list(familles),
        "reglage": reglage,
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
                  "valeur_fonciere", "prix_m2", "nombre_lots", "nb_dependances", "surface_carrez"]
    ventes[numeriques] = ventes[numeriques].apply(pd.to_numeric)
    ventes["date_mutation"] = pd.to_datetime(ventes["date_mutation"])
    return ventes


def main() -> None:
    # Par défaut : toutes les familles de colonnes (DVF_FAMILLES="" pour aucune)
    brut = os.getenv("DVF_FAMILLES")
    familles = tuple(FAMILLES) if brut is None else tuple(f for f in brut.split(",") if f)
    reglage = os.getenv("DVF_REGLAGE", "defaut")
    ventes = charger_ventes()
    resultats = {"source": config.RAW_URI, **evaluer(ventes, familles, reglage)}
    config.REPORTS.mkdir(exist_ok=True)
    (config.REPORTS / "metriques.json").write_text(json.dumps(resultats, indent=2))
    print(json.dumps(resultats, indent=2))
    # Après l'évaluation, le modèle servi apprend sur toutes les années.
    config.MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(Estimateur(familles, reglage).fit(ventes), config.MODEL_PATH)


if __name__ == "__main__":
    # Passer par le module importé : sinon joblib enregistre "__main__.Estimateur",
    # que l'API ne saurait pas recharger.
    from pipeline.train import main as lancer

    lancer()
