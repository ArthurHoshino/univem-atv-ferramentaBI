"""
================================================================================
PROJETO DE BUSINESS INTELLIGENCE - CICLO II (PRODUTO FINAL CONSOLIDADO)
EMPRESA: Grão Nobre Cafés Especiais D2C
VERSÃO: 3.0 (Arquitetura Desacoplada: Hub -> Estúdio ETL & IA -> Dashboard BI)
TECNOLOGIAS: Python 3.12, Streamlit, SQLite (Star Schema), Plotly
ARQUIVO: app_final.py (Entrypoint único com roteamento via st.navigation)
================================================================================
"""

import streamlit as st

from etl_core.publicacao import DW_OFICIAL_ID

st.set_page_config(
    page_title="Grão Nobre BI — Plataforma Analítica Modular",
    page_icon="☕",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Estilização visual compartilhada entre as rotas
st.markdown(
    """
<style>
    .main-title {
        font-size: 2.05rem;
        font-weight: 700;
        color: #3E2723;
        margin-bottom: 2px;
    }
    .sub-title {
        font-size: 1.02rem;
        color: #5D4037;
        margin-bottom: 12px;
    }
    .metric-card {
        background-color: #FAFAFA;
        border-left: 5px solid #6D4C41;
        padding: 12px 16px;
        border-radius: 6px;
        box-shadow: 0 1px 3px rgba(0,0,0,0.08);
    }
    .insight-box {
        background-color: #F5F5F5;
        border-left: 5px solid #2E7D32;
        padding: 14px 18px;
        border-radius: 6px;
        margin-bottom: 12px;
    }
</style>
""",
    unsafe_allow_html=True,
)

if "dashboard_ativo_id" not in st.session_state:
    st.session_state.dashboard_ativo_id = DW_OFICIAL_ID

pages = [
    st.Page(
        "pages_bi/home.py",
        title="Início & Dashboards",
        icon="🏠",
        url_path="inicio",
        default=True,
    ),
    st.Page(
        "pages_bi/etl_studio.py",
        title="Estúdio de ETL & Copilot IA",
        icon="🧪",
        url_path="etl",
    ),
    st.Page(
        "pages_bi/dashboard.py",
        title="Dashboard Executivo",
        icon="📊",
        url_path="dashboard",
    ),
]

pg = st.navigation(pages, position="sidebar")
pg.run()
