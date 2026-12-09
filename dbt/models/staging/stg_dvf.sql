-- Typage uniquement : aucune ligne supprimée, aucune règle métier ici.
select
    id_mutation,
    date_mutation::date                          as date_mutation,
    numero_disposition,
    nature_mutation,
    valeur_fonciere::numeric                     as valeur_fonciere,
    code_commune,
    code_postal,
    nom_commune,
    code_departement,
    id_parcelle,
    numero_volume,
    adresse_numero,
    adresse_suffixe,
    adresse_code_voie,
    lot1_numero,
    nombre_lots::integer                         as nombre_lots,
    -- Surface Carrez de la ligne : somme des lots renseignés (null si aucun)
    nullif(
        coalesce(lot1_surface_carrez::numeric, 0) + coalesce(lot2_surface_carrez::numeric, 0)
        + coalesce(lot3_surface_carrez::numeric, 0) + coalesce(lot4_surface_carrez::numeric, 0)
        + coalesce(lot5_surface_carrez::numeric, 0), 0
    )                                            as surface_carrez,
    type_local,
    surface_reelle_bati::numeric                 as surface_bati,
    nombre_pieces_principales::numeric::integer  as pieces,
    nature_culture,
    surface_terrain::numeric                     as surface_terrain,
    longitude::double precision                  as longitude,
    latitude::double precision                   as latitude
from {{ source('raw', 'dvf') }}
