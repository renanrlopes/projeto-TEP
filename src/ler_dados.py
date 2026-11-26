"""
Conferencia de estrutura da tabela de pedidos: o arquivo tem o formato previsto?
O conteudo dos valores e assunto de explorar.py
"""

import config
import limpeza

PASTA = config.BRONZE_OLIST
PADRAO = "orders_2*.csv"

ESPERADAS = [
    "order_id", "customer_id", "order_status", "order_purchase_timestamp",
    "order_approved_at", "order_delivered_carrier_date",
    "order_delivered_customer_date", "order_estimated_delivery_date",
]


def carregar():
    df, _ = limpeza.carregar(PASTA, PADRAO)
    return df


def conferir_estrutura(df):
    print(df.shape)
    print(df.dtypes)
    # As aspas sao de proposito: revelam espacos que nao se veriam de outro jeito.
    for coluna in df.columns:
        print(f'"{coluna}"')
    faltando = [c for c in ESPERADAS if c not in df.columns]
    print("Nao encontradas:", faltando)


if __name__ == "__main__":
    conferir_estrutura(carregar())
