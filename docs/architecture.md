# PBI-Auditor — Arquitetura Técnica

**Versão:** v0.8.5
**Autor:** Eduardo Candido
**Última atualização:** 2026-05-22

---

## 1. Visão geral

O PBI-Auditor é um agente de auditoria automatizada de projetos Power BI no formato `.pbip`. Aceita caminho local ou URL GitLab, lê metadados estáticos do repositório e produz um parecer estruturado de deploy, combinando validação determinística em Python com análise qualitativa via LLM local (Ollama).

### Filosofia de design

- **Determinístico primeiro:** toda validação que pode ser resolvida por leitura de metadados é implementada em Python puro, sem LLM.
- **LLM apenas onde agrega valor semântico:** análise de expressões DAX complexas (M05) e diagnósticos de causa raiz em linguagem natural.
- **RAG sem vetor:** injeção de contexto de domínio estruturado por regra, sem embedding ou banco vetorial.
- **Transparência auditável:** o modelo LLM usado, o score e a justificativa são registrados no parecer.
- **Zero dependência de runtime Power BI:** toda análise é feita sobre arquivos estáticos do repositório.

---

## 2. Fluxo de execução

```
CLI (main.py)
    │
    ├── _is_gitlab_url()               → detecta URL vs caminho local
    ├── _clone_repo()                  → git clone em AuditorClones (se URL)
    │
    ├── MetadataParser.extract()
    │       ├── _load_model_bim()          → model.bim ou TMDL
    │       ├── _load_definition_pbir()    → definition.pbir
    │       ├── _load_report_settings()    → .Report/definition/report.json
    │       ├── _load_pages()              → pages/*/page.json
    │       ├── rglob("visual.json")       → pages/*/visuals/*/visual.json
    │       └── injeta _repo_path          → model_bim["_repo_path"]
    │
    ├── Aggregator.run_all()
    │       ├── params_validator     P01-P04
    │       ├── rls_validator        R01-R03
    │       ├── dataflow_validator   D01-D04
    │       ├── sql_validator        S01-S06
    │       ├── incremental_validator I01
    │       ├── measures_validator   M01-M04
    │       ├── config_validator     C01-C04
    │       ├── visual_validator     V01-V03, G01-G02
    │       ├── llm_validator        M05 (Ollama)
    │       ├── visual_validator     V04, V05, V06 (determinístico)
    │       ├── usage_validator      M06 (medidas órfãs)
    │       ├── usage_validator      C05 (colunas não utilizadas)
    │       └── injeta _usage_detail → metadata["_usage_detail"] (M06, C05, V03)
    │
    ├── _compute_maturity()          → score determinístico Python
    ├── _build_executive_summary()   → resumo determinístico Python
    ├── _select_model_auto()         → seleção de modelo por score/BLOCKERs
    │
    ├── generate_executive_analysis() → diagnósticos LLM por BLOCKER
    │
    ├── analysis["usage_detail"]     → dados M06/C05/V03 para o reporter
    ├── MdReporter.write(output_dir) → PARECER_DEPLOY — {project_name}.md
    ├── JsonReporter.write()         → sentinel_report — {project_name}.json
    ├── shutil.copy2()               → cópia no projeto (apenas caminho local)
    └── _force_remove / shutil.rmtree → limpeza do clone (se URL)
```

---

## 3. Estrutura de arquivos

```
pbi-auditor/
├── pbi_auditor/
│   ├── main.py
│   ├── aggregator.py
│   ├── models.py
│   ├── parser/
│   │   ├── metadata_parser.py
│   │   └── tmdl_reader.py
│   ├── validators/
│   │   ├── params_validator.py
│   │   ├── rls_validator.py
│   │   ├── dataflow_validator.py
│   │   ├── sql_validator.py
│   │   ├── incremental_validator.py
│   │   ├── measures_validator.py
│   │   ├── config_validator.py
│   │   ├── visual_validator.py
│   │   └── usage_validator.py
│   ├── llm/
│   │   ├── ollama_client.py
│   │   ├── prompts.py
│   │   ├── context.py
│   │   ├── llm_validator.py
│   │   └── executive_analyst.py
│   └── reporter/
│       ├── md_reporter.py
│       └── json_reporter.py
├── rules/
│   └── checklist.yaml
├── scripts/
│   └── check_visuals.py
├── docs/
│   ├── architecture.md
│   ├── user_guide.md
│   ├── presentation.md
│   └── rules_changelog.md
├── tests/
│   ├── fixtures/valid_report/
│   └── test_*.py
└── output/
```

---

## 4. Módulos detalhados

### 4.1 `pbi_auditor/main.py` — Entrypoint CLI

**Responsabilidade:** ponto de entrada da aplicação. Detecta se o argumento é URL ou caminho local, orquestra clone quando necessário, gerencia flags de modo e produz o output final.

