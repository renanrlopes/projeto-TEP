from pathlib import Path

import pandas as pd
from data_profiling import ProfileReport

RAIZ = Path(__file__).resolve().parents[1]
BRONZE = RAIZ / "dados" / "bronze"
RELATORIOS = RAIZ / "relatorios"


def mais_recente(fonte: str, tabela: str) -> Path:
    arquivos = sorted((BRONZE / fonte).glob(f"{tabela}_*.csv"))
    if not arquivos:
        raise FileNotFoundError(f"bronze vazia: {fonte}/{tabela}")
    return arquivos[-1]


def gerar(caminho: Path, fonte: str) -> Path:
    df = pd.read_csv(caminho, sep=None, engine="python")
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
        caminho = mais_recente(fonte, tabela)
        print("perfilando:", fonte, caminho.name)
        print("  →", gerar(caminho, fonte))


if __name__ == "__main__":
    main()