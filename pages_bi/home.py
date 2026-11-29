"""
Rota Inicial (/inicio): Hub de Entrada & Catálogo de Dashboards
Permite selecionar um dashboard existente (DW Oficial ou gerado pelo ETL)
ou iniciar o Estúdio de ETL & Copilot IA para processar uma nova planilha.
"""

import streamlit as st

from etl_core.publicacao import (
    DW_OFICIAL_ID,
    excluir_dashboard,
    listar_dashboards_disponiveis,
)


def _renderizar_badge_completude(item: dict) -> tuple[str, str, str]:
    """Retorna (texto, cor_texto, cor_fundo) para o status de completude do dashboard."""
    prontos = item.get("indicadores_prontos", 0)
    total = item.get("indicadores_total", 7)
    impossiveis = item.get("indicadores_impossiveis", 0)
    parciais = item.get("indicadores_parciais", 0)

    if prontos == total and total > 0:
        return (f"✅ {prontos}/{total} Indicadores Prontos", "#1B5E20", "#E8F5E9")
    if impossiveis == total:
        return (f"🚨 {prontos}/{total} Indicadores Prontos", "#B71C1C", "#FFEBEE")
    return (
        f"⚠️ {prontos}/{total} Prontos ({parciais} parciais, {impossiveis} indisponíveis)",
        "#E65100",
        "#FFF3E0",
    )


def main():
    dashboards = listar_dashboards_disponiveis()
    customizados = [d for d in dashboards if d["id"] != DW_OFICIAL_ID]

    # Sidebar limpa exclusiva do Hub Inicial
    with st.sidebar:
        st.markdown("### ☕ Grão Nobre BI")
        st.caption("Plataforma Analítica Modular — Versão Final")
        st.markdown("---")
        st.metric("Dashboards Disponíveis", len(dashboards))
        st.metric("Gerados via ETL com IA", len(customizados))
        st.markdown("---")
        st.info(
            "**Fluxo Recomendado:**\n\n"
            "1. Abra um dashboard pronto ao lado **ou**\n"
            "2. Acesse o **Estúdio de ETL & IA** para limpar e publicar uma nova base."
        )

    # Cabeçalho Principal
    st.markdown('<div class="main-title">☕ Grão Nobre BI — Central de Plataformas</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="sub-title">Arquitetura desacoplada em duas etapas: '
        '<b>Estúdio de ETL com Copilot IA</b> e <b>Visualização Analítica de Dashboards</b>.</div>',
        unsafe_allow_html=True,
    )
    st.markdown("---")

    # Bloco de Ação Principal: Novo ETL vs Catálogo
    col_cta1, col_cta2 = st.columns([1.2, 1.8])
    with col_cta1:
        st.markdown(
            """
            <div style="background: linear-gradient(135deg, #3E2723 0%, #5D4037 100%);
                        color: white; padding: 22px; border-radius: 10px; margin-bottom: 12px;">
                <h3 style="margin-top:0; color:white;">🧪 Novo Fluxo de ETL com IA</h3>
                <p style="font-size:0.95rem; opacity:0.92;">
                    Envie planilhas brutas (CSV ou Excel), converse com o Copilot IA para limpar e
                    transformar dados, audite a completude dos indicadores e publique um novo dashboard.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("🚀 Ir para o Estúdio de ETL & Copilot IA", type="primary", use_container_width=True):
            st.switch_page("pages_bi/etl_studio.py")

    with col_cta2:
        st.markdown(
            """
            <div style="background: #FAFAFA; border: 1px solid #E0E0E0; border-left: 5px solid #2E7D32;
                        padding: 20px; border-radius: 10px;">
                <h3 style="margin-top:0; color:#3E2723;">📊 Como funciona a separação?</h3>
                <ul style="margin-bottom:0; color:#424242; font-size:0.94rem;">
                    <li><b>Estúdio de ETL (/etl):</b> Focado 100% em ingestão bruta (Bronze), limpeza automática + IA (Prata) e validação de contrato (C1–C6).</li>
                    <li><b>Dashboard BI (/dashboard):</b> Focado 100% em KPIs, gráficos e filtros estratégicos sobre dados já tratados e publicados (Ouro).</li>
                    <li><b>Persistência em Disco:</b> Todos os dashboards publicados no Estúdio ficam salvos e disponíveis abaixo mesmo após recarregar a página.</li>
                </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("---")
    st.subheader("📂 Selecione um Dashboard para Visualização")

    if not dashboards:
        st.warning(
            "Nenhum dashboard disponível no momento. Execute `python modelagem_dimensional.py` "
            "para gerar o Data Warehouse oficial ou crie um novo no Estúdio de ETL."
        )
        return

    for idx, item in enumerate(dashboards):
        badge_txt, badge_cor, badge_bg = _renderizar_badge_completude(item)
        eh_dw = item["id"] == DW_OFICIAL_ID

        with st.container(border=True):
            c_info, c_acoes = st.columns([3.2, 1.2])
            with c_info:
                tag_tipo = "🏛️ Data Warehouse Oficial (Star Schema)" if eh_dw else "✨ Dashboard Publicado via ETL"
                st.markdown(f"**{item['nome']}** &nbsp; `{tag_tipo}`")
                st.caption(
                    f"📁 **Origem:** `{item.get('origem', '-')}` | "
                    f"🕒 **Publicado em:** {item.get('criado_em', '-')} | "
                    f"📐 **Dimensão:** {item.get('linhas', 0):,} linhas × {item.get('colunas', 0)} colunas"
                )
                st.markdown(
                    f"<span style='background:{badge_bg}; color:{badge_cor}; padding:4px 10px; "
                    f"border-radius:12px; font-size:0.84rem; font-weight:600;'>{badge_txt}</span>",
                    unsafe_allow_html=True,
                )
                regras = item.get("regras_aplicadas", [])
                if regras:
                    nomes_regras = ", ".join(r.get("nome", r.get("tipo", "")) for r in regras[:4])
                    sufixo = f" (+{len(regras) - 4})" if len(regras) > 4 else ""
                    st.caption(f"⚙️ Regras aplicadas no ETL: {nomes_regras}{sufixo}")

            with c_acoes:
                if st.button(
                    "📊 Abrir Dashboard",
                    key=f"btn_abrir_{item['id']}_{idx}",
                    type="primary" if eh_dw or idx == 0 else "secondary",
                    use_container_width=True,
                ):
                    st.session_state.dashboard_ativo_id = item["id"]
                    st.switch_page("pages_bi/dashboard.py")

                if not eh_dw:
                    if st.button(
                        "🗑️ Excluir",
                        key=f"btn_excluir_{item['id']}_{idx}",
                        use_container_width=True,
                    ):
                        excluir_dashboard(item["id"])
                        if st.session_state.get("dashboard_ativo_id") == item["id"]:
                            st.session_state.dashboard_ativo_id = DW_OFICIAL_ID
                        st.rerun()


main()
