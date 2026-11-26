"""
Carga: copia a prata para dentro do DuckDB e confere a Ouro.

O QUE MUDA DE MAOS
==================
Ler arquivo e abrir banco continuam em Python, porque nao sao
transformacao. Quem constroi a camada Ouro e o dbt, a partir das
tabelas do esquema prata que este script cria (ecox14/models/).

Dentro do banco, a camada deixa de ser pasta e vira esquema:
    prata.*   copia de cada Parquet da prata, como esta
    ouro.*    modelo dimensional, escrito em SQL no dbt

O banco inteiro e o arquivo dados/ouro/projeto.duckdb. Apaga-lo e uma
forma legitima de recomecar: o pipeline o reconstroi.
"""

import json
import logging
import subprocess
from datetime import datetime

import duckdb

from config import BANCO, PRATA, PROJETO_DBT, PROVENIENCIA_OURO, PROVENIENCIA_PRATA, RAIZ

log = logging.getLogger(__name__)

RESULTADOS_DBT = PROJETO_DBT / "target" / "run_results.json"

# tabela no esquema prata -> Parquet da prata
TABELAS_PRATA = {
    "pedidos": "olist/pedidos.parquet",
    "pedidos_por_mes": "olist/pedidos_por_mes.parquet",
    "itens": "olist/itens.parquet",
    "avaliacoes": "olist/avaliacoes.parquet",
    "clientes": "olist/clientes.parquet",
    "vendedores": "olist/vendedores.parquet",
    "produtos": "olist/produtos.parquet",
    "geolocalizacao": "olist/geolocalizacao.parquet",
    "municipios": "cidades/municipios.parquet",
    "itens_enriquecidos": "enriquecido/itens_enriquecidos.parquet",
}

# Os Parquets que o dbt le (ecox14/models/sources.yml): e deles que a
# proveniencia da Ouro aponta para a da prata.
ORIGENS_OURO = ["cidades/municipios.parquet", "olist/produtos.parquet",
                "enriquecido/itens_enriquecidos.parquet"]

MODELOS_OURO = ["dim_municipio", "dim_produto", "fato_item", "vw_item_completo"]


def um_valor(con, sql):
    # con.execute, e nao con.sql: o objeto de con.sql nem sempre tem fetchone.
    return con.execute(sql).fetchone()[0]


def conectar(somente_leitura=False):
    BANCO.parent.mkdir(parents=True, exist_ok=True)
    log.info("banco: %s", BANCO.relative_to(RAIZ))
    return duckdb.connect(str(BANCO), read_only=somente_leitura)


def criar_esquemas(con):
    con.execute("CREATE SCHEMA IF NOT EXISTS prata")
    con.execute("CREATE SCHEMA IF NOT EXISTS ouro")
    log.info("esquemas prata e ouro prontos")


def carregar_prata(con):
    """read_parquet le o arquivo direto, com os tipos que a prata gravou:
    datas como data, atraso como inteiro. Nada de declarar tipo de novo."""
    for tabela, arquivo in TABELAS_PRATA.items():
        caminho = PRATA / arquivo
        if not caminho.exists():
            raise FileNotFoundError(
                f"{caminho.relative_to(RAIZ)} nao existe: rode a etapa transformacao "
                "(e enriquecimento) antes da carga")
        # as_posix: o SQL espera barra comum dentro da string, nao a do Windows.
        con.execute(f"""
            CREATE OR REPLACE TABLE prata.{tabela} AS
            SELECT * FROM read_parquet('{caminho.as_posix()}')
        """)
        log.info("prata.%s: %s linhas", tabela,
                 um_valor(con, f"SELECT COUNT(*) FROM prata.{tabela}"))


# ---------------------------------------------------------------------
# Conferencia da Ouro, depois que o dbt a construiu. Os testes do dbt
# cobrem as mesmas regras; esta e a conferencia que vira registro na
# proveniencia, com os numeros de cada execucao.
# ---------------------------------------------------------------------

