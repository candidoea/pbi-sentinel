"""Gera PARECER_DEPLOY.md a partir dos resultados do Aggregator."""
from __future__ import annotations
from datetime import datetime
from pathlib import Path
from pbi_auditor.models import ValidationResult

_STATUS_ICON = {
    "ATENDE": "✅",
    "NAO_ATENDE": "❌",
    "AVISO": "⚠️",
    "NA": "—",
    "ERRO": "🔴",
}

_SEVERITY = {
    "P01": "BLOCKER", "P02": "BLOCKER", "P03": "BLOCKER", "P04": "BLOCKER",
    "R01": "BLOCKER", "R02": "BLOCKER", "R03": "BLOCKER",
    "D01": "BLOCKER", "D02": "BLOCKER", "D03": "BLOCKER", "D04": "WARNING",
    "S01": "BLOCKER", "S02": "BLOCKER", "S03": "BLOCKER",
    "S04": "BLOCKER", "S05": "BLOCKER", "S06": "BLOCKER",
    "I01": "BLOCKER",
    "M01": "BLOCKER", "M02": "BLOCKER", "M03": "BLOCKER",
    "M04": "BLOCKER", "M05": "WARNING",
    "C01": "BLOCKER", "C02": "WARNING", "C03": "BLOCKER", "C04": "BLOCKER",
    "V01": "BLOCKER", "V02": "WARNING", "V03": "WARNING",
    "V04": "WARNING", "V05": "WARNING", "V06": "WARNING",
    "G01": "BLOCKER", "G02": "WARNING",
    "M06": "WARNING", "C05": "WARNING",
}

_STATIC_ANALYSIS_RULES = {"M06", "C05"}

# Tipos excluídos da contagem de visuais de dados (layout/navegação)
_LAYOUT_VISUAL_TYPES = {"shape", "textbox", "image", "actionButton", "slicer"}


def _is_approved(results: list[ValidationResult]) -> bool:
    return not any(
        r.status == "NAO_ATENDE" and _SEVERITY.get(r.rule_id) == "BLOCKER"
        for r in results
    )


