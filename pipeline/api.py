"""API d'estimation : uvicorn pipeline.api:app"""
from functools import lru_cache
from typing import Literal

import joblib
import pandas as pd
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

from pipeline import config

app = FastAPI(title="Estimation DVF")


class Bien(BaseModel):
    code_commune: str = Field(pattern=r"^\w{5}$", examples=["31555"])
    type_logement: Literal["Maison", "Appartement"]
    surface_bati: float = Field(ge=9, le=1000)
    pieces: int = Field(ge=0, le=30)
    surface_terrain: float = Field(0, ge=0)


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
    ligne = pd.DataFrame([{
        **bien.model_dump(),
        "longitude": centre["longitude"],
        "latitude": centre["latitude"],
        "date_mutation": pd.Timestamp.today(),
    }])
    prix_m2 = float(estimateur.predict(ligne)[0])
    return {
        "prix_m2": round(prix_m2),
        "prix_estime": round(prix_m2 * bien.surface_bati, -3),
        "mediane_commune_m2": round(float(estimateur.baseline(ligne)[0])),
    }
