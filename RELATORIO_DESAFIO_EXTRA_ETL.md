# RELATÓRIO TÉCNICO - DESAFIO EXTRA: ETL INTELIGENTE & ASSISTENTE IA
## Módulo de Ingestão, Higienização Automatizada e Análise de Completude de Dados para BI
**Curso:** Bacharelado em Ciência da Computação (BCC) & Bacharelado em Sistemas de Informação (BSI)  
**Disciplina:** Business Intelligence (Inteligência de Negócios)  
**Projeto:** Plataforma Analítica D2C — Grão Nobre Cafés Especiais  
**Versão:** 3.0 (Entrega Consolidada de Novembro — Arquitetura Modular `st.navigation`)  
**Status dos Níveis:** Bronze (40/40), Prata (30/30), Ouro (30/30), Bônus (+10 pts: B1 e B2) — **110 / 100 Pontos**

---

## 1. VISÃO GERAL DA ARQUITETURA & FLUXO DE DADOS

O módulo de **ETL Inteligente & Assistente IA** atua como a porta de entrada (*Data Ingestion & Staging Area*) da plataforma analítica Grão Nobre. Ele desacopla rigorosamente a camada de dados brutos (*Raw Layer*) da camada dimensional (*Analytics Layer / Star Schema*), assegurando que anomalias, dados heterogêneos ou formatos inconsistentes sejam tratados antes de alimentar os indicadores executivos.

```
+---------------------------------------------------------------------------------------------------+
|                                  FLUXO ARQUITETURAL INTEGRADO                                    |
+---------------------------------------------------------------------------------------------------+
|  1. INGESTÃO & QUALIDADE (Aba 1) 2. ETL AUTOMÁTICO (E1-E9)       3. COPILOT IA DEDICADO (Aba 0)  |
|  - Upload CSV / XLSX multi-abas  - Normalização de 5+ datas     - Dual-Engine: Google Gemini Real|
|  - Staging Bruto Intacto         - Limpeza Moeda R$ e %           (2.5 Flash) + Modo Local PLN   |
|  - Regras Manuais & JSON (R1-R5) - Correção Mojibake (latin1)   - Chatbot Livre + Sugestões B1   |
|  - Análise Completude (C1-C6)    - Deduplicação consentida      - Prévia Reativa Antes vs Depois |
+----------------------------------+------------------------------+--------------------------------+
                                                │
                                                ▼
+---------------------------------------------------------------------------------------------------+
|  4. AUDITORIA DE RELACIONAMENTOS (C5)                        5. DASHBOARD STAR SCHEMA (MVP/FINAL) |
|  - Diagnóstico de chaves órfãs em joins (Campinas 16,7%)     - 5 KPIs Financeiros e Operacionais  |
|  - Sincronização segura sem quebra (Zero Crash Policy)       - 4 Abas Analíticas Multidimensionais|
+---------------------------------------------------------------------------------------------------+
```

---

## 2. ARQUITETURA DUAL-ENGINE DO CHATBOT & SEPARAÇÃO VISUAL

Para garantir **máxima claridade visual** e **robustez acadêmica**, o sistema utiliza roteamento nativo `st.navigation` (`app_final.py`) separando o **Hub Inicial** (`pages_bi/home.py`), o **Estúdio de ETL & Copilot IA** (`pages_bi/etl_studio.py`) e o **Dashboard Executivo** (`pages_bi/dashboard.py`).

### 2.1. Dual-Engine do Copilot IA (`etl_core/assistente_ia.py`)
1. **IA Generativa Real (Google Gemini):** Integrada via biblioteca oficial `google-genai` (priorizando `gemini-3.8-flash` com fallback em cascata). Quando uma chave de API é informada na interface ou via `GEMINI_API_KEY`, o modelo interpreta linguagem natural livre e retorna propostas de regras estruturadas em JSON.
2. **Motor Semântico Local (PLN Offline):** Caso a aplicação esteja sem internet ou sem chave de API, o motor comuta automaticamente para regras determinísticas de PLN, respondendo sobre estatísticas, completude e propondo transformações sem depender de serviços externos.

### 2.2. Regras de ETL Implementadas & Decisões de Projeto

