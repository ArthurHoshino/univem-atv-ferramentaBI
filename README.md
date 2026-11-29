# ☕ Grão Nobre BI — Plataforma Analítica & ETL Inteligente com IA

Plataforma completa de **Business Intelligence (BI)** desenvolvida para o estudo de caso **Grão Nobre Cafés Especiais D2C**, integrando um **Data Warehouse em Esquema Estrela (SQLite)**, um **Estúdio de ETL Inteligente com Copilot IA (Google Gemini + fallback offline)** e um **Dashboard Executivo Multidimensional** em Streamlit.

### Integrantes
- Arthur Osaka Hoshino
- Fernando Manso Isaac
- Guilherme Silva Piantamar
- João Henrique Guimarães da Silva
- Nikolas Dalton Perassoli Varella

---

## 🎯 Principais Funcionalidades

- **🏠 Hub de Navegação Modular (`st.navigation`):** Separação limpa entre *Início & Dashboards*, *Estúdio de ETL & Copilot IA* e *Dashboard Executivo*.
- **🧪 Estúdio de ETL Inteligente (`etl_core/`):**
  - Upload multi-fontes (`.csv` e `.xlsx` com seleção de abas), detecção automática de delimitador e codificação.
  - Padronização automática de 5+ formatos de data, moedas (`R$ 1.250,50`), percentuais, correção de *mojibake* (`SÃ£o Paulo` → `São Paulo`), normalização de colunas e deduplicação com log de transformações (preservando a camada bruta).
  - Motor declarativo de regras do usuário (sem código) com prévia de *Antes vs. Depois* e exportação/importação em JSON.
  - **Análise de Completude de Indicadores (C1–C6):** classifica cada indicador do dashboard em **PRONTO**, **PARCIAL** ou **IMPOSSÍVEL** e detecta registros órfãos em *joins* relacionais.
- **💬 Copilot IA Dual-Engine:**
  - Integração real com **Google Gemini** (via `google-genai`) quando uma chave de API é informada.
  - **Motor semântico local offline** como fallback automático, garantindo execução segura mesmo sem internet ou chave de API.
- **📊 Dashboard Executivo & Data Warehouse Star Schema:**
  - Modelagem dimensional de Kimball em SQLite (`fato_vendas` + 5 dimensões: Tempo, Produto, Cliente, Canal e Status/Pagamento).
  - 5 KPIs estratégicos, crescimento mês a mês (MoM), análise de corrosão por subsídio de frete, recorrência/LTV e módulo de insights acionáveis.

---

## 📁 Estrutura do Repositório

```text
.
├── app_final.py                    # Entrypoint da plataforma consolidada (st.navigation)
├── app_mvp.py                      # Versão MVP inicial (tabela plana)
├── gerar_dados.py                  # Gerador da base sintética bruta (1.256 registros)
├── tratar_dados.py                 # Pipeline de limpeza e engenharia de variáveis
├── modelagem_dimensional.py        # Construção do Data Warehouse Star Schema (SQLite)
├── pages_bi/                       # Páginas da interface Streamlit
│   ├── home.py                     # Hub inicial e catálogo de dashboards
│   ├── etl_studio.py               # Estúdio de ETL, Completude e Copilot IA
│   └── dashboard.py                # Painel Executivo Multidimensional
├── etl_core/                       # Motor modular de ETL e IA
│   ├── normalizadores.py           # Regras automáticas (datas, moedas, mojibake, nulos)
│   ├── motor_regras.py             # Regras de usuário e serialização JSON
│   ├── analise_completude.py       # Auditoria de completude e registros órfãos
│   ├── assistente_ia.py            # Copilot IA (Google Gemini + PLN local offline)
│   ├── publicacao.py               # Publicação de datasets tratados para o dashboard
│   └── ui_componente.py            # Componentes visuais reutilizáveis
├── dados_teste/                    # Planilhas de teste (limpa, suja, campos faltantes e cidades)
├── testes/
│   └── test_etl_completo.py        # Suíte automatizada de testes unitários (unittest)
├── requirements.txt                # Dependências Python
├── RELATORIO_FINAL_CONSOLIDADO.md  # Relatório técnico completo de BI e Data Warehouse
└── RELATORIO_DESAFIO_EXTRA_ETL.md  # Relatório técnico do módulo de ETL Inteligente & IA
```

---

## 🚀 Como Executar do Zero

### 1. Clonar e preparar o ambiente virtual

```bash
python3 -m venv .venv
source .venv/bin/activate        # Linux / macOS
# .venv\Scripts\Activate.ps1     # Windows PowerShell

pip install --upgrade pip
pip install -r requirements.txt
```

### 2. Gerar os dados e construir o Data Warehouse

```bash
python gerar_dados.py
python tratar_dados.py
python modelagem_dimensional.py
```

Isso criará os arquivos locais `dados_vendas_cafes_bruto.csv`, `dados_vendas_cafes_tratado.csv` e o banco `dw_grao_nobre.db`.

### 3. Iniciar a aplicação

```bash
streamlit run app_final.py --server.port 8502
```

Acesse no navegador: **[http://localhost:8502](http://localhost:8502)**

*(Para executar a versão MVP de referência: `streamlit run app_mvp.py --server.port 8501`)*

---

## 🔑 Configuração Opcional da IA Generativa (Google Gemini)

O Copilot de ETL funciona normalmente em modo local offline. Para habilitar o modo generativo com o **Google Gemini**:

- Insira sua chave gratuita do [Google AI Studio](https://aistudio.google.com) diretamente na interface do Estúdio de ETL, **ou**
- Defina a variável de ambiente antes de subir o app:
  ```bash
  export GEMINI_API_KEY="sua_chave_aqui"
  ```

---

## 🧪 Executar os Testes Automatizados

```bash
python -m unittest testes/test_etl_completo.py -v
```

---

## 📚 Documentação Técnica

- [Relatório Final Consolidado (BI & Star Schema)](RELATORIO_FINAL_CONSOLIDADO.md)
- [Relatório Técnico — Desafio Extra: ETL Inteligente & IA](RELATORIO_DESAFIO_EXTRA_ETL.md)
