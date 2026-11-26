-- Dimensao: um produto por linha. A categoria e uma das tres
-- explicacoes candidatas da pergunta norteadora.
select
    product_id              as produto_id,
    product_category_name   as categoria,
    product_weight_g        as peso_g,
    product_length_cm       as comprimento_cm,
    product_height_cm       as altura_cm,
    product_width_cm        as largura_cm,
    product_photos_qty      as fotos
from {{ source('prata', 'produtos') }}
