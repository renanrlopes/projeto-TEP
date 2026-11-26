"""
Onde o SQL do painel fica.

O SQL que TRANSFORMA dado foi para o dbt, versionado e testado. Sobra o
SQL que so LE para mostrar: ele mora aqui, uma funcao por pergunta, para
que a mesma consulta sirva fora do painel. painel.py nao tem SQL.

Valor que vem da tela entra como parametro (?), nunca concatenado ao
texto da consulta: o banco nunca o interpreta como comando.
"""

import json
from pathlib import Path

import duckdb
import streamlit as st

# Mesma ideia do config.py: o caminho vem deste arquivo, e nao da pasta
# de onde o comando foi chamado. O painel nao importa nada de src/: ele e
# cliente do pipeline, nao uma etapa dele.
RAIZ = Path(__file__).resolve().parent.parent
BANCO = RAIZ / "dados" / "ouro" / "projeto.duckdb"
PROVENIENCIA_OURO = RAIZ / "dados" / "ouro" / "proveniencia.jsonl"

# A fato esta no grao de item, e atraso e nota sao do pedido. Por isso
# toda medida por pedido conta pedido_id distintos.
PCT_ATRASO = """round(100.0 * count(distinct pedido_id) filter (where atrasado)
    / nullif(count(distinct pedido_id) filter (where atraso_dias is not null), 0), 1)"""


def banco_existe():
    """Para o painel avisar, em vez de estourar erro de conexao."""
    return BANCO.exists()


@st.cache_data
def _consultar(sql, parametros=None):
    """read_only=True: o painel so le. Sem isso ele trava o arquivo e o
    pipeline nao consegue rodar com o painel aberto."""
    con = duckdb.connect(str(BANCO), read_only=True)
    try:
        return con.execute(sql, parametros or []).df()
    finally:
        con.close()


def _filtro(uf, de, ate):
    """Trecho do WHERE e seus parametros. So texto fixo entra no SQL; os
    valores escolhidos na tela vao na lista de parametros."""
    sql = "mes_compra between ? and ?"
    parametros = [de, ate]
    if uf:
        sql += " and uf_cliente = ?"
        parametros.append(uf)
    return sql, parametros


# ----------------------------------------------------------- filtros

def ufs():
    return _consultar("select distinct uf_cliente from ouro.fato_item order by 1")["uf_cliente"].tolist()


def meses():
    return _consultar("select distinct mes_compra from ouro.fato_item order by 1")["mes_compra"].tolist()


# ---------------------------------------------------------- perguntas

def resumo(uf, de, ate):
    """Numeros de cabecalho: pedidos entregues, atraso e nota, e a nota
    separada entre pedido atrasado e no prazo."""
    filtro, p = _filtro(uf, de, ate)
    return _consultar(f"""
        with pedido as (
            select distinct pedido_id, atrasado, atraso_dias, nota
            from ouro.fato_item where {filtro}
        )
        select
            count(*) filter (where atraso_dias is not null)               as entregues,
            round(100.0 * avg(atrasado::int) filter (where atraso_dias is not null), 1)
                                                                            as pct_atraso,
            avg(nota)                                                      as nota,
            avg(nota) filter (where atrasado)                              as nota_atrasado,
            avg(nota) filter (where not atrasado)                          as nota_no_prazo
        from pedido
    """, p).iloc[0]


def por_faixa_distancia(uf, de, ate):
    """Explicacao 1: a distancia entre vendedor e comprador."""
    filtro, p = _filtro(uf, de, ate)
    return _consultar(f"""
        select faixa_distancia,
               min(distancia_km)              as de_km,
               max(distancia_km)              as ate_km,
               count(distinct pedido_id)      as pedidos,
               {PCT_ATRASO}                   as pct_atraso,
               round(avg(nota), 2)            as nota
        from ouro.vw_item_completo
        where faixa_distancia is not null and {filtro}
        group by faixa_distancia
        order by de_km
    """, p)


def por_categoria(uf, de, ate, minimo_pedidos):
    """Explicacao 2: a categoria do produto. Categorias com poucos pedidos
    ficam de fora: a porcentagem delas oscila demais para comparar."""
    filtro, p = _filtro(uf, de, ate)
    return _consultar(f"""
        select coalesce(categoria, 'sem categoria') as categoria,
               count(distinct pedido_id)            as pedidos,
               {PCT_ATRASO}                          as pct_atraso,
               round(avg(nota), 2)                   as nota
        from ouro.vw_item_completo
        where {filtro}
        group by 1
        having count(distinct pedido_id) >= ?
        order by pct_atraso desc
    """, p + [minimo_pedidos])


def por_porte(uf, de, ate):
    """Explicacao 3: o municipio de destino, pelo porte da populacao."""
    filtro, p = _filtro(uf, de, ate)
    return _consultar(f"""
        select coalesce(porte, 'distrito sem cadastro') as porte,
               count(distinct pedido_id)               as pedidos,
               {PCT_ATRASO}                             as pct_atraso,
               round(avg(nota), 2)                      as nota,
               min(populacao)                           as menor_pop
        from ouro.vw_item_completo
        where {filtro}
        group by 1
        order by menor_pop nulls last
    """, p)


def serie_mensal(uf, de, ate):
    filtro, p = _filtro(uf, de, ate)
    return _consultar(f"""
        select mes_compra,
               count(distinct pedido_id) as pedidos,
               {PCT_ATRASO}              as pct_atraso
        from ouro.fato_item
        where {filtro}
        group by mes_compra
        order by mes_compra
    """, p)


def ultima_construcao():
    """Ultima linha da proveniencia da Ouro: quando e de onde veio o dado."""
    if not PROVENIENCIA_OURO.exists():
        return None
    linhas = [l for l in PROVENIENCIA_OURO.read_text(encoding="utf-8").splitlines() if l.strip()]
    return json.loads(linhas[-1]) if linhas else None
