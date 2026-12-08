"""Charge les fichiers bruts dans raw.dvf (tout en texte, typage fait par dbt).

Idempotent : un fichier inchangé est ignoré, un fichier modifié remplace
uniquement ses propres lignes, dans une seule transaction.
"""
import csv
import gzip
import hashlib
import io

import psycopg

from pipeline import config, storage
from pipeline.extract import nom_fichier
from pipeline.schema import COLONNES

DDL = f"""
create schema if not exists raw;
create table if not exists raw.dvf (
    {", ".join(f"{c} text" for c in COLONNES)},
    fichier_source text not null
);
create index if not exists dvf_fichier on raw.dvf (fichier_source);
create table if not exists raw.chargements (
    fichier_source text primary key,
    empreinte text not null,
    lignes integer not null,
    charge_le timestamptz not null default now()
);
"""


def charger(connexion, nom: str, contenu: bytes) -> int | None:
    """Retourne le nombre de lignes chargées, ou None si le fichier est inchangé."""
    empreinte = hashlib.sha256(contenu).hexdigest()
    with connexion.transaction(), connexion.cursor() as curseur:
        curseur.execute(
            "select empreinte from raw.chargements where fichier_source = %s", (nom,)
        )
        ancien = curseur.fetchone()
        if ancien and ancien[0] == empreinte:
            return None

        texte = io.TextIOWrapper(
            gzip.GzipFile(fileobj=io.BytesIO(contenu)), encoding="utf-8", newline=""
        )
        lecteur = csv.DictReader(texte)
        manquantes = set(COLONNES) - set(lecteur.fieldnames or [])
        if manquantes:
            raise ValueError(f"{nom} : colonnes absentes {sorted(manquantes)}")

        curseur.execute("delete from raw.dvf where fichier_source = %s", (nom,))
        lignes = 0
        cible = f"copy raw.dvf ({', '.join(COLONNES)}, fichier_source) from stdin"
        with curseur.copy(cible) as copie:
            for ligne in lecteur:
                copie.write_row([ligne[c] or None for c in COLONNES] + [nom])
                lignes += 1
        curseur.execute(
            """insert into raw.chargements (fichier_source, empreinte, lignes)
               values (%s, %s, %s)
               on conflict (fichier_source) do update
               set empreinte = excluded.empreinte, lignes = excluded.lignes,
                   charge_le = now()""",
            (nom, empreinte, lignes),
        )
    return lignes


def retirer_hors_selection(connexion, noms: list[str]) -> None:
    """La base reflète exactement la sélection : pas de restes d'un ancien essai."""
    with connexion.transaction():
        for table in ("raw.dvf", "raw.chargements"):
            connexion.execute(f"delete from {table} where fichier_source <> all(%s)", (noms,))


def main() -> None:
    noms = [nom_fichier(a, config.DEPARTEMENT) for a in config.ANNEES]
    with psycopg.connect(config.dsn(), autocommit=True) as connexion:
        connexion.execute(DDL)
        retirer_hors_selection(connexion, noms)
        for nom in noms:
            lignes = charger(connexion, nom, storage.lire(config.RAW_URI, nom))
            print(f"{nom} : {'inchangé' if lignes is None else f'{lignes} lignes'}")


if __name__ == "__main__":
    main()
