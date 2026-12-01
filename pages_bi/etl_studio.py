"""
Rota /etl: Estúdio de ETL & Copilot IA
Ambiente 100% dedicado à ingestão, higienização, transformação assistida por IA,
auditoria de completude e publicação de novos dashboards (Camada Ouro).
Não exibe KPIs nem filtros do Dashboard Executivo.
"""

import json
import pandas as pd
import streamlit as st

from etl_core.analise_completude import AnalisadorCompletudeBI
from etl_core.assistente_ia import AssistenteETLInteligente
from etl_core.motor_regras import MotorRegrasUsuario
from etl_core.normalizadores import executar_pipeline_etl_automatico
from etl_core.publicacao import publicar_dashboard


MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # 50 MB


def _inicializar_estado_etl():
    """Inicializa variáveis isoladas do Estúdio de ETL na sessão."""
    defaults = {
        "etl_df_bronze": None,
        "etl_df_prata_base": None,
        "etl_df_prata_final": None,
        "etl_logs_auto": [],
        "etl_nome_fonte": None,
        "etl_df_secundario_base": None,
        "etl_df_secundario": None,
        "etl_nome_secundaria": None,
        "etl_chave_join": None,
        "etl_regra_pendente": None,
        "etl_ultimo_publicado": None,
        "etl_nome_dashboard_input": "",
        "etl_remover_duplicatas": True,
        "etl_duplicatas_detectadas": 0,
    }
    for chave, valor in defaults.items():
        if chave not in st.session_state:
            st.session_state[chave] = valor

    if "etl_motor_regras" not in st.session_state or type(st.session_state.etl_motor_regras) is not MotorRegrasUsuario:
        regras_prev = st.session_state.etl_motor_regras.listar_regras() if "etl_motor_regras" in st.session_state else []
        motor_novo = MotorRegrasUsuario()
        motor_novo.regras = regras_prev
        st.session_state.etl_motor_regras = motor_novo
    if "etl_analisador" not in st.session_state or type(st.session_state.etl_analisador) is not AnalisadorCompletudeBI:
        st.session_state.etl_analisador = AnalisadorCompletudeBI()
    if "etl_assistente_ia" not in st.session_state or type(st.session_state.etl_assistente_ia) is not AssistenteETLInteligente:
        chave_prev = getattr(st.session_state.get("etl_assistente_ia"), "api_key", "") if "etl_assistente_ia" in st.session_state else ""
        st.session_state.etl_assistente_ia = AssistenteETLInteligente(api_key=chave_prev)
    if "etl_mensagens_chat" not in st.session_state:
        st.session_state.etl_mensagens_chat = [
            {
                "origem": "assistente",
                "texto": (
                    "👋 Olá! Sou o **Copilot de ETL & Assistente IA** da Grão Nobre.\n\n"
                    "Carregue uma planilha bruta na barra lateral (ou use um dos cenários rápidos) "
                    "e peça transformações em linguagem natural como:\n"
                    "• *'Preencha os nulos da coluna valor_r com a média'*\n"
                    "• *'Mapeie Campinas para Sudeste na coluna cidade'*\n"
                    "• *'Crie uma coluna total multiplicando qtd vezes valor_r'*\n"
                    "• *'O que falta para o dashboard?'*"
                ),
            }
        ]


def _resumir_tipo_dtype(dtype) -> str:
    """Converte o dtype do pandas em um rótulo amigável em português (U3)."""
    s = str(dtype).lower()
    if "int" in s:
        return "inteiro"
    if "float" in s:
        return "decimal"
    if "datetime" in s or "date" in s:
        return "data"
    if "bool" in s:
        return "booleano"
    return "texto"


def _ler_arquivo_upload(arquivo, key_aba: str) -> pd.DataFrame:
    """
    Valida (U4) e lê arquivo CSV (com detecção de delimitador/encoding U5)
    ou Excel multi-abas (U2), levantando ValueError amigável em caso de erro.
    """
    nome_lower = arquivo.name.lower()
    if not (nome_lower.endswith(".csv") or nome_lower.endswith(".xlsx")):
        raise ValueError(f"Formato não suportado ('{arquivo.name}'). Envie apenas arquivos .csv ou .xlsx.")

    tamanho = getattr(arquivo, "size", None)
    if tamanho == 0:
        raise ValueError(f"O arquivo '{arquivo.name}' está vazio (0 bytes).")
    if tamanho is not None and tamanho > MAX_UPLOAD_BYTES:
        raise ValueError(f"O arquivo '{arquivo.name}' excede o limite de 50 MB.")

    try:
        if nome_lower.endswith(".csv"):
            df = None
            for sep, enc in [
                (",", "utf-8"),
                (";", "utf-8"),
                ("\t", "utf-8"),
                (";", "latin1"),
                (",", "latin1"),
                (";", "cp1252"),
            ]:
                try:
                    arquivo.seek(0)
                    cand = pd.read_csv(arquivo, sep=sep, encoding=enc)
                    if cand.shape[1] > 1:
                        df = cand
                        break
                except Exception:
                    continue
            if df is None:
                arquivo.seek(0)
                df = pd.read_csv(arquivo, sep=None, engine="python")
        else:
            arquivo.seek(0)
            excel_file = pd.ExcelFile(arquivo)
            abas = excel_file.sheet_names
            if not abas:
                raise ValueError(f"O arquivo Excel '{arquivo.name}' não possui abas válidas.")
            aba_escolhida = abas[0]
            if len(abas) > 1:
                aba_escolhida = st.selectbox(
                    f"Aba de '{arquivo.name}':",
                    abas,
                    key=key_aba,
                )
            df = pd.read_excel(arquivo, sheet_name=aba_escolhida)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Arquivo '{arquivo.name}' corrompido ou ilegível: {exc}") from exc

    if df is None or df.empty or df.shape[1] == 0:
        raise ValueError(f"O arquivo '{arquivo.name}' não contém dados tabulares válidos (0 linhas ou 0 colunas).")

    return df


