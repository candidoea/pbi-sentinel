"""Templates de prompt para validações qualitativas."""
from __future__ import annotations
from pbi_auditor.llm.context import get_domain_context, get_rule_context


def prompt_m05(measure_name: str, measure_expression: str, relationships: str) -> str:
    return f"""Você é um auditor de modelos Power BI da Acme.
Analise a medida DAX abaixo e determine se ela usa DISTINCTCOUNT ou DISTINCTCOUNTNONBLANK
sobre uma coluna de tabela fato que possui relacionamento 1:N com uma dimensão.
Medidas nessa situação deveriam usar COUNTROWS na dimensão relacionada por desempenho.

{get_rule_context('M05')}

Responda APENAS em JSON sem markdown: {{"status": "NAO_ATENDE" ou "ATENDE" ou "NA", "justificativa": "..."}}

MEDIDA: {measure_name}
EXPRESSÃO: {measure_expression}
RELACIONAMENTOS: {relationships}"""


def prompt_v04(visual_config: str) -> str:
    return f"""Você é um auditor de relatórios Power BI da Acme.
Analise o JSON de configuração do visual abaixo e determine se é um Slicer
com a opção de header (limpar filtros / slicer header) ativada.
A opção DEVE estar desativada conforme as regras de deploy.

{get_rule_context('V04')}

Responda APENAS em JSON sem markdown: {{"status": "NAO_ATENDE" ou "ATENDE" ou "NA", "justificativa": "..."}}

VISUAL_CONFIG: {visual_config}"""


def prompt_v05(visuals_summary: str) -> str:
    return f"""Você é um auditor de relatórios Power BI da Acme.
Analise os visuais abaixo e determine se ao menos um exibe a data de atualização dos dados.

{get_rule_context('V05')}

Responda APENAS em JSON sem markdown: {{"status": "ATENDE" ou "NAO_ATENDE", "justificativa": "..."}}

VISUAIS: {visuals_summary}"""


def prompt_v06(page_names: str) -> str:
    return f"""Você é um auditor de relatórios Power BI da Acme.
Analise os nomes de páginas abaixo e determine se ao menos uma é um glossário.

{get_rule_context('V06')}

Responda APENAS em JSON sem markdown: {{"status": "ATENDE" ou "NAO_ATENDE", "justificativa": "..."}}

PÁGINAS: {page_names}"""


def prompt_root_cause(rule_id: str, evidence: str, project_name: str) -> str:
    rule_ctx = get_rule_context(rule_id)

    return f"""{get_domain_context()}

Você é um especialista em Power BI da Acme.
Escreva EXATAMENTE 2 frases sobre o item de auditoria abaixo:
- Frase 1: impacto técnico no ambiente cloud corporativo da Acme — use "Esta configuração impacta..." ou "Esta regra garante..."
- Frase 2: caminho exato para correção no Power BI Desktop

REGRAS OBRIGATÓRIAS:
- Nunca diga "essa regra é um problema" — regras evitam problemas
- Nunca mencione confidencialidade, clientes, colaboradores ou acordos
- Nunca mencione horas logadas, dispositivos ou termos não relacionados
- Use APENAS as informações da regra fornecida abaixo
- A frase 2 deve conter o caminho de menu exato

{rule_ctx}

Regra que falhou: {rule_id}
Evidência: {evidence}

Responda APENAS com as 2 frases. Sem JSON, sem markdown, sem título."""