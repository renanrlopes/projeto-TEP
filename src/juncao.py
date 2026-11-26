"""
Funcoes de juncao que servem a qualquer par de tabelas.

Por que um modulo separado do limpeza.py: limpeza trata de uma tabela
por vez; estas funcoes tratam da relacao entre duas. Assuntos
diferentes, modulos diferentes.

As tres funcoes respondem, nesta ordem, as quatro perguntas da aula:
quais tabelas e por qual chave (conferir_chaves), o que fazer com
quem nao casa (juntar, sempre left) e como saber que deu certo
(validar, a conta antes e depois).
"""

import logging

log = logging.getLogger(__name__)


def conferir_chaves(esquerda, direita, col_esq, col_dir):
    """Compara as chaves ANTES de juntar. Os tres numeros sao a previsao
    do que a juncao vai fazer. Depois do join e tarde: ja nao se distingue
    quem nao casou de quem casou trazendo valor ausente."""
    esq = set(esquerda[col_esq].dropna())
    dir_ = set(direita[col_dir].dropna())
    so_esq, so_dir, nos_dois = esq - dir_, dir_ - esq, esq & dir_

    log.info("  chaves so em %s: %s | so em %s: %s | nos dois: %s",
             col_esq, len(so_esq), col_dir, len(so_dir), len(nos_dois))
    if so_esq:
        log.info("    exemplos so na esquerda: %s", sorted(so_esq)[:5])
    vazias = esquerda[col_esq].isna().sum()
    if vazias:
        log.info("    chave ausente na esquerda: %s linhas", vazias)
    return so_esq, so_dir, nos_dois


def juntar(esquerda, direita, col_esq, col_dir, relacao="many_to_one"):
    """Junta mantendo todas as linhas da esquerda.

    how='left' de proposito: o que nao casa vira linha com ausente, e e
    isso que se quer ver. validate declara a relacao esperada; se ela
    estiver errada, o pandas levanta erro em vez de inflar a tabela em
    silencio. indicator marca a origem de cada linha, para validar()
    contar quem nao casou mesmo quando as chaves tem o mesmo nome."""
    return esquerda.merge(
        direita,
        left_on=col_esq,
        right_on=col_dir,
        how="left",
        validate=relacao,
        indicator="_casou",
    )


def validar(esquerda, resultado, nome):
    """Confere a conta e devolve (resultado sem a marca, linhas sem par).

    menos linhas: juncao do tipo errado; mais linhas: a chave repete na
    direita e o grao mudou. Nos dois casos o pipeline para: seguir com
    o grao errado entregaria numero errado sem aviso."""
    sem_par = resultado["_casou"] == "left_only"
    log.info("  %s: esquerda %s | resultado %s | sem par %s",
             nome, len(esquerda), len(resultado), int(sem_par.sum()))

    if len(resultado) != len(esquerda):
        raise ValueError(
            f"{nome}: o numero de linhas mudou de {len(esquerda)} para "
            f"{len(resultado)}. A juncao alterou o grao."
        )
    if sem_par.any():
        log.warning("%s: %s linhas sem par na direita", nome, int(sem_par.sum()))

    linhas_sem_par = resultado[sem_par]
    return resultado.drop(columns="_casou"), linhas_sem_par
