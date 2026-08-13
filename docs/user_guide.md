# PBI-Auditor — Guia de Uso

**Versão:** v0.8.5
**Público:** Desenvolvedores de BI que submetem projetos Power BI para deploy no ambiente cloud corporativo da Acme.

---

## 1. O que é o PBI-Auditor

O PBI-Auditor é uma ferramenta de auditoria automatizada que verifica se um projeto Power BI (`.pbip`) atende às regras de deploy do ambiente cloud corporativo da Acme antes de ser submetido ao time de deploy.

Ele aceita um caminho local ou uma URL GitLab e produz dois artefatos:

- **`PARECER_DEPLOY — {projeto}.md`** — parecer completo com resultado, score, diagnósticos e checklist manual
- **`sentinel_report — {projeto}.json`** — dados estruturados para integração com outros sistemas

O pbi_auditor **não modifica** nenhum arquivo do projeto auditado.

---

## 2. Pré-requisitos

- Python 3.11 ou superior
- Git instalado e disponível no PATH
- Projeto `.pbip` versionado no GitLab corporativo ou disponível localmente
- Ollama instalado e rodando localmente (`http://localhost:11434`)
- Modelos Ollama disponíveis:
  - `llama3.2:1b` — modelo rápido (~30-60s por diagnóstico)
  - `qwen2.5-coder:7b` — modelo completo (~3-5 min por diagnóstico)

Para verificar se o Ollama está rodando:
```bash
ollama list
```

---

## 3. Instalação

```powershell
git clone https://gitlab.example.com/your-org/pbi-auditor.git
cd pbi-auditor
python -m venv .venv
.venv\Scripts\activate
pip install -e .
```

Confirme a instalação:
```powershell
pbi-auditor --help
```

---

## 4. Uso básico

### Sintaxe geral

```powershell
pbi-auditor <caminho_ou_url> [opções]
```

O auditor detecta automaticamente se o argumento é um caminho local ou uma URL GitLab.

### Exemplos

```powershell
# Caminho local — modo padrão com seleção automática de modelo
pbi-auditor "C:\Projetos\MeuCliente - Meu Relatorio" --output-dir output

# Caminho local — sem LLM, apenas validações determinísticas (~1-2s)
pbi-auditor "C:\Projetos\MeuCliente - Meu Relatorio" --output-dir output --skip-ai

# URL GitLab — clone automático, auditoria e limpeza
pbi-auditor "https://gitlab.example.com/grupo/projeto.git" --output-dir output --skip-ai

# URL GitLab — mantém o clone local após a auditoria (útil para debug)
pbi-auditor "https://gitlab.example.com/grupo/projeto.git" --output-dir output --skip-ai --keep-clone

# Modo rápido com LLM
pbi-auditor "C:\Projetos\MeuCliente - Meu Relatorio" --output-dir output --fast

# Modelo específico
pbi-auditor "C:\Projetos\MeuCliente - Meu Relatorio" --output-dir output --model qwen2.5-coder:7b
```

---

## 5. Modos de operação

| Modo | Flag | Modelo LLM | Tempo estimado | Quando usar |
|---|---|---|---|---|
| **Automático** | (padrão) | Selecionado por score/BLOCKERs | Variável | Auditoria formal antes do deploy |
| **Rápido** | `--fast` | llama3.2:1b | ~30-60s por BLOCKER | Verificação rápida durante desenvolvimento |
| **Sem IA** | `--skip-ai` | Nenhum | ~1-2s | Validação técnica sem diagnósticos |
| **Modelo explícito** | `--model <nome>` | Definido pelo usuário | Variável | Teste ou auditoria específica |
| **Manter clone** | `--keep-clone` | — | — | Debug de projetos clonados via URL |

### Seleção automática de modelo

| Condição | Modelo | Justificativa |
|---|---|---|
| 0 BLOCKERs | Nenhum | Projeto aprovado — sem diagnóstico necessário |
| 1-3 BLOCKERs + score ≥ 66 | qwen2.5-coder:7b | Poucos diagnósticos, qualidade máxima |
| 4+ BLOCKERs ou score < 66 | llama3.2:1b | Volume alto — tempo seria inviável com modelo grande |

---

## 6. Clone via URL GitLab

Quando o argumento é uma URL (`http://` ou `https://`), o auditor:

1. Clona o repositório em `C:\Users\<usuario>\_Projetos\AuditorClones\<nome-repo>`
2. Remove clone anterior do mesmo repositório se existir
3. Executa a auditoria normalmente sobre os arquivos clonados
4. Remove o clone ao final (use `--keep-clone` para manter)

