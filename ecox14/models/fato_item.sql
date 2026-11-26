-- Fato: um item de um pedido por linha. Chave: pedido_id + item_id.
--
-- Atraso e nota sao do pedido e se repetem em cada item dele. Para
-- contar ou tirar media por pedido, use count(distinct pedido_id).
--
-- municipio_id fica ausente quando o cliente mora num distrito que nao
-- esta no cadastro de municipios: a linha continua na fato, porque a
-- distancia e a categoria dela servem a pergunta.
select
    order_id                              as pedido_id,
    order_item_id                         as item_id,
    product_id                            as produto_id,
    seller_id                             as vendedor_id,
    municipio_ibge                        as municipio_id,
    customer_state                        as uf_cliente,
    mes_compra,
    order_status                          as status_pedido,
    price                                 as preco,
    freight_value                         as frete,
    distancia_km,
    distancia_km_faixa                    as faixa_distancia,
    mesmo_estado,
    prazo_entrega_dias,
    prazo_prometido_dias,
    atraso_dias,
    atrasado,
    datas_inconsistentes,
    cast(review_score as integer)         as nota,
    tem_comentario
from {{ source('prata', 'itens_enriquecidos') }}
