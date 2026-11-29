"""
Rota /dashboard: Dashboard Executivo BI
Ambiente 100% dedicado à visualização analítica do dashboard selecionado
(Data Warehouse Oficial ou qualquer base publicada pelo Estúdio de ETL).
Não contém upload de planilhas brutas, chat de IA ou construtor de regras.
"""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from etl_core.publicacao import (
    DW_OFICIAL_ID,
    carregar_dashboard_por_id,
    listar_dashboards_disponiveis,
)


def _fmt_brl(valor: float) -> str:
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _aplicar_filtro_categorico(df: pd.DataFrame, col: str, rotulo: str, rotulo_nulo: str = "Não Informado") -> pd.Series:
    """Renderiza multiselect dinâmico preservando registros nulos/órfãos como rótulo explícito."""
    serie = df[col].fillna(rotulo_nulo).astype(str)
    opcoes = sorted(serie.unique())
    selecionados = st.sidebar.multiselect(rotulo, options=opcoes, default=opcoes)
    return serie.isin(selecionados)


def _renderizar_visao_executiva(df_filtrado: pd.DataFrame):
    """Aba 1: Evolução Temporal & Variação MoM segura."""
    st.subheader("📅 Evolução Cronológica & Dinâmica de Crescimento")

    if "data_pedido" not in df_filtrado.columns or "faturamento_liquido" not in df_filtrado.columns:
        st.warning(
            "🚨 **Visualização indisponível:** A fonte selecionada não possui colunas de "
            "`data_pedido` e/ou `faturamento_liquido` válidas."
        )
        return

    df_tempo = df_filtrado.dropna(subset=["data_pedido", "faturamento_liquido"]).copy()
    if df_tempo.empty:
        st.info("Sem registros temporais válidos para o recorte atual.")
        return

    tem_lucro = "lucro_bruto" in df_tempo.columns and df_tempo["lucro_bruto"].notna().any()
    n_meses = df_tempo["ano_mes"].nunique() if "ano_mes" in df_tempo.columns else 0

    if n_meses <= 1:
        # Série diária quando todos os dados pertencem a um único mês (ex.: vendas_outubro.csv)
        df_tempo["periodo_dia"] = df_tempo["data_pedido"].dt.strftime("%Y-%m-%d")
        agg_dict = {
            "faturamento": ("faturamento_liquido", "sum"),
            "pedidos": ("id_pedido", "count") if "id_pedido" in df_tempo.columns else ("faturamento_liquido", "count"),
        }
        if tem_lucro:
            agg_dict["lucro"] = ("lucro_bruto", "sum")
        df_agg = df_tempo.groupby("periodo_dia").agg(**agg_dict).reset_index().sort_values("periodo_dia")

        fig = go.Figure()
        fig.add_trace(go.Bar(
            x=df_agg["periodo_dia"],
            y=df_agg["faturamento"],
            name="Faturamento Líquido (R$)",
            marker_color="#8D6E63",
        ))
        if tem_lucro:
            fig.add_trace(go.Scatter(
                x=df_agg["periodo_dia"],
                y=df_agg["lucro"],
                name="Lucro Bruto (R$)",
                mode="lines+markers",
                line=dict(color="#2E7D32", width=3),
            ))
        fig.update_layout(
            title="Evolução Diária no Período",
            xaxis_title="Data",
            yaxis_title="Reais (R$)",
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            yaxis=dict(gridcolor="#ECEFF1"),
        )
        st.plotly_chart(fig, use_container_width=True)
        return

    # Série mensal com MoM
    agg_dict = {
        "faturamento_mensal": ("faturamento_liquido", "sum"),
        "pedidos_mes": ("id_pedido", "count") if "id_pedido" in df_tempo.columns else ("faturamento_liquido", "count"),
    }
    if tem_lucro:
        agg_dict["lucro_mensal"] = ("lucro_bruto", "sum")

    df_temporal = (
        df_tempo.groupby("ano_mes")
        .agg(**agg_dict)
        .reset_index()
        .sort_values(by="ano_mes")
        .reset_index(drop=True)
    )
    df_temporal["fat_anterior"] = df_temporal["faturamento_mensal"].shift(1)
    df_temporal["crescimento_mom_pct"] = (
        (df_temporal["faturamento_mensal"] - df_temporal["fat_anterior"]) / df_temporal["fat_anterior"] * 100
    ).round(1)

    fig_temporal = go.Figure()
    fig_temporal.add_trace(go.Bar(
        x=df_temporal["ano_mes"],
        y=df_temporal["faturamento_mensal"],
        name="Faturamento Líquido (R$)",
        marker_color="#8D6E63",
        opacity=0.85,
        hovertemplate="<b>Mês:</b> %{x}<br><b>Faturamento:</b> R$ %{y:,.2f}<extra></extra>",
    ))
    if tem_lucro:
        fig_temporal.add_trace(go.Scatter(
            x=df_temporal["ano_mes"],
            y=df_temporal["lucro_mensal"],
            name="Lucro Bruto (R$)",
            mode="lines+markers",
            line=dict(color="#2E7D32", width=3),
            marker=dict(size=7, color="#1B5E20"),
            hovertemplate="<b>Mês:</b> %{x}<br><b>Lucro:</b> R$ %{y:,.2f}<extra></extra>",
        ))
    fig_temporal.update_layout(
        title="Faturamento Líquido" + (" vs Lucro Bruto" if tem_lucro else "") + " por Mês",
        xaxis_title="Mês da Operação",
        yaxis_title="Volume Financeiro (R$)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        yaxis=dict(gridcolor="#ECEFF1"),
        margin=dict(l=20, r=20, t=50, b=20),
    )
    st.plotly_chart(fig_temporal, use_container_width=True)

    st.caption("📈 **Variação Mês a Mês (MoM):**")
    # Grade em blocos de no máximo 6 colunas para evitar IndexError ou esmagamento visual
    for inicio in range(0, len(df_temporal), 6):
        bloco = df_temporal.iloc[inicio : inicio + 6]
        cols_mom = st.columns(len(bloco))
        for pos, (_, row) in enumerate(bloco.iterrows()):
            val_mom = row["crescimento_mom_pct"]
            with cols_mom[pos]:
                delta_txt = "Base" if pd.isna(val_mom) else f"{val_mom:+.1f}% MoM"
                st.metric(
                    label=str(row["ano_mes"]),
                    value=f"R$ {row['faturamento_mensal']/1000:.1f}k",
                    delta=delta_txt,
                )


