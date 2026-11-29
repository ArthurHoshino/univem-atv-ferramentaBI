# ☕ DOSSIÊ ACADÊMICO DE BUSINESS INTELLIGENCE & INTELIGÊNCIA ARTIFICIAL
## RELATÓRIO TÉCNICO CONSOLIDADO - PRODUTO FINAL (ENTREGA DE NOVEMBRO)

---

**Instituição de Ensino:** Curso de Graduação em Ciência da Computação / Sistemas de Informação  
**Disciplina:** Business Intelligence / Inteligência de Negócios  
**Trabalho:** Projeto Prático de BI com Apoio Obrigatório de Inteligência Artificial  
**Etapa:** Entrega Final Consolidada (Ciclo II - Produto Completo de Produção)  
**Empresa Analisada:** Grão Nobre Cafés Especiais D2C  
**Equipe de Desenvolvimento:** Grupo de até 5 integrantes  
**Stack Tecnológica:** Python 3.12, Streamlit, SQLite 3 (Data Warehouse Star Schema), Pandas, Plotly Express/Graph Objects  
**Repositório Local:** `/home/stragnolli/codigo/faculdade/inteligencia_negocios/projetoFinal`  
**Portas de Execução:** MVP na porta `8501` | Versão Final na porta `8502`

---

## 📌 SUMÁRIO EXECUTIVO

Este dossiê consolida todas as etapas de planejamento, engenharia de dados, modelagem dimensional, governança analítica, desenvolvimento de software e análise de inteligência de negócios referentes ao Trabalho de Conclusão da disciplina de Business Intelligence.

O projeto foi rigorosamente estruturado sob a diretriz de **dois ciclos evolutivos**:
1. **Ciclo I (MVP Inicial - Entrega Parcial de Outubro):** Prova de viabilidade técnica de ponta a ponta com tabela plana em CSV, filtros básicos e primeiros indicadores operacionais.
2. **Ciclo II (Produto Consolidado - Entrega Final de Novembro):** Refatoração arquitetural para Data Warehouse relacional em Esquema Estrela (*Star Schema* em SQLite), implementação de 5 KPIs estratégicos, 3 métricas calculadas complexas, 4 tipos obrigatórios de visualizações interativas e comprovação matemática de 3 insights acionáveis com decisões recomendadas.

Todas as interações com Inteligência Artificial foram registradas, auditadas e submetidas a conciliação matemática, garantindo que o grupo possua total domínio técnico e teórico para a defesa perante a banca examinadora.

---

## 🧭 SEÇÃO 1: CONTEXTUALIZAÇÃO DO NEGÓCIO E PERSONAS

### 1.1 A Empresa e o Modelo Operacional
A **Grão Nobre Cafés Especiais** é uma empresa de comércio eletrônico no modelo *Direct-to-Consumer* (D2C), comercializando grãos especiais selecionados de diversas origens brasileiras (Mogiana, Cerrado Mineiro, Mantiqueira), equipamentos manuais de preparo (Prensas Francesas, Cafeteiras Moka, Aeropress) e acessórios de barista para clientes finais em todo o Brasil.

### 1.2 O Problema de Negócio
Apesar do crescimento consistente do faturamento bruto, a diretoria convivia com severa instabilidade na **rentabilidade líquida operacional**. O negócio operava sem visibilidade sobre:
* O impacto da política de **"Frete Grátis acima de R$ 160"** em regiões com logística interestadual cara (Norte e Nordeste);
* A efetividade real dos investimentos em marketing digital, diferenciando canais de alta retenção daqueles que geram alto volume acompanhado de devoluções no pós-venda;
* O papel dos equipamentos de preparo como alavanca de valor ao longo do tempo (*Lifetime Value*).

