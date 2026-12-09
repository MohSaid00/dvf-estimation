# Estimation immobilière à partir de DVF

Pipeline de données complet : des fichiers bruts de
[Demandes de valeurs foncières géolocalisées](https://www.data.gouv.fr/datasets/demandes-de-valeurs-foncieres-geolocalisees)
(Licence Ouverte 2.0) jusqu'à une API qui estime le prix d'un logement.
Testé sur la Haute-Garonne (31), ventes de 2022 à 2025.

```mermaid
flowchart LR
    A[CSV DVF] --> B[Zone brute<br/>disque ou S3] --> C[(PostgreSQL<br/>raw)]
    C --> D[dbt<br/>staging puis marts] --> E[Modèle<br/>scikit-learn] --> F[API FastAPI]
    D --> G[Rapport qualité]
```

## Le problème intéressant

`valeur_fonciere` est le prix de **toute** la vente, répété sur chaque ligne (logement,
dépendance, parcelle). Sommer les prix ligne par ligne compte plusieurs fois la même vente :
sur ce jeu de données, **la somme naïve est 7,6 fois trop grande** (224 Md€ au lieu de 29,5 Md€).
`dbt/models/marts/int_mutations.sql` ramène les données à une ligne par vente et note pourquoi
chaque vente écartée l'est.

| Sur 120 593 ventes | Nombre |
|---|---|
| Conservées (un logement, un prix, une surface) | 75 594 |
| Aucun logement (terrains, locaux) | 25 145 |
| Pas une vente simple (vente sur plan, etc.) | 14 641 |
| Plusieurs logements pour un seul prix | 2 881 |
| Autres motifs (local professionnel, prix aberrant, valeur absente…) | 2 332 |

## Résultats

Apprentissage sur 2022-2024, évaluation sur **2025** (environ 19 000 ventes jamais vues).

| Modèle | Erreur médiane | Estimations à moins de 20 % | Erreur absolue moyenne |
|---|---|---|---|
| Médiane par commune et type de bien (baseline) | 17,3 % | 55,6 % | 698 €/m² |
| Gradient boosting, colonnes de base | 12,8 % | 68,8 % | 519 €/m² |
| + code postal, lots, annexes, prix des ventes voisines | **12,1 %** | **70,6 %** | **498 €/m²** |

Ces chiffres sont reproduits à chaque lancement du workflow GitHub « Pipeline sur données réelles »
(à 0,1 point près d'une machine à l'autre : petites différences numériques).

Chaque famille de colonnes a été ajoutée seule (`python -m pipeline.experiences`) :

| Colonnes ajoutées | Erreur médiane |
|---|---|
| code postal | 12,77 % |
| lots (nombre, surface Carrez) | 12,72 % |
| annexes (nombre de dépendances) | 12,68 % |
| prix médian des 20 ventes voisines | 12,32 % |
| toutes | 12,1 % |

Le gain par rapport à la base est modeste : DVF ne contient ni l'état du bien, ni l'étage,
ni le diagnostic énergétique. Six réglages du modèle ont été comparés sur 2024
(`python -m pipeline.reglages`) : écart d'au plus 0,5 point, et aucun effet sur 2025.

## Lancer

Python 3.13 et Docker (avec Compose).

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # Linux/macOS : source .venv/bin/activate
pip install -r requirements-dev.txt
docker compose up -d --wait db
python -m pipeline.extract            # télécharge 2022 à 2025
python -m pipeline.load               # charge dans PostgreSQL (rejouable sans doublons)
dbt build --project-dir dbt --profiles-dir dbt
python -m pipeline.report             # reports/qualite.md
python -m pipeline.train              # reports/metriques.json et models/modele.joblib
uvicorn pipeline.api:app
```

Sous Linux ou macOS, `make reel` enchaîne ces étapes ; `make demo` les joue sur des données
**fictives**, sans internet. Autre département : `DVF_DEPARTEMENT=33`.

## L'API

Documentation interactive sur http://localhost:8000/docs.

```json
POST /estimation
{"code_commune": "31555", "type_logement": "Appartement", "surface_bati": 60,
 "pieces": 3, "longitude": 1.4437, "latitude": 43.6045}
```

![Exemple d'estimation](docs/exemple.jpg)

Réponse (centre de Toulouse) : `prix_m2` 3 515, `prix_estime` 211 000 €. Sans position, le bien
est placé au centre des ventes de la commune et la réponse l'indique. Une position à plus de
30 km de la commune est refusée.

## Choix techniques

- **Chargement idempotent et atomique** : empreinte SHA-256 par fichier, une transaction.
- **Brut en texte, typage dans dbt** : le chargement ne transforme rien.
- **Tests** : unicité, valeurs admises, table non vide, test unitaire SQL du dédoublonnage,
  tests Python (S3 simulé, chargement, API, absence de fuite dans les voisins).
- **Découpage temporel** : évaluation sur l'année la plus récente, jamais mélangée au passé.
- **Pas de fuite de données** : médianes et voisins calculés sur l'apprentissage seul ; pour une
  vente de l'apprentissage, sa propre ligne est retirée de ses voisines.
- **Réglages choisis sans regarder l'année de test.**
- **Local ou cloud** : seules les variables `DVF_RAW_URI` et `PG*` changent.
- **CI GitHub Actions** : tests et démo sur données fictives ; un second workflow lance le
  pipeline sur les vraies données à la demande.

## Limites

- Erreur médiane de 12 % : sans état du bien ni étage, on ne peut pas faire beaucoup mieux.
- Sans position, l'API place le bien au centre des ventes de la commune, ce qui biaise
  les grandes communes.
- L'Alsace-Moselle et Mayotte ne sont pas couvertes par DVF.
- Deux logements identiques sans numéro de lot dans une même vente sont fusionnés.
- Les seuils d'aberration (`dbt/dbt_project.yml`) s'appliquent aussi à l'année de test.
- Le dossier `infra/` (Terraform : bucket S3, droits, base RDS, alerte de budget) est écrit et
  validé en CI (`terraform validate`), mais **pas encore appliqué** sur un compte AWS.