| Função | Descrição |
|---|---|
| `audit()` | Comando principal do CLI via Typer |
| `_is_gitlab_url()` | Detecta URL (`http://` ou `https://`) vs caminho local |
| `_clone_repo()` | Clona repositório GitLab em AuditorClones |
| `_get_project_name()` | Extrai nome do projeto do arquivo `.pbip` ou da pasta |
| `_select_model_auto()` | Seleciona modelo LLM com base no score e BLOCKERs |

| Flag | Padrão | Descrição |
|---|---|---|
| `--output-dir` | `output/` | Diretório de saída |
| `--ollama-url` | `http://localhost:11434` | URL do servidor Ollama |
| `--model` | `""` | Modelo explícito — sobrescreve seleção automática |
| `--fast` | `False` | Força `llama3.2:1b` |
| `--skip-ai` | `False` | Pula diagnósticos LLM |
| `--keep-clone` | `False` | Mantém clone local após auditoria (debug) |

**Comportamento por tipo de entrada:**

| Entrada | Clone | Limpeza | Cópia do parecer |
|---|---|---|---|
| Caminho local | Não | Não aplicável | Sim — na raiz do projeto |
| URL GitLab | Sim — em AuditorClones | Sim (automática) | Não — apenas em output/ |

**Seleção automática de modelo:**

```
0 BLOCKERs                    → sem LLM
1-3 BLOCKERs + score ≥ 66    → qwen2.5-coder:7b
4+ BLOCKERs ou score < 66    → llama3.2:1b
```

---

### 4.2 `pbi_auditor/models.py` — Modelo de dados

```python
@dataclass
class ValidationResult:
    rule_id: str        # ex: "P01", "M06"
    status: str         # "ATENDE" | "NAO_ATENDE" | "AVISO" | "NA" | "ERRO"
    evidence: str       # texto explicativo — compacto, sem lista de itens
    confidence: float   # 1.0 determinístico, 0.8 análise estática, <1.0 LLM
    source_file: str    # arquivo de origem
    _extra: dict        # dados estruturados: M06 → orphan_measures, C05 → unused_by_table, V03 → pages_over_limit
```

O campo `_extra` permite que M06, C05 e V03 passem dados estruturados ao reporter sem poluir a evidência textual da tabela de detalhamento.

---

### 4.3 `pbi_auditor/aggregator.py` — Orquestrador

Instancia e executa todos os validadores em ordem. Ao final extrai `_extra` de M06, C05 e V03 e injeta em `metadata["_usage_detail"]` para acesso pelo `main.py` e reporter.

**Ordem:** P01-P04 → R01-R03 → D01-D04 → S01-S06 → I01 → M01-M04 → C01-C04 → V01-V03 → G01-G02 → M05 → V04-V06 → M06 → C05.

---

### 4.4 `pbi_auditor/parser/metadata_parser.py` — Parser de metadados

Extrai todos os metadados do `.pbip` e normaliza em dicionário `metadata`.

**Estrutura do `visual.json` (schema 2.5.0):**
```json
{
  "visual": {
    "visualType": "slicer",
    "query": { "queryState": { ... } }
  },
  "filterConfig": {
    "filters": [ ... ]
  }
}
```

O parser carrega o arquivo inteiro em `v["content"]`. Os validadores acessam:
- Campos e medidas em uso: `v["content"]["visual"]["query"]`
- Filtros de nível de visual: `v["content"]["filterConfig"]["filters"]`

---

### 4.5 `pbi_auditor/validators/visual_validator.py` — V01-V06, G01-G02

**V03 — filtro por tipo:**

```python
_LAYOUT_VISUAL_TYPES = {"shape", "textbox", "image", "actionButton", "slicer"}
```

Abordagem por exclusão — tipos desconhecidos contados como dados. Quando há páginas acima do limite, acumula breakdown por tipo em `_extra["pages_over_limit"]` para renderização no checklist.

**V05 — detecção de label de atualização:**
Busca em: medidas DAX (nome e expressão), tabelas PowerQuery (nome da tabela e colunas), conteúdo de visuais. Regex cobre: `atualiz*`, `Refresh_Evolut`, `lastrefreshdate`, `dados até`, entre outros.

---

### 4.6 `pbi_auditor/validators/usage_validator.py` — M06, C05

**Fontes de referência:**

| Fonte | Método |
|---|---|
| DAX de medidas, colunas e partitions | `_extract_dax_references` — regex com exclusão de keywords SQL |
| visual.json — query (campos/medidas em uso) | `_scan_json_node` em `content.visual.query` |
| visual.json — filterConfig (filtros de nível de visual) | `_scan_json_node` em `content.filterConfig.filters` |
| visual.json — varredura completa (fallback) | `_scan_json_node` recursivo em `content` |
| page.json → filterConfig | `_extract_page_filter_references` |
| report.json → filterConfig | `_extract_page_filter_references` |
| relationships | `_extract_relationship_columns` |
| sortByColumn | `_extract_sort_columns` |

