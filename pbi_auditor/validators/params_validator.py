"""Validador de parâmetros Power BI — P01, P02, P03, P04, P05."""
from __future__ import annotations
import re
from pbi_auditor.models import ValidationResult


# Valores esperados (fonte: checklist.yaml)
_EXPECTED_SERVER = "CorporateSqlServer"
_EXPECTED_DATABASE = "CorporateDatabase"
_PERIOD_PARAMS = {"PeriodMonths", "PeriodYears"}
_RANGE_PARAMS = {"RangeStart", "RangeEnd"}


def _get_expressions(model_bim: dict) -> dict[str, str]:
    """Retorna {name: expression} de todas as expressions do model.bim."""
    return {
        expr.get("name", ""): expr.get("expression", "")
        for expr in model_bim.get("model", {}).get("expressions", [])
    }


def _expression_contains(expression: str, value: str) -> bool:
    """Verifica se a expressão M contém o valor esperado (case-insensitive)."""
    return bool(re.search(re.escape(value), expression, re.IGNORECASE))


def _has_fact_or_historical_table(model_bim: dict) -> bool:
    """
    Heurística: tabela fato/histórica identificada por nome contendo
    'fact', 'fato', 'hist' ou 'historical' (case-insensitive).
    """
    tables = model_bim.get("model", {}).get("tables", [])
    pattern = re.compile(r"(fact|fato|hist)", re.IGNORECASE)
    return any(pattern.search(t.get("name", "")) for t in tables)


# ── P01 ──────────────────────────────────────────────────────────────────────

def validate_p01(model_bim: dict) -> ValidationResult:
    """P01 — Parâmetro Server deve apontar para 'CorporateSqlServer'."""
    expressions = _get_expressions(model_bim)
    server_expr = expressions.get("Server", "")

    if not server_expr:
        return ValidationResult(
            rule_id="P01",
            status="NAO_ATENDE",
            evidence="Parâmetro 'Server' não encontrado em model.expressions.",
            confidence=1.0,
            source_file="model.bim",
        )

    if _expression_contains(server_expr, _EXPECTED_SERVER):
        return ValidationResult(
            rule_id="P01",
            status="ATENDE",
            evidence=f"Server = {server_expr.strip()}",
            confidence=1.0,
            source_file="model.bim",
        )

    return ValidationResult(
        rule_id="P01",
        status="NAO_ATENDE",
        evidence=f"Valor encontrado: {server_expr.strip()!r} — esperado: '{_EXPECTED_SERVER}'.",
        confidence=1.0,
        source_file="model.bim",
    )


# ── P02 ──────────────────────────────────────────────────────────────────────

def validate_p02(model_bim: dict) -> ValidationResult:
    """P02 — Parâmetro Database deve apontar para 'CorporateDatabase'."""
    expressions = _get_expressions(model_bim)
    db_expr = expressions.get("Database", "")

    if not db_expr:
        return ValidationResult(
            rule_id="P02",
            status="NAO_ATENDE",
            evidence="Parâmetro 'Database' não encontrado em model.expressions.",
            confidence=1.0,
            source_file="model.bim",
        )

    if _expression_contains(db_expr, _EXPECTED_DATABASE):
        return ValidationResult(
            rule_id="P02",
            status="ATENDE",
            evidence=f"Database = {db_expr.strip()}",
            confidence=1.0,
            source_file="model.bim",
        )

    return ValidationResult(
        rule_id="P02",
        status="NAO_ATENDE",
        evidence=f"Valor encontrado: {db_expr.strip()!r} — esperado: '{_EXPECTED_DATABASE}'.",
        confidence=1.0,
        source_file="model.bim",
    )


# ── P03 ──────────────────────────────────────────────────────────────────────

def validate_p03(model_bim: dict) -> ValidationResult:
    """P03 — PeriodMonths ou PeriodYears deve existir com valor numérico."""
    expressions = _get_expressions(model_bim)
    found: dict[str, str] = {
        name: expr
        for name, expr in expressions.items()
        if name in _PERIOD_PARAMS
    }

    if not found:
        return ValidationResult(
            rule_id="P03",
            status="NAO_ATENDE",
            evidence=(
                "Nenhum parâmetro de período encontrado. "
                "Esperado: 'PeriodMonths' ou 'PeriodYears'."
            ),
            confidence=1.0,
            source_file="model.bim",
        )

    # Verifica se o valor da expressão é numérico
    non_numeric: list[str] = []
    for name, expr in found.items():
        cleaned = expr.strip()
        if not re.fullmatch(r"\d+", cleaned):
            non_numeric.append(f"{name}={cleaned!r}")

    if non_numeric:
        return ValidationResult(
            rule_id="P03",
            status="NAO_ATENDE",
            evidence=f"Parâmetro(s) com valor não numérico: {', '.join(non_numeric)}.",
            confidence=1.0,
            source_file="model.bim",
        )

    summary = ", ".join(f"{n}={v.strip()}" for n, v in found.items())
    return ValidationResult(
        rule_id="P03",
        status="ATENDE",
        evidence=f"Parâmetro(s) de período encontrado(s): {summary}.",
        confidence=1.0,
        source_file="model.bim",
    )


# ── P04 ──────────────────────────────────────────────────────────────────────

def validate_p04(model_bim: dict) -> ValidationResult:
    """
    P04 — RangeStart e RangeEnd:
      - obrigatórios se o modelo contiver tabelas fato ou históricas.
      - não devem existir se o modelo não contiver tabelas fato ou históricas.
    """
    expressions = _get_expressions(model_bim)
    has_fact = _has_fact_or_historical_table(model_bim)
    found_range = {name for name in expressions if name in _RANGE_PARAMS}
    missing_range = _RANGE_PARAMS - found_range

    if has_fact and missing_range:
        return ValidationResult(
            rule_id="P04",
            status="NAO_ATENDE",
            evidence=(
                f"Tabela fato/histórica detectada mas parâmetro(s) ausente(s): "
                f"{', '.join(sorted(missing_range))}."
            ),
            confidence=1.0,
            source_file="model.bim",
        )

    if not has_fact and found_range:
        return ValidationResult(
            rule_id="P04",
            status="NAO_ATENDE",
            evidence=(
                f"Parâmetro(s) {', '.join(sorted(found_range))} presentes mas "
                f"nenhuma tabela fato/histórica encontrada — atualização incremental "
                f"não deve ser configurada para este relatório."
            ),
            confidence=1.0,
            source_file="model.bim",
        )

    if not has_fact and not found_range:
        return ValidationResult(
            rule_id="P04",
            status="NA",
            evidence="Sem tabelas fato/históricas — parâmetros de range não aplicáveis.",
            confidence=1.0,
            source_file="model.bim",
        )

    return ValidationResult(
        rule_id="P04",
        status="ATENDE",
        evidence="RangeStart e RangeEnd presentes com tabela fato/histórica detectada.",
        confidence=1.0,
        source_file="model.bim",
    )