def _renderizar_previa_upload(df_lido: pd.DataFrame, nome_arquivo: str):
    """Exibe prévia das 5 primeiras linhas, dimensões e tipos inferidos antes de confirmar (U3)."""
    with st.expander(f"👁️ Prévia: {nome_arquivo} ({len(df_lido):,} × {len(df_lido.columns)})", expanded=True):
        st.caption(f"**Dimensões:** {len(df_lido):,} linhas × {len(df_lido.columns)} colunas")
        st.dataframe(df_lido.head(5), use_container_width=True, height=160)
        tipos_str = " · ".join(f"`{col}` ({_resumir_tipo_dtype(dt)})" for col, dt in df_lido.dtypes.items())
        st.caption(f"**Tipos inferidos:** {tipos_str}")


def _carregar_fonte_principal(df_bruto: pd.DataFrame, nome_fonte: str):
    """Registra a Camada Bronze intacta e executa o pipeline automático para a Prata Base."""
    duplicadas_qtd = int(df_bruto.duplicated().sum())
    st.session_state.etl_duplicatas_detectadas = duplicadas_qtd
    df_prata, logs = executar_pipeline_etl_automatico(
        df_bruto,
        remover_duplicatas=st.session_state.etl_remover_duplicatas,
    )
    st.session_state.etl_df_bronze = df_bruto.copy()
    st.session_state.etl_df_prata_base = df_prata.copy()
    st.session_state.etl_df_prata_final = df_prata.copy()
    st.session_state.etl_logs_auto = logs
    st.session_state.etl_nome_fonte = nome_fonte
    st.session_state.etl_motor_regras = MotorRegrasUsuario()
    st.session_state.etl_regra_pendente = None
    st.session_state.etl_ultimo_publicado = None
    nome_sugerido = nome_fonte.rsplit(".", 1)[0].replace("_", " ").title()
    st.session_state.etl_nome_dashboard_input = f"Dashboard — {nome_sugerido}"
    st.session_state.etl_mensagens_chat.append(
        {
            "origem": "assistente",
            "texto": (
                f"📥 Base **'{nome_fonte}'** carregada! "
                f"Foram preservadas **{len(df_bruto):,} linhas** na camada bruta e aplicadas "
                f"**{len(logs)} etapas automáticas** de higienização para a camada Prata "
                f"({len(df_prata):,} linhas × {len(df_prata.columns)} colunas)."
            ),
        }
    )


def _reexecutar_etl_automatico_principal():
    """Re-executa o pipeline automático na Camada Bronze respeitando a escolha de duplicatas (E9)."""
    df_bronze = st.session_state.etl_df_bronze
    if df_bronze is None:
        return
    df_prata, logs = executar_pipeline_etl_automatico(
        df_bronze,
        remover_duplicatas=st.session_state.etl_remover_duplicatas,
    )
    st.session_state.etl_df_prata_base = df_prata.copy()
    st.session_state.etl_logs_auto = logs
    _recomputar_prata_final()


def _recomputar_prata_final():
    """
    Recalcula deterministicamente a Prata Final (e Secundária, se vinculada) a partir da Prata Base + Regras Ativas (R4).
    Evita reaplicação cumulativa destrutiva sobre dados já transformados.
    """
    df_base = st.session_state.etl_df_prata_base
    if df_base is not None:
        nome_pri = st.session_state.etl_nome_fonte or "todas"
        df_final, _ = st.session_state.etl_motor_regras.aplicar_todas(df_base, nome_fonte=nome_pri)
        st.session_state.etl_df_prata_final = df_final

    df_sec_base = st.session_state.etl_df_secundario_base
    if df_sec_base is not None:
        nome_sec = st.session_state.etl_nome_secundaria or "todas"
        df_sec_final, _ = st.session_state.etl_motor_regras.aplicar_todas(df_sec_base, nome_fonte=nome_sec)
        st.session_state.etl_df_secundario = df_sec_final


def _detectar_chave_join(df_pri: pd.DataFrame, df_sec: pd.DataFrame) -> tuple[str, str] | None:
    """Identifica automaticamente a melhor chave comum entre base principal e secundária."""
    if df_pri is None or df_sec is None:
        return None
    cols_pri = set(df_pri.columns)
    cols_sec = set(df_sec.columns)
    comuns = list(cols_pri.intersection(cols_sec))
    if not comuns:
        return None
    for preferida in ["cidade", "id_cliente", "produto_sku", "uf", "cliente_uf"]:
        if preferida in comuns:
            return (preferida, preferida)
    return (comuns[0], comuns[0])


