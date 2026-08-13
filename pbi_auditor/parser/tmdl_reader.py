"""Leitor de formato TMDL — converte arquivos .tmdl para dict compatível com model.bim."""
from __future__ import annotations
import re
from pathlib import Path


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text(encoding="latin-1")


# ── Expressions ───────────────────────────────────────────────────────────────

def _parse_expressions(tmdl_path: Path) -> list[dict]:
    if not tmdl_path.exists():
        return []

    content = _read(tmdl_path)
    expressions: list[dict] = []

    pattern = re.compile(
        r'^expression\s+(\S+)\s*=\s*(.+?)(?=^expression|\Z)',
        re.MULTILINE | re.DOTALL,
    )

    for match in pattern.finditer(content):
        name = match.group(1).strip()
        raw_value = match.group(2).strip()
        first_line = raw_value.splitlines()[0].strip()
        first_line = re.sub(r'\s+meta\s+\[.*', '', first_line).strip()
        expressions.append({"name": name, "expression": first_line})

    return expressions


# ── Model annotations ─────────────────────────────────────────────────────────

def _parse_model_annotations(tmdl_path: Path) -> list[dict]:
    if not tmdl_path.exists():
        return []

    content = _read(tmdl_path)
    annotations: list[dict] = []

    pattern = re.compile(r'^annotation\s+(\S+)\s*=\s*(.+)$', re.MULTILINE)
    for match in pattern.finditer(content):
        annotations.append({
            "name": match.group(1).strip(),
            "value": match.group(2).strip(),
        })

    return annotations


# ── Backtick block extractor ──────────────────────────────────────────────────

def _extract_backtick_block(content: str, start_pos: int) -> str:
    """Extrai o conteúdo de um bloco delimitado por triple backticks a partir de start_pos."""
    open_pos = content.find("```", start_pos)
    if open_pos == -1:
        return ""
    close_pos = content.find("```", open_pos + 3)
    if close_pos == -1:
        return ""
    return content[open_pos + 3:close_pos].strip()


# ── Table parser ──────────────────────────────────────────────────────────────

def _parse_table(tmdl_path: Path) -> dict:
    content = _read(tmdl_path)

    name_match = re.match(r"table\s+'?([^'\n]+)'?", content)
    name = name_match.group(1).strip() if name_match else tmdl_path.stem

    # ── Partitions normais ────────────────────────────────────────────────────
    partitions: list[dict] = []

    part_pattern = re.compile(
        r'partition\s+\S+\s*=\s*m\s*\n'
        r'(?:[ \t]+mode:\s*(\S+)\s*\n)?'
        r'[ \t]+source\s*=\s*```',
        re.IGNORECASE,
    )
    for pm in part_pattern.finditer(content):
        mode = pm.group(1) or "import"
        expr = _extract_backtick_block(content, pm.start())
        if expr:
            partitions.append({
                "mode": mode,
                "source": {"expression": expr},
            })

    if not partitions:
        part_simple = re.compile(
            r'partition\s+\S+\s*=\s*m\s*\n'
            r'(?:[ \t]+mode:\s*(\S+)\s*\n)?'
            r'[ \t]+source\s*=\s*\n((?:[ \t]+.+\n?)+)',
            re.IGNORECASE,
        )
        for pm in part_simple.finditer(content):
            mode = pm.group(1) or "import"
            expr_lines = [line.strip() for line in pm.group(2).splitlines() if line.strip()]
            expr = "\n".join(expr_lines)
            if expr:
                partitions.append({
                    "mode": mode,
                    "source": {"expression": expr},
                })

    # ── refreshPolicy ─────────────────────────────────────────────────────────
    refresh_policy: dict = {}

    rp_match = re.search(r'^\s+refreshPolicy\s*$', content, re.MULTILINE)
    if rp_match:
        rp_block_start = rp_match.end()
        rp_block = content[rp_block_start:]
        next_top = re.search(r'^\s{0,4}\S', rp_block, re.MULTILINE)
        rp_block = rp_block[:next_top.start()] if next_top else rp_block

        for field in ["policyType", "rollingWindowGranularity", "rollingWindowPeriods",
                      "incrementalGranularity", "incrementalPeriods"]:
            fm = re.search(rf'{field}:\s*(\S+)', rp_block)
            if fm:
                refresh_policy[field] = fm.group(1).strip()

        se_match = re.search(r'sourceExpression\s*=\s*```', content[rp_match.start():])
        if se_match:
            abs_pos = rp_match.start() + se_match.start()
            source_expr = _extract_backtick_block(content, abs_pos)
            if source_expr:
                refresh_policy["sourceExpression"] = source_expr
                partitions.append({
                    "mode": "import",
                    "source": {"expression": source_expr},
                    "_from_refresh_policy": True,
                })

    # ── Colunas regulares (sourceColumn) ─────────────────────────────────────
    columns: list[dict] = []

    # Colunas calculadas
    calc_col_pattern = re.compile(
        r'calculatedColumn\s+(\S+).*?expression\s*=\s*(.+?)(?=\n\s*\w)',
        re.DOTALL,
    )
    for cm in calc_col_pattern.finditer(content):
        columns.append({"name": cm.group(1).strip(), "type": "calculated"})

    # Colunas regulares — bloco "column <nome>" com sourceColumn
    reg_col_pattern = re.compile(
        r'^\s{2,8}column\s+\'?([^\'=\n]+?)\'?\s*\n'
        r'((?:[ \t]+\S[^\n]*\n)*)',
        re.MULTILINE,
    )
    for cm in reg_col_pattern.finditer(content):
        col_name = cm.group(1).strip()
        col_block = cm.group(2)

        # Verifica se tem sourceColumn (coluna real, não calculada)
        source_match = re.search(r'sourceColumn:\s*(\S+)', col_block)
        if not source_match:
            continue

        # Extrai sortByColumn se presente
        sort_match = re.search(r'sortByColumn:\s*(\S+)', col_block)
        col_dict: dict = {
            "name": col_name,
            "type": "regular",
            "sourceColumn": source_match.group(1).strip(),
        }
        if sort_match:
            col_dict["sortByColumn"] = sort_match.group(1).strip()

        columns.append(col_dict)

    # ── Medidas ───────────────────────────────────────────────────────────────
    measures: list[dict] = []
    measure_pattern = re.compile(
        r'^\s+measure\s+\'?([^\'=\n]+?)\'?\s*=\s*(.+?)(?=^\s+measure\s|\Z)',
        re.MULTILINE | re.DOTALL,
    )
    for mm in measure_pattern.finditer(content):
        expr_raw = mm.group(2).strip()
        if expr_raw.startswith("```"):
            expr_raw = _extract_backtick_block("```" + expr_raw, 0)
        measures.append({
            "name": mm.group(1).strip(),
            "expression": expr_raw,
        })

    # ── isDateTable ───────────────────────────────────────────────────────────
    is_date_table = bool(re.search(r'dataCategory:\s*Time', content, re.IGNORECASE))

    # ── Annotations ───────────────────────────────────────────────────────────
    annotations: list[dict] = []
    ann_pattern = re.compile(r'^\s+annotation\s+(\S+)\s*=\s*(.+)$', re.MULTILINE)
    for am in ann_pattern.finditer(content):
        annotations.append({"name": am.group(1).strip(), "value": am.group(2).strip()})

    return {
        "name": name,
        "partitions": partitions,
        "columns": columns,
        "measures": measures,
        "isDateTable": is_date_table,
        "annotations": annotations,
        "refreshPolicy": refresh_policy if refresh_policy else None,
    }

