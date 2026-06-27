import streamlit as st
import pandas as pd
import plotly.express as px
from snowflake.snowpark import Session
from datetime import datetime

# ─────────────────────────────────────────
# CONFIGURAÇÃO DA PÁGINA
# ─────────────────────────────────────────
st.set_page_config(
    page_title="Dashboard COVID-19 | UNICAMP",
    page_icon="🦠",
    layout="wide"
)

# ─────────────────────────────────────────
# CONSTANTES
# ─────────────────────────────────────────
URL_CSV = "https://raw.githubusercontent.com/owid/covid-19-data/master/public/data/owid-covid-data.csv"
PAISES_PADRAO = ['Brazil', 'United States', 'India', 'Germany', 'South Africa', 'Japan']

DATABASE  = "COVID_DB"
SCHEMA    = "PUBLIC"
TABELA    = "TB_COVID"

# ─────────────────────────────────────────
# CONEXÃO (igual ao seu código anterior)
# ─────────────────────────────────────────
def criar_sessao_snowflake():
    return Session.builder.configs(st.secrets["snowflake"]).create()

# ─────────────────────────────────────────
# SIDEBAR
# ─────────────────────────────────────────
st.sidebar.title("⚙️ Controles")
st.sidebar.markdown("---")

# ── Botão 1: Carregar dados no Snowflake ─
if st.sidebar.button("☁️ Carregar Dados no Snowflake"):
    with st.spinner("Baixando CSV e enviando ao Snowflake..."):
        try:
            # 1. Baixar apenas as colunas necessárias (igual ao seu código anterior)
            colunas = ["location", "date", "new_cases", "total_deaths",
                       "people_vaccinated", "population", "total_cases"]
            df = pd.read_csv(URL_CSV, usecols=colunas)

            # 2. Filtrar países e período
            df = df[df["location"].isin(PAISES_PADRAO)]
            df = df[df["date"] >= "2021-01-01"]

            # 3. Preencher vazios e garantir formato de data como texto
            df = df.fillna(0)
            df["date"] = df["date"].astype(str)

            # 4. Maiúsculas (exigência do Snowflake)
            df.columns = [c.upper() for c in df.columns]

            # 5. Conectar e gravar (igual ao seu código anterior)
            session = criar_sessao_snowflake()
            session.sql(f"CREATE DATABASE IF NOT EXISTS {DATABASE}").collect()
            session.sql(f"USE DATABASE {DATABASE}").collect()
            session.sql(f"CREATE SCHEMA IF NOT EXISTS {DATABASE}.{SCHEMA}").collect()
            session.sql(f"USE SCHEMA {DATABASE}.{SCHEMA}").collect()

            session.write_pandas(
                df=df,
                table_name=TABELA,
                database=DATABASE,
                schema=SCHEMA,
                overwrite=True,
                auto_create_table=True
            )
            session.close()

            st.sidebar.success(f"✅ {len(df):,} linhas carregadas com sucesso!")
        except Exception as e:
            st.sidebar.error(f"❌ Erro: {e}")

st.sidebar.markdown("---")

# ── Botão 2: Carregar dashboard ──────────
if st.sidebar.button("📊 Carregar Dashboard"):
    with st.spinner("Lendo dados do Snowflake..."):
        try:
            session = criar_sessao_snowflake()
            session.sql(f"USE DATABASE {DATABASE}").collect()
            session.sql(f"USE SCHEMA {SCHEMA}").collect()
            df = session.table(TABELA).to_pandas()
            session.close()

            df.columns = [c.lower() for c in df.columns]
            df["date"] = pd.to_datetime(df["date"])

            st.session_state["df"] = df
            st.sidebar.success("✅ Dashboard carregado!")
        except Exception as e:
            st.sidebar.error(f"❌ Erro: {e}")

# ─────────────────────────────────────────
# CONTEÚDO PRINCIPAL
# ─────────────────────────────────────────
st.title("🦠 Dashboard COVID-19 — Our World in Data")
st.markdown("Dados públicos da [Our World in Data (OWID)](https://ourworldindata.org/coronavirus) · Disciplina Ciência de Dados · UNICAMP")

if "df" not in st.session_state:
    st.info("👈 Use a barra lateral: primeiro **☁️ Carregar Dados no Snowflake** (só na primeira vez), depois **📊 Carregar Dashboard**.")
    st.stop()

df = st.session_state["df"].copy()

# ─────────────────────────────────────────
# FILTROS INTERATIVOS
# ─────────────────────────────────────────
st.markdown("### 🔍 Filtros")
col_f1, col_f2 = st.columns(2)

with col_f1:
    paises_disponiveis = sorted(df["location"].unique().tolist())
    paises_sel = st.multiselect(
        "Selecione os países:",
        options=paises_disponiveis,
        default=paises_disponiveis
    )

with col_f2:
    data_min = df["date"].min().date()
    data_max = df["date"].max().date()
    periodo = st.slider(
        "Período de análise:",
        min_value=data_min,
        max_value=data_max,
        value=(data_min, data_max),
        format="YYYY-MM-DD"
    )

# Aplicar filtros
df_view = df[
    (df["location"].isin(paises_sel)) &
    (df["date"] >= pd.to_datetime(periodo[0])) &
    (df["date"] <= pd.to_datetime(periodo[1]))
].copy()

st.markdown("---")

# ─────────────────────────────────────────
# KPIs
# ─────────────────────────────────────────
st.markdown("### 📈 Indicadores Gerais")