def _formatar_tooltip_prontidao(relatorio_completude: list[dict] | None) -> tuple[int, int, int, str]:
    """Agrupa os indicadores de BI em PRONTO, PARCIAL e IMPOSSÍVEL para o ícone de informação."""
    itens = relatorio_completude or []
    grupos = {"PRONTO": [], "PARCIAL": [], "IMPOSSÍVEL": []}
    for item in itens:
        status = item.get("status", "IMPOSSÍVEL")
        grupos.setdefault(status, []).append(item.get("nome", ""))

    icones = {"PRONTO": "✅", "PARCIAL": "⚠️", "IMPOSSÍVEL": "🚨"}
    blocos = []
    for cat in ("PRONTO", "PARCIAL", "IMPOSSÍVEL"):
        nomes = grupos[cat]
        linhas = "\n".join(f"- {n}" for n in nomes) if nomes else "- Nenhum"
        blocos.append(f"**{icones[cat]} {cat} ({len(nomes)}):**\n{linhas}")

    return len(grupos["PRONTO"]), len(grupos["PARCIAL"]), len(grupos["IMPOSSÍVEL"]), "\n\n".join(blocos)


def _renderizar_sidebar(relatorio_completude: list[dict] | None):
    """Sidebar exclusiva do Estúdio de ETL (zero filtros de dashboard)."""
    with st.sidebar:
        st.markdown("### 🧪 Estúdio de ETL & IA")
        st.caption("Camada de Engenharia & Qualidade de Dados")
        if st.button("🏠 Voltar ao Catálogo", use_container_width=True):
            st.switch_page("pages_bi/home.py")

        st.markdown("---")
        st.subheader("1. Fontes de Dados")

        arq_principal = st.file_uploader(
            "Planilha Principal (.csv ou .xlsx):",
            type=["csv", "xlsx"],
            key="up_etl_principal",
        )
        if arq_principal is not None:
            try:
                df_lido = _ler_arquivo_upload(arq_principal, key_aba="aba_etl_pri")
                _renderizar_previa_upload(df_lido, arq_principal.name)
                if st.button("⚙️ Carregar no Estúdio", type="primary", use_container_width=True):
                    _carregar_fonte_principal(df_lido, arq_principal.name)
                    st.rerun()
            except ValueError as err:
                st.error(f"❌ {err}")

        arq_sec = st.file_uploader(
            "Fonte Secundária para Join (opcional):",
            type=["csv", "xlsx"],
            key="up_etl_secundaria",
        )
        if arq_sec is not None:
            try:
                df_sec_lido = _ler_arquivo_upload(arq_sec, key_aba="aba_etl_sec")
                _renderizar_previa_upload(df_sec_lido, arq_sec.name)
                if st.button("🔗 Vincular Fonte Secundária", use_container_width=True):
                    df_sec_trat, _ = executar_pipeline_etl_automatico(df_sec_lido)
                    st.session_state.etl_df_secundario_base = df_sec_trat.copy()
                    st.session_state.etl_df_secundario = df_sec_trat.copy()
                    st.session_state.etl_nome_secundaria = arq_sec.name
                    _recomputar_prata_final()
                    st.rerun()
            except ValueError as err:
                st.error(f"❌ {err}")

        # U6: Gerenciar fontes carregadas (listar, renomear, substituir, remover)
        if st.session_state.etl_df_prata_final is not None or st.session_state.etl_df_secundario is not None:
            with st.expander("📂 Gerenciar Fontes Carregadas (U6)", expanded=False):
                st.caption("Para substituir uma fonte, envie um novo arquivo acima.")
                if st.session_state.etl_df_prata_final is not None:
                    st.markdown(f"**Principal:** `{st.session_state.etl_nome_fonte}` ({len(st.session_state.etl_df_prata_final):,} linhas)")
                    novo_nome_pri = st.text_input(
                        "Renomear Principal:",
                        value=st.session_state.etl_nome_fonte or "",
                        key="u6_ren_pri",
                    )
                    c_u1, c_u2 = st.columns(2)
                    if c_u1.button("✏️ Salvar", key="u6_btn_ren_pri", use_container_width=True):
                        if novo_nome_pri.strip():
                            st.session_state.etl_nome_fonte = novo_nome_pri.strip()
                            st.rerun()
                    if c_u2.button("🗑️ Remover", key="u6_btn_rem_pri", use_container_width=True):
                        st.session_state.etl_df_bronze = None
                        st.session_state.etl_df_prata_base = None
                        st.session_state.etl_df_prata_final = None
                        st.session_state.etl_logs_auto = []
                        st.session_state.etl_nome_fonte = None
                        st.session_state.etl_duplicatas_detectadas = 0
                        st.session_state.etl_regra_pendente = None
                        st.rerun()

                if st.session_state.etl_df_secundario is not None:
                    st.markdown("---")
                    st.markdown(f"**Secundária:** `{st.session_state.etl_nome_secundaria}` ({len(st.session_state.etl_df_secundario):,} linhas)")
                    novo_nome_sec = st.text_input(
                        "Renomear Secundária:",
                        value=st.session_state.etl_nome_secundaria or "",
                        key="u6_ren_sec",
                    )
                    c_s1, c_s2 = st.columns(2)
                    if c_s1.button("✏️ Salvar", key="u6_btn_ren_sec", use_container_width=True):
                        if novo_nome_sec.strip():
                            st.session_state.etl_nome_secundaria = novo_nome_sec.strip()
                            st.rerun()
                    if c_s2.button("🗑️ Remover", key="u6_btn_rem_sec", use_container_width=True):
                        st.session_state.etl_df_secundario_base = None
                        st.session_state.etl_df_secundario = None
                        st.session_state.etl_nome_secundaria = None
                        st.session_state.etl_chave_join = None
                        st.rerun()

        with st.expander("🧪 Cenários Rápidos de Teste", expanded=st.session_state.etl_df_prata_final is None):
            if st.button("📦 vendas_outubro.csv + cidades.xlsx", use_container_width=True):
                df_sujo = pd.read_csv("dados_teste/vendas_outubro.csv", sep=";", encoding="utf-8")
                df_cid = pd.read_excel("dados_teste/cidades.xlsx", sheet_name="Regioes")
                df_cid_trat, _ = executar_pipeline_etl_automatico(df_cid)
                st.session_state.etl_df_secundario_base = df_cid_trat.copy()
                st.session_state.etl_df_secundario = df_cid_trat.copy()
                st.session_state.etl_nome_secundaria = "cidades.xlsx (Regioes)"
                _carregar_fonte_principal(df_sujo, "vendas_outubro.csv")
                st.rerun()

            if st.button("✨ vendas_limpo.csv", use_container_width=True):
                df_limpo = pd.read_csv("dados_teste/vendas_limpo.csv", sep=",", encoding="utf-8")
                st.session_state.etl_df_secundario_base = None
                st.session_state.etl_df_secundario = None
                st.session_state.etl_nome_secundaria = None
                _carregar_fonte_principal(df_limpo, "vendas_limpo.csv")
                st.rerun()

            if st.button("⚠️ vendas_invalido_faltando_campos.csv", use_container_width=True):
                df_inv = pd.read_csv("dados_teste/vendas_invalido_faltando_campos.csv", sep=",", encoding="utf-8")
                st.session_state.etl_df_secundario_base = None
                st.session_state.etl_df_secundario = None
                st.session_state.etl_nome_secundaria = None
                _carregar_fonte_principal(df_inv, "vendas_invalido_faltando_campos.csv")
                st.rerun()

        st.markdown("---")
        st.subheader("2. Motor de IA")
        status_motor = st.session_state.etl_assistente_ia.obter_status_motor()
        st.caption(f"{status_motor['icone']} **{status_motor['modelo']}**")
        with st.expander("🔑 Configurar Gemini API", expanded=False):
            chave_atual = st.session_state.etl_assistente_ia.api_key
            if chave_atual:
                prefixo = chave_atual[:4]
                sufixo = chave_atual[-4:] if len(chave_atual) >= 8 else ""
                st.caption(f"Chave em uso: `{prefixo}••••{sufixo}` ({len(chave_atual)} chars)")

            chave_digitada = st.text_input(
                "Google Gemini API Key:",
                type="password",
                value=chave_atual,
                autocomplete="off",
                placeholder="Cole sua chave AIza... do AI Studio",
            )
            c_k1, c_k2 = st.columns(2)
            if c_k1.button("💾 Aplicar Chave", use_container_width=True):
                ok, msg_chave = st.session_state.etl_assistente_ia.definir_api_key(chave_digitada)
                if ok:
                    st.success(msg_chave)
                    st.rerun()
                else:
                    st.error(msg_chave)
            if c_k2.button("🗑️ Limpar", use_container_width=True):
                st.session_state.etl_assistente_ia.definir_api_key("")
                st.rerun()

        df_final = st.session_state.etl_df_prata_final
        if df_final is not None:
            st.markdown("---")
            st.subheader("3. Saúde do Pipeline")
            regras = st.session_state.etl_motor_regras.listar_regras()
            ativas = sum(1 for r in regras if r.get("ativa", True))
            prontos, parciais, impossiveis, tooltip_prontidao = _formatar_tooltip_prontidao(relatorio_completude)
            total_ind = len(relatorio_completude or [])

            c_m1, c_m2 = st.columns(2)
            c_m1.metric("Linhas Prata", f"{len(df_final):,}")
            c_m2.metric("Regras Ativas", ativas)
            st.metric("Prontidão BI", f"{prontos}/{total_ind} prontos", help=tooltip_prontidao)
            st.caption(f"✅ {prontos} PRONTO · ⚠️ {parciais} PARCIAL · 🚨 {impossiveis} IMPOSSÍVEL")

            st.markdown("---")
            st.subheader("4. Publicar Dashboard")
            nome_dash = st.text_input(
                "Nome do Novo Dashboard:",
                key="etl_nome_dashboard_input",
                placeholder="Ex: Vendas Outubro 2026",
            )
            if st.button("🚀 Gerar e Publicar Dashboard", type="primary", use_container_width=True):
                chave_join = _detectar_chave_join(df_final, st.session_state.etl_df_secundario)
                contrato = publicar_dashboard(
                    nome_dashboard=nome_dash,
                    df_prata=df_final,
                    fonte_origem=st.session_state.etl_nome_fonte or "Upload ETL",
                    relatorio_completude=relatorio_completude,
                    df_secundario=st.session_state.etl_df_secundario,
                    chave_join=chave_join,
                    regras_aplicadas=regras,
                )
                st.session_state.etl_ultimo_publicado = contrato
                st.session_state.dashboard_ativo_id = contrato["id"]
                st.success(f"Dashboard '{contrato['nome']}' salvo!")
                st.rerun()

            if st.session_state.etl_ultimo_publicado is not None:
                if st.button("📊 Abrir Dashboard Gerado", use_container_width=True):
                    st.session_state.dashboard_ativo_id = st.session_state.etl_ultimo_publicado["id"]
                    st.switch_page("pages_bi/dashboard.py")

            csv_tratado = df_final.to_csv(index=False, sep=";").encode("utf-8-sig")
            st.download_button(
                "📥 Baixar CSV Tratado",
                data=csv_tratado,
                file_name="dados_tratados_etl.csv",
                mime="text/csv",
                use_container_width=True,
            )


