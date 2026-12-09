-- Ventes exploitables : un logement, un prix, une surface.
select
    id_mutation,
    date_mutation,
    code_departement,
    code_commune,
    code_postal,
    nom_commune,
    type_logement,
    surface_bati,
    pieces,
    surface_terrain,
    nombre_lots,
    nb_dependances,
    surface_carrez,
    longitude,
    latitude,
    valeur_fonciere,
    round(prix_m2, 2) as prix_m2
from {{ ref('int_mutations') }}
where motif_exclusion is null
