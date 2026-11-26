"""
Camada prata da fonte primaria: Olist (Kaggle).

Uma funcao por tabela, um Parquet por tabela em dados/prata/olist/.
Ficam de fora order_payments e a traducao de categorias: nao entram
na pergunta norteadora.

O tempo do projeto vem daqui: cinco datas por pedido, de set/2016 a
out/2018. Alem das tabelas, grava pedidos_por_mes, a serie mensal.

Como executar, a partir da raiz do projeto:
    python src/pipeline.py transformacao     (ou o pipeline inteiro)
"""

import logging

import pandas as pd

import limpeza
from config import BRONZE_OLIST as BRONZE

log = logging.getLogger(__name__)
FORMATO_DATA = "%Y-%m-%d %H:%M:%S"

# Territorio brasileiro, ilhas oceanicas incluidas.
LAT = (-34, 6)
LNG = (-74, -28)

# Variante encontrada no Olist -> grafia oficial do IBGE, sempre 'cidade|UF'.
MAPA_CIDADES = {
    # clientes
    "parati|RJ": "paraty|RJ",
    "embu|SP": "embu das artes|SP",
    "piumhii|MG": "piumhi|MG",
    "espigao do oeste|RO": "espigao doeste|RO",
    "santa isabel do para|PA": "santa izabel do para|PA",
    "bom jesus|GO": "bom jesus de goias|GO",
    "sao jorge do oeste|PR": "sao jorge doeste|PR",
    "sao luis do paraitinga|SP": "sao luiz do paraitinga|SP",
    "brasopolis|MG": "brazopolis|MG",
    "bataipora|MS": "bataypora|MS",
    "florinia|SP": "florinea|SP",
    "itapage|CE": "itapaje|CE",
    "couto de magalhaes|TO": "couto magalhaes|TO",
    "santa rita do ibitipoca|MG": "santa rita de ibitipoca|MG",
    "amparo da serra|MG": "amparo do serra|MG",
    "planaltina de goias|GO": "planaltina|GO",
    # clientes: nomes antigos, os mesmos que a base de municipios troca pelo oficial
    "acu|RN": "assu|RN",
    "sao thome das letras|MG": "sao tome das letras|MG",
    "santa teresinha|BA": "santa terezinha|BA",
    "santo antonio do leverger|MT": "santo antonio de leverger|MT",
    # vendedores: siglas e erros de digitacao
    "sp|SP": "sao paulo|SP",
    "sao pauo|SP": "sao paulo|SP",
    "sao paluo|SP": "sao paulo|SP",
    "sao paulop|SP": "sao paulo|SP",
    "sbc|SP": "sao bernardo do campo|SP",
    "sao bernardo do capo|SP": "sao bernardo do campo|SP",
    "ao bernardo do campo|SP": "sao bernardo do campo|SP",
    "sando andre|SP": "santo andre|SP",
    "garulhos|SP": "guarulhos|SP",
    "mogi das cruses|SP": "mogi das cruzes|SP",
    "s jose do rio preto|SP": "sao jose do rio preto|SP",
    "sao jose do rio pret|SP": "sao jose do rio preto|SP",
    "scao jose do rio pardo|SP": "sao jose do rio pardo|SP",
    "ribeirao pretp|SP": "ribeirao preto|SP",
    "robeirao preto|SP": "ribeirao preto|SP",
    "riberao preto|SP": "ribeirao preto|SP",
    "tabao da serra|SP": "taboao da serra|SP",
    "portoferreira|SP": "porto ferreira|SP",
    "floranopolis|SC": "florianopolis|SC",
    "balenario camboriu|SC": "balneario camboriu|SC",
    "sao miguel doeste|SC": "sao miguel do oeste|SC",
    "picarras|SC": "balneario picarras|SC",
    "cascavael|PR": "cascavel|PR",
    "sao jose dos pinhas|PR": "sao jose dos pinhais|PR",
    "paincandu|PR": "paicandu|PR",
    "belo horizont|MG": "belo horizonte|MG",
    "juzeiro do norte|CE": "juazeiro do norte|CE",
}

# Sem ordem: 'unavailable' e 'canceled' nao sao etapas depois de 'delivered'.
STATUS_VALIDOS = ["created", "approved", "invoiced", "processing",
                  "shipped", "delivered", "unavailable", "canceled"]