def _renderizar_onboarding():
    """Tela inicial do Estúdio quando nenhuma planilha foi carregada ainda."""
    st.info("Selecione uma planilha na barra lateral ou inicie imediatamente com um dos conjuntos de dados de demonstração abaixo:")

    c1, c2, c3 = st.columns(3)
    with c1:
        with st.container(border=True):
            st.markdown("#### 📦 Cenário Sujo + Join")
            st.caption("`vendas_outubro.csv` + `cidades.xlsx` — datas mistas, moedas R$, nulos, duplicata e Campinas órfã.")
            if st.button("Carregar Cenário Completo", key="onb_outubro", type="primary", use_container_width=True):
                df_sujo = pd.read_csv("dados_teste/vendas_outubro.csv", sep=";", encoding="utf-8")
                df_cid = pd.read_excel("dados_teste/cidades.xlsx", sheet_name="Regioes")
                df_cid_trat, _ = executar_pipeline_etl_automatico(df_cid)
                st.session_state.etl_df_secundario_base = df_cid_trat.copy()
                st.session_state.etl_df_secundario = df_cid_trat.copy()
                st.session_state.etl_nome_secundaria = "cidades.xlsx (Regioes)"
                _carregar_fonte_principal(df_sujo, "vendas_outubro.csv")
                st.rerun()

    with c2:
        with st.container(border=True):
            st.markdown("#### ✨ Cenário Limpo")
            st.caption("`vendas_limpo.csv` — dados já padronizados com região e vendedor para validação rápida.")
            if st.button("Carregar Vendas Limpo", key="onb_limpo", use_container_width=True):
                df_limpo = pd.read_csv("dados_teste/vendas_limpo.csv", sep=",", encoding="utf-8")
                st.session_state.etl_df_secundario_base = None
                st.session_state.etl_df_secundario = None
                st.session_state.etl_nome_secundaria = None
                _carregar_fonte_principal(df_limpo, "vendas_limpo.csv")
                st.rerun()

    with c3:
        with st.container(border=True):
            st.markdown("#### ⚠️ Cenário Incompleto")
            st.caption("`vendas_invalido_faltando_campos.csv` — demonstra bloqueio transparente na análise de completude.")
            if st.button("Carregar Base Inválida", key="onb_invalido", use_container_width=True):
                df_inv = pd.read_csv("dados_teste/vendas_invalido_faltando_campos.csv", sep=",", encoding="utf-8")
                st.session_state.etl_df_secundario_base = None
                st.session_state.etl_df_secundario = None
                st.session_state.etl_nome_secundaria = None
                _carregar_fonte_principal(df_inv, "vendas_invalido_faltando_campos.csv")
                st.rerun()


