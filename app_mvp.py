"""
================================================================================
PROJETO DE BUSINESS INTELLIGENCE - ENTREGA PARCIAL (MVP INICIAL - CICLO 1)
EMPRESA: Grão Nobre Cafés Especiais D2C
TECNOLOGIAS: Python, Streamlit, Pandas, Plotly Express
================================================================================
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

# -----------------------------------------------------------------------------
# 1. CONFIGURAÇÃO DA PÁGINA (STREAMLIT)
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="Grão Nobre BI - MVP Inicial",
    page_icon="☕",
    layout="wide",
    initial_sidebar_state="expanded"
)

# -----------------------------------------------------------------------------
# 2. CARREGAMENTO E CACHE DOS DADOS TRATADOS
# -----------------------------------------------------------------------------
@st.cache_data
def carregar_dados():
    """
    Carrega a base de dados tratada e devidamente higienizada.
    O decorador @st.cache_data otimiza a performance evitando releituras de disco.
    """
    df = pd.read_csv("dados_vendas_cafes_tratado.csv")
    df["data_pedido"] = pd.to_datetime(df["data_pedido"])
    return df

try:
    df_raw = carregar_dados()
except FileNotFoundError:
    st.error("Arquivo 'dados_vendas_cafes_tratado.csv' não encontrado. Execute 'tratar_dados.py' primeiro.")
    st.stop()

# -----------------------------------------------------------------------------
# 3. BARRA LATERAL (SIDEBAR) - FILTROS DINÂMICOS
# -----------------------------------------------------------------------------
st.sidebar.image(
    "https://images.unsplash.com/photo-1495474472287-4d71bcdd2085?auto=format&fit=crop&w=300&q=80",
    use_container_width=True
)
st.sidebar.title("☕ Grão Nobre BI")
st.sidebar.markdown("**Painel Executivo de Vendas** *(Versão MVP - Parcial)*")
st.sidebar.markdown("---")

st.sidebar.subheader("🔍 Filtros de Segmentação")

# Filtro 1: Região Geográfica
todas_regioes = sorted(df_raw["cliente_regiao"].unique())
regioes_selecionadas = st.sidebar.multiselect(
    "Região de Destino:",
    options=todas_regioes,
    default=todas_regioes,
    help="Selecione uma ou mais macrorregiões brasileiras."
)

# Filtro 2: Canal de Aquisição
todos_canais = sorted(df_raw["canal_aquisicao"].unique())
canais_selecionados = st.sidebar.multiselect(
    "Canal de Aquisição:",
    options=todos_canais,
    default=todos_canais,
    help="Filtre pela origem do tráfego do pedido."
)

# Filtro 3: Categoria de Produto
todas_categorias = sorted(df_raw["categoria_produto"].unique())
categorias_selecionadas = st.sidebar.multiselect(
    "Categoria de Produto:",
    options=todas_categorias,
    default=todas_categorias,
    help="Filtre pelos departamentos de produtos da loja."
)

# Filtro 4: Status do Pedido
todos_status = sorted(df_raw["status_pedido"].unique())
status_selecionados = st.sidebar.multiselect(
    "Status do Pedido:",
    options=todos_status,
    default=todos_status,
    help="Filtre pelo estágio de cumprimento da compra."
)

st.sidebar.markdown("---")
st.sidebar.info("💡 **Dica de Avaliação:** Altere os filtros para observar a sincronização reativa e imediata dos KPIs e gráficos.")

# -----------------------------------------------------------------------------
# 4. APLICAÇÃO DOS FILTROS (REATIVIDADE)
# -----------------------------------------------------------------------------
df_filtrado = df_raw[
    (df_raw["cliente_regiao"].isin(regioes_selecionadas)) &
    (df_raw["canal_aquisicao"].isin(canais_selecionados)) &
    (df_raw["categoria_produto"].isin(categorias_selecionadas)) &
    (df_raw["status_pedido"].isin(status_selecionados))
]

# Tratamento para seleção vazia
if df_filtrado.empty:
    st.warning("⚠️ Nenhum registro encontrado para a combinação de filtros selecionada. Por favor, ajuste os filtros na barra lateral.")
    st.stop()

# -----------------------------------------------------------------------------
# 5. CABEÇALHO DO DASHBOARD
# -----------------------------------------------------------------------------
st.title("☕ Dashboard Executivo de Vendas & Rentabilidade")
st.markdown(
    f"Visualizando **{len(df_filtrado):,}** transações no período analisado "
    f"(de *{df_filtrado['data_pedido'].min().strftime('%d/%m/%Y')}* a *{df_filtrado['data_pedido'].max().strftime('%d/%m/%Y')}*)."
)
st.markdown("---")

# -----------------------------------------------------------------------------
# 6. CÁLCULO DOS KPIS E MÉTRICAS DO MVP
# -----------------------------------------------------------------------------
fat_liquido_total = df_filtrado["faturamento_liquido"].sum()
total_pedidos = len(df_filtrado)
ticket_medio = fat_liquido_total / total_pedidos if total_pedidos > 0 else 0.0

lucro_bruto_total = df_filtrado["lucro_bruto"].sum()
margem_bruta_ponderada = (lucro_bruto_total / fat_liquido_total * 100) if fat_liquido_total > 0 else 0.0

pedidos_entregues = len(df_filtrado[df_filtrado["status_pedido"] == "Entregue"])
taxa_conclusao = (pedidos_entregues / total_pedidos * 100) if total_pedidos > 0 else 0.0

# -----------------------------------------------------------------------------
# 7. EXIBIÇÃO DOS CARTÕES DE KPIS (DESTAQUE VISUAL)
# -----------------------------------------------------------------------------
kpi_col1, kpi_col2, kpi_col3, kpi_col4 = st.columns(4)

with kpi_col1:
    st.metric(
        label="💰 Faturamento Líquido",
        value=f"R$ {fat_liquido_total:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."),
        delta=f"{total_pedidos:,} pedidos".replace(",", ".")
    )

with kpi_col2:
    st.metric(
        label="🎫 Tíquete Médio",
        value=f"R$ {ticket_medio:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."),
        delta="por transação"
    )

with kpi_col3:
    st.metric(
        label="📈 Lucro Bruto (Margem)",
        value=f"R$ {lucro_bruto_total:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."),
        delta=f"{margem_bruta_ponderada:.1f}% margem real"
    )

with kpi_col4:
    st.metric(
        label="📦 Taxa de Conclusão",
        value=f"{taxa_conclusao:.1f}%",
        delta=f"{pedidos_entregues} entregues"
    )

st.markdown("---")

# -----------------------------------------------------------------------------
# 8. VISUALIZAÇÕES GRÁFICAS DO MVP
# -----------------------------------------------------------------------------
col_graf1, col_graf2 = st.columns([1.2, 1])

# --- GRÁFICO 1: EVOLUÇÃO TEMPORAL DO FATURAMENTO (MÊS A MÊS) ---
with col_graf1:
    st.subheader("📅 Evolução Mensal do Faturamento Líquido")
    
    # Agrupamento cronológico ordenado
    df_temporal = (
        df_filtrado.groupby(["ano_mes", "mes_num", "mes_nome"])["faturamento_liquido"]
        .sum()
        .reset_index()
        .sort_values(by=["ano_mes"])
    )
    
    fig_temporal = go.Figure()
    
    # Linha e área de preenchimento
    fig_temporal.add_trace(go.Scatter(
        x=df_temporal["ano_mes"],
        y=df_temporal["faturamento_liquido"],
        mode="lines+markers+text",
        name="Faturamento Líquido",
        text=[f"R$ {v/1000:.1f}k" for v in df_temporal["faturamento_liquido"]],
        textposition="top center",
        line=dict(color="#8B4513", width=3),
        marker=dict(size=8, color="#D2691E"),
        hovertemplate="<b>Mês:</b> %{x}<br><b>Faturamento:</b> R$ %{y:,.2f}<extra></extra>"
    ))
    
    fig_temporal.update_layout(
        margin=dict(l=20, r=20, t=30, b=20),
        xaxis_title="Mês da Venda",
        yaxis_title="Faturamento Líquido (R$)",
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        yaxis=dict(gridcolor="#ECEFF1")
    )
    st.plotly_chart(fig_temporal, use_container_width=True)

# --- GRÁFICO 2: COMPARATIVO FATURAMENTO vs LUCRO POR CATEGORIA ---
with col_graf2:
    st.subheader("☕ Rentabilidade por Categoria")
    
    df_cat = (
        df_filtrado.groupby("categoria_produto")[["faturamento_liquido", "lucro_bruto"]]
        .sum()
        .reset_index()
        .sort_values(by="faturamento_liquido", ascending=True)
    )
    
    fig_cat = go.Figure()
    
    fig_cat.add_trace(go.Bar(
        y=df_cat["categoria_produto"],
        x=df_cat["faturamento_liquido"],
        name="Faturamento Líquido",
        orientation="h",
        marker=dict(color="#A0522D"),
        hovertemplate="<b>Categoria:</b> %{y}<br><b>Faturamento:</b> R$ %{x:,.2f}<extra></extra>"
    ))
    
    fig_cat.add_trace(go.Bar(
        y=df_cat["categoria_produto"],
        x=df_cat["lucro_bruto"],
        name="Lucro Bruto",
        orientation="h",
        marker=dict(color="#2E8B57"),
        hovertemplate="<b>Categoria:</b> %{y}<br><b>Lucro:</b> R$ %{x:,.2f}<extra></extra>"
    ))
    
    fig_cat.update_layout(
        barmode="group",
        margin=dict(l=20, r=20, t=30, b=20),
        xaxis_title="Valor em Reais (R$)",
        yaxis_title="",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(gridcolor="#ECEFF1")
    )
    st.plotly_chart(fig_cat, use_container_width=True)

st.markdown("---")

# -----------------------------------------------------------------------------
# 9. TABELA DETALHADA E INTERATIVA (AUDITORIA DOS DADOS FILTRADOS)
# -----------------------------------------------------------------------------
st.subheader("📋 Auditoria de Pedidos Filtrados")
with st.expander("Clique para visualizar os registros individuais detalhados", expanded=True):
    colunas_exibicao = [
        "id_pedido", "data_pedido", "cliente_regiao", "cliente_uf",
        "canal_aquisicao", "categoria_produto", "nome_produto",
        "quantidade", "faturamento_liquido", "lucro_bruto", "status_pedido"
    ]
    
    df_exibicao = df_filtrado[colunas_exibicao].copy()
    df_exibicao["data_pedido"] = df_exibicao["data_pedido"].dt.strftime("%d/%m/%Y")
    
    st.dataframe(
        df_exibicao.rename(columns={
            "id_pedido": "ID Pedido",
            "data_pedido": "Data",
            "cliente_regiao": "Região",
            "cliente_uf": "UF",
            "canal_aquisicao": "Canal",
            "categoria_produto": "Categoria",
            "nome_produto": "Produto",
            "quantidade": "Qtd",
            "faturamento_liquido": "Faturamento (R$)",
            "lucro_bruto": "Lucro (R$)",
            "status_pedido": "Status"
        }),
        use_container_width=True,
        hide_index=True
    )

# -----------------------------------------------------------------------------
# 10. RODAPÉ INFORMATIVO DO MVP
# -----------------------------------------------------------------------------
st.caption(
    "📌 **Entrega Parcial (MVP) - Disciplina de Business Intelligence** | "
    "Desenvolvido com Python, Streamlit e Plotly. Versão 1.0 (Ciclo I)."
)