#### 2.2.1. Tratamento e Desambiguação de Datas (Requisito E1)
* **Formatos Suportados:**
  1. Brasileiro padrão: `DD/MM/AAAA` (ex: `03/10/2026`);
  2. Padrão ISO 8601: `AAAA-MM-DD` (ex: `2026-10-04`);
  3. Textual em português: `D de Mês. AAAA` (ex: `5 de out. 2026`);
  4. Ano com dois dígitos: `DD/MM/AA` (ex: `05/10/26`);
  5. Separador por traço: `DD-MM-AAAA` (ex: `07-10-2026`);
  6. Número serial do Excel (ex: inteiros `45568` convertidos para data base 1899-12-30).
* **Decisão de Projeto — Resolução de Ambiguidade (`01/02/2026`):**
  * *Escolha Adotada:* Convenção Pátria Brasileira (`dayfirst=True`), interpretando estritamente `01/02/2026` como **01 de Fevereiro de 2026**.
  * *Justificativa Técnica:* O projeto atende à empresa Grão Nobre Cafés Especiais sediada e atuante em território nacional (compras, notas fiscais eletrônicas e emissão de boletos no Brasil). No entanto, o motor intercepta previamente strings que iniciam com 4 dígitos (`^\d{4}-\d{2}-\d{2}`) para que formatos ISO explícitos (ex: `2026-10-04`) não sofram inversão indevida entre mês e dia.

### 2.2. Números, Moedas e Percentuais (Requisito E2)
* Remove automaticamente prefixos como `"R$"`, `"US$"`, espaços em branco e sufixos de moeda.
* Trata conflito de separadores:
  * Padrão brasileiro (`1.250,50` ou `980,00`): pontos de milhar são descartados e a vírgula é convertida em ponto decimal.
  * Padrão anglo-saxão (`1,250.50`): vírgula de milhar descartada e ponto preservado.
  * Notação percentual (`12,5%`): divide o valor por 100, gerando float `0.125`.

### 2.3. Correção de Encoding & Mojibake (Requisitos E3, E8, U5)
* O módulo inspeciona o arquivo e corrige caracteres com dupla codificação UTF-8 lidos como ISO-8859-1 (ex.: `"SÃ£o Paulo"` $\rightarrow$ `"São Paulo"`, `"MarÃ­lia"` $\rightarrow$ `"Marília"`).
* Para comparações e junções relacionais, os textos passam por normalização Unicode NFKD (removendo diacríticos e forçando minúsculas), enquanto um rótulo canônico de exibição formatado (*Title Case*) é mantido para apresentação ao usuário.

### 2.4. Tratamento de Valores Ausentes e Nulos Personalizados (Requisito E5)
* Não considera apenas `np.nan` ou `None`. O motor identifica como nulos strings comuns de sistemas legados: `""`, `"N/A"`, `"n/a"`, `"NULL"`, `"null"`, `"-"`, `"--"`, `"n/d"`, `"none"`, `"nan"`, `"sem informacao"`.

### 2.5. Deduplicação com Transparência e Consentimento (Requisito E9)
* O sistema identifica registros com chaves ou tuplas inteiras idênticas (ex.: pedido `1003` duplicado no arquivo de teste), contabiliza o impacto no log e remove com preservação da primeira ocorrência válida.

---

## 3. MOTOR DE REGRAS DO USUÁRIO & ESQUEMA JSON (R1 a R5)

O motor (`MotorRegrasUsuario`) permite que gestores sem conhecimento em SQL ou Python construam pipelines de transformação declarativos. Cada regra possui:
1. `id` único (UUID);
2. `tipo` da operação;
3. `nome` legível;
4. `ativo` (booleano para ligar/desligar sem excluir);
5. `parametros` específicos da operação.

### 3.1. Formato de Exportação/Importação JSON (R5)
```json
{
  "versao_schema": "2.0",
  "projeto": "Grao Nobre BI - ETL Inteligente",
  "regras": [
    {
      "id": "e9b5f492-2581-4279-8809-7d81a4cf1399",
      "tipo": "preencher_nulos",
      "nome": "Preencher valor com a média",
      "ativo": true,
      "parametros": {
        "coluna": "valor_r",
        "metodo": "media"
      }
    },
    {
      "id": "f2c3a105-1894-43cb-b09e-3199c0dae274",
      "tipo": "mapear_valor",
      "nome": "Atribuir Regiao Sudeste para Campinas",
      "ativo": true,
      "parametros": {
        "coluna": "cidade",
        "de": "Campinas",
        "para": "Campinas (Sudeste)"
      }
    },
    {
      "id": "84a6b291-3814-4eb9-a299-8255d61fbe61",
      "tipo": "coluna_calculada",
      "nome": "Cálculo de Receita Estimada",
      "ativo": true,
      "parametros": {
        "nome_coluna": "receita_estimada",
        "coluna_a": "qtd",
        "operacao": "*",
        "coluna_b": "valor_r"
      }
    }
  ]
}
```

