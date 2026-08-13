# Rules Changelog

Histórico de atualizações das regras de auditoria do PBI-Auditor.
A fonte primária das regras é o arquivo `user_guide.md`
no repositório corporativo (GitLab interno, não público): https://gitlab.example.com/your-org/pbi-auditor.git

---

## v0.8.5 — 2026-05-22

### Correções

**Score de maturidade — fórmula corrigida**
- Status AVISO passa a contar como atendido no numerador. Anteriormente, projetos com 0 BLOCKERs e avisos retornavam score incorreto (ex: 95/100 em vez de 100/100). Implementado em `executive_analyst.py`, função `_compute_maturity()`.

**V04 — slicers não detectados**
- Corrigido: validador não encontrava slicers em projetos com schema TMDL v2.5.0. Causa: `_extract_visual_references` varrendo chave `filters` no nível do dict do parser em vez de `content.filterConfig.filters`.

**V05 — label de atualização via tabela PowerQuery**
- Regex expandido para capturar `"Atualização"` isolado e padrão `Refresh_Evolut`.
- Adicionada busca em nomes de tabelas e colunas do modelo — cobre abordagem via tabela PowerQuery com string de atualização além de medidas DAX.

**M06/C05 — falsos negativos em filtros de nível de visual**
- Corrigido: `_extract_visual_references` agora varre `content.filterConfig.filters` (filtros de nível de visual, schema 2.5.0) além do `content.visual.query`. Colunas usadas apenas como filtro de visual não eram detectadas.

**V03 — breakdown por tipo no checklist**
- Páginas com excesso de visuais agora incluem tabela de composição por tipo no checklist do parecer (ex: `card: 7, lineChart: 7, tableEx: 3`). Desenvolvedor vê o que consolidar sem rodar script externo.
- `_extra` injetado no `ValidationResult` de V03; `aggregator.py` propaga para `usage_detail`; `md_reporter.py` renderiza na seção de checklist.

### Novo recurso

**Clone via URL GitLab — Frente 1**
- `main.py` detecta automaticamente se o argumento é URL (`http://` ou `https://`) ou caminho local.
- Clone realizado em `C:\Users\<usuario>\_Projetos\AuditorClones\<nome-repo>`.
- Clone anterior do mesmo repositório removido automaticamente antes do novo clone.
- Limpeza automática ao final com `onerror=_force_remove` — resolve arquivos read-only do `.git` no Windows.
- Nova flag `--keep-clone` mantém o clone para debug.
- Parecer não copiado para o clone (apenas para projetos locais).

```powershell
# Uso com caminho local — comportamento anterior intacto
pbi-auditor "C:\caminho\do\projeto" --output-dir output --skip-ai

# Uso com URL GitLab
pbi-auditor "https://gitlab.example.com/grupo/projeto.git" --output-dir output --skip-ai

# Manter clone para debug
pbi-auditor "https://gitlab.example.com/grupo/projeto.git" --output-dir output --skip-ai --keep-clone
```

---

## v0.8.4 — 2026-05-21

### Correções

**C01 — Falso positivo Q&A**
- `config_validator.py`: lógica reescrita para verificar exclusivamente `discourageImplicitMeasures`. `PBI_QueryOrder` (annotation gerada automaticamente pelo Power BI Desktop) não indica Q&A — ignorado.
- `tmdl_reader.py`: adicionado parser de `discourageImplicitMeasures`. Ausente retorna `None`, não `False`.

**C05 — Colunas de relacionamento marcadas como não utilizadas**
- `tmdl_reader.py`: implementada função `_parse_relationships` para parsear `relationships.tmdl`. Resultado injetado em `model_dict["model"]["relationships"]`. Colunas-chave de relacionamentos deixaram de aparecer como órfãs.

**Budget LLM — timeout sem limite**
- `ollama_client.py`: refatorado com classe `OllamaClient` com estado. Budget por sessão: qwen → 300s, llama → 130s. Quando esgotado, retorna diagnóstico fixo em vez de travar.

