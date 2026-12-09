-- Une ligne par mutation, avec le motif d'exclusion éventuel.
--
-- Piège central de DVF : valeur_fonciere est le prix de TOUTE la mutation,
-- répété sur chacune de ses lignes. La sommer par ligne compte plusieurs fois.

with lignes as (
    select * from {{ ref('stg_dvf') }}
),

-- Un même local réapparaît pour chaque nature de culture de la parcelle.
-- Limite : deux logements strictement identiques sans numéro de lot sont fusionnés.
locaux as (
    select distinct
        id_mutation, id_parcelle, numero_volume, adresse_numero, adresse_suffixe,
        adresse_code_voie, lot1_numero, type_local, surface_bati, pieces, surface_carrez
    from lignes
    where type_local is not null
),

composition as (
    select
        id_mutation,
        count(*) filter (where type_local in ('Maison', 'Appartement'))  as nb_logements,
        count(*) filter (where type_local like 'Local%')                 as nb_locaux_pro,
        count(*) filter (where type_local = 'Dépendance')                as nb_dependances,
        max(surface_carrez) filter (where type_local in ('Maison', 'Appartement')) as surface_carrez,
        min(type_local) filter (where type_local in ('Maison', 'Appartement')) as type_logement,
        max(surface_bati) filter (where type_local in ('Maison', 'Appartement')) as surface_bati,
        max(pieces) filter (where type_local in ('Maison', 'Appartement'))       as pieces
    from locaux
    group by id_mutation
),

-- Une parcelle peut apparaître plusieurs fois : on dédoublonne avant de sommer.
terrains as (
    select id_mutation, sum(surface_terrain) as surface_terrain
    from (
        select distinct id_mutation, id_parcelle, nature_culture, surface_terrain
        from lignes
    ) as parcelles
    group by id_mutation
),

mutations as (
    select
        id_mutation,
        min(date_mutation)               as date_mutation,
        min(nature_mutation)             as nature_mutation,
        max(valeur_fonciere)             as valeur_fonciere,
        count(distinct valeur_fonciere)  as nb_valeurs,
        count(distinct code_commune)     as nb_communes,
        min(code_commune)                as code_commune,
        min(code_postal)                 as code_postal,
        max(nombre_lots)                 as nombre_lots,
        min(nom_commune)                 as nom_commune,
        min(code_departement)            as code_departement,
        avg(longitude)                   as longitude,
        avg(latitude)                    as latitude,
        count(*)                         as nb_lignes,
        sum(valeur_fonciere)             as somme_naive
    from lignes
    group by id_mutation
),

jointes as (
    select
        m.*,
        coalesce(c.nb_logements, 0)       as nb_logements,
        coalesce(c.nb_locaux_pro, 0)      as nb_locaux_pro,
        coalesce(c.nb_dependances, 0)     as nb_dependances,
        c.surface_carrez,
        c.type_logement,
        c.surface_bati,
        c.pieces,
        coalesce(t.surface_terrain, 0)    as surface_terrain,
        m.valeur_fonciere / nullif(c.surface_bati, 0) as prix_m2
    from mutations as m
    left join composition as c using (id_mutation)
    left join terrains as t using (id_mutation)
)

select
    *,
    case
        when nature_mutation <> 'Vente' then 'pas une vente simple'
        when valeur_fonciere is null then 'valeur absente'
        when nb_valeurs > 1 or nb_communes > 1 then 'mutation composite'
        when nb_logements = 0 then 'aucun logement'
        when nb_logements > 1 then 'plusieurs logements'
        when nb_locaux_pro > 0 then 'local professionnel inclus'
        when surface_bati is null or surface_bati < {{ var('surface_min') }}
            then 'surface absente ou trop petite'
        when prix_m2 not between {{ var('prix_m2_min') }} and {{ var('prix_m2_max') }}
            then 'prix au m2 aberrant'
    end as motif_exclusion
from jointes
