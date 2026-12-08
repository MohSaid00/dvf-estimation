"""Configuration lue dans l'environnement : le même code vise le local ou le cloud."""
import os
from pathlib import Path

from psycopg.conninfo import make_conninfo

DEPARTEMENT = os.getenv("DVF_DEPARTEMENT", "31")
ANNEES = [int(a) for a in os.getenv("DVF_ANNEES", "2022,2023,2024,2025").split(",")]
# Dossier local ou "s3://bucket/prefixe"
RAW_URI = os.getenv("DVF_RAW_URI", "data/raw")
BASE_URL = "https://files.data.gouv.fr/geo-dvf/latest/csv"
MODEL_PATH = Path(os.getenv("DVF_MODEL_PATH", "models/modele.joblib"))
REPORTS = Path("reports")


def dsn() -> str:
    """Connexion PostgreSQL (variables PG* standard, comprises aussi par dbt ici)."""
    return make_conninfo(
        host=os.getenv("PGHOST", "localhost"),
        port=os.getenv("PGPORT", "5432"),
        user=os.getenv("PGUSER", "dvf"),
        password=os.getenv("PGPASSWORD", "dvf"),  # échappé, même avec \\ ou '
        dbname=os.getenv("PGDATABASE", "dvf"),
    )