O parecer é salvo apenas em `output/` — não copiado para o clone.

---

## 7. Interpretando o PARECER_DEPLOY

### 7.1 Cabeçalho

```
Resultado: ❌ REPROVADO
Score de maturidade: 61/100 — Em desenvolvimento
Modelo LLM: llama3.2:1b — 5 BLOCKER(s) + score 61/100
Cobertura do processo: PBI-Auditor automatiza 77,3% do checklist de desenvolvimento
```

- **Resultado:** APROVADO = zero BLOCKERs em NAO_ATENDE. REPROVADO = pelo menos um BLOCKER.
- **Score:** calculado deterministicamente. AVISO conta como atendido — não desconta pontos.
- **Cobertura:** 34 de 44 itens do checklist de desenvolvimento são verificados automaticamente.

### 7.2 Resumo executivo

Três frases determinísticas:
1. Resultado geral e score
2. BLOCKERs identificados com evidência
3. Ação necessária — diferencia BLOCKERs, WARNINGs determinísticos, WARNINGs de análise estática (M06/C05) e avisos (V03)

### 7.3 Itens que requerem ação antes do deploy

Tabela unificada com **todos os NAO_ATENDE** — BLOCKERs e WARNINGs.

| Ícone | Status | Significado |
|---|---|---|
| ✅ | ATENDE | Regra atendida |
| ❌ | NAO_ATENDE | Requer ação |
| ⚠️ | AVISO | Recomendação — não bloqueia deploy, conta como atendido no score |
| — | NA | Não aplicável ao projeto |

### 7.4 Detalhamento completo

Todas as 37 regras com status individual.

### 7.5 Checklist — verificação não automatizável

Seções dinâmicas — aparecem apenas quando há pendências:

1. **V03 — Composição de visuais nas páginas com excesso** — tabela por tipo (card, lineChart, etc.) para cada página acima do limite
2. **Dados não utilizados** — M06/C05 com listas detalhadas + orientação Measure Killer
3. **Relacionamentos** — DAX Studio
4. **Regras de Avaliação** — Power BI Desktop
5. **Publicação e Configuração** — portal WorkflowHub

---

## 8. Score de maturidade

```
base       = (regras_atendidas_ou_aviso / total_aplicável) × 100
penalidade = blocker_falhos × 5 pontos
score      = max(0, base − penalidade)
```

| Status | Contribuição ao score |
|---|---|
| ATENDE | Conta como atendido |
| AVISO | Conta como atendido (confiança reduzida, não é falha) |
| NAO_ATENDE BLOCKER | Não conta + penalidade de 5 pts |
| NAO_ATENDE WARNING | Não conta, sem penalidade |
| NA | Excluído do total |

| Score | Classificação |
|---|---|
| 86-100 | Excelente |
| 66-85 | Maduro |
| 41-65 | Em desenvolvimento |
| 0-40 | Inicial |

---

## 9. Regras verificadas

### Parâmetros (P01-P04) — BLOCKER

| ID | Regra | Como corrigir |
|---|---|---|
| P01 | Server = "CorporateSqlServer" | Transformar Dados > Gerenciar Parâmetros > Server |
| P02 | Database = "CorporateDatabase" | Transformar Dados > Gerenciar Parâmetros > Database |
| P03 | PeriodMonths ou PeriodYears presente | Criar parâmetro numérico com o período de dados |
| P04 | RangeStart e RangeEnd presentes (se tabela fato) | Criar parâmetros do tipo Data/Hora |

### RLS (R01-R03) — BLOCKER

| ID | Regra | Como corrigir |
|---|---|---|
| R01 | DF - RlsUserRoles importado | Transformar Dados > Nova Fonte > Power Platform Dataflows |
| R02 | Role RLS definida | Modelagem > Gerenciar Funções > criar função RLS |
| R03 | Filtro por USERNAME() | Editar role: `[login_id] = USERNAME()` |

### Dimensões corporativas (D01-D04)

| ID | Regra | Sev | Como corrigir |
|---|---|---|---|
| D01 | Dimensões via Dataflow | BLOCKER | Substituir SQL por conexão ao dataflow |
| D02 | Sem mescla Dataflow + SQL | BLOCKER | Separar em queries distintas |
| D03 | dimCompanyDate presente | BLOCKER | Importar de DF - Corp - Dimensions |
| D04 | dimCompanyDate como tabela de datas | WARNING | Clicar com botão direito > Marcar como tabela de datas |