def conferir(con):
    grao_repetido = um_valor(con, """
        SELECT COUNT(*) FROM (
            SELECT pedido_id, item_id
            FROM ouro.fato_item
            GROUP BY pedido_id, item_id
            HAVING COUNT(*) > 1
        )
    """)
    sem_produto = um_valor(con, """
        SELECT COUNT(*) FROM ouro.fato_item f
        LEFT JOIN ouro.dim_produto p USING (produto_id)
        WHERE p.produto_id IS NULL
    """)
    # municipio_id ausente e permitido: e o cliente de distrito que nao
    # casou com o cadastro. Orfao e um municipio_id preenchido sem par.
    sem_municipio = um_valor(con, """
        SELECT COUNT(*) FROM ouro.fato_item f
        LEFT JOIN ouro.dim_municipio m USING (municipio_id)
        WHERE f.municipio_id IS NOT NULL AND m.municipio_id IS NULL
    """)
    conferencias = {
        "pares_pedido_item_repetidos": grao_repetido,
        "itens_sem_produto": sem_produto,
        "itens_com_municipio_orfao": sem_municipio,
    }
    for nome, valor in conferencias.items():
        log.info("%s: %s (esperado 0)", nome, valor)
    if any(conferencias.values()):
        raise ValueError(f"modelo inconsistente: {conferencias}")
    return conferencias


def contar_ouro(con):
    return {m: um_valor(con, f"SELECT COUNT(*) FROM ouro.{m}") for m in MODELOS_OURO}


def conferir_ouro():
    con = conectar(somente_leitura=True)
    try:
        conferencias = conferir(con)
        linhas = contar_ouro(con)
    finally:
        con.close()
    for modelo, n in linhas.items():
        log.info("ouro.%s: %s linhas", modelo, n)
    return conferencias, linhas


# ---------------------------------------------------------- proveniencia

def ultima_da_prata(arquivo_prata):
    """Aponta para o registro da prata que produziu o arquivo lido."""
    ultimo = None
    if PROVENIENCIA_PRATA.exists():
        for linha in PROVENIENCIA_PRATA.read_text(encoding="utf-8").splitlines():
            if linha.strip():
                registro = json.loads(linha)
                if registro.get("arquivo_prata") == arquivo_prata:
                    ultimo = registro
    if ultimo is None:
        return None
    return {"arquivo_prata": arquivo_prata, "origem": ultimo.get("origem"),
            "transformado_em": ultimo.get("transformado_em")}


def execucao_dbt():
    """Le o run_results.json do ultimo comando dbt. Precisa ser chamado
    logo depois do dbt run: o proximo comando dbt sobrescreve o arquivo."""
    if not RESULTADOS_DBT.exists():
        return None
    resultados = json.loads(RESULTADOS_DBT.read_text(encoding="utf-8"))
    comando = resultados.get("args", {}).get("which")
    if comando != "run":
        log.warning("run_results.json veio de 'dbt %s', nao de 'dbt run'", comando)
        return None
    meta = resultados["metadata"]
    return {
        "versao": meta.get("dbt_version"),
        "invocation_id": meta.get("invocation_id"),
        "concluido_em": meta.get("generated_at"),
        "modelos": {r["unique_id"].split(".")[-1]: r["status"]
                    for r in resultados.get("results", [])},
    }


def versao_do_codigo():
    def git(*argumentos):
        return subprocess.run(["git", *argumentos], cwd=RAIZ, capture_output=True,
                              text=True, check=True).stdout.strip()
    try:
        return {
            "commit": git("rev-parse", "--short", "HEAD"),
            "alteracoes_nao_commitadas": bool(git("status", "--porcelain", "--", "src", "ecox14")),
        }
    except (OSError, subprocess.CalledProcessError):
        return None


def registrar_ouro(conferencias, linhas):
    """Fecha a cadeia: a Ouro aponta para a prata, que aponta para a
    bronze, que aponta para a fonte."""
    info = {
        "camada": "ouro",
        "banco": BANCO.name,
        "origens_prata": [ultima_da_prata(a) for a in ORIGENS_OURO],
        "dbt": execucao_dbt(),
        "codigo": versao_do_codigo(),
        "linhas": linhas,
        "conferencias": conferencias,
        "construido_em": datetime.now().isoformat(timespec="seconds"),
    }
    PROVENIENCIA_OURO.parent.mkdir(parents=True, exist_ok=True)
    with PROVENIENCIA_OURO.open("a", encoding="utf-8") as f:
        f.write(json.dumps(info, ensure_ascii=False) + "\n")
    log.info("proveniencia: %s", PROVENIENCIA_OURO.relative_to(RAIZ))
    return info


def main():
    con = conectar()
    try:
        criar_esquemas(con)
        carregar_prata(con)
    finally:
        con.close()
    log.info("carga concluida")


if __name__ == "__main__":
    import config

    config.configurar_log()
    main()
