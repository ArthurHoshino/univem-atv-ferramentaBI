"""
Assistente Conversacional de ETL e Sugestões Inteligentes (B1 + Chatbot)
Trabalho de Conclusão de Business Intelligence - Desafio Extra de ETL Inteligente
Suporta integração com LLM Real (Google Gemini 2.5 Flash) e Motor Semântico Local Offline.
"""

import os
import re
import json
import pandas as pd
import numpy as np

try:
    from google import genai
    from google.genai import types
    HAS_GENAI_LIB = True
except ImportError:
    HAS_GENAI_LIB = False


class AssistenteETLInteligente:
    """
    Interpreta comandos em linguagem natural para construir e sugerir regras de ETL.
    Opera em modo Dual-Engine:
    1. IA Generativa Real: Conexão direta com Google Gemini 2.5 Flash (via google-genai)
       quando uma chave de API for informada.
    2. Motor Heurístico / Semântico Local: Processamento determinístico de PLN com regex,
       sinônimos e análise exploratória de dados, garantindo funcionamento 100% offline.
    """
    def __init__(self, api_key: str = None):
        raw_key = api_key or os.environ.get("GEMINI_API_KEY", "")
        ok, limpa, _ = self._limpar_e_validar_api_key(raw_key)
        self.api_key = limpa if ok else ""
        self.modelo_ativo: str | None = None
        self._api_version_ativa: str | None = None

    @staticmethod
    def _limpar_e_validar_api_key(api_key: str) -> tuple[bool, str, str]:
        """Remove caracteres invisíveis e valida se a chave está em ASCII puro."""
        if not api_key:
            return True, "", "Chave removida (modo local offline ativo)."
        limpa = re.sub(r"[\u200b-\u200d\ufeff\r\n]", "", str(api_key)).strip()
        if not limpa:
            return True, "", "Chave removida (modo local offline ativo)."
        if not limpa.isascii() or any(c.isspace() for c in limpa):
            return (
                False,
                "",
                "A chave informada contém caracteres inválidos (acentos, emojis ou espaços). "
                "Cole apenas a chave ASCII do Google AI Studio (ex.: começa com 'AIza...').",
            )
        return True, limpa, "Chave da API do Gemini atualizada com sucesso!"

    def definir_api_key(self, api_key: str) -> tuple[bool, str]:
        """Valida e atualiza a chave de API em tempo de execução."""
        ok, limpa, msg = self._limpar_e_validar_api_key(api_key)
        if not ok:
            return False, msg
        self.api_key = limpa
        self.modelo_ativo = None
        self._api_version_ativa = None
        return True, msg

    def obter_status_motor(self) -> dict:
        """Retorna o estado operacional do motor de IA."""
        if HAS_GENAI_LIB and bool(self.api_key):
            modelo_label = self.modelo_ativo or "gemini-auto"
            return {
                "modo": "gemini_real",
                "modelo": f"Google Gemini ({modelo_label})",
                "descricao": "IA Generativa Real Conectada",
                "icone": "🟢"
            }
        return {
            "modo": "heuristico_offline",
            "modelo": "Motor Semântico Local (PLN Offline)",
            "descricao": "Modo Local Seguro (Sem custos / 100% Offline)",
            "icone": "⚪"
        }

    def gerar_sugestoes_proativas(self, df: pd.DataFrame) -> list[dict]:
        """
        Analisa o DataFrame recém-carregado e propõe regras automáticas recomendadas (Requisito B1).
        A IA propõe, o humano decide.
        """
        sugestoes = []
        if df is None or df.empty:
            return sugestoes

        # 1. Sugestão para nulos em colunas numéricas
        for col in df.columns:
            if pd.api.types.is_numeric_dtype(df[col]):
                nulos = int(df[col].isnull().sum())
                if nulos > 0:
                    media_val = round(float(df[col].mean()), 2) if not pd.isna(df[col].mean()) else 0.0
                    sugestoes.append({
                        "id": f"sug_nulos_{col}",
                        "titulo": f"Preencher {nulos} valores nulos em '{col}' com a média ({media_val})",
                        "tipo": "preencher_nulos",
                        "parametros": {"coluna": col, "metodo": "media"},
                        "explicacao": f"A coluna '{col}' possui {nulos} valores ausentes. Substituí-los pela média ({media_val}) evita distorções em agregações financeiras."
                    })

        # 2. Sugestão de cálculo de Faturamento / Receita se houver Qtd e Preço
        cols_lower = [c.lower() for c in df.columns]
        tem_qtd = next((c for c in df.columns if any(t in c.lower() for t in ['qtd', 'quantidade'])), None)
        tem_preco = next((c for c in df.columns if any(t in c.lower() for t in ['valor_r', 'valor', 'preco', 'preco_unitario'])), None)
        tem_faturamento = any(t in cols_lower for t in ['faturamento_liquido', 'total', 'receita'])

        if tem_qtd and tem_preco and not tem_faturamento:
            sugestoes.append({
                "id": "sug_col_faturamento",
                "titulo": f"Criar coluna 'faturamento_liquido' ({tem_qtd} × {tem_preco})",
                "tipo": "coluna_calculada",
                "parametros": {
                    "nome_coluna": "faturamento_liquido",
                    "coluna_a": tem_qtd,
                    "operacao": "*",
                    "coluna_b": tem_preco
                },
                "explicacao": "Multiplica a quantidade pelo preço unitário para gerar a receita total de cada pedido exigida pelos KPIs do Dashboard."
            })

        # 3. Sugestão de mapeamento de siglas comuns (ex: SP -> São Paulo)
        for col in df.columns:
            if df[col].dtype == object:
                valores_unicos = set(df[col].dropna().astype(str).str.strip().str.upper().unique())
                if 'SP' in valores_unicos:
                    sugestoes.append({
                        "id": f"sug_map_sp_{col}",
                        "titulo": f"Mapear sigla 'SP' para 'São Paulo' na coluna '{col}'",
                        "tipo": "mapear_valor",
                        "parametros": {"coluna": col, "de": "SP", "para": "São Paulo"},
                        "explicacao": f"Padroniza a sigla 'SP' para o nome do estado completo 'São Paulo' para harmonizar com a dimensão de regiões."
                    })

        # 4. Sugestão para resolver o registro órfão de Campinas (se aplicável)
        if "cidade" in df.columns:
            valores_cidade = set(df["cidade"].dropna().astype(str).str.strip().str.lower().unique())
            if "campinas" in valores_cidade and "regiao" not in df.columns:
                sugestoes.append({
                    "id": "sug_map_campinas",
                    "titulo": "Associar cidade 'Campinas' à macrorregião 'Sudeste'",
                    "tipo": "mapear_valor",
                    "parametros": {"coluna": "cidade", "de": "Campinas", "para": "Campinas (Sudeste)"},
                    "explicacao": "A cidade Campinas é um registro órfão na dimensão secundária cidades.xlsx. Mapear seu nome permite identificar a macrorregião no gráfico de vendas."
                })

        return sugestoes

    def interpretar_comando_usuario(
        self,
        mensagem: str,
        df: pd.DataFrame,
        api_key: str = None,
        relatorio_completude: list[dict] = None,
        df_secundario: pd.DataFrame = None
    ) -> dict:
        """
        Recebe a mensagem do usuário no chat e converte em uma proposta formal de regra ou resposta analítica.
        Tenta primeiro via IA Generativa Real (Gemini) se a chave estiver configurada;
        em caso de ausência ou falha de rede, aciona o Motor Heurístico Local Offline.
        """
        chave_bruta = api_key or self.api_key or os.environ.get("GEMINI_API_KEY", "")
        ok_chave, chave_usar, msg_chave = self._limpar_e_validar_api_key(chave_bruta)

        if chave_bruta and not ok_chave:
            res_offline = self._interpretar_offline(
                mensagem,
                df,
                relatorio_completude=relatorio_completude,
                df_secundario=df_secundario
            )
            res_offline["aviso_motor"] = f"⚠️ {msg_chave} O comando foi processado pelo motor local."
            return res_offline

        if HAS_GENAI_LIB and chave_usar:
            try:
                res_gemini = self._chamar_gemini_api(
                    mensagem,
                    df,
                    chave_usar,
                    relatorio_completude=relatorio_completude,
                    df_secundario=df_secundario
                )
                if res_gemini and "sucesso" in res_gemini:
                    return res_gemini
            except UnicodeEncodeError as e:
                res_offline = self._interpretar_offline(
                    mensagem,
                    df,
                    relatorio_completude=relatorio_completude,
                    df_secundario=df_secundario
                )
                res_offline["aviso_motor"] = (
                    f"⚠️ Erro de codificação ASCII ao enviar requisição ao Gemini ({e}; "
                    f"chave_ascii={chave_usar.isascii()}, tam={len(chave_usar)}). "
                    "O comando foi processado pelo motor local."
                )
                return res_offline
            except Exception as e:
                # Fallback transparente para o motor offline caso a chamada ao LLM oscile
                res_offline = self._interpretar_offline(
                    mensagem,
                    df,
                    relatorio_completude=relatorio_completude,
                    df_secundario=df_secundario
                )
                res_offline["aviso_motor"] = f"⚠️ Não foi possível conectar à API do Gemini ({e}). O comando foi processado pelo motor local."
                return res_offline

        return self._interpretar_offline(
            mensagem,
            df,
            relatorio_completude=relatorio_completude,
            df_secundario=df_secundario
        )

    def _listar_modelos_disponiveis(self, client) -> list[str]:
        """Consulta dinamicamente os modelos compatíveis com generateContent para a chave."""
        encontrados = []
        try:
            for m in client.models.list():
                acoes = getattr(m, "supported_actions", None) or []
                nome = getattr(m, "name", "") or ""
                if not nome or ("generateContent" not in acoes and "generatecontent" not in [a.lower() for a in acoes]):
                    continue
                nome_limpo = nome.replace("models/", "")
                if "gemini" in nome_limpo.lower():
                    encontrados.append(nome_limpo)
        except Exception:
            return []
        # Prioriza modelos Flash por menor latência
        encontrados.sort(key=lambda n: (0 if "flash" in n.lower() else 1, n))
        return encontrados

    @staticmethod
    def _extrair_json_resposta(texto: str) -> dict:
        """Faz parsing seguro de JSON mesmo se o modelo envolver em bloco markdown."""
        limpo = texto.strip()
        if limpo.startswith("```"):
            limpo = re.sub(r"^```(?:json)?\s*", "", limpo)
            limpo = re.sub(r"\s*```$", "", limpo)
        return json.loads(limpo)

    def _chamar_gemini_api(
        self,
        mensagem: str,
        df: pd.DataFrame,
        api_key: str,
        relatorio_completude: list[dict] = None,
        df_secundario: pd.DataFrame = None
    ) -> dict:
        """
        Invoca o modelo Google Gemini via biblioteca oficial google-genai,
        usando v1beta (e fallback para v1) com descoberta dinâmica de modelos.
        """
        # Prepara o resumo dos metadados do DataFrame para contextualizar o modelo
        resumo_colunas = []
        for col in df.columns:
            n_nulos = int(df[col].isnull().sum())
            resumo_colunas.append({
                "coluna": col,
                "tipo": str(df[col].dtype),
                "nulos": n_nulos,
                "amostra": [str(v) for v in df[col].dropna().head(3).tolist()]
            })

        contexto_completude = ""
        if relatorio_completude:
            resumo_comp = [
                {
                    "indicador": item["nome"],
                    "status": item["status"],
                    "causa": item["causa"],
                    "sugestao": item["sugestao"]
                }
                for item in relatorio_completude
            ]
            contexto_completude = f"\n- Diagnóstico de Completude para o Dashboard: {json.dumps(resumo_comp, ensure_ascii=False)}"

        contexto_sec = ""
        if df_secundario is not None:
            contexto_sec = f"\n- Fonte secundária carregada para Join ({len(df_secundario)} linhas): colunas {list(df_secundario.columns)}"

        prompt_sistema = f"""Você é o Copilot de Engenharia de Dados e ETL da plataforma Grão Nobre Cafés Especiais.
Sua missão é ajudar o usuário a limpar dados, tratar inconsistências e preparar planilhas para o Dashboard de Business Intelligence.

METADADOS DO DATASET ATUAL:
- Total de linhas: {len(df)}
- Colunas disponíveis: {json.dumps(resumo_colunas, ensure_ascii=False)}{contexto_completude}{contexto_sec}

TIPOS DE REGRAS DE ETL DISPONÍVEIS:
1. "preencher_nulos": parametros {{"coluna": "nome_col", "metodo": "media"|"mediana"|"moda"|"nao_informado"|"fixo", "valor_fixo": 0}}
2. "mapear_valor": parametros {{"coluna": "nome_col", "de": "valor_antigo", "para": "valor_novo"}}
3. "renomear_coluna": parametros {{"de": "nome_atual", "para": "novo_nome"}}
4. "coluna_calculada": parametros {{"nome_coluna": "nova_col", "coluna_a": "col_1", "operacao": "+"|"-"|"*"|"/", "coluna_b": "col_2"}}
5. "filtrar_linhas": parametros {{"coluna": "nome_col", "operador": "maior"|"menor"|"igual"|"diferente"|"contem", "valor": "parametro"}}
6. "converter_tipo": parametros {{"coluna": "nome_col", "tipo_alvo": "inteiro"|"decimal"|"data"|"texto"}}

INSTRUÇÕES DE RESPOSTA (FORMATO JSON OBRIGATÓRIO):
Se a mensagem do usuário pedir uma transformação, limpeza ou alteração nos dados:
{{
  "acao": "regra_etl",
  "tipo": "um dos tipos acima",
  "nome": "Título amigável da regra",
  "parametros": {{ ... }},
  "resposta_ia": "Explicação conversacional amigável detalhando a alteração que foi preparada e convidando o usuário a conferir a prévia de antes e depois."
}}

Se a mensagem for uma dúvida analítica, pergunta sobre o dataset, sobre completude ou sobre o negócio:
{{
  "acao": "resposta_geral",
  "resposta_ia": "Resposta conversacional completa, formatada em Markdown profissional, com insights diretos e orientações claras."
}}
"""

        modelos_prioritarios = [
            "gemini-3.8-flash",
            "gemini-3.5-flash-lite",
            "gemini-2.5-flash",
            "gemini-2.0-flash",
        ]
        if self.modelo_ativo:
            candidatos_base = [self.modelo_ativo] + [m for m in modelos_prioritarios if m != self.modelo_ativo]
        else:
            candidatos_base = list(modelos_prioritarios)

        api_ver = self._api_version_ativa or "v1beta"
        http_opts = types.HttpOptions(
            api_version=api_ver,
            timeout=12000,
            retry_options=types.HttpRetryOptions(attempts=1),
        )
        client = genai.Client(api_key=api_key, http_options=http_opts)

        # Descobre modelos realmente habilitados na chave na primeira chamada (máx. 1 listagem)
        candidatos = list(candidatos_base)
        if not self.modelo_ativo:
            disponiveis = self._listar_modelos_disponiveis(client)
            if disponiveis:
                priorizados = [m for m in candidatos_base if m in disponiveis]
                restantes = [m for m in disponiveis if m not in priorizados]
                candidatos = (priorizados + restantes)[:3]
            else:
                candidatos = candidatos_base[:2]

        response = None
        erros = []

        for modelo in candidatos:
            try:
                response = client.models.generate_content(
                    model=modelo,
                    contents=[prompt_sistema, f"Mensagem do usuário: {mensagem}"],
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.2,
                    ),
                )
                if response and response.text:
                    self.modelo_ativo = modelo
                    self._api_version_ativa = api_ver
                    break
            except Exception as e:
                err_str = str(e)
                erros.append(f"{modelo} ({api_ver}): {err_str}")
                # Só tenta próximo modelo se for 404/NOT_FOUND; falha rápido em rede, cota ou chave inválida
                if "404" not in err_str and "NOT_FOUND" not in err_str:
                    break
                continue

        if not response or not response.text:
            resumo_erro = erros[0] if erros else "Nenhum modelo do Gemini respondeu."
            raise RuntimeError(resumo_erro)

        dados_json = self._extrair_json_resposta(response.text)

        if dados_json.get("acao") == "regra_etl" and "tipo" in dados_json:
            return {
                "sucesso": True,
                "tipo": dados_json["tipo"],
                "nome": dados_json.get("nome", f"Regra {dados_json['tipo']}"),
                "parametros": dados_json.get("parametros", {}),
                "resposta_ia": dados_json.get("resposta_ia", "Regra preparada pela IA. Confira a prévia abaixo:"),
                "motor": "gemini_real"
            }
        else:
            return {
                "sucesso": False,
                "resposta_ia": dados_json.get("resposta_ia", dados_json.get("texto", "Análise concluída com sucesso.")),
                "motor": "gemini_real"
            }

    def _interpretar_offline(
        self,
        mensagem: str,
        df: pd.DataFrame,
        relatorio_completude: list[dict] = None,
        df_secundario: pd.DataFrame = None
    ) -> dict:
        """
        Processamento determinístico de PLN baseado em regras de gramática, regex
        e extração semântica com suporte a perguntas analíticas sobre os dados.
        """
        msg = mensagem.lower().strip()
        colunas_df = list(df.columns) if df is not None else []

        # 1. Comando: Preencher Nulos
        match_nulo = re.search(r'preench\w*\s+(?:os\s+)?(?:valores\s+)?nulos?\s+(?:d[ao]\s+coluna\s+)?([a-zA-Z0-9_]+)\s+com\s+(?:a\s+)?(m[eé]dia|mediana|moda|valor\s+fixo|zero|n[aã]o\s+informado)(?:\s+(?:de\s+)?([^\s]+))?', msg)
        if match_nulo:
            col_raw, metodo_raw, valor_ext = match_nulo.groups()
            col_alvo = self._encontrar_coluna_proxima(col_raw, colunas_df)
            if col_alvo:
                metodo = "media"
                if "mediana" in metodo_raw:
                    metodo = "mediana"
                elif "moda" in metodo_raw:
                    metodo = "moda"
                elif "zero" in metodo_raw:
                    metodo = "fixo"
                    valor_ext = 0
                elif "informado" in metodo_raw:
                    metodo = "nao_informado"
                else:
                    metodo = "media"

                return {
                    "sucesso": True,
                    "tipo": "preencher_nulos",
                    "nome": f"Preencher nulos em '{col_alvo}'",
                    "parametros": {"coluna": col_alvo, "metodo": metodo, "valor_fixo": valor_ext if valor_ext else 0},
                    "resposta_ia": f"Entendido! Preparei a regra para preencher os valores ausentes na coluna **{col_alvo}** utilizando o método **{metodo}**. Veja a prévia abaixo e confirme para aplicar.",
                    "motor": "heuristico_offline"
                }

        # 2. Comando: Mapear Valor (ex: 'mapeie SP para São Paulo na coluna Cidade')
        match_map = re.search(r'mape\w*\s+["\']?([^"\']+)["\']?\s+para\s+["\']?([^"\']+)["\']?(?:\s+n[ao]\s+coluna\s+([a-zA-Z0-9_]+))?', msg)
        if match_map:
            de_val, para_val, col_raw = match_map.groups()
            col_alvo = self._encontrar_coluna_proxima(col_raw, colunas_df) if col_raw else None
            if not col_alvo and df is not None:
                for c in colunas_df:
                    if (df[c].astype(str).str.strip().str.lower() == de_val.strip().lower()).any():
                        col_alvo = c
                        break
            if col_alvo:
                return {
                    "sucesso": True,
                    "tipo": "mapear_valor",
                    "nome": f"Mapear '{de_val}' -> '{para_val}' em {col_alvo}",
                    "parametros": {"coluna": col_alvo, "de": de_val.strip(), "para": para_val.strip()},
                    "resposta_ia": f"Perfeito! Identifiquei a substituição de **'{de_val}'** por **'{para_val}'** na coluna **{col_alvo}**. Confira a prévia comparativa abaixo:",
                    "motor": "heuristico_offline"
                }

        # 3. Comando: Renomear Coluna
        match_renomear = re.search(r'renome\w*\s+(?:a\s+coluna\s+)?([a-zA-Z0-9_]+)\s+para\s+([a-zA-Z0-9_]+)', msg)
        if match_renomear:
            de_col, para_col = match_renomear.groups()
            col_alvo = self._encontrar_coluna_proxima(de_col, colunas_df)
            if col_alvo:
                return {
                    "sucesso": True,
                    "tipo": "renomear_coluna",
                    "nome": f"Renomear '{col_alvo}' para '{para_col}'",
                    "parametros": {"de": col_alvo, "para": para_col.strip()},
                    "resposta_ia": f"Com certeza! Criei a regra para alterar o nome da coluna de **{col_alvo}** para **{para_col}**.",
                    "motor": "heuristico_offline"
                }

        # 4. Comando: Coluna Calculada
        match_calc = re.search(r'cri\w*\s+(?:uma\s+)?coluna\s+(?:chamada\s+)?([a-zA-Z0-9_]+)\s+(?:com\s+|sendo\s+|multiplicando\s+|somando\s+)?([a-zA-Z0-9_]+)\s*([\*\+\-\/xX]|vezes|menos|dividido\s+por|mais)\s*([a-zA-Z0-9_]+)', msg)
        if match_calc:
            nome_nova, c_a, op_raw, c_b = match_calc.groups()
            col_a = self._encontrar_coluna_proxima(c_a, colunas_df)
            col_b = self._encontrar_coluna_proxima(c_b, colunas_df)
            op = "*"
            if op_raw in ["+", "mais"]:
                op = "+"
            elif op_raw in ["-", "menos"]:
                op = "-"
            elif op_raw in ["/", "dividido por"]:
                op = "/"
            if col_a and col_b:
                return {
                    "sucesso": True,
                    "tipo": "coluna_calculada",
                    "nome": f"Calcular '{nome_nova}' = {col_a} {op} {col_b}",
                    "parametros": {"nome_coluna": nome_nova, "coluna_a": col_a, "operacao": op, "coluna_b": col_b},
                    "resposta_ia": f"Ótimo! Programei a criação da coluna calculada **{nome_nova}** realizando a operação: `{col_a} {op} {col_b}`.",
                    "motor": "heuristico_offline"
                }

        # 5. Comando: Filtrar Linhas
        match_filtro = re.search(r'filtr\w*\s+(?:apenas\s+)?(?:linhas?\s+onde\s+)?([a-zA-Z0-9_]+)\s+(for\s+)?(maior|menor|igual|diferente|cont[eé]m)(?:\s+(?:que|de|a))?\s+([^\s]+)', msg)
        if match_filtro:
            col_raw, _, op_raw, val_raw = match_filtro.groups()
            col_alvo = self._encontrar_coluna_proxima(col_raw, colunas_df)
            if col_alvo:
                op_map = {"maior": "maior", "menor": "menor", "igual": "igual", "diferente": "diferente", "contém": "contem", "contem": "contem"}
                return {
                    "sucesso": True,
                    "tipo": "filtrar_linhas",
                    "nome": f"Filtrar '{col_alvo}' {op_raw} {val_raw}",
                    "parametros": {"coluna": col_alvo, "operador": op_map.get(op_raw, "igual"), "valor": val_raw},
                    "resposta_ia": f"Pronto! Filtro configurado para manter apenas as linhas onde **{col_alvo}** {op_raw} **{val_raw}**.",
                    "motor": "heuristico_offline"
                }

        # 6. Perguntas Analíticas sobre o Dataset (Respostas Exploratórias com Dados Reais)
        if any(termo in msg for termo in ["quantas linhas", "tamanho", "dimensao", "registros"]):
            n_lin = len(df) if df is not None else 0
            n_col = len(df.columns) if df is not None else 0
            return {
                "sucesso": False,
                "resposta_ia": f"📊 **Estatística da Base:** A base atual possui **{n_lin:,} linhas** e **{n_col} colunas**.",
                "motor": "heuristico_offline"
            }

        if any(termo in msg for termo in ["quais colunas", "nomes das colunas", "campos"]):
            lista_cols = ", ".join([f"`{c}` ({df[c].dtype})" for c in df.columns]) if df is not None else "Nenhuma"
            return {
                "sucesso": False,
                "resposta_ia": f"📋 **Colunas Disponíveis:**\n\n{lista_cols}",
                "motor": "heuristico_offline"
            }

        if any(termo in msg for termo in ["nulos", "ausentes", "valores vazios"]):
            if df is not None:
                nulos_dict = {col: int(df[col].isnull().sum()) for col in df.columns if df[col].isnull().sum() > 0}
                if nulos_dict:
                    linhas_msg = [f"• **{k}**: {v} nulo(s) ({v/len(df)*100:.1f}%)" for k, v in nulos_dict.items()]
                    return {
                        "sucesso": False,
                        "resposta_ia": "🔍 **Diagnóstico de Valores Ausentes:**\n\n" + "\n".join(linhas_msg) + "\n\n*Sugestão:* Peça-me para preencher os nulos pela média ou com um valor fixo!",
                        "motor": "heuristico_offline"
                    }
                else:
                    return {
                        "sucesso": False,
                        "resposta_ia": "✅ **Excelente notícia:** A base atual não possui nenhum valor nulo nas colunas!",
                        "motor": "heuristico_offline"
                    }

        if any(termo in msg for termo in ["campinas", "orfao", "órfão", "orfaos", "órfãos", "regiao", "região"]):
            if relatorio_completude:
                orfaos_itens = [r for r in relatorio_completude if r.get("orfaos_detalhe")]
                if orfaos_itens:
                    item_orf = orfaos_itens[0]
                    return {
                        "sucesso": False,
                        "resposta_ia": (
                            f"🏙️ **Diagnóstico de Relacionamento ({item_orf['nome']}):**\n\n"
                            f"• **Status:** `{item_orf['status']}`\n"
                            f"• **Causa:** {item_orf['causa']}\n"
                            f"• **Sugestão:** {item_orf['sugestao']}"
                        ),
                        "motor": "heuristico_offline"
                    }
            return {
                "sucesso": False,
                "resposta_ia": (
                    "🏙️ **Diagnóstico sobre Campinas e Regiões:**\n\n"
                    "No arquivo de vendas, a cidade **Campinas** consta nos pedidos, porém ela **não existe** na dimensão de cidades (`cidades.xlsx`). "
                    "Isso gera um **registro órfão (16,7% de perda)** no gráfico de *Vendas por Região*.\n\n"
                    "💡 **Como resolver:** Você pode me pedir: *'Mapeie Campinas para Campinas (Sudeste) na coluna cidade'* "
                    "ou carregar uma versão atualizada da tabela de regiões!"
                ),
                "motor": "heuristico_offline"
            }

        # 7. Diagnóstico real de completude ou ajuda
        if any(termo in msg for termo in ["falta", "completude", "indicador", "dashboard", "pronto"]):
            if relatorio_completude:
                linhas = []
                for r in relatorio_completude:
                    icone = "✅" if r["status"] == "PRONTO" else ("⚠️" if r["status"] == "PARCIAL" else "🚨")
                    linhas.append(f"{icone} **{r['nome']}** (`{r['status']}`): {r['causa']}")
                prontos = sum(1 for r in relatorio_completude if r["status"] == "PRONTO")
                return {
                    "sucesso": False,
                    "resposta_ia": (
                        f"📋 **Auditoria de Completude Atual ({prontos}/{len(relatorio_completude)} indicadores 100% prontos):**\n\n"
                        + "\n".join(linhas)
                    ),
                    "motor": "heuristico_offline"
                }

        # 7b. Perguntas abertas sobre o que fazer a mais / sugestões nos dados
        if any(termo in msg for termo in ["fazer a mais", "poderia fazer", "sugest", "melhor", "recomenda", "proximo passo", "próximo passo"]):
            sugestoes = self.gerar_sugestoes_proativas(df)
            partes = ["💡 **Recomendações de Melhorias para a Base Atual:**"]
            if sugestoes:
                partes.append("\n**Ações rápidas detectadas:**")
                for s in sugestoes[:4]:
                    partes.append(f"• **{s['titulo']}** — {s['explicacao']}")
            if relatorio_completude:
                pendentes = [r for r in relatorio_completude if r["status"] != "PRONTO"]
                if pendentes:
                    partes.append("\n**Lacunas para o Dashboard:**")
                    for p in pendentes:
                        partes.append(f"• **{p['nome']}** (`{p['status']}`): {p['sugestao']}")
            if len(partes) == 1:
                partes.append("A base já está higienizada e sem anomalias críticas detectadas!")
            return {
                "sucesso": False,
                "resposta_ia": "\n".join(partes),
                "motor": "heuristico_offline"
            }

        if any(termo in msg for termo in ["funcionar", "ajuda", "o que fazer", "ola", "olá", "falta", "completude"]):
            return {
                "sucesso": False,
                "resposta_ia": (
                    "👋 Olá! Sou o seu **Copilot de ETL & Assistente de Dados com IA**.\n\n"
                    "💡 **O que você pode me pedir no chat:**\n"
                    "• *'Preencha os nulos da coluna valor_r com a média'*\n"
                    "• *'Mapeie Campinas para Sudeste na coluna cidade'*\n"
                    "• *'Renomeie a coluna data_da_venda para data_pedido'*\n"
                    "• *'Crie uma coluna total multiplicando qtd vezes valor_r'*\n"
                    "• *'Filtre apenas pedidos com valor maior que 500'*\n"
                    "• *'Quantas linhas tem o dataset?'* ou *'O que falta para o dashboard?'*\n\n"
                    "*(Dica: Para habilitar raciocínio generativo ilimitado, configure sua chave de API Gemini na barra lateral!)*"
                ),
                "motor": "heuristico_offline"
            }

        return {
            "sucesso": False,
            "resposta_ia": (
                f"Não compreendi a instrução exata: *'{mensagem}'*.\n\n"
                "Experimente formular de maneira direta, por exemplo:\n"
                "• *'Preencha os nulos da coluna valor_r com a média'*\n"
                "• *'Mapeie SP para São Paulo na coluna cidade'*\n"
                "• *'Renomeie a coluna X para Y'*\n\n"
                "*(Insira sua chave de API do Gemini para conversas livres e entendimento generativo de qualquer comando.)*"
            ),
            "motor": "heuristico_offline"
        }

    def _encontrar_coluna_proxima(self, nome_procurado: str, colunas_existentes: list[str]) -> str:
        """Localiza a coluna correspondente mesmo se o usuário digitar sem acentos ou sem underscores."""
        alvo = nome_procurado.lower().replace("_", "").replace(" ", "")
        for col in colunas_existentes:
            c_clean = col.lower().replace("_", "").replace(" ", "")
            if alvo == c_clean or alvo in c_clean or c_clean in alvo:
                return col
        return None
