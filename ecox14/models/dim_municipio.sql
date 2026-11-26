-- Dimensao: um municipio brasileiro por linha.
-- Os nomes tecnicos da fonte viram nomes de negocio aqui, na Ouro.

with demanda as (
    -- pedidos_mil_hab nasceu na juncao (src/enriquecer.py) e se repete em
    -- cada item do municipio. E um atributo do municipio: sobe para a
    -- dimensao, uma vez por municipio.
    select municipio_ibge, max(pedidos_mil_hab) as pedidos_mil_hab
    from {{ source('prata', 'itens_enriquecidos') }}
    where municipio_ibge is not null
    group by municipio_ibge
)

select
    m.chave_municipio             as municipio_id,
    m."CITY"                      as nome,
    m."STATE"                     as uf,
    m."CAPITAL"                   as capital,
    m."ESTIMATED_POP"             as populacao,
    m."ESTIMATED_POP_faixa"       as porte,
    m."AREA"                      as area_km2,
    m.densidade_hab_km2,
    m."IDHM"                      as idhm,
    m."IDHM_Renda"                as idhm_renda,
    m."GDP_CAPITA"                as pib_per_capita,
    m."RURAL_URBAN"               as tipologia_rural_urbana,
    m."POST_OFFICES"              as agencias_correio,
    m.agencias_correio_100mil_hab,
    m."LAT"                       as latitude,
    m."LONG"                      as longitude,
    d.pedidos_mil_hab
from {{ source('prata', 'municipios') }} m
left join demanda d on d.municipio_ibge = m.chave_municipio