def _renderizar_subaba_copilot(df_final: pd.DataFrame, relatorio_completude: list[dict]):
    """Sub-aba dedicada ao Copilot IA, Prévia Antes/Depois e Pipeline de Regras."""
    col_chat, col_painel = st.columns([1.45, 1.0])

    with col_chat:
        st.markdown("#### 🗨️ Conversa com o Copilot")

        # Atalhos de perguntas rápidas contextuais
        c_chip1, c_chip2, c_chip3 = st.columns(3)
        prompt_rapido = None
        if c_chip1.button("🔍 O que falta para o BI?", use_container_width=True):
            prompt_rapido = "O que falta para o dashboard?"
        if c_chip2.button("❓ Quais colunas têm nulos?", use_container_width=True):
            prompt_rapido = "Quais colunas têm valores nulos?"
        if c_chip3.button("📏 Tamanho do dataset", use_container_width=True):
            prompt_rapido = "Quantas linhas e colunas tem o dataset?"

        for msg in st.session_state.etl_mensagens_chat:
            with st.chat_message(msg["origem"]):
                st.markdown(msg["texto"])
                if msg.get("aviso_motor"):
                    st.caption(msg["aviso_motor"])

        prompt_usuario = st.chat_input("Peça uma transformação ou diagnóstico (ex: 'Preencha os nulos da coluna valor_r com a média')...")
        entrada = prompt_rapido or prompt_usuario
        if entrada:
            st.session_state.etl_mensagens_chat.append({"origem": "user", "texto": entrada})
            with st.spinner("Analisando dados com IA..."):
                interpretacao = st.session_state.etl_assistente_ia.interpretar_comando_usuario(
                    entrada,
                    df_final,
                    relatorio_completude=relatorio_completude,
                    df_secundario=st.session_state.etl_df_secundario,
                )

            if interpretacao.get("sucesso"):
                st.session_state.etl_regra_pendente = {
                    "tipo": interpretacao["tipo"],
                    "nome": interpretacao["nome"],
                    "parametros": interpretacao["parametros"],
                }
                st.session_state.etl_mensagens_chat.append(
                    {
                        "origem": "assistente",
                        "texto": interpretacao["resposta_ia"] + "\n\n*(Confira o impacto e aplique ou descarte a regra no painel à direita)*",
                        "aviso_motor": interpretacao.get("aviso_motor"),
                    }
                )
            else:
                st.session_state.etl_mensagens_chat.append(
                    {
                        "origem": "assistente",
                        "texto": interpretacao["resposta_ia"],
                        "aviso_motor": interpretacao.get("aviso_motor"),
                    }
                )
            st.rerun()

    with col_painel:
        st.markdown("#### ⚡ Ações, Sugestões & Regras")

        regra_pend = st.session_state.etl_regra_pendente
        if regra_pend:
            _, meta = st.session_state.etl_motor_regras.aplicar_uma_regra(df_final, regra_pend)
            with st.container(border=True):
                st.warning(f"**Regra Proposta:** {regra_pend['nome']}")
                st.metric("Linhas afetadas pela regra", f"{meta['linhas_afetadas']:,}".replace(",", "."))

                c_b1, c_b2 = st.columns(2)
                if c_b1.button("✅ Aplicar", type="primary", use_container_width=True):
                    st.session_state.etl_motor_regras.adicionar_regra(
                        tipo=regra_pend["tipo"],
                        nome=regra_pend["nome"],
                        parametros=regra_pend["parametros"],
                    )
                    _recomputar_prata_final()
                    st.session_state.etl_regra_pendente = None
                    st.session_state.etl_mensagens_chat.append(
                        {
                            "origem": "assistente",
                            "texto": f"✅ Regra **'{regra_pend['nome']}'** adicionada ao pipeline e aplicada!",
                        }
                    )
                    st.rerun()

                if c_b2.button("❌ Descartar", use_container_width=True):
                    st.session_state.etl_regra_pendente = None
                    st.rerun()
        else:
            st.info("Peça uma regra no chat ao lado ou clique em uma sugestão proativa abaixo.")

        st.markdown("---")
        st.markdown("##### 💡 Sugestões Proativas da IA (B1)")
        sugestoes = st.session_state.etl_assistente_ia.gerar_sugestoes_proativas(df_final)
        if sugestoes:
            for idx, sug in enumerate(sugestoes[:3]):
                with st.container(border=True):
                    st.markdown(f"**{sug['titulo']}**")
                    st.caption(sug["explicacao"])
                    if st.button(f"✨ Preparar Regra", key=f"btn_sug_etl_{idx}", use_container_width=True):
                        st.session_state.etl_regra_pendente = {
                            "tipo": sug["tipo"],
                            "nome": sug["titulo"],
                            "parametros": sug["parametros"],
                        }
                        st.rerun()
        else:
            st.caption("Nenhuma anomalia imediata detectada nas colunas atuais.")

        st.markdown("---")
        st.markdown("##### 🧾 Pipeline de Regras Ativas")
        regras = st.session_state.etl_motor_regras.listar_regras()
        if not regras:
            st.caption("Nenhuma regra customizada adicionada ainda.")
        else:
            for r in regras:
                ativa = r.get("ativa", True)
                fonte_tag = r.get("fonte", "todas")
                c_r1, c_r2, c_r3, c_r4 = st.columns([3, 0.7, 0.7, 0.7])
                c_r1.markdown(f"{'🟢' if ativa else '⏸️'} **{r['nome']}** (`{r['tipo']}` · *{fonte_tag}*)")
                if c_r2.button("⏯️", key=f"tgl_{r['id']}", help="Ativar/Pausar"):
                    st.session_state.etl_motor_regras.alternar_status_regra(r["id"])
                    _recomputar_prata_final()
                    st.rerun()
                if c_r3.button("⬆️", key=f"up_{r['id']}", help="Mover para cima"):
                    st.session_state.etl_motor_regras.mover_regra(r["id"], -1)
                    _recomputar_prata_final()
                    st.rerun()
                if c_r4.button("🗑️", key=f"del_{r['id']}", help="Remover regra"):
                    st.session_state.etl_motor_regras.remover_regra(r["id"])
                    _recomputar_prata_final()
                    st.rerun()


