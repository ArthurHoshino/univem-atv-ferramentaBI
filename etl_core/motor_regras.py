"""
Motor de Regras Criadas pelo Usuário (R1 a R5)
Trabalho de Conclusão de Business Intelligence - Desafio Extra de ETL Inteligente
"""

import json
import re
import pandas as pd
import numpy as np


class MotorRegrasUsuario:
    """
    Gerencia regras customizadas criadas pelo usuário sem necessidade de programação.
    Suporta exportação/importação em JSON, ordenação, ativação/desativação e prévias.
    """
    def __init__(self):
        self.regras: list[dict] = []

    def listar_regras(self) -> list[dict]:
        """Retorna a lista de regras cadastradas."""
        return self.regras

    def adicionar_regra(
        self,
        tipo: str,
        nome: str,
        parametros: dict,
        fonte: str = "todas",
        ativa: bool = True
    ) -> dict:
        """
        Adiciona uma nova regra ao motor.
        Tipos válidos (R1):
        - 'mapear_valor': substitui valores exatos (ex: 'SP' -> 'São Paulo')
        - 'renomear_coluna': altera o nome da coluna
        - 'converter_tipo': 'data', 'inteiro', 'decimal', 'texto'
        - 'preencher_nulos': 'fixo', 'media', 'mediana', 'moda', 'nao_informado'
        - 'filtrar_linhas': condicao ('maior', 'menor', 'igual', 'diferente', 'contem')
        - 'coluna_calculada': operacoes (ex: qtd * preco)
        - 'dividir_concatenar': split ou concat
        - 'regex_replace': substituicao por expressao regular
        """
        regra = {
            "id": f"regra_{len(self.regras) + 1}",
            "tipo": tipo,
            "nome": nome,
            "parametros": parametros,
            "fonte": fonte,
            "ativa": ativa
        }
        self.regras.append(regra)
        return regra

    def remover_regra(self, regra_id: str):
        self.regras = [r for r in self.regras if r["id"] != regra_id]

    def alternar_status_regra(self, regra_id: str):
        for r in self.regras:
            if r["id"] == regra_id:
                r["ativa"] = not r["ativa"]

    def reordenar_regras(self, nova_ordem_ids: list[str]):
        mapa_regras = {r["id"]: r for r in self.regras}
        self.regras = [mapa_regras[rid] for rid in nova_ordem_ids if rid in mapa_regras]

    def mover_regra(self, regra_id: str, direcao: int):
        """Move uma regra para cima (-1) ou para baixo (+1) na lista."""
        idx = next((i for i, r in enumerate(self.regras) if r["id"] == regra_id), None)
        if idx is None:
            return
        novo_idx = idx + direcao
        if 0 <= novo_idx < len(self.regras):
            self.regras[idx], self.regras[novo_idx] = self.regras[novo_idx], self.regras[idx]

    def exportar_regras_json(self, incluir_metadados: bool = False) -> str:
        """Exporta o conjunto de regras em formato JSON (Requisito R5)."""
        if incluir_metadados:
            payload = {
                "versao_schema": "2.0",
                "projeto": "Grao Nobre BI - ETL Inteligente",
                "regras": self.regras
            }
            return json.dumps(payload, indent=2, ensure_ascii=False)
        return json.dumps(self.regras, indent=2, ensure_ascii=False)

    def importar_regras_json(self, json_str: str) -> int:
        """Importa regras a partir de uma string JSON (lista direta ou objeto com chave 'regras')."""
        dados = json.loads(json_str)
        if isinstance(dados, dict) and isinstance(dados.get("regras"), list):
            novas = dados["regras"]
        elif isinstance(dados, list):
            novas = dados
        else:
            return 0
        for idx, r in enumerate(novas):
            if "id" not in r:
                r["id"] = f"regra_{idx + 1}"
            if "ativa" not in r:
                r["ativa"] = r.get("ativo", True)
        self.regras = novas
        return len(self.regras)

    def aplicar_uma_regra(self, df: pd.DataFrame, regra: dict) -> tuple[pd.DataFrame, dict]:
        """Aplica uma única regra e retorna o DataFrame modificado com métricas de impacto."""
        df_res = df.copy()
        tipo = regra["tipo"]
        params = regra["parametros"]
        linhas_afetadas = 0
        diff_exemplo = {"antes": "", "depois": ""}

        if tipo == "mapear_valor":
            col = params.get("coluna")
            de_val = params.get("de")
            para_val = params.get("para")
            if col in df_res.columns:
                mascara = df_res[col].astype(str).str.strip().str.lower() == str(de_val).strip().lower()
                linhas_afetadas = int(mascara.sum())
                if linhas_afetadas > 0:
                    diff_exemplo = {"antes": f"{col} = '{de_val}'", "depois": f"{col} = '{para_val}'"}
                    df_res.loc[mascara, col] = para_val

        elif tipo == "renomear_coluna":
            de_col = params.get("de")
            para_col = params.get("para")
            if de_col in df_res.columns:
                df_res = df_res.rename(columns={de_col: para_col})
                linhas_afetadas = len(df_res)
                diff_exemplo = {"antes": de_col, "depois": para_col}

        elif tipo == "converter_tipo":
            col = params.get("coluna")
            alvo = params.get("tipo_alvo")
            if col in df_res.columns:
                antes_tipo = str(df_res[col].dtype)
                if alvo == "inteiro":
                    df_res[col] = pd.to_numeric(df_res[col], errors="coerce").fillna(0).astype(int)
                elif alvo == "decimal":
                    df_res[col] = pd.to_numeric(df_res[col], errors="coerce")
                elif alvo == "data":
                    df_res[col] = pd.to_datetime(df_res[col], errors="coerce")
                elif alvo == "texto":
                    df_res[col] = df_res[col].astype(str)
                linhas_afetadas = len(df_res)
                diff_exemplo = {"antes": f"tipo {antes_tipo}", "depois": f"tipo {alvo}"}

        elif tipo == "preencher_nulos":
            col = params.get("coluna")
            metodo = params.get("metodo")  # fixo, media, mediana, moda, nao_informado
            valor_fixo = params.get("valor_fixo", "")
            if col in df_res.columns:
                nulos = df_res[col].isnull()
                linhas_afetadas = int(nulos.sum())
                if linhas_afetadas > 0:
                    if metodo == "fixo":
                        substituto = valor_fixo
                    elif metodo == "media":
                        substituto = pd.to_numeric(df_res[col], errors="coerce").mean()
                    elif metodo == "mediana":
                        substituto = pd.to_numeric(df_res[col], errors="coerce").median()
                    elif metodo == "moda":
                        mode_vals = df_res[col].mode()
                        substituto = mode_vals.iloc[0] if len(mode_vals) > 0 else ""
                    elif metodo == "nao_informado":
                        substituto = "Não Informado"
                    else:
                        substituto = valor_fixo
                    diff_exemplo = {"antes": f"{linhas_afetadas} nulos", "depois": f"preenchidos com '{substituto}'"}
                    df_res[col] = df_res[col].fillna(substituto)

        elif tipo == "filtrar_linhas":
            col = params.get("coluna")
            operador = params.get("operador")  # 'maior', 'menor', 'igual', 'diferente', 'contem'
            valor = params.get("valor")
            if col in df_res.columns:
                total_antes = len(df_res)
                if operador == "igual":
                    df_res = df_res[df_res[col].astype(str) == str(valor)]
                elif operador == "diferente":
                    df_res = df_res[df_res[col].astype(str) != str(valor)]
                elif operador == "contem":
                    df_res = df_res[df_res[col].astype(str).str.contains(str(valor), case=False, na=False)]
                elif operador in ["maior", "menor"]:
                    try:
                        v_num = float(str(valor).replace(",", "."))
                    except ValueError:
                        v_num = None
                    if v_num is not None:
                        s_num = pd.to_numeric(df_res[col], errors="coerce")
                        if operador == "maior":
                            df_res = df_res[s_num > v_num]
                        else:
                            df_res = df_res[s_num < v_num]
                linhas_afetadas = total_antes - len(df_res)
                diff_exemplo = {"antes": f"{total_antes} linhas", "depois": f"{len(df_res)} linhas"}

        elif tipo == "coluna_calculada":
            nome_nova = params.get("nome_coluna")
            col_a = params.get("coluna_a")
            operacao = params.get("operacao")  # '*', '+', '-', '/'
            col_b = params.get("coluna_b")
            if col_a in df_res.columns and col_b in df_res.columns:
                val_a = pd.to_numeric(df_res[col_a], errors="coerce").fillna(0)
                val_b = pd.to_numeric(df_res[col_b], errors="coerce").fillna(0)
                if operacao == "*":
                    df_res[nome_nova] = (val_a * val_b).round(2)
                elif operacao == "+":
                    df_res[nome_nova] = (val_a + val_b).round(2)
                elif operacao == "-":
                    df_res[nome_nova] = (val_a - val_b).round(2)
                elif operacao == "/":
                    df_res[nome_nova] = np.where(val_b != 0, (val_a / val_b).round(4), 0.0)
                linhas_afetadas = len(df_res)
                diff_exemplo = {"antes": "coluna inexistente", "depois": f"criada '{nome_nova}'"}

        elif tipo == "dividir_concatenar":
            acao = params.get("acao")  # 'concatenar' ou 'dividir'
            if acao == "concatenar":
                cols = params.get("colunas", [])
                separador = params.get("separador", " ")
                nome_nova = params.get("nome_coluna", "concat")
                df_res[nome_nova] = df_res[cols].astype(str).agg(separador.join, axis=1)
                linhas_afetadas = len(df_res)
                diff_exemplo = {"antes": f"colunas {cols}", "depois": f"concatenadas em '{nome_nova}'"}
            elif acao == "dividir":
                col = params.get("coluna")
                delimitador = params.get("delimitador", " ")
                novos_nomes = params.get("novos_nomes", ["parte_1", "parte_2"])
                partes = df_res[col].astype(str).str.split(delimitador, n=len(novos_nomes)-1, expand=True)
                for i, nome_n in enumerate(novos_nomes):
                    if i < partes.shape[1]:
                        df_res[nome_n] = partes[i]
                linhas_afetadas = len(df_res)
                diff_exemplo = {"antes": f"coluna '{col}'", "depois": f"dividida em {novos_nomes}"}

        elif tipo == "regex_replace":
            col = params.get("coluna")
            padrao = params.get("padrao")
            substituto = params.get("substituto", "")
            if col in df_res.columns:
                serie_antes = df_res[col].astype(str).copy()
                df_res[col] = df_res[col].astype(str).str.replace(padrao, substituto, regex=True)
                linhas_afetadas = int((serie_antes != df_res[col]).sum())
                diff_exemplo = {"antes": f"padrao /{padrao}/", "depois": f"substituido por '{substituto}'"}

        return df_res, {"linhas_afetadas": linhas_afetadas, "diff": diff_exemplo}

    def aplicar_todas(self, df: pd.DataFrame, nome_fonte: str = "todas") -> tuple[pd.DataFrame, list[dict]]:
        """Aplica todas as regras ativas compatíveis com a fonte informada."""
        df_atual = df.copy()
        historico = []
        for regra in self.regras:
            if not regra.get("ativa", True):
                continue
            fonte_regra = regra.get("fonte", "todas")
            if fonte_regra != "todas" and fonte_regra != nome_fonte:
                continue
            df_atual, meta = self.aplicar_uma_regra(df_atual, regra)
            historico.append({
                "regra_id": regra["id"],
                "nome": regra["nome"],
                "tipo": regra["tipo"],
                "linhas_afetadas": meta["linhas_afetadas"],
                "diff": meta["diff"]
            })
        return df_atual, historico
