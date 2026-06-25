import streamlit as st
import pandas as pd
import plotly.express as px
from snowflake.snowpark import Session

# Configuração da página
st.set_page_config(
    page_title="Dashboard COVID-19",
    layout="wide"
)

st.title("Dashboard COVID-19")
st.sidebar.title("Menu")

# Função para conectar no Snowflake usando as credenciais do seu secrets.toml
def criar_sessao_snowflake():
    return Session.builder.configs(st.secrets["snowflake"]).create()

# ==========================================
# PARTE 1: BOTÃO DE CARREGAR DADOS NA NUVEM
# ==========================================
if st.sidebar.button("Carregar Dados"):
    st.write("Baixando dados da internet e enviando para o Snowflake...")

    # 1. Baixa os dados exatamente como você fez
    url = "https://raw.githubusercontent.com/owid/covid-19-data/master/public/data/owid-covid-data.csv"
    
    # Lendo apenas as colunas solicitadas na atividade para não estourar a memória
    colunas = ["location", "date", "new_cases", "total_deaths", "people_vaccinated", "population"]
    df = pd.read_csv(url, usecols=colunas)

    # 2. Filtra os países e datas escolhidos por você
    paises = ["Brazil", "United States", "India", "Germany", "Japan", "South Africa"]
    df = df[df["location"].isin(paises)]
    df = df[df["date"] >= "2021-01-01"]
    
    # Preenche campos vazios com zero e garante formato de texto para a data
    df = df.fillna(0)
    df["date"] = df["date"].astype(str)
    
    # REGRA DO SNOWFLAKE: Colunas precisam ser maiúsculas
    df.columns = [col.upper() for col in df.columns]

    try:
        # 3. Conecta no Snowflake e cria a tabela fisicamente
        session = criar_sessao_snowflake()
        
        session.sql("CREATE DATABASE IF NOT EXISTS COVID_DB").collect()
        session.sql("USE DATABASE COVID_DB").collect()
        session.sql("CREATE SCHEMA IF NOT EXISTS COVID_DB.PUBLIC").collect()
        session.sql("USE SCHEMA COVID_DB.PUBLIC").collect()
        
        # Envia os dados salvando por cima (overwrite) e criando se não existir (auto_create)
        session.write_pandas(
            df=df, 
            table_name="TB_COVID", 
            database="COVID_DB",
            schema="PUBLIC",
            overwrite=True, 
            auto_create_table=True
        )
        session.close()
        
        st.success("Dados carregados com sucesso no Snowflake!")
        st.rerun() # Atualiza a tela para os gráficos aparecerem
        
    except Exception as e:
        st.error(f"Erro ao conectar ou gravar no Snowflake: {e}")

# ==========================================
# PARTE 2: MOSTRAR OS GRÁFICOS DO SNOWFLAKE
# ==========================================
try:
    # O Python vai TENTAR ler a tabela do banco de dados na nuvem
    session = criar_sessao_snowflake()
    df_snowflake = session.table("TB_COVID").to_pandas()
    session.close()
    
    # Converte a coluna de data de volta para formato de data real para o gráfico
    df_snowflake["DATE"] = pd.to_datetime(df_snowflake["DATE"])
    
    st.markdown("---")
    st.subheader("📊 Visualização dos Dados Armazenados no Snowflake")
    
    # Criando abas para organizar as 4 visualizações exigidas pelo professor
    aba1, aba2, aba3, aba4 = st.tabs([
        "📈 Evolução Temporal", 
        "🌍 Total por País", 
        "💀 Casos vs Mortes", 
        "📋 Tabela de Dados"
    ])
    
    with aba1:
        st.subheader("1. Evolução Temporal de Novos Casos")
        fig1 = px.line(df_snowflake, x="DATE", y="NEW_CASES", color="LOCATION",
                       labels={"DATE": "Data", "NEW_CASES": "Novos Casos", "LOCATION": "País"})
        st.plotly_chart(fig1, use_container_width=True)
        
    with aba2:
        st.subheader("2. Total de Novos Casos Acumulados no Período")
        df_barras = df_snowflake.groupby("LOCATION")["NEW_CASES"].sum().reset_index()
        fig2 = px.bar(df_barras, x="LOCATION", y="NEW_CASES", color="LOCATION",
                      labels={"LOCATION": "País", "NEW_CASES": "Total de Casos"})
        st.plotly_chart(fig2, use_container_width=True)
        
    with aba3:
        st.subheader("3. Dispersão: Novos Casos vs. Total de Óbitos")
        fig3 = px.scatter(df_snowflake, x="NEW_CASES", y="TOTAL_DEATHS", color="LOCATION",
                          labels={"NEW_CASES": "Novos Casos Diários", "TOTAL_DEATHS": "Óbitos Acumulados"})
        st.plotly_chart(fig3, use_container_width=True)
        
    with aba4:
        st.subheader("4. Dados Brutos vindos do Snowflake")
        st.write(f"Quantidade total de registros no banco: {len(df_snowflake)}")
        st.dataframe(df_snowflake)

except Exception:
    # Se a tabela ainda não existir no Snowflake (primeira vez rodando), 
    # ele ignora o erro e mostra essa mensagem amigável em vez de quebrar a tela.
    st.info("👋 O banco de dados está pronto! Clique no botão 'Carregar Dados' no menu lateral para fazer a primeira carga de dados para a nuvem.")