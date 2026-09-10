# Logística e satisfação no e-commerce brasileiro

Projeto da disciplina ECOX14 — Engenharia de Dados na Prática (UNIFEI).
Pipeline de dados em três camadas sobre pedidos reais do marketplace Olist,
realizados no Brasil entre 2016 e 2018.

**Pergunta norteadora:** o que mais explica o atraso na entrega e a nota dada
pelo cliente — a distância entre vendedor e comprador, a categoria do produto
ou as características do município de destino?

Autor: Renan Rodrigues Lopes

---

## Fontes de dados

| Fonte | Formato | Acesso | Extraído | Link |
|---|---|---|---|---|
| Olist — Brazilian E-Commerce | CSV | API com token | 10/09/2026 | [kaggle.com/datasets/olistbr/brazilian-ecommerce](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) |
| Brazil Cities | CSV | API com token | 10/09/2026 | [kaggle.com/datasets/crisparada/brazilian-cities](https://www.kaggle.com/datasets/crisparada/brazilian-cities) |

**Chave de ligação entre as fontes:** nome do município e unidade federativa
(`customer_city` / `customer_state` e `seller_city` / `seller_state` no Olist;
`CITY` / `STATE` na base de municípios).
### Volume da camada bronze

| Tabela | Linhas | Colunas |
|---|---:|---:|
| customers | 99.441 | 5 |
| geolocation | 1.000.163 | 5 |
| order_items | 112.650 | 7 |
| order_payments | 103.886 | 5 |
| order_reviews | 99.224 | 7 |
| orders | 99.441 | 8 |
| products | 32.951 | 9 |
| sellers | 3.095 | 4 |
| product_category_name_translation | 71 | 2 |
| brazil_cities_rev2022 | 5.570 | 81 |

---

## Estrutura do repositório

```
projeto-TEP/
├── dados/
│   └── bronze/
│       ├── ingerir.py          ingestão automatizada das duas fontes
│       ├── olist/              9 tabelas + proveniencia.jsonl
│       └── cidades/            3 tabelas + proveniencia.jsonl
├── src/
│   ├── ler_dados.py
│   └── explorar.py             geração dos relatórios de perfil
├── relatorios/                 gerado por código, fora do versionamento
├── requirements.txt
└── README.md
```

---

## Defeitos conhecidos das fontes

### Olist (Kaggle)

- `order_delivered_customer_date` tem 2.965 (3,0%) valores ausentes.
  O cálculo de prazo de entrega vale para 96.476 pedidos, não para os 99.441.
- `order_delivered_carrier_date` tem 1.783 (1,8%) valores ausentes.
- `review_comment_title` e `review_comment_message` têm 88,3% e 58,7% de
  ausentes. É comportamento esperado: apenas a nota é obrigatória, o texto não.
  Não é defeito a corrigir.
- `order_status` é fortemente concentrado em `delivered` (91,4%).
- `order_id` e `customer_id` são únicos em `orders`, o que confirma a
  granularidade de um pedido por linha.
- Os nomes de município vêm em caixa baixa e sem acentuação, o que impede o
  cruzamento direto com a base de municípios.

### Brazil Cities (Kaggle)

- Nenhuma coluna é única isoladamente: existem municípios homônimos em estados
  diferentes. A chave é o par `CITY` + `STATE`.
- 3 pares cidade+UF repetidos. Nova Fátima/PR e Assis/SP são duplicatas
  idênticas. Paraty/RJ tem duas linhas que divergem apenas em `POST_OFFICES`
  (1 e 2), sem critério na própria base para decidir qual é a correta.
- `COMP_T` é constante em zero e `COMP_U` tem 99,5% de zeros: colunas sem
  informação útil.
- As colunas `COMP_*`, `GVA_*` e as contagens (`Cars`, `FIXED_PHONES`,
  `POST_OFFICES`) são valores absolutos, fortemente assimétricos
  (γ₁ entre 20 e 64) e correlacionados entre si. Refletem o porte do município
  antes de qualquer outra coisa