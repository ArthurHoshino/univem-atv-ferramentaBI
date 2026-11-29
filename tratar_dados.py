import pandas as pd
import numpy as np

def executar_pipeline_tratamento(
    caminho_entrada: str = "dados_vendas_cafes_bruto.csv",
    caminho_saida: str = "dados_vendas_cafes_tratado.csv"
):
    print("=" * 70)
    print("INICIANDO PIPELINE DE LIMPEZA, TRATAMENTO E ENGENHARIA DE FEATURES")
    print("=" * 70)
    
    # 1. Carregamento dos dados brutos
    df = pd.read_csv(caminho_entrada)
    linhas_iniciais, colunas_iniciais = df.shape
    print(f"[-] Dados brutos carregados: {linhas_iniciais} linhas e {colunas_iniciais} colunas.")
    
    # 2. Remoção de Duplicatas
    duplicatas_qtd = df.duplicated().sum()
    df = df.drop_duplicates().reset_index(drop=True)
    print(f"[✓] Duplicatas removidas: {duplicatas_qtd} registros descartados. Linhas restantes: {len(df)}")
    
    # 3. Tratamento de Valores Ausentes / Nulos
    nulos_desconto = df["desconto_percentual"].isnull().sum()
    df["desconto_percentual"] = df["desconto_percentual"].fillna(0.0)
    print(f"[✓] Nulos em 'desconto_percentual': {nulos_desconto} imputados com 0.0 (sem desconto).")
    
    nulos_pagamento = df["forma_pagamento"].isnull().sum()
    df["forma_pagamento"] = df["forma_pagamento"].fillna("Não Informado")
    print(f"[✓] Nulos em 'forma_pagamento': {nulos_pagamento} preenchidos como 'Não Informado'.")
    
    # 4. Padronização e Limpeza de Strings (Espaços e Caixa)
    colunas_texto = [
        "id_pedido", "id_cliente", "cliente_regiao", "cliente_uf", 
        "canal_aquisicao", "categoria_produto", "produto_sku", 
        "nome_produto", "status_pedido", "forma_pagamento"
    ]
    for col in colunas_texto:
        df[col] = df[col].astype(str).str.strip()
        
    # Padronização de maiúsculas/minúsculas específicas
    df["cliente_regiao"] = df["cliente_regiao"].str.capitalize()
    df["cliente_uf"] = df["cliente_uf"].str.upper()
    df["status_pedido"] = df["status_pedido"].str.capitalize()
    
    # Ajuste de formas de pagamento (garantir 'PIX' em caixa alta e outros em formato título)
    def padronizar_pagamento(val: str) -> str:
        v = val.strip()
        if v.upper() == "PIX":
            return "PIX"
        return v.title()
    df["forma_pagamento"] = df["forma_pagamento"].apply(padronizar_pagamento)
    print("[✓] Textos, caixas e espaços em branco padronizados.")
    
    # 5. Conversão e Validação de Tipos de Dados
    df["data_pedido"] = pd.to_datetime(df["data_pedido"], format="%Y-%m-%d")
    df["quantidade"] = df["quantidade"].astype(int)
    df["preco_unitario"] = df["preco_unitario"].astype(float)
    df["desconto_percentual"] = df["desconto_percentual"].astype(float)
    df["custo_unitario_cmv"] = df["custo_unitario_cmv"].astype(float)
    df["valor_frete_cobrado"] = df["valor_frete_cobrado"].astype(float)
    df["custo_real_frete"] = df["custo_real_frete"].astype(float)
    print("[✓] Tipagem de dados formalizada (Datas convertidas para datetime, números e categorias alinhados).")
    
    # 6. Engenharia de Variáveis / Colunas Derivadas (Campos Analíticos)
    # Valor Bruto Total dos Itens
    df["valor_bruto"] = (df["quantidade"] * df["preco_unitario"]).round(2)
    
    # Valor Monetário do Desconto Concedido
    df["valor_desconto"] = (df["valor_bruto"] * df["desconto_percentual"]).round(2)
    
    # Faturamento Líquido (Receita da Venda)
    df["faturamento_liquido"] = (df["valor_bruto"] - df["valor_desconto"]).round(2)
    
    # Custo Total da Mercadoria Vendida (CMV Total)
    df["custo_total_cmv"] = (df["quantidade"] * df["custo_unitario_cmv"]).round(2)
    
    # Custo de Subsídio do Frete (Diferença entre o que a loja gastou de frete e o que cobrou do cliente)
    # Se a loja cobrou 0 e o frete real foi 25, o subsídio é de 25.
    df["subsidio_frete_loja"] = (df["custo_real_frete"] - df["valor_frete_cobrado"]).round(2)
    
    # Lucro Bruto Operacional do Pedido:
    # Lucro = Faturamento Líquido - CMV Total - Subsídio do Frete (custo logístico absorvido)
    df["lucro_bruto"] = (df["faturamento_liquido"] - df["custo_total_cmv"] - df["subsidio_frete_loja"]).round(2)
    
    # Margem de Lucro Bruto (%)
    # Evitar divisão por zero caso haja devolução/cancelamento com faturamento zero
    df["margem_bruta_pct"] = np.where(
        df["faturamento_liquido"] > 0,
        ((df["lucro_bruto"] / df["faturamento_liquido"]) * 100).round(2),
        0.0
    )
    
    # Variáveis Temporais Auxiliares para o Dashboard
    df["ano_mes"] = df["data_pedido"].dt.strftime("%Y-%m")
    df["mes_nome"] = df["data_pedido"].dt.strftime("%b")
    df["mes_num"] = df["data_pedido"].dt.month
    df["dia_semana"] = df["data_pedido"].dt.day_name()
    
    # Mapeamento do dia da semana em português
    dias_pt = {
        "Monday": "Segunda-feira",
        "Tuesday": "Terça-feira",
        "Wednesday": "Quarta-feira",
        "Thursday": "Quinta-feira",
        "Friday": "Sexta-feira",
        "Saturday": "Sábado",
        "Sunday": "Domingo"
    }
    df["dia_semana_pt"] = df["dia_semana"].map(dias_pt)
    
    print("[✓] 11 Colunas derivadas criadas com sucesso (valor_bruto, faturamento_liquido, lucro_bruto, margem, etc.).")
    
    # 7. Auditoria de Qualidade Final
    nulos_restantes = df.isnull().sum().sum()
    if nulos_restantes == 0:
        print("[✓] Auditoria de Integridade: ZERO valores nulos restantes na base.")
    else:
        print(f"[!] ATENÇÃO: Ainda restam {nulos_restantes} nulos na base.")
        
    # 8. Salvando a base tratada
    df.to_csv(caminho_saida, index=False, encoding="utf-8")
    print(f"[✓] Base tratada exportada para '{caminho_saida}' com {len(df)} linhas e {len(df.columns)} colunas.")
    print("=" * 70)
    
    return df

if __name__ == "__main__":
    executar_pipeline_tratamento()