def _renderizar_subaba_engenharia(df_bronze: pd.DataFrame, df_final: pd.DataFrame):
    """Sub-aba de inspeção Bronze vs Prata, Logs E1-E9, Perfil C1 e Construtor Manual."""
    st.subheader("🪵 Camada Bruta (Bronze) vs Camada Tratada (Prata)")
    c_b, c_p = st.columns(2)
    with c_b:
        st.markdown("**Dados Brutos Originais (Intactos):**")
        st.dataframe(df_bronze, use_container_width=True, height=220)
    with c_p:
        st.markdown("**Dados Tratados Atuais (Prata):**")
        st.dataframe(df_final, use_container_width=True, height=220)

    st.markdown("---")
    st.subheader("📋 Log de Transformações Automáticas (E1 a E9)")

    # E9: Sinalização de duplicatas com escolha explícita do usuário
    dup_qtd = st.session_state.etl_duplicatas_detectadas
    if dup_qtd > 0:
        st.warning(f"⚠️ **E9 — Duplicatas detectadas na camada bruta:** {dup_qtd} linha(s) idêntica(s) encontrada(s).")
        remover_dup = st.checkbox(
            f"Remover {dup_qtd} linha(s) duplicada(s) da camada Prata",
            value=st.session_state.etl_remover_duplicatas,
            key="chk_e9_remover_dup",
        )
        if remover_dup != st.session_state.etl_remover_duplicatas:
            st.session_state.etl_remover_duplicatas = remover_dup
            _reexecutar_etl_automatico_principal()
            st.rerun()

    logs = st.session_state.etl_logs_auto
    if logs:
        cols_log = st.columns(3)
        for idx, item in enumerate(logs):
            with cols_log[idx % 3]:
                st.info(
                    f"**{item['regra']}**\n\n"
                    f"{item['detalhe']}\n\n"
                    f"• *Antes:* `{item['exemplo_antes']}`\n\n"
                    f"• *Depois:* `{item['exemplo_depois']}`\n\n"
                    f"• *Alterações:* **{item['qtd_alterada']}**"
                )
    else:
        st.info("Nenhuma transformação automática registrada.")

    st.markdown("---")
    st.subheader("📊 Perfil de Qualidade por Coluna (C1)")
    perfil = st.session_state.etl_analisador.gerar_perfil_qualidade(df_final)
    if perfil:
        st.dataframe(pd.DataFrame(perfil), use_container_width=True, hide_index=True)

    st.markdown("---")
    st.subheader("🛠️ Construtor Manual de Regras & JSON (R1 a R5)")
    c_m1, c_m2 = st.columns([1.4, 1.0])

    with c_m1:
        # R4: Escopo de aplicação (fonte específica ou todas as fontes)
        opcoes_fonte = ["todas"]
        if st.session_state.etl_nome_fonte:
            opcoes_fonte.append(st.session_state.etl_nome_fonte)
        if st.session_state.etl_nome_secundaria:
            opcoes_fonte.append(st.session_state.etl_nome_secundaria)

        escopo_fonte = st.selectbox(
            "Aplicar regra em (R4):",
            opcoes_fonte,
            format_func=lambda f: "Todas as fontes carregadas" if f == "todas" else f"Somente: {f}",
            key="man_escopo_fonte",
        )

        # Colunas disponíveis de acordo com o escopo escolhido
        if escopo_fonte == st.session_state.etl_nome_secundaria and st.session_state.etl_df_secundario is not None:
            cols_disponiveis = list(st.session_state.etl_df_secundario.columns)
        elif escopo_fonte == "todas" and st.session_state.etl_df_secundario is not None:
            cols_disponiveis = list(dict.fromkeys(list(df_final.columns) + list(st.session_state.etl_df_secundario.columns)))
        else:
            cols_disponiveis = list(df_final.columns)

        tipo_regra = st.selectbox(
            "Tipo de Operação:",
            ["preencher_nulos", "mapear_valor", "renomear_coluna", "coluna_calculada", "filtrar_linhas", "converter_tipo"],
            key="man_tipo_regra",
        )
        nome_r = st.text_input("Nome da Regra:", value=f"Regra {tipo_regra}", key="man_nome_regra")
        col_alvo = st.selectbox("Coluna Alvo:", cols_disponiveis, key="man_col_alvo")
        params = {"coluna": col_alvo}

        if tipo_regra == "preencher_nulos":
            met = st.selectbox("Método:", ["media", "mediana", "moda", "nao_informado", "fixo"], key="man_met")
            val_fixo = st.text_input("Valor Fixo:", value="0", key="man_fixo") if met == "fixo" else ""
            params.update({"metodo": met, "valor_fixo": val_fixo})
        elif tipo_regra == "mapear_valor":
            params["de"] = st.text_input("Substituir valor:", key="man_de")
            params["para"] = st.text_input("Pelo novo valor:", key="man_para")
        elif tipo_regra == "renomear_coluna":
            params = {"de": col_alvo, "para": st.text_input("Novo nome:", key="man_ren")}
        elif tipo_regra == "coluna_calculada":
            col_b = st.selectbox("Segunda Coluna:", cols_disponiveis, key="man_col_b")
            op = st.selectbox("Operação:", ["*", "+", "-", "/"], key="man_op")
            nova_c = st.text_input("Nome da Nova Coluna:", value="nova_metrica", key="man_nova_c")
            params = {"nome_coluna": nova_c, "coluna_a": col_alvo, "operacao": op, "coluna_b": col_b}
        elif tipo_regra == "filtrar_linhas":
            params["operador"] = st.selectbox("Critério:", ["igual", "diferente", "maior", "menor", "contem"], key="man_f_op")
            params["valor"] = st.text_input("Valor de Referência:", key="man_f_val")
        elif tipo_regra == "converter_tipo":
            params["tipo_alvo"] = st.selectbox("Tipo Alvo:", ["inteiro", "decimal", "data", "texto"], key="man_conv")

        if st.button("➕ Adicionar e Aplicar Regra Manual", type="primary"):
            st.session_state.etl_motor_regras.adicionar_regra(
                tipo_regra,
                nome_r,
                params,
                fonte=escopo_fonte,
            )
            _recomputar_prata_final()
            st.success(f"Regra '{nome_r}' aplicada em '{escopo_fonte}'!")
            st.rerun()

    with c_m2:
        st.markdown("**Exportar / Importar Regras (.JSON):**")
        json_regras = st.session_state.etl_motor_regras.exportar_regras_json(incluir_metadados=True)
        st.download_button(
            "💾 Exportar Regras (.JSON)",
            data=json_regras,
            file_name="regras_etl_grao_nobre.json",
            mime="application/json",
            use_container_width=True,
        )
        arq_json = st.file_uploader("Importar Regras (.JSON):", type=["json"], key="man_up_json")
        if arq_json is not None and st.button("📥 Aplicar JSON Importado", use_container_width=True):
            qtd = st.session_state.etl_motor_regras.importar_regras_json(arq_json.read().decode("utf-8"))
            _recomputar_prata_final()
            st.success(f"{qtd} regra(s) importada(s) e aplicada(s)!")
            st.rerun()


