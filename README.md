# PBI-Auditor

Agente de auditoria automatizada de projetos Power BI (`.pbip`). Combina validação determinística em Python com análise qualitativa via LLM local (Ollama).

## O que faz

O PBI-Auditor aceita um **caminho local** ou uma **URL GitLab** e produz um parecer técnico estruturado — sem executar o Power BI e sem acessar nenhum banco de dados.

- **37 regras** verificadas automaticamente: parâmetros, RLS, SQL, medidas, configurações, visuais e uso de dados
- **Clone automático via URL GitLab** — clona, audita e limpa sem intervenção manual
- **Score de maturidade** calculado deterministicamente — o mesmo projeto sempre produz o mesmo resultado
- **Diagnósticos com IA** em linguagem natural com causa raiz e caminho de correção (opcional, local via Ollama)
- **PARECER_DEPLOY.md** — parecer estruturado com score, BLOCKERs, detalhamento completo e checklist manual

## Cobertura

O PBI-Auditor automatiza **77,3% do checklist de desenvolvimento** (34 de 44 itens). Os itens restantes requerem ferramentas externas (Measure Killer, DAX Studio) ou verificação manual no Power BI Desktop.

## Instalação

```powershell
git clone https://gitlab.example.com/your-org/pbi-auditor.git
cd pbi-auditor
python -m venv .venv
.venv\Scripts\activate
pip install -e .
```

## Uso

```powershell
# Caminho local — seleção automática de modelo por score e BLOCKERs
pbi-auditor "C:\Projetos\MeuCliente - Meu Relatorio" --output-dir output

# URL GitLab — clone automático, auditoria e limpeza
pbi-auditor "https://gitlab.example.com/grupo/projeto.git" --output-dir output --skip-ai

# URL GitLab — mantém o clone para debug
pbi-auditor "https://gitlab.example.com/grupo/projeto.git" --output-dir output --skip-ai --keep-clone

# Modo rápido — sempre llama3.2:1b (~30-60s por diagnóstico)
pbi-auditor "C:\Projetos\MeuCliente - Meu Relatorio" --output-dir output --fast

# Sem LLM — score e resumo determinísticos (~1-2s)
pbi-auditor "C:\Projetos\MeuCliente - Meu Relatorio" --output-dir output --skip-ai

# Modelo explícito — sobrescreve a seleção automática
pbi-auditor "C:\Projetos\MeuCliente - Meu Relatorio" --output-dir output --model qwen2.5-coder:7b
```

## Clone via URL GitLab

Quando o argumento é uma URL (`http://` ou `https://`), o auditor detecta automaticamente e:

1. Clona em `C:\Users\<usuario>\_Projetos\AuditorClones\<nome-repo>`
2. Remove clone anterior do mesmo repositório se existir
3. Executa a auditoria normalmente
4. Remove o clone ao final — use `--keep-clone` para manter

## Seleção automática de modelo LLM

| Condição | Modelo | Justificativa |
|---|---|---|
| 0 BLOCKERs | Nenhum | Sem BLOCKER não há diagnóstico a gerar |
| 1-3 BLOCKERs + score ≥ 66 | qwen2.5-coder:7b | Poucos diagnósticos, qualidade máxima |
| 4+ BLOCKERs ou score < 66 | llama3.2:1b | Volume alto — modelo grande seria inviável em tempo |

O modelo usado e a justificativa são registrados no parecer e no JSON.

## Output

| Arquivo | Descrição |
|---|---|
| `output/PARECER_DEPLOY — {projeto}.md` | Parecer completo: score, resumo, BLOCKERs, detalhamento, checklist manual |
| `output/sentinel_report — {projeto}.json` | JSON estruturado para consumo programático |
| `{repo_path}/PARECER_DEPLOY — {projeto}.md` | Cópia automática no projeto (apenas caminho local) |

## Arquitetura

