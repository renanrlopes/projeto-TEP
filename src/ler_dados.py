from pathlib import Path
import pandas as pd

CAMINHO = Path("dados/bronze/olist/orders_20260910.csv")

df = pd.read_csv(CAMINHO)

print(df.shape)