def _renderizar_subaba_completude(df_final: pd.DataFrame, relatorio_completude: list[dict]):
    """Sub-aba de auditoria C1-C6 e validação de Join antes de gerar o Dashboard."""
    st.subheader("✅ Auditoria de Completude dos Indicadores do Dashboard (C1 a C6)")

    df_sec = st.session_state.etl_df_secundario
    if df_sec is not None:
        st.markdown(f"**🔗 Fonte Secundária Vinculada:** `{st.session_state.etl_nome_secundaria}` ({len(df_sec)} linhas)")
        c_j1, c_j2 = st.columns(2)
        chave_auto = _detectar_chave_join(df_final, df_sec)
        idx_pri = list(df_final.columns).index(chave_auto[0]) if chave_auto and chave_auto[0] in df_final.columns else 0
        idx_sec = list(df_sec.columns).index(chave_auto[1]) if chave_auto and chave_auto[1] in df_sec.columns else 0
        col_pri = c_j1.selectbox("Chave na Base Principal:", list(df_final.columns), index=idx_pri)
        col_sec = c_j2.selectbox("Chave na Base Secundária:", list(df_sec.columns), index=idx_sec)
        chave_join = (col_pri, col_sec)
        st.session_state.etl_chave_join = chave_join
        relatorio_completude = st.session_state.etl_analisador.avaliar_completude(
            df_vendas=df_final,
            df_secundario=df_sec,
            chave_join=chave_join,
        )

    # C6: Exportação do Relatório de Completude (CSV e JSON)
    if relatorio_completude:
        df_relatorio = pd.DataFrame(relatorio_completude)
        csv_rel = df_relatorio.to_csv(index=False, sep=";").encode("utf-8-sig")
        json_rel = json.dumps(
            {
                "fonte_principal": st.session_state.etl_nome_fonte,
                "fonte_secundaria": st.session_state.etl_nome_secundaria,
                "indicadores": relatorio_completude,
            },
            indent=2,
            ensure_ascii=False,
        ).encode("utf-8")
        c_exp1, c_exp2, _ = st.columns([1.2, 1.2, 2])
        c_exp1.download_button(
            "📥 Exportar Completude (.CSV)",
            data=csv_rel,
            file_name="relatorio_completude_bi.csv",
            mime="text/csv",
            use_container_width=True,
        )
        c_exp2.download_button(
            "📥 Exportar Completude (.JSON)",
            data=json_rel,
            file_name="relatorio_completude_bi.json",
            mime="application/json",
            use_container_width=True,
        )

    for item in relatorio_completude:
        status = item["status"]
        if status == "PRONTO":
            cor, bg, icone = "#2E7D32", "#E8F5E9", "✅"
        elif status == "PARCIAL":
            cor, bg, icone = "#E65100", "#FFF3E0", "⚠️"
        else:
            cor, bg, icone = "#C62828", "#FFEBEE", "🚨"

        st.markdown(
            f"<div style='border-left: 5px solid {cor}; background: {bg}; padding: 10px 14px; border-radius: 6px; margin-bottom: 8px;'>"
            f"<b>{icone} {item['nome']}</b> ({item['tipo']}) — <span style='color:{cor}; font-weight:bold;'>{status}</span><br>"
            f"<small>• <b>Causa:</b> {item['causa']}<br>"
            f"• <b>Sugestão:</b> {item['sugestao']}</small>"
            f"</div>",
            unsafe_allow_html=True,
        )


