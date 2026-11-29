"""
Gerenciamento de Publicação (Camada Ouro), Persistência em Disco e Contrato de Completude
Separa formalmente a etapa de ETL com IA da visualização analítica no Dashboard BI.
"""

import json
import os
import re
import shutil
import sqlite3
import unicodedata
from datetime import datetime
import numpy as np
import pandas as pd

from etl_core.analise_completude import AnalisadorCompletudeBI

DW_OFICIAL_ID = "dw_oficial"
PASTA_PUBLICADOS = "dados_publicados"


def _limpar_texto_chave(val) -> str:
    """Normaliza chave textual para joins sem acentos e sem sensibilidade a caixa."""
    if val is None or pd.isna(val):
        return ""
    s = str(val).strip().lower()
    return unicodedata.normalize("NFKD", s).encode("ASCII", "ignore").decode("ASCII")


def carregar_dados_dw(caminho_db: str = "dw_grao_nobre.db") -> pd.DataFrame:
    """
    Executa consulta SQL com JOINs relacionais entre a tabela fato e as 5 dimensões
    do Data Warehouse em Esquema Estrela (dw_grao_nobre.db).
    """
    conn = sqlite3.connect(caminho_db)
    query = """
    SELECT
        f.id_fato,
        f.id_pedido,
        t.data_completa AS data_pedido,
        t.ano,
        t.mes,
        t.nome_mes,
        t.ano_mes,
        t.trimestre,
        t.dia,
        t.dia_semana,
        t.eh_fim_de_semana,
        p.produto_sku,
        p.nome_produto,
        p.categoria_produto,
        p.preco_tabela,
        p.custo_referencia_cmv,
        c.id_cliente,
        c.cliente_regiao,
        c.cliente_uf,
        c.segmento_cliente,
        cn.nome_canal AS canal_aquisicao,
        cn.tipo_midia,
        sp.status_pedido,
        sp.forma_pagamento,
        f.quantidade,
        f.preco_unitario,
        f.desconto_percentual,
        f.valor_bruto,
        f.valor_desconto,
        f.faturamento_liquido,
        f.custo_unitario_cmv,
        f.custo_total_cmv,
        f.valor_frete_cobrado,
        f.custo_real_frete,
        f.subsidio_frete_loja,
        f.lucro_bruto,
        f.margem_bruta_pct
    FROM fato_vendas f
    JOIN dim_tempo t ON f.sk_tempo = t.sk_tempo
    JOIN dim_produto p ON f.sk_produto = p.sk_produto
    JOIN dim_cliente c ON f.sk_cliente = c.sk_cliente
    JOIN dim_canal cn ON f.sk_canal = cn.sk_canal
    JOIN dim_status_pagamento sp ON f.sk_status_pagamento = sp.sk_status_pagamento;
    """
    df = pd.read_sql(query, conn)
    conn.close()
    df["data_pedido"] = pd.to_datetime(df["data_pedido"])
    return df


def _gerar_slug_seguro(nome: str) -> str:
    """Converte o nome escolhido pelo usuário em identificador de pasta seguro."""
    s = unicodedata.normalize("NFKD", str(nome)).encode("ASCII", "ignore").decode("ASCII")
    s = re.sub(r"[^a-zA-Z0-9]+", "_", s).strip("_").lower()
    if not s:
        s = "dashboard_etl"
    carimbo = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:19]
    return f"{s[:40]}_{carimbo}"


