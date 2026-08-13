"""
Validador de uso de medidas e colunas — M06, C05.
Análise estática: cruza elementos do modelo com referências nos visual.json,
page.json, report.json e expressões DAX.

LIMITAÇÃO CONHECIDA: análise estática pode não detectar uso em:
- Parâmetros de What-if
- Referências dinâmicas via LOOKUPVALUE ou USERELATIONSHIP com strings literais
- Colunas referenciadas apenas em SQL das partitions M
Resultados devem ser validados pelo analista via Measure Killer antes de remover.

Estrutura do visual.json (schema 2.5.0):
  {
    "visual": {
      "visualType": "...",
      "query": { "queryState": { ... } },   ← campos e medidas em uso
      "objects": { ... },
      ...
    },
    "filterConfig": {                        ← filtros de nível de visual
      "filters": [ ... ]
    }
  }
"""
from __future__ import annotations
import json
import re
from pathlib import Path
from pbi_auditor.models import ValidationResult


# ── Extração de elementos do modelo ──────────────────────────────────────────

def _extract_model_measures(model_bim: dict) -> dict[str, str]:
    """Retorna dict {nome_medida: tabela} para todas as medidas do modelo."""
    measures: dict[str, str] = {}
    for table in model_bim.get("model", {}).get("tables", []):
        table_name = table.get("name", "")
        for measure in table.get("measures", []):
            name = measure.get("name", "")
            if name:
                measures[name] = table_name
    return measures


def _is_field_parameter(table: dict) -> bool:
    """
    Detecta tabelas de Field Parameters do Power BI.
    Field Parameters têm exatamente 3 colunas com padrão:
      [NomeTabela], [NomeTabela Campos], [NomeTabela Pedido]
    e não têm expressão M (geradas internamente pelo Power BI).
    Suas colunas são gerenciadas pelo mecanismo interno — não aparecem
    explicitamente em visuais ou DAX, então devem ser excluídas de C05.
    """
    from pbi_auditor.validators.measures_validator import _get_partition_expression
    cols = [c.get("name", "") for c in table.get("columns", [])]
    if len(cols) != 3:
        return False
    has_campos = any(c.endswith(" Campos") for c in cols)
    has_pedido = any(c.endswith(" Pedido") for c in cols)
    expr = _get_partition_expression(table)
    return has_campos and has_pedido and not expr.strip()


def _extract_model_columns(model_bim: dict) -> dict[str, str]:
    """
    Retorna dict {"Tabela[Coluna]": tabela} para todas as colunas do modelo.
    Exclui:
    - Tabelas de medidas (blank query)
    - Colunas calculadas em DAX
    - Tabelas de Field Parameters (gerenciadas internamente pelo Power BI)
    """
    from pbi_auditor.validators.measures_validator import _is_blank_query, _get_partition_expression

    columns: dict[str, str] = {}
    for table in model_bim.get("model", {}).get("tables", []):
        table_name = table.get("name", "")
        expr = _get_partition_expression(table)
        # Exclui tabelas de medidas
        if _is_blank_query(expr) and table.get("measures"):
            continue
        # Exclui Field Parameters — colunas gerenciadas internamente pelo PBI
        if _is_field_parameter(table):
            continue
        for col in table.get("columns", []):
            col_name = col.get("name", "")
            col_type = col.get("type", "")
            if col_name and col_type != "calculated":
                columns[f"{table_name}[{col_name}]"] = table_name
    return columns


# ── Extração de referências DAX ───────────────────────────────────────────────

def _extract_dax_references(model_bim: dict) -> tuple[set[str], set[str]]:
    """
    Extrai referências DAX do modelo.
    Retorna:
    - measure_refs: nomes de medidas referenciadas em expressões DAX
    - column_refs: "Tabela[Coluna]" referenciadas em expressões DAX
    """
    measure_refs: set[str] = set()
    column_refs: set[str] = set()

    _SQL_KEYWORDS = {
        'FROM', 'AND', 'OR', 'WHERE', 'SELECT', 'JOIN', 'ON',
        'NOT', 'IN', 'IS', 'NULL', 'AS', 'BY', 'GROUP', 'ORDER',
        'HAVING', 'WITH', 'SET', 'UPDATE', 'INSERT', 'DELETE',
        'CASE', 'WHEN', 'THEN', 'ELSE', 'END', 'LIKE', 'BETWEEN',
    }

    pattern_column_quoted = re.compile(r"'([^']+)'\[([^\]]+)\]")
    pattern_column = re.compile(r"(?<!['\w])([A-Za-z][\w\-]*)\[([^\]]+)\]")
    pattern_measure = re.compile(r"(?<!['\]\w])\[([^\]]+)\]")

    def scan(text: str) -> None:
        if not text:
            return
        for m in pattern_column_quoted.finditer(text):
            column_refs.add(f"{m.group(1)}[{m.group(2)}]")
        for m in pattern_column.finditer(text):
            table = m.group(1)
            if table.upper() not in _SQL_KEYWORDS:
                column_refs.add(f"{table}[{m.group(2)}]")
        for m in pattern_measure.finditer(text):
            measure_refs.add(m.group(1))

    for table in model_bim.get("model", {}).get("tables", []):
        for measure in table.get("measures", []):
            scan(measure.get("expression", ""))
        for col in table.get("columns", []):
            scan(col.get("expression", "") or "")
        for partition in table.get("partitions", []):
            source = partition.get("source", {})
            expr = source.get("expression", "")
            if isinstance(expr, list):
                expr = "\n".join(expr)
            scan(expr)

    for role in model_bim.get("model", {}).get("roles", []):
        for perm in role.get("tablePermissions", []):
            scan(perm.get("filterExpression", ""))

    return measure_refs, column_refs


