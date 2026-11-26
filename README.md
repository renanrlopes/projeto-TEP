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

**Chave de ligação entre as fontes:** `chave_municipio`, no formato
`cidade|UF`, sem acento e em minúscula (ex.: `sao paulo|SP`). Só o nome não
basta: existem municípios homônimos em UFs diferentes. É construída por
`limpeza.chave_municipio()` nas duas fontes.

**Onde está o tempo:** no próprio Olist. Cada pedido tem cinco datas, com dia
e hora (compra, aprovação, envio, entrega e data prevista), de setembro de
2016 a outubro de 2018. Por isso o projeto não precisa de uma terceira fonte
só para ter tempo: a série mensal sai da prata (`pedidos_por_mes`).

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
| brazil_cities_rev2022 | 5.578 | 81 |

---

## Como reproduzir

Testado com Python 3.13, no Windows. Os comandos partem da raiz do projeto,
com o ambiente virtual ativado.

```
python -m venv .venv
.venv\Scripts\Activate.ps1          # Windows (PowerShell)
pip install -r requirements.txt
```

A ingestão usa um token pessoal do Kaggle, que nunca entra no repositório.
Crie um arquivo `.env` na raiz com a linha `KAGGLE_API_TOKEN=seu_token`.

Um comando roda o pipeline inteiro, do Kaggle até a camada Ouro testada:

```
python src/pipeline.py                  # todas as etapas
python src/pipeline.py transformacao    # retoma de uma etapa do meio
```

As etapas, em ordem, são `ingestao`, `transformacao`, `enriquecimento`,
`carga` e `modelagem`. Um nome inválido faz o pipeline listar as etapas
válidas e sair. Retomar do meio evita refazer a ingestão, que baixa cerca de
130 MB do Kaggle e grava uma bronze nova a cada execução.

O log sai no terminal e em `pipeline.log`, na raiz. Ele não é versionado: o
registro permanente do que cada camada produziu fica nos arquivos
`proveniencia.jsonl`.

Depois do pipeline, o painel:

```
streamlit run dashboard/painel.py
```

Os Parquets da prata e o banco `dados/ouro/projeto.duckdb` são descartáveis:
o pipeline os reconstrói a partir da bronze. Os arquivos `proveniencia.jsonl`
não devem ser apagados: são o registro histórico das execuções e não se
reconstroem iguais.

Dois scripts ficam fora do pipeline, porque servem para olhar a fonte e não
produzem dado: `src/ler_dados.py` (confere a estrutura dos pedidos) e
`src/explorar.py` (relatórios de perfil em `relatorios/`).

---

## Estrutura do repositório

```
projeto-TEP/
├── src/                        pipeline em Python
│   ├── pipeline.py             ponto de entrada: roda as etapas em ordem
│   ├── config.py               caminhos, parâmetros e configuração do log
│   ├── ingerir.py              bronze: Olist e Brazil Cities, via kagglehub
│   ├── transformar_olist.py    prata: 8 tabelas do Olist
│   ├── transformar_cidades.py  prata: municípios
│   ├── enriquecer.py           prata: junta itens, pedidos, avaliações,
│   │                           clientes, produtos e municípios
│   ├── carga.py                copia a prata para o DuckDB e confere a Ouro
│   ├── limpeza.py              funções de limpeza de uma tabela
│   ├── juncao.py               funções de junção entre duas tabelas
│   ├── explorar.py             relatórios de perfil, fora do pipeline
│   └── ler_dados.py            conferência de estrutura, fora do pipeline
├── ecox14/                     projeto dbt: a camada Ouro
│   ├── dbt_project.yml
│   ├── profiles.yml            conexão do dbt com o DuckDB, caminho relativo
│   ├── models/                 dim_municipio, dim_produto, fato_item,
│   │   │                       vw_item_completo
│   │   ├── sources.yml         tabelas da prata que o dbt lê
│   │   └── schema.yml          descrição e testes de cada coluna
│   └── tests/                  testes escritos à mão (grão e coerência)
├── dashboard/                  painel Streamlit, fora do pipeline
│   ├── painel.py               só a tela
│   └── consultas.py            o SQL do painel, uma função por pergunta
├── dados/                      gerado pelo pipeline
│   ├── bronze/                 imutável, uma pasta por fonte, data no nome
│   ├── prata/                  Parquet: olist/, cidades/, enriquecido/
│   └── ouro/                   projeto.duckdb, esquemas prata e ouro
├── relatorios/                 gerado por explorar.py
├── pipeline.log                log do pipeline
├── requirements.txt
└── README.md
```

Todos os caminhos ficam em `src/config.py`, calculados a partir do próprio
arquivo: os scripts funcionam qualquer que seja a pasta de onde são chamados.