def _build_manual_checklist(analysis: dict) -> str:
    usage = analysis.get("usage_detail", {})
    m06_data = usage.get("M06", {})
    c05_data = usage.get("C05", {})
    v03_data = usage.get("V03", {})  # breakdown por página — novo

    lines: list[str] = [
        "",
        "---",
        "",
        "## Checklist — verificação não automatizável",
        "",
        "Os itens abaixo fazem parte do processo de deploy mas não são automatizáveis",
        "pelo PBI-Auditor. Devem ser verificados antes do envio para deploy.",
        "",
    ]

    # ── V03 — Breakdown de visuais por página ────────────────────────────────
    if v03_data:
        pages_detail = v03_data.get("pages_over_limit", [])
        if pages_detail:
            lines += [
                "### V03 — Composição de visuais nas páginas com excesso",
                "",
                "Apenas visuais de dados são contabilizados (cards, gráficos, tabelas).",
                "Layouts são excluídos: shape, textbox, image, actionButton, slicer.",
                "",
                "| Página | Total | Composição |",
                "|--------|-------|------------|",
            ]
            for page in pages_detail:
                name = page["name"]
                total = page["total"]
                breakdown = ", ".join(
                    f"{t}: {c}"
                    for t, c in sorted(page["by_type"].items(), key=lambda x: -x[1])
                )
                lines.append(f"| {name} | {total} | {breakdown} |")
            lines.append("")

    # ── M06 / C05 — Dados não utilizados ─────────────────────────────────────
    if m06_data or c05_data:
        lines += [
            "### Dados não utilizados — validação obrigatória via Measure Killer",
            "",
            "O PBI-Auditor identificou medidas e/ou colunas sem referência detectada via análise estática.",
            "A análise estática tem limitações — confirme via **Measure Killer** antes de remover qualquer item.",
            "",
        ]

        if m06_data:
            orphans = m06_data.get("orphan_measures", [])
            lines += [
                f"**M06 — {len(orphans)} medida(s) candidata(s) à remoção:**",
                "",
            ]
            for m in orphans:
                lines.append(f"- {m}")
            lines.append("")

        if c05_data:
            by_table = c05_data.get("unused_by_table", {})
            pct = c05_data.get("pct", 0)
            used = c05_data.get("used", 0)
            total = c05_data.get("total", 0)
            lines += [
                f"**C05 — {pct}% de colunas utilizadas ({used}/{total}). "
                f"Colunas sem referência por tabela:**",
                "",
                "| Tabela | Qtd | Colunas |",
                "|--------|-----|---------|",
            ]
            for table, cols in by_table.items():
                cols_str = ", ".join(cols)
                lines.append(f"| {table} | {len(cols)} | {cols_str} |")
            lines.append("")

    lines += [
        "### Relacionamentos — validação obrigatória via DAX Studio",
        "",
        "| Item | Ferramenta | Instrução |",
        "|---|---|---|",
        "| Relacionamentos com valores ausentes nas dimensões | DAX Studio | "
        "Execute a verificação de métricas e corrija missing keys |",
        "",
        "### Regras de Avaliação — verificação manual no Power BI Desktop",
        "",
        "| Item | Como verificar |",
        "|---|---|",
        "| Os visuais DEVEM estar funcionais. Projetos com visuais apresentando erro não serão aceitos. "
        "| Abra cada página e confirme que nenhum visual exibe ícone de erro |",
        "| Validação de regras RLS — Testar localmente as regras de acesso, simulando outro usuário "
        "| Modelagem > Exibir como > selecione um usuário e valide os dados exibidos |",
        "| Reports que contenham regras condicionais DEVEM aplicar filtro adicional a(s) página(s) restritas "
        "| Confirme que páginas restritas possuem filtro adicional além do RLS |",
        "| Para report com mais de 15 KPIs sendo utilizados como filtros deve-se limitar usando o Calculate Group "
        "| Use o Tabular Editor conforme documentação Microsoft |",
        "",
        "### Publicação e Configuração do Relatório — Ações de publicação e configuração",
        "",
        "| Item | Observação |",
        "|---|---|",
        "| Relatório publicado? * | Confirme que o report foi publicado com sucesso no portal |",
        "| Qual o nome do relatório? * | Insira o nome do relatório |",
        "| Qual link do relatório? * | Informe o link pelo qual o report pode ser acessado |",
        "| Qual o link do modelo semântico? | Insira o link do modelo semântico relacionado a este relatório |",
        "| Conexões configuradas? * | Confirme que as conexões do relatório foram devidamente configuradas no portal |",
        "| Configuração de cache | Confirme que o uso do cache de consulta foi ativado para este report |",
        "| Configuração de atualização | Confirme que a configuração da agenda de atualização no portal foi realizada com sucesso |",
        "| Q&A (P&R) desabilitados? * | Confirme que a opção de Q&A (P&R) está desabilitada no portal |",
        "| Exploração de dados desativada? * | Confirme que a opção de exploração de dados do modelo semântico está desativada |",
        "| Mensagem padrão de solicitação de acesso | Confirme que a mensagem padrão para solicitação de acessos foi atribuída |",
        "| Grupo de acesso | Confirme a liberação de acesso ao grupo de acesso padrão na configuração de gerenciamento de permissões |",
        "| Configuração de RLS | Certifique-se de que o grupo de acesso padrão foi definido nas configurações de segurança para as roles RLS definidas no report |",
        "",
        "_* item obrigatório_",
    ]

    return "\n".join(lines)


