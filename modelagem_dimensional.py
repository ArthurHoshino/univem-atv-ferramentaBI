"""
================================================================================
PROJETO DE BUSINESS INTELLIGENCE - CICLO II (PRODUTO FINAL CONSOLIDADO)
ETAPA 7: MODELAGEM DIMENSIONAL AVANÇADA (STAR SCHEMA) EM SQLITE
EMPRESA: Grão Nobre Cafés Especiais D2C
================================================================================
Este script implementa o processo de ETL e carga no Data Warehouse local (dw_grao_nobre.db),
desmembrando a base tratada em um modelo dimensional formal de Esquema Estrela:
- 1 Tabela Fato: fato_vendas
- 5 Tabelas Dimensão: dim_tempo, dim_produto, dim_cliente, dim_canal, dim_status_pagamento
"""

import sqlite3
import pandas as pd
import numpy as np

def construir_data_warehouse(
    caminho_csv: str = "dados_vendas_cafes_tratado.csv",
    caminho_banco: str = "dw_grao_nobre.db"
):
    print("=" * 70)
    print("INICIANDO CONSTRUÇÃO DO DATA WAREHOUSE DIMENSIONAL (SQLITE)")
    print("=" * 70)
    
    # 1. Carregamento da base tratada auditada
    df = pd.read_csv(caminho_csv)
    df["data_pedido"] = pd.to_datetime(df["data_pedido"])
    print(f"[-] Base tratada carregada: {len(df)} registros.")
    
    # 2. Conexão com SQLite
    conn = sqlite3.connect(caminho_banco)
    cursor = conn.cursor()
    
    # Habilitar suporte a chaves estrangeiras no SQLite
    cursor.execute("PRAGMA foreign_keys = ON;")
    
    # 3. DDL - Criação das Tabelas do Esquema Estrela
    print("[-] Criando tabelas dimensionais e tabela fato (DDL)...")
    
    # Drop prévio de tabelas para garantir idempotência
    cursor.executescript("""
        DROP TABLE IF EXISTS fato_vendas;
        DROP TABLE IF EXISTS dim_tempo;
        DROP TABLE IF EXISTS dim_produto;
        DROP TABLE IF EXISTS dim_cliente;
        DROP TABLE IF EXISTS dim_canal;
        DROP TABLE IF EXISTS dim_status_pagamento;
    """)
    
    # 3.1 DIMENSÃO TEMPO
    cursor.execute("""
        CREATE TABLE dim_tempo (
            sk_tempo INTEGER PRIMARY KEY,           -- Chave substituta (YYYYMMDD)
            data_completa TEXT NOT NULL UNIQUE,     -- Data no formato YYYY-MM-DD
            ano INTEGER NOT NULL,
            mes INTEGER NOT NULL,
            nome_mes TEXT NOT NULL,
            ano_mes TEXT NOT NULL,
            trimestre INTEGER NOT NULL,
            dia INTEGER NOT NULL,
            dia_semana TEXT NOT NULL,
            eh_fim_de_semana INTEGER NOT NULL       -- 1 para Sáb/Dom, 0 caso contrário
        );
    """)
    
    # 3.2 DIMENSÃO PRODUTO
    cursor.execute("""
        CREATE TABLE dim_produto (
            sk_produto INTEGER PRIMARY KEY AUTOINCREMENT,
            produto_sku TEXT NOT NULL UNIQUE,       -- Chave natural de negócio
            nome_produto TEXT NOT NULL,
            categoria_produto TEXT NOT NULL,
            preco_tabela REAL NOT NULL,
            custo_referencia_cmv REAL NOT NULL
        );
    """)
    
    # 3.3 DIMENSÃO CLIENTE
    cursor.execute("""
        CREATE TABLE dim_cliente (
            sk_cliente INTEGER PRIMARY KEY AUTOINCREMENT,
            id_cliente TEXT NOT NULL UNIQUE,        -- Chave natural
            cliente_regiao TEXT NOT NULL,
            cliente_uf TEXT NOT NULL,
            segmento_cliente TEXT NOT NULL          -- Classificação de relacionamento
        );
    """)
    
    # 3.4 DIMENSÃO CANAL DE AQUISIÇÃO
    cursor.execute("""
        CREATE TABLE dim_canal (
            sk_canal INTEGER PRIMARY KEY AUTOINCREMENT,
            nome_canal TEXT NOT NULL UNIQUE,        -- Chave natural
            tipo_midia TEXT NOT NULL                -- Paga vs Orgânica
        );
    """)
    
    # 3.5 DIMENSÃO STATUS & PAGAMENTO
    cursor.execute("""
        CREATE TABLE dim_status_pagamento (
            sk_status_pagamento INTEGER PRIMARY KEY AUTOINCREMENT,
            status_pedido TEXT NOT NULL,
            forma_pagamento TEXT NOT NULL,
            UNIQUE(status_pedido, forma_pagamento)
        );
    """)
    
    # 3.6 TABELA FATO VENDAS
    cursor.execute("""
        CREATE TABLE fato_vendas (
            id_fato INTEGER PRIMARY KEY AUTOINCREMENT,
            id_pedido TEXT NOT NULL,                -- Chave degenerada
            sk_tempo INTEGER NOT NULL,              -- FK para dim_tempo
            sk_produto INTEGER NOT NULL,            -- FK para dim_produto
            sk_cliente INTEGER NOT NULL,            -- FK para dim_cliente
            sk_canal INTEGER NOT NULL,              -- FK para dim_canal
            sk_status_pagamento INTEGER NOT NULL,   -- FK para dim_status_pagamento
            
            -- Métricas Numéricas Aditivas e Fatos Contábeis
            quantidade INTEGER NOT NULL,
            preco_unitario REAL NOT NULL,
            desconto_percentual REAL NOT NULL,
            valor_bruto REAL NOT NULL,
            valor_desconto REAL NOT NULL,
            faturamento_liquido REAL NOT NULL,
            custo_unitario_cmv REAL NOT NULL,
            custo_total_cmv REAL NOT NULL,
            valor_frete_cobrado REAL NOT NULL,
            custo_real_frete REAL NOT NULL,
            subsidio_frete_loja REAL NOT NULL,
            lucro_bruto REAL NOT NULL,
            margem_bruta_pct REAL NOT NULL,
            
            FOREIGN KEY (sk_tempo) REFERENCES dim_tempo(sk_tempo),
            FOREIGN KEY (sk_produto) REFERENCES dim_produto(sk_produto),
            FOREIGN KEY (sk_cliente) REFERENCES dim_cliente(sk_cliente),
            FOREIGN KEY (sk_canal) REFERENCES dim_canal(sk_canal),
            FOREIGN KEY (sk_status_pagamento) REFERENCES dim_status_pagamento(sk_status_pagamento)
        );
    """)
    print("[✓] Tabelas do Esquema Estrela criadas com sucesso.")
    
    # -------------------------------------------------------------------------
    # 4. CARGA DAS TABELAS DIMENSIONAIS
    # -------------------------------------------------------------------------
    print("[-] Populando dimensões...")
    
    # 4.1 Popular dim_tempo (cobre todas as datas únicas do ano de 2023)
    datas_unicas = pd.date_range(start="2023-01-01", end="2023-12-31")
    df_tempo = pd.DataFrame({
        "sk_tempo": datas_unicas.strftime("%Y%m%d").astype(int),
        "data_completa": datas_unicas.strftime("%Y-%m-%d"),
        "ano": datas_unicas.year,
        "mes": datas_unicas.month,
        "nome_mes": datas_unicas.strftime("%b"),
        "ano_mes": datas_unicas.strftime("%Y-%m"),
        "trimestre": datas_unicas.quarter,
        "dia": datas_unicas.day,
        "dia_semana": datas_unicas.day_name(),
        "eh_fim_de_semana": datas_unicas.dayofweek.isin([5, 6]).astype(int)
    })
    df_tempo.to_sql("dim_tempo", conn, if_exists="append", index=False)
    print(f"[✓] dim_tempo populada: {len(df_tempo)} registros de datas.")
    
    # 4.2 Popular dim_produto
    df_produto_unique = (
        df.groupby("produto_sku")
        .agg({
            "nome_produto": "first",
            "categoria_produto": "first",
            "preco_unitario": "first",
            "custo_unitario_cmv": "first"
        })
        .reset_index()
        .rename(columns={
            "preco_unitario": "preco_tabela",
            "custo_unitario_cmv": "custo_referencia_cmv"
        })
    )
    df_produto_unique.to_sql("dim_produto", conn, if_exists="append", index=False)
    print(f"[✓] dim_produto populada: {len(df_produto_unique)} produtos únicos.")
    
    # 4.3 Popular dim_cliente
    # Definindo segmento do cliente por contagem de pedidos na base
    pedidos_por_cliente = df["id_cliente"].value_counts()
    df_cliente_unique = (
        df.groupby("id_cliente")
        .agg({
            "cliente_regiao": "first",
            "cliente_uf": "first"
        })
        .reset_index()
    )
    df_cliente_unique["segmento_cliente"] = df_cliente_unique["id_cliente"].map(
        lambda c: "Recorrente (Fiel)" if pedidos_por_cliente.get(c, 0) >= 4 else "Ocasional / Novo"
    )
    df_cliente_unique.to_sql("dim_cliente", conn, if_exists="append", index=False)
    print(f"[✓] dim_cliente populada: {len(df_cliente_unique)} clientes mapeados.")
    
    # 4.4 Popular dim_canal
    canais_unicos = df["canal_aquisicao"].unique()
    midia_map = {
        "Google Ads": "Tráfego Pago",
        "Instagram Ads": "Tráfego Pago",
        "Influenciadores": "Parceria / Influência",
        "E-mail Marketing": "Própria / Retenção",
        "Orgânico/Direto": "Tráfego Orgânico"
    }
    df_canal = pd.DataFrame({
        "nome_canal": canais_unicos,
        "tipo_midia": [midia_map.get(c, "Outros") for c in canais_unicos]
    })
    df_canal.to_sql("dim_canal", conn, if_exists="append", index=False)
    print(f"[✓] dim_canal populada: {len(df_canal)} canais mapeados.")
    
    # 4.5 Popular dim_status_pagamento
    df_status_pag = (
        df[["status_pedido", "forma_pagamento"]]
        .drop_duplicates()
        .reset_index(drop=True)
    )
    df_status_pag.to_sql("dim_status_pagamento", conn, if_exists="append", index=False)
    print(f"[✓] dim_status_pagamento populada: {len(df_status_pag)} combinações de status e pagamento.")
    
    # -------------------------------------------------------------------------
    # 5. CARGA DA TABELA FATO (RESOLUÇÃO DE CHAVES ESTRANGEIRAS)
    # -------------------------------------------------------------------------
    print("[-] Resolvendo chaves substitutas (Surrogate Keys) para a fato_vendas...")
    
    # Obter os mapeamentos de Surrogate Keys do banco
    map_produto = pd.read_sql("SELECT sk_produto, produto_sku FROM dim_produto", conn).set_index("produto_sku")["sk_produto"].to_dict()
    map_cliente = pd.read_sql("SELECT sk_cliente, id_cliente FROM dim_cliente", conn).set_index("id_cliente")["sk_cliente"].to_dict()
    map_canal = pd.read_sql("SELECT sk_canal, nome_canal FROM dim_canal", conn).set_index("nome_canal")["sk_canal"].to_dict()
    
    df_sp_db = pd.read_sql("SELECT sk_status_pagamento, status_pedido, forma_pagamento FROM dim_status_pagamento", conn)
    map_status_pag = {
        (row["status_pedido"], row["forma_pagamento"]): row["sk_status_pagamento"]
        for _, row in df_sp_db.iterrows()
    }
    
    # Construir linhas da Fato
    fato_rows = []
    for _, row in df.iterrows():
        sk_tempo = int(row["data_pedido"].strftime("%Y%m%d"))
        sk_prod = map_produto[row["produto_sku"]]
        sk_cli = map_cliente[row["id_cliente"]]
        sk_can = map_canal[row["canal_aquisicao"]]
        sk_sp = map_status_pag[(row["status_pedido"], row["forma_pagamento"])]
        
        fato_rows.append({
            "id_pedido": row["id_pedido"],
            "sk_tempo": sk_tempo,
            "sk_produto": sk_prod,
            "sk_cliente": sk_cli,
            "sk_canal": sk_can,
            "sk_status_pagamento": sk_sp,
            "quantidade": int(row["quantidade"]),
            "preco_unitario": float(row["preco_unitario"]),
            "desconto_percentual": float(row["desconto_percentual"]),
            "valor_bruto": float(row["valor_bruto"]),
            "valor_desconto": float(row["valor_desconto"]),
            "faturamento_liquido": float(row["faturamento_liquido"]),
            "custo_unitario_cmv": float(row["custo_unitario_cmv"]),
            "custo_total_cmv": float(row["custo_total_cmv"]),
            "valor_frete_cobrado": float(row["valor_frete_cobrado"]),
            "custo_real_frete": float(row["custo_real_frete"]),
            "subsidio_frete_loja": float(row["subsidio_frete_loja"]),
            "lucro_bruto": float(row["lucro_bruto"]),
            "margem_bruta_pct": float(row["margem_bruta_pct"])
        })
        
    df_fato = pd.DataFrame(fato_rows)
    df_fato.to_sql("fato_vendas", conn, if_exists="append", index=False)
    print(f"[✓] fato_vendas populada com sucesso: {len(df_fato)} fatos carregados.")
    
    # -------------------------------------------------------------------------
    # 6. CRIAÇÃO DE ÍNDICES PARA ALTA PERFORMANCE DE CONSULTA EM BI
    # -------------------------------------------------------------------------
    print("[-] Criando índices de otimização relacional...")
    cursor.executescript("""
        CREATE INDEX idx_fato_tempo ON fato_vendas(sk_tempo);
        CREATE INDEX idx_fato_produto ON fato_vendas(sk_produto);
        CREATE INDEX idx_fato_cliente ON fato_vendas(sk_cliente);
        CREATE INDEX idx_fato_canal ON fato_vendas(sk_canal);
        CREATE INDEX idx_fato_status ON fato_vendas(sk_status_pagamento);
    """)
    conn.commit()
    print("[✓] Índices relacionais criados.")
    
    # -------------------------------------------------------------------------
    # 7. AUDITORIA E PROVA REAL SQL (CONCILIAÇÃO MATEMÁTICA)
    # -------------------------------------------------------------------------
    print("[-] Executando conciliação matemática via SQL...")
    sql_audit = """
        SELECT 
            COUNT(*) AS total_pedidos,
            ROUND(SUM(faturamento_liquido), 2) AS total_faturamento,
            ROUND(SUM(lucro_bruto), 2) AS total_lucro,
            ROUND((SUM(lucro_bruto) / SUM(faturamento_liquido)) * 100, 2) AS margem_ponderada_pct
        FROM fato_vendas;
    """
    res = cursor.execute(sql_audit).fetchone()
    print(f"[✓] Prova Real SQL:")
    print(f"    - Total Fatos: {res[0]} (esperado: 1250)")
    print(f"    - Faturamento Líquido: R$ {res[1]:,.2f} (esperado: R$ 152,967.75)")
    print(f"    - Lucro Bruto: R$ {res[2]:,.2f} (esperado: R$ 62,661.09)")
    print(f"    - Margem Ponderada: {res[3]}% (esperado: 40.96%)")
    
    assert res[0] == 1250, "Erro: Contagem de fatos divergente."
    assert abs(res[1] - 152967.75) < 0.05, "Erro: Faturamento divergente."
    assert abs(res[2] - 62661.09) < 0.05, "Erro: Lucro divergente."
    
    conn.close()
    print("=" * 70)
    print(f"BANCO DE DADOS DW CRIADO COM SUCESSO: '{caminho_banco}'")
    print("=" * 70)

if __name__ == "__main__":
    construir_data_warehouse()
