-- Passa quando devolve ZERO linhas.
-- O grao da fato e um item de um pedido: o par pedido_id + item_id nao
-- pode aparecer duas vezes. Nao ha teste pronto para chave composta.
select pedido_id, item_id, count(*) as vezes
from {{ ref('fato_item') }}
group by pedido_id, item_id
having count(*) > 1