# A sequencia real do pedido. A data prevista fica de fora: nao e uma etapa.
ETAPAS_DO_PEDIDO = ["order_purchase_timestamp", "order_approved_at",
                    "order_delivered_carrier_date", "order_delivered_customer_date"]

# Abaixo disso, o mes nao serve de base para variacao: divisao por quase zero.
MINIMO_PEDIDOS_MES = 100


def ler(tabela, **opcoes):
    return limpeza.carregar(BRONZE, f"{tabela}_2*.csv", **opcoes)


def dias(fim, inicio):
    return (fim - inicio).dt.total_seconds() / 86400


# ---------------------------------------------------------------
# Texto de cidade
# ---------------------------------------------------------------

def tirar_sufixo_uf(cidade, uf):
    """'sbc/sp', 'lages   sc', 'cariacica / es' -> so a cidade."""
    cidade = cidade.str.replace(r"\s*[/\\,(].*$", "", regex=True)
    ultima = cidade.str.split(" ").str[-1]
    tem_uf_no_fim = (ultima == uf.str.lower()) & cidade.str.contains(" ")
    return cidade.where(~tem_uf_no_fim, cidade.str.rsplit(" ", n=1).str[0])


def padronizar_cidade(df, coluna_cidade, coluna_uf):
    """Mantem o rotulo original e cria a chave para juntar com as outras fontes."""
    cidade = limpeza.chave_texto(df[coluna_cidade])
    cidade = tirar_sufixo_uf(cidade, df[coluna_uf])
    # So digitos e um CEP; com @ e um e-mail. 'quilometro 14 do mutum' e distrito de verdade.
    invalida = cidade.str.contains(r"^\d+$|@", regex=True)
    log.info(f"  {coluna_cidade}: {invalida.sum()} nomes que nao sao cidade (CEP, e-mail)")
    cidade = cidade.mask(invalida)
    chave = limpeza.chave_municipio(cidade, df[coluna_uf])
    df["chave_municipio"] = limpeza.aplicar_mapa(chave, MAPA_CIDADES)
    return df


def cep(serie):
    """O CSV perdeu o zero a esquerda: 1037 era 01037."""
    return serie.astype(str).str.zfill(5)


# ---------------------------------------------------------------
# Uma funcao por tabela
# ---------------------------------------------------------------

def tratar_pedidos(df):
    df = limpeza.conferir_chave(df, "order_id")
    datas = [c for c in df.columns if c.startswith("order_") and c not in ("order_id", "order_status")]
    df = limpeza.converter_datas(df, datas, FORMATO_DATA)
    df = limpeza.tipar_categoria(df, "order_status", STATUS_VALIDOS)

    # Duvida: datas fora de ordem. Mantem e marca.
    df = limpeza.marcar_fora_de_ordem(df, ETAPAS_DO_PEDIDO, "datas_inconsistentes")
    compra = df["order_purchase_timestamp"]
    entrega = df["order_delivered_customer_date"]
    sem_data = (df["order_status"] == "delivered") & entrega.isna()
    log.info("  'delivered' sem data de entrega: %s", sem_data.sum())

    # Atributos derivados: respondem diretamente a pergunta.
    # AAAA-MM: como o aaaammdd da bronze, a ordem alfabetica e a cronologica.
    df["mes_compra"] = compra.dt.strftime("%Y-%m")
    df["prazo_entrega_dias"] = dias(entrega, compra).round(1)
    df["prazo_prometido_dias"] = dias(df["order_estimated_delivery_date"], compra).round(1)
    df["atraso_dias"] = (entrega.dt.normalize() - df["order_estimated_delivery_date"]).dt.days.astype("Int64")
    df["atrasado"] = (df["atraso_dias"] > 0).astype("boolean")
    log.info("  atrasados: %s de %s entregues", int(df["atrasado"].sum()), df["atraso_dias"].notna().sum())

    log.info("  extremos:")
    df = limpeza.comparar_extremos(df, "prazo_entrega_dias")
    return df