def _renderizar_analise_multidimensional(df_filtrado: pd.DataFrame):
    """Aba 2: Gráficos multidimensionais adaptativos às colunas reais da fonte."""
    tem_fat = "faturamento_liquido" in df_filtrado.columns and df_filtrado["faturamento_liquido"].notna().any()
    if not tem_fat:
        st.warning("🚨 A fonte atual não possui coluna monetária (`faturamento_liquido`) para gráficos dimensionais.")
        return

    tem_lucro = "lucro_bruto" in df_filtrado.columns and df_filtrado["lucro_bruto"].notna().any()
    tem_frete = "subsidio_frete_loja" in df_filtrado.columns and df_filtrado["subsidio_frete_loja"].notna().any()

    col_dim1, col_dim2 = st.columns(2)

    with col_dim1:
        st.subheader("☕ Desempenho por Categoria")
        if "categoria_produto" in df_filtrado.columns:
            agg_cat = {"faturamento": ("faturamento_liquido", "sum")}
            if tem_lucro:
                agg_cat["lucro"] = ("lucro_bruto", "sum")
            df_cat = df_filtrado.groupby("categoria_produto").agg(**agg_cat).reset_index().sort_values("faturamento")
            fig_cat = go.Figure()
            fig_cat.add_trace(go.Bar(
                y=df_cat["categoria_produto"],
                x=df_cat["faturamento"],
                name="Faturamento Líquido",
                orientation="h",
                marker_color="#6D4C41",
            ))
            if tem_lucro:
                fig_cat.add_trace(go.Bar(
                    y=df_cat["categoria_produto"],
                    x=df_cat["lucro"],
                    name="Lucro Bruto",
                    orientation="h",
                    marker_color="#388E3C",
                ))
            fig_cat.update_layout(
                barmode="group",
                margin=dict(l=20, r=20, t=30, b=20),
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
                xaxis=dict(gridcolor="#ECEFF1", title="Reais (R$)"),
            )
            st.plotly_chart(fig_cat, use_container_width=True)
        else:
            st.info("ℹ️ **Indisponível nesta base:** A fonte selecionada não contém coluna de categoria de produto.")

    with col_dim2:
        st.subheader("📣 Desempenho por Canal / Vendedor")
        if "canal_aquisicao" in df_filtrado.columns:
            df_c = df_filtrado.copy()
            df_c["canal_aquisicao"] = df_c["canal_aquisicao"].fillna("Não Informado").astype(str)
            agg_can = {"faturamento": ("faturamento_liquido", "sum")}
            if tem_lucro:
                agg_can["lucro"] = ("lucro_bruto", "sum")
            df_canal = df_c.groupby("canal_aquisicao").agg(**agg_can).reset_index().sort_values("faturamento", ascending=False)
            if tem_lucro:
                df_canal["margem_pct"] = (df_canal["lucro"] / df_canal["faturamento"] * 100).round(1)
                fig_canal = px.bar(
                    df_canal,
                    x="canal_aquisicao",
                    y="faturamento",
                    color="margem_pct",
                    color_continuous_scale="Blues",
                    labels={"canal_aquisicao": "Canal / Vendedor", "faturamento": "Faturamento (R$)", "margem_pct": "Margem (%)"},
                    text_auto=".2s",
                )
            else:
                fig_canal = px.bar(
                    df_canal,
                    x="canal_aquisicao",
                    y="faturamento",
                    labels={"canal_aquisicao": "Canal / Vendedor", "faturamento": "Faturamento (R$)"},
                    color_discrete_sequence=["#6D4C41"],
                    text_auto=".2s",
                )
            fig_canal.update_layout(
                margin=dict(l=20, r=20, t=30, b=20),
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
                yaxis=dict(gridcolor="#ECEFF1"),
            )
            st.plotly_chart(fig_canal, use_container_width=True)
        else:
            st.info("ℹ️ **Indisponível nesta base:** Não há coluna de canal ou vendedor.")

    st.markdown("---")
    col_disp1, col_disp2 = st.columns(2)

    with col_disp1:
        st.subheader("🎯 Dispersão: Margem Real vs Desconto")
        if "desconto_percentual" in df_filtrado.columns and "margem_bruta_pct" in df_filtrado.columns:
            color_col = "categoria_produto" if "categoria_produto" in df_filtrado.columns else None
            hover_cols = [c for c in ["nome_produto", "canal_aquisicao", "cliente_uf"] if c in df_filtrado.columns]
            fig_scatter = px.scatter(
                df_filtrado,
                x="desconto_percentual",
                y="margem_bruta_pct",
                color=color_col,
                size="faturamento_liquido",
                hover_data=hover_cols,
                labels={
                    "desconto_percentual": "Desconto Concedido",
                    "margem_bruta_pct": "Margem Bruta (%)",
                },
            )
            fig_scatter.update_layout(
                margin=dict(l=20, r=20, t=30, b=20),
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig_scatter, use_container_width=True)
        else:
            st.info("ℹ️ **Indisponível nesta base:** Requer colunas de desconto e margem real (CMV).")

    with col_disp2:
        st.subheader("🗺️ Desempenho & Frete por Região")
        if "cliente_regiao" in df_filtrado.columns:
            df_r = df_filtrado.copy()
            df_r["cliente_regiao"] = df_r["cliente_regiao"].fillna("Não Mapeada (Órfão)").astype(str)
            if tem_frete and tem_lucro:
                df_geo = (
                    df_r.groupby("cliente_regiao")
                    .agg(
                        receita=("faturamento_liquido", "sum"),
                        lucro=("lucro_bruto", "sum"),
                        subsidio_frete=("subsidio_frete_loja", "sum"),
                    )
                    .reset_index()
                )
                df_geo["corrosao_frete_pct"] = (df_geo["subsidio_frete"] / df_geo["receita"] * 100).round(1)
                df_geo["margem_real_pct"] = (df_geo["lucro"] / df_geo["receita"] * 100).round(1)
                df_geo = df_geo.sort_values("corrosao_frete_pct")
                fig_geo = go.Figure()
                fig_geo.add_trace(go.Bar(
                    y=df_geo["cliente_regiao"],
                    x=df_geo["corrosao_frete_pct"],
                    orientation="h",
                    name="% Frete sobre Receita",
                    marker_color="#C62828",
                    text=[f"{v:.1f}%" for v in df_geo["corrosao_frete_pct"]],
                    textposition="auto",
                ))
                fig_geo.add_trace(go.Bar(
                    y=df_geo["cliente_regiao"],
                    x=df_geo["margem_real_pct"],
                    orientation="h",
                    name="Margem Ponderada (%)",
                    marker_color="#2E7D32",
                    text=[f"{v:.1f}%" for v in df_geo["margem_real_pct"]],
                    textposition="auto",
                ))
                fig_geo.update_layout(barmode="group", xaxis_title="Percentual (%)")
            else:
                df_geo = (
                    df_r.groupby("cliente_regiao")
                    .agg(receita=("faturamento_liquido", "sum"))
                    .reset_index()
                    .sort_values("receita")
                )
                fig_geo = px.bar(
                    df_geo,
                    y="cliente_regiao",
                    x="receita",
                    orientation="h",
                    labels={"cliente_regiao": "Região", "receita": "Faturamento (R$)"},
                    color_discrete_sequence=["#2E7D32"],
                )
            fig_geo.update_layout(
                margin=dict(l=20, r=20, t=30, b=20),
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig_geo, use_container_width=True)
        else:
            st.info("ℹ️ **Indisponível nesta base:** Não há coluna de região (vincule `cidades.xlsx` no Estúdio de ETL).")