**P01/P02 — valores corporativos no repositório público**
- Substituídos por `CorporateSqlServer` e `CorporateDatabase` no repositório público (pbi-sentinel). Repositório corporativo (pbi-auditor) mantém os valores reais da empresa.

---

## v0.8.3 — 2026-05-18

### Implementado
- V03: filtro por tipo de visual — conta apenas cards, tabelas e gráficos; exclui shapes, textboxes, imagens, botões de ação e slicers via `_LAYOUT_VISUAL_TYPES`
- V04: título do slicer formatado como `Tabela[Coluna]` em vez de `Tabela.Coluna`
- Resumo executivo inclui WARNINGs em NAO_ATENDE com texto diferenciado por tipo (determinístico vs análise estática)
- Seção unificada "Itens que requerem ação antes do deploy" substitui "Itens BLOCKER não atendidos" — inclui todos os NAO_ATENDE independente de severidade

---

## v0.8.2 — 2026-05-18

### Implementado
- M06: medidas órfãs com status NAO_ATENDE quando há medidas sem referência, AVISO quando análise estática não encontrou problemas
- C05: colunas não utilizadas com status NAO_ATENDE quando proporção < 90%, AVISO quando acima do mínimo
- Evidência compacta em M06 (contagem) e C05 (contagem por tabela) — detalhes no checklist
- `_build_manual_checklist` dinâmico: lista de medidas órfãs (M06) + tabela por tabela de colunas (C05)
- DAX Studio retorna ao checklist manual — relacionamentos com valores ausentes
- Nome do arquivo de parecer: `PARECER_DEPLOY — {project_name}.md`
- Nome do arquivo JSON: `sentinel_report — {project_name}.json`
- Cobertura atualizada para 77,3% (34 de 44 itens)
- TMDL reader: colunas regulares (`sourceColumn`) capturadas corretamente
- `_repo_path` injetado no `model_bim` para acesso a arquivos do relatório nos validadores
- Filtros de página (`page.json → filterConfig`) incluídos na análise de uso de M06/C05
- `_extra` adicionado ao `ValidationResult` para dados estruturados de M06/C05
- `test_nenhum_blocker_inesperado` atualizado para excluir M06 e C05

---

## v0.8.1 — 2026-05-18

### Implementado
- `usage_validator.py` criado: M06 (medidas órfãs) e C05 (proporção de colunas utilizadas)
- Análise estática de uso via cruzamento de: expressões DAX, visual.json, relacionamentos, sortByColumn
- `_extract_dax_references` com separação de `measure_refs` e `column_refs` — elimina falsos positivos de keywords SQL
- `_extract_visual_references` com varredura recursiva JSON por padrão Entity/Property
- `_extract_relationship_columns` e `_extract_sort_columns` para colunas estruturais
- `_summarize_unused_by_table` para agrupamento de colunas por tabela
- Aggregator injeta `_usage_detail` no metadata para acesso pelo reporter

---

## v0.8.0 — 2026-05-17

### Implementado
- Seleção automática de modelo LLM por score e BLOCKERs:
  - 0 BLOCKERs → sem LLM
  - 1-3 BLOCKERs + score ≥ 66 → qwen2.5-coder:7b
  - 4+ BLOCKERs ou score < 66 → llama3.2:1b
- Modelo LLM registrado no PARECER_DEPLOY.md e sentinel_report.json
- Flags `--fast`, `--skip-ai`, `--model` com seleção automática como padrão
- Timeout adaptativo por modelo (60s para 1b, 300s para 7b+)
- Tratamento de erro na cópia do parecer para o projeto

---

## v0.7.3 — 2026-05-17

### Implementado
- Parâmetro `--model` no CLI para sobrescrever o modelo LLM
- Parâmetro `--fast` para forçar llama3.2:1b
- Timeout adaptativo: DEFAULT_TIMEOUT=60s, LARGE_MODEL_TIMEOUT=300s
- Tratamento explícito de erro na cópia do parecer

---

## v0.7.2 — 2026-05-17

