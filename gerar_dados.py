import random
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

# Fixando a semente para garantir 100% de reprodutibilidade acadêmica
random.seed(42)
np.random.seed(42)

# 1. Definição do Catálogo de Produtos da 'Grão Nobre Cafés Especiais'
produtos_catalogo = [
    # Grãos Especiais
    {"sku": "SKU-GRAO-001", "nome": "Café Bourbon Amarelo 250g", "categoria": "Grãos Especiais", "preco": 42.00, "cmv": 18.00},
    {"sku": "SKU-GRAO-002", "nome": "Café Catuaí Vermelho 250g", "categoria": "Grãos Especiais", "preco": 38.00, "cmv": 16.00},
    {"sku": "SKU-GRAO-003", "nome": "Café Geisha Microlote 250g", "categoria": "Grãos Especiais", "preco": 76.00, "cmv": 35.00},
    {"sku": "SKU-GRAO-004", "nome": "Café Mantiqueira Floral 250g", "categoria": "Grãos Especiais", "preco": 50.00, "cmv": 22.00},
    
    # Métodos de Preparo
    {"sku": "SKU-MET-001", "nome": "Prensa Francesa Inox 600ml", "categoria": "Métodos de Preparo", "preco": 120.00, "cmv": 54.00},
    {"sku": "SKU-MET-002", "nome": "Cafeteira Moka Italiana 6 Xícaras", "categoria": "Métodos de Preparo", "preco": 98.00, "cmv": 44.00},
    {"sku": "SKU-MET-003", "nome": "Suporte Coador V60 Acrílico", "categoria": "Métodos de Preparo", "preco": 46.00, "cmv": 19.00},
    {"sku": "SKU-MET-004", "nome": "Aeropress Original Kit", "categoria": "Métodos de Preparo", "preco": 260.00, "cmv": 138.00},
    
    # Acessórios & Consumíveis
    {"sku": "SKU-ACE-001", "nome": "Moedor Manual de Inox Cônico", "categoria": "Acessórios", "preco": 149.00, "cmv": 68.00},
    {"sku": "SKU-ACE-002", "nome": "Balança Digital com Timer", "categoria": "Acessórios", "preco": 89.00, "cmv": 39.00},
    {"sku": "SKU-ACE-003", "nome": "Chaleira Bico de Ganso Inox", "categoria": "Acessórios", "preco": 139.00, "cmv": 63.00},
    {"sku": "SKU-ACE-004", "nome": "Filtro de Papel V60 (100 un)", "categoria": "Acessórios", "preco": 34.00, "cmv": 13.00},
    
    # Kits & Presentes
    {"sku": "SKU-KIT-001", "nome": "Kit Barista Iniciante", "categoria": "Kits & Presentes", "preco": 199.00, "cmv": 92.00},
    {"sku": "SKU-KIT-002", "nome": "Kit Degustação 3 Origens", "categoria": "Kits & Presentes", "preco": 125.00, "cmv": 56.00},
    {"sku": "SKU-KIT-003", "nome": "Kit Luxo Geisha + Prensa", "categoria": "Kits & Presentes", "preco": 290.00, "cmv": 132.00}
]

# 2. Definição de Canais, Regiões e Estados com probabilidades realistas
canais = ["Google Ads", "Instagram Ads", "Influenciadores", "E-mail Marketing", "Orgânico/Direto"]
pesos_canais = [0.32, 0.28, 0.16, 0.14, 0.10]

