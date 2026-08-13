"""
Validador D05 — Integridade referencial via SQL Server.

Para cada relacionamento declarado no model.bim onde ambas as tabelas
têm SQL direto, executa query de missing keys equivalente ao DAX Studio.

Schemas permitidos: dbo, DataMart, Auxiliar.
Tabelas via Dataflow são ignoradas.

Ativado apenas com --check-data.
"""
from __future__ import annotations
import re
from pbi_auditor.models import ValidationResult

# Schemas bloqueados — Stage e Histórico não são permitidos em produção
# Qualquer outro schema é aceito desde que o padrão [banco].[schema].[tabela] esteja presente
_BLOCKED_SCHEMAS = {"Stage", "Histórico", "Historico"}

# Regex para extrair [banco].[schema].[tabela] do SQL na expressão M
_SQL_TABLE_PATTERN = re.compile(
    r'FROM\s+\[([^\]]+)\]\.\[([^\]]+)\]\.\[([^\]]+)\]',
    re.IGNORECASE,
)

# Regex para detectar se a partition tem SQL direto (não Dataflow)
_SQL_DIRECT_PATTERN = re.compile(
    r'Sql\.Database|Value\.NativeQuery',
    re.IGNORECASE,
)


def _get_partition_expr(table: dict) -> str:
    """
    Retorna a expressão M da tabela.
    Prefere partitions não-refreshPolicy. Se todas forem refreshPolicy
    (caso TMDL com sourceExpression como única partition), usa a primeira.
    """
    fallback = ""
    for part in table.get("partitions", []):
        src = part.get("source", {})
        expr = src.get("expression", "")
        if isinstance(expr, list):
            expr = "\n".join(expr)
        if part.get("_from_refresh_policy"):
            if not fallback and expr:
                fallback = expr
            continue
        if expr:
            return expr
    return fallback


def _is_sql_direct(expr: str) -> bool:
    """Retorna True se a partition usa SQL direto (não Dataflow)."""
    return bool(_SQL_DIRECT_PATTERN.search(expr))


def _extract_sql_table(expr: str) -> tuple[str, str, str] | None:
    """
    Extrai (banco, schema, tabela) da expressão M.
    Retorna None se não encontrar o padrão [banco].[schema].[tabela].
    """
    match = _SQL_TABLE_PATTERN.search(expr)
    if match:
        return match.group(1), match.group(2), match.group(3)
    return None


