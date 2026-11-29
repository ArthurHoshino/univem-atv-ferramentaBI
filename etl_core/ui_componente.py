"""
Componentes Visuais da Plataforma: ETL Inteligente, Chatbot com IA e Análise de Completude
Trabalho de Conclusão de Business Intelligence - BCC & BSI
"""

import json
import pandas as pd
import numpy as np
import streamlit as st

from etl_core.normalizadores import (
    executar_pipeline_etl_automatico,
    corrigir_mojibake,
    normalizar_data,
    normalizar_numero,
    limpar_texto
)
from etl_core.motor_regras import MotorRegrasUsuario
from etl_core.analise_completude import AnalisadorCompletudeBI
from etl_core.assistente_ia import AssistenteETLInteligente


def inicializar_session_state_etl():
    """Garante que as variáveis de estado do módulo de ETL existam."""
    if "motor_regras" not in st.session_state:
        st.session_state.motor_regras = MotorRegrasUsuario()
    if "analisador_completude" not in st.session_state:
        st.session_state.analisador_completude = AnalisadorCompletudeBI()
    if "assistente_ia" not in st.session_state:
        st.session_state.assistente_ia = AssistenteETLInteligente()
    if "mensagens_chat" not in st.session_state:
        st.session_state.mensagens_chat = [
            {
                "origem": "assistente",
                "texto": (
                    "👋 Olá! Sou o seu **Copilot de ETL & Assistente IA** da Grão Nobre.\n\n"
                    "Posso ajudar você a limpar dados, imputar nulos, mapear siglas, derivar colunas ou auditar completude.\n"
                    "Experimente me pedir:\n"
                    "• *'Preencha os nulos da coluna valor_r com a média'*\n"
                    "• *'Mapeie Campinas para Sudeste na coluna cidade'*\n"
                    "• *'Crie uma coluna chamada total multiplicando qtd vezes valor_r'*\n"
                    "• *'Quantas linhas tem o dataset e quais indicadores estão prontos?'*"
                ),
                "motor": "assistente"
            }
        ]
    if "regra_proposta_pendente" not in st.session_state:
        st.session_state.regra_proposta_pendente = None
    if "df_secundario" not in st.session_state:
        st.session_state.df_secundario = None
    if "logs_etl_auto" not in st.session_state:
        st.session_state.logs_etl_auto = []
    if "nome_fonte_ativa" not in st.session_state:
        st.session_state.nome_fonte_ativa = "Data Warehouse Consolidado (dw_grao_nobre.db)"


