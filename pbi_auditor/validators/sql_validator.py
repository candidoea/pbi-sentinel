"""Validador de consultas SQL — S01, S02, S03, S04, S05, S06."""
from __future__ import annotations
import re
from pbi_auditor.models import ValidationResult


def _get_all_expressions(model_bim: dict) -> list[tuple[str, str]]:
    """
    Retorna lista de (table_name, expression) para todas as partitions.
    Expressões em formato lista são unidas em string.
    """
    result: list[tuple[str, str]] = []
    for table in model_bim.get("model", {}).get("tables", []):
        name = table.get("name", "(sem nome)")
        for partition in table.get("partitions", []):
            source = partition.get("source", {})
            expr = source.get("expression", "")
            if isinstance(expr, list):
                expr = "\n".join(expr)
            if expr:
                result.append((name, expr))
    return result


def _get_sql_expressions(model_bim: dict) -> list[tuple[str, str]]:
    """
    Filtra partitions com SQL nativo E sourceExpression de refreshPolicy.
    """
    sql_pattern = re.compile(r"(Sql\.Database|Value\.NativeQuery)", re.IGNORECASE)
    results: list[tuple[str, str]] = []

    for table in model_bim.get("model", {}).get("tables", []):
        name = table.get("name", "(sem nome)")

        # Partitions normais
        for partition in table.get("partitions", []):
            source = partition.get("source", {})
            expr = source.get("expression", "")
            if isinstance(expr, list):
                expr = "\n".join(expr)
            if expr and sql_pattern.search(expr):
                results.append((name, expr))


        # refreshPolicy.sourceExpression (formato TMDL moderno)
        refresh_policy = table.get("refreshPolicy") or {}
        source_expr = refresh_policy.get("sourceExpression", "")
        if isinstance(source_expr, list):
            source_expr = "\n".join(source_expr)
        if source_expr and sql_pattern.search(source_expr):
            results.append((f"{name}[refreshPolicy]", source_expr))

    return results

def _get_storage_modes(model_bim: dict) -> list[tuple[str, str]]:
    """Retorna lista de (table_name, mode) para todas as partitions com mode definido."""
    result: list[tuple[str, str]] = []
    for table in model_bim.get("model", {}).get("tables", []):
        name = table.get("name", "(sem nome)")
        for partition in table.get("partitions", []):
            mode = partition.get("mode", "")
            if mode:
                result.append((name, mode))
    return result


# ── S01 ──────────────────────────────────────────────────────────────────────

def validate_s01(model_bim: dict) -> ValidationResult:
    """S01 — SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED no início do SQL."""
    sql_expressions = _get_sql_expressions(model_bim)

    if not sql_expressions:
        return ValidationResult(
            rule_id="S01",
            status="NA",
            evidence="Nenhuma consulta SQL nativa encontrada no modelo.",
            confidence=1.0,
            source_file="model.bim",
        )

    pattern = re.compile(
        r"SET\s+TRANSACTION\s+ISOLATION\s+LEVEL\s+READ\s+UNCOMMITTED",
        re.IGNORECASE,
    )
    violations: list[str] = [
        name for name, expr in sql_expressions if not pattern.search(expr)
    ]

    if violations:
        return ValidationResult(
            rule_id="S01",
            status="NAO_ATENDE",
            evidence=(
                f"SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED ausente em: "
                f"{', '.join(violations)}."
            ),
            confidence=1.0,
            source_file="model.bim",
        )

    return ValidationResult(
        rule_id="S01",
        status="ATENDE",
        evidence="SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED presente em todas as consultas SQL.",
        confidence=1.0,
        source_file="model.bim",
    )


# ── S02 ──────────────────────────────────────────────────────────────────────

def validate_s02(model_bim: dict) -> ValidationResult:
    """S02 — MultiSubnetFailover=true deve estar presente nas conexões SQL."""
    sql_expressions = _get_sql_expressions(model_bim)

    if not sql_expressions:
        return ValidationResult(
            rule_id="S02",
            status="NA",
            evidence="Nenhuma consulta SQL nativa encontrada no modelo.",
            confidence=1.0,
            source_file="model.bim",
        )

    pattern = re.compile(r"MultiSubnetFailover\s*=\s*true", re.IGNORECASE)
    violations: list[str] = [
        name for name, expr in sql_expressions if not pattern.search(expr)
    ]

    if violations:
        return ValidationResult(
            rule_id="S02",
            status="NAO_ATENDE",
            evidence=f"MultiSubnetFailover=true ausente em: {', '.join(violations)}.",
            confidence=1.0,
            source_file="model.bim",
        )

    return ValidationResult(
        rule_id="S02",
        status="ATENDE",
        evidence="MultiSubnetFailover=true presente em todas as conexões SQL.",
        confidence=1.0,
        source_file="model.bim",
    )


# ── S03 ──────────────────────────────────────────────────────────────────────