def validate_d05(
    model_bim: dict,
    server: str,
    check_data: bool = False,
) -> list[ValidationResult]:
    """
    D05 — Integridade referencial dos relacionamentos via SQL Server.

    Retorna lista de ValidationResult — um por relacionamento com problema,
    mais um resultado global se tudo estiver correto.

    Se check_data=False, retorna resultado NA com instrução de uso.
    """
    if not check_data:
        return [ValidationResult(
            rule_id="D05",
            status="NA",
            evidence="Validação de integridade referencial não executada. Use --check-data para ativar.",
            confidence=1.0,
            source_file="model.bim",
        )]

    relationships = model_bim.get("model", {}).get("relationships", [])
    tables = {t["name"]: t for t in model_bim.get("model", {}).get("tables", [])}

    if not relationships:
        return [ValidationResult(
            rule_id="D05",
            status="NA",
            evidence="Nenhum relacionamento encontrado no modelo.",
            confidence=1.0,
            source_file="model.bim",
        )]

    # ── Importação lazy — só quando --check-data ──────────────────────────────
    try:
        from pbi_auditor.db_connection import DatabaseConnection
    except ImportError:
        return [ValidationResult(
            rule_id="D05",
            status="ERRO",
            evidence="pyodbc ou sqlalchemy não instalados. Execute: pip install pyodbc sqlalchemy.",
            confidence=1.0,
            source_file="model.bim",
        )]

    # ── Teste de conexão ──────────────────────────────────────────────────────
    # Usa o banco principal do projeto (CorporateDatabase) apenas para testar conectividade.
    # As queries reais usam o banco específico de cada tabela ([banco].[schema].[tabela]).
    database = _extract_default_database(model_bim)
    try:
        conn = DatabaseConnection(server, database)
        if not conn.test_connection():
            return [ValidationResult(
                rule_id="D05",
                status="ERRO",
                evidence=f"Não foi possível conectar ao servidor '{server}'. Verifique conectividade e credenciais Windows.",
                confidence=1.0,
                source_file="model.bim",
            )]
    except Exception as e:
        return [ValidationResult(
            rule_id="D05",
            status="ERRO",
            evidence=f"Erro ao conectar ao servidor '{server}': {e}",
            confidence=1.0,
            source_file="model.bim",
        )]

    results: list[ValidationResult] = []
    schema_violations: list[str] = []
    missing_key_results: list[dict] = []

    for rel in relationships:
        from_table_name = rel.get("fromTable", "")
        from_col = rel.get("fromColumn", "")
        to_table_name = rel.get("toTable", "")
        to_col = rel.get("toColumn", "")

        from_table = tables.get(from_table_name, {})
        to_table = tables.get(to_table_name, {})

        from_expr = _get_partition_expr(from_table)
        to_expr = _get_partition_expr(to_table)

        from_is_sql = _is_sql_direct(from_expr)
        to_is_sql = _is_sql_direct(to_expr)

        # Pula relacionamentos onde nenhuma das tabelas tem SQL direto
        if not from_is_sql and not to_is_sql:
            continue

        # ── Validação de schema ───────────────────────────────────────────────
        for role, expr, tname in [
            ("FK", from_expr, from_table_name),
            ("PK", to_expr, to_table_name),
        ]:
            if not _is_sql_direct(expr):
                continue
            parsed = _extract_sql_table(expr)
            if parsed is None:
                schema_violations.append(
                    f"{tname}: padrão [banco].[schema].[tabela] não encontrado na expressão M"
                )
                continue
            _, schema, _ = parsed
            if schema in _BLOCKED_SCHEMAS:
                schema_violations.append(
                    f"{tname}: schema '[{schema}]' não permitido em produção"
                )

        # Pula missing keys se qualquer tabela tem schema inválido
        if schema_violations:
            continue

        # Pula se a tabela FK não tem SQL direto (não conseguimos consultar)
        if not from_is_sql:
            continue

        from_parsed = _extract_sql_table(from_expr)
        if from_parsed is None:
            continue

        from_banco, from_schema, from_sql_table = from_parsed

        # ── Query de missing keys ─────────────────────────────────────────────
        # Para dimensões via Dataflow (sem SQL direto), usa apenas o nome da
        # coluna como referência — o DAX Studio faz o mesmo.
        # Para dimensões com SQL direto, usa [banco].[schema].[tabela].
        if to_is_sql:
            to_parsed = _extract_sql_table(to_expr)
            if to_parsed is None:
                continue
            to_banco, to_schema, to_sql_table = to_parsed
            subquery = f"SELECT [{to_col}] FROM [{to_banco}].[{to_schema}].[{to_sql_table}]"
        else:
            # Dimensão via Dataflow — não temos acesso SQL direto.
            # Reporta como não verificável.
            missing_key_results.append({
                "from_table": from_table_name,
                "from_col": from_col,
                "to_table": to_table_name,
                "to_col": to_col,
                "status": "skipped",
                "reason": "dimensão via Dataflow — não verificável via SQL",
            })
            continue

        query = f"""
            SELECT
                COUNT(DISTINCT [{from_col}]) AS missing_keys,
                COUNT(*) AS invalid_rows
            FROM [{from_banco}].[{from_schema}].[{from_sql_table}] f
            WHERE [{from_col}] IS NOT NULL
              AND [{from_col}] NOT IN (
                  {subquery}
              )
        """

        try:
            rows = conn.get_data(query.strip())
            if rows:
                missing_keys = rows[0][0] or 0
                invalid_rows = rows[0][1] or 0
                missing_key_results.append({
                    "from_table": from_table_name,
                    "from_col": from_col,
                    "to_table": to_table_name,
                    "to_col": to_col,
                    "status": "ok" if missing_keys == 0 else "fail",
                    "missing_keys": missing_keys,
                    "invalid_rows": invalid_rows,
                })
        except Exception as e:
            missing_key_results.append({
                "from_table": from_table_name,
                "from_col": from_col,
                "to_table": to_table_name,
                "to_col": to_col,
                "status": "error",
                "reason": str(e),
            })

    conn.close()

    # ── Schema violations — BLOCKER ───────────────────────────────────────────
    if schema_violations:
        # Deduplica mantendo ordem
        seen = set()
        unique_violations = [v for v in schema_violations if not (v in seen or seen.add(v))]
        results.append(ValidationResult(
            rule_id="D05",
            status="NAO_ATENDE",
            evidence=(
                f"Schema(s) bloqueado(s) detectado(s): "
                f"{'; '.join(unique_violations)}. "
                "Schemas bloqueados: Stage, Histórico. "
                "O padrão obrigatório é [banco].[schema].[tabela]."
            ),
            confidence=1.0,
            source_file="model.bim",
            _extra={"schema_violations": unique_violations},
        ))
        return results

    # ── Missing keys ──────────────────────────────────────────────────────────
    failures = [r for r in missing_key_results if r.get("status") == "fail"]
    errors = [r for r in missing_key_results if r.get("status") == "error"]
    skipped = [r for r in missing_key_results if r.get("status") == "skipped"]
    ok = [r for r in missing_key_results if r.get("status") == "ok"]

    if failures:
        detail = "; ".join(
            f"{r['from_table']}[{r['from_col']}] → {r['to_table']}[{r['to_col']}]: "
            f"{r['missing_keys']} missing keys, {r['invalid_rows']} invalid rows"
            for r in failures
        )
        results.append(ValidationResult(
            rule_id="D05",
            status="NAO_ATENDE",
            evidence=(
                f"{len(failures)} relacionamento(s) com missing keys: {detail}."
            ),
            confidence=1.0,
            source_file="model.bim",
            _extra={"missing_key_results": missing_key_results},
        ))
    elif errors:
        detail = "; ".join(
            f"{r['from_table']}[{r['from_col']}]: {r['reason']}"
            for r in errors
        )
        results.append(ValidationResult(
            rule_id="D05",
            status="AVISO",
            evidence=f"Erro ao executar {len(errors)} query(ies) de integridade: {detail}.",
            confidence=0.5,
            source_file="model.bim",
            _extra={"missing_key_results": missing_key_results},
        ))
    else:
        note = f" ({len(skipped)} relacionamento(s) via Dataflow não verificado(s))" if skipped else ""
        results.append(ValidationResult(
            rule_id="D05",
            status="ATENDE",
            evidence=(
                f"Nenhum missing key detectado em {len(ok)} relacionamento(s) verificado(s){note}."
            ),
            confidence=1.0,
            source_file="model.bim",
            _extra={"missing_key_results": missing_key_results},
        ))

    return results


def _extract_default_database(model_bim: dict) -> str:
    """Extrai o Database dos parâmetros M (P02) para teste de conectividade."""
    for expr in model_bim.get("model", {}).get("expressions", []):
        if expr.get("name") == "Database":
            val = expr.get("expression", "CorporateDatabase")
            return val.strip().strip('"').strip("'")
    return "CorporateDatabase"