def tratar_itens(df):
    df = limpeza.conferir_chave(df, ["order_id", "order_item_id"])
    df = limpeza.converter_datas(df, ["shipping_limit_date"], FORMATO_DATA)
    df = limpeza.remover_erros(df, "price", 0.01, float("inf"))
    df = limpeza.remover_erros(df, "freight_value", 0, float("inf"))
    log.info('  frete zero (gratis, mantido): %s', (df["freight_value"] == 0).sum())
    log.info("  extremos:")
    df = limpeza.comparar_extremos(df, "price")
    df = limpeza.comparar_extremos(df, "freight_value")
    return df


def tratar_avaliacoes(df):
    """Granularidade: uma avaliacao por pedido. Quando ha mais de uma,
    vale a ultima resposta do cliente."""
    df = limpeza.converter_datas(df, ["review_creation_date", "review_answer_timestamp"], FORMATO_DATA)
    df = limpeza.remover_erros(df, "review_score", 1, 5)
    mais_de_uma = df["order_id"].duplicated(keep=False)
    divergentes = df[mais_de_uma].groupby("order_id")["review_score"].nunique().gt(1).sum()
    log.info("  pedidos com mais de uma avaliacao: %s (%s com notas diferentes)",
             df.loc[mais_de_uma, "order_id"].nunique(), divergentes)
    df = df.sort_values("review_answer_timestamp", ascending=False)
    df = limpeza.conferir_chave(df, "order_id")
    df["tem_comentario"] = df["review_comment_message"].notna()
    return df


def tratar_clientes(df):
    df = limpeza.conferir_chave(df, "customer_id")
    df["customer_zip_code_prefix"] = cep(df["customer_zip_code_prefix"])
    df = padronizar_cidade(df, "customer_city", "customer_state")
    df = limpeza.tipar_categoria(df, "customer_state")
    return df


def tratar_vendedores(df):
    df = limpeza.conferir_chave(df, "seller_id")
    df["seller_zip_code_prefix"] = cep(df["seller_zip_code_prefix"])
    df = padronizar_cidade(df, "seller_city", "seller_state")
    df = limpeza.tipar_categoria(df, "seller_state")
    return df


def tratar_produtos(df):
    df = limpeza.conferir_chave(df, "product_id")
    # A fonte escreve 'lenght'. O nome errado nao passa da bronze.
    df.columns = df.columns.str.replace("lenght", "length")
    medidas = ["product_weight_g", "product_length_cm", "product_height_cm", "product_width_cm"]
    df = limpeza.zeros_para_ausentes(df, medidas)
    log.info('  sem categoria (mantidos): %s', df["product_category_name"].isna().sum())
    # Uma das tres explicacoes da pergunta: o uso dela e agrupar.
    df = limpeza.tipar_categoria(df, "product_category_name")
    log.info("  extremos:")
    df = limpeza.comparar_extremos(df, "product_weight_g")
    return df


def tratar_geolocalizacao(df):
    """Regra de agregacao: um ponto por prefixo de CEP, a mediana das
    coordenadas, que nao se deixa puxar por um ponto fora do lugar."""
    df = limpeza.remover_linhas_identicas(df)
    df = limpeza.remover_erros(df, "geolocation_lat", *LAT)
    df = limpeza.remover_erros(df, "geolocation_lng", *LNG)
    df["geolocation_zip_code_prefix"] = cep(df["geolocation_zip_code_prefix"])
    geo = (df.groupby("geolocation_zip_code_prefix")
             .agg(lat=("geolocation_lat", "median"),
                  lng=("geolocation_lng", "median"),
                  pontos=("geolocation_lat", "size"),
                  uf=("geolocation_state", lambda s: s.mode().iat[0]))
             .reset_index()
             .rename(columns={"geolocation_zip_code_prefix": "zip_code_prefix"}))
    log.info('  prefixos de CEP: %s', len(geo))
    return geo


# ---------------------------------------------------------------
# Conferencia que combina tabelas da mesma fonte
# ---------------------------------------------------------------