class MdReporter:
    def __init__(
        self,
        results: list[ValidationResult],
        project_name: str = "",
        elapsed: float = 0.0,
        analysis: dict | None = None,
    ):
        self.results = results
        self.project_name = project_name
        self.elapsed = elapsed
        self.analysis = analysis or {}

    def get_output_filename(self) -> str:
        safe_name = self.project_name.replace("/", "-").replace("\\", "-")
        return f"PARECER_DEPLOY — {safe_name}.md"

    def write(self, output_dir: Path) -> Path:
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / self.get_output_filename()
        output_path.write_text(self._render(), encoding="utf-8")
        return output_path

    def _render(self) -> str:
        results = self.results
        approved = _is_approved(results)
        verdict = "✅ APROVADO" if approved else "❌ REPROVADO"
        title = self.project_name or "PARECER_DEPLOY"
        analysis = self.analysis

        counts: dict[str, int] = {}
        for r in results:
            counts[r.status] = counts.get(r.status, 0) + 1

        all_nao_atende = [r for r in results if r.status == "NAO_ATENDE"]

        maturity = analysis.get("maturity", {})
        score = maturity.get("score", "—")
        classification = maturity.get("classification", "—")
        executive_summary = analysis.get("executive_summary", "")
        llm_model = analysis.get("llm_model", "nenhum")
        llm_reason = analysis.get("llm_model_reason", "")

        lines: list[str] = [
            f"# PARECER_DEPLOY — {title}",
            "",
            f"**Data:** {datetime.now().strftime('%Y-%m-%d %H:%M')}  ",
            f"**Tempo de análise:** {self.elapsed:.1f}s  ",
            f"**Auditor:** PBI-Auditor + IA (Ollama — {llm_model})  ",
            f"**Resultado: {verdict}**  ",
            f"**Score de maturidade: {score}/100 — {classification}**  ",
            f"**Modelo LLM:** {llm_model} — {llm_reason}  ",
            "**Cobertura do processo:** PBI-Auditor automatiza 77,3% do checklist de desenvolvimento "
            "(34 de 44 itens das Instruções para desenvolvimento). "
            "Os 12 itens de Publicação e Configuração do Relatório são executados pelo time de deploy.",
            "",
            "---",
            "",
            "## Resumo executivo",
            "",
        ]

        if executive_summary:
            lines += [executive_summary, ""]

        lines += [
            "### Contagem por status",
            "",
            "| Status | Qtd |",
            "|--------|-----|",
            f"| ✅ Atende | {counts.get('ATENDE', 0)} |",
            f"| ❌ Não Atende | {counts.get('NAO_ATENDE', 0)} |",
            f"| ⚠️ Aviso | {counts.get('AVISO', 0)} |",
            f"| — N/A | {counts.get('NA', 0)} |",
            "",
        ]

        if all_nao_atende:
            lines += [
                "## Itens que requerem ação antes do deploy",
                "",
                "| ID | Severidade | Evidência | Diagnóstico |",
                "|----|------------|-----------|-------------|",
            ]
            root_causes = {
                rc["rule_id"]: rc["diagnosis"]
                for rc in analysis.get("root_causes", [])
            }
            for r in all_nao_atende:
                sev = _SEVERITY.get(r.rule_id, "—")
                evidence = (r.evidence or "").replace("|", "/").replace("\n", " ")

                if r.rule_id in _STATIC_ANALYSIS_RULES:
                    diagnosis = (
                        "Confirme via Measure Killer — "
                        "análise estática pode não detectar todos os usos. "
                        "Detalhes no checklist abaixo."
                    )
                else:
                    diagnosis = (
                        root_causes.get(r.rule_id, "—")
                        .replace("|", "/")
                        .replace("\n", " ")
                        .strip()
                    )

                lines.append(f"| {r.rule_id} | {sev} | {evidence} | {diagnosis} |")
            lines.append("")

        lines += [
            "---",
            "",
            "## Detalhamento completo",
            "",
            "| ID | Severidade | Status | Arquivo | Evidência |",
            "|----|------------|--------|---------|-----------|",
        ]

        for r in results:
            icon = _STATUS_ICON.get(r.status, r.status)
            sev = _SEVERITY.get(r.rule_id, "—")
            evidence = (r.evidence or "").replace("|", "/").replace("\n", " ")
            lines.append(
                f"| {r.rule_id} | {sev} | {icon} {r.status} | "
                f"`{r.source_file}` | {evidence} |"
            )

        lines.append("")
        lines.append(_build_manual_checklist(analysis))

        return "\n".join(lines)