### SQL (S01-S06) — BLOCKER

| ID | Regra | Como corrigir |
|---|---|---|
| S01 | SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED | Adicionar como primeira linha do SQL |
| S02 | MultiSubnetFailover=true | Adicionar nas opções de `Sql.Database()` |
| S03 | CreateNavigationProperties=false | Adicionar nas opções de `Sql.Database()` |
| S04 | Sem CTEs ou tabelas temporárias | Substituir por views no banco de dados |
| S05 | Sem DirectQuery | Modelagem > Propriedades da tabela > Import |
| S06 | RangeStart >= e RangeEnd < | Verificar cláusula WHERE |

### Atualização incremental (I01) — BLOCKER

Clicar com botão direito na tabela fato > Atualização incremental.

### Medidas DAX (M01-M05)

| ID | Regra | Sev | Como corrigir |
|---|---|---|---|
| M01 | Medidas em tabelas dedicadas | BLOCKER | Inserir > Inserir dados > tabela vazia |
| M02 | Tabelas de medidas são blank query | BLOCKER | Recriar via Inserir > Inserir dados |
| M03 | Sem colunas calculadas em DAX | BLOCKER | Mover para PowerQuery |
| M04 | Sem tabelas calculadas em DAX | BLOCKER | Substituir por consulta PowerQuery |
| M05 | DISTINCTCOUNT em 1:N usar COUNTROWS | WARNING | Substituir `DISTINCTCOUNT(fact[col])` por `COUNTROWS(dim)` |

### Uso de medidas e colunas (M06, C05) — WARNING

| ID | Regra | O que fazer |
|---|---|---|
| M06 | Medidas sem referência detectada | Confirmar via Measure Killer — lista no checklist abaixo |
| C05 | Proporção de colunas utilizadas ≥ 90% | Confirmar via Measure Killer — tabela por tabela no checklist abaixo |

Retornam NAO_ATENDE quando itens sem referência são detectados. Retornam AVISO quando nenhum item é detectado — confirme via Measure Killer, análise estática não garante 100%.

### Configurações (C01-C04)

| ID | Regra | Sev | Como corrigir |
|---|---|---|---|
| C01 | Q&A desabilitado | BLOCKER | Arquivo > Opções > Arquivo Atual > Q&A |
| C02 | Detecção automática desabilitada | WARNING | Arquivo > Opções > Carregamento de Dados |
| C03 | Auto date/time desabilitado | BLOCKER | Arquivo > Opções > Inteligência temporal |
| C04 | Exportação desabilitada | BLOCKER | Arquivo > Opções > Configurações do Relatório |

### Visuais e layout (V01-V06)

| ID | Regra | Sev | Como corrigir |
|---|---|---|---|
| V01 | Painel de filtros oculto | BLOCKER | Exibição > Painel de filtros |
| V02 | Fit to width em todas as páginas | WARNING | Exibição > Ajustar à largura |
| V03 | Máximo 10 visuais de dados por página | WARNING | Consolidar cards, tabelas e gráficos — ver composição no checklist |
| V04 | Slicer header desativado | WARNING | Formatar visual > Header do slicer > desligado |
| V05 | Label de data de atualização | WARNING | Criar medida DAX "Atualizado em", tabela PowerQuery com coluna "Atualização", ou usar padrão Refresh_Evolut |
| V06 | Glossário presente | WARNING | Adicionar página chamada "Glossário" |

**V03 conta apenas:** cards, tabelas, gráficos e visuais de dados. Shapes, textboxes, imagens, botões de ação e slicers não são contados. Quando há páginas acima do limite, o checklist do parecer exibe a composição detalhada por tipo.

**V05 detecta:** medidas DAX com nome/expressão contendo padrão de atualização, tabelas PowerQuery com nome ou coluna correspondente (ex: `Refresh_EvoluateDatabase[Atualização]`), e conteúdo de visuais.

### Git (G01-G02)

| ID | Regra | Sev | Como corrigir |
|---|---|---|---|
| G01 | .gitignore com linhas obrigatórias | BLOCKER | Adicionar `**/.pbi/localSettings.json` e `**/.pbi/cache.abf` |
| G02 | Nomenclatura "Nome Cliente - Nome Relatório" | WARNING | Renomear pasta e arquivo .pbip |

---

## 10. Checklist pré-deploy completo

