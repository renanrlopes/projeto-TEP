from pathlib import Path
import pandas as pd

CAMINHO = Path("dados/bronze/VRA_202512.csv")

df = pd.read_csv(CAMINHO)

print(df.shape)