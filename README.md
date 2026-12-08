# Estimation immobilière à partir de DVF

Des fichiers bruts de [Demandes de valeurs foncières géolocalisées](https://www.data.gouv.fr/datasets/demandes-de-valeurs-foncieres-geolocalisees)
(Licence Ouverte 2.0) jusqu'à une API d'estimation du prix d'un logement.

```mermaid
flowchart LR
    A[CSV DVF] --> B[Zone brute<br/>disque ou S3] --> C[(PostgreSQL<br/>raw)]
    C --> D[dbt<br/>staging puis marts] --> E[Modèle<br/>scikit-learn] --> F[API FastAPI]
    D --> G[Rapport qualité]
```

## Le problème intéressant

`valeur_fonciere` est le prix de **toute** la vente, répété sur chaque ligne
(logement, dépendance, parcelle). La sommer ligne par ligne surestime les montants.
`int_mutations.sql` ramène les données à une ligne par vente et note pourquoi
chaque vente écartée l'est.

## Résultats

> À remplir avec le workflow « Pipeline sur données réelles ».

| Sur la dernière année | Médiane par commune (baseline) | Modèle |
|---|---|---|
| Erreur médiane (%) | à mesurer | à mesurer |
| Estimations à moins de 20 % (%) | à mesurer | à mesurer |
| Erreur absolue moyenne (€/m²) | à mesurer | à mesurer |

Surestimation de la somme naïve : à mesurer.

## Lancer

Python 3.13, Docker avec Compose, `make`.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
make db      # PostgreSQL local
make demo    # données fictives, sans internet
make test
make reel    # vraies données (département 31, 2022 à 2025)
make api     # puis http://localhost:8000/docs
```

Autre département : `DVF_DEPARTEMENT=33 make reel`.

## Choix techniques

- **Chargement idempotent et atomique** : empreinte SHA-256 par fichier, une transaction.
- **Brut en texte, typage dans dbt** : le chargement ne transforme rien.
- **Tests** : unicité, valeurs admises, table non vide, test unitaire SQL du dédoublonnage.
- **Découpage temporel** : évaluation sur l'année la plus récente, jamais mélangée au passé.
- **Baseline** : le modèle n'a d'intérêt que s'il bat la médiane par commune.
- **Local ou cloud** : seules les variables `DVF_RAW_URI` et `PG*` changent.
- **Pas d'Airflow** : une tâche semestrielle et linéaire tient dans GitHub Actions.

## Limites

- DVF ne dit rien de l'état du bien, de l'étage ou du diagnostic énergétique.
- L'Alsace-Moselle et Mayotte ne sont pas couvertes.
- Deux logements identiques sans numéro de lot dans une même vente sont fusionnés.
- Les seuils d'aberration (voir `dbt_project.yml`) s'appliquent aussi à l'année de test.
- L'API estime à la date du jour : les arbres ne prolongent pas une tendance de prix.
- L'API situe le bien au centre des ventes de sa commune.
