"""
Configuracao central do projeto.

O QUE ENTRA AQUI
================
    caminhos de pasta e arquivo
    parametros que voce ajusta e reexecuta (conjuntos do Kaggle)
    a configuracao do log

O QUE NAO ENTRA
===============
    logica de transformacao: faixas de dominio, mapas de grafia e
    regras de tratamento ficam no script da fonte, junto da decisao
    segredo: o token do Kaggle fica no .env, que nao vai para o GitHub

O teste: se alguem rodar o projeto em outra maquina, quais linhas
precisa editar? Essas linhas pertencem a este arquivo.
"""

import logging
from pathlib import Path

# Calculada a partir deste arquivo: funciona qualquer que seja a pasta
# de onde o comando foi chamado.
RAIZ = Path(__file__).resolve().parent.parent

DADOS = RAIZ / "dados"
BRONZE = DADOS / "bronze"
PRATA = DADOS / "prata"
OURO = DADOS / "ouro"
RELATORIOS = RAIZ / "relatorios"

# Bronze e prata sao organizadas por fonte.
BRONZE_OLIST = BRONZE / "olist"
BRONZE_CIDADES = BRONZE / "cidades"
PRATA_OLIST = PRATA / "olist"
PRATA_CIDADES = PRATA / "cidades"
PROVENIENCIA_PRATA = PRATA / "proveniencia.jsonl"

# Ouro: o banco e o projeto dbt que constroi o modelo dentro dele.
BANCO = OURO / "projeto.duckdb"
PROVENIENCIA_OURO = OURO / "proveniencia.jsonl"
PROJETO_DBT = RAIZ / "ecox14"

# ---------------------------------------------------------- parametros
# fonte na bronze -> conjunto de dados no Kaggle
FONTES_KAGGLE = {
    "olist": "olistbr/brazilian-ecommerce",
    "cidades": "crisparada/brazilian-cities",
}

# ------------------------------------------------------------- logging
ARQUIVO_LOG = RAIZ / "pipeline.log"


def configurar_log(nivel=logging.INFO):
    """Mensagem na tela e no arquivo ao mesmo tempo. O arquivo fica fora
    do Git: muda a cada execucao."""
    logging.basicConfig(
        level=nivel,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.FileHandler(ARQUIVO_LOG, encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )


def criar_pastas():
    for pasta in (BRONZE_OLIST, BRONZE_CIDADES, PRATA_OLIST, PRATA_CIDADES,
                  OURO, RELATORIOS):
        pasta.mkdir(parents=True, exist_ok=True)
