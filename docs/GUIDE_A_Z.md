# Guide de A à Z

## A. Mettre le code sur GitHub (10 min)
Crée un dépôt vide `dvf-estimation` sur github.com (sans README), puis dans le dossier :

```bash
git init -b main
git add .
git commit -m "Pipeline DVF : ingestion, dbt, modèle, API"
git remote add origin https://github.com/MohSaid00/dvf-estimation.git
git push -u origin main
```

## B. Vérifier la CI (5 min)
Onglet **Actions** : le workflow « CI » doit être vert (tests, démo, Terraform).

## C. Obtenir les vrais chiffres (10 min, rien à installer)
Actions > « Pipeline sur données réelles » > **Run workflow**.
Le résumé de l'exécution affiche le rapport qualité et les métriques.
Reporte-les dans le tableau du README.

Si le modèle ne bat pas la baseline, écris-le tel quel et cherche pourquoi.

## D. Faire tourner en local
Suis la section « Lancer » du README. Puis explore la base :

```bash
docker compose exec db psql -U dvf -c "select * from analytics.mart_prix_commune order by nb_ventes desc limit 10"
```

## E. L'API
Après `make reel` : `make api`, ouvre http://localhost:8000/docs et fais une capture.
En conteneur : `docker compose up --build api`.

## F. Comprendre (le plus important)
Lis dans l'ordre : `int_mutations.sql`, `mart_prix_commune.sql`, `load.py`, `train.py`.
Puis réponds sans notes aux questions de `ENTRETIEN.md`.

## G. AWS : S3 (facultatif, compte et carte bancaire nécessaires)
1. Crée le compte, active la double authentification sur le compte racine.
2. Crée un accès pour toi (pas les clés racine), installe AWS CLI et Terraform.
3. Puis :

```bash
cd infra
terraform init
terraform apply -var email_alerte=toi@exemple.fr   # alerte de budget, bucket, droits
export DVF_RAW_URI=$(terraform output -raw bucket)
cd .. && make reel
```

## H. AWS : base RDS (facultatif, consomme des crédits)

```bash
cd infra
terraform apply -var email_alerte=toi@exemple.fr -var creer_base=true \
  -var mon_ip=$(curl -s https://checkip.amazonaws.com)
export PGHOST=$(terraform output -raw hote_base) PGSSLMODE=require
export PGPASSWORD="$(aws secretsmanager get-secret-value \
  --secret-id "$(terraform output -raw secret_base)" \
  --query SecretString --output text | python3 -c 'import json,sys; print(json.load(sys.stdin)["password"])')"
cd .. && make reel
```

## I. Tout supprimer
Après tes captures d'écran :

```bash
cd infra && terraform destroy -var email_alerte=toi@exemple.fr
```
Vérifie ensuite dans la console de facturation. Une alerte de budget prévient, elle ne bloque rien.

## Z. CV
Seulement après l'étape C, avec tes chiffres. Modèle de ligne :

> **Estimation immobilière (DVF)** : pipeline Python, PostgreSQL et dbt avec tests et CI,
> modèle scikit-learn évalué sur l'année suivante (erreur médiane X % contre Y % pour la
> baseline), servi par une API FastAPI.

N'ajoute « AWS » et « Terraform » que si tu as fait les étapes G à I.