def enriquecer_e_harmonizar_publicacao(
    df_prata: pd.DataFrame,
    df_secundario: pd.DataFrame = None,
    chave_join: tuple[str, str] = None
) -> pd.DataFrame:
    """
    Prepara o DataFrame tratado (Camada Prata) para publicação na Camada Ouro.
    - Executa Left Join normalizado com fonte secundária se informada.
    - Mapeia apenas aliases canônicos de colunas que EXISTEM de fato nos dados.
    - Nunca fabrica métricas financeiras ausentes (ex.: CMV ou lucro falso).
    """
    df_out = df_prata.copy()

    # 1. Join opcional com fonte secundária (ex.: cidades.xlsx -> regiao)
    if df_secundario is not None and chave_join is not None:
        col_pri, col_sec = chave_join
        if col_pri in df_out.columns and col_sec in df_secundario.columns:
            df_sec_dedup = df_secundario.copy()
            df_sec_dedup["_join_key"] = df_sec_dedup[col_sec].apply(_limpar_texto_chave)
            df_sec_dedup = df_sec_dedup.drop_duplicates(subset=["_join_key"])
            df_out["_join_key"] = df_out[col_pri].apply(_limpar_texto_chave)
            df_out = df_out.merge(df_sec_dedup, on="_join_key", how="left", suffixes=("", "_sec"))
            if "_join_key" in df_out.columns:
                df_out = df_out.drop(columns=["_join_key"])

    # 2. Aliases canônicos estritamente baseados em colunas reais
    mapeamento_aliases = {
        "data_pedido": ["data_pedido", "data_da_venda", "data", "data_venda", "emissao"],
        "faturamento_liquido": ["faturamento_liquido", "valor_liquido", "valor_total", "valor_r", "valor", "receita"],
        "quantidade": ["quantidade", "qtd", "qtde"],
        "id_pedido": ["id_pedido", "codigo_pedido", "pedido"],
        "id_cliente": ["id_cliente", "cliente"],
        "cliente_regiao": ["cliente_regiao", "regiao"],
        "cliente_uf": ["cliente_uf", "uf", "estado"],
        "canal_aquisicao": ["canal_aquisicao", "canal", "vendedor"],
        "categoria_produto": ["categoria_produto", "categoria", "departamento"],
        "nome_produto": ["nome_produto", "produto"],
        "status_pedido": ["status_pedido", "status"],
        "forma_pagamento": ["forma_pagamento", "pagamento"],
        "custo_total_cmv": ["custo_total_cmv", "custo_cmv", "cmv"],
        "subsidio_frete_loja": ["subsidio_frete_loja"],
        "lucro_bruto": ["lucro_bruto"],
    }

    for canonica, candidatas in mapeamento_aliases.items():
        if canonica not in df_out.columns:
            for cand in candidatas:
                if cand in df_out.columns:
                    df_out[canonica] = df_out[cand]
                    break

    # 3. Tipagem segura e atributos temporais derivados apenas quando há data real
    if "data_pedido" in df_out.columns:
        df_out["data_pedido"] = pd.to_datetime(df_out["data_pedido"], errors="coerce")
        if df_out["data_pedido"].notna().any():
            df_out["ano"] = df_out["data_pedido"].dt.year.astype("Int64")
            df_out["mes"] = df_out["data_pedido"].dt.month.astype("Int64")
            df_out["nome_mes"] = df_out["data_pedido"].dt.strftime("%b")
            df_out["ano_mes"] = df_out["data_pedido"].dt.strftime("%Y-%m")
            df_out["trimestre"] = df_out["data_pedido"].dt.quarter.astype("Int64")
            df_out["dia"] = df_out["data_pedido"].dt.day.astype("Int64")
            df_out["dia_semana"] = df_out["data_pedido"].dt.day_name()

    if "faturamento_liquido" in df_out.columns:
        df_out["faturamento_liquido"] = pd.to_numeric(df_out["faturamento_liquido"], errors="coerce")
    if "quantidade" in df_out.columns:
        df_out["quantidade"] = pd.to_numeric(df_out["quantidade"], errors="coerce")

    # 4. Métricas de rentabilidade derivadas apenas se houver CMV real
    if (
        "lucro_bruto" not in df_out.columns
        and "faturamento_liquido" in df_out.columns
        and "custo_total_cmv" in df_out.columns
    ):
        cmv = pd.to_numeric(df_out["custo_total_cmv"], errors="coerce").fillna(0.0)
        frete_sub = (
            pd.to_numeric(df_out["subsidio_frete_loja"], errors="coerce").fillna(0.0)
            if "subsidio_frete_loja" in df_out.columns
            else 0.0
        )
        df_out["lucro_bruto"] = (df_out["faturamento_liquido"] - cmv - frete_sub).round(2)

    if (
        "margem_bruta_pct" not in df_out.columns
        and "lucro_bruto" in df_out.columns
        and "faturamento_liquido" in df_out.columns
    ):
        df_out["margem_bruta_pct"] = np.where(
            df_out["faturamento_liquido"].fillna(0) > 0,
            ((df_out["lucro_bruto"] / df_out["faturamento_liquido"]) * 100).round(2),
            0.0,
        )

    return df_out