# =============================================================================
# TELA 1: CHATBOT E COPILOT DE ETL COM IA (DEDICADA AO CHAT E IA)
# =============================================================================
def renderizar_aba_chatbot_ia(df_atual: pd.DataFrame, df_dw_padrao: pd.DataFrame) -> pd.DataFrame:
    """
    Renderiza a tela dedicada ao Assistente de IA / Copilot de ETL:
    - Chat conversacional estilizado (estilo ChatGPT/Claude);
    - Painel lateral de Copilot com prévia de regra pendente (Antes vs Depois);
    - Sugestões proativas da IA com 1 clique (Requisito B1);
    - Suporte a IA Generativa Real (Google Gemini 2.5 Flash) e Motor Local Offline.
    """
    inicializar_session_state_etl()
    if st.session_state.get("df_customizado") is not None:
        df_atual = st.session_state.df_customizado

    status_motor = st.session_state.assistente_ia.obter_status_motor()

    # Cabeçalho da Tela de Chat
    st.markdown("### 💬 Copilot de ETL & Assistente IA Generativo")
    st.caption("Converse livremente com a Inteligência Artificial para analisar, limpar e transformar dados em tempo real.")

    # Barra superior de status do modelo e configuração
    c_status1, c_status2 = st.columns([2, 1.2])
    with c_status1:
        st.markdown(
            f"<div style='background: #F1F8E9; border-left: 4px solid #4CAF50; padding: 8px 12px; border-radius: 4px;'>"
            f"<b>{status_motor['icone']} Motor Ativo:</b> {status_motor['modelo']} — <span style='color: #2E7D32;'>{status_motor['descricao']}</span><br>"
            f"<small>📁 <b>Base Ativa:</b> <code>{st.session_state.nome_fonte_ativa}</code> | "
            f"<b>Dimensão:</b> {len(df_atual):,} linhas × {len(df_atual.columns)} colunas</small>"
            f"</div>",
            unsafe_allow_html=True
        )
    with c_status2:
        with st.expander("🔑 Configurar Chave Gemini API", expanded=False):
            chave_informada = st.text_input(
                "Chave Google Gemini API:",
                type="password",
                value=st.session_state.assistente_ia.api_key,
                placeholder="Cole sua chave AI Studio aqui...",
                help="Gere uma chave gratuita em https://aistudio.google.com para ativar inteligência generativa ilimitada."
            )
            if chave_informada != st.session_state.assistente_ia.api_key:
                st.session_state.assistente_ia.definir_api_key(chave_informada)
                st.success("Chave de API do Gemini atualizada com sucesso!")
                st.rerun()

    st.markdown("---")

    # Layout Principal em 2 Colunas com Alta Claridade Visual
    col_chat, col_painel = st.columns([1.6, 1.0])

    # -------------------------------------------------------------------------
    # COLUNA ESQUERDA: JANELA DO CHAT (FEED CONVERSACIONAL)
    # -------------------------------------------------------------------------
    with col_chat:
        st.markdown("#### 🗨️ Conversa com o Copilot")

        # Container do Histórico de Mensagens
        chat_container = st.container()
        with chat_container:
            for msg in st.session_state.mensagens_chat:
                origem = msg["origem"]
                with st.chat_message(origem):
                    st.markdown(msg["texto"])
                    if msg.get("aviso_motor"):
                        st.caption(msg["aviso_motor"])

        # Input do Chatbot
        prompt_usuario = st.chat_input("Digite sua mensagem para a IA (ex: 'Preencha os nulos da coluna valor_r com a média')...")
        if prompt_usuario:
            st.session_state.mensagens_chat.append({
                "origem": "user",
                "texto": prompt_usuario
            })

            with st.spinner("Processando com Inteligência Artificial..."):
                interpretacao = st.session_state.assistente_ia.interpretar_comando_usuario(prompt_usuario, df_atual)

            if interpretacao.get("sucesso"):
                st.session_state.regra_proposta_pendente = {
                    "tipo": interpretacao["tipo"],
                    "nome": interpretacao["nome"],
                    "parametros": interpretacao["parametros"]
                }
                st.session_state.mensagens_chat.append({
                    "origem": "assistente",
                    "texto": interpretacao["resposta_ia"] + "\n\n*(Veja a prévia de Antes e Depois no painel à direita)*",
                    "aviso_motor": interpretacao.get("aviso_motor")
                })
            else:
                st.session_state.mensagens_chat.append({
                    "origem": "assistente",
                    "texto": interpretacao["resposta_ia"],
                    "aviso_motor": interpretacao.get("aviso_motor")
                })
            st.rerun()

    # -------------------------------------------------------------------------
    # COLUNA DIREITA: PAINEL DE CONTROLE DO COPILOT (PRÉVIAS E SUGESTÕES)
    # -------------------------------------------------------------------------
    with col_painel:
        st.markdown("#### ⚡ Ações & Prévia de Regras")

        # 1. Prévia da Regra Pendente (R2: Antes vs Depois)
        if st.session_state.regra_proposta_pendente:
            regra_pend = st.session_state.regra_proposta_pendente
            st.markdown(
                f"<div style='background: #FFF8E1; border-left: 4px solid #FFA000; padding: 10px; border-radius: 4px; margin-bottom: 12px;'>"
                f"<b>⚠️ Proposta da IA:</b> {regra_pend['nome']}<br>"
                f"<small>Revise o impacto da regra antes de aplicar aos dados oficiais.</small>"
                f"</div>",
                unsafe_allow_html=True
            )

            df_preview, meta = st.session_state.motor_regras.aplicar_uma_regra(df_atual, regra_pend)

            with st.expander("👁️ Prévia Comparativa (Antes vs Depois)", expanded=True):
                st.caption(f"**Impacto estimado:** {meta['linhas_afetadas']} linha(s) alterada(s)")
                st.markdown("**Antes:**")
                st.dataframe(df_atual.head(2), use_container_width=True)
                st.markdown("**Depois da Regra:**")
                st.dataframe(df_preview.head(2), use_container_width=True)

            c_btn1, c_btn2 = st.columns(2)
            with c_btn1:
                if st.button("✅ Confirmar e Aplicar", type="primary", use_container_width=True):
                    st.session_state.motor_regras.adicionar_regra(
                        tipo=regra_pend["tipo"],
                        nome=regra_pend["nome"],
                        parametros=regra_pend["parametros"]
                    )
                    df_atual, _ = st.session_state.motor_regras.aplicar_todas(df_atual)
                    st.session_state.df_customizado = df_atual
                    st.session_state.regra_proposta_pendente = None
                    st.session_state.mensagens_chat.append({
                        "origem": "assistente",
                        "texto": f"✅ A regra **'{regra_pend['nome']}'** foi aplicada com sucesso aos dados da sessão!"
                    })
                    st.success("Regra aplicada!")
                    st.rerun()
            with c_btn2:
                if st.button("❌ Descartar", use_container_width=True):
                    st.session_state.regra_proposta_pendente = None
                    st.info("Regra descartada.")
                    st.rerun()
        else:
            st.info("ℹ️ Nenhuma regra pendente de confirmação. Peça uma transformação no chat ou clique em uma sugestão abaixo!")

        st.markdown("---")

        # 2. Sugestões Proativas da IA (Requisito B1)
        st.markdown("##### 💡 Sugestões Proativas da IA")
        sugestoes_proativas = st.session_state.assistente_ia.gerar_sugestoes_proativas(df_atual)
        if sugestoes_proativas:
            for idx, sug in enumerate(sugestoes_proativas[:3]):
                with st.container():
                    st.markdown(f"**{sug['titulo']}**")
                    st.caption(sug["explicacao"])
                    if st.button(f"✨ Preparar Regra: {sug['tipo']}", key=f"btn_sug_copilot_{idx}", use_container_width=True):
                        st.session_state.regra_proposta_pendente = {
                            "tipo": sug["tipo"],
                            "nome": sug["titulo"],
                            "parametros": sug["parametros"]
                        }
                        st.session_state.mensagens_chat.append({
                            "origem": "assistente",
                            "texto": f"Preparei a sugestão: **{sug['titulo']}**.\n\n*Motivo:* {sug['explicacao']}\n\nConfira a prévia no painel lateral!"
                        })
                        st.rerun()
                    st.markdown("<div style='margin-bottom: 8px;'></div>", unsafe_allow_html=True)
        else:
            st.caption("Nenhuma anomalia crítica imediata detectada nas colunas numéricas.")

        st.markdown("---")

        # 3. Sincronização com o Dashboard e Exportação
        st.markdown("##### 🚀 Ações Globais")
        if st.button("🚀 Enviar Dados Tratados para o Dashboard", type="primary", use_container_width=True):
            st.session_state.df_base_ativa = df_atual.copy()
            st.success("Dados tratados sincronizados com o Dashboard com sucesso!")
            st.balloons()

        if st.button("🔄 Restaurar Dados Padrão do Data Warehouse", use_container_width=True):
            st.session_state.df_base_ativa = df_dw_padrao.copy()
            st.session_state.df_customizado = None
            st.session_state.nome_fonte_ativa = "Data Warehouse Consolidado (dw_grao_nobre.db)"
            st.info("Restaurado para a base consolidada do Data Warehouse.")
            st.rerun()

    return df_atual


