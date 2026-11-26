"""
Camada prata da fonte secundaria: Brazil Cities (Kaggle).

Uma linha por municipio, chave 'cidade|UF'. Mantem so os atributos ligados
as hipoteses do projeto: porte, localizacao, desenvolvimento, grau de
urbanizacao e infraestrutura postal do municipio de destino.

Como executar, a partir da raiz do projeto:
    python src/pipeline.py transformacao     (ou o pipeline inteiro)
"""

import logging

import pandas as pd

import limpeza
from config import BRONZE_CIDADES as BRONZE

log = logging.getLogger(__name__)
PADRAO = "brazil_cities_rev2022_*.csv"

# Hipoteses -> colunas. O resto das 81 colunas fica na bronze.
COLUNAS = [
    "CITY", "STATE", "CAPITAL",
    "ESTIMATED_POP", "IBGE_RES_POP", "AREA",          # porte
    "LAT", "LONG",                                     # localizacao
    "IDHM", "IDHM_Renda", "GDP_CAPITA",                # desenvolvimento
    "RURAL_URBAN",                                     # urbanizacao
    "POST_OFFICES",                                    # infraestrutura postal
]

# Zero e impossivel nestas colunas: e vazio registrado como zero.
SEM_ZERO = ["ESTIMATED_POP", "IBGE_RES_POP", "AREA", "LAT", "LONG",
            "IDHM", "IDHM_Renda", "GDP_CAPITA"]

# Areas lacustres do IBGE: aparecem como municipio, mas nao sao.
NAO_MUNICIPIOS = ["lagoa dos patos|RS", "lagoa mirim|RS"]

# Grafia da base -> grafia oficial, conferida na lista de municipios do IBGE.
# 11 nomes antigos e 2 grafias que duplicavam um municipio.
MAPA_MUNICIPIOS = {
    "acu|RN": "assu|RN",
    "ares|RN": "arez|RN",
    "augusto severo|RN": "campo grande|RN",
    "amparo de sao francisco|SE": "amparo do sao francisco|SE",
    "barao de monte alto|MG": "barao do monte alto|MG",
    "dona eusebia|MG": "dona euzebia|MG",
    "fortaleza do tabocao|TO": "tabocao|TO",
    "gracho cardoso|SE": "graccho cardoso|SE",
    "santo antonio do leverger|MT": "santo antonio de leverger|MT",
    "sao luiz|RR": "sao luiz do anaua|RR",
    "sao thome das letras|MG": "sao tome das letras|MG",
    "santa teresinha|BA": "santa terezinha|BA",
    "sao caetano|PE": "sao caitano|PE",
}

CAPITAIS = [
    "rio branco|AC", "maceio|AL", "macapa|AP", "manaus|AM", "salvador|BA",
    "fortaleza|CE", "brasilia|DF", "vitoria|ES", "goiania|GO", "sao luis|MA",
    "cuiaba|MT", "campo grande|MS", "belo horizonte|MG", "belem|PA",
    "joao pessoa|PB", "curitiba|PR", "recife|PE", "teresina|PI",
    "rio de janeiro|RJ", "natal|RN", "porto alegre|RS", "porto velho|RO",
    "boa vista|RR", "florianopolis|SC", "sao paulo|SP", "aracaju|SE",
    "palmas|TO",
]

# Tipologia rural-urbana do IBGE, do mais urbano ao mais remoto.
ORDEM_URBANIZACAO = [
    "Urbano", "Intermediário Adjacente", "Intermediário Remoto",
    "Rural Adjacente", "Rural Remoto",
]


def selecionar_colunas(df):
    log.info("colunas: de %s para %s", df.shape[1], len(COLUNAS))
    return df[COLUNAS].copy()


def criar_chave(df):
    df["chave_municipio"] = limpeza.chave_municipio(df["CITY"], df["STATE"])
    df["chave_municipio"] = limpeza.aplicar_mapa(df["chave_municipio"], MAPA_MUNICIPIOS)
    return df


def separar_nao_municipios(df):
    e_municipio = ~df["chave_municipio"].isin(NAO_MUNICIPIOS)
    log.info('  nao municipios separados: %s', (~e_municipio).sum())
    return df[e_municipio].copy()


def combinar_duplicados(df):
    """Mesmo municipio em mais de uma linha. Quando as linhas se completam
    (uma tem populacao, a outra tem IDHM), junta as duas: o primeiro valor
    nao ausente de cada coluna, comecando pela linha mais completa.
    Nessas linhas, POST_OFFICES zero nao conta como valor: a metade vazia
    tambem vem zerada, e o zero venceria a contagem real da outra metade."""
    repetidas = df.duplicated("chave_municipio", keep=False)
    log.info("  linhas do mesmo municipio: %s -> %s municipios",
             repetidas.sum(), df.loc[repetidas, "chave_municipio"].nunique())
    df["POST_OFFICES"] = df["POST_OFFICES"].mask(repetidas & (df["POST_OFFICES"] == 0))
    df["_ausentes"] = df.isna().sum(axis=1)
    df = df.sort_values(["chave_municipio", "_ausentes"])
    df = df.groupby("chave_municipio", as_index=False, sort=False).first()
    # Se todas as linhas do municipio tinham zero, o zero volta.
    df["POST_OFFICES"] = df["POST_OFFICES"].fillna(0).astype(int)
    return df.drop(columns="_ausentes")