def publicar_dashboard(
    nome_dashboard: str,
    df_prata: pd.DataFrame,
    fonte_origem: str,
    relatorio_completude: list[dict] = None,
    df_secundario: pd.DataFrame = None,
    chave_join: tuple[str, str] = None,
    regras_aplicadas: list[dict] = None,
    pasta_base: str = PASTA_PUBLICADOS
) -> dict:
    """
    Persiste um novo dashboard tratado em disco (<pasta_base>/<dashboard_id>/)
    junto com seu contrato JSON de completude e metadados.
    """
    os.makedirs(pasta_base, exist_ok=True)
    dashboard_id = _gerar_slug_seguro(nome_dashboard)
    pasta_dest = os.path.join(pasta_base, dashboard_id)
    os.makedirs(pasta_dest, exist_ok=True)

    analisador = AnalisadorCompletudeBI()
    if relatorio_completude is None:
        relatorio_completude = analisador.avaliar_completude(
            df_vendas=df_prata,
            df_secundario=df_secundario,
            chave_join=chave_join
        )

    df_publicado = enriquecer_e_harmonizar_publicacao(
        df_prata=df_prata,
        df_secundario=df_secundario,
        chave_join=chave_join
    )

    caminho_csv = os.path.join(pasta_dest, "dados.csv")
    df_publicado.to_csv(caminho_csv, index=False, encoding="utf-8")

    prontos = sum(1 for item in relatorio_completude if item["status"] == "PRONTO")
    parciais = sum(1 for item in relatorio_completude if item["status"] == "PARCIAL")
    impossiveis = sum(1 for item in relatorio_completude if item["status"] == "IMPOSSÍVEL")

    contrato = {
        "id": dashboard_id,
        "nome": nome_dashboard.strip() or f"Dashboard ({fonte_origem})",
        "origem": fonte_origem,
        "criado_em": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "linhas": int(len(df_publicado)),
        "colunas": int(len(df_publicado.columns)),
        "colunas_disponiveis": list(df_publicado.columns),
        "schema_completo_dw": False,
        "indicadores_prontos": prontos,
        "indicadores_parciais": parciais,
        "indicadores_impossiveis": impossiveis,
        "indicadores_total": len(relatorio_completude),
        "relatorio_completude": relatorio_completude,
        "regras_aplicadas": [
            {"nome": r.get("nome", ""), "tipo": r.get("tipo", "")}
            for r in (regras_aplicadas or [])
            if r.get("ativa", True)
        ],
    }

    caminho_json = os.path.join(pasta_dest, "contrato.json")
    with open(caminho_json, "w", encoding="utf-8") as f:
        json.dump(contrato, f, indent=2, ensure_ascii=False)

    return contrato


