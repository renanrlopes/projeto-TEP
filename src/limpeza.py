"""Funcoes de limpeza que servem a qualquer fonte.

O teste para uma funcao morar aqui: ela menciona o nome de alguma fonte?
Se menciona, fica no script daquela fonte. Se nao, e deste modulo.
"""

import json
import logging
from datetime import datetime

import numpy as np
import pandas as pd

from config import PRATA, PROVENIENCIA_PRATA, RAIZ

log = logging.getLogger(__name__)


# Carregar - Lê o CSV mais recente da bronze
def mais_recente(pasta, padrao):
    """A data no nome (aaaammdd) faz o sorted devolver o mais novo por ultimo."""
    arquivos = sorted(pasta.glob(padrao))
    if not arquivos:
        raise FileNotFoundError(f"nada em {pasta} com {padrao}")
    return arquivos[-1]


def carregar(pasta, padrao, **opcoes):
    caminho = mais_recente(pasta, padrao)
    df = pd.read_csv(caminho, **opcoes)
    log.info('lido: %s %s', caminho.name, df.shape)
    return df, caminho


# Texto - Tira espaços dos nomes de coluna e dos textos
def tirar_espacos(df):
    df.columns = df.columns.str.strip()
    for c in df.select_dtypes(include="object"):
        df[c] = df[c].str.strip()
    return df

# Minúscula, sem acento, sem apóstrofo, sem espaço repetido. Serve para comparar, não para exibir
def chave_texto(serie):
    """Versao comparavel de um texto: sem acento, sem espaco sobrando,
    tudo em minuscula. Serve para juntar e agrupar, nao para exibir."""
    s = serie.str.strip().str.lower()
    s = s.str.normalize("NFKD")
    s = s.str.encode("ascii", errors="ignore")
    s = s.str.decode("utf-8")
    s = s.str.replace("'", "", regex=False)       # d'oeste -> doeste
    s = s.str.replace("-", " ", regex=False)      # embu-guacu -> embu guacu
    s = s.str.replace(r"\bd\s+(?=[aeiou])", "d", regex=True)  # d oeste -> doeste
    return s.str.replace(r"\s+", " ", regex=True).str.strip()

# 	chave_texto(cidade) + "|" + UF, por exemplo sao paulo|SP
def chave_municipio(cidade, uf):
    """Chave de ligacao entre as fontes: 'cidade|UF', ex. 'sao paulo|SP'.
    So o nome nao basta: existem municipios homonimos em UFs diferentes."""
    return chave_texto(cidade) + "|" + uf.str.strip().str.upper()

#Troca cada variante pela grafia canônica e conta quantas trocou
def aplicar_mapa(serie, mapa):
    """Troca variantes pelo valor canonico.
    O que nao estiver no mapa fica como esta."""
    trocas = serie.isin(mapa.keys()).sum()
    log.info('  valores trocados pelo mapa: %s', trocas)
    return serie.replace(mapa)


# Chave e duplicados - Mostra quem repetiu antes de apagar
def conferir_chave(df, chave):
    """Mostra quem repetiu antes de apagar. Chave repetida costuma ser
    sintoma de outro problema, nao a doenca."""
    repetidas = df.duplicated(subset=chave).sum()
    log.info('  chaves repetidas: %s', repetidas)
    if repetidas:
        log.debug("\n%s", df[df.duplicated(subset=chave, keep=False)].sort_values(chave).head(10))
    return df.drop_duplicates(subset=chave)

# Tira linhas com todas as colunas iguais
def remover_linhas_identicas(df):
    identicas = df.duplicated().sum()
    log.info('  linhas identicas removidas: %s', identicas)
    return df.drop_duplicates()


# Ausentes - Zero onde zero é impossível vira vazio
def zeros_para_ausentes(df, colunas):
    """Para colunas em que zero e impossivel, o zero e um vazio disfarcado."""
    total = 0
    for c in colunas:
        zeros = (df[c] == 0).sum()
        total += zeros
        df[c] = df[c].mask(df[c] == 0)
    log.info('  zeros convertidos em ausentes: %s', total)
    return df

# Converte com formato declarado, sem a biblioteca adivinhar, e conta as inválidas
def converter_datas(df, colunas, formato):
    """Formato declarado: a biblioteca nao adivinha."""
    for c in colunas:
        antes = df[c].isna().sum()
        df[c] = pd.to_datetime(df[c], format=formato, errors="coerce")
        log.info(f"  {c}: {df[c].isna().sum() - antes} datas invalidas")
    return df

# Marca as linhas em que uma etapa vem antes de uma etapa anterior
def marcar_fora_de_ordem(df, colunas, marca):
    """Cada data deve vir depois de todas as anteriores. Data ausente nao conta:
    o registro pode nao ter chegado naquela etapa."""
    df[marca] = False
    for i, anterior in enumerate(colunas):
        for seguinte in colunas[i + 1:]:
            invertidas = df[seguinte] < df[anterior]
            log.info(f"  {seguinte} antes de {anterior}: {invertidas.sum()}")
            df[marca] = df[marca] | invertidas
    log.info(f"  {marca} (marcadas, nao removidas): {df[marca].sum()}")
    return df

# Transforma em categoria, com ou sem ordem; o que está fora da lista vira ausente
def tipar_categoria(df, coluna, validos=None, ordenada=False):
    """Fora da lista de validos vira ausente. ordenada=True faz comparar e ordenar
    funcionarem: so faz sentido quando a escala tem ordem natural."""
    antes = df[coluna].isna().sum()
    df[coluna] = pd.Categorical(df[coluna], categories=validos, ordered=ordenada)
    if validos is not None:
        log.info("  %s fora da lista: %s", coluna, df[coluna].isna().sum() - antes)
    return df


