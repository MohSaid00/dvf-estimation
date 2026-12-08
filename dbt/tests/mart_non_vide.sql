-- Échoue si le pipeline produit une table vide (les autres tests passeraient).
select 1 where not exists (select 1 from {{ ref('fct_ventes') }})