def main():
    _inicializar_estado_etl()

    df_final = st.session_state.etl_df_prata_final
    df_bronze = st.session_state.etl_df_bronze
    df_sec = st.session_state.etl_df_secundario

    relatorio_completude = None
    if df_final is not None:
        chave_join = st.session_state.etl_chave_join or _detectar_chave_join(df_final, df_sec)
        relatorio_completude = st.session_state.etl_analisador.avaliar_completude(
            df_vendas=df_final,
            df_secundario=df_sec,
            chave_join=chave_join,
        )

    _renderizar_sidebar(relatorio_completude)

    st.markdown('<div class="main-title">🧪 Estúdio de ETL & Copilot IA</div>', unsafe_allow_html=True)
    if df_final is None:
        st.markdown(
            '<div class="sub-title">Etapa 1 — Ingestão, higienização assistida por IA e auditoria de completude antes da publicação no Dashboard.</div>',
            unsafe_allow_html=True,
        )
        st.markdown("---")
        _renderizar_onboarding()
        return

    prontos = sum(1 for r in relatorio_completude if r["status"] == "PRONTO")
    sec_txt = st.session_state.etl_nome_secundaria or "Nenhuma"
    st.markdown(
        f'<div class="sub-title">Base ativa: <code>{st.session_state.etl_nome_fonte}</code> | '
        f'Secundária: <code>{sec_txt}</code> | '
        f'Dimensão: <b>{len(df_final):,} linhas × {len(df_final.columns)} colunas</b> | '
        f'Prontidão BI: <b>{prontos}/{len(relatorio_completude)}</b></div>',
        unsafe_allow_html=True,
    )
    st.markdown("---")

    sub_copilot, sub_engenharia, sub_completude = st.tabs([
        "💬 Copilot IA & Regras Guiadas",
        "🔍 Bronze vs Prata & Construtor Manual",
        "✅ Auditoria de Completude (C1–C6)",
    ])

    with sub_copilot:
        _renderizar_subaba_copilot(df_final, relatorio_completude)
    with sub_engenharia:
        _renderizar_subaba_engenharia(df_bronze, df_final)
    with sub_completude:
        _renderizar_subaba_completude(df_final, relatorio_completude)


main()