# Valores extremos- Os dois métodos de extremo. Marcam com colunas _extremo e _z; não removem
def limites_iqr(serie):
    q1 = serie.quantile(0.25)
    q3 = serie.quantile(0.75)
    iqr = q3 - q1
    return q1 - 1.5 * iqr, q3 + 1.5 * iqr


def marcar_extremos(df, coluna):
    baixo, alto = limites_iqr(df[coluna])
    df[coluna + "_extremo"] = (df[coluna] < baixo) | (df[coluna] > alto)
    log.info(f"  {coluna}: IQR marca {df[coluna + '_extremo'].sum()}"
          f" (fora de {baixo:.2f} a {alto:.2f})")
    return df


def marcar_zscore(df, coluna, limite=3):
    z = (df[coluna] - df[coluna].mean()) / df[coluna].std()
    df[coluna + "_z"] = z.abs() > limite
    log.info(f"  {coluna}: z acima de {limite} marca {df[coluna + '_z'].sum()}")
    return df


def comparar_extremos(df, coluna):
    """Roda os dois metodos e conta onde discordam: e ali que vale olhar."""
    df = marcar_extremos(df, coluna)
    df = marcar_zscore(df, coluna)
    so_iqr = (df[coluna + "_extremo"] & ~df[coluna + "_z"]).sum()
    so_z = (~df[coluna + "_extremo"] & df[coluna + "_z"]).sum()
    log.info(f"  {coluna}: so o IQR marca {so_iqr}, so o z marca {so_z}")
    return df

#Remove só o que está fora de uma faixa de domínio (longitude, nota de 1 a 5)
def remover_erros(df, coluna, minimo, maximo):
    """A faixa vem do dominio, nao da estatistica.
    Ausente nao e erro de faixa: fica, e e tratado em outro lugar."""
    valido = df[coluna].between(minimo, maximo) | df[coluna].isna()
    log.info("  %s fora de %s a %s, removidas: %s", coluna, minimo, maximo, (~valido).sum())
    return df[valido].copy()


# Atributos derivados - Põe no calendário os meses sem nenhum registro
def completar_meses(df, coluna, contagens):
    """Mes sem nenhum registro nao aparece num groupby. Sem completar o
    calendario, a variacao compararia dezembro com outubro sem avisar."""
    todos = pd.period_range(df[coluna].min(), df[coluna].max(), freq="M").strftime("%Y-%m")
    faltando = sorted(set(todos) - set(df[coluna]))
    log.info('  meses sem nenhum registro: %s', faltando)
    df = df.set_index(coluna).reindex(todos).rename_axis(coluna).reset_index()
    df[contagens] = df[contagens].fillna(0).astype(int)
    return df

# Ordena e compara cada período com o anterior (pct_change)
def variacao_no_tempo(df, tempo, valor, chave=None):
    """Compara o registro com ele mesmo no periodo anterior.
    Sem ordenar primeiro, a variacao seria contra a linha anterior do
    arquivo, que pode ser outro periodo ou outra entidade."""
    df = df.sort_values([chave, tempo] if chave else [tempo])
    serie = df.groupby(chave)[valor] if chave else df[valor]
    df["variacao_pct"] = serie.pct_change(fill_method=None) * 100
    df["variacao_pct"] = df["variacao_pct"].replace([np.inf, -np.inf], np.nan)
    return df

# qcut: divide em 4 faixas com a mesma quantidade de casos
def faixa_por_quartil(df, coluna, rotulos):
    """qcut corta por quantidade: cada faixa fica com um quarto dos casos."""
    df[coluna + "_faixa"] = pd.qcut(df[coluna], q=4, labels=rotulos)
    return df

#Distância em linha reta pela fórmula de haversine
def distancia_km(lat1, lng1, lat2, lng2):
    """Distancia em linha reta sobre a superficie da Terra (haversine)."""
    raio = 6371.0
    lat1, lng1, lat2, lng2 = map(np.radians, [lat1, lng1, lat2, lng2])
    a = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lng2 - lng1) / 2) ** 2)
    return 2 * raio * np.arcsin(np.sqrt(a))


# Gravar e registrar - Grava Parquet na prata, sem data no nome
def salvar(df, fonte, nome):
    """Sem data no nome: a prata e reconstruivel e a ultima versao e a que vale."""
    pasta = PRATA / fonte
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / f"{nome}.parquet"
    df.to_parquet(destino, index=False)
    log.info('salvo em: %s %s', destino.relative_to(RAIZ), df.shape)
    return destino

#Proveniência da prata: linhas antes e depois e lista de decisões
def registrar(origem, destino, antes, depois, decisoes, **extras):
    """origem e um arquivo, ou uma lista deles quando a tabela junta varias.
    extras entram no registro como estao (contagens de juncao, por exemplo)."""
    if isinstance(origem, (list, tuple)):
        origem = [o.name for o in origem]
    else:
        origem = origem.name
    info = {
        "origem": origem,
        "arquivo_prata": str(destino.relative_to(PRATA).as_posix()),
        "linhas_antes": int(antes),
        "linhas_depois": int(depois),
        "decisoes": decisoes,
        **extras,
        "transformado_em": datetime.now().isoformat(timespec="seconds"),
    }
    with PROVENIENCIA_PRATA.open("a", encoding="utf-8") as f:
        f.write(json.dumps(info, ensure_ascii=False) + "\n")
    return info