# Para colunas acumuladas (total_cases, total_deaths, people_vaccinated),
# usamos o MÁXIMO para evitar problema de dias com valor 0 no final do dataset.
df_ultimo = df_view.groupby("location").agg(
    date=("date", "max"),
    total_cases=("total_cases", "max"),
    total_deaths=("total_deaths", "max"),
    people_vaccinated=("people_vaccinated", "max"),
    population=("population", "max"),
    new_cases=("new_cases", "sum"),
).reset_index()

total_casos   = df_ultimo["total_cases"].sum()
total_obitos  = df_ultimo["total_deaths"].sum()
total_paises  = df_view["location"].nunique()
total_vacinas = df_ultimo["people_vaccinated"].sum()

k1, k2, k3, k4 = st.columns(4)
k1.metric("🧪 Total de Casos",    f"{total_casos:,.0f}")
k2.metric("💀 Total de Óbitos",   f"{total_obitos:,.0f}")
k3.metric("🌍 Países Analisados", f"{total_paises}")
k4.metric("💉 Vacinados (1 dose)", f"{total_vacinas:,.0f}")

st.markdown("---")

# ─────────────────────────────────────────
# ABAS COM VISUALIZAÇÕES
# ─────────────────────────────────────────
aba1, aba2, aba3, aba4, aba5, aba6 = st.tabs([
    "📈 Casos Novos",
    "📊 Total de Óbitos",
    "🥧 Vacinação",
    "🔵 Dispersão",
    "🗂️ Dados Brutos",
    "🔎 Query SQL"
])

with aba1:
    st.subheader("Evolução de Novos Casos por País")
    fig1 = px.line(
        df_view.sort_values("date"),
        x="date", y="new_cases", color="location",
        title="Novos Casos Confirmados ao Longo do Tempo",
        labels={"date": "Data", "new_cases": "Novos Casos", "location": "País"},
        template="plotly_white"
    )
    fig1.update_traces(line_width=2)
    st.plotly_chart(fig1, use_container_width=True)

with aba2:
    st.subheader("Comparação do Total de Óbitos por País")
    fig2 = px.bar(
        df_ultimo.sort_values("total_deaths", ascending=False),
        x="location", y="total_deaths", color="location",
        title="Total de Óbitos Acumulados por País (data mais recente)",
        labels={"location": "País", "total_deaths": "Total de Óbitos"},
        template="plotly_white", text_auto=True
    )
    fig2.update_layout(showlegend=False)
    st.plotly_chart(fig2, use_container_width=True)

with aba3:
    st.subheader("Proporção de Pessoas Vacinadas (1 dose) ao Longo do Tempo")
    df_vac = df_view[df_view["people_vaccinated"] > 0].copy()
    if df_vac.empty:
        st.warning("Sem dados de vacinação para o período/países selecionados.")
    else:
        df_vac["pct_vacinados"] = (df_vac["people_vaccinated"] / df_vac["population"]) * 100
        fig3 = px.line(
            df_vac.sort_values("date"),
            x="date", y="pct_vacinados", color="location",
            title="% da População Vacinada com ao Menos 1 Dose por País",
            labels={"date": "Data", "pct_vacinados": "% Vacinados (1 dose)", "location": "País"},
            template="plotly_white"
        )
        fig3.update_traces(line_width=2)
        fig3.update_layout(yaxis_ticksuffix="%", yaxis_range=[0, 100])
        st.plotly_chart(fig3, use_container_width=True)

with aba4:
    st.subheader("Relação entre População e Total de Casos")
    fig4 = px.scatter(
        df_ultimo,
        x="population", y="total_cases", color="location",
        hover_name="location",
        title="População × Total de Casos",
        labels={"population": "População", "total_cases": "Total de Casos", "location": "País"},
        template="plotly_white"
    )
    fig4.update_traces(marker=dict(size=18, opacity=0.85, line=dict(width=1, color="white")))
    fig4.update_layout(xaxis_tickformat=".2s", yaxis_tickformat=".2s")
    st.plotly_chart(fig4, use_container_width=True)

with aba5:
    st.subheader("Dados Brutos")
    st.markdown(f"Exibindo **{len(df_view):,}** registros com os filtros atuais.")
    st.dataframe(df_view.sort_values(["location", "date"]), use_container_width=True)
    csv_export = df_view.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="⬇️ Exportar CSV",
        data=csv_export,
        file_name=f"covid_dados_{datetime.today().strftime('%Y%m%d')}.csv",
        mime="text/csv"
    )

with aba6:
    st.subheader("🔎 Query SQL Personalizada no Snowflake")
    st.markdown("Digite uma consulta SQL e execute direto no banco Snowflake.")
    query_padrao = f"SELECT LOCATION, MAX(TOTAL_CASES) AS MAX_CASOS FROM {TABELA} GROUP BY LOCATION ORDER BY MAX_CASOS DESC"
    query_usuario = st.text_area("Sua consulta SQL:", value=query_padrao, height=120)

    if st.button("▶️ Executar Query"):
        with st.spinner("Executando no Snowflake..."):
            try:
                session = criar_sessao_snowflake()
                session.sql(f"USE DATABASE {DATABASE}").collect()
                session.sql(f"USE SCHEMA {SCHEMA}").collect()
                resultado = session.sql(query_usuario).to_pandas()
                session.close()
                st.success(f"✅ {len(resultado)} linhas retornadas.")
                st.dataframe(resultado, use_container_width=True)
            except Exception as e:
                st.error(f"❌ Erro na query: {e}")
