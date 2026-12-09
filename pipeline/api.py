"""API d'estimation : uvicorn pipeline.api:app"""
from functools import lru_cache
from typing import Literal

import joblib
import numpy as np
import pandas as pd
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field, model_validator

from pipeline import config

app = FastAPI(title="Estimation DVF")


class Bien(BaseModel):
    code_commune: str = Field(pattern=r"^\w{5}$", examples=["31555"])
    type_logement: Literal["Maison", "Appartement"]
    surface_bati: float = Field(ge=9, le=1000)
    pieces: int = Field(ge=0, le=30)
    surface_terrain: float = Field(0, ge=0)
    # Facultatives : sans elles, le bien est placé au centre des ventes de la commune
    longitude: float | None = Field(None, ge=-5.5, le=10, examples=[1.4437])
    latitude: float | None = Field(None, ge=41, le=51.5, examples=[43.6045])

    @model_validator(mode="after")
    def position_complete(self):
        if (self.longitude is None) != (self.latitude is None):
            raise ValueError("Donner longitude et latitude ensemble, ou aucune des deux.")
        return self


DISTANCE_MAX_KM = 30


def distance_km(lon1, lat1, lon2, lat2) -> float:
    """Distance approchée (suffisante à l'échelle d'un département)."""
    dx = (lon1 - lon2) * 111.2 * np.cos(np.radians((lat1 + lat2) / 2))
    return float(np.hypot(dx, (lat1 - lat2) * 111.2))


@lru_cache
def modele():
    if not config.MODEL_PATH.exists():
        raise HTTPException(503, "Modèle absent : lancer python -m pipeline.train")
    # joblib exécute du code au chargement : ne charger que ses propres fichiers
    return joblib.load(config.MODEL_PATH)


@app.get("/sante")
def sante() -> dict:
    return {"ok": True, "modele_present": config.MODEL_PATH.exists()}


@app.post("/estimation")
def estimation(bien: Bien, estimateur=Depends(modele)) -> dict:
    if bien.code_commune not in estimateur.centres.index:
        raise HTTPException(404, "Commune absente des données d'apprentissage")
    centre = estimateur.centres.loc[bien.code_commune]
    position_fournie = bien.longitude is not None
    if position_fournie:
        distance = distance_km(
            bien.longitude, bien.latitude, centre["longitude"], centre["latitude"]
        )
        if distance > DISTANCE_MAX_KM:
            raise HTTPException(422, f"Position à {distance:.0f} km de la commune : incohérente")
    ligne = pd.DataFrame([{
        **bien.model_dump(),
        "longitude": bien.longitude if position_fournie else centre["longitude"],
        "latitude": bien.latitude if position_fournie else centre["latitude"],
        "date_mutation": pd.Timestamp.today(),
    }])
    prix_m2 = float(estimateur.predict(ligne)[0])
    return {
        "position": "fournie" if position_fournie else "centre de la commune (approximatif)",
        "prix_m2": round(prix_m2),
        "prix_estime": round(prix_m2 * bien.surface_bati, -3),
        "mediane_commune_m2": round(float(estimateur.baseline(ligne)[0])),
    }
