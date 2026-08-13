"""Validador de Dataflows — D01, D02, D03, D04."""
from __future__ import annotations
import re
from pbi_auditor.models import ValidationResult


_DATAFLOW_PATTERN = re.compile(r"PowerPlatform\.Dataflows", re.IGNORECASE)
_SQL_PATTERN = re.compile(r"Sql\.Database|Value\.NativeQuery", re.IGNORECASE)
_CORP_DATE_PATTERN = re.compile(r"dimCompanyDate", re.IGNORECASE)
_DATE_TABLE_ANNOTATION = re.compile(
    r"__PBI_TemporalBaseColumn|isDateTable", re.IGNORECASE
)


def _get_all_partitions(model_bim: dict) -> list[tuple[str, str]]:
    """Retorna (table_name, expression) para todas as partitions."""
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


def _get_tables(model_bim: dict) -> list[dict]:
    return model_bim.get("model", {}).get("tables", [])


def _is_dim_table(name: str) -> bool:
    """Heurística: tabela de dimensão identificada pelo prefixo 'dim'."""
    return name.lower().startswith("dim")


# ── D01 ──────────────────────────────────────────────────────────────────────

def validate_d01(model_bim: dict) -> ValidationResult:
    """
    D01 — Dimensões corporativas devem vir de Dataflows.
    Tabelas com prefixo 'dim' não devem usar Sql.Database diretamente.
    """
    partitions = _get_all_partitions(model_bim)
    violations: list[str] = []

    for name, expr in partitions:
        if _is_dim_table(name) and _SQL_PATTERN.search(expr):
            violations.append(name)

    if violations:
        return ValidationResult(
            rule_id="D01",
            status="NAO_ATENDE",
            evidence=(
                f"Dimensão(ões) carregada(s) via SQL direto em vez de Dataflow: "
                f"{', '.join(violations)}."
            ),
            confidence=1.0,
            source_file="model.bim",
        )

    return ValidationResult(
        rule_id="D01",
        status="ATENDE",
        evidence="Nenhuma dimensão carregada via SQL direto.",
        confidence=1.0,
        source_file="model.bim",
    )


# ── D02 ──────────────────────────────────────────────────────────────────────

def validate_d02(model_bim: dict) -> ValidationResult:
    """
    D02 — Sem mescla Dataflow + SQL na mesma partition.
    Uma partition não pode referenciar tanto PowerPlatform.Dataflows quanto Sql.Database.
    """
    partitions = _get_all_partitions(model_bim)
    violations: list[str] = []

    for name, expr in partitions:
        if _DATAFLOW_PATTERN.search(expr) and _SQL_PATTERN.search(expr):
            violations.append(name)

    if violations:
        return ValidationResult(
            rule_id="D02",
            status="NAO_ATENDE",
            evidence=(
                f"Mescla Dataflow + SQL detectada na mesma partition em: "
                f"{', '.join(violations)}."
            ),
            confidence=1.0,
            source_file="model.bim",
        )

    return ValidationResult(
        rule_id="D02",
        status="ATENDE",
        evidence="Nenhuma partition mistura Dataflow e SQL.",
        confidence=1.0,
        source_file="model.bim",
    )


# ── D03 ──────────────────────────────────────────────────────────────────────

def validate_d03(model_bim: dict) -> ValidationResult:
    """
    D03 — Dimensão de data deve referenciar dimCompanyDate do dataflow corporativo.
    Verifica tanto nas expressões M das partitions quanto nos nomes das tabelas.
    """
    partitions = _get_all_partitions(model_bim)

    # Verifica nas expressões M
    for name, expr in partitions:
        if _CORP_DATE_PATTERN.search(expr):
            return ValidationResult(
                rule_id="D03",
                status="ATENDE",
                evidence=f"Referência a dimCompanyDate encontrada na tabela '{name}'.",
                confidence=1.0,
                source_file="model.bim",
            )

    # Verifica nos nomes das tabelas (formato TMDL — tabela já carregada)
    tables = _get_tables(model_bim)
    for table in tables:
        if _CORP_DATE_PATTERN.search(table.get("name", "")):
            return ValidationResult(
                rule_id="D03",
                status="ATENDE",
                evidence=f"Tabela '{table.get('name')}' encontrada no modelo.",
                confidence=1.0,
                source_file="model.bim",
            )

    return ValidationResult(
        rule_id="D03",
        status="NAO_ATENDE",
        evidence=(
            "Nenhuma partition ou tabela referencia dimCompanyDate. "
            "A dimensão de data deve vir do dataflow corporativo."
        ),
        confidence=1.0,
        source_file="model.bim",
    )

# ── D04 ──────────────────────────────────────────────────────────────────────

def validate_d04(model_bim: dict) -> ValidationResult:
    """
    D04 — Dimensão de data deve estar marcada como tabela de datas.
    Verifica annotation '__PBI_TemporalBaseColumn' ou propriedade 'isDateTable'.
    """
    tables = _get_tables(model_bim)

    for table in tables:
        name = table.get("name", "")
        if not _CORP_DATE_PATTERN.search(name):
            continue

        # Verifica isDateTable direto na tabela
        if table.get("isDateTable"):
            return ValidationResult(
                rule_id="D04",
                status="ATENDE",
                evidence=f"Tabela '{name}' marcada como tabela de datas (isDateTable).",
                confidence=1.0,
                source_file="model.bim",
            )

        # Verifica annotations
        for annotation in table.get("annotations", []):
            if _DATE_TABLE_ANNOTATION.search(annotation.get("name", "")):
                return ValidationResult(
                    rule_id="D04",
                    status="ATENDE",
                    evidence=(
                        f"Tabela '{name}' marcada como tabela de datas "
                        f"via annotation '{annotation.get('name')}'."
                    ),
                    confidence=1.0,
                    source_file="model.bim",
                )

    return ValidationResult(
        rule_id="D04",
        status="NAO_ATENDE",
        evidence=(
            "Nenhuma tabela dimCompanyDate marcada como tabela de datas. "
            "Configure isDateTable ou a annotation '__PBI_TemporalBaseColumn'."
        ),
        confidence=1.0,
        source_file="model.bim",
    )