def corrigir_uf_vendedores(vendedores, clientes, geo):
    """A UF declarada contradiz o CEP em alguns vendedores (caxias do sul/SP,
    com CEP do RS). Os clientes nao tem esse defeito e servem de referencia:
    - a dupla cidade|UF nao existe entre os clientes: erro comprovado, vale a UF do CEP;
    - a dupla existe (sao paulo/SP com CEP de MG): o errado pode ser o CEP.
      Duvida: mantem a UF e marca.
    seller_state fica como veio; a chave e mesmo_estado usam a corrigida."""
    declarada = vendedores["seller_state"].astype(str)
    uf_do_cep = vendedores["seller_zip_code_prefix"].map(geo.set_index("zip_code_prefix")["uf"])
    diverge = uf_do_cep.notna() & (uf_do_cep != declarada)
    dupla_existe = vendedores["chave_municipio"].isin(clientes["chave_municipio"])
    corrigir = diverge & ~dupla_existe

    vendedores["uf_duvida"] = diverge & dupla_existe
    vendedores["seller_state_corrigida"] = declarada.where(~corrigir, uf_do_cep)
    log.info("  UF contradiz o CEP: %s | corrigidas: %s | duvida (marcadas): %s",
             diverge.sum(), corrigir.sum(), vendedores["uf_duvida"].sum())

    log.info("  chave recalculada com a UF corrigida:")
    vendedores = padronizar_cidade(vendedores, "seller_city", "seller_state_corrigida")
    return limpeza.tipar_categoria(vendedores, "seller_state_corrigida")


# ---------------------------------------------------------------
# Atributo derivado que combina tabelas da mesma fonte
# ---------------------------------------------------------------

def derivar_distancia(itens, pedidos, clientes, vendedores, geo):
    """Distancia vendedor -> comprador de cada item, em km, em linha reta.
    Fica na prata porque usa so o Olist; e a primeira variavel da pergunta."""
    pos = geo.set_index("zip_code_prefix")[["lat", "lng"]]
    cliente_do_pedido = pedidos.set_index("order_id")["customer_id"]
    cep_cliente = clientes.set_index("customer_id")["customer_zip_code_prefix"]
    cep_vendedor = vendedores.set_index("seller_id")["seller_zip_code_prefix"]
    uf_cliente = clientes.set_index("customer_id")["customer_state"].astype(str)
    uf_vendedor = vendedores.set_index("seller_id")["seller_state_corrigida"].astype(str)

    cliente = itens["order_id"].map(cliente_do_pedido)
    origem = pos.reindex(itens["seller_id"].map(cep_vendedor)).to_numpy()
    destino = pos.reindex(cliente.map(cep_cliente)).to_numpy()

    itens["distancia_km"] = limpeza.distancia_km(
        origem[:, 0], origem[:, 1], destino[:, 0], destino[:, 1]).round(1)
    itens["mesmo_estado"] = (itens["seller_id"].map(uf_vendedor)
                             == cliente.map(uf_cliente))
    log.info("  itens sem distancia (CEP fora da geolocalizacao): %s",
             itens["distancia_km"].isna().sum())
    itens = limpeza.faixa_por_quartil(
        itens, "distancia_km", ["muito perto", "perto", "longe", "muito longe"])
    log.debug("\n%s", itens["distancia_km"].describe().round(1).to_string())
    return itens


# ---------------------------------------------------------------
# Atributo derivado de tempo: a serie mensal
# ---------------------------------------------------------------

def resumir_por_mes(pedidos):
    """Uma linha por mes de compra, com o calendario completo.
    Variacao no tempo: cada mes comparado com o mes anterior."""
    mes = pedidos.groupby("mes_compra").agg(
        pedidos=("order_id", "size"),
        entregues=("atraso_dias", "count"),
        atrasados=("atrasado", "sum"),
        prazo_medio_dias=("prazo_entrega_dias", "mean"),
    ).reset_index()
    mes = limpeza.completar_meses(mes, "mes_compra", ["pedidos", "entregues", "atrasados"])
    mes["prazo_medio_dias"] = mes["prazo_medio_dias"].round(1)
    # Mes sem nenhum pedido entregue: a porcentagem nao existe, fica ausente.
    entregues = mes["entregues"].where(mes["entregues"] > 0)
    mes["pct_atrasados"] = (mes["atrasados"] / entregues * 100).round(1)

    # Duvida: mes com poucos pedidos. Mantem e marca.
    mes["poucos_pedidos"] = mes["pedidos"] < MINIMO_PEDIDOS_MES
    log.info("  meses com poucos pedidos (marcados): %s",
             mes.loc[mes["poucos_pedidos"], "mes_compra"].tolist())

    mes = limpeza.variacao_no_tempo(mes, "mes_compra", "pedidos")
    # Mes ou mes anterior com poucos pedidos: a variacao mede a cobertura da coleta, nao as vendas.
    sem_base = mes["poucos_pedidos"] | mes["poucos_pedidos"].shift(1, fill_value=True)
    log.info("  variacoes anuladas por poucos pedidos: %s",
             (mes["variacao_pct"].notna() & sem_base).sum())
    mes["variacao_pct"] = mes["variacao_pct"].mask(sem_base).round(1)

    log.debug("\n%s", mes.to_string(index=False))
    return mes