Os módulos se importam em um sentido só: `pipeline` chama as etapas, as
etapas usam `limpeza` e `juncao`, e todos leem `config`. `config` não importa
ninguém, e `limpeza` não conhece nenhuma etapa.

**Por que `dashboard/` fica fora de `src/`.** O que está em `src/` produz
dado. O painel só lê a camada Ouro, abre o banco em modo somente leitura e é
executado por outro programa, o `streamlit`. Ele não importa nada de `src/`:
é cliente do pipeline, não uma etapa dele.

Sobe para o GitHub: código, README e os arquivos `proveniencia.jsonl`. Fica
de fora o que o código refaz: prata, banco, relatórios e logs.

Os arquivos de dados da bronze também ficam de fora, por decisão: são cerca
de 132 MB, um deles com 61 MB, e as duas fontes são versionadas no Kaggle, de
onde `ingerir.py` as recupera. A bronze atual corresponde à versão 2 do Olist
e à versão 5 do Brazil Cities. Extrações novas gravam a versão no campo
`versao_fonte` da proveniência; as linhas de 10/09/2026 são anteriores a ele.

Uma segunda extração, em 22/11/2026, pelo pipeline completo, trouxe as mesmas
versões (Olist 2, Brazil Cities 5): os 12 arquivos são idênticos byte a byte
aos de 10/09. A bronze guarda as duas, como manda a regra da imutabilidade, e
a prata é feita sempre a partir da mais recente.

---

## Defeitos conhecidos das fontes

### Olist (Kaggle)

- `order_delivered_customer_date` tem 2.965 (3,0%) valores ausentes.
  O cálculo de prazo de entrega vale para 96.476 pedidos, não para os 99.441.
- `order_delivered_carrier_date` tem 1.783 (1,8%) valores ausentes.
- 8 pedidos com status `delivered` não têm data de entrega.
- 1.382 pedidos têm datas fora de ordem: 1.359 entregues à transportadora
  antes da aprovação, 166 antes da compra, 61 entregues ao cliente antes da
  aprovação e 23 antes de chegarem à transportadora. Um pedido pode cair em
  mais de um caso. Nenhuma entrega vem antes da compra.
- A série no tempo tem buracos: novembro de 2016 não tem nenhum pedido,
  dezembro de 2016 tem 1, e setembro e outubro de 2018 têm 16 e 4, nenhum
  entregue. A série útil vai de janeiro de 2017 a agosto de 2018.
- `review_comment_title` e `review_comment_message` têm 88,3% e 58,7% de
  ausentes. É comportamento esperado: apenas a nota é obrigatória, o texto não.
  Não é defeito a corrigir.
- 547 pedidos têm mais de uma avaliação; em 202 deles as notas diferem.
  768 pedidos não têm avaliação.
- `order_status` é fortemente concentrado em `delivered` (97,0%).
- `order_id` e `customer_id` são únicos em `orders`, o que confirma a
  granularidade de um pedido por linha.
- Os nomes de município vêm em caixa baixa e sem acentuação, o que impede o
  cruzamento direto com a base de municípios.
- `seller_city` mistura o nome com a UF (`sbc/sp`, `lages   sc`,
  `cariacica / es`), tem erros de digitação (`sao pauo`, `floranopolis`,
  `cascavael`) e, em dois casos, nem é cidade: um CEP (`04482255`) e um
  e-mail. Em outros cinco traz o nome de um estado ou bairro (`bahia`,
  `santa catarina`, `parana`, `minas gerais`, `centro`).
- 35 vendedores declaram uma UF que contradiz o CEP, quase sempre SP
  (`caxias do sul`/SP com CEP do RS). Nos clientes isso não acontece.
- Os prefixos de CEP perderam o zero à esquerda no CSV: `1037` era `01037`.
- `geolocation` tem 261.831 linhas idênticas e várias coordenadas por
  prefixo de CEP; 27 pontos caem fora do território brasileiro.
- `products` escreve `lenght` no lugar de `length` nos nomes de coluna;
  4 produtos têm peso zero e 610 não têm categoria.
- 383 itens têm frete zero (frete grátis, não é erro).

### Brazil Cities (Kaggle)

- O arquivo tem 5.578 linhas para 5.570 municípios. As 8 a mais são:
  - 2 lagoas (Lagoa dos Patos/RS e Lagoa Mirim/RS), que o IBGE lista como
    áreas lacustres, não como municípios;
  - 3 duplicatas de cidade+UF: Nova Fátima/PR e Assis/SP são idênticas;
    Paraty/RJ tem duas linhas que divergem apenas em `POST_OFFICES` (1 e 2);
  - 3 municípios repetidos com grafias diferentes, cada linha com metade dos
    dados: São Vicente do Seridó/PB (`Do` e `do`), Santa Teresinha e Santa
    Terezinha/BA, São Caetano e São Caitano/PE.