```
pbi-auditor/
├── pbi_auditor/
│   ├── main.py                      # CLI: pbi-auditor <caminho ou URL> [--skip-ai] [--fast] [--model] [--keep-clone]
│   ├── aggregator.py                # Orquestra os 37 validadores
│   ├── models.py                    # ValidationResult dataclass com _extra
│   ├── parser/
│   │   ├── metadata_parser.py       # BIM + TMDL, pages, visuals, report.json
│   │   └── tmdl_reader.py           # TMDL: expressions, tables, roles, relationships, refreshPolicy
│   ├── validators/
│   │   ├── params_validator.py      # P01-P04
│   │   ├── rls_validator.py         # R01-R03
│   │   ├── dataflow_validator.py    # D01-D04
│   │   ├── sql_validator.py         # S01-S06 + refreshPolicy.sourceExpression
│   │   ├── incremental_validator.py # I01
│   │   ├── measures_validator.py    # M01-M04
│   │   ├── config_validator.py      # C01-C04
│   │   ├── visual_validator.py      # V01-V06, G01-G02
│   │   └── usage_validator.py       # M06 (medidas órfãs), C05 (colunas não utilizadas)
│   ├── llm/
│   │   ├── ollama_client.py         # OllamaClient com budget de tempo por sessão
│   │   ├── prompts.py               # Prompts para M05 e diagnósticos de causa raiz
│   │   ├── context.py               # RAG determinístico: contexto de domínio por regra
│   │   ├── llm_validator.py         # validate_m05 (LLM para validação DAX)
│   │   └── executive_analyst.py     # Score + resumo + diagnósticos LLM
│   └── reporter/
│       ├── md_reporter.py           # PARECER_DEPLOY — {projeto}.md
│       └── json_reporter.py         # sentinel_report — {projeto}.json
├── rules/
│   └── checklist.yaml               # Fonte de verdade das 37 regras
├── docs/
│   ├── architecture.md              # Arquitetura técnica e matriz de rastreabilidade
│   ├── user_guide.md                # Guia de uso para desenvolvedores de BI
│   ├── presentation.md              # Material de apresentação executiva
│   └── rules_changelog.md           # Histórico de versões das regras
├── tests/
│   ├── fixtures/                    # Projeto .pbip sintético para testes
│   └── test_*.py                    # 134 testes unitários e de integração
└── output/                          # Relatórios gerados (gitignored)
```

## Regras implementadas

| Grupo | IDs | Método | Severidade |
|---|---|---|---|
| Parâmetros | P01-P04 | Python | BLOCKER |
| RLS | R01-R03 | Python | BLOCKER |
| Dimensões | D01-D03 | Python | BLOCKER |
| Dimensões | D04 | Python | WARNING |
| SQL | S01-S06 | Python + refreshPolicy | BLOCKER |
| Atualização incremental | I01 | Python + refreshPolicy | BLOCKER |
| Medidas DAX | M01-M04 | Python | BLOCKER |
| DISTINCTCOUNT | M05 | Ollama LLM | WARNING |
| Medidas órfãs | M06 | Python (análise estática) | WARNING |
| Configurações | C01, C03, C04 | Python | BLOCKER |
| Configurações | C02 | Python | WARNING |
| Colunas não utilizadas | C05 | Python (análise estática) | WARNING |
| Visuais | V01 | Python | BLOCKER |
| Visuais | V02-V06 | Python | WARNING |
| Git | G01 | Python | BLOCKER |
| Git | G02 | Python | WARNING |

## Score de maturidade

```
base       = (regras_atendidas_ou_aviso / total_aplicável) × 100
penalidade = BLOCKERs_falhos × 5 pontos
score      = max(0, base − penalidade)
```

Status AVISO conta como atendido — representa confiança reduzida na verificação automática, não falha de conformidade.

| Score | Classificação |
|---|---|
| 86-100 | Excelente |
| 66-85 | Maduro |
| 41-65 | Em desenvolvimento |
| 0-40 | Inicial |

## Formatos .pbip suportados

| Formato | Suporte |
|---|---|
| BIM (`model.bim`) | ✅ Completo |
| TMDL (`definition/`) | ✅ Completo — incluindo `refreshPolicy.sourceExpression` e `relationships.tmdl` |
| Páginas (`page.json`) | ✅ `displayName`, `displayOption`, `filterConfig` |
| Visuais (`visual.json`) | ✅ `visualType`, `isHidden`, `query`, `filterConfig` (schema 2.5.0) |
| Configurações (`report.json`) | ✅ `outspacePane`, `exportDataMode` |

## Performance

| Métrica | Valor |
|---|---|
| Testes unitários + integração | 134 |
| Tempo da suite de testes | ~1s |
| Tempo de auditoria com `--skip-ai` | ~1-2s |
| Tempo de auditoria com clone via URL | ~10s (inclui clone) |
| Tempo de auditoria com diagnósticos LLM | ~60-300s (depende do modelo e BLOCKERs) |
| CI GitLab CI | ✅ Configurado |

## Requisitos

- Python 3.11+
- Git instalado e disponível no PATH
- Ollama com `llama3.2:1b` (modo rápido) ou `qwen2.5-coder:7b` (modo completo)
- Power BI Desktop v2.5.0+ (suporte ao formato TMDL)

## Licença

Ver [LICENSE](LICENSE).