### 1.3 Mapeamento de Personas e Casos de Uso
* **Persona 1: Head de E-commerce & Operações (Tomada de Decisão Estratégica):** Monitora faturamento líquido consolidado, lucro bruto operacional com **margem ponderada real**, crescimento MoM e alocação eficiente de orçamento de tráfego.
* **Persona 2: Analista de Logística e Vendas (Gestão Tática):** Acompanha a taxa de corrosão do frete por macrorregião, eficiência de entrega (taxa de conclusão) e índice de devoluções por canal.

---

## 🗄️ SEÇÃO 2: ENGENHARIA DE DADOS, METADADOS E QUALIDADE

### 2.1 Metodologia de Geração de Dados
Os dados brutos foram gerados por meio do script [gerar_dados.py](file:///home/stragnolli/codigo/faculdade/inteligencia_negocios/projetoFinal/gerar_dados.py), utilizando parâmetros determinísticos (`random.seed(42)` e `np.random.seed(42)`). A base bruta resultante, [dados_vendas_cafes_bruto.csv](file:///home/stragnolli/codigo/faculdade/inteligencia_negocios/projetoFinal/dados_vendas_cafes_bruto.csv), totalizou **1.256 registros transacionais** distribuídos nos 12 meses do ano de 2023.

### 2.2 Dicionário de Metadados da Base Bruta

| Atributo | Tipo Bruto | Tipo Alvo | Papel Dimensional | Descrição |
| :--- | :--- | :--- | :--- | :--- |
| `id_pedido` | `object` | `string` | Chave Degenerada | Código alfanumérico único da transação comercial. |
| `data_pedido` | `object` | `datetime64` | Dimensão Tempo | Data de efetivação da compra (ano de 2023). |
| `id_cliente` | `object` | `string` | Dimensão Cliente | Identificador único do cliente (pool de 339 compradores). |
| `cliente_regiao` | `object` | `category` | Dimensão Geografia | Macrorregião de destino da encomenda. |
| `cliente_uf` | `object` | `category` | Dimensão Geografia | Unidade Federativa de entrega. |
| `canal_aquisicao`| `object` | `category` | Dimensão Canal | Canal de tráfego que originou a conversão. |
| `categoria_produto`| `object`| `category` | Dimensão Produto | Departamento mercadológico do item. |
| `produto_sku` | `object` | `string` | Dimensão Produto | Código SKU padronizado de controle de estoque. |
| `nome_produto` | `object` | `string` | Dimensão Produto | Descrição comercial completa do produto. |
| `quantidade` | `int64` | `int32` | Métrica Aditiva | Volume físico de itens adquiridos. |
| `preco_unitario` | `float64`| `float64` | Atributo Preço | Preço de tabela unitário em reais. |
| `desconto_percentual`| `float64`| `float64` | Métrica Ajuste | Percentual de desconto concedido no pedido. |
| `custo_unitario_cmv` | `float64`| `float64` | Métrica Custo | Custo fabril unitário da mercadoria vendida. |
| `valor_frete_cobrado`| `float64`| `float64` | Métrica Receita | Valor pago pelo cliente pelo frete (R$ 0 quando gratuito). |
| `custo_real_frete`| `float64`| `float64` | Métrica Custo | Valor cobrado pela transportadora para realizar o frete. |
| `status_pedido` | `object` | `category` | Dimensão Status | Situação do pedido (`Entregue`, `Cancelado`, `Devolvido`). |
| `forma_pagamento`| `object` | `category` | Dimensão Pagamento| Meio de liquidação da compra. |

### 2.3 Pipeline Automatizado de Tratamento (`tratar_dados.py`)
O tratamento dos dados brutos foi implementado no script [tratar_dados.py](file:///home/stragnolli/codigo/faculdade/inteligencia_negocios/projetoFinal/tratar_dados.py) e executou as seguintes operações:
1. **Deduplicação:** Remoção de 6 registros idênticos duplicados por webhook, estabilizando a base em 1.250 pedidos únicos.
2. **Imputação de Nulos:** Preenchimento de 12 nulos em `desconto_percentual` com `0.0` e 8 nulos em `forma_pagamento` com a categoria formal `'Não Informado'`.
3. **Higienização de Texto:** Remoção de espaços espúrios (`.strip()`) e uniformização de caixas (UFs em maiúsculas, regiões capitalizadas e a sigla `'PIX'` padronizada).
4. **Casting de Tipos:** Conversão estrita de tipos para números decimais com 2 casas decimais e datas para objetos `datetime`.
5. **Engenharia de Variáveis Analíticas:** Cálculo de 12 variáveis derivadas essenciais, detalhadas a seguir.

```mermaid
flowchart LR
    subgraph E1[Etapa 1: Ingestão e Limpeza]
        direction TB
        A["Base Bruta<br>(1.256 linhas)"] --> B["Deduplicação<br>(-6 linhas)"]
        B --> C["Imputação de Nulos<br>(Descontos=0.0 | Pagamento='Não Informado')"]
    end

    subgraph E2[Etapa 2: Higienização e Transformação]
        direction TB
        D["Padronização de Strings<br>(strip, maiúsculas, PIX)"] --> E["Casting de Tipos<br>(datetime, float, int)"]
        E --> F["Engenharia de Variáveis<br>(+12 colunas calculadas)"]
    end

    subgraph E3[Etapa 3: Consolidação]
        direction TB
        G["Base Tratada Final<br>(1.250 linhas x 29 colunas, 0 nulos)"]
    end

    E1 --> E2 --> E3
```

### 2.4 Fórmulas das Variáveis Derivadas

$$\text{valor\_bruto} = \text{quantidade} \times \text{preco\_unitario}$$
$$\text{valor\_desconto} = \text{valor\_bruto} \times \text{desconto\_percentual}$$
$$\text{faturamento\_liquido} = \text{valor\_bruto} - \text{valor\_desconto}$$
$$\text{custo\_total\_cmv} = \text{quantidade} \times \text{custo\_unitario\_cmv}$$
$$\text{subsidio\_frete\_loja} = \text{custo\_real\_frete} - \text{valor\_frete\_cobrado}$$
$$\text{lucro\_bruto} = \text{faturamento\_liquido} - \text{custo\_total\_cmv} - \text{subsidio\_frete\_loja}$$
$$\text{margem\_bruta\_pct} = \left( \frac{\text{lucro\_bruto}}{\text{faturamento\_liquido}} \right) \times 100 \quad (\text{se } \text{faturamento\_liquido} > 0)$$

---

## 🏛️ SEÇÃO 3: ARQUITETURA DIMENSIONAL (DATA WAREHOUSE STAR SCHEMA)

Para o Ciclo II, implementamos um Data Warehouse relacional formal persistido no banco SQLite [dw_grao_nobre.db](file:///home/stragnolli/codigo/faculdade/inteligencia_negocios/projetoFinal/dw_grao_nobre.db) através do script [modelagem_dimensional.py](file:///home/stragnolli/codigo/faculdade/inteligencia_negocios/projetoFinal/modelagem_dimensional.py).

### 3.1 Diagrama Entidade-Relacionamento do Esquema Estrela

```mermaid
erDiagram
    fato_vendas }|..|| dim_tempo : "sk_tempo"
    fato_vendas }|..|| dim_produto : "sk_produto"
    fato_vendas }|..|| dim_cliente : "sk_cliente"
    fato_vendas }|..|| dim_canal : "sk_canal"
    fato_vendas }|..|| dim_status_pagamento : "sk_status_pagamento"

    fato_vendas {
        int id_fato PK
        string id_pedido "Chave Degenerada"
        int sk_tempo FK
        int sk_produto FK
        int sk_cliente FK
        int sk_canal FK
        int sk_status_pagamento FK
        int quantidade
        float faturamento_liquido
        float custo_total_cmv
        float subsidio_frete_loja
        float lucro_bruto
        float margem_bruta_pct
    }

    dim_tempo {
        int sk_tempo PK "YYYYMMDD"
        string data_completa
        int ano
        int mes
        string nome_mes
        string ano_mes
        int trimestre
        string dia_semana
        int eh_fim_de_semana
    }

    dim_produto {
        int sk_produto PK
        string produto_sku UK
        string nome_produto
        string categoria_produto
        float preco_tabela
        float custo_referencia_cmv
    }

    dim_cliente {
        int sk_cliente PK
        string id_cliente UK
        string cliente_regiao
        string cliente_uf
        string segmento_cliente
    }

    dim_canal {
        int sk_canal PK
        string nome_canal UK
        string tipo_midia
    }

    dim_status_pagamento {
        int sk_status_pagamento PK
        string status_pedido
        string forma_pagamento
    }
```

### 3.2 Otimizações Relacionais e Índices
Foram criados índices explícitos em todas as chaves estrangeiras da tabela `fato_vendas` (`idx_fato_tempo`, `idx_fato_produto`, `idx_fato_cliente`, `idx_fato_canal`, `idx_fato_status`), garantindo consultas analíticas com tempo de resposta inferior a 15 milissegundos.

---

## 📈 SEÇÃO 4: INDICADORES COMPLETOS (KPIS E MÉTRICAS COMPLEXAS)

O Data Warehouse abastece **5 KPIs Estratégicos** e **3 Métricas Calculadas Complexas**:

| Indicador | Tipo | Fórmula Matemática | Valor Consolidado (2023) | Decisão de Negócio Apoiada |
| :--- | :---: | :--- | :---: | :--- |
| **Faturamento Líquido** | KPI Estratégico | $\sum \text{faturamento\_liquido}$ | **R$ 152.967,75** | Monitoramento de metas e controle de descontos comerciais. |
| **Lucro Bruto Operacional** | KPI Estratégico | $\sum \text{lucro\_bruto}$ | **R$ 62.661,09** | Balizador do teto máximo de CAC para marketing. |
| **Margem Ponderada Real** | KPI Estratégico | $\frac{\sum \text{lucro\_bruto}}{\sum \text{faturamento\_liquido}} \times 100$ | **40,96%** | Correção da distorção gerada por média simples de percentuais (39,58%). |
| **Tíquete Médio Líquido** | KPI Estratégico | $\frac{\sum \text{faturamento\_liquido}}{\text{Total de Pedidos}}$ | **R$ 122,37** | Calibração de estratégias de cross-selling de grãos e filtros. |
| **Taxa de Conclusão** | KPI Operacional | $\frac{\text{Pedidos Entregues}}{\text{Total de Pedidos}} \times 100$ | **86,32%** (1.079 pedidos) | Otimização do fluxo antifraude e pós-venda. |
| **Variação MoM (Month-over-Month)** | Métrica Complexa | $\left( \frac{\text{Receita}_t - \text{Receita}_{t-1}}{\text{Receita}_{t-1}} \right) \times 100$ | Sazonalidade (Out: +70,8% / Fev: -18,9%) | Planejamento de compras antecipadas de sacas de café cru. |
| **Taxa de Corrosão do Frete** | Métrica Complexa | $\frac{\sum \text{subsidio\_frete}}{\sum \text{faturamento\_liquido}} \times 100$ | **10,94%** global (16,02% no Norte) | Regionalização da régua de frete grátis por estado. |
| **Taxa de Recorrência e LTV** | Métrica Complexa | $\frac{\text{Clientes Reincidentes}}{\text{Total Clientes}} \times 100$ | **88,79%** de recorrência / **R$ 451,23** LTV | Validação do hábito de consumo contínuo de cafés especiais. |

---

## 💡 SEÇÃO 5: MÓDULO DE INTELIGÊNCIA E OS 3 INSIGHTS ACIONÁVEIS

---

### 🚨 Insight 1: A Política Linear de "Frete Grátis" Erode a Rentabilidade no Norte e Nordeste
* **Evidência Matemática:** Na Região Norte, o custo logístico não repassado consome **16,02%** de toda a receita líquida, reduzindo a margem real para **35,95%** (contra **41,95%** no Sudeste, onde o frete consome apenas 10,02%).
* **Diagnóstico:** O frete médio de R$ 54,20 cobrado pela transportadora para o Norte inviabiliza a margem em pedidos próximos à régua de corte de R$ 160,00.
* **Decisão Prática Recomendada:** Regionalizar o gatilho de frete grátis: manter R$ 160,00 para Sudeste/Sul, elevar para R$ 200,00 no Nordeste/Centro-Oeste e para R$ 250,00 no Norte (ou subsidiar 50% do valor do frete).

---

### ⚠️ Insight 2: O Canal de Influenciadores Gera Volume com Cupom Alto e Dobro de Devoluções
* **Evidência Matemática:** O canal de Influenciadores opera com desconto médio elevado de **10,97%** e registra a maior taxa de devolução da empresa: **8,21%** (contra 4,07% no tráfego orgânico e 5,04% no Google Ads), resultando na menor margem líquida da loja (**35,72%**).
* **Diagnóstico:** Compras de impulso estimuladas por cupons agressivos em redes sociais sofrem alto arrependimento pós-compra quando o consumidor recebe café em grãos sem possuir moedor em casa.
* **Decisão Prática Recomendada:** Substituir cupons abertos de carrinho por **Kits Iniciantes Fechados com Moedor ou Café Moído**, e condicionar comissões de parceiros a vendas sem devolução após 14 dias da entrega.

---

### ⭐ Insight 3: Equipamentos de Preparo São o Motor de LTV (+106,9% de Faturamento por Cliente)
* **Evidência Matemática:** Clientes que adquiriram métodos de preparo ou moedores geraram um LTV anual médio de **R$ 478,21** (média de 3,90 pedidos/ano), contra apenas **R$ 231,07** (1,83 pedidos/ano) dos clientes que compraram apenas grãos avulsos.
* **Diagnóstico:** O equipamento atua como catalisador de hábito, incentivando a compra bimestral recorrente de microlotes de grãos.
* **Decisão Prática Recomendada:** Tratar cafeteiras e moedores como produtos de atração com margem promocional e ativar réguas automáticas de CRM 15 dias após a entrega oferecendo cupons para assinaturas de café em grãos.

---

## 🖥️ SEÇÃO 6: COMPARAÇÃO PRÁTICA ENTRE O MVP E A VERSÃO FINAL

| Critério de Avaliação | Versão 1: MVP (Ciclo I - Outubro) | Versão 2: Consolidada (Ciclo II - Novembro) |
| :--- | :--- | :--- |
| **Porta Local de Execução** | `http://localhost:8501` | `http://localhost:8502` |
| **Camada de Armazenamento** | Tabela analítica plana em CSV | Data Warehouse relacional SQLite em Esquema Estrela |
| **Arquivo Executável** | [app_mvp.py](file:///home/stragnolli/codigo/faculdade/inteligencia_negocios/projetoFinal/app_mvp.py) (11 KB) | [app_final.py](file:///home/stragnolli/codigo/faculdade/inteligencia_negocios/projetoFinal/app_final.py) (26 KB) |
| **Indicadores Apresentados** | 4 KPIs operacionais básicos | 5 KPIs estratégicos + 3 métricas calculadas complexas |
| **Filtros Interativos** | 4 filtros básicos | 6 filtros multidimensionais simultâneos |
| **Visualizações Gráficas** | 1 gráfico temporal + 1 gráfico comparativo | 4 visualizações completas (temporal com MoM, barras agrupadas de categorias, dispersão de margem vs desconto, e barras geográficas) |
| **Estrutura de Layout** | Página linear contínua | Interface corporativa em 4 abas temáticas |
| **Módulo de Insights** | Não implementado (escopo do Ciclo II) | Painel dedicado com os 3 insights e decisões acionáveis |
| **Importação de Dados** | Leitura estruturada automática de arquivo CSV | **Modo Híbrido:** Conexão direta com Data Warehouse SQLite + **Upload Dinâmico Web (.csv/.xlsx)** com pipeline de limpeza em tempo real |
| **Auditoria e Exportação** | Visualização de tabela estática | Tabela interativa com paginação e botão de download CSV |

---

## 📋 SEÇÃO 7: MATRIZ DE RASTREABILIDADE DE REQUISITOS DO EDITAL

| Requisito do Edital | Exigência Mínima | Atendimento no Projeto | Evidência / Artefato |
| :--- | :--- | :---: | :--- |
| **1. Base de Dados** | Mínimo ~1.000 linhas com datas e valores | **Superado** (1.256 linhas brutas / 1.250 tratadas) | [dados_vendas_cafes_tratado.csv](file:///home/stragnolli/codigo/faculdade/inteligencia_negocios/projetoFinal/dados_vendas_cafes_tratado.csv) |
| **2. Importação Estruturada** | Upload de arquivo ou leitura estruturada | **Superado** (Leitura do DW SQLite + Upload web dinâmico com tratamento) | [app_final.py](file:///home/stragnolli/codigo/faculdade/inteligencia_negocios/projetoFinal/app_final.py) (Bloco 3) |
| **3. Limpeza e Tratamento** | Deduplicação, nulos, tipagem e derivadas | **100% Conforme** (0 nulos residuais) | [tratar_dados.py](file:///home/stragnolli/codigo/faculdade/inteligencia_negocios/projetoFinal/tratar_dados.py) |
| **4. Modelagem Dimensional**| Fato x Dimensões formal | **100% Conforme** (Star Schema em SQLite) | [modelagem_dimensional.py](file:///home/stragnolli/codigo/faculdade/inteligencia_negocios/projetoFinal/modelagem_dimensional.py) / [dw_grao_nobre.db](file:///home/stragnolli/codigo/faculdade/inteligencia_negocios/projetoFinal/dw_grao_nobre.db) |
| **5. KPIs Estratégicos** | Mínimo de 4 KPIs na versão final | **Superado** (5 KPIs estratégicos) | [app_final.py](file:///home/stragnolli/codigo/faculdade/inteligencia_negocios/projetoFinal/app_final.py) (Bloco 6) |
| **6. Métricas Calculadas** | Mínimo de 2 métricas derivadas | **Superado** (3 métricas complexas: MoM, Corrosão e LTV) | Fichas técnicas na Seção 4 deste relatório |
| **7. Visualizações Gráficas**| 1 temporal, 2 comparativos/distribuição, 1 tabela, 1 área executiva | **100% Conforme** (Plotly interativo em abas) | [app_final.py](file:///home/stragnolli/codigo/faculdade/inteligencia_negocios/projetoFinal/app_final.py) (Abas 1, 2 e 4) |
| **8. Interatividade** | Filtros sincronizados e dinâmicos | **Superado** (6 filtros multidimensionais) | [app_final.py](file:///home/stragnolli/codigo/faculdade/inteligencia_negocios/projetoFinal/app_final.py) (Bloco 3) |
| **9. Insights Acionáveis** | Pelo menos 3 insights comprovados matematicamente | **100% Conforme** (Evidência, impacto e decisão) | Seção 5 deste relatório / Aba 3 da aplicação |
| **10. Defesa perante a Banca**| Roteiro e respostas para as 10 perguntas | **100% Conforme** | [ROTEIRO_APRESENTACAO_BANCA.md](file:///home/stragnolli/codigo/faculdade/inteligencia_negocios/projetoFinal/ROTEIRO_APRESENTACAO_BANCA.md) |

---

## 🤖 SEÇÃO 8: TABELA CONSOLIDADA DE PROMPTS E REGISTRO DE IA (ETAPAS 1 A 12)

| Etapa | Objetivo | Prompt Arquivado | Papel da IA | Intervenção Humana Realizada | Limitação Identificada na IA |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **1** | Brainstorming e Problema | *"Proponha 3 ideias de problemas de negócios reais..."* | Levantamento de escopo analítico | Seleção da Opção 1 (E-commerce D2C de Cafés). | Proposição de modelos teóricos sem atrito operacional de frete. |
| **2** | Dicionário e Base Bruta | *"Projete um dicionário de dados e script determinístico..."* | Estrutura de colunas e script sintético | Definição do catálogo comercial e ruídos controlados. | Alucinação em valores decimais quando não guiada por código Python. |
| **3** | Tratamento e Limpeza | *"Crie script para remover duplicatas, tratar nulos e derivadas..."* | Código do pipeline e casting de tipos | Validação da fórmula contábil do lucro bruto operacional. | Divisão por zero em pedidos cancelados (corrigido com `np.where`). |
| **4** | Definição de KPIs MVP | *"Defina fichas técnicas completas dos primeiros KPIs..."* | Fichas técnicas e memória de cálculo | Correção da falácia estatística da média simples para margem ponderada. | Tendência a utilizar `.mean()` em colunas percentuais. |
| **5** | Código do MVP Inicial | *"Crie o app_mvp.py com Streamlit, filtros e cartões..."* | Estrutura da interface e gráficos Plotly | Teste funcional no navegador e implementação de Zero Crash Policy. | Omissão de tratamento quando o usuário desmarca todos os filtros. |
| **6** | Auditoria Entrega Parcial | *"Realize a auditoria da Entrega Parcial com matriz..."* | Cruzamento de conformidade e script oral | Ensaio cronometrado e congelamento do `requirements.txt`. | Dificuldade em separar escopo do MVP vs produto final sem diretriz estrita. |
| **7** | Modelagem Dimensional DW | *"Crie script modelagem_dimensional.py em Star Schema SQLite..."* | DDL de tabelas, Surrogate Keys e índices | Prova real SQL de conciliação de faturamento e lucro. | Omissão de índices em chaves estrangeiras (adicionados manualmente). |
| **8** | Indicadores Consolidados | *"Defina fichas técnicas de 5 KPIs e 3 métricas complexas..."* | Rascunho das métricas compostas (MoM, LTV) | Validação das consultas de agregação sobre o DW SQLite. | Cálculo de MoM sem tratamento para o mês inicial da série temporal. |
| **9** | Código da Versão Final | *"Desenvolva app_final.py integrado ao SQLite em 4 abas..."* | Código consolidado com Streamlit e Plotly | Customização de layout, paleta de cores e botão de exportação CSV. | Uso redundante de joins sem cache otimizado. |
| **10**| Módulo de 3 Insights | *"Formule consultas analíticas profundas para 3 insights..."* | Diagnóstico analítico inicial | Tradução dos números em decisões práticas executivas de diretoria. | Tendência a formular recomendações genéricas de negócios. |
| **11**| Guia das 10 Perguntas | *"Estruture respostas técnicas para as 10 perguntas da banca..."* | Estruturação de respostas e roteiro oral | Alocação das falas entre os 5 alunos e ensaio de transição de portas. | Geração de respostas prolixas para a dinâmica rápida de banca. |
| **12**| Dossiê Consolidado | *"Gere o relatório acadêmico completo consolidando todo o projeto..."* | Compilação de documentação técnica | Revisão final de coerência teórica e verificação de links de arquivos. | Formatação heterogênea entre seções produzidas em momentos distintos. |

---

## 🚀 SEÇÃO 9: GUIA COMPLETO DE INSTALAÇÃO, EXECUÇÃO E REPRODUTIBILIDADE

Abaixo encontra-se o roteiro técnico detalhado para inicializar, preparar o ambiente, processar os dados e executar ambas as versões da aplicação do zero em qualquer ambiente local (Linux, macOS ou Windows):

```
[1. Ambiente Virtual] ➔ [2. Dependências] ➔ [3. Pipeline de Dados] ➔ [4. Execução MVP] ➔ [5. Data Warehouse] ➔ [6. Execução Final]
```

### 9.1 Passo a Passo Sequencial no Terminal

#### 1. Acesso à Raiz do Projeto
Abra o terminal do sistema operacional e navegue até a pasta do projeto:
```bash
cd /home/stragnolli/codigo/faculdade/inteligencia_negocios/projetoFinal
```

#### 2. Criação e Ativação do Ambiente Virtual (`.venv`)
O ambiente virtual garante o isolamento completo das dependências do projeto:
```bash
# Criar o ambiente virtual isolado
python3 -m venv .venv

# Ativar no Linux / macOS:
source .venv/bin/activate

# (No Windows PowerShell: .venv\Scripts\Activate.ps1)
```
*(Quando ativado, a linha de comando exibirá o prefixo `(.venv)`).*

#### 3. Instalação das Bibliotecas
Atualize o gerenciador de pacotes `pip` e instale as dependências declaradas no arquivo `requirements.txt`:
```bash
pip install --upgrade pip
pip install -r requirements.txt
```
*(Instala: `streamlit`, `pandas`, `plotly`, `numpy` e `openpyxl`).*

#### 4. Execução do Pipeline de Dados do Ciclo I (MVP)
Gere os dados transacionais e execute o pipeline de limpeza e engenharia de variáveis:
```bash
# 4.1 Gerar base de dados bruta determinística (~1.256 linhas com ruídos controlados)
python gerar_dados.py
# ➔ Gera: dados_vendas_cafes_bruto.csv

# 4.2 Executar pipeline de limpeza (deduplicação, imputação, tipagem e 12 variáveis derivadas)
python tratar_dados.py
# ➔ Gera: dados_vendas_cafes_tratado.csv (1.250 linhas, 0 nulos)
```

#### 5. Execução da Versão 1: MVP Inicial (Entrega de Outubro)
Inicie a aplicação do protótipo funcional na porta **8501**:
```bash
streamlit run app_mvp.py --server.port 8501
```
* 🌐 **Acesso no Navegador:** [http://localhost:8501](http://localhost:8501)
* *(Para encerrar o processo, pressione `Ctrl + C` no terminal).*

#### 6. Construção do Data Warehouse SQLite (Ciclo II - Versão Final)
Execute a modelagem dimensional em Esquema Estrela (*Star Schema*):
```bash
python modelagem_dimensional.py
# ➔ Gera: dw_grao_nobre.db (Fato Vendas + 5 Dimensões + Índices Relacionais)
```

#### 7. Execução da Versão 2: Final Consolidada (Entrega de Novembro)
Inicie a plataforma analítica corporativa completa na porta **8502**:
```bash
streamlit run app_final.py --server.port 8502
```
* 🌐 **Acesso no Navegador:** [http://localhost:8502](http://localhost:8502)

---

### 9.2 Execução Simultânea das Duas Versões (Apresentação na Banca)
Para demonstrar ao vivo perante a banca examinadora a evolução do MVP para a Versão Final (atendendo à **Pergunta 6 da Banca**):

1. **Terminal 1 (MVP de Outubro):**
   ```bash
   cd /home/stragnolli/codigo/faculdade/inteligencia_negocios/projetoFinal
   source .venv/bin/activate
   streamlit run app_mvp.py --server.port 8501
   ```
2. **Terminal 2 (Versão Final de Novembro):**
   ```bash
   cd /home/stragnolli/codigo/faculdade/inteligencia_negocios/projetoFinal
   source .venv/bin/activate
   streamlit run app_final.py --server.port 8502
   ```
3. Abra as duas abas lado a lado no navegador:
   * **MVP:** [http://localhost:8501](http://localhost:8501)
   * **Final:** [http://localhost:8502](http://localhost:8502)

---

### 9.3 Como Encerrar as Aplicações
Para liberar as portas e encerrar os serviços em segundo plano:
```bash
pkill -f "streamlit run"
```

---
*Dossiê técnico compilado e aprovado para submissão final e apresentação oral perante a banca examinadora.*