---

### 4.7 `pbi_auditor/llm/executive_analyst.py`

**`_compute_maturity` — fórmula corrigida (v0.8.5):**

```python
aplicaveis  = [r for r in results if r.status != "N/A"]
atendidas   = [r for r in aplicaveis if r.status in ("ATENDE", "AVISO")]
blockers_falhos = [r for r in aplicaveis if r.status == "NAO_ATENDE" and severity == "BLOCKER"]

base        = (len(atendidas) / len(aplicaveis)) × 100
penalidade  = len(blockers_falhos) × 5
score       = max(0, round(base - penalidade))
```

AVISO conta como atendido — representa confiança reduzida, não falha.

---

### 4.8 `pbi_auditor/reporter/md_reporter.py`

**`_build_manual_checklist(analysis)`** — renderiza seções dinamicamente:

- **V03** — tabela de composição por tipo, apenas quando há páginas acima do limite
- **M06/C05** — lista de órfãos/tabela de colunas, apenas quando há pendências

---

## 5. Score de maturidade

```
base       = (atende_ou_aviso / total_aplicável) × 100
penalidade = blocker_falhos × 5
score      = max(0, round(base - penalidade))
```

| Status | Contribuição |
|---|---|
| ATENDE | Numerador +1 |
| AVISO | Numerador +1 (confiança reduzida, não é falha) |
| NAO_ATENDE BLOCKER | Não conta + penalidade -5 |
| NAO_ATENDE WARNING | Não conta, sem penalidade |
| NA | Excluído do total |

| Score | Classificação |
|---|---|
| 86-100 | Excelente |
| 66-85 | Maduro |
| 41-65 | Em desenvolvimento |
| 0-40 | Inicial |

---

## 6. Decisões de design registradas

| Decisão | Alternativa | Justificativa |
|---|---|---|
| Clone em AuditorClones | Tempdir do SO | Path previsível, facilita debug com --keep-clone |
| Detecção por prefixo http/https | Flag explícita --url | Mais ergonômico — desenvolvedor não precisa lembrar flag |
| Force remove no Windows | shutil.rmtree simples | .git tem arquivos read-only que bloqueiam deleção no Windows |
| AVISO conta como atendido | AVISO não conta | AVISO = confiança reduzida, não falha. Score deve refletir conformidade |
| filterConfig.filters varrido separadamente | Apenas varredura recursiva | Garante que filtros de nível de visual sejam detectados explicitamente |
| V03 breakdown em _extra | Texto na evidência | Não polui evidência textual; renderizado apenas no checklist quando necessário |
| RAG determinístico por rule_id | RAG vetorial | Corpus pequeno e estável |
| Score Python puro | Score via LLM | Auditável e reproduzível |
| M06/C05 como NAO_ATENDE | AVISO | Deploy requer confirmação antes de aprovar |
| V03 por exclusão de tipos | Lista de inclusão | Novos tipos contados automaticamente |
| `_extra` em ValidationResult | Campo separado | Não polui evidência textual |
| `_repo_path` injetado em model_bim | Parâmetro extra | Evita mudança de assinatura |

---

## 7. Limitações conhecidas

| Limitação | Impacto | Mitigação |
|---|---|---|
| M06/C05: análise estática — falsos positivos possíveis | Item marcado como não usado mas está em uso | NAO_ATENDE orienta confirmação via Measure Killer |
| Relacionamentos com valores ausentes | Requer VertiPaq em execução | DAX Studio no checklist manual — Frente 2 planejada |
| Visuais com erro de renderização | Requer renderização | Verificação manual no checklist |
| qwen2.5-coder:7b em CPU: 3-8 min | Inviável com muitos BLOCKERs | Seleção automática usa llama3.2:1b |
| Clone requer git no PATH | Erro se git não instalado | Documentado nos pré-requisitos |

---

## 8. Suite de testes

134 testes, CI verde. Tempo: ~1s (sem Ollama — LLM mockado).

| Arquivo | Regras | Testes |
|---|---|---|
| test_params.py | P01-P04 | 19 |
| test_rls.py | R01-R03 | 13 |
| test_sql.py | S01-S06 | 22 |
| test_dataflow.py | D01-D04 | 16 |
| test_incremental.py | I01 | 6 |
| test_measures.py | M01-M04 | 9 |
| test_config.py | C01-C04, G01-G02 | 18 |
| test_visuals.py | V01-V02 | 6 |
| test_integration.py | Todos | 25 |

---

*PBI-Auditor — Arquitetura Técnica v0.8.5*
*Acme — Time de BI*