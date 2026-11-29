"""
Análise de Completude dos Indicadores do Dashboard e Integridade de Relacionamentos (C1 a C6)
Trabalho de Conclusão de Business Intelligence - Desafio Extra de ETL Inteligente
"""

import pandas as pd
import numpy as np


class AnalisadorCompletudeBI:
    """
    Confronta as fontes de dados carregadas e tratadas com os requisitos mandatórios
    de cada indicador e gráfico do Dashboard do BI.
    Classifica em: PRONTO, PARCIAL ou IMPOSSÍVEL.
    Detecta chaves órfãs em junções de tabelas.
    """
    def __init__(self):
        # Catálogo formal de indicadores do dashboard e seus requisitos de dados
        self.catalogo_indicadores = [
            {
                "id": "kpi_fat_liquido",
                "nome": "Faturamento Líquido Total",
                "tipo": "KPI",
                "campos_obrigatorios": [["faturamento_liquido", "valor_liquido", "valor_total", "valor_r", "valor"]],
                "campos_opcionais": ["quantidade", "preco_unitario", "desconto_percentual"],
                "descricao": "Receita efetiva da empresa somando o valor dos pedidos."
            },
            {
                "id": "kpi_ticket_medio",
                "nome": "Tíquete Médio",
                "tipo": "KPI",
                "campos_obrigatorios": [["faturamento_liquido", "valor_liquido", "valor_total", "valor_r", "valor"], ["id_pedido", "codigo_pedido", "pedido"]],
                "campos_opcionais": [],
                "descricao": "Média de faturamento por pedido realizado."
            },
            {
                "id": "kpi_lucro_margem",
                "nome": "Lucro Bruto e Margem Real (%)",
                "tipo": "KPI",
                "campos_obrigatorios": [["faturamento_liquido", "valor_r", "valor"], ["custo_total_cmv", "custo_cmv", "cmv"]],
                "campos_opcionais": ["subsidio_frete_loja", "custo_real_frete"],
                "descricao": "Rentabilidade real expurgando custo do produto e frete subsidiado."
            },
            {
                "id": "graf_evolucao_temporal",
                "nome": "Evolução Temporal das Vendas",
                "tipo": "Gráfico de Linha",
                "campos_obrigatorios": [["data_pedido", "data_da_venda", "data"], ["faturamento_liquido", "valor_r", "valor"]],
                "campos_opcionais": ["ano_mes", "mes"],
                "descricao": "Série histórica cronológica de faturamento mensal."
            },
            {
                "id": "graf_vendas_regiao",
                "nome": "Vendas e Rentabilidade por Região",
                "tipo": "Gráfico Comparativo / Mapa",
                "campos_obrigatorios": [["regiao", "cliente_regiao"], ["faturamento_liquido", "valor_r", "valor"]],
                "campos_opcionais": ["uf", "cliente_uf", "cidade"],
                "descricao": "Distribuição geográfica do volume de vendas por macrorregião."
            },
            {
                "id": "graf_categoria_produto",
                "nome": "Desempenho por Categoria de Produto",
                "tipo": "Gráfico de Barras",
                "campos_obrigatorios": [["categoria_produto", "categoria", "departamento"], ["faturamento_liquido", "valor_r", "valor"]],
                "campos_opcionais": ["lucro_bruto"],
                "descricao": "Comparativo financeiro entre departamentos e linhas de produto."
            },
            {
                "id": "graf_canais_vendas",
                "nome": "Rentabilidade por Canal de Tráfego / Vendedor",
                "tipo": "Gráfico Comparativo",
                "campos_obrigatorios": [["canal_aquisicao", "canal", "vendedor"], ["faturamento_liquido", "valor_r", "valor"]],
                "campos_opcionais": ["status_pedido"],
                "descricao": "Eficácia e conversão de vendas por origem de mídia ou vendedor."
            }
        ]

    def gerar_perfil_qualidade(self, df: pd.DataFrame) -> list[dict]:
        """Gera perfil de qualidade por coluna (Requisito C1)."""
        perfil = []
        total_linhas = len(df)
        if total_linhas == 0:
            return perfil

        for col in df.columns:
            serie = df[col]
            nulos_qtd = int(serie.isnull().sum())
            nulos_pct = round((nulos_qtd / total_linhas) * 100, 1)
            distintos = int(serie.nunique(dropna=True))
            tipo_dado = str(serie.dtype)
            
            # Estatísticas simples para números
            min_val, max_val, atipicos_msg = "-", "-", "Normal"
            if pd.api.types.is_numeric_dtype(serie):
                s_valid = serie.dropna()
                if len(s_valid) > 0:
                    min_val = str(round(s_valid.min(), 2))
                    max_val = str(round(s_valid.max(), 2))
                    # Detecção de inconsistências (Requisito B5)
                    q25 = s_valid.quantile(0.25)
                    q75 = s_valid.quantile(0.75)
                    iqr = q75 - q25
                    lim_sup = q75 + 3 * iqr
                    lim_inf = q25 - 3 * iqr
                    outliers = s_valid[(s_valid < lim_inf) | (s_valid > lim_sup)]
                    if len(outliers) > 0:
                        atipicos_msg = f"{len(outliers)} valores extremos (> {round(lim_sup, 1)})"
                    if (s_valid < 0).any() and 'desconto' not in col:
                        atipicos_msg += " | Alerta: valores negativos!"
            elif pd.api.types.is_datetime64_any_dtype(serie):
                s_valid = serie.dropna()
                if len(s_valid) > 0:
                    min_val = s_valid.min().strftime("%d/%m/%Y")
                    max_val = s_valid.max().strftime("%d/%m/%Y")
                    # Inconsistência de datas futuras
                    if (s_valid > pd.Timestamp.now()).any():
                        atipicos_msg = "Alerta: contém datas futuras!"

            perfil.append({
                "coluna": col,
                "tipo": tipo_dado,
                "nulos_qtd": nulos_qtd,
                "nulos_pct": nulos_pct,
                "distintos": distintos,
                "minimo": min_val,
                "maximo": max_val,
                "inconsistencias": atipicos_msg
            })
        return perfil

    def avaliar_completude(self, df_vendas: pd.DataFrame, df_secundario: pd.DataFrame = None, chave_join: tuple = None) -> list[dict]:
        """
        Confronta a lista de campos exigidos pelos indicadores com os dados disponíveis (C2, C3, C4, C5).
        Retorna status (Pronto, Parcial ou Impossível), causa e sugestão.
        """
        relatorio = []
        total_registros = len(df_vendas)
        
        # Mapeamento de colunas disponíveis (incluindo junção se houver)
        df_unificado = df_vendas.copy()
        orfaos_qtd = 0
        orfaos_detalhe = []

        if df_secundario is not None and chave_join is not None:
            col_vendas, col_sec = chave_join
            if col_vendas in df_vendas.columns and col_sec in df_secundario.columns:
                def _limpar_chave(val):
                    import unicodedata
                    s = str(val).strip().lower()
                    return unicodedata.normalize('NFKD', s).encode('ASCII', 'ignore').decode('ASCII')

                chave_vendas_norm = df_vendas[col_vendas].apply(_limpar_chave)
                chave_sec_norm = df_secundario[col_sec].apply(_limpar_chave)
                
                # Identifica registros órfãos (C5)
                chaves_sec_set = set(chave_sec_norm.unique())
                mascara_orfaos = ~chave_vendas_norm.isin(chaves_sec_set)
                orfaos_qtd = int(mascara_orfaos.sum())
                if orfaos_qtd > 0:
                    orfaos_detalhe = list(df_vendas.loc[mascara_orfaos, col_vendas].dropna().unique())
                
                # Executa left join
                df_sec_dedup = df_secundario.copy()
                df_sec_dedup['_join_key'] = chave_sec_norm
                df_sec_dedup = df_sec_dedup.drop_duplicates(subset=['_join_key'])
                df_unificado['_join_key'] = chave_vendas_norm
                df_unificado = df_unificado.merge(df_sec_dedup, on='_join_key', how='left', suffixes=('', '_sec'))
                if '_join_key' in df_unificado.columns:
                    df_unificado = df_unificado.drop(columns=['_join_key'])

        colunas_disponiveis = set(df_unificado.columns)

        for ind in self.catalogo_indicadores:
            status = "PRONTO"
            campos_faltantes = []
            campos_encontrados = []
            qtd_afetados = 0
            causa = ""
            sugestao = ""

            for grupo_opcoes in ind["campos_obrigatorios"]:
                encontrou = False
                for opcao in grupo_opcoes:
                    if opcao in colunas_disponiveis:
                        encontrou = True
                        campos_encontrados.append(opcao)
                        # Checa se há nulos neste campo
                        nulos = int(df_unificado[opcao].isnull().sum())
                        if nulos > qtd_afetados:
                            qtd_afetados = nulos
                        break
                if not encontrou:
                    campos_faltantes.append(grupo_opcoes[0])

            pct_afetados = round((qtd_afetados / total_registros * 100), 1) if total_registros > 0 else 0.0

            if len(campos_faltantes) > 0:
                status = "IMPOSSÍVEL"
                causa = f"O(s) campo(s) obrigatório(s) '{', '.join(campos_faltantes)}' não foram encontrados nos dados carregados."
                sugestao = f"Carregue uma fonte contendo esses dados, renomeie uma coluna existente ou crie uma regra de coluna calculada."
            elif qtd_afetados > 0:
                status = "PARCIAL"
                if orfaos_qtd > 0 and any(col_geo in campos_encontrados for col_geo in ['regiao', 'cliente_regiao', 'uf']):
                    causa = f"Dos {total_registros} pedidos, {qtd_afetados} ({pct_afetados}%) estão sem dados de região porque as cidades {orfaos_detalhe} não constam na tabela secundária."
                    sugestao = f"Adicione as cidades ausentes ({', '.join(str(c) for c in orfaos_detalhe[:3])}) na tabela de regiões ou crie uma regra manual de mapeamento de valor."
                else:
                    causa = f"{qtd_afetados} registros ({pct_afetados}%) possuem valores nulos nos campos necessários."
                    sugestao = "Crie uma regra de preenchimento de nulos (ex.: pela média ou valor fixo) ou filtre as linhas incompletas."
            else:
                status = "PRONTO"
                causa = "Todos os campos necessários estão disponíveis com 100% de completude."
                sugestao = "Nenhuma ação necessária. O indicador pode ser plotado com precisão total."

            relatorio.append({
                "id": ind["id"],
                "nome": ind["nome"],
                "tipo": ind["tipo"],
                "status": status,
                "pct_afetados": pct_afetados,
                "campos_utilizados": campos_encontrados,
                "campos_faltantes": campos_faltantes,
                "causa": causa,
                "sugestao": sugestao,
                "orfaos_detalhe": orfaos_detalhe
            })

        return relatorio
