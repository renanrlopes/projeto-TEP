"""
Enriquecimento: junta as tabelas tratadas numa tabela so, por item.

O QUE ESTE SCRIPT RESOLVE
=========================
A pergunta norteadora cruza tres coisas que estao em tabelas
diferentes: o atraso e a nota (pedidos e avaliacoes), a distancia e a
categoria (itens e produtos) e o municipio de destino (clientes e a
segunda fonte, Brazil Cities). Nenhuma tabela sozinha responde.

Enriquecer e trazer para perto o que estava separado. Nao se cria dado.

O GRAO
======
A esquerda e sempre itens: um item de um pedido. E a tabela mais fina,
e a distancia e a categoria so existem nesse grao. Todas as juncoes
sao muitos-para-um, entao o resultado mantem as 112 mil linhas de
itens. Consequencia: atraso e nota do pedido se repetem em cada item
dele. Para contar pedidos, conte order_id distintos, nao linhas.

Continua sendo camada prata: e mais uma tabela tratada, so que com
informacao de duas fontes.
"""

import logging

import pandas as pd

import juncao
import limpeza
from config import PRATA_CIDADES, PRATA_OLIST

log = logging.getLogger(__name__)

# tabela da prata -> colunas que interessam a pergunta
COLUNAS = {
    "itens": ["order_id", "order_item_id", "product_id", "seller_id", "price",
              "freight_value", "distancia_km", "distancia_km_faixa", "mesmo_estado"],
    "pedidos": ["order_id", "customer_id", "order_status", "mes_compra",
                "prazo_entrega_dias", "prazo_prometido_dias", "atraso_dias",
                "atrasado", "datas_inconsistentes"],
    "avaliacoes": ["order_id", "review_score", "tem_comentario"],
    "clientes": ["customer_id", "customer_state", "chave_municipio"],
    "produtos": ["product_id", "product_category_name", "product_weight_g"],
    "municipios": ["chave_municipio", "CITY", "ESTIMATED_POP", "ESTIMATED_POP_faixa",
                   "IDHM", "GDP_CAPITA", "densidade_hab_km2", "RURAL_URBAN",
                   "agencias_correio_100mil_hab"],
}

ARQUIVOS = {
    "itens": PRATA_OLIST / "itens.parquet",
    "pedidos": PRATA_OLIST / "pedidos.parquet",
    "avaliacoes": PRATA_OLIST / "avaliacoes.parquet",
    "clientes": PRATA_OLIST / "clientes.parquet",
    "produtos": PRATA_OLIST / "produtos.parquet",
    "municipios": PRATA_CIDADES / "municipios.parquet",
}

# (tabela da direita, chave na esquerda, chave na direita)
# A ordem importa: customer_id so existe depois de juntar pedidos, e
# chave_municipio so depois de juntar clientes.
JUNCOES = [
    ("pedidos", "order_id", "order_id"),
    ("avaliacoes", "order_id", "order_id"),
    ("clientes", "customer_id", "customer_id"),
    ("produtos", "product_id", "product_id"),
    ("municipios", "chave_municipio", "municipio_ibge"),
]


def carregar():
    tabelas = {}
    for nome, arquivo in ARQUIVOS.items():
        tabelas[nome] = pd.read_parquet(arquivo, columns=COLUNAS[nome])
        log.info("lido: %s %s", arquivo.name, tabelas[nome].shape)
    # Nome proprio para a chave do cadastro: depois da juncao, esta coluna
    # so fica preenchida em quem casou. E o filtro de integridade da Ouro.
    tabelas["municipios"] = tabelas["municipios"].rename(
        columns={"chave_municipio": "municipio_ibge"})
    return tabelas


def pedidos_por_mil_habitantes(df):
    """Atributo que so existe depois da juncao entre as duas fontes.

    Pedidos do periodo inteiro (set/2016 a out/2018) para cada mil
    habitantes do municipio de destino. Mede quanto o e-commerce ja
    chega naquele municipio, uma caracteristica do destino que nenhuma
    das fontes tem sozinha: a contagem vem do Olist, a populacao do
    Brazil Cities.

    Conta order_id distintos, e nao linhas: a tabela esta no grao de
    item, e contar linhas contaria duas vezes o pedido de dois itens.
    Pelo mesmo motivo, ESTIMATED_POP nao pode ser somada aqui: ela se
    repete em cada item de cada pedido do municipio."""
    pedidos = df.groupby("municipio_ibge")["order_id"].transform("nunique")
    df["pedidos_mil_hab"] = (pedidos / df["ESTIMATED_POP"] * 1000).round(2)
    return df


def main():
    tabelas = carregar()
    resultado = tabelas["itens"]
    antes = len(resultado)
    contagens, sem_cadastro = {}, None

    for direita, col_esq, col_dir in JUNCOES:
        log.info("=== itens + %s (%s = %s) ===", direita, col_esq, col_dir)
        juncao.conferir_chaves(resultado, tabelas[direita], col_esq, col_dir)
        esquerda = resultado
        resultado = juncao.juntar(esquerda, tabelas[direita], col_esq, col_dir)
        resultado, sem_par = juncao.validar(esquerda, resultado, f"itens + {direita}")
        contagens[direita] = {"chave": f"{col_esq} = {col_dir}",
                              "linhas_sem_par": len(sem_par)}
        if direita == "municipios":
            sem_cadastro = sem_par

    # Quem nao casou com o cadastro de municipios e o achado da juncao.
    clientes_sem = sem_cadastro.drop_duplicates("customer_id")
    log.info("clientes sem municipio no cadastro: %s, em %s chaves distintas",
             len(clientes_sem), clientes_sem["chave_municipio"].nunique())
    log.info("  as mais frequentes: %s",
             clientes_sem["chave_municipio"].value_counts().head(8).to_dict())

    log.info("=== atributo que so existe depois da juncao ===")
    resultado = pedidos_por_mil_habitantes(resultado)
    log.info("  pedidos_mil_hab: mediana %s, maximo %s",
             resultado["pedidos_mil_hab"].median(), resultado["pedidos_mil_hab"].max())

    destino = limpeza.salvar(resultado, "enriquecido", "itens_enriquecidos")
    limpeza.registrar(list(ARQUIVOS.values()), destino, antes, len(resultado), [
        "esquerda: itens, um item de um pedido; todas as juncoes left e many_to_one",
        "linhas conferidas antes e depois de cada juncao: o grao nao mudou",
        "municipio sem par no cadastro fica com municipio_ibge ausente, sem ser removido",
        "derivado apos a juncao: pedidos_mil_hab, pedidos do periodo por mil habitantes do municipio de destino",
    ], juncoes=contagens)


if __name__ == "__main__":
    import config

    config.configurar_log()
    main()