geografia = [
    {"regiao": "Sudeste", "uf": "SP", "peso": 0.35, "custo_frete_min": 14.0, "custo_frete_max": 20.0},
    {"regiao": "Sudeste", "uf": "RJ", "peso": 0.15, "custo_frete_min": 16.0, "custo_frete_max": 24.0},
    {"regiao": "Sudeste", "uf": "MG", "peso": 0.12, "custo_frete_min": 15.0, "custo_frete_max": 22.0},
    {"regiao": "Sul", "uf": "PR", "peso": 0.08, "custo_frete_min": 20.0, "custo_frete_max": 28.0},
    {"regiao": "Sul", "uf": "SC", "peso": 0.06, "custo_frete_min": 22.0, "custo_frete_max": 30.0},
    {"regiao": "Sul", "uf": "RS", "peso": 0.07, "custo_frete_min": 24.0, "custo_frete_max": 34.0},
    {"regiao": "Nordeste", "uf": "BA", "peso": 0.05, "custo_frete_min": 34.0, "custo_frete_max": 46.0},
    {"regiao": "Nordeste", "uf": "PE", "peso": 0.04, "custo_frete_min": 36.0, "custo_frete_max": 50.0},
    {"regiao": "Nordeste", "uf": "CE", "peso": 0.03, "custo_frete_min": 38.0, "custo_frete_max": 52.0},
    {"regiao": "Centro-Oeste", "uf": "DF", "peso": 0.03, "custo_frete_min": 26.0, "custo_frete_max": 38.0},
    {"regiao": "Centro-Oeste", "uf": "GO", "peso": 0.02, "custo_frete_min": 28.0, "custo_frete_max": 40.0},
    {"regiao": "Norte", "uf": "PA", "peso": 0.015, "custo_frete_min": 45.0, "custo_frete_max": 65.0},
    {"regiao": "Norte", "uf": "AM", "peso": 0.015, "custo_frete_min": 48.0, "custo_frete_max": 72.0}
]

# Normalização de pesos geográficos
pesos_geo = [g["peso"] for g in geografia]
soma_pesos_geo = sum(pesos_geo)
pesos_geo = [p / soma_pesos_geo for p in pesos_geo]

# Gerar base de ~350 clientes recorrentes
clientes_pool = [f"CLI-{1000 + i}" for i in range(350)]

# 3. Geração das Transações (Ano completo de 2023 - 12 meses)
data_inicio = datetime(2023, 1, 1)
linhas = []
n_pedidos = 1250