def _renderizar_insights(df_filtrado: pd.DataFrame, contrato: dict):
    """Aba 3: Insights dinâmicos da base ativa + Estudo de Caso 2023 quando aplicável."""
    st.subheader("💡 Insights Dinâmicos Calculados sobre o Recorte Atual")

    tem_fat = "faturamento_liquido" in df_filtrado.columns and df_filtrado["faturamento_liquido"].notna().any()
    if tem_fat:
        fat_total = df_filtrado["faturamento_liquido"].sum()
        insights_gerados = []

        if "cliente_regiao" in df_filtrado.columns and fat_total > 0:
            s_reg = df_filtrado.assign(
                _reg=df_filtrado["cliente_regiao"].fillna("Não Mapeada (Órfão)").astype(str)
            ).groupby("_reg")["faturamento_liquido"].sum().sort_values(ascending=False)
            top_reg, top_val = s_reg.index[0], s_reg.iloc[0]
            pct_reg = (top_val / fat_total) * 100
            insights_gerados.append(
                f"🗺️ **Concentração Geográfica:** A região **{top_reg}** lidera o recorte com **{_fmt_brl(top_val)}** ({pct_reg:.1f}% do faturamento)."
            )
            if "Não Mapeada (Órfão)" in s_reg.index:
                val_orf = s_reg["Não Mapeada (Órfão)"]
                insights_gerados.append(
                    f"⚠️ **Alerta de Integridade Regional:** Existem **{_fmt_brl(val_orf)}** em vendas sem região mapeada (registros órfãos). Recomenda-se corrigir no Estúdio de ETL."
                )

        if "canal_aquisicao" in df_filtrado.columns and fat_total > 0:
            s_can = df_filtrado.groupby("canal_aquisicao")["faturamento_liquido"].sum().sort_values(ascending=False)
            top_can, top_can_val = s_can.index[0], s_can.iloc[0]
            insights_gerados.append(
                f"📣 **Canal / Vendedor Líder:** **{top_can}** concentra **{_fmt_brl(top_can_val)}** ({top_can_val / fat_total * 100:.1f}% da receita filtrada)."
            )

        if "id_cliente" in df_filtrado.columns:
            clientes_unicos = df_filtrado["id_cliente"].nunique()
            if len(df_filtrado) > clientes_unicos:
                rec = (df_filtrado["id_cliente"].value_counts() > 1).sum()
                insights_gerados.append(
                    f"🔁 **Recorrência na Base:** Dos **{clientes_unicos}** clientes únicos no recorte, **{rec}** realizaram mais de 1 pedido ({rec / clientes_unicos * 100:.1f}%)."
                )

        for ins in insights_gerados:
            st.markdown(f"<div class='insight-box'>{ins}</div>", unsafe_allow_html=True)
    else:
        st.info("Não há coluna monetária para extração de insights financeiros nesta base.")

    if contrato.get("schema_completo_dw"):
        st.markdown("---")
        st.subheader("📚 Estudo de Caso Consolidado 2023 (Data Warehouse Oficial)")
        st.markdown("""
        <div class="insight-box">
            <h4>🚨 Insight 1: A Política Única de "Frete Grátis" Erode a Rentabilidade no Norte e Nordeste</h4>
            <p><b>Evidência Matemática:</b> Na Região Norte, o custo logístico não repassado consome <b>16,02%</b> do faturamento total, fazendo a margem líquida cair para <b>35,95%</b> (contra <b>41,95%</b> no Sudeste).</p>
            <p><b>Decisão Recomendada:</b> Régua regionalizada de frete grátis (R$ 160 para Sudeste/Sul e R$ 240 para Norte/Nordeste).</p>
        </div>
        <div class="insight-box">
            <h4>⚠️ Insight 2: Canal de Influenciadores Gera Volume com Alto Custo de Desconto e Dobro de Devoluções</h4>
            <p><b>Evidência Matemática:</b> Taxa média de desconto de <b>11,2%</b> e taxa de devolução de <b>8,5%</b> (quase o dobro de Google Ads / Orgânico com 4,3%).</p>
            <p><b>Decisão Recomendada:</b> Trocar cupons lineares por kits de entrada com margem protegida e comissão após 14 dias sem devolução.</p>
        </div>
        <div class="insight-box">
            <h4>⭐ Insight 3: Métodos de Preparo e Moedores Funcionam como Motores de LTV para Grãos</h4>
            <p><b>Evidência Matemática:</b> <b>88,79%</b> de recorrência e tíquete anual de <b>R$ 451,23</b> por cliente (compradores de métodos compram grãos em média 3,8x no ano).</p>
            <p><b>Decisão Recomendada:</b> Régua automatizada de pós-venda 15 dias após entrega de moedor/cafeteira oferecendo assinatura de grãos.</p>
        </div>
        """, unsafe_allow_html=True)


