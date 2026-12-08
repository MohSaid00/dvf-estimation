"""Stockage des fichiers bruts : dossier local ou bucket S3, même interface."""
from pathlib import Path


def _s3(uri: str, nom: str):
    import boto3  # importé seulement si S3 est utilisé

    bucket, _, prefixe = uri.removeprefix("s3://").partition("/")
    cle = f"{prefixe.rstrip('/')}/{nom}".lstrip("/")
    return boto3.client("s3"), bucket, cle


def existe(uri: str, nom: str) -> bool:
    if not uri.startswith("s3://"):
        return (Path(uri) / nom).exists()
    client, bucket, cle = _s3(uri, nom)
    reponse = client.list_objects_v2(Bucket=bucket, Prefix=cle)
    return any(o["Key"] == cle for o in reponse.get("Contents", []))


def ecrire(uri: str, nom: str, contenu: bytes) -> None:
    if uri.startswith("s3://"):
        client, bucket, cle = _s3(uri, nom)
        client.put_object(Bucket=bucket, Key=cle, Body=contenu)
        return
    chemin = Path(uri) / nom
    chemin.parent.mkdir(parents=True, exist_ok=True)
    # Écriture puis renommage : jamais de fichier à moitié écrit
    temporaire = chemin.with_suffix(".tmp")
    temporaire.write_bytes(contenu)
    temporaire.replace(chemin)


def lire(uri: str, nom: str) -> bytes:
    if uri.startswith("s3://"):
        client, bucket, cle = _s3(uri, nom)
        return client.get_object(Bucket=bucket, Key=cle)["Body"].read()
    return (Path(uri) / nom).read_bytes()
