"""Validador de atualização incremental — I01."""
from __future__ import annotations
import re
from pbi_auditor.models import ValidationResult


_FACT_HIST_PATTERN = re.compile(r"(fact|fato|hist)", re.IGNORECASE)
_INCREMENTAL_ANNOTATIONS = re.compile(
    r"IncrementalGranularity|RangeStart|RangeEnd|RefreshPolicyArchivePeriod",
    re.IGNORECASE,
)


def _get_tables(model_bim: dict) -> list[dict]:
    return model_bim.get("model", {}).get("tables", [])


def _is_fact_or_hist(name: str) -> bool:
    return bool(_FACT_HIST_PATTERN.search(name))


def _is_measures_table(table: dict) -> bool:
    """
    Retorna True se a tabela é uma tabela de medidas (blank query).
    Tabelas de medidas não devem ser avaliadas por I01.
    """
    from pbi_auditor.validators.measures_validator import _is_blank_query, _get_partition_expression
    expr = _get_partition_expression(table)
    return _is_blank_query(expr) and bool(table.get("measures"))


def _has_incremental_config(table: dict) -> bool:
    """
    Verifica se a tabela tem configuração de atualização incremental.
    Critérios (qualquer um satisfaz):
      1. refreshPolicy definido na tabela (formato TMDL moderno).
      2. Annotation 'IncrementalGranularity' na tabela.
      3. Annotation de incremental em alguma partition.
    """
    # refreshPolicy direto na tabela (formato TMDL moderno)
    if table.get("refreshPolicy") is not None:
        return True

    # Annotations na tabela
    for annotation in table.get("annotations", []):
        if _INCREMENTAL_ANNOTATIONS.search(annotation.get("name", "")):
            return True

    # Annotations nas partitions
    for partition in table.get("partitions", []):
        for annotation in partition.get("annotations", []):
            if _INCREMENTAL_ANNOTATIONS.search(annotation.get("name", "")):
                return True

    return False


def validate_i01(model_bim: dict) -> ValidationResult:
    """I01 — Atualização incremental obrigatória em tabelas fato e históricas."""
    tables = _get_tables(model_bim)

    # Filtra tabelas fato/hist excluindo tabelas de medidas
    fact_tables = [
        t for t in tables
        if _is_fact_or_hist(t.get("name", ""))
        and not _is_measures_table(t)
    ]

    if not fact_tables:
        return ValidationResult(
            rule_id="I01",
            status="NA",
            evidence="Nenhuma tabela fato ou histórica encontrada.",
            confidence=1.0,
            source_file="model.bim",
        )

    violations: list[str] = [
        t["name"] for t in fact_tables if not _has_incremental_config(t)
    ]

    if violations:
        return ValidationResult(
            rule_id="I01",
            status="NAO_ATENDE",
            evidence=(
                f"Atualização incremental não configurada em: "
                f"{', '.join(violations)}."
            ),
            confidence=1.0,
            source_file="model.bim",
        )

    return ValidationResult(
        rule_id="I01",
        status="ATENDE",
        evidence="Atualização incremental configurada em todas as tabelas fato/históricas.",
        confidence=1.0,
        source_file="model.bim",
    )