# ---------------------------------------------------------------

# tabela na bronze -> (nome na prata, funcao, decisoes registradas)
TABELAS = {
    "orders": ("pedidos", tratar_pedidos, [
        "datas convertidas com formato declarado",
        "order_status como categoria sem ordem, com lista de status validos",
        "datas fora de ordem, aprovacao incluida, marcadas em datas_inconsistentes, nao removidas",
        "derivados: mes_compra, prazo_entrega_dias, prazo_prometido_dias, atraso_dias, atrasado",
    ]),
    "order_items": ("itens", tratar_itens, [
        "price fora de (0, inf) removido; frete zero mantido como frete gratis",
        "extremos de price e freight_value marcados",
        "derivados: distancia_km, distancia_km_faixa, mesmo_estado",
    ]),
    "order_reviews": ("avaliacoes", tratar_avaliacoes, [
        "uma avaliacao por pedido: vale a ultima resposta",
        "comentario ausente mantido: e opcional na fonte",
        "derivado: tem_comentario",
    ]),
    "customers": ("clientes", tratar_clientes, [
        "CEP com zero a esquerda restaurado",
        "chave_municipio cidade|UF com mapa de grafias",
    ]),
    "sellers": ("vendedores", tratar_vendedores, [
        "CEP com zero a esquerda restaurado",
        "sufixo de UF retirado do nome da cidade; CEP e e-mail no lugar do nome viram ausente",
        "chave_municipio cidade|UF com mapa de grafias e erros de digitacao",
        "UF que contradiz o CEP corrigida em seller_state_corrigida quando a dupla cidade|UF nao existe; se existe, marcada em uf_duvida",
    ]),
    "products": ("produtos", tratar_produtos, [
        "colunas 'lenght' renomeadas para 'length'",
        "peso e medidas zero viram ausentes",
        "categoria ausente mantida",
        "product_category_name como categoria",
    ]),
    "geolocation": ("geolocalizacao", tratar_geolocalizacao, [
        "linhas identicas removidas",
        "coordenadas fora do territorio brasileiro removidas",
        "um ponto por prefixo de CEP: mediana de lat e lng, UF mais frequente",
    ]),
}


def main():
    prata, registro = {}, {}
    for tabela, (nome, tratar, decisoes) in TABELAS.items():
        log.info("=== %s ===", tabela)
        df, origem = ler(tabela)
        antes = len(df)
        df = limpeza.tirar_espacos(df)
        prata[nome] = tratar(df)
        registro[nome] = (origem, antes, decisoes)

    log.info("=== UF dos vendedores contra o CEP ===")
    prata["vendedores"] = corrigir_uf_vendedores(
        prata["vendedores"], prata["clientes"], prata["geolocalizacao"])

    log.info("=== distancia vendedor -> comprador ===")
    prata["itens"] = derivar_distancia(
        prata["itens"], prata["pedidos"], prata["clientes"],
        prata["vendedores"], prata["geolocalizacao"])

    log.info("=== pedidos por mes ===")
    prata["pedidos_por_mes"] = resumir_por_mes(prata["pedidos"])
    origem, antes, _ = registro["pedidos"]
    registro["pedidos_por_mes"] = (origem, antes, [
        "uma linha por mes de compra, calendario completo de set/2016 a out/2018",
        "mes sem nenhum pedido entra com zero, para a variacao nao pular o mes",
        f"meses com menos de {MINIMO_PEDIDOS_MES} pedidos marcados em poucos_pedidos",
        "derivado: variacao_pct de pedidos contra o mes anterior; ausente quando o mes ou o anterior tem poucos pedidos",
    ])

    for nome, df in prata.items():
        origem, antes, decisoes = registro[nome]
        destino = limpeza.salvar(df, "olist", nome)
        limpeza.registrar(origem, destino, antes, len(df), decisoes)


if __name__ == "__main__":
    import config

    config.configurar_log()
    main()

