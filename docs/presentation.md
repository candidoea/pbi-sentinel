# PBI-Auditor — Apresentação Executiva

**Acme — Time de BI**
**Versão:** v0.8.5
**Data:** 2026-05-22

---

## 1. Contexto e problema

### O ambiente cloud corporativo

A Acme opera um ambiente Power BI cloud compartilhado entre múltiplas subsidiárias na América Latina e Canadá. A capacidade é limitada e compartilhada — um relatório mal configurado impacta diretamente todos os outros relatórios em produção.

### O processo atual de deploy

Antes de um relatório Power BI ser publicado no ambiente cloud, o desenvolvedor deve verificar manualmente **44 itens técnicos** distribuídos entre dois documentos:

- **Instruções para desenvolvimento** — 44 itens de configuração técnica
- **CheckListPadrao_WorkflowHub** — 12 itens de publicação e configuração no portal

### O problema

| Situação | Impacto |
|---|---|
| Revisão manual de 44 itens por relatório | Alto custo de tempo do time de deploy |
| Itens omitidos por esquecimento | Relatórios com problemas chegam ao ambiente cloud |
| Sem padronização no parecer | Dificuldade de rastreabilidade e auditoria |
| Feedback lento ao desenvolvedor | Ciclos de correção longos antes do deploy |

---

## 2. A solução — PBI-Auditor

O PBI-Auditor é um agente de auditoria automatizada que aceita um caminho local ou uma URL GitLab, lê os arquivos do repositório e produz um parecer técnico estruturado, sem intervenção humana.

### O que ele faz

1. **Aceita caminho local ou URL GitLab** — clona automaticamente quando necessário, sem intervenção manual
2. **Lê o repositório** — analisa metadados estáticos do projeto `.pbip` sem executar o Power BI
3. **Executa 37 verificações** — parâmetros, RLS, SQL, medidas, configurações, visuais e uso de dados
4. **Calcula score de maturidade** — fórmula determinística e auditável
5. **Gera diagnósticos com IA** — explicações em português com caminho de correção
6. **Produz o parecer** — documento `PARECER_DEPLOY — {projeto}.md` estruturado e rastreável

### O que ele entrega

```
PARECER_DEPLOY — {projeto}.md
├── Cabeçalho (resultado, score, modelo IA, cobertura)
├── Resumo executivo (resultado, BLOCKERs, ação necessária)
├── Itens que requerem ação (todos os NAO_ATENDE com diagnóstico)
├── Detalhamento completo (37 regras com status individual)
└── Checklist manual (V03 breakdown, M06/C05 com listas, DAX Studio, portal WorkflowHub)
```

---

## 3. Cobertura do processo

O pbi-auditor automatiza **77,3% do checklist de desenvolvimento** — 34 de 44 itens.

```
Processo completo de deploy
│
├── Checklist de desenvolvimento (44 itens)
│   ├── ✅ Automatizado pelo pbi-auditor (34 itens — 77,3%)
│   └── 🔧 Verificação complementar necessária (10 itens)
│       ├── Measure Killer — confirmação de M06 e C05
│       ├── DAX Studio — relacionamentos com valores ausentes
│       └── Power BI Desktop — visuais com erro, simulação RLS
│
└── Publicação e Configuração do Relatório (12 itens — WorkflowHub)
    └── 🔧 Executado pelo time de deploy no portal
```

---

## 4. As 37 regras verificadas

| Grupo | Regras | Método | Severidade |
|---|---|---|---|
| Parâmetros | P01-P04 | Python | BLOCKER |
| RLS | R01-R03 | Python | BLOCKER |
| Dimensões | D01-D03 | Python | BLOCKER |
| Dimensões | D04 | Python | WARNING |
| SQL | S01-S06 | Python | BLOCKER |
| Incremental | I01 | Python | BLOCKER |
| Medidas DAX | M01-M04 | Python | BLOCKER |
| DISTINCTCOUNT | M05 | LLM (Ollama) | WARNING |
| Medidas órfãs | M06 | Python (análise estática) | WARNING |
| Configurações | C01, C03, C04 | Python | BLOCKER |
| Configurações | C02 | Python | WARNING |
| Colunas não usadas | C05 | Python (análise estática) | WARNING |
| Visuais | V01 | Python | BLOCKER |
| Visuais | V02-V06 | Python | WARNING |
| Git | G01 | Python | BLOCKER |
| Git | G02 | Python | WARNING |

**21 BLOCKERs + 16 WARNINGs. 35 determinísticos + 2 com análise estática + 1 via LLM.**

---

## 5. Integração com GitLab

O pbi-auditor aceita URLs GitLab diretamente, sem passos manuais de clone:

```powershell
# Caminho local — comportamento original
pbi-auditor "C:\Projetos\MeuCliente - Meu Relatorio" --output-dir output

# URL GitLab — clone automático
pbi-auditor "https://gitlab.example.com/grupo/projeto.git" --output-dir output --skip-ai
```

O clone é realizado em `AuditorClones`, auditado e removido automaticamente ao final. Base para a integração futura com o worker WorkflowHub.

---

