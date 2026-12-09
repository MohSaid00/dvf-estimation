-- Médiane annuelle et évolution sur un an, par commune et type de logement.
with annuel as (
    select
        code_commune,
        max(nom_commune) as nom_commune,
        type_logement,
        extract(year from date_mutation)::integer as annee,
        count(*) as nb_ventes,
        percentile_cont(0.5) within group (order by prix_m2)::numeric(10, 2) as prix_m2_median
    from {{ ref('fct_ventes') }}
    group by code_commune, type_logement, extract(year from date_mutation)
),

avec_precedent as (
    select
        *,
        lag(prix_m2_median) over w as median_precedente,
        lag(annee) over w          as annee_precedente
    from annuel
    window w as (partition by code_commune, type_logement order by annee)
)

select
    code_commune,
    nom_commune,
    type_logement,
    annee,
    nb_ventes,
    prix_m2_median,
    case
        when annee_precedente = annee - 1
            then round(100 * (prix_m2_median / median_precedente - 1), 1)
    end as evolution_pct
from avec_precedent
