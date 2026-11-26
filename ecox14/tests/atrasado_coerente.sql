-- Passa quando devolve ZERO linhas.
-- atrasado e derivado de atraso_dias na prata: precisa ser verdadeiro
-- exatamente quando o atraso e positivo, e ausente quando nao ha entrega.
select pedido_id, item_id, atraso_dias, atrasado
from {{ ref('fato_item') }}
where (atraso_dias is null) <> (atrasado is null)
   or atrasado <> (atraso_dias > 0)