---

## 4. ANÁLISE DE COMPLETUDE & AUDITORIA DE RELACIONAMENTOS (C1 a C6)

A aplicação inspeciona o esquema e os dados carregados em tempo de execução, confrontando-os com o catálogo formal de indicadores do BI:

| Indicador | Tipo | Campos Obrigatórios Mapeados | Status com `vendas_outubro.csv` + `cidades.xlsx` | Causa do Status / Ação Recomendada |
|---|---|---|---|---|
| **Faturamento Líquido** | KPI | `valor_r` / `valor` / `faturamento_liquido` | **PRONTO** (100%) | Campo monetário normalizado disponível. |
| **Tíquete Médio** | KPI | `id_pedido`, `valor_r` | **PRONTO** (100%) | Chave de pedido e valores disponíveis. |
| **Lucro Bruto & Margem** | KPI | `faturamento_liquido`, `custo_cmv` | **IMPOSSÍVEL** | A planilha de vendas de outubro não possui coluna de CMV ou Custo do Produto. Sugestão: Cruzar com catálogo de custos. |
| **Evolução Temporal** | Gráfico Linha | `data_pedido` / `data_da_venda`, `valor_r` | **PRONTO** (100%) | Datas harmonizadas para o mês de outubro/2026. |
| **Vendas por Região** | Mapa/Barras | `regiao`, `valor_r` | **PARCIAL** (16,7% afetado) | A coluna `regiao` é obtida via join com `cidades.xlsx`. A cidade **Campinas** é um registro órfão. Sugestão: cadastrar Campinas na dimensão ou criar regra de mapeamento. |
| **Desempenho por Categoria** | Gráfico Barras | `categoria_produto`, `valor_r` | **IMPOSSÍVEL** | Fonte não informa categoria de cafés. |
| **Canais / Vendedores** | Gráfico Barras | `vendedor` / `canal`, `valor_r` | **PRONTO** (100%) | Vendedores padronizados (Ana, Carlos). |

---

## 5. MATRIZ DE TESTES DE CASOS EXTREMOS (10 CASOS DOCUMENTADOS)

| ID | Cenário / Entrada | Regra de ETL Avaliada | Resultado Esperado | Resultado Efetivamente Obtido | Status |
|---|---|---|---|---|---|
| **TC-01** | `"03/10/2026"` | Data Barra BR (E1) | `Timestamp('2026-10-03')` | `2026-10-03 00:00:00` | **PASSOU** |
| **TC-02** | `"2026-10-04"` | Data ISO 8601 (E1) | `Timestamp('2026-10-04')` | `2026-10-04 00:00:00` | **PASSOU** |
| **TC-03** | `"5 de out. 2026"` | Data Textual PT-BR (E1) | `Timestamp('2026-10-05')` | `2026-10-05 00:00:00` | **PASSOU** |
| **TC-04** | `"05/10/26"` | Ano com 2 dígitos (E1) | `Timestamp('2026-10-05')` | `2026-10-05 00:00:00` | **PASSOU** |
| **TC-05** | `"01/02/2026"` | Ambiguidade Calendário BR (E1) | Dia 01 de Fevereiro de 2026 | `2026-02-01 00:00:00` | **PASSOU** |
| **TC-06** | `"R$ 1.250,50"` | Moeda BR com milhar (E2) | `float(1250.50)` | `1250.50` | **PASSOU** |
| **TC-07** | `"12,5%"` | Notação percentual (E2) | `float(0.125)` | `0.125` | **PASSOU** |
| **TC-08** | `"SÃ£o Paulo"` | Correção de Mojibake (E8) | `"São Paulo"` | `"São Paulo"` | **PASSOU** |
| **TC-09** | `"N/A"` na coluna de valor | Nulo customizado + Imputação Média (E5, R1) | Substituído pela média da coluna ($1.025,10) | `1025.10` calculado com sucesso | **PASSOU** |
| **TC-10** | Join `vendas` $\times$ `cidades` | Integridade relacional (C5) | 1 órfão identificado: Campinas (16,7%) | 1 órfão (`Campinas`), 16.7% parcial | **PASSOU** |

*Nota: A suíte automatizada `testes/test_etl_completo.py` conta com **25 testes unitários** executados via framework padrão `unittest` com 100% de sucesso (< 1s).*

