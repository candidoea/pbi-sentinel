"""Validador de medidas DAX — M01, M02, M03, M04."""
from __future__ import annotations
import re
from pbi_auditor.models import ValidationResult

_BLANK_QUERY_PATTERNS = re.compile(
    r"Binary\.Decompress|Table\.FromRows.*Binary",
    re.IGNORECASE | re.DOTALL,
)


def _get_tables(model_bim: dict) -> list[dict]:
    return model_bim.get("model", {}).get("tables", [])


def _get_partition_expression(table: dict) -> str:
    for partition in table.get("partitions", []):
        source = partition.get("source", {})
        expr = source.get("expression", "")
        if isinstance(expr, list):
            expr = "\n".join(expr)
        return expr
    return ""


def _is_blank_query(expr: str) -> bool:
    """
    Retorna True se a expressão M representa uma blank query.
    Cobre: vazia, whitespace, e Table.FromRows com Binary.Decompress
    (padrão PBI para tabelas de medidas).
    """
    if not expr or not expr.strip():
        return True
    return bool(_BLANK_QUERY_PATTERNS.search(expr))


def _is_data_table(table: dict) -> bool:
    """Tabela de dados: tem partition com fonte real, não blank query."""
    expr = _get_partition_expression(table)
    return bool(expr and not _is_blank_query(expr))


def _is_measure_table(table: dict) -> bool:
    expr = _get_partition_expression(table)
    has_measures = bool(table.get("measures"))
    has_data_columns = any(
        col.get("type") != "calculated"
        for col in table.get("columns", [])
    )
    return not expr.strip() or (_is_blank_query(expr) and has_measures and not has_data_columns)


# ── M01 ──────────────────────────────────────────────────────────────────────

def validate_m01(model_bim: dict) -> ValidationResult:
    """M01 — Medidas devem estar apenas em tabelas dedicadas."""
    tables = _get_tables(model_bim)
    violations: list[str] = []

    for table in tables:
        if _is_data_table(table) and table.get("measures"):
            violations.append(table.get("name", "(sem nome)"))

    if violations:
        return ValidationResult(
            rule_id="M01",
            status="NAO_ATENDE",
            evidence=(
                f"Medidas encontradas em tabelas de dados: "
                f"{', '.join(violations)}. Mova-as para tabelas dedicadas."
            ),
            confidence=1.0,
            source_file="model.bim",
        )

    return ValidationResult(
        rule_id="M01",
        status="ATENDE",
        evidence="Nenhuma medida encontrada em tabelas de dados.",
        confidence=1.0,
        source_file="model.bim",
    )


# ── M02 ──────────────────────────────────────────────────────────────────────

def validate_m02(model_bim: dict) -> ValidationResult:
    """M02 — Tabelas de medidas devem ser blank query."""
    tables = _get_tables(model_bim)
    violations: list[str] = []

    for table in tables:
        has_measures = bool(table.get("measures"))
        expr = _get_partition_expression(table).strip()
        if has_measures and expr and not _is_blank_query(expr):
            violations.append(table.get("name", "(sem nome)"))

    if violations:
        return ValidationResult(
            rule_id="M02",
            status="NAO_ATENDE",
            evidence=(
                f"Tabela(s) com medidas e fonte de dados real: "
                f"{', '.join(violations)}. Tabelas de medidas devem ser blank query."
            ),
            confidence=1.0,
            source_file="model.bim",
        )

    return ValidationResult(
        rule_id="M02",
        status="ATENDE",
        evidence="Todas as tabelas de medidas são blank query.",
        confidence=1.0,
        source_file="model.bim",
    )


# ── M03 ──────────────────────────────────────────────────────────────────────

def validate_m03(model_bim: dict) -> ValidationResult:
    """M03 — Sem colunas calculadas em DAX."""
    tables = _get_tables(model_bim)
    violations: list[str] = []

    for table in tables:
        table_name = table.get("name", "(sem nome)")
        for col in table.get("columns", []):
            if col.get("type") == "calculated":
                violations.append(f"{table_name}.{col.get('name', '?')}")

    if violations:
        return ValidationResult(
            rule_id="M03",
            status="NAO_ATENDE",
            evidence=(
                f"Coluna(s) calculada(s) em DAX: {', '.join(violations)}. "
                "Use PowerQuery (M) em vez de DAX para colunas."
            ),
            confidence=1.0,
            source_file="model.bim",
        )

    return ValidationResult(
        rule_id="M03",
        status="ATENDE",
        evidence="Nenhuma coluna calculada em DAX encontrada.",
        confidence=1.0,
        source_file="model.bim",
    )


# ── M04 ──────────────────────────────────────────────────────────────────────

def validate_m04(model_bim: dict) -> ValidationResult:
    """M04 — Sem tabelas calculadas em DAX."""
    tables = _get_tables(model_bim)
    violations: list[str] = []

    for table in tables:
        for partition in table.get("partitions", []):
            source = partition.get("source", {})
            if source.get("type") == "calculated":
                if not _is_measure_table(table):
                    violations.append(table.get("name", "(sem nome)"))
                    break

    if violations:
        return ValidationResult(
            rule_id="M04",
            status="NAO_ATENDE",
            evidence=(
                f"Tabela(s) calculada(s) em DAX: {', '.join(violations)}. "
                "Todas as tabelas devem ser carregadas via PowerQuery."
            ),
            confidence=1.0,
            source_file="model.bim",
        )

    return ValidationResult(
        rule_id="M04",
        status="ATENDE",
        evidence="Nenhuma tabela calculada em DAX encontrada.",
        confidence=1.0,
        source_file="model.bim",
    )