- 11 municípios usam o nome antigo, anterior à grafia oficial do IBGE
  (Açu → Assu, Augusto Severo → Campo Grande/RN, Fortaleza do Tabocão →
  Tabocão, entre outros).
- Zero é usado no lugar de vazio: municípios com população, IDHM, área,
  latitude ou longitude iguais a zero. Em geral são municípios criados
  depois do Censo 2010.
- `CAPITAL` marca 33 capitais em vez de 27: homônimos em outra UF aparecem
  como capital (Belém/PB, Belém/AL, Boa Vista/PB, Campo Grande/AL,
  Palmas/PR, Rio Branco/MT).
- `RURAL_URBAN` tem dois intrusos fora da tipologia do IBGE: `0` e
  `Sem classificação`.
- `POST_OFFICES` é zero em 115 municípios, inclusive em seis com mais de 100
  mil habitantes (Serra/ES, Caucaia/CE, Vitória da Conquista/BA, Santa
  Rita/PB, Iguatu/CE e Itaperuna/RJ). A base não distingue zero real de vazio.
- `TAXES` é negativo em 4 municípios. Não é erro: o IBGE publica impostos
  líquidos de subsídios, que podem ser negativos.
- `COMP_T` é constante em zero e `COMP_U` tem 99,5% de zeros: colunas sem
  informação útil.
- As colunas `COMP_*`, `GVA_*` e as contagens (`Cars`, `FIXED_PHONES`,
  `POST_OFFICES`) são valores absolutos, fortemente assimétricos
  (γ₁ entre 20 e 64) e correlacionados entre si. Refletem o porte do município
  antes de qualquer outra coisa.

---

## Chave de cada tabela

| Tabela na prata | Chave | Granularidade |
|---|---|---|
| olist/pedidos | `order_id` | um pedido |
| olist/pedidos_por_mes | `mes_compra` | um mês de compra |
| olist/itens | `order_id` + `order_item_id` | um item de um pedido |
| olist/avaliacoes | `order_id` | a avaliação final de um pedido |
| olist/clientes | `customer_id` | um cliente em um pedido |
| olist/vendedores | `seller_id` | um vendedor |
| olist/produtos | `product_id` | um produto |
| olist/geolocalizacao | `zip_code_prefix` | um prefixo de CEP |
| cidades/municipios | `chave_municipio` | um município |

---

## Decisões de tratamento

Cada decisão também está registrada em `dados/prata/proveniencia.jsonl`.
Regra seguida: erro comprovado sai e é contado; extremo legítimo fica e é
marcado; dúvida fica, é marcada e é escrita aqui.

### Olist

- **pedidos** (99.441 → 99.441)
  - Datas convertidas com formato declarado (`%Y-%m-%d %H:%M:%S`): nenhuma
    inválida.
  - `order_status` virou categoria sem ordem: `unavailable` e `canceled` não
    são etapas depois de `delivered`. A lista de status válidos é conferida:
    nenhum valor fora dela.
  - 1.382 pedidos com datas fora de ordem marcados em `datas_inconsistentes`,
    não removidos. Dúvida: a data errada pode ser só a da transportadora ou a
    da aprovação. Os prazos não usam essas duas datas.
- **pedidos_por_mes** (99.441 pedidos → 26 meses)
  - Calendário completo de setembro de 2016 a outubro de 2018. Novembro de
    2016, sem nenhum pedido, entra com zero: sem isso, a variação de
    dezembro seria calculada contra outubro sem avisar.
  - 5 meses com menos de 100 pedidos marcados em `poucos_pedidos`. Dúvida:
    são o começo, a lacuna e o fim da coleta, não queda de vendas.
  - 5 variações anuladas porque o mês ou o anterior tem menos de 100 pedidos.
    Com a base pequena, seria divisão por quase zero (de 1 pedido em dezembro
    de 2016 para 800 em janeiro de 2017 daria +79.900%). Com o próprio mês
    pequeno, a queda mediria o fim da coleta, não as vendas (de 6.512 em agosto
    de 2018 para 16 em setembro daria −99,8%).
- **itens** (112.650 → 112.650)
  - Faixa de domínio: preço maior que zero, frete maior ou igual a zero.
    Nenhuma linha removida. Os 383 fretes zero ficam: são frete grátis.
- **avaliacoes** (99.224 → 98.673)
  - Uma avaliação por pedido. Nos 547 pedidos com mais de uma, vale a
    última resposta do cliente: 551 linhas retiradas.
  - Comentário ausente mantido: é opcional na fonte.
