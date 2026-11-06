import json
import shutil
from datetime import date, datetime
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[1]      # projeto-TEP/
BRONZE = RAIZ / "dados" / "bronze"
load_dotenv(RAIZ / ".env")

import kagglehub

FONTES = {
    "olist": "olistbr/brazilian-ecommerce",
    "cidades": "crisparada/brazilian-cities",
}


def baixar(dataset: str) -> Path:
    cache = Path(kagglehub.dataset_download(dataset))
    print("baixado em:", cache)
    return cache


def localizar(pasta: Path) -> dict[str, Path]:
    arquivos = sorted(p for p in pasta.iterdir() if p.suffix.lower() == ".csv")
    if not arquivos:
        raise FileNotFoundError(f"nenhum CSV em {pasta}")

    mapa = {}
    for a in arquivos:
        nome = a.stem.lower().replace("olist_", "").replace("_dataset", "")
        mapa[nome] = a

    print(f"{len(mapa)} encontrados: {', '.join(sorted(mapa))}")
    return mapa


def copiar(origem: Path, fonte: str, nome: str) -> Path:
    bronze = BRONZE / fonte
    bronze.mkdir(parents=True, exist_ok=True)
    hoje = date.today().strftime("%Y%m%d")
    destino = bronze / f"{nome}_{hoje}.csv"
    shutil.copy2(origem, destino)
    return destino


def registrar(dataset: str, origem: Path, destino: Path, fonte: str) -> Path:
    info = {
        "fonte": dataset,
        "arquivo_origem": origem.name,
        "arquivo_bronze": destino.name,
        "bytes": destino.stat().st_size,
        "extraido_em": datetime.now().isoformat(timespec="seconds"),
    }
    caminho = BRONZE / fonte / "proveniencia.jsonl"
    with caminho.open("a", encoding="utf-8") as f:
        f.write(json.dumps(info, ensure_ascii=False) + "\n")
    return caminho


def main():
    for fonte, dataset in FONTES.items():
        print(f"\n=== {fonte} ===")
        cache = baixar(dataset)
        for nome, origem in sorted(localizar(cache).items()):
            destino = copiar(origem, fonte, nome)
            registrar(dataset, origem, destino, fonte)
            print(f"  {destino.name:40} {destino.stat().st_size / 1e6:6.1f} MB")


if __name__ == "__main__":
    main()