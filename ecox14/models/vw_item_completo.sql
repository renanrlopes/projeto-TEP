{{ config(materialized='view') }}

-- A tabela achatada, para quem consulta: a fato com as palavras das
-- dimensoes ao lado. E uma view: o banco refaz a juncao a cada consulta,
-- e nao sobra arquivo para manter sincronizado.
--
-- LEFT JOIN, e nao JOIN: o item sem municipio no cadastro nao pode sumir
-- da consulta.
select
    f.*,
    p.categoria,
    p.peso_g,
    m.nome                     as municipio,
    m.porte,
    m.populacao,
    m.idhm,
    m.pib_per_capita,
    m.tipologia_rural_urbana,
    m.agencias_correio_100mil_hab,
    m.pedidos_mil_hab
from {{ ref('fato_item') }} f
left join {{ ref('dim_produto') }} p using (produto_id)
left join {{ ref('dim_municipio') }} m using (municipio_id)