### Implementado
- Checklist manual no PARECER_DEPLOY.md com terminologia exata da documentação corporativa
- Cobertura 72,7% registrada no cabeçalho do parecer
- Score sempre calculado independente de --skip-ai
- Seções: "Dados não utilizados", "Regras de Avaliação", "Publicação e Configuração do Relatório"

---

## v0.7.1 — 2026-05-17

### Implementado
- V04 determinístico: lê visual.json, detecta slicer por visualType, título por query.queryState
- V03 como AVISO em vez de NAO_ATENDE (alinhado com documentação corporativa)
- V03 usa displayName da página via page.json
- isHidden=true corrigido: parser filtra visuais ocultos, V03 conta apenas visíveis
- V04 filtra slicers ocultos (isHidden=true)
- visual_validator.py reescrito completo

---

## v0.7.0 — 2026-05-16

### Implementado
- RAG determinístico: context.py com contexto de domínio corporativo por regra (32 entradas)
- Score de maturidade determinístico em Python (base − penalidade por BLOCKER)
- Resumo executivo determinístico em Python — sem LLM, sem alucinação
- Diagnósticos de causa raiz via Ollama com contexto de regra injetado
- Ollama restrito a: M05, V04, diagnósticos de causa raiz

### Correções
- S01 contexto: remove menção incorreta a confidencialidade, foca em locks SQL
- M01 contexto: foca em governança e manutenção, não em capacidade
- Resumo executivo frase 3: vírgulas em vez de "e" repetido na lista de IDs

---

## v0.6.0 — 2026-05-16

### Implementado
- TMDL reader robusto: captura refreshPolicy.sourceExpression, backtick blocks, partitions inline
- V05 e V06 convertidos para Python puro — sem Ollama, determinísticos
- S06: detecta RangeStart/RangeEnd em refreshPolicy.sourceExpression (padrão TMDL)
- I01: detecta atualização incremental via refreshPolicy (padrão TMDL)
- M01/M02: reconhece blank query com Binary.Decompress (padrão PBI moderno)
- V01: lê outspacePane.visible do report.json (formato moderno)
- V02: carrega páginas via page.json por subpasta
- Parecer copiado automaticamente para o diretório do projeto auditado
- Tempo de análise incluído no PARECER_DEPLOY.md e sentinel_report.json

---

## v0.5.0 — 2026-05-16

### Implementado
- Suporte a formato TMDL (projetos modernos .pbip sem model.bim)
- TMDL reader: expressions, tables, roles, annotations, partitions
- Output CLI com painel rico: nome do projeto e tempo de análise
- Projeto real validado: Cliente C - Indicadores (17.2s)

---

## v0.4.0 — 2026-05-15

### Implementado
- Ollama LLM conectado: M05, V04, V05, V06 com cliente httpx
- Prompts estruturados para cada validação qualitativa
- Fallback gracioso quando Ollama indisponível (status AVISO)
- Suite completa: 133 testes — CI verde

---

## v0.3.0 — 2026-05-15

### Implementado
- Fixture sintética `tests/fixtures/valid_report/` com model.bim e definition.pbir válidos
- 20 testes de integração end-to-end cobrindo parser + aggregator + todos os validadores
- Suite completa: 133 testes unitários e de integração — CI verde

---

## v0.2.0 — 2026-05-15

### Implementado
- Aggregator: conecta todos os validadores em pipeline único
- Reporter: gera `PARECER_DEPLOY.md` e `sentinel_report.json` com exit code
- CLI end-to-end funcional (`pbi_auditor <repo_path>`)
- Resolução de importação circular via `pbi_auditor/models.py`

---

## v0.1.0 — 2026-05-14 (baseline)

- Mapeamento inicial de 32 regras a partir do checklist oficial
- Grupos: Parâmetros (P), RLS (R), Dataflows (D), SQL (S), Incremental (I),
  Medidas (M), Configurações (C), Visuais (V), Git (G)
- Método de validação definido por regra (json_parse, regex_m, regex_dax, llm)
- Severidade definida por regra (BLOCKER, WARNING)