- **clientes** e **vendedores** (99.441 e 3.095, sem perda)
  - Zero à esquerda do CEP restaurado.
  - Nome da cidade original mantido; criada `chave_municipio` para juntar.
  - Sufixo de UF retirado do nome (`sbc/sp` → `sbc`), CEP e e-mail no lugar
    do nome viram ausente, e um mapa explícito troca 47 variantes pela
    grafia oficial (`parati` → `paraty`, `sbc` → `sao bernardo do campo`).
    96 clientes e 32 vendedores corrigidos.
  - Apóstrofo perdido tratado na própria chave (`palmeira d oeste` →
    `palmeira doeste`), para casar com a grafia da base de municípios.
  - UF que contradiz o CEP, em 35 vendedores. `seller_state` fica como veio e
    a UF usada vai para `seller_state_corrigida`:
    - 34 corrigidas para a UF do CEP: a dupla cidade + UF não existe entre os
      clientes, que não têm esse defeito (`curitiba`/SP). Erro comprovado.
    - 1 mantida e marcada em `uf_duvida`: `sao paulo`/SP com CEP de MG. Cidade
      e UF combinam, então o errado pode ser o CEP. Se for, a distância dos
      itens desse vendedor também está errada.
- **produtos** (32.951 → 32.951)
  - `lenght` → `length` nos nomes de coluna.
  - Peso e medidas iguais a zero viram ausentes (4).
  - Categoria ausente mantida (610): não foi coletada na fonte.
  - `product_category_name` virou categoria (73 valores): é uma das três
    explicações da pergunta, e o uso dela é agrupar.
- **geolocalizacao** (1.000.163 → 19.011)
  - 261.831 linhas idênticas removidas.
  - 27 pontos fora do território brasileiro removidos (latitude de −34 a 6,
    longitude de −74 a −28, ilhas oceânicas incluídas).
  - Regra de agregação: um ponto por prefixo de CEP, a **mediana** das
    coordenadas, que não se deixa puxar por um ponto fora do lugar.
  - A UF do prefixo é a mais frequente entre os pontos. Serve para conferir a
    UF declarada pelos vendedores.
- Fora da prata: `order_payments` e a tradução de categorias. Não entram na
  pergunta norteadora.

### Brazil Cities (5.578 → 5.570)

- Mantidas 13 das 81 colunas, escolhidas pelas hipóteses: porte
  (`ESTIMATED_POP`, `IBGE_RES_POP`, `AREA`), localização (`LAT`, `LONG`),
  desenvolvimento (`IDHM`, `IDHM_Renda`, `GDP_CAPITA`), urbanização
  (`RURAL_URBAN`) e infraestrutura postal (`POST_OFFICES`), além de nome,
  UF e capital.
- 13 grafias trocadas pela oficial, por mapa explícito conferido na lista de
  municípios do IBGE.
- 2 lagoas separadas: não são municípios.
- 55 zeros convertidos em ausentes, nas colunas em que zero é impossível.
- 12 linhas do mesmo município combinadas em 6: quando as linhas se
  completam, fica o primeiro valor não ausente de cada coluna, a partir da
  linha mais completa. Paraty/RJ fica com `POST_OFFICES` = 1 (dúvida: a base
  não tem critério para escolher). Nessas linhas, `POST_OFFICES` zero não conta
  como valor: a primeira versão deixava o zero da metade vazia vencer a
  contagem real da outra, e Santa Terezinha/BA perdia sua agência e sua
  tipologia.
- `CAPITAL` recalculada a partir da lista das 27 capitais: 6 linhas corrigidas.
- `RURAL_URBAN` virou categoria ordenada, do mais urbano ao mais remoto, antes
  de combinar as linhas. Os intrusos viraram ausentes: 8 linhas antes de
  combinar e 5 municípios depois, todos criados depois do Censo.
- 115 municípios com `POST_OFFICES` igual a zero mantidos e marcados em
  `correio_zero_duvida`. Dúvida: pode ser real em município pequeno, mas é
  suspeito nos seis com mais de 100 mil habitantes.
- Faixa de longitude com as ilhas oceânicas: a primeira versão (−74 a −34)
  removia Fernando de Noronha, que fica a −32,4.
- Ausentes que ficaram: coordenadas de 8 municípios e IDHM/população de 2010
  de 5 municípios criados depois do Censo (não se aplica).

### Volume da camada prata

