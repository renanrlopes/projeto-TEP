"""
Painel da camada Ouro. So tela e formatacao: nenhuma linha de SQL.

Como executar, a partir da raiz do projeto, com o pipeline ja rodado:
    streamlit run dashboard/painel.py
"""

import altair as alt
import streamlit as st

import consultas

st.set_page_config(page_title="Atraso e nota no e-commerce", page_icon="📦", layout="wide")

AZUL = "#3B6EA8"
LARANJA = "#D96F2C"


def br(valor, casas=1):
    """Numero no padrao brasileiro. Formatar e assunto de tela, por isso
    mora aqui e nao em consultas.py."""
    if valor is None or valor != valor:      # None ou NaN
        return "sem dado"
    texto = f"{valor:,.{casas}f}"
    return texto.replace(",", "@").replace(".", ",").replace("@", ".")


def barras(dados, categoria, titulo_eixo):
    """Barras deitadas, na ordem em que a consulta devolveu (sort=None), e
    nao em ordem alfabetica: 'muito perto' tem de vir antes de 'perto'.
    Deitadas porque o rotulo fica inteiro no eixo, mesmo em tela estreita."""
    base = alt.Chart(dados).encode(
        y=alt.Y(f"{categoria}:N", sort=None, title=titulo_eixo, axis=alt.Axis(labelLimit=200)),
        x=alt.X("pct_atraso:Q", title="% de pedidos atrasados"),
        tooltip=[categoria, "pedidos", "pct_atraso", "nota"],
    )
    rotulo = base.mark_text(align="left", dx=4, color="#8A94A3").encode(text=alt.Text("pct_atraso:Q", format=".1f"))
    return (base.mark_bar(color=AZUL) + rotulo).properties(height=220)


# ------------------------------------------------------------ abertura
st.title("Atraso e nota no e-commerce brasileiro")
st.caption(
    "O que mais explica o atraso na entrega e a nota do cliente: a distância, "
    "a categoria do produto ou o município de destino?"
)

if not consultas.banco_existe():
    st.error("Banco não encontrado.\n\nRode o pipeline antes:  python src/pipeline.py")
    st.stop()

# ------------------------------------------------------------- filtros
with st.sidebar:
    st.header("Filtros")
    escolha = st.selectbox("UF do cliente", ["Todas"] + consultas.ufs())
    uf = None if escolha == "Todas" else escolha
    meses = consultas.meses()
    # Os meses das pontas têm poucos pedidos: o padrão começa e termina
    # onde a série já é contínua.
    padrao = ("2017-01" if "2017-01" in meses else meses[0],
              "2018-08" if "2018-08" in meses else meses[-1])
    de, ate = st.select_slider("Mês da compra", options=meses, value=padrao)
    st.divider()
    st.caption("Os filtros entram na consulta como parâmetro, e não como texto concatenado.")

r = consultas.resumo(uf, de, ate)
if not r["entregues"]:
    st.warning("Nenhum pedido entregue para esse filtro.")
    st.stop()

# -------------------------------------------------------------- cartoes
c1, c2, c3, c4 = st.columns(4)
c1.metric("Pedidos entregues", br(r["entregues"], 0))
c2.metric("Chegaram atrasados", br(r["pct_atraso"]) + "%")
c3.metric("Nota média", br(r["nota"], 2))
c4.metric(
    "Nota se atrasa",
    br(r["nota_atrasado"], 2),
    delta=br(r["nota_atrasado"] - r["nota_no_prazo"], 2),
    help=f"No prazo, a nota média é {br(r['nota_no_prazo'], 2)}.",
)

st.divider()

# ------------------------------------------------- as tres explicacoes
esq, dir_ = st.columns(2)
with esq:
    st.subheader("1. Distância entre vendedor e comprador")
    dist = consultas.por_faixa_distancia(uf, de, ate)
    st.altair_chart(barras(dist, "faixa_distancia", "faixa de distância (quartis)"),
                    width="stretch")
    if not dist.empty:
        st.caption(
            "Faixas: " + "; ".join(
                f"{f} até {br(a, 0)} km" for f, a in zip(dist["faixa_distancia"], dist["ate_km"]))
        )

with dir_:
    st.subheader("3. Porte do município de destino")
    porte = consultas.por_porte(uf, de, ate)
    st.altair_chart(barras(porte, "porte", "porte (quartis da população)"),
                    width="stretch")
    st.caption("Distrito sem cadastro: cliente de um distrito que não aparece na base de municípios.")

st.subheader("2. Categoria do produto")
minimo = st.slider("Mostrar categorias com pelo menos este número de pedidos", 50, 2000, 300, step=50)
cat = consultas.por_categoria(uf, de, ate, minimo)
st.dataframe(
    cat,
    hide_index=True,
    width="stretch",
    column_config={
        "categoria": st.column_config.TextColumn("Categoria"),
        "pedidos": st.column_config.NumberColumn("Pedidos", format="%d"),
        "pct_atraso": st.column_config.ProgressColumn(
            "% atrasados", format="%.1f%%", min_value=0,
            max_value=float(max(cat["pct_atraso"].max(), 1)) if not cat.empty else 100.0),
        "nota": st.column_config.NumberColumn("Nota média", format="%.2f"),
    },
)

st.divider()

# ---------------------------------------------------------------- tempo
st.subheader("Atraso mês a mês")
serie = consultas.serie_mensal(uf, de, ate)
st.line_chart(serie, x="mes_compra", y="pct_atraso", color=LARANJA, height=260)

# ------------------------------------------------------------- origem
# Todo número apresentado a alguém deveria dizer de onde veio.
info = consultas.ultima_construcao()
quando = f" Camada Ouro construída em {info['construido_em'].replace('T', ' ')}." if info else ""
st.caption(
    "Fonte: Olist, Brazilian E-Commerce, e Brazil Cities (Kaggle), tratados pelo pipeline "
    "da disciplina. Medidas por pedido contam pedidos distintos; a fato está no grão de item."
    + quando
)