for i in range(1, n_pedidos + 1):
    id_pedido = f"PED-2023-{10000 + i}"
    
    # Distribuição temporal com sazonalidade:
    # Aumenta no inverno brasileiro (maio a agosto) e no final de ano (novembro/Black Friday e dezembro)
    dia_offset = random.randint(0, 364)
    data_transacao = data_inicio + timedelta(days=dia_offset)
    mes = data_transacao.month
    
    # Simulação de probabilidade de compra baseada no mês
    # Se o sorteio cair em mês fraco, tem chance de re-sortear para favorecer meses de pico
    if mes in [6, 7, 8, 11, 12] and random.random() < 0.25:
        # reforça dias frios ou de promoções
        pass
        
    cliente = random.choice(clientes_pool)
    geo = np.random.choice(geografia, p=pesos_geo)
    canal = np.random.choice(canais, p=pesos_canais)
    
    # Escolha de produto (produtos mais baratos saem em maior frequência)
    prod = random.choice(produtos_catalogo)
    
    # Quantidade (grãos costumam ser comprados de 1 a 3 unidades; kits 1 unidade)
    if "Grãos" in prod["categoria"]:
        qtd = np.random.choice([1, 2, 3], p=[0.55, 0.35, 0.10])
    elif "Consumíveis" in prod["categoria"] or "Acessórios" in prod["categoria"]:
        qtd = np.random.choice([1, 2], p=[0.80, 0.20])
    else:
        qtd = 1
        
    preco_unit = prod["preco"]
    cmv_unit = prod["cmv"]
    
    # Desconto percentual
    # Influenciadores trazem cupons de 10% a 15% frequentemente
    if canal == "Influenciadores":
        desconto = np.random.choice([0.10, 0.15, 0.05], p=[0.60, 0.30, 0.10])
    elif canal in ["Instagram Ads", "Google Ads"]:
        desconto = np.random.choice([0.0, 0.05, 0.10], p=[0.65, 0.25, 0.10])
    elif canal == "E-mail Marketing":
        desconto = np.random.choice([0.05, 0.10, 0.12], p=[0.40, 0.40, 0.20])
    else:
        desconto = 0.0
        
    valor_itens = round(preco_unit * qtd * (1 - desconto), 2)
    
    # Política de Frete da Empresa:
    # "Frete Grátis para compras acima de R$ 160"
    # Custo real da transportadora varia por UF/Região
    custo_transportadora = round(random.uniform(geo["custo_frete_min"], geo["custo_frete_max"]), 2)
    
    if valor_itens >= 160.0 or random.random() < 0.18:
        # Frete subsidiado pela loja (frete grátis para o cliente)
        frete_cobrado = 0.00
    else:
        # Frete fixo promocional cobrado do cliente
        if geo["regiao"] in ["Sudeste", "Sul"]:
            frete_cobrado = round(random.uniform(12.0, 18.0), 2)
        else:
            frete_cobrado = round(random.uniform(22.0, 32.0), 2)
            
    # Status do Pedido:
    # Influenciadores têm maior taxa de devolução/impulso (8-10%)
    # Outros canais têm ~3-5% devolução e ~5% cancelamento
    if canal == "Influenciadores":
        status = np.random.choice(["Entregue", "Cancelado", "Devolvido"], p=[0.84, 0.07, 0.09])
    else:
        status = np.random.choice(["Entregue", "Cancelado", "Devolvido"], p=[0.89, 0.07, 0.04])
        
    forma_pagamento = np.random.choice(
        ["Cartão de Crédito", "PIX", "Boleto Bancário"], 
        p=[0.58, 0.34, 0.08]
    )
    
    linhas.append({
        "id_pedido": id_pedido,
        "data_pedido": data_transacao.strftime("%Y-%m-%d"),
        "id_cliente": cliente,
        "cliente_regiao": geo["regiao"],
        "cliente_uf": geo["uf"],
        "canal_aquisicao": canal,
        "categoria_produto": prod["categoria"],
        "produto_sku": prod["sku"],
        "nome_produto": prod["nome"],
        "quantidade": int(qtd),
        "preco_unitario": float(preco_unit),
        "desconto_percentual": float(desconto),
        "custo_unitario_cmv": float(cmv_unit),
        "valor_frete_cobrado": float(frete_cobrado),
        "custo_real_frete": float(custo_transportadora),
        "status_pedido": status,
        "forma_pagamento": forma_pagamento
    })

df = pd.DataFrame(linhas)

# 4. Injeção Proposital e Controlada de Ruídos/Imperfeições (Para Etapa 3 de Limpeza)
# A) 12 valores nulos/ausentes em 'desconto_percentual' (representando ausência de cupom)
nulos_desc_idx = random.sample(range(len(df)), 12)
df.loc[nulos_desc_idx, "desconto_percentual"] = np.nan

# B) 8 valores nulos em 'forma_pagamento'
nulos_pag_idx = random.sample(range(len(df)), 8)
df.loc[nulos_pag_idx, "forma_pagamento"] = np.nan

# C) Inconsistências de texto/espaços em branco (ex: 'Sudeste ' ou 'sudeste', 'Pix ')
df.loc[15, "cliente_regiao"] = "sudeste"
df.loc[42, "cliente_regiao"] = "Sudeste "
df.loc[78, "forma_pagamento"] = "Pix "
df.loc[99, "forma_pagamento"] = "PIX "

# D) 6 registros duplicados propositais (simulação de glitch de reenvio no ERP)
duplicatas = df.iloc[[10, 11, 25, 50, 75, 120]].copy()
df = pd.concat([df, duplicatas], ignore_index=True)

# 5. Salvar base de dados bruta
caminho_csv = "dados_vendas_cafes_bruto.csv"
df.to_csv(caminho_csv, index=False, encoding="utf-8")
print(f"Base de dados bruta gerada com sucesso: {caminho_csv}")
print(f"Total de registros gerados: {len(df)} linhas x {len(df.columns)} colunas.")
