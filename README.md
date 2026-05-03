# SRAG AI Report Agent — Indicium HealthCare Inc.

Solução de Prova de Conceito (PoC) para geração automatizada de relatórios epidemiológicos sobre **Síndrome Respiratória Aguda Grave (SRAG)**, desenvolvida como projeto de certificação **Artificial Intelligence Engineer by Indicium**.

O diagrama conceitual da arquitetura está em `outputs/architecture_diagram.pdf`.

---

## Visão Geral

Um **agente de IA** baseado em LangGraph (arquitetura ReAct) que, a partir de uma única instrução, executa autonomamente:

1. Consulta ao banco de dados SRAG (Open DATASUS) via DuckDB para calcular as métricas
2. Busca de notícias em tempo real sobre SRAG via Tavily
3. Geração de gráficos de séries temporais
4. Síntese e escrita do relatório completo em HTML e Markdown
5. Persistência de um audit log JSON para governança e rastreabilidade

### Métricas do Relatório

| Métrica | Descrição |
|---|---|
| Taxa de Aumento de Casos | Variação percentual semanal de novas notificações |
| Taxa de Mortalidade | CFR — percentual de óbitos entre casos com desfecho registrado |
| Taxa de Ocupação de UTI | Percentual de hospitalizações com internação em UTI |
| Taxa de Vacinação | Percentual de pacientes hospitalizados com vacinação COVID-19 registrada |

### Gráficos

- Casos diários dos últimos 30 dias (barras)
- Casos mensais dos últimos 12 meses (linha + área)

> As janelas temporais são calculadas em relação ao **percentil 95 das datas do dataset**, não à data atual do sistema — isso garante resultados corretos independentemente da versão do arquivo baixado.

---

## Arquitetura

```
┌──────────────────────────────────────────────────────────────┐
│                        Guardrails                            │
│      input validation · PII redaction · rate limiting        │
└──────────────────────────┬───────────────────────────────────┘
                           │ validated input
┌──────────────────────────▼───────────────────────────────────┐
│             Agente Orquestrador (LangGraph · ReAct)          │
│                                                              │
│  ┌────────────────────────────────────────────────────────┐  │
│  │               LLM — Claude Sonnet 4.6                  │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                              │
│  Tools:                                                      │
│  ┌───────────────────────┐   ┌───────────────────────────┐  │
│  │ get_case_increase_rate│   │ get_daily_cases_last_30d  │  │
│  │ get_mortality_rate    │   │ get_monthly_cases_last_12m│  │
│  │ get_icu_occupancy_rate│   │ search_srag_news          │  │
│  │ get_vaccination_rate  │   │ generate_daily/monthly_   │  │
│  └──────────┬────────────┘   │   cases_chart             │  │
│             │                └──────────┬────────────────┘  │
│      ┌──────▼──────┐            ┌───────▼──────┐            │
│      │   DuckDB    │            │  Tavily API  │            │
│      │  (SRAG CSV) │            │  (notícias)  │            │
│      └─────────────┘            └──────────────┘            │
└──────────────────────────────────────────────────────────────┘
              │                           │
   ┌──────────▼──────────┐   ┌───────────▼──────────┐
   │  Relatório HTML/MD  │   │   Audit Log JSON      │
   │  outputs/reports/   │   │   logs/audit_*.json   │
   └─────────────────────┘   └──────────────────────┘
```

---

## Estrutura do Projeto

```
indicium-srag/
├── main.py                      # Ponto de entrada
├── generate_diagram.py          # Gera o diagrama de arquitetura PDF
├── requirements.txt
├── .env.example                 # Template de variáveis de ambiente
├── src/
│   ├── agent/
│   │   ├── orchestrator.py      # LangGraph agent + estado AgentState
│   │   ├── guardrails.py        # Validação de input, PII, rate limit
│   │   └── audit.py             # Logger estruturado JSON
│   ├── tools/
│   │   ├── database_tool.py     # 6 ferramentas de métricas via DuckDB
│   │   ├── news_tool.py         # Busca Tavily (+ fallback DuckDuckGo)
│   │   └── chart_tool.py        # Gráficos matplotlib
│   ├── data/
│   │   └── preprocessing.py     # Carga e limpeza do CSV DATASUS
│   ├── database/
│   │   └── setup.py             # Inicialização do DuckDB in-memory
│   └── report/
│       └── generator.py         # HTML + Markdown + audit JSON
├── data/
│   ├── raw/                     # CSV original (não versionado)
│   └── processed/               # Parquet processado (cache na segunda execução)
├── outputs/
│   ├── reports/                 # Relatórios gerados
│   ├── charts/                  # Gráficos PNG
│   └── architecture_diagram.pdf # Diagrama conceitual
└── logs/                        # Audit logs (audit_YYYY-MM-DD.json)
```

---

## Pré-requisitos

