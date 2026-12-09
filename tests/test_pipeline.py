"""Tests sans réseau. Le test de chargement exige PostgreSQL."""
import gzip

import boto3
import numpy as np
import pandas as pd
import psycopg
import pytest
from fastapi.testclient import TestClient
from moto import mock_aws

from pipeline import api, config, load, sample, storage, train


def ventes_fictives() -> pd.DataFrame:
    lignes = []
    for i in range(400):
        maison = i % 3 == 0
        commune = "31901" if i % 2 else "31902"
        lignes.append({
            "date_mutation": pd.Timestamp(2022 + i % 4, 1 + i % 12, 1),
            "code_commune": commune,
            "type_logement": "Maison" if maison else "Appartement",
            "surface_bati": 40 + i % 80, "pieces": 3, "surface_terrain": 300 * maison,
            "longitude": 1.4, "latitude": 43.6,
            "prix_m2": (3500 if commune == "31901" else 2500) + i % 50,
        })
    return pd.DataFrame(lignes)


def test_stockage_s3(monkeypatch):
    monkeypatch.setenv("AWS_DEFAULT_REGION", "eu-west-3")
    with mock_aws():
        boto3.client("s3").create_bucket(
            Bucket="bkt", CreateBucketConfiguration={"LocationConstraint": "eu-west-3"}
        )
        assert not storage.existe("s3://bkt/raw", "2022/31.csv.gz")
        storage.ecrire("s3://bkt/raw", "2022/31.csv.gz", b"abc")
        assert storage.existe("s3://bkt/raw", "2022/31.csv.gz")
        assert storage.lire("s3://bkt/raw", "2022/31.csv.gz") == b"abc"


def test_decoupage_temporel():
    resultats = train.evaluer(ventes_fictives())
    assert resultats["annee_test"] == 2025
    assert resultats["ventes_apprentissage"] + resultats["ventes_test"] == 400


def test_api():
    estimateur = train.Estimateur().fit(ventes_fictives())
    api.app.dependency_overrides[api.modele] = lambda: estimateur
    client = TestClient(api.app)
    bien = {"code_commune": "31901", "type_logement": "Appartement",
            "surface_bati": 50, "pieces": 2}
    reponse = client.post("/estimation", json=bien)
    assert reponse.status_code == 200 and reponse.json()["prix_estime"] > 0
    assert client.post("/estimation", json={**bien, "code_commune": "99999"}).status_code == 404
    assert client.post("/estimation", json={**bien, "surface_bati": 1}).status_code == 422
    # Position fournie : acceptée si proche de la commune, refusée sinon
    proche = {**bien, "longitude": 1.4, "latitude": 43.6}
    reponse = client.post("/estimation", json=proche)
    assert reponse.status_code == 200 and reponse.json()["position"] == "fournie"
    loin = {**bien, "longitude": 2.35, "latitude": 48.85}
    assert client.post("/estimation", json=loin).status_code == 422
    assert client.post("/estimation", json={**bien, "longitude": 1.4}).status_code == 422
    api.app.dependency_overrides.clear()


def test_chargement_idempotent_et_atomique():
    try:
        connexion = psycopg.connect(config.dsn(), autocommit=True, connect_timeout=3)
    except psycopg.OperationalError:
        pytest.skip("PostgreSQL indisponible")
    nom = "test/00.csv.gz"
    with connexion:
        connexion.execute(load.DDL)
        try:
            contenu = sample.contenu(2022, mutations=20)
            lignes = load.charger(connexion, nom, contenu)
            assert lignes >= 20
            assert load.charger(connexion, nom, contenu) is None
            with pytest.raises(ValueError, match="colonnes absentes"):
                load.charger(connexion, nom, gzip.compress(b"a,b\n1,2\n"))
            compte = connexion.execute(
                "select count(*) from raw.dvf where fichier_source = %s", (nom,)
            ).fetchone()[0]
            assert compte == lignes  # l'échec n'a rien effacé
        finally:
            for table in ("raw.dvf", "raw.chargements"):
                connexion.execute(f"delete from {table} where fichier_source = %s", (nom,))


def test_voisins_n_utilisent_pas_le_prix_de_la_vente_elle_meme():
    ventes = ventes_fictives().iloc[:60].copy()
    ventes["longitude"] = 1.4 + np.arange(60) * 1e-4   # 60 ventes alignées
    ventes["latitude"] = 43.6
    ventes["type_logement"] = "Appartement"
    ventes["prix_m2"] = 3000.0
    ventes.loc[ventes.index[0], "prix_m2"] = 1_000_000.0   # une valeur extrême
    estimateur = train.Estimateur(("voisins",))
    estimateur._ajuster_voisins(ventes)
    voisins = estimateur._voisins(ventes, soi=True)
    # La vente extrême ne voit que des voisines à 3000 ; ses voisines proches, elles, la voient
    assert voisins["voisins_mediane"].iloc[0] == 3000.0
    assert voisins["voisins_mediane"].notna().all()