# ── Extração de referências nos visuais ──────────────────────────────────────

def _scan_json_node(node: object, measures_used: set[str], columns_used: set[str]) -> None:
    """Varredura recursiva de qualquer nó JSON buscando padrão Entity/Property."""
    if isinstance(node, dict):
        if "Measure" in node and isinstance(node["Measure"], dict):
            prop = node["Measure"].get("Property", "")
            if prop:
                measures_used.add(prop)
        if "Column" in node and isinstance(node["Column"], dict):
            col = node["Column"]
            prop = col.get("Property", "")
            expr = col.get("Expression", {})
            entity = ""
            if isinstance(expr, dict):
                source_ref = expr.get("SourceRef", {})
                if isinstance(source_ref, dict):
                    entity = source_ref.get("Entity", "")
            if entity and prop:
                columns_used.add(f"{entity}[{prop}]")
        for v in node.values():
            _scan_json_node(v, measures_used, columns_used)
    elif isinstance(node, list):
        for item in node:
            _scan_json_node(item, measures_used, columns_used)


def _extract_visual_references(visuals: list[dict]) -> tuple[set[str], set[str]]:
    """
    Extrai medidas e colunas referenciadas nos visual.json.
    Cobre: query (campos/medidas), filterConfig.filters (filtros de nível de visual),
    e varredura completa como fallback.
    """
    measures_used: set[str] = set()
    columns_used: set[str] = set()

    for v in visuals:
        content = v.get("content", {})
        _scan_json_node(
            content.get("visual", {}).get("query", {}),
            measures_used,
            columns_used,
        )
        _scan_json_node(
            content.get("filterConfig", {}).get("filters", []),
            measures_used,
            columns_used,
        )
        _scan_json_node(content, measures_used, columns_used)

    return measures_used, columns_used


def _extract_page_filter_references(repo_path: Path) -> tuple[set[str], set[str]]:
    """
    Extrai medidas e colunas usadas em filtros de página (page.json)
    e filtros de relatório (report.json).
    """
    measures_used: set[str] = set()
    columns_used: set[str] = set()

    for page_json in repo_path.rglob("page.json"):
        try:
            with open(page_json, encoding="utf-8") as f:
                data = json.load(f)
            _scan_json_node(data.get("filterConfig", {}), measures_used, columns_used)
            _scan_json_node(data.get("filters", []), measures_used, columns_used)
        except Exception:
            pass

    for report_json in repo_path.rglob("definition/report.json"):
        try:
            with open(report_json, encoding="utf-8") as f:
                data = json.load(f)
            _scan_json_node(data.get("filterConfig", {}), measures_used, columns_used)
        except Exception:
            pass

    return measures_used, columns_used


# ── Colunas estruturais ───────────────────────────────────────────────────────

def _extract_relationship_columns(model_bim: dict) -> set[str]:
    """Retorna colunas usadas em relacionamentos."""
    rel_cols: set[str] = set()
    for rel in model_bim.get("model", {}).get("relationships", []):
        from_table = rel.get("fromTable", "")
        from_col = rel.get("fromColumn", "")
        to_table = rel.get("toTable", "")
        to_col = rel.get("toColumn", "")
        if from_table and from_col:
            rel_cols.add(f"{from_table}[{from_col}]")
        if to_table and to_col:
            rel_cols.add(f"{to_table}[{to_col}]")
    return rel_cols


def _extract_sort_columns(model_bim: dict) -> set[str]:
    """Retorna colunas usadas como sortByColumn."""
    sort_cols: set[str] = set()
    for table in model_bim.get("model", {}).get("tables", []):
        table_name = table.get("name", "")
        for col in table.get("columns", []):
            sort_by = col.get("sortByColumn", "")
            if sort_by:
                sort_cols.add(f"{table_name}[{sort_by}]")
    return sort_cols


