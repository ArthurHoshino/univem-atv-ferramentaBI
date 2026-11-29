"""
Módulo Integrador do Pacote ETL Inteligente
"""

from etl_core.normalizadores import (
    normalizar_data,
    normalizar_numero,
    limpar_texto,
    padronizar_nome_coluna,
    corrigir_mojibake,
    executar_pipeline_etl_automatico,
    eh_nulo_personalizado
)
from etl_core.motor_regras import MotorRegrasUsuario
from etl_core.analise_completude import AnalisadorCompletudeBI
from etl_core.assistente_ia import AssistenteETLInteligente
from etl_core.publicacao import (
    DW_OFICIAL_ID,
    PASTA_PUBLICADOS,
    carregar_dados_dw,
    publicar_dashboard,
    listar_dashboards_disponiveis,
    carregar_dashboard_por_id,
    excluir_dashboard
)

__all__ = [
    "normalizar_data",
    "normalizar_numero",
    "limpar_texto",
    "padronizar_nome_coluna",
    "corrigir_mojibake",
    "executar_pipeline_etl_automatico",
    "eh_nulo_personalizado",
    "MotorRegrasUsuario",
    "AnalisadorCompletudeBI",
    "AssistenteETLInteligente",
    "DW_OFICIAL_ID",
    "PASTA_PUBLICADOS",
    "carregar_dados_dw",
    "publicar_dashboard",
    "listar_dashboards_disponiveis",
    "carregar_dashboard_por_id",
    "excluir_dashboard"
]