def _renderizar_auditoria(df_filtrado: pd.DataFrame):
    """Aba 4: Tabela de auditoria exibindo as colunas reais da fonte."""
    st.subheader("📋 Auditoria Analítica dos Registros")
    df_exibir = df_filtrado.copy()
    if "data_pedido" in df_exibir.columns:
        df_exibir["data_pedido"] = pd.to_datetime(df_exibir["data_pedido"], errors="coerce").dt.strftime("%d/%m/%Y")

    st.dataframe(df_exibir, use_container_width=True, hide_index=True)
    csv_filtrado = df_exibir.to_csv(index=False, sep=";").encode("utf-8-sig")
    st.download_button(
        label="📥 Exportar Dados Filtrados (.CSV)",
        data=csv_filtrado,
        file_name="dados_dashboard_filtrados.csv",
        mime="text/csv",
    )


def main():
    dashboards = listar_dashboards_disponiveis()
    if not dashboards:
        st.error("Nenhum dashboard encontrado. Execute `python modelagem_dimensional.py` ou crie um no Estúdio de ETL.")
        if st.button("🧪 Ir para o Estúdio de ETL"):
            st.switch_page("pages_bi/etl_studio.py")
        return

    ids_disponiveis = [d["id"] for d in dashboards]
    id_atual = st.session_state.get("dashboard_ativo_id", ids_disponiveis[0])
    if id_atual not in ids_disponiveis:
        id_atual = ids_disponiveis[0]

    # Sidebar exclusiva do Dashboard BI (zero uploaders, zero chat ETL)
    with st.sidebar:
        st.markdown("### 📊 Dashboard BI")
        mapa_nomes = {d["id"]: d["nome"] for d in dashboards}
        escolha = st.selectbox(
            "Dashboard Selecionado:",
            options=ids_disponiveis,
            index=ids_disponiveis.index(id_atual),
            format_func=lambda x: mapa_nomes.get(x, x),
        )
        if escolha != id_atual:
            st.session_state.dashboard_ativo_id = escolha
            st.rerun()
        st.session_state.dashboard_ativo_id = escolha

        c_nav1, c_nav2 = st.columns(2)
        if c_nav1.button("🏠 Catálogo", use_container_width=True):
            st.switch_page("pages_bi/home.py")
        if c_nav2.button("🧪 Novo ETL", use_container_width=True):
            st.switch_page("pages_bi/etl_studio.py")

        st.markdown("---")
        st.subheader("🎯 Filtros Estratégicos")

    df_base, contrato = carregar_dashboard_por_id(escolha)

    # Aplicação dinâmica de filtros apenas para colunas existentes
    mascara = pd.Series(True, index=df_base.index)
    if "trimestre" in df_base.columns and df_base["trimestre"].notna().any():
        trims = sorted(df_base["trimestre"].dropna().astype(int).unique())
        opcoes_t = [f"T{t}" for t in trims]
        sel_t = st.sidebar.multiselect("Trimestres:", options=opcoes_t, default=opcoes_t)
        nums_t = [int(t.replace("T", "")) for t in sel_t]
        mascara &= df_base["trimestre"].isin(nums_t)

    if "cliente_regiao" in df_base.columns:
        mascara &= _aplicar_filtro_categorico(df_base, "cliente_regiao", "Região:", "Não Mapeada (Órfão)")
    if "canal_aquisicao" in df_base.columns:
        mascara &= _aplicar_filtro_categorico(df_base, "canal_aquisicao", "Canal / Vendedor:")
    if "categoria_produto" in df_base.columns:
        mascara &= _aplicar_filtro_categorico(df_base, "categoria_produto", "Categoria de Produto:")
    if "status_pedido" in df_base.columns:
        mascara &= _aplicar_filtro_categorico(df_base, "status_pedido", "Status do Pedido:")
    if "forma_pagamento" in df_base.columns:
        mascara &= _aplicar_filtro_categorico(df_base, "forma_pagamento", "Forma de Pagamento:")

    df_filtrado = df_base[mascara]
    if df_filtrado.empty:
        st.warning("⚠️ Nenhum registro localizado para o recorte atual. Ajuste os filtros na barra lateral.")
        return

    # Cabeçalho Executivo
    st.markdown(f'<div class="main-title">📊 {contrato["nome"]}</div>', unsafe_allow_html=True)
    periodo_txt = "N/D"
    if "data_pedido" in df_filtrado.columns and df_filtrado["data_pedido"].notna().any():
        d_min = df_filtrado["data_pedido"].min().strftime("%d/%m/%Y")
        d_max = df_filtrado["data_pedido"].max().strftime("%d/%m/%Y")
        periodo_txt = f"{d_min} a {d_max}"

    st.markdown(
        f'<div class="sub-title">Registros: <b>{len(df_filtrado):,}</b> | '
        f'Período: <b>{periodo_txt}</b> | '
        f'Fonte: <code>{contrato.get("origem", "-")}</code> | '
        f'Prontidão: <b>{contrato.get("indicadores_prontos", 0)}/{contrato.get("indicadores_total", 7)}</b></div>',
        unsafe_allow_html=True,
    )

    # Aviso transparente de completude para bases parciais/incompletas
    alertas_comp = [
        r for r in contrato.get("relatorio_completude", []) if r["status"] in ("PARCIAL", "IMPOSSÍVEL")
    ]
    if alertas_comp:
        with st.expander(f"⚠️ Governança de Dados: {len(alertas_comp)} indicador(es) com restrições na fonte", expanded=False):
            for a in alertas_comp:
                st.markdown(f"- **{a['nome']}** (`{a['status']}`): {a['causa']}")

    # 5 Cards de KPIs Adaptativos
    tem_fat = "faturamento_liquido" in df_filtrado.columns and df_filtrado["faturamento_liquido"].notna().any()
    tem_lucro = "lucro_bruto" in df_filtrado.columns and df_filtrado["lucro_bruto"].notna().any()
    tem_status = "status_pedido" in df_filtrado.columns and df_filtrado["status_pedido"].notna().any()
    tem_frete = "subsidio_frete_loja" in df_filtrado.columns and df_filtrado["subsidio_frete_loja"].notna().any()

    n_pedidos = len(df_filtrado)
    fat_total = float(df_filtrado["faturamento_liquido"].sum()) if tem_fat else 0.0

    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        if tem_fat:
            st.metric("💰 Faturamento Líquido", _fmt_brl(fat_total), f"{n_pedidos:,} pedidos".replace(",", "."))
        else:
            st.metric("💰 Faturamento Líquido", "Indisponível", "Sem coluna de valor")

    with k2:
        if tem_lucro and tem_fat:
            lucro_total = float(df_filtrado["lucro_bruto"].sum())
            margem_pct = (lucro_total / fat_total * 100) if fat_total > 0 else 0.0
            st.metric("📈 Lucro Bruto (Margem)", _fmt_brl(lucro_total), f"{margem_pct:.1f}% margem real")
        else:
            st.metric("📈 Lucro Bruto (Margem)", "Indisponível", "Sem CMV na fonte")

    with k3:
        if tem_fat and n_pedidos > 0:
            st.metric("🎫 Tíquete Médio", _fmt_brl(fat_total / n_pedidos), "por transação")
        else:
            st.metric("🎫 Tíquete Médio", "Indisponível", "Sem faturamento")

    with k4:
        if tem_status and n_pedidos > 0:
            entregues = int((df_filtrado["status_pedido"].astype(str).str.lower() == "entregue").sum())
            st.metric("🚚 Taxa de Conclusão", f"{entregues / n_pedidos * 100:.1f}%", f"{entregues} entregues")
        else:
            st.metric("🚚 Taxa de Conclusão", "Indisponível", "Sem coluna status")

    with k5:
        if tem_frete and tem_fat:
            sub_frete = float(df_filtrado["subsidio_frete_loja"].sum())
            imp_pct = (sub_frete / fat_total * 100) if fat_total > 0 else 0.0
            st.metric("📦 Corrosão Frete Grátis", _fmt_brl(sub_frete), f"{imp_pct:.1f}% da receita", delta_color="inverse")
        else:
            st.metric("📦 Corrosão Frete Grátis", "Indisponível", "Sem frete na fonte")

    st.markdown("---")

    t_exec, t_multi, t_ins, t_aud = st.tabs([
        "📊 Visão Executiva & Temporal",
        "🌐 Análise Multidimensional & Canais",
        "💡 Módulo de Insights Acionáveis",
        "📋 Auditoria dos Registros",
    ])

    with t_exec:
        _renderizar_visao_executiva(df_filtrado)
    with t_multi:
        _renderizar_analise_multidimensional(df_filtrado)
    with t_ins:
        _renderizar_insights(df_filtrado, contrato)
    with t_aud:
        _renderizar_auditoria(df_filtrado)

    st.markdown("---")
    st.caption("📌 **Grão Nobre BI** | Arquitetura desacoplada: Estúdio de ETL com IA + Visualização Star Schema / Camada Ouro.")


main()
