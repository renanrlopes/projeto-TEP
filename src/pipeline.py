"""
Ponto de entrada do pipeline: roda as etapas em ordem, registra o que
aconteceu e para quando quebra.

ISTO NAO E ORQUESTRACAO
=======================
Um orquestrador (Airflow, Prefect, Dagster) agenda sozinho, entende
dependencia em grafo, tenta de novo, avisa alguem e reprocessa periodo
passado. Este arquivo nao faz nada disso, e para o projeto basta.

COMO EXECUTAR, a partir da raiz do projeto
==========================================
    python src/pipeline.py                 roda tudo, desde o Kaggle
    python src/pipeline.py transformacao   retoma de uma etapa do meio

Retomar existe por um motivo pratico: a ingestao baixa ~130 MB do
Kaggle e grava uma bronze nova. Quando o erro esta numa etapa depois
dela, nao ha por que refazer a primeira.
"""

import logging
import os
import subprocess
import sys
import time
from pathlib import Path

import config

log = logging.getLogger("pipeline")

# O dbt do mesmo ambiente virtual que roda este script. Assim a etapa
# funciona mesmo que o terminal nao tenha o ambiente ativado.
DBT = Path(sys.executable).parent / ("dbt.exe" if os.name == "nt" else "dbt")


def etapa_ingestao():
    import ingerir
    ingerir.main()


def etapa_transformacao():
    import transformar_cidades
    import transformar_olist
    transformar_olist.main()
    transformar_cidades.main()


def etapa_enriquecimento():
    import enriquecer
    enriquecer.main()


def etapa_carga():
    import carga
    carga.main()


def dbt(*argumentos):
    """check=True: se o dbt falhar, o Python levanta erro e o pipeline para.
    Sem ele, o pipeline diria que terminou bem com a Ouro quebrada."""
    comando = [str(DBT) if DBT.exists() else "dbt", *argumentos, "--profiles-dir", "."]
    log.info("dbt %s", " ".join(argumentos))
    subprocess.run(comando, cwd=config.PROJETO_DBT, check=True)


def etapa_modelagem():
    import carga
    dbt("run")
    # A conferencia so pode rodar depois que o dbt construiu a Ouro, e o
    # registro logo em seguida: o proximo comando dbt sobrescreve o
    # run_results.json que a proveniencia le.
    conferencias, linhas = carga.conferir_ouro()
    carga.registrar_ouro(conferencias, linhas)
    # Os testes do schema.yml e de tests/: um teste que falha para o pipeline.
    dbt("test")


ETAPAS = [
    ("ingestao", etapa_ingestao),
    ("transformacao", etapa_transformacao),
    ("enriquecimento", etapa_enriquecimento),
    ("carga", etapa_carga),
    ("modelagem", etapa_modelagem),
]


def executar(nome, funcao):
    log.info("etapa %s: inicio", nome)
    comeco = time.perf_counter()
    try:
        funcao()
    except Exception:
        # Grava a mensagem e o rastro inteiro, e devolve o erro para cima:
        # seguir para a proxima etapa com dado pela metade seria pior.
        log.exception("etapa %s falhou", nome)
        raise
    log.info("etapa %s: fim em %.0fs", nome, time.perf_counter() - comeco)


def main(a_partir_de=None):
    config.configurar_log()
    config.criar_pastas()

    nomes = [nome for nome, _ in ETAPAS]
    if a_partir_de and a_partir_de not in nomes:
        log.error("etapa desconhecida: %s", a_partir_de)
        log.error("etapas validas: %s", ", ".join(nomes))
        return 1

    comecou = a_partir_de is None
    for nome, funcao in ETAPAS:
        if nome == a_partir_de:
            comecou = True
        if not comecou:
            log.info("etapa %s: pulada", nome)
            continue
        executar(nome, funcao)

    log.info("pipeline concluido")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else None))
