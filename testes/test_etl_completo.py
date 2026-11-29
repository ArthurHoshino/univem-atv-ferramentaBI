"""
Bateria de Testes Automatizados das Regras de ETL e Inteligência (Bônus B2)
Mínimo exigido: 15 casos de teste.
"""

import tempfile
import unittest
import pandas as pd
import numpy as np
from datetime import datetime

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
    carregar_dashboard_por_id,
    enriquecer_e_harmonizar_publicacao,
    excluir_dashboard,
    listar_dashboards_disponiveis,
    publicar_dashboard,
)


class TestETLInteligente(unittest.TestCase):

    # 1. Normalização de datas em formato clássico brasileiro
    def test_01_data_brasileira_barra(self):
        dt = normalizar_data("03/10/2026")
        self.assertEqual(dt.strftime("%Y-%m-%d"), "2026-10-03")

    # 2. Normalização de data ISO aaaa-mm-dd
    def test_02_data_iso(self):
        dt = normalizar_data("2026-10-04")
        self.assertEqual(dt.strftime("%Y-%m-%d"), "2026-10-04")

    # 3. Normalização de data textual em português
    def test_03_data_textual_portugues(self):
        dt = normalizar_data("5 de out. 2026")
        self.assertEqual(dt.strftime("%Y-%m-%d"), "2026-10-05")

    # 4. Normalização de data com ano em 2 dígitos (dd/mm/aa)
    def test_04_data_dois_digitos(self):
        dt = normalizar_data("05/10/26")
        self.assertEqual(dt.strftime("%Y-%m-%d"), "2026-10-05")

    # 5. Normalização de data com traço (dd-mm-aaaa)
    def test_05_data_traco(self):
        dt = normalizar_data("07-10-2026")
        self.assertEqual(dt.strftime("%Y-%m-%d"), "2026-10-07")

    # 6. Desempate de data ambígua (01/02/2026 -> 01 de Fevereiro)
    def test_06_data_ambigua_convencao_br(self):
        dt = normalizar_data("01/02/2026", preferencia_brasil=True)
        self.assertEqual(dt.day, 1)
        self.assertEqual(dt.month, 2)

    # 7. Conversão de moeda brasileira com R$, ponto e vírgula
    def test_07_numero_moeda_com_milhar(self):
        num = normalizar_numero("R$ 1.250,50")
        self.assertEqual(num, 1250.50)

    # 8. Conversão de número com separador decimal em ponto
    def test_08_numero_decimal_ponto(self):
        num = normalizar_numero("1.099,9")
        self.assertEqual(num, 1099.9)

    # 9. Conversão de porcentagem
    def test_09_numero_percentual(self):
        num = normalizar_numero("12,5%")
        self.assertEqual(num, 0.125)

    # 10. Correção de Mojibake (SÃ£o Paulo -> São Paulo)
    def test_10_corrigir_mojibake(self):
        txt = corrigir_mojibake("SÃ£o Paulo")
        self.assertEqual(txt, "São Paulo")

    # 11. Limpeza de texto com múltiplos espaços e caixa
    def test_11_limpeza_texto_espacos_caixa(self):
        txt = limpar_texto("   MARIA    SOUZA   ", normalizar_caixa=True)
        self.assertEqual(txt, "Maria Souza")

    # 12. Reconhecimento de nulos variados (E5)
    def test_12_valores_nulos_reconhecidos(self):
        self.assertTrue(eh_nulo_personalizado("N/A"))
        self.assertTrue(eh_nulo_personalizado("NULL"))
        self.assertTrue(eh_nulo_personalizado("-"))
        self.assertTrue(eh_nulo_personalizado(""))
        self.assertFalse(eh_nulo_personalizado("São Paulo"))

    # 13. Padronização de nomes de colunas (E4)
    def test_13_padronizacao_nomes_colunas(self):
        nome1 = padronizar_nome_coluna("Data da Venda")
        nome2 = padronizar_nome_coluna("Valor (R$)")
        self.assertEqual(nome1, "data_da_venda")
        self.assertEqual(nome2, "valor_r")

    # 14. Motor de regras: Preenchimento de Nulos com Média (R1)
    def test_14_motor_regras_preencher_nulos_media(self):
        df = pd.DataFrame({"valor": [100.0, np.nan, 300.0]})
        motor = MotorRegrasUsuario()
        regra = motor.adicionar_regra(
            tipo="preencher_nulos",
            nome="Preencher com Média",
            parametros={"coluna": "valor", "metodo": "media"}
        )
        df_mod, meta = motor.aplicar_uma_regra(df, regra)
        self.assertEqual(df_mod.loc[1, "valor"], 200.0)
        self.assertEqual(meta["linhas_afetadas"], 1)

    # 15. Motor de regras: Criação de Coluna Calculada (R1)
    def test_15_motor_regras_coluna_calculada(self):
        df = pd.DataFrame({"qtd": [2, 3], "preco": [50.0, 10.0]})
        motor = MotorRegrasUsuario()
        regra = motor.adicionar_regra(
            tipo="coluna_calculada",
            nome="Calcular Total",
            parametros={"nome_coluna": "total", "coluna_a": "qtd", "operacao": "*", "coluna_b": "preco"}
        )
        df_mod, _ = motor.aplicar_uma_regra(df, regra)
        self.assertEqual(list(df_mod["total"]), [100.0, 30.0])

    # 16. Motor de regras: Exportação e Importação JSON (R5)
    def test_16_exportar_importar_regras_json(self):
        motor1 = MotorRegrasUsuario()
        motor1.adicionar_regra("mapear_valor", "SP para São Paulo", {"coluna": "cidade", "de": "SP", "para": "São Paulo"})
        json_str = motor1.exportar_regras_json()
        
        motor2 = MotorRegrasUsuario()
        qtd_importada = motor2.importar_regras_json(json_str)
        self.assertEqual(qtd_importada, 1)
        self.assertEqual(motor2.regras[0]["nome"], "SP para São Paulo")

    # 17. Análise de Completude e Detecção de Registro Órfão (C2, C3, C5)
    def test_17_analise_completude_registro_orfao(self):
        df_vendas = pd.DataFrame({
            "id_pedido": [1, 2],
            "data_pedido": ["2026-10-01", "2026-10-02"],
            "cidade": ["São Paulo", "Campinas"],
            "valor": [100.0, 200.0]
        })
        df_cidades = pd.DataFrame({
            "cidade": ["São Paulo"],
            "regiao": ["Sudeste"]
        })
        analisador = AnalisadorCompletudeBI()
        relatorio = analisador.avaliar_completude(df_vendas, df_cidades, chave_join=("cidade", "cidade"))
        
        # O indicador de região deve ficar como PARCIAL porque Campinas não tem correspondência
        ind_regiao = next(item for item in relatorio if item["id"] == "graf_vendas_regiao")
        self.assertEqual(ind_regiao["status"], "PARCIAL")
        self.assertIn("Campinas", str(ind_regiao["orfaos_detalhe"]))

    # 18. Assistente Conversacional (Chatbot / PLN)
    def test_18_assistente_ia_interpretar_comando(self):
        assistente = AssistenteETLInteligente()
        df = pd.DataFrame({"valor": [100.0, np.nan], "cidade": ["SP", "Marilia"]})
        
        res1 = assistente.interpretar_comando_usuario("Preencha os nulos da coluna valor com a média", df)
        self.assertTrue(res1["sucesso"])
        self.assertEqual(res1["tipo"], "preencher_nulos")
        self.assertEqual(res1["parametros"]["metodo"], "media")
        
        res2 = assistente.interpretar_comando_usuario("Mapeie SP para São Paulo na coluna cidade", df)
        self.assertTrue(res2["sucesso"])
        self.assertEqual(res2["tipo"], "mapear_valor")

    # 19. Publicação persistente em disco: criar, listar, carregar e excluir dashboard
    def test_19_publicacao_persistente_ciclo_completo(self):
        df_sujo = pd.read_csv("dados_teste/vendas_outubro.csv", sep=";", encoding="utf-8")
        df_prata, _ = executar_pipeline_etl_automatico(df_sujo)
        df_cid = pd.read_excel("dados_teste/cidades.xlsx", sheet_name="Regioes")
        df_cid_trat, _ = executar_pipeline_etl_automatico(df_cid)

        with tempfile.TemporaryDirectory() as tmp_dir:
            contrato = publicar_dashboard(
                nome_dashboard="Outubro Teste",
                df_prata=df_prata,
                fonte_origem="vendas_outubro.csv",
                df_secundario=df_cid_trat,
                chave_join=("cidade", "cidade"),
                pasta_base=tmp_dir,
            )
            self.assertEqual(contrato["nome"], "Outubro Teste")
            self.assertFalse(contrato["schema_completo_dw"])

            disponiveis = listar_dashboards_disponiveis(pasta_base=tmp_dir)
            ids = [d["id"] for d in disponiveis]
            self.assertIn(DW_OFICIAL_ID, ids)
            self.assertIn(contrato["id"], ids)

            df_carregado, meta = carregar_dashboard_por_id(contrato["id"], pasta_base=tmp_dir)
            self.assertEqual(len(df_carregado), len(df_prata))
            self.assertEqual(meta["id"], contrato["id"])
            # Não deve inventar lucro_bruto quando não há CMV na base
            self.assertNotIn("lucro_bruto", df_carregado.columns)
            self.assertIn("cliente_regiao", df_carregado.columns)

            self.assertFalse(excluir_dashboard(DW_OFICIAL_ID, pasta_base=tmp_dir))
            self.assertTrue(excluir_dashboard(contrato["id"], pasta_base=tmp_dir))
            ids_pos = [d["id"] for d in listar_dashboards_disponiveis(pasta_base=tmp_dir)]
            self.assertNotIn(contrato["id"], ids_pos)

    # 20. Harmonização transparente para base inválida sem inventar dados falsos
    def test_20_harmonizacao_sem_fabricar_metricas(self):
        df_inv = pd.read_csv("dados_teste/vendas_invalido_faltando_campos.csv", sep=",", encoding="utf-8")
        df_pub = enriquecer_e_harmonizar_publicacao(df_inv)
        self.assertNotIn("faturamento_liquido", df_pub.columns)
        self.assertNotIn("data_pedido", df_pub.columns)
        self.assertNotIn("lucro_bruto", df_pub.columns)

    # 21. Exportação/Importação JSON com metadados (R5)
    def test_21_exportar_importar_json_com_metadados(self):
        m1 = MotorRegrasUsuario()
        m1.adicionar_regra("preencher_nulos", "Imputar valor", {"coluna": "valor_r", "metodo": "media"})
        payload = m1.exportar_regras_json(incluir_metadados=True)
        self.assertIn("versao_schema", payload)

        m2 = MotorRegrasUsuario()
        qtd = m2.importar_regras_json(payload)
        self.assertEqual(qtd, 1)
        self.assertTrue(m2.listar_regras()[0]["ativa"])

    # 22. Idempotência de regras a partir da Prata Base
    def test_22_reaplicacao_idempotente_prata_base(self):
        df_base = pd.DataFrame({"qtd": [2, 3], "valor_r": [10.0, 20.0]})
        motor = MotorRegrasUsuario()
        motor.adicionar_regra("coluna_calculada", "Soma +10", {"nome_coluna": "bonus", "coluna_a": "valor_r", "operacao": "+", "coluna_b": "qtd"})
        motor.adicionar_regra("filtrar_linhas", "Qtd > 2", {"coluna": "qtd", "operador": "maior", "valor": "2"})

        df_r1, _ = motor.aplicar_todas(df_base)
        df_r2, _ = motor.aplicar_todas(df_base)
        self.assertEqual(len(df_r1), 1)
        self.assertEqual(df_r1.to_dict(), df_r2.to_dict())

    # 23. Assistente IA contextualizado com relatório de completude
    def test_23_assistente_ia_contexto_completude(self):
        df_vendas = pd.DataFrame({"id_pedido": [1], "cliente": ["João"]})
        analisador = AnalisadorCompletudeBI()
        relatorio = analisador.avaliar_completude(df_vendas)
        assistente = AssistenteETLInteligente()

        res = assistente.interpretar_comando_usuario(
            "O que falta para o dashboard?",
            df_vendas,
            relatorio_completude=relatorio,
        )
        self.assertFalse(res["sucesso"])
        self.assertIn("IMPOSSÍVEL", res["resposta_ia"])

    def test_24_duplicatas_escolha_usuario_e9(self):
        df = pd.DataFrame({
            "id_pedido": [1001, 1002, 1002],
            "valor": ["100,00", "200,00", "200,00"],
        })
        df_sem_dup, logs_rem = executar_pipeline_etl_automatico(df, remover_duplicatas=True)
        self.assertEqual(len(df_sem_dup), 2)
        self.assertTrue(any("Remoção de Linhas Duplicadas" in l["regra"] for l in logs_rem))

        df_com_dup, logs_mant = executar_pipeline_etl_automatico(df, remover_duplicatas=False)
        self.assertEqual(len(df_com_dup), 3)
        self.assertTrue(any("Mantidas" in l["regra"] for l in logs_mant))

    def test_25_motor_regras_escopo_fonte_r4(self):
        motor = MotorRegrasUsuario()
        motor.adicionar_regra(
            "mapear_valor",
            "Regra apenas vendas",
            {"coluna": "cidade", "de": "SP", "para": "São Paulo"},
            fonte="vendas.csv",
        )
        motor.adicionar_regra(
            "mapear_valor",
            "Regra global",
            {"coluna": "cidade", "de": "RJ", "para": "Rio de Janeiro"},
            fonte="todas",
        )
        df_vendas = pd.DataFrame({"cidade": ["SP", "RJ"]})
        df_cidades = pd.DataFrame({"cidade": ["SP", "RJ"]})

        v_out, _ = motor.aplicar_todas(df_vendas, nome_fonte="vendas.csv")
        c_out, _ = motor.aplicar_todas(df_cidades, nome_fonte="cidades.xlsx")

        self.assertEqual(v_out["cidade"].tolist(), ["São Paulo", "Rio de Janeiro"])
        self.assertEqual(c_out["cidade"].tolist(), ["SP", "Rio de Janeiro"])


if __name__ == "__main__":
    unittest.main()