## 6. Arquitetura técnica simplificada

```
Desenvolvedor                    PBI-Auditor                    Output
    │                                 │                             │
    │  pbi-auditor <caminho ou URL>   │                             │
    │ ──────────────────────────────► │                             │
    │                            Detecta URL vs local              │
    │                            Clona se necessário               │
    │                            Lê metadados (.pbip)              │
    │                            Executa 37 validadores            │
    │                            Calcula score (Python)            │
    │                            Seleciona modelo IA               │
    │                            Gera diagnósticos (Ollama)        │
    │                            Remove clone se URL               │
    │                                 │                             │
    │                                 │ ──────────────────────────► │
    │                                 │     PARECER_DEPLOY — {proj}.md
    │                                 │     sentinel_report — {proj}.json
    │ ◄────────────────────────────── │                             │
    │  Parecer copiado (se local)      │                             │
```

---

## 7. Inteligência Artificial no processo

### Por que IA local (Ollama)

- **Privacidade:** os dados do projeto nunca saem da máquina
- **Custo zero:** sem API externa, sem custo por token
- **Disponibilidade:** funciona sem internet

### Seleção automática de modelo

| Situação | Modelo | Tempo estimado |
|---|---|---|
| 0 BLOCKERs | Nenhum | ~1s |
| 1-3 BLOCKERs + score ≥ 66 | qwen2.5-coder:7b | ~3-5 min |
| 4+ BLOCKERs ou score < 66 | llama3.2:1b | ~2-3 min |
| `--skip-ai` | Nenhum | ~1-2s |

---

## 8. Score de maturidade

```
base       = (regras_atendidas_ou_aviso / total_aplicável) × 100
penalidade = BLOCKERs_não_atendidos × 5 pontos
score      = max(0, base − penalidade)
```

AVISO conta como atendido — representa confiança reduzida na verificação automática, não falha de conformidade.

| Score | Classificação |
|---|---|
| 86-100 | Excelente |
| 66-85 | Maduro |
| 41-65 | Em desenvolvimento |
| 0-40 | Inicial |

---

## 9. Resultados nos projetos reais

### Cliente A - Painel de Treinamentos

| Métrica | Valor |
|---|---|
| Score | 100/100 — Excelente |
| Resultado | ✅ APROVADO |
| BLOCKERs | 0 |
| Slicers verificados | 11 (todos corretos) |
| Tempo | ~1s |

### Cliente B - Painel de Capacidade e Governança de Dados

| Métrica | Valor |
|---|---|
| Score | 85/100 — Maduro |
| Resultado | ❌ REPROVADO |
| BLOCKERs | 2 (C04, V01) |
| Slicers verificados | 14 (todos corretos) |
| V03 páginas com excesso | 2 (com breakdown por tipo) |
| Tempo | ~1.5s |

### Cliente C - Indicadores (via URL GitLab)

| Métrica | Valor |
|---|---|
| Score | 61/100 — Em desenvolvimento |
| Resultado | ❌ REPROVADO |
| BLOCKERs | 4 (S01, M01, M02, C04) |
| Clone automático | Sim |
| Tempo total (clone + auditoria) | ~10.5s |

---

## 10. Benefícios

### Para o desenvolvedor

- Feedback imediato antes de submeter para deploy — via caminho local ou URL GitLab
- Diagnóstico acionável com caminho de correção no Power BI Desktop
- Lista exata de medidas e colunas candidatas à remoção
- Composição detalhada de visuais por página quando há excesso

### Para o time de deploy

- Parecer padronizado com terminologia exata da documentação corporativa
- Rastreabilidade: modelo IA, score e justificativa registrados em cada parecer
- Foco no que importa: itens manuais que requerem atenção humana

### Para a gestão

- Score de maturidade por projeto — acompanhamento histórico possível
- 77,3% do checklist auditado automaticamente e documentado
- Consistência: mesmas 37 regras aplicadas a todos os projetos

---

## 11. Qualidade e confiabilidade

| Métrica | Valor |
|---|---|
| Regras automatizadas | 37 |
| Testes automatizados | 134 |
| CI/CD | GitLab CI — configurado |
| Projetos reais validados | 3 |
| Formatos suportados | BIM (legado) + TMDL v2.5.0 |
| Score determinístico | Sim — mesmo resultado sempre |
| Dependência de internet | Nenhuma (Ollama local) |
| Clone via URL GitLab | Sim — automático |

---

## 12. Próximos passos

| Prioridade | Ação | Status |
|---|---|---|
| Alta | Rollout para todos os desenvolvedores de BI | Pendente |
| Alta | Runner GitLab CI habilitado pela infraestrutura | Pendente |
| Média | Frente 2 — validação de missing keys via SQL Server | Planejado |
| Média | Worker WorkflowHub — clone automático + resultado no ticket | Planejado |
| Média | Dashboard de score histórico por projeto | Planejado |
| Baixa | Novas regras baseadas em incidentes de produção | Contínuo |

---

*PBI-Auditor — Apresentação Executiva v0.8.5*
*Acme — Time de BI*
*Desenvolvido por: Eduardo Candido*