| Tabela na prata | Linhas bronze → prata | Colunas | CSV → Parquet |
|---|---:|---:|---:|
| olist/pedidos | 99.441 → 99.441 | 8 → 16 | 17,7 → 10,8 MB |
| olist/pedidos_por_mes | 99.441 → 26 | 8 | 0,01 MB |
| olist/itens | 112.650 → 112.650 | 7 → 14 | 15,4 → 6,8 MB |
| olist/avaliacoes | 99.224 → 98.673 | 7 → 8 | 14,5 → 9,3 MB |
| olist/clientes | 99.441 → 99.441 | 5 → 6 | 9,0 → 7,2 MB |
| olist/vendedores | 3.095 → 3.095 | 4 → 7 | 0,2 → 0,1 MB |
| olist/produtos | 32.951 → 32.951 | 9 → 11 | 2,4 → 1,4 MB |
| olist/geolocalizacao | 1.000.163 → 19.011 | 5 → 5 | 61,3 → 0,5 MB |
| cidades/municipios | 5.578 → 5.570 | 81 → 22 | 3,2 → 0,5 MB |

As colunas a mais são atributos derivados, marcas de extremo e de dúvida e a
UF corrigida dos vendedores. No Parquet, cada coluna volta com o tipo certo:
datas como data, `order_status`, categoria do produto, UF e urbanização como
categoria, atraso como inteiro.

### Valores extremos: IQR contra escore padronizado

Os dois métodos marcam, nenhum remove. O z-score nunca marca algo que o IQR
deixa passar; o IQR marca muito mais, porque as distribuições são
assimétricas à direita.

| Coluna | IQR marca | z > 3 marca |
|---|---:|---:|
| pedidos.prazo_entrega_dias | 4.987 | 1.580 |
| itens.price | 8.427 | 1.966 |
| itens.freight_value | 12.134 | 2.041 |
| produtos.product_weight_g | 4.551 | 961 |
| municipios.GDP_CAPITA | 258 | 80 |
| municipios.densidade_hab_km2 | 650 | 66 |

---

## Atributos derivados

### mes_compra
Mês da compra no formato `AAAA-MM`. Como o `aaaammdd` dos arquivos da bronze,
a ordem alfabética coincide com a cronológica. É mês, e não data, porque é a
unidade da série mensal.

### pedidos_por_mes e variacao_pct
Uma linha por mês, com pedidos, entregues, atrasados, `pct_atrasados` e
prazo médio. `variacao_pct` compara os pedidos de cada mês com os do mês
anterior: é a variação no tempo da aula 6, feita com o tempo do próprio
Olist. Ausente no primeiro mês, por definição, e quando o mês ou o anterior
tem menos de 100 pedidos.

### prazo_entrega_dias
Dias entre a compra e a entrega ao cliente. Mede a experiência real do
comprador. Ausente quando o pedido não foi entregue.

### prazo_prometido_dias
Dias entre a compra e a data estimada informada ao cliente. Separa o atraso
causado pela promessa curta do atraso causado pela entrega lenta.

### atraso_dias e atrasado
Dias entre a data prevista e a entrega (positivo = atrasou) e o indicador
correspondente. É a primeira variável-resposta da pergunta. Ausente quando
o pedido não foi entregue.

### distancia_km
Distância em linha reta (haversine) entre o CEP do vendedor e o CEP do
cliente, por item. É a primeira explicação candidata da pergunta. Fica na
prata porque usa só o Olist. Ausente em 555 itens (CEP sem coordenada).

### distancia_km_faixa
Quartil da distância. Agrupa pedidos comparáveis sem escolher corte
arbitrário.

### mesmo_estado
Vendedor e comprador na mesma UF. Separa entrega local de interestadual.
Usa `seller_state_corrigida`, não a UF declarada.

### tem_comentario
O cliente escreveu texto na avaliação. Serve para achar as avaliações cujo
texto pode explicar a nota: 58,9% dos pedidos atrasados têm comentário, contra
39,3% dos entregues no prazo, e a nota média de quem comenta é menor (3,67
contra 4,38).

### densidade_hab_km2 e agencias_correio_100mil_hab
Razões que tiram o efeito do tamanho do município. Ausentes quando falta
população ou área. O índice de agências é zero nos municípios marcados em
`correio_zero_duvida`: filtre-os antes de comparar.

### ESTIMATED_POP_faixa
Quartil da população estimada: o porte do município de destino, sem
escolher corte arbitrário.

### Conferência: os valores são plausíveis?

| Atributo | Mínimo | Mediana | Máximo | Observação |
|---|---:|---:|---:|---|
| prazo_entrega_dias | 0,5 | 10,2 | 209,6 | 96.476 pedidos entregues |
| prazo_prometido_dias | 1,6 | 23,2 | 155,1 | a promessa é o dobro do prazo real |
| atraso_dias | −147 | −12 | 188 | 6.535 atrasados (6,8%) |
| distancia_km | 0 | 431,7 | 3.579,3 | abaixo da maior distância dentro do Brasil |
| densidade_hab_km2 | 0,1 | 25,0 | 14.006,8 | máximo em Taboão da Serra/SP |