### Automático — executado pelo pbi-auditor (37 regras, 77,3% do checklist)
- [x] P01-P04, R01-R03, D01-D04, S01-S06, I01, M01-M06, C01-C05, V01-V06, G01-G02

### Validação complementar — Measure Killer (com modelo carregado no Power BI Desktop)
- [ ] Confirmar medidas sinalizadas por M06 — lista no PARECER_DEPLOY
- [ ] Confirmar colunas sinalizadas por C05 — tabela no PARECER_DEPLOY
- [ ] Remover medidas e colunas confirmadas como não utilizadas

### Relacionamentos — DAX Studio
- [ ] Executar verificação de métricas e corrigir missing keys

### Verificação manual — Power BI Desktop
- [ ] Todos os visuais funcionais, sem ícone de erro
- [ ] RLS testada via Modelagem > Exibir como
- [ ] Páginas restritas com filtro adicional além do RLS
- [ ] Calculate Group se há mais de 15 KPIs como filtros (Tabular Editor)

### Publicação — portal WorkflowHub
- [ ] Relatório publicado *
- [ ] Conexões configuradas *
- [ ] Q&A desabilitado no portal *
- [ ] Exploração de dados desativada *
- [ ] Grupo de acesso e RLS configurados *

---

## 11. Perguntas frequentes

**O pbi-auditor aprova automaticamente meu projeto para deploy?**
Não. O pbi-auditor emite um parecer técnico automatizado. A aprovação final é do time de deploy, que também verifica os itens manuais.

**Posso rodar sem o Ollama?**
Sim, com `--skip-ai`. Todos os 37 validadores determinísticos funcionam sem Ollama. Apenas os diagnósticos de causa raiz e M05 requerem Ollama.

**O que acontece se o Ollama não estiver rodando?**
O pbi-auditor continua e registra "Ollama não disponível — revisão manual necessária". Não interrompe a auditoria.

**Meu projeto usa o formato BIM antigo. Funciona?**
Sim. O pbi-auditor suporta BIM (`model.bim`) e TMDL (pasta `*.SemanticModel/definition/`).

**M06 e C05 retornaram NAO_ATENDE mas tenho certeza que as medidas/colunas estão em uso.**
A análise estática tem limitações. Confirme via Measure Killer — se confirmado em uso, o item pode ser desconsiderado. A evidência declara explicitamente a limitação.

**V03 não está contando todos os visuais da página.**
Correto — V03 conta apenas visuais de dados. Shapes, textboxes, imagens, slicers e botões de ação não são contados. O checklist do parecer exibe a composição detalhada quando há páginas acima do limite.

**V05 não detectou meu label de atualização.**
O auditor detecta medidas DAX, tabelas PowerQuery com coluna "Atualização" e padrão `Refresh_Evolut`. Se usar uma abordagem diferente, revise os nomes das tabelas e colunas para incluir termos como "Atualiz", "Refresh" ou "dados até".

**Por que o score AVISO não desconta pontos?**
AVISO representa confiança reduzida na verificação automática, não falha de conformidade. Um projeto com 0 BLOCKERs e apenas avisos recebe score 100/100.

**O clone é mantido após a auditoria via URL?**
Não — removido automaticamente. Use `--keep-clone` para manter para debug.

**Por que o score varia entre versões do pbi-auditor?**
O score é determinístico dentro de uma versão — o mesmo projeto sempre produz o mesmo resultado. Entre versões pode variar se novas regras forem adicionadas.

---

## 12. Solução de problemas

| Problema | Causa | Solução |
|---|---|---|
| `pbi-auditor: command not found` | Venv não ativado | `.venv\Scripts\activate` |
| `Ollama não disponível` | Servidor não rodando | `ollama serve` ou use `--skip-ai` |
| `timed out` nos diagnósticos | Timeout do modelo grande | Use `--fast` |
| Score diferente do esperado | Nova versão com mais regras | Verifique o changelog |
| Parecer não copiado | Permissão de escrita negada | Copie manualmente de `output/` |
| M06/C05 retorna NA | Modelo sem medidas/colunas detectadas | Verificar se o formato TMDL está sendo lido corretamente |
| Clone não removido | Arquivos read-only do .git | Já corrigido em v0.8.5 via force_remove |
| `Erro ao clonar repositório` | URL inválida ou sem acesso | Verificar URL e credenciais GitLab |

---

*PBI-Auditor — Guia de Uso v0.8.5*
*Acme — Time de BI*