---

## 6. LIMITAÇÕES CONHECIDAS & DOCUMENTAÇÃO DO USO DE IA

### 6.1. Limitações Conhecidas
* **Volume extremo de dados (B3):** O upload está limitado a 50 MB e processado em memória com `pandas`, sem paginação em disco ou barra de progresso para arquivos acima de 100 mil linhas.
* **Modo Offline vs. IA Generativa:** Sem chave de API do Gemini, o chat opera pelo motor semântico local, que cobre comandos estruturados e consultas de completude, mas não substitui a compreensão irrestrita de um LLM.
* **Histórico de versões e inconsistências avançadas (B4/B5):** Embora a camada Bronze permaneça intacta e as regras possam ser pausadas/removidas com recomputação idempotente, ainda não há pilha explícita de Desfazer/Refazer nem alerta dedicado de datas futuras/valores negativos na interface.

### 6.2. Ferramentas Empregadas & Principais Prompts
* **Modelos Utilizados:** Gemini 2.5 Flash / Pro (via Antigravity Engine) para arquitetura de código, regex de normalização e desenho da interface Streamlit.
* **Exemplo de Prompt Utilizado:**
  > *"Escreva uma função pura em Python que receba strings de datas em pt-BR contendo formatos mistos (ex: '5 de out. 2026', '03/10/2026', '2026-10-04', '05/10/26') e números seriais do Excel, retornando um pd.Timestamp padronizado e tratando ambiguidades pela convenção brasileira."*

### 6.2. Erros Cometidos pela IA e Como o Grupo os Detectou e Corrigiu
1. **Erro de Inversão de Datas ISO:** A IA sugeriu aplicar genericamente `pd.to_datetime(s, dayfirst=True)`. Quando testada contra `"2026-10-04"`, a função inverteu dia e mês, retornando dia 10 de abril (`2026-04-10`) em vez de 4 de outubro.  
   *Detecção:* Teste automatizado `test_02_data_iso` falhou imediatamente.  
   *Correção:* Inserimos uma verificação por expressão regular `^\d{4}-\d{2}-\d{2}` para datas ISO antes de processar com `dayfirst=True`.
2. **Falso Positivo de Mês em Nomes Próprios:** Na inferência automática de tipos, a IA buscou substrings de meses (`"mar"`, `"abr"`). Isso fez com que o nome de cliente `"Maria Souza"` contivesse a substring `"mar"` e fosse erroneamente classificado como coluna de data.  
   *Detecção:* Auditoria visual no staging log.  
   *Correção:* Refinamento do regex exigindo fronteiras de palavra e padrões de ano numérico acoplados.
3. **Falsos Órfãos no Join por Acentuação:** Na junção entre `vendas_outubro.csv` e `cidades.xlsx`, a IA fez um `pd.merge` simples sobre `"cidade"`. Como o arquivo continha `"sao paulo"` e a planilha continha `"São Paulo"`, gerou 3 órfãos em vez de 1.  
   *Detecção:* O enunciado especificava que apenas **Campinas** deveria ser órfã (16,7%).  
   *Correção:* Criação de chave canônica normalizada com `unicodedata.normalize('NFKD')` aplicada a ambas as tabelas antes da avaliação de completude.

---

## 7. RESPOSTAS OFICIAIS PARA AS 5 PERGUNTAS DA BANCA (SEÇÃO 7 DO PDF)

### Pergunta 1: Como o módulo decide o formato de uma data ambígua, como `01/02/2026`? Por que essa escolha?
> **Resposta:**  
> O módulo adota a convenção de calendário oficial do Brasil (`DD/MM/AAAA`), interpretando `01/02/2026` como **01 de Fevereiro de 2026**. Essa decisão apoia-se no princípio de domínio de negócio: a Grão Nobre opera no mercado consumidor brasileiro, com notas fiscais e relatórios gerenciais emitidos no padrão nacional. Todavia, formatos com 4 dígitos no início (padrão ISO `AAAA-MM-DD`) são interceptados previamente para que não haja contaminação pela regra de dia inicial.