Quartis da distância: até 183 km, até 432 km, até 792 km e acima disso.
36,1% dos itens têm vendedor e comprador na mesma UF.
Quartis de porte: até 5.454, até 11.590, até 25.291 habitantes e acima disso.

Série mensal (meses com pelo menos 100 pedidos): o pico é novembro de 2017,
mês da Black Friday, com 7.544 pedidos, 62,9% a mais que outubro. O
percentual de atrasados vai de 0,7% (outubro de 2016) a 19,0% (março de
2018).

---

## Enriquecimento: a junção das tabelas

A pergunta cruza informações que estão em tabelas diferentes: atraso e nota
(pedidos e avaliações), distância e categoria (itens e produtos) e o município
de destino (clientes e Brazil Cities). `src/enriquecer.py` junta tudo em
`dados/prata/enriquecido/itens_enriquecidos.parquet`. Continua sendo prata:
é mais uma tabela tratada, com informação de duas fontes.

**O grão.** A tabela da esquerda é sempre `itens`: um item de um pedido. É a
mais fina, e a distância e a categoria só existem nesse grão. Todas as junções
são `left` e declaram `validate="many_to_one"`. O resultado tem as mesmas
112.650 linhas de `itens`. Consequência: atraso e nota do pedido se repetem em
cada item. Para contar pedidos, conte `order_id` distintos (são 98.666).

Para cada junção, `juncao.py` compara as chaves antes, junta e confere a conta
depois. Se o número de linhas mudar, o pipeline para.

| Junção | Chave | Itens sem par |
|---|---|---:|
| itens + pedidos | `order_id` | 0 |
| itens + avaliações | `order_id` | 942 |
| itens + clientes | `customer_id` | 0 |
| itens + produtos | `product_id` | 0 |
| itens + municípios | `chave_municipio` = `municipio_ibge` | 552 |

### Quem não casou

- **Pedidos sem item (775).** Não entram na tabela, porque a esquerda é
  `itens`. São pedidos que nunca tiveram item registrado: 603 `unavailable`,
  164 `canceled` e 8 em outros status. Não afetam a pergunta: nenhum deles foi
  entregue.
- **Itens sem avaliação (942, de 749 pedidos).** Universos diferentes: o
  cliente não avaliou. Ficam com `review_score` ausente.
