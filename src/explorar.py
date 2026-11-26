from pathlib import Path

import pandas as pd
from data_profiling import ProfileReport

import config
import limpeza

RELATORIOS = config.RELATORIOS


def gerar(caminho: Path, fonte: str) -> Path:
    df = pd.read_csv(caminho)
    perfil = ProfileReport(df, title=f"{fonte} · {caminho.stem}")

    saida = RELATORIOS / fonte
    saida.mkdir(parents=True, exist_ok=True)
    destino = saida / f"{caminho.stem}.html"
    perfil.to_file(destino)
    return destino


def main():
    alvos = [
        ("olist", "orders"),
        ("olist", "order_items"),
        ("olist", "order_reviews"),
        ("olist", "customers"),
        ("cidades", "brazil_cities_rev2022"),
    ]

    for fonte, tabela in alvos:
        caminho = limpeza.mais_recente(config.BRONZE / fonte, f"{tabela}_*.csv")
        print("perfilando:", fonte, caminho.name)
        print("  →", gerar(caminho, fonte))


if __name__ == "__main__":
    main()