def validate_s03(model_bim: dict) -> ValidationResult:
    """S03 — CreateNavigationProperties=false deve estar presente nas consultas MSSQL."""
    sql_expressions = _get_sql_expressions(model_bim)

    if not sql_expressions:
        return ValidationResult(
            rule_id="S03",
            status="NA",
            evidence="Nenhuma consulta SQL nativa encontrada no modelo.",
            confidence=1.0,
            source_file="model.bim",
        )

    pattern = re.compile(r"CreateNavigationProperties\s*=\s*false", re.IGNORECASE)
    violations: list[str] = [
        name for name, expr in sql_expressions if not pattern.search(expr)
    ]

    if violations:
        return ValidationResult(
            rule_id="S03",
            status="NAO_ATENDE",
            evidence=f"CreateNavigationProperties=false ausente em: {', '.join(violations)}.",
            confidence=1.0,
            source_file="model.bim",
        )

    return ValidationResult(
        rule_id="S03",
        status="ATENDE",
        evidence="CreateNavigationProperties=false presente em todas as consultas SQL.",
        confidence=1.0,
        source_file="model.bim",
    )


# ── S04 ──────────────────────────────────────────────────────────────────────

def validate_s04(model_bim: dict) -> ValidationResult:
    """S04 — SQL não deve conter CTE, tabelas temporárias ou procedures."""
    sql_expressions = _get_sql_expressions(model_bim)

    if not sql_expressions:
        return ValidationResult(
            rule_id="S04",
            status="NA",
            evidence="Nenhuma consulta SQL nativa encontrada no modelo.",
            confidence=1.0,
            source_file="model.bim",
        )

    pattern = re.compile(
        r"(\bWITH\s+\w+\s+AS\s*\(|#[A-Z_]\w*|\bEXEC\s|\bEXECUTE\s|\bCREATE\s+TABLE)",
        re.IGNORECASE,
    )
    violations: list[str] = [
        name for name, expr in sql_expressions if pattern.search(expr)
    ]

    if violations:
        return ValidationResult(
            rule_id="S04",
            status="NAO_ATENDE",
            evidence=(
                f"Uso de CTE, tabela temporária ou procedure detectado em: "
                f"{', '.join(violations)}."
            ),
            confidence=1.0,
            source_file="model.bim",
        )

    return ValidationResult(
        rule_id="S04",
        status="ATENDE",
        evidence="Nenhuma CTE, tabela temporária ou procedure encontrada nas consultas SQL.",
        confidence=1.0,
        source_file="model.bim",
    )


# ── S05 ──────────────────────────────────────────────────────────────────────

def validate_s05(model_bim: dict) -> ValidationResult:
    """S05 — Nenhuma tabela deve usar DirectQuery como modo de armazenamento."""
    modes = _get_storage_modes(model_bim)

    violations: list[str] = [
        name for name, mode in modes if mode.lower() == "directquery"
    ]

    if violations:
        return ValidationResult(
            rule_id="S05",
            status="NAO_ATENDE",
            evidence=f"Tabela(s) em DirectQuery: {', '.join(violations)}.",
            confidence=1.0,
            source_file="model.bim",
        )

    return ValidationResult(
        rule_id="S05",
        status="ATENDE",
        evidence="Nenhuma tabela utiliza DirectQuery.",
        confidence=1.0,
        source_file="model.bim",
    )


# ── S06 ──────────────────────────────────────────────────────────────────────

def validate_s06(model_bim: dict) -> ValidationResult:
    """
    S06 — RangeStart e RangeEnd devem ser usados com >= e < nas consultas.
    Aceita dois padrões:
      - SQL direto: campo >= RangeStart AND campo < RangeEnd
      - M com DateTime.ToText: DateTime.ToText(RangeStart, ...) e DateTime.ToText(RangeEnd, ...)
    """
    sql_expressions = _get_sql_expressions(model_bim)

    if not sql_expressions:
        return ValidationResult(
            rule_id="S06",
            status="NA",
            evidence="Nenhuma consulta SQL nativa encontrada no modelo.",
            confidence=1.0,
            source_file="model.bim",
        )

    range_pattern = re.compile(r"RangeStart|RangeEnd", re.IGNORECASE)
    range_expressions = [
        (name, expr) for name, expr in sql_expressions if range_pattern.search(expr)
    ]

    if not range_expressions:
        return ValidationResult(
            rule_id="S06",
            status="NA",
            evidence="Nenhuma consulta SQL referencia RangeStart ou RangeEnd.",
            confidence=1.0,
            source_file="model.bim",
        )

    # Padrão 1: SQL direto >= RangeStart e < RangeEnd
    sql_start = re.compile(r">=\s*[\"']?\s*&?\s*RangeStart", re.IGNORECASE)
    sql_end = re.compile(r"<\s*[\"']?\s*&?\s*RangeEnd", re.IGNORECASE)

    # Padrão 2: M com DateTime.ToText(RangeStart/RangeEnd)
    m_start = re.compile(r"DateTime\.ToText\s*\(\s*RangeStart", re.IGNORECASE)
    m_end = re.compile(r"DateTime\.ToText\s*\(\s*RangeEnd", re.IGNORECASE)

    violations: list[str] = []
    for name, expr in range_expressions:
        has_start = sql_start.search(expr) or m_start.search(expr)
        has_end = sql_end.search(expr) or m_end.search(expr)
        if not has_start or not has_end:
            violations.append(name)

    if violations:
        return ValidationResult(
            rule_id="S06",
            status="NAO_ATENDE",
            evidence=(
                f"RangeStart/RangeEnd sem operadores >= e < corretos em: "
                f"{', '.join(violations)}."
            ),
            confidence=1.0,
            source_file="model.bim",
        )

    return ValidationResult(
        rule_id="S06",
        status="ATENDE",
        evidence="RangeStart e RangeEnd utilizados corretamente em todas as consultas.",
        confidence=1.0,
        source_file="model.bim",
    )