def corrigir_capital(df):
    """A base marca como capital homonimos em outra UF (Belem/PB, Palmas/PR)."""
    certo = df["chave_municipio"].isin(CAPITAIS).astype(int)
    log.info("  CAPITAL corrigida em %s linhas", (df["CAPITAL"] != certo).sum())
    df["CAPITAL"] = certo.astype(bool)
    return df


def marcar_correio_zero(df):
    """Duvida: zero agencias pode ser real em municipio pequeno, mas tambem
    aparece em Serra/ES, com 500 mil habitantes. Mantem e marca."""
    df["correio_zero_duvida"] = df["POST_OFFICES"] == 0
    log.info('  POST_OFFICES igual a zero (marcados): %s', df["correio_zero_duvida"].sum())
    return df


def derivar(df):
    # Razao: tira o efeito do tamanho do municipio.
    df["densidade_hab_km2"] = df["ESTIMATED_POP"] / df["AREA"]
    df["agencias_correio_100mil_hab"] = df["POST_OFFICES"] / df["ESTIMATED_POP"] * 1e5
    # Faixa a partir de continuo: porte do municipio, sem corte arbitrario.
    df = limpeza.faixa_por_quartil(
        df, "ESTIMATED_POP", ["muito pequeno", "pequeno", "grande", "muito grande"])
    log.debug("\n%s", df.groupby("ESTIMATED_POP_faixa", observed=True)["ESTIMATED_POP"]
            .agg(["min", "max", "size"]).to_string())
    return df


def main():
    df, origem = limpeza.carregar(BRONZE, PADRAO)
    antes = len(df)

    df = limpeza.tirar_espacos(df)
    df = selecionar_colunas(df)

    log.info("chave:")
    df = criar_chave(df)
    df = separar_nao_municipios(df)

    log.info("ausentes:")
    df = limpeza.zeros_para_ausentes(df, SEM_ZERO)
    # Antes de combinar: '0' e 'Sem classificação' nao podem vencer o valor real da outra linha.
    df = limpeza.tipar_categoria(df, "RURAL_URBAN", ORDEM_URBANIZACAO, ordenada=True)

    log.info("duplicados:")
    df = combinar_duplicados(df)
    df = limpeza.conferir_chave(df, "chave_municipio")

    log.info("consistencia e tipos:")
    df = corrigir_capital(df)
    df = marcar_correio_zero(df)
    df = limpeza.tipar_categoria(df, "STATE")

    log.info("erros de dominio:")
    df = limpeza.remover_erros(df, "IDHM", 0, 1)
    # Territorio brasileiro, ilhas oceanicas incluidas (Noronha fica a -32,4).
    df = limpeza.remover_erros(df, "LAT", -34, 6)
    df = limpeza.remover_erros(df, "LONG", -74, -28)

    log.info("atributos derivados e extremos:")
    df = derivar(df)
    df = limpeza.comparar_extremos(df, "GDP_CAPITA")
    df = limpeza.comparar_extremos(df, "densidade_hab_km2")

    log.info("ausentes que ficaram:")
    log.debug("\n%s", df.isna().sum()[lambda s: s > 0].to_string())

    destino = limpeza.salvar(df, "cidades", "municipios")
    limpeza.registrar(origem, destino, antes, len(df), [
        f"{len(COLUNAS)} de 81 colunas mantidas, escolhidas pelas hipoteses",
        "chave cidade|UF sem acento e em minuscula",
        f"{len(MAPA_MUNICIPIOS)} grafias trocadas pela oficial do IBGE",
        "lagoa dos patos e lagoa mirim separadas: nao sao municipios",
        "zero tratado como ausente em colunas onde zero e impossivel",
        "linhas do mesmo municipio combinadas; POST_OFFICES zero nao conta como valor nessas linhas",
        "CAPITAL recalculada pela lista das 27 capitais",
        "RURAL_URBAN como categoria ordenada, antes de combinar; '0' e 'Sem classificação' viram ausentes",
        "POST_OFFICES igual a zero mantido e marcado em correio_zero_duvida",
        "derivados: densidade_hab_km2, agencias_correio_100mil_hab, ESTIMATED_POP_faixa (porte)",
        "extremos de GDP_CAPITA e densidade marcados, nao removidos",
    ])


if __name__ == "__main__":
    import config

    config.configurar_log()
    main()
