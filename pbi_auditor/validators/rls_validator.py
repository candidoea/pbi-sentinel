"""Validador de RLS — R01, R02, R03."""
from __future__ import annotations
import re
from pbi_auditor.models import ValidationResult

def _get_partitions_expressions(model_bim: dict) -> list[str]:
    """Retorna todas as expressões M de todas as partitions de todas as tabelas."""
    expressions: list[str] = []
    for table in model_bim.get("model", {}).get("tables", []):
        for partition in table.get("partitions", []):
            source = partition.get("source", {})
            expr = source.get("expression", "")
            if isinstance(expr, list):
                expr = "\n".join(expr)
            if expr:
                expressions.append(expr)
    return expressions


def _get_roles(model_bim: dict) -> list[dict]:
    return model_bim.get("model", {}).get("roles", [])


# ── R01 ──────────────────────────────────────────────────────────────────────

def validate_r01(model_bim: dict) -> ValidationResult:
    """R01 — DF - RlsUserRoles deve ser importado em alguma partition."""
    expressions = _get_partitions_expressions(model_bim)

    for expr in expressions:
        if re.search(r"RlsUserRoles", expr, re.IGNORECASE):
            return ValidationResult(
                rule_id="R01",
                status="ATENDE",
                evidence="Referência a 'RlsUserRoles' encontrada em partition do modelo.",
                confidence=1.0,
                source_file="model.bim",
            )

    return ValidationResult(
        rule_id="R01",
        status="NAO_ATENDE",
        evidence=(
            "Nenhuma partition referencia 'RlsUserRoles'. "
            "O dataflow DF - RlsUserRoles deve ser importado."
        ),
        confidence=1.0,
        source_file="model.bim",
    )


# ── R02 ──────────────────────────────────────────────────────────────────────

def validate_r02(model_bim: dict) -> ValidationResult:
    """R02 — Pelo menos uma role RLS deve existir no modelo."""
    roles = _get_roles(model_bim)

    if not roles:
        return ValidationResult(
            rule_id="R02",
            status="NAO_ATENDE",
            evidence="Nenhuma role RLS definida em model.roles.",
            confidence=1.0,
            source_file="model.bim",
        )

    role_names = [r.get("name", "(sem nome)") for r in roles]
    return ValidationResult(
        rule_id="R02",
        status="ATENDE",
        evidence=f"Role(s) encontrada(s): {', '.join(role_names)}.",
        confidence=1.0,
        source_file="model.bim",
    )


# ── R03 ──────────────────────────────────────────────────────────────────────

def validate_r03(model_bim: dict) -> ValidationResult:
    """
    R03 — FilterExpression de RLS deve filtrar pelo usuário autenticado.
    Aceita dois padrões:
      - USERNAME() — padrão genérico
      - [login_id] — padrão Acme (coluna que recebe o login do usuário via RlsUserRoles)
    """
    roles = _get_roles(model_bim)

    if not roles:
        return ValidationResult(
            rule_id="R03",
            status="NAO_ATENDE",
            evidence="Nenhuma role encontrada — filterExpression não pode ser verificado.",
            confidence=1.0,
            source_file="model.bim",
        )

    username_pattern = re.compile(
        r"USERNAME\s*\(\s*\)|\[login_id\]",
        re.IGNORECASE,
    )
    found = False

    for role in roles:
        for perm in role.get("tablePermissions", []):
            if username_pattern.search(perm.get("filterExpression", "")):
                found = True
                break
        if found:
            break

    if found:
        return ValidationResult(
            rule_id="R03",
            status="ATENDE",
            evidence="Filtro de usuário autenticado encontrado em filterExpression.",
            confidence=1.0,
            source_file="model.bim",
        )

    return ValidationResult(
        rule_id="R03",
        status="NAO_ATENDE",
        evidence=(
            "Nenhum filterExpression contém USERNAME() ou [login_id]. "
            "A regra RLS deve filtrar pelo usuário autenticado."
        ),
        confidence=1.0,
        source_file="model.bim",
    )