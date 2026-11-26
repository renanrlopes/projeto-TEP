"""
Camada bronze: copia os CSVs do Kaggle como vieram, com a data no nome.

Nada aqui altera ou apaga um arquivo da bronze: cada extracao grava
arquivos novos e uma linha nova em proveniencia.jsonl.

Como executar, a partir da raiz do projeto:
    python src/pipeline.py ingestao     (ou o pipeline inteiro)
"""

import json
import logging
import shutil
from datetime import date, datetime
from pathlib import Path

from dotenv import load_dotenv

from config import BRONZE, FONTES_KAGGLE, RAIZ

# O token fica no .env, fora do Git. Precisa estar carregado antes do
# import do kagglehub, que le a variavel de ambiente ao ser importado.
load_dotenv(RAIZ / ".env")

import kagglehub  # noqa: E402

log = logging.getLogger(__name__)


def baixar(dataset: str) -> Path:
    cache = Path(kagglehub.dataset_download(dataset))
    log.info('baixado em: %s', cache)
    return cache


def localizar(pasta: Path) -> dict[str, Path]:
    arquivos = sorted(p for p in pasta.iterdir() if p.suffix.lower() == ".csv")
    if not arquivos:
        raise FileNotFoundError(f"nenhum CSV em {pasta}")

    mapa = {}
    for a in arquivos:
        nome = a.stem.lower().replace("olist_", "").replace("_dataset", "")
        mapa[nome] = a

    log.info(f"{len(mapa)} encontrados: {', '.join(sorted(mapa))}")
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
        "versao_fonte": origem.parent.name,     # o kagglehub guarda em .../versions/N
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
    for fonte, dataset in FONTES_KAGGLE.items():
        log.info("=== %s ===", fonte)
        cache = baixar(dataset)
        for nome, origem in sorted(localizar(cache).items()):
            destino = copiar(origem, fonte, nome)
            registrar(dataset, origem, destino, fonte)
            log.info(f"  {destino.name:40} {destino.stat().st_size / 1e6:6.1f} MB")


if __name__ == "__main__":
    import config

    config.configurar_log()
    main()