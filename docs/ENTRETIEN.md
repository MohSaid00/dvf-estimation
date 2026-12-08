# Questions probables

**Pourquoi ne peut-on pas sommer `valeur_fonciere` ?**
C'est le prix de la vente entière, répété sur chaque ligne.

**Pourquoi écarter les ventes de plusieurs logements ?**
Il n'y a qu'un prix global : impossible de le répartir sans inventer.

**Que se passe-t-il si on relance le chargement ?**
Même empreinte : rien. Fichier modifié : ses lignes sont remplacées dans une
transaction ; en cas d'erreur, l'ancienne version reste.

**Pourquoi pas un découpage aléatoire ?**
Le modèle apprendrait sur des ventes postérieures à celles qu'il estime.

**Où pourrait-il y avoir une fuite de données ?**
Dans la médiane par commune : elle est calculée sur l'apprentissage seul.

**Pourquoi prédire un écart à la médiane ?**
Le niveau local est donné par la médiane ; le modèle apprend seulement la correction.

**Que ferais-tu avec 100 fois plus de données ?**
Modèles dbt incrémentaux, partitionnement par année, entrepôt colonne,
fichiers Parquet sur S3.

**Que manque-t-il pour la production ?**
Authentification de l'API, versionnement des modèles, suivi de la dérive,
état Terraform distant.