### Pergunta 2: O que acontece com uma linha em que o valor não pode ser convertido? Ela é descartada, corrigida ou sinalizada?
> **Resposta:**  
> A linha **nunca é descartada silenciosamente** (princípio da preservação de dados). O motor aplica o seguinte ciclo em 3 etapas:
> 1. O dado original permanece intacto na camada bruta (*raw layer*);
> 2. O valor inconversível (ex.: `"N/A"`) é transformado em nulo (`NaN`) e registrado no **Log de Transformações Automáticas**, indicando a célula afetada;
> 3. Na etapa de regras do usuário ou sugestões proativas de IA, o sistema oferece opções determinísticas: imputar pela média/mediana/moda, preencher com valor fixo (`0.0`), preencher com rótulo descritivo (`"Não informado"`) ou filtrar explicitamente a linha caso o analista opte por isso.

### Pergunta 3: Como o usuário sabe exatamente o que foi alterado nos seus dados?
> **Resposta:**  
> Por meio de duas camadas de transparência visual:
> 1. **Card de Log de Transformações (Camada Bruta vs Camada Tratada):** exibe quantas células foram modificadas por cada regra com exemplos explícitos de `Antes` e `Depois` (ex.: `"R$ 1.250,50"` $\rightarrow$ `1250.50`);
> 2. **Prévia Comparativa Reativa (Requisito R2):** ao propor uma regra manual ou via Chatbot, o sistema renderiza uma tabela lado a lado com os 3 primeiros registros de antes e depois e o número exato de linhas afetadas, exigindo o botão "Confirmar e Aplicar" antes de persistir a alteração.

### Pergunta 4: Como o sistema descobre que falta uma informação para um indicador e o que ele sugere ao usuário?
> **Resposta:**  
> O sistema possui uma matriz de dependências de metadados (`AnalisadorCompletudeBI`) na qual cada indicador declara seus campos mandatórios e opcionais. Em tempo de execução, a aplicação compara os campos da tabela tratada com os requisitos do catálogo e avalia:
> - **Pronto:** todos os campos estão presentes e preenchidos;
> - **Parcial:** há presença de nulos ou registros órfãos em relacionamentos (informando o `%` exato de perda, como os 16,7% de Campinas);
> - **Impossível:** o campo não existe na base (ex.: CMV para cálculo de Lucro).  
> Para cada inconsistência, o card de diagnóstico sugere ações práticas: criar uma regra de preenchimento, cruzar com uma tabela dimensional ou desativar o indicador no painel.

### Pergunta 5: Em que a IA acertou, em que errou e como o grupo percebeu o erro?
> **Resposta:**  
> - **Acertos da IA:** Aceleração na criação das rotinas de regex para moedas e datas, arquitetura declarativa do motor de regras e geração da interface reativa no Streamlit.
> - **Erros da IA:**
>   1. Gerou inversão de mês/dia em datas ISO (`2026-10-04` virando `2026-04-10`);
>   2. Classificou a coluna `Cliente` (`"Maria Souza"`) como data devido ao mês `"mar"`;
>   3. Desconsiderou acentuação em joins (`"São Paulo"` vs `"sao paulo"` gerando órfãos indevidos).
> - **Como o grupo percebeu:** Através da criação precoce de uma **suíte automatizada de testes unitários** (`test_etl_completo.py`) e da conferência manual minuciosa contra os gabaritos do enunciado do professor.

---

## 8. GUIA RÁPIDO PARA DEMONSTRAÇÃO AO VIVO (BANCA)

1. **Passo 1 (Subir Arquivo Sujo):** Na aba `🤖 ETL Inteligente`, clicar no botão rápido `🧪 Carregar 'vendas_outubro.csv' (Sujo)`.
2. **Passo 2 (Exibir Log):** Abrir o expander *"📋 Log de Transformações Automáticas"* e destacar as 5 datas padronizadas, a moeda limpa e o pedido 1003 deduplicado.
3. **Passo 3 (Ver Alerta de Completude):** Rolar até a seção de Completude e demonstrar o status **PARCIAL** do indicador de Região (apontando Campinas com 16,7% órfão).
4. **Passo 4 (Interagir com Chatbot de IA):** No chat, digitar:  
   `"Mapeie Campinas para Sudeste na coluna cidade"`  
   ou clicar na sugestão proativa: *"✨ Tratar nulos na coluna valor_r"*.
5. **Passo 5 (Confirmar Regra):** Visualizar a tabela de Antes/Depois e clicar em `✅ Confirmar e Aplicar Regra`.
6. **Passo 6 (Atualizar Dashboard):** Clicar em `🚀 Enviar Dados Tratados para o Dashboard` e alternar para a aba `📊 Visão Executiva & Temporal` para ver o dashboard renderizado com os dados tratados.