- **Itens sem município no cadastro (552).** São 489 clientes em 261 chaves
  distintas, como `bonfim paulista|SP`, `goitacazes|RJ` e `arraial dajuda|BA`.
  Não é erro de grafia: são distritos (Bonfim Paulista fica em Ribeirão Preto,
  Arraial d'Ajuda em Porto Seguro). O Olist registra o distrito, e o Brazil
  Cities só tem municípios. Não se resolve, documenta-se: inventar o município
  seria criar dado. Esses itens continuam na tabela, com `municipio_ibge`
  ausente, porque a distância e a categoria deles servem à pergunta.

### Atributo que só existe depois da junção

`pedidos_mil_hab`: pedidos do período inteiro (set/2016 a out/2018) por mil
habitantes do município de destino. A contagem vem do Olist e a população do
Brazil Cities: nenhuma das fontes tem o atributo sozinha. Mede quanto o
e-commerce já chega ao município, uma característica do destino que pode
explicar a logística.

Existe para 4.024 municípios, com mediana de 0,27 pedido por mil habitantes.
O máximo (2,04, em Ibiam/SC) vem de um município de 1.959 habitantes:
em municípios pequenos poucos pedidos movem muito o índice, e ele deve ser
lido junto com o porte. Na Ouro, o atributo sobe para `dim_municipio`.

---

## Pipeline

`src/pipeline.py` roda as cinco etapas em ordem:

| Etapa | O que faz | Quem faz |
|---|---|---|
| `ingestao` | copia os CSVs do Kaggle para a bronze | `ingerir.py` |
| `transformacao` | trata cada fonte e grava a prata | `transformar_olist.py`, `transformar_cidades.py` |
| `enriquecimento` | junta as tabelas da prata | `enriquecer.py` |
| `carga` | copia a prata para o esquema `prata` do DuckDB | `carga.py` |
| `modelagem` | `dbt run`, conferências, proveniência da Ouro e `dbt test` | dbt e `carga.py` |

Cada etapa registra no log o início, o fim e a duração. Quando uma etapa
falha, o log grava o erro com o rastro completo e o pipeline para: seguir com
dado pela metade seria pior. O `dbt` é chamado com `check=True`, então um
teste que falha também para o pipeline.

A etapa `modelagem` chama o `dbt` do mesmo ambiente virtual que roda o
pipeline, com `--profiles-dir .`. Assim funciona mesmo com o terminal sem o
ambiente ativado, e usa o `ecox14/profiles.yml` do projeto, não um perfil
pessoal.

Isto não é orquestração: não há agendamento, nova tentativa automática nem
aviso por e-mail. Para um projeto que roda sob demanda, não faz falta.

Tempo medido em 22/11/2026, da transformação ao fim: cerca de 30 segundos
(transformação 9 s, enriquecimento 2 s, carga 2 s, modelagem 17 s).

---

## Camada Ouro: o modelo

Mora em `dados/ouro/projeto.duckdb`. Dentro do banco, a camada deixa de ser
pasta e vira esquema: `prata` tem uma cópia de cada Parquet da prata, feita
por `carga.py`, e `ouro` tem o modelo, construído pelo dbt a partir dela.
**Toda transformação da Ouro está em `ecox14/models/`, em SQL versionado e
testado.**

**Frase do grão: uma linha de `fato_item` é um item de um pedido.** A chave é
o par `pedido_id` + `item_id`. Atraso e nota são do pedido e se repetem em
cada item; somar ou tirar média deles por linha pesa mais o pedido com mais
itens. Medidas por pedido usam `count(distinct pedido_id)`.

| Modelo | Tipo | Grão | Linhas (22/11/2026) |
|---|---|---|---:|
| `dim_municipio` | dimensão, tabela | um município | 5.570 |
| `dim_produto` | dimensão, tabela | um produto | 32.951 |
| `fato_item` | fato, tabela | um item de um pedido | 112.650 |
| `vw_item_completo` | view de consulta | um item de um pedido | 112.650 |

```text
dim_produto (1) ──< (N) fato_item (N) >── (1) dim_municipio
   produto_id            pedido_id, item_id       municipio_id
```

- **`fato_item`** guarda as medidas: preço, frete, distância, prazos, atraso,
  nota. Vem de `prata.itens_enriquecidos`. Diferente do projeto de
  referência, ela não filtra quem não casou: os 552 itens de distrito ficam
  com `municipio_id` ausente, porque a distância e a categoria deles servem à
  pergunta. O teste `relationships` ignora valores ausentes.
- **`dim_municipio`** descreve o destino: porte, IDHM, PIB per capita,
  densidade, tipologia rural-urbana, agências dos Correios e
  `pedidos_mil_hab`. Vem de `prata.municipios`.
- **`dim_produto`** descreve o produto: categoria, peso e medidas.
- **`vw_item_completo`** junta a fato às duas dimensões com `LEFT JOIN`, para
  que o item sem município não suma da consulta. É a tabela que o painel lê.

Os nomes técnicos das fontes (`CITY`, `review_score`, `order_item_id`) viram
nomes de negócio na Ouro (`nome`, `nota`, `item_id`). Ficou de fora uma
dimensão de tempo: o projeto só precisa do mês, que já está na fato como
`mes_compra`.

### Proveniência da Ouro

A cada construção, a etapa `modelagem` grava uma linha em
`dados/ouro/proveniencia.jsonl`, logo depois do `dbt run`, com:

- qual registro de `dados/prata/proveniencia.jsonl` produziu cada Parquet lido;
- a execução do dbt (versão, `invocation_id`, status de cada modelo);
- o commit do código e se havia alteração não commitada em `src/` ou `ecox14/`;
- as linhas de cada modelo e o resultado das conferências.

Assim a cadeia fecha: a Ouro aponta para a prata, que aponta para a bronze,
que aponta para a fonte no Kaggle.

### Documentação navegável

O dbt gera um site com a descrição de cada modelo e coluna, a mesma escrita
em `schema.yml` ao lado dos testes, e o grafo da linhagem. De dentro de
`ecox14/`, depois do pipeline:

```
dbt docs generate --profiles-dir .
dbt docs serve --profiles-dir .
```

O segundo comando abre o site no navegador. Os arquivos gerados ficam em
`ecox14/target/`, que não é versionado.

---

## Testes

Os testes estão no dbt. Um teste é uma consulta que procura o defeito: passa
quando devolve zero linhas. O pipeline os roda no fim da etapa `modelagem`;
para rodar só os testes, de dentro de `ecox14/`: `dbt test --profiles-dir .`.

| Teste | Onde | O que garante |
|---|---|---|
| `unique` e `not_null` em `dim_municipio.municipio_id` | `schema.yml` | um município por chave |
| `unique` e `not_null` em `dim_produto.produto_id` | `schema.yml` | um produto por chave |
| `not_null` em `pedido_id`, `item_id`, `produto_id`, `mes_compra` da fato | `schema.yml` | toda medida tem pedido, item, produto e mês |
| `relationships` de `fato_item.produto_id` e `fato_item.municipio_id` | `schema.yml` | nenhuma chave da fato aponta para o vazio |
| `accepted_values` em `nota`, `status_pedido`, `faixa_distancia`, `porte` | `schema.yml` | só valores da escala ou da lista |
| `not_null` em `dim_municipio.uf` | `schema.yml` | todo município tem UF |
| `unique` e `not_null` nas chaves de `prata.municipios` e `prata.produtos` | `sources.yml` | a entrada da Ouro já chega com chave limpa |
| `grao_fato_item` | `tests/` | o par pedido e item não se repete (chave composta: não há teste pronto) |
| `atrasado_coerente` | `tests/` | `atrasado` é verdadeiro exatamente quando `atraso_dias` é positivo |

Na execução de 22/11/2026, os 21 testes passaram. Um teste de controle,
escrito para falhar, fez o dbt sair com erro, como esperado; ele foi
apagado depois.

Além dos testes, `carga.conferir_ouro()` repete três conferências em Python
(pares repetidos, itens sem produto e município órfão) e grava o resultado na
proveniência. Se alguma der diferente de zero, o pipeline para.

Não há testes automatizados para o código Python da bronze e da prata. As
conferências delas são as contagens registradas no log e na proveniência.

---

## O painel

```
streamlit run dashboard/painel.py
```

Rode a partir da raiz, com o ambiente ativado e o pipeline já executado. Sem
o banco, o painel mostra um aviso e para. Sem ativar o ambiente, no Windows,
chame o executável dele direto: `.venv\Scripts\streamlit.exe run dashboard/painel.py`.

- **Filtros**, na barra lateral: UF do cliente e intervalo de meses. O
  padrão começa em janeiro de 2017 e termina em agosto de 2018, onde a série
  já é contínua.
- **Quatro cartões**: pedidos entregues, percentual de atrasados, nota média e
  nota dos pedidos atrasados, com a diferença para os entregues no prazo.
- **As três explicações da pergunta**: percentual de atraso por faixa de
  distância, por porte do município e por categoria do produto.
- **A série mensal** do percentual de atrasados.

Todo SQL está em `dashboard/consultas.py`, uma função por pergunta, com os
filtros passados como parâmetro, nunca concatenados ao texto. As contas são
feitas pelo banco. O painel abre o banco com `read_only=True`, para não
travar o arquivo quando o pipeline roda. As consultas ficam em cache durante
a sessão: depois de rodar o pipeline de novo, reinicie o painel.

O rodapé diz de onde vem o dado e quando a Ouro foi construída, lido da
proveniência.

---

## Primeiros resultados

Com o painel no padrão (jan/2017 a ago/2018, todas as UFs), sobre 96.204
pedidos entregues:

| Explicação | O que aparece |
|---|---|
| Atraso e nota | 6,8% dos pedidos atrasaram. A nota média cai de 4,29 (no prazo) para 2,27 (atrasado). |
| Distância | O atraso sobe de 4,5% (até 183 km) para 9,0% (acima de 792 km). Com vendedor e comprador na mesma UF, 4,5%; em UFs diferentes, 8,0%. |
| Município | O atraso cresce com o porte: 3,9% nos municípios muito pequenos, 6,9% nos muito grandes. Nos distritos sem cadastro, 18,5%. |
| Categoria | Variação menor: entre as categorias com pelo menos 300 pedidos, de 4,3% (`malas_acessorios`) a 11,8% (`audio`). |

São associações, não causas. O porte e a distância andam juntos com a UF:
filtrando só SP, o efeito da distância quase desaparece, porque quase todos
os vendedores estão no próprio estado. Separar uma explicação da outra é o
próximo passo da análise.

---

## Governança

**De onde vem cada número.** Do Olist e do Brazil Cities, pelo caminho que os
arquivos `proveniencia.jsonl` registram, camada por camada.

**Dado pessoal.** O Olist publica os pedidos anonimizados: clientes e
vendedores aparecem como códigos, sem nome, documento ou endereço completo. O
projeto usa só o prefixo de cinco dígitos do CEP, que indica uma região, e
não uma casa. O Brazil Cities é agregado por município. Mesmo assim, por
cuidado com a LGPD: o projeto não tenta reidentificar ninguém, não cruza os
códigos com outras bases e não publica os dados, só o código que os
reconstrói a partir do Kaggle.

**Se um número estiver errado.** A proveniência da Ouro guarda o commit do
código e a versão da prata usados em cada construção. Dá para reconstruir
como qualquer número do painel foi calculado.