# ── Sumarização por tabela ────────────────────────────────────────────────────

def _summarize_unused_by_table(unused: list[str]) -> dict[str, list[str]]:
    """Agrupa colunas não utilizadas por tabela."""
    by_table: dict[str, list[str]] = {}
    for col_key in unused:
        if "[" in col_key:
            table = col_key.split("[")[0]
            col = col_key.split("[")[1].rstrip("]")
        else:
            table = col_key
            col = col_key
        by_table.setdefault(table, []).append(col)
    return {t: sorted(cols) for t, cols in sorted(by_table.items())}


# ── M06 — Medidas órfãs ───────────────────────────────────────────────────────

def validate_m06(model_bim: dict, visuals: list[dict]) -> ValidationResult:
    """
    M06 — Medidas sem referência detectada em visuais, filtros ou expressões DAX.
    Severidade WARNING — requer confirmação via Measure Killer antes de remover.
    """
    all_measures = _extract_model_measures(model_bim)

    if not all_measures:
        return ValidationResult(
            rule_id="M06",
            status="NA",
            evidence="Nenhuma medida encontrada no modelo.",
            confidence=1.0,
            source_file="model.bim",
        )

    measure_refs, _ = _extract_dax_references(model_bim)
    visual_measures, _ = _extract_visual_references(visuals)
    page_measures, _ = _extract_page_filter_references(
        Path(model_bim.get("_repo_path", "."))
    )

    all_referenced = measure_refs | visual_measures | page_measures

    orphans: list[str] = []
    for measure_name, table_name in all_measures.items():
        if measure_name not in all_referenced:
            orphans.append(f"{table_name}[{measure_name}]")

    if orphans:
        return ValidationResult(
            rule_id="M06",
            status="NAO_ATENDE",
            evidence=(
                f"{len(orphans)} de {len(all_measures)} medida(s) sem referência detectada. "
                "Confirme via Measure Killer antes de remover. "
                "Detalhes no checklist abaixo."
            ),
            confidence=0.8,
            source_file="model.bim",
            _extra={"orphan_measures": sorted(orphans)},
        )

    return ValidationResult(
        rule_id="M06",
        status="AVISO",
        evidence=(
            f"Nenhuma medida sem referência detectada ({len(all_measures)} medidas). "
            "Confirme via Measure Killer — análise estática não garante 100%."
        ),
        confidence=0.8,
        source_file="model.bim",
    )


# ── C05 — Colunas não utilizadas ──────────────────────────────────────────────

def validate_c05(model_bim: dict, visuals: list[dict]) -> ValidationResult:
    """
    C05 — Proporção de colunas utilizadas deve ser superior a 90%.
    Severidade WARNING — requer confirmação via Measure Killer antes de remover.
    """
    all_columns = _extract_model_columns(model_bim)

    if not all_columns:
        return ValidationResult(
            rule_id="C05",
            status="NA",
            evidence="Nenhuma coluna de dados encontrada no modelo.",
            confidence=1.0,
            source_file="model.bim",
        )

    _, column_refs = _extract_dax_references(model_bim)
    _, visual_columns = _extract_visual_references(visuals)
    _, page_columns = _extract_page_filter_references(
        Path(model_bim.get("_repo_path", "."))
    )
    rel_columns = _extract_relationship_columns(model_bim)
    sort_columns = _extract_sort_columns(model_bim)

    all_used = visual_columns | rel_columns | sort_columns | column_refs | page_columns

    unused: list[str] = sorted(
        col_key for col_key in all_columns if col_key not in all_used
    )

    total = len(all_columns)
    used = total - len(unused)
    pct = round((used / total) * 100, 1)
    by_table = _summarize_unused_by_table(unused)

    if pct < 90:
        table_summary = ", ".join(
            f"{t} ({len(cols)})" for t, cols in by_table.items()
        )
        return ValidationResult(
            rule_id="C05",
            status="NAO_ATENDE",
            evidence=(
                f"{pct}% de colunas utilizadas ({used}/{total}). "
                f"Mínimo exigido: 90%. "
                f"Tabelas com colunas sem referência: {table_summary}. "
                "Confirme via Measure Killer antes de remover. "
                "Detalhes no checklist abaixo."
            ),
            confidence=0.8,
            source_file="model.bim",
            _extra={"unused_by_table": by_table, "pct": pct, "used": used, "total": total},
        )

    return ValidationResult(
        rule_id="C05",
        status="AVISO",
        evidence=(
            f"{pct}% de colunas utilizadas ({used}/{total}) — acima do mínimo de 90%. "
            "Confirme via Measure Killer — análise estática não garante 100%."
        ),
        confidence=0.8,
        source_file="model.bim",
    )