def _obter_contrato_dw_oficial(caminho_dw: str = "dw_grao_nobre.db") -> dict | None:
    """Monta os metadados do Data Warehouse Star Schema oficial se disponível."""
    if not os.path.exists(caminho_dw):
        return None
    try:
        df_dw = carregar_dados_dw(caminho_dw)
        analisador = AnalisadorCompletudeBI()
        relatorio = analisador.avaliar_completude(df_dw)
        return {
            "id": DW_OFICIAL_ID,
            "nome": "Grão Nobre — Data Warehouse Oficial (2023)",
            "origem": f"SQLite Star Schema ({caminho_dw})",
            "criado_em": "Base Histórica Consolidada",
            "linhas": int(len(df_dw)),
            "colunas": int(len(df_dw.columns)),
            "colunas_disponiveis": list(df_dw.columns),
            "schema_completo_dw": True,
            "indicadores_prontos": sum(1 for r in relatorio if r["status"] == "PRONTO"),
            "indicadores_parciais": sum(1 for r in relatorio if r["status"] == "PARCIAL"),
            "indicadores_impossiveis": sum(1 for r in relatorio if r["status"] == "IMPOSSÍVEL"),
            "indicadores_total": len(relatorio),
            "relatorio_completude": relatorio,
            "regras_aplicadas": [],
        }
    except Exception:
        return None


def listar_dashboards_disponiveis(
    pasta_base: str = PASTA_PUBLICADOS,
    caminho_dw: str = "dw_grao_nobre.db"
) -> list[dict]:
    """
    Lista o Data Warehouse Oficial seguido de todos os dashboards gerados pelo
    Estúdio de ETL e persistidos em disco, ordenados do mais recente para o mais antigo.
    """
    lista = []
    dw_meta = _obter_contrato_dw_oficial(caminho_dw)
    if dw_meta is not None:
        lista.append(dw_meta)

    customizados = []
    if os.path.isdir(pasta_base):
        for entrada in os.listdir(pasta_base):
            pasta_item = os.path.join(pasta_base, entrada)
            caminho_json = os.path.join(pasta_item, "contrato.json")
            caminho_csv = os.path.join(pasta_item, "dados.csv")
            if os.path.isdir(pasta_item) and os.path.isfile(caminho_json) and os.path.isfile(caminho_csv):
                try:
                    with open(caminho_json, "r", encoding="utf-8") as f:
                        meta = json.load(f)
                    customizados.append(meta)
                except Exception:
                    continue

    customizados.sort(key=lambda x: x.get("criado_em", ""), reverse=True)
    lista.extend(customizados)
    return lista


def carregar_dashboard_por_id(
    dashboard_id: str,
    pasta_base: str = PASTA_PUBLICADOS,
    caminho_dw: str = "dw_grao_nobre.db"
) -> tuple[pd.DataFrame, dict]:
    """Carrega o DataFrame e o contrato do dashboard selecionado."""
    if dashboard_id == DW_OFICIAL_ID or not dashboard_id:
        df_dw = carregar_dados_dw(caminho_dw)
        contrato = _obter_contrato_dw_oficial(caminho_dw)
        return df_dw, contrato

    pasta_item = os.path.join(pasta_base, dashboard_id)
    caminho_csv = os.path.join(pasta_item, "dados.csv")
    caminho_json = os.path.join(pasta_item, "contrato.json")

    if not os.path.isfile(caminho_csv) or not os.path.isfile(caminho_json):
        raise FileNotFoundError(f"Dashboard '{dashboard_id}' não encontrado em '{pasta_base}'.")

    df = pd.read_csv(caminho_csv)
    if "data_pedido" in df.columns:
        df["data_pedido"] = pd.to_datetime(df["data_pedido"], errors="coerce")

    with open(caminho_json, "r", encoding="utf-8") as f:
        contrato = json.load(f)

    return df, contrato


def excluir_dashboard(dashboard_id: str, pasta_base: str = PASTA_PUBLICADOS) -> bool:
    """Remove um dashboard publicado customizado (nunca exclui o DW Oficial)."""
    if not dashboard_id or dashboard_id == DW_OFICIAL_ID:
        return False
    # Impede path traversal
    if os.path.basename(dashboard_id) != dashboard_id:
        return False
    pasta_item = os.path.join(pasta_base, dashboard_id)
    if os.path.isdir(pasta_item):
        shutil.rmtree(pasta_item)
        return True
    return False