- Python **3.10 ou superior**
- Chave de API **Anthropic** (Claude) — obtenha em [console.anthropic.com](https://console.anthropic.com)
- Chave de API **Tavily** — obtenha em [tavily.com](https://tavily.com) *(gratuita até 1.000 buscas/mês)*
- Dataset SRAG do Open DATASUS (instruções abaixo)

---

## Instalação

### 1. Clonar o repositório

```bash
git clone <url-do-repositorio>
cd indicium-srag
```

### 2. Criar ambiente virtual

```bash
# Criar
python -m venv .venv

# Ativar — Windows (cmd/PowerShell)
.venv\Scripts\activate

# Ativar — Linux / Mac
source .venv/bin/activate
```

### 3. Instalar dependências

```bash
pip install -r requirements.txt
```

### 4. Configurar variáveis de ambiente

**Windows:**
```cmd
copy .env.example .env
```

**Linux / Mac:**
```bash
cp .env.example .env
```

Abra o `.env` e preencha:

```env
ANTHROPIC_API_KEY=sk-ant-...
TAVILY_API_KEY=tvly-...
SRAG_CSV_PATH=data/raw/INFLUD25-26-06-2025.csv
```

### 5. Baixar o dataset SRAG

Acesse o [Open DATASUS — SRAG 2021 a 2025](https://opendatasus.saude.gov.br/dataset/srag-2021-a-2025), baixe o arquivo CSV mais recente e salve em `data/raw/`.

Atualize `SRAG_CSV_PATH` no `.env` com o nome do arquivo baixado.

> Para testes com dados reais mais antigos, o dataset de 2019 também é compatível:
> `https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/SRAG/2019/INFLUD19-23-03-2026.csv`

---

## Execução

### Gerar o relatório completo

```bash
python main.py
```

O agente irá automaticamente:
1. Carregar e processar o CSV SRAG (salva cache parquet na segunda execução)
2. Calcular todas as 4 métricas consultando o DuckDB
3. Buscar notícias recentes sobre SRAG
4. Gerar os 2 gráficos em `outputs/charts/`
5. Redigir e salvar o relatório em `outputs/reports/srag_report_YYYY-MM-DD.html` e `.md`
6. Salvar o audit log em `logs/audit_YYYY-MM-DD.json`

Saída esperada no terminal:

```
Inicializando banco de dados SRAG …
Executando agente … (pode levar alguns minutos)

============================================================
Relatório gerado com sucesso!
  HTML  : outputs/reports/srag_report_2025-06-26.html
  MD    : outputs/reports/srag_report_2025-06-26.md
  Audit : logs/audit_2025-06-26.json
============================================================
```

### Gerar o diagrama de arquitetura (PDF)

```bash
python generate_diagram.py
```

Saída: `outputs/architecture_diagram.pdf`

---

## Governança e Transparência

- **Audit Log JSON** — cada chamada de ferramenta e cada resposta do LLM são registradas com timestamp UTC, nome do step e metadados de tokens em `logs/audit_<data>.json`.
- **Rotação de logs** — o logger usa `TimedRotatingFileHandler` com retenção de 30 dias.
- **Validação de saída** — após a geração, o sistema verifica automaticamente se todas as seções obrigatórias estão presentes no relatório e alerta caso alguma esteja ausente.

---

## Guardrails

| Guardrail | Implementação |
|---|---|
| Prompt injection | Regex sobre 8+ padrões conhecidos de jailbreak/DAN |
| Dados sensíveis / PII | Redação automática de CPF, RG e e-mail em saídas de ferramentas |
| Rate limiting | Contador deslizante: máx. 30 tool calls por 10 minutos |
| Validação de saída | Checagem das 4 seções obrigatórias no relatório final |
| Truncamento de input | Limite de 2.000 caracteres na entrada do usuário |

---

## Tratamento de Dados Sensíveis

- Os dados do DATASUS contêm registros individualizados de saúde. **Nenhum dado de paciente individual é exposto** — todas as consultas retornam exclusivamente agregados estatísticos.
- O módulo `guardrails.py` aplica redação de PII em toda saída de ferramenta antes de ela ser repassada ao LLM.
- O CSV bruto e o parquet de cache estão listados no `.gitignore` e nunca são versionados.

---

## Limitações e Notas Metodológicas

- A **taxa de vacinação** reflete os pacientes *hospitalizados* por SRAG com campo de vacinação COVID-19 preenchido — não a cobertura vacinal da população geral.
- A **taxa de ocupação de UTI** é o percentual de internações em UTI entre os hospitalizados por SRAG, não a taxa de ocupação do sistema de saúde.
- Registros com campos classificados como `9 - ignorado` no DATASUS são excluídos dos denominadores para evitar distorção das métricas.
- As janelas temporais (30 dias, 12 meses) usam o **percentil 95 das datas do dataset** como referência, evitando que registros tardios e esparsos gerem janelas vazias.
- Os dados do DATASUS têm latência de atualização — os valores refletem o estado da base na data de download do arquivo.

---

## Stack Tecnológica

| Componente | Tecnologia |
|---|---|
| Orquestração de Agente | LangGraph 1.x (grafo ReAct com estado tipado) |
| LLM | Claude Sonnet 4.6 (Anthropic) |
| Framework de Tools | LangChain + `@tool` decorator |
| Banco de Dados | DuckDB in-memory |
| Processamento de Dados | Pandas + PyArrow |
| Busca de Notícias | Tavily API (+ fallback DuckDuckGo sem chave) |
| Visualização | Matplotlib |
| Relatório | HTML embutido com gráficos base64 + Markdown |
| Diagrama | Matplotlib (exportado em PDF) |