# =============================================================================
# TELA 2: INGESTÃO, STAGING & QUALIDADE DE DADOS (DEDICADA À ENGENHARIA)
# =============================================================================
def renderizar_aba_ingestao_qualidade(df_atual: pd.DataFrame, df_dw_padrao: pd.DataFrame) -> pd.DataFrame:
    """
    Renderiza a tela dedicada a Engenharia de Dados e Qualidade:
    - Ingestão multi-fontes (CSV, XLSX multi-abas);
    - Ações rápidas de demonstração (vendas_outubro.csv sujo, cidades.xlsx);
    - Log de Transformações Automáticas (E1 a E9 - Camada bruta intacta);
    - Construtor e gerenciador visual de regras do usuário (R1 a R5);
    - Exportação e importação de regras em formato JSON;
    - Painel Completo de Análise de Completude dos Indicadores do Dashboard (C1 a C6).
    """
    inicializar_session_state_etl()
    if st.session_state.get("df_customizado") is not None:
        df_atual = st.session_state.df_customizado

    st.markdown("### ⚙️ Ingestão de Dados, Staging & Qualidade")
    st.markdown(
        "Gerencie fontes brutas de dados, inspecione transformações automáticas, "
        "construa regras determinísticas e analise a completude antes de abastecer o Data Warehouse."
    )
    st.markdown("---")

    # -------------------------------------------------------------------------
    # 1. GESTÃO E UPLOAD DE FONTES DE DADOS (U1 a U6)
    # -------------------------------------------------------------------------
    col_up1, col_up2 = st.columns([1.2, 1])

    with col_up1:
        st.subheader("📁 Ingestão de Fontes (CSV / XLSX)")
        arquivos_carregados = st.file_uploader(
            "Selecione ou arraste uma ou mais fontes na mesma sessão:",
            type=["csv", "xlsx"],
            accept_multiple_files=True,
            key="uploader_ingestao_qualidade",
            help="Requisitos U1 e U4: Aceita múltiplos arquivos com detecção automática de delimitador e encoding."
        )

    with col_up2:
        st.subheader("🧪 Ações Rápidas de Demonstração (Banca)")
        st.caption("Carregue com um clique os arquivos oficiais de teste do enunciado:")
        c_demo1, c_demo2 = st.columns(2)
        with c_demo1:
            if st.button("🧪 Carregar 'vendas_outubro.csv' (Sujo)", use_container_width=True):
                try:
                    df_sujo = pd.read_csv("dados_teste/vendas_outubro.csv", sep=";", encoding="utf-8")
                    df_trat, logs = executar_pipeline_etl_automatico(df_sujo)
                    st.session_state.df_customizado = df_trat
                    st.session_state.logs_etl_auto = logs
                    st.session_state.nome_fonte_ativa = "vendas_outubro.csv"
                    st.success("Arquivo 'vendas_outubro.csv' carregado e tratado com sucesso!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Erro ao carregar: {e}")
        with c_demo2:
            if st.button("🏙️ Carregar 'cidades.xlsx' (Regiões)", use_container_width=True):
                try:
                    df_cid = pd.read_excel("dados_teste/cidades.xlsx", sheet_name="Regioes")
                    df_cid_trat, _ = executar_pipeline_etl_automatico(df_cid)
                    st.session_state.df_secundario = df_cid_trat
                    st.success("Tabela 'cidades.xlsx' (Aba Regioes) carregada como fonte secundária!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Erro ao carregar cidades: {e}")

    # Processamento manual de arquivos submetidos
    if arquivos_carregados:
        for arq in arquivos_carregados:
            nome = arq.name
            if arq.name.endswith(".csv"):
                try:
                    df_raw = pd.read_csv(arq, sep=",")
                    if df_raw.shape[1] == 1:
                        arq.seek(0)
                        df_raw = pd.read_csv(arq, sep=";")
                except Exception:
                    arq.seek(0)
                    df_raw = pd.read_csv(arq, sep=";", encoding="latin1")
            else:
                excel_file = pd.ExcelFile(arq)
                abas = excel_file.sheet_names
                aba_escolhida = abas[0]
                if len(abas) > 1:
                    aba_escolhida = st.selectbox(f"Escolha a aba do arquivo '{nome}':", abas, key=f"aba_qual_{nome}")
                df_raw = pd.read_excel(arq, sheet_name=aba_escolhida)

            with st.expander(f"👁️ Prévia da Fonte Bruta: {nome} ({len(df_raw)} linhas x {len(df_raw.columns)} colunas)", expanded=False):
                st.dataframe(df_raw.head(5), use_container_width=True)
                st.caption(f"Tipos inferidos brutos: {dict(df_raw.dtypes)}")
                if st.button(f"Confirmar Carga e Executar ETL em '{nome}'", key=f"btn_conf_qual_{nome}"):
                    df_limpo, logs = executar_pipeline_etl_automatico(df_raw)
                    st.session_state.df_customizado = df_limpo
                    st.session_state.logs_etl_auto = logs
                    st.session_state.nome_fonte_ativa = nome
                    st.success(f"Fonte '{nome}' processada e carregada com sucesso!")
                    st.rerun()

    st.markdown("---")

    # -------------------------------------------------------------------------
    # 2. LOG DE TRANSFORMAÇÕES AUTOMÁTICAS (E1 a E9)
    # -------------------------------------------------------------------------
    st.subheader("📋 Log de Transformações Automáticas (Camada Bruta Intacta)")
    st.caption("O motor aplicou as regras automáticas de higienização preservando os dados brutos de entrada:")
    if st.session_state.get("logs_etl_auto"):
        cols_log = st.columns(3)
        for idx, item in enumerate(st.session_state.logs_etl_auto):
            with cols_log[idx % 3]:
                st.info(
                    f"**{item['regra']}**\n\n"
                    f"{item['detalhe']}\n\n"
                    f"• *Antes:* `{item['exemplo_antes']}`\n\n"
                    f"• *Depois:* `{item['exemplo_depois']}`\n\n"
                    f"• *Células/Linhas afetadas:* **{item['qtd_alterada']}**"
                )
    else:
        st.info("Nenhuma transformação automática registrada para a base atual (carregue um arquivo sujo para visualizar os logs).")

    st.markdown("---")

    # -------------------------------------------------------------------------
    # 3. CONSTRUTOR MANUAL DE REGRAS DO USUÁRIO & EXPORTAÇÃO JSON (R1 a R5)
    # -------------------------------------------------------------------------
    st.subheader("🛠️ Construtor Visual de Regras & Exportação JSON (R1 a R5)")
    with st.expander("Clique para abrir o Construtor Manual de Regras ou Gerenciar Regras Ativas", expanded=False):
        c_r1, c_r2 = st.columns([1.5, 1])
        with c_r1:
            st.markdown("**Criar Regra Manualmente (Sem Programar):**")
            tipo_regra = st.selectbox(
                "Tipo de Operação:",
                [
                    "preencher_nulos", "mapear_valor", "renomear_coluna",
                    "coluna_calculada", "filtrar_linhas", "converter_tipo"
                ],
                key="sb_tipo_regra_qual"
            )

            nome_r = st.text_input("Nome/Descrição da Regra:", value=f"Regra {tipo_regra}", key="txt_nome_regra_qual")
            col_escolhida = st.selectbox("Coluna Alvo:", list(df_atual.columns), key="sb_col_alvo_qual")
            params_regra = {"coluna": col_escolhida}

            if tipo_regra == "preencher_nulos":
                metodo = st.selectbox("Método de Preenchimento:", ["media", "mediana", "moda", "nao_informado", "fixo"], key="sb_met_nulo_qual")
                val_fixo = st.text_input("Valor Fixo (se selecionado):", value="0", key="txt_val_fixo_qual") if metodo == "fixo" else ""
                params_regra["metodo"] = metodo
                params_regra["valor_fixo"] = val_fixo
            elif tipo_regra == "mapear_valor":
                val_de = st.text_input("Substituir o valor:", value="", key="txt_map_de_qual")
                val_para = st.text_input("Pelo novo valor:", value="", key="txt_map_para_qual")
                params_regra["de"] = val_de
                params_regra["para"] = val_para
            elif tipo_regra == "renomear_coluna":
                novo_nome = st.text_input("Novo nome da coluna:", value="", key="txt_renomear_para_qual")
                params_regra = {"de": col_escolhida, "para": novo_nome}
            elif tipo_regra == "coluna_calculada":
                col_b = st.selectbox("Segunda Coluna:", list(df_atual.columns), key="sb_col_b_qual")
                op = st.selectbox("Operação:", ["*", "+", "-", "/"], key="sb_op_calc_qual")
                nome_nova = st.text_input("Nome da Nova Coluna:", value="nova_metrica", key="txt_nome_nova_col_qual")
                params_regra = {"nome_coluna": nome_nova, "coluna_a": col_escolhida, "operacao": op, "coluna_b": col_b}
            elif tipo_regra == "filtrar_linhas":
                op_filtro = st.selectbox("Critério:", ["igual", "diferente", "maior", "menor", "contem"], key="sb_op_filtro_qual")
                val_filtro = st.text_input("Valor de Referência:", value="", key="txt_val_filtro_qual")
                params_regra["operador"] = op_filtro
                params_regra["valor"] = val_filtro
            elif tipo_regra == "converter_tipo":
                alvo = st.selectbox("Converter para:", ["inteiro", "decimal", "data", "texto"], key="sb_tipo_alvo_qual")
                params_regra["tipo_alvo"] = alvo

            if st.button("➕ Adicionar e Aplicar Regra Manual", key="btn_add_regra_qual"):
                st.session_state.motor_regras.adicionar_regra(tipo_regra, nome_r, params_regra)
                df_atual, _ = st.session_state.motor_regras.aplicar_todas(df_atual)
                st.session_state.df_customizado = df_atual
                st.success(f"Regra '{nome_r}' aplicada!")
                st.rerun()

        with c_r2:
            st.markdown("**Regras Ativas na Sessão (R3):**")
            regras_ativas = st.session_state.motor_regras.listar_regras()
            if not regras_ativas:
                st.caption("Nenhuma regra de usuário ativa.")
            for r in regras_ativas:
                st.markdown(f"• **{r['nome']}** (`{r['tipo']}`) — *{'Ativa' if r.get('ativa', True) else 'Inativa'}*")

            st.markdown("---")
            st.markdown("**Exportação & Importação JSON (R5):**")
            json_regras = st.session_state.motor_regras.exportar_regras_json()
            st.download_button(
                "💾 Exportar Regras (.JSON)",
                data=json_regras,
                file_name="regras_etl_grao_nobre.json",
                mime="application/json",
                key="btn_exp_json_qual"
            )
            arq_json = st.file_uploader("Importar Regras (.JSON):", type=["json"], key="up_regras_json_qual")
            if arq_json:
                qtd_imp = st.session_state.motor_regras.importar_regras_json(arq_json.read().decode("utf-8"))
                st.success(f"{qtd_imp} regras importadas com sucesso!")
                st.rerun()

    st.markdown("---")

    # -------------------------------------------------------------------------
    # 4. ANÁLISE DE COMPLETUDE: O QUE ESTÁ FALTANDO? (C1 a C6)
    # -------------------------------------------------------------------------
    st.subheader("🔍 Análise de Completude dos Indicadores do Dashboard (C1 a C6)")
    st.markdown("A aplicação confronta os dados tratados com os requisitos de cada indicador do BI e diagnostica o status operacional:")

    df_secundario = st.session_state.get("df_secundario", None)
    chave_join = ("cidade", "cidade") if "cidade" in df_atual.columns and df_secundario is not None and "cidade" in df_secundario.columns else None

    relatorio_completude = st.session_state.analisador_completude.avaliar_completude(
        df_vendas=df_atual,
        df_secundario=df_secundario,
        chave_join=chave_join
    )

    for item in relatorio_completude:
        status = item["status"]
        if status == "PRONTO":
            cor = "#2E7D32"
            bg = "#E8F5E9"
            icone = "✅"
        elif status == "PARCIAL":
            cor = "#E65100"
            bg = "#FFF3E0"
            icone = "⚠️"
        else:
            cor = "#C62828"
            bg = "#FFEBEE"
            icone = "🚨"

        st.markdown(
            f"<div style='border-left: 5px solid {cor}; background: {bg}; padding: 10px 14px; border-radius: 4px; margin-bottom: 8px;'>"
            f"<b>{icone} {item['nome']}</b> ({item['tipo']}) — <span style='color:{cor}; font-weight:bold;'>{status}</span><br>"
            f"<small>• <b>Causa:</b> {item['causa']}<br>"
            f"• <b>Sugestão de Correção:</b> {item['sugestao']}</small>"
            f"</div>",
            unsafe_allow_html=True
        )

    st.markdown("---")

    # -------------------------------------------------------------------------
    # 5. SINCRONIZAÇÃO COM O DASHBOARD E DOWNLOAD DO DADO TRATADO (I1, I2)
    # -------------------------------------------------------------------------
    c_sync1, c_sync2, c_sync3 = st.columns([1.5, 1.2, 1.3])

    with c_sync1:
        if st.button("🚀 Enviar Dados Tratados para o Dashboard", type="primary", key="btn_env_dash_qual"):
            st.session_state.df_base_ativa = df_atual.copy()
            st.success("Dashboard atualizado com sucesso com os dados tratados!")
            st.balloons()

    with c_sync2:
        if st.button("🔄 Restaurar Dados Padrão do Data Warehouse", key="btn_rest_dw_qual"):
            st.session_state.df_base_ativa = df_dw_padrao.copy()
            st.session_state.df_customizado = None
            st.session_state.nome_fonte_ativa = "Data Warehouse Consolidado (dw_grao_nobre.db)"
            st.info("Restaurado para a base consolidada padrão do Data Warehouse.")
            st.rerun()

    with c_sync3:
        csv_tratado = df_atual.to_csv(index=False, sep=";").encode("utf-8-sig")
        st.download_button(
            label="📥 Baixar Dado Tratado (CSV)",
            data=csv_tratado,
            file_name="dados_tratados_etl_inteligente.csv",
            mime="text/csv",
            key="btn_down_csv_qual",
            help="Requisito I2: Permite baixar os dados higienizados em CSV."
        )

    return df_atual


# =============================================================================
# FUNÇÃO LEGADA COMPATÍVEL (SUB-ABAS PARA CHAMADAS QUE USAM O MÓDULO ÚNICO)
# =============================================================================
def renderizar_modulo_etl_completo(df_atual: pd.DataFrame, df_dw_padrao: pd.DataFrame) -> pd.DataFrame:
    """Wrapper retrocompatível que divide o ETL em duas sub-abas elegantes."""
    subtab_chat, subtab_qualidade = st.tabs([
        "💬 Copilot IA & Chatbot Conversacional",
        "⚙️ Ingestão de Fontes & Análise de Qualidade"
    ])
    with subtab_chat:
        df_atual = renderizar_aba_chatbot_ia(df_atual, df_dw_padrao)
    with subtab_qualidade:
        df_atual = renderizar_aba_ingestao_qualidade(df_atual, df_dw_padrao)
    return df_atual