def _parse_tables(tables_dir: Path) -> list[dict]:
    if not tables_dir.exists():
        return []
    return [_parse_table(f) for f in sorted(tables_dir.glob("*.tmdl"))]


# ── Roles ─────────────────────────────────────────────────────────────────────

def _parse_roles(roles_dir: Path) -> list[dict]:
    if not roles_dir.exists():
        return []

    roles: list[dict] = []
    for role_file in sorted(roles_dir.glob("*.tmdl")):
        content = _read(role_file)
        name_match = re.match(r"role\s+'?([^'\n]+)'?", content)
        name = name_match.group(1).strip() if name_match else role_file.stem

        permissions: list[dict] = []
        perm_pattern = re.compile(
            r'tablePermission\s+(\S+)\s*=\s*(.+?)(?=\n\s*tablePermission|\n\s*annotation|\Z)',
            re.DOTALL,
        )
        for pm in perm_pattern.finditer(content):
            permissions.append({
                "name": pm.group(1).strip(),
                "filterExpression": pm.group(2).strip(),
            })

        roles.append({"name": name, "tablePermissions": permissions})

    return roles

def _parse_relationships(tmdl_path: Path) -> list[dict]:
    """
    Parseia relationships.tmdl.
    Formato:
        relationship <id>
            fromColumn: Tabela.Coluna
            toColumn: Tabela.Coluna
    """
    content = _read(tmdl_path)
    relationships: list[dict] = []

    # Cada bloco começa com 'relationship <id>'
    rel_pattern = re.compile(
        r'^relationship\s+\S+\s*\n((?:[ \t]+\S[^\n]*\n?)*)',
        re.MULTILINE,
    )

    for rm in rel_pattern.finditer(content):
        block = rm.group(1)

        from_match = re.search(r'fromColumn:\s*(\S+)\.(\S+)', block)
        to_match   = re.search(r'toColumn:\s*(\S+)\.(\S+)', block)

        if from_match and to_match:
            relationships.append({
                "fromTable":  from_match.group(1),
                "fromColumn": from_match.group(2),
                "toTable":    to_match.group(1),
                "toColumn":   to_match.group(2),
            })

    return relationships
# ── Entry point ───────────────────────────────────────────────────────────────

def read_tmdl_model(semantic_model_dir: Path) -> dict:
    definition_dir = semantic_model_dir / "definition"

    expressions = _parse_expressions(definition_dir / "expressions.tmdl")
    annotations = _parse_model_annotations(definition_dir / "model.tmdl")
    tables      = _parse_tables(definition_dir / "tables")
    roles       = _parse_roles(definition_dir / "roles")

    # Monta o dict base
    model_dict: dict = {
        "model": {
            "expressions":     expressions,
            "annotations":     annotations,
            "tables":          tables,
            "roles":           roles,
            "relationships":   [],
        }
    }

    # ── discourageImplicitMeasures (C01) ──────────────────────────────────
    model_tmdl = definition_dir / "model.tmdl"
    if model_tmdl.exists():
        model_content = _read(model_tmdl)
        if re.search(r'discourageImplicitMeasures:\s*true', model_content, re.IGNORECASE):
            model_dict["model"]["discourageImplicitMeasures"] = True
        elif re.search(r'discourageImplicitMeasures:\s*false', model_content, re.IGNORECASE):
            model_dict["model"]["discourageImplicitMeasures"] = False
        # Campo ausente → não injeta nada → validator recebe None → ATENDE

    # ── Relationships (C05) ───────────────────────────────────────────────
    rel_path = definition_dir / "relationships.tmdl"
    if rel_path.exists():
        model_dict["model"]["relationships"] = _parse_relationships(rel_path)

    return model_dict