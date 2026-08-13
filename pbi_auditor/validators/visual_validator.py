"""Validador de visuais e configurações de layout — V01-V06, G01, G02."""
from __future__ import annotations
import json
import re
from pathlib import Path
from pbi_auditor.models import ValidationResult


_LAYOUT_VISUAL_TYPES = {
    "shape",
    "textbox",
    "image",
    "actionButton",
    "slicer",
    "pageNavigator",   # botão de navegação entre páginas
    "textFilter",      # filtro de texto nativo do Power BI
}


def _is_data_visual(content: dict) -> bool:
    visual_type = content.get("visual", {}).get("visualType", "")
    return bool(visual_type) and visual_type not in _LAYOUT_VISUAL_TYPES


# ── V01 ──────────────────────────────────────────────────────────────────────

def validate_v01(definition_pbir: dict) -> ValidationResult:
    report_settings = definition_pbir.get("_report_settings", {})
    outspace = report_settings.get("objects", {}).get("outspacePane", [])
    if outspace:
        visible = (
            outspace[0]
            .get("properties", {})
            .get("visible", {})
            .get("expr", {})
            .get("Literal", {})
            .get("Value", "true")
        )
        if str(visible).lower() == "false":
            return ValidationResult(
                rule_id="V01",
                status="ATENDE",
                evidence="Painel de filtros oculto (outspacePane.visible = false).",
                confidence=1.0,
                source_file="report.json",
            )
        return ValidationResult(
            rule_id="V01",
            status="NAO_ATENDE",
            evidence="Painel de filtros visível (outspacePane.visible != false).",
            confidence=1.0,
            source_file="report.json",
        )

    filter_pane = definition_pbir.get("reportSettings", {}).get("filterPaneEnabled", True)
    if filter_pane is False or filter_pane == 0:
        return ValidationResult(
            rule_id="V01",
            status="ATENDE",
            evidence="Painel de filtros desabilitado (filterPaneEnabled = false).",
            confidence=1.0,
            source_file="definition.pbir",
        )

    return ValidationResult(
        rule_id="V01",
        status="NAO_ATENDE",
        evidence=(
            "Painel de filtros habilitado ou não configurado. "
            "Desative em Exibição > Painel de filtros."
        ),
        confidence=1.0,
        source_file="definition.pbir",
    )


# ── V02 ──────────────────────────────────────────────────────────────────────

def validate_v02(definition_pbir: dict) -> ValidationResult:
    pages = definition_pbir.get("sections", definition_pbir.get("pages", []))

    if not pages:
        return ValidationResult(
            rule_id="V02",
            status="NA",
            evidence="Nenhuma página encontrada em definition.pbir.",
            confidence=1.0,
            source_file="definition.pbir",
        )

    violations: list[str] = []
    for page in pages:
        display = page.get("displayOption", page.get("displayState", ""))
        name = page.get("displayName", page.get("name", "(sem nome)"))
        if str(display).lower() not in ("fittowidth", "2", "fit_to_width"):
            violations.append(name)

    if violations:
        return ValidationResult(
            rule_id="V02",
            status="NAO_ATENDE",
            evidence=f"Página(s) sem 'fit to width': {', '.join(violations)}.",
            confidence=1.0,
            source_file="definition.pbir",
        )

    return ValidationResult(
        rule_id="V02",
        status="ATENDE",
        evidence="Todas as páginas configuradas com 'fit to width'.",
        confidence=1.0,
        source_file="definition.pbir",
    )


# ── V03 ──────────────────────────────────────────────────────────────────────

def validate_v03(repo_path: Path) -> ValidationResult:
    report_dir = next(repo_path.rglob("*.Report"), None)
    if not report_dir or not report_dir.is_dir():
        return ValidationResult(
            rule_id="V03",
            status="NA",
            evidence="Pasta .Report não encontrada.",
            confidence=1.0,
            source_file=".Report/",
        )

    pages_dir = report_dir / "definition" / "pages"
    if not pages_dir.exists():
        return ValidationResult(
            rule_id="V03",
            status="NA",
            evidence="Pasta de páginas não encontrada.",
            confidence=1.0,
            source_file=".Report/",
        )

    violations: list[str] = []
    pages_over_limit: list[dict] = []  # breakdown para checklist

    for page_dir in pages_dir.iterdir():
        if not page_dir.is_dir():
            continue
        visuals_dir = page_dir / "visuals"
        if not visuals_dir.exists():
            continue

        page_name = page_dir.name
        page_json = page_dir / "page.json"
        if page_json.exists():
            try:
                with open(page_json, encoding="utf-8") as f:
                    page_data = json.load(f)
                page_name = page_data.get("displayName", page_dir.name)
            except Exception:
                pass

        data_visual_count = 0
        by_type: dict[str, int] = {}

        for visual_dir in visuals_dir.iterdir():
            if not visual_dir.is_dir():
                continue
            visual_json = visual_dir / "visual.json"
            if not visual_json.exists():
                continue
            try:
                with open(visual_json, encoding="utf-8") as f:
                    data = json.load(f)
                if data.get("isHidden", False):
                    continue
                if _is_data_visual(data):
                    data_visual_count += 1
                    vtype = data.get("visual", {}).get("visualType", "unknown")
                    by_type[vtype] = by_type.get(vtype, 0) + 1
            except Exception:
                pass

        if data_visual_count > 10:
            violations.append(
                f"'{page_name}' ({data_visual_count} visuais de dados visíveis)"
            )
            pages_over_limit.append({
                "name": page_name,
                "total": data_visual_count,
                "by_type": by_type,
            })

    if violations:
        return ValidationResult(
            rule_id="V03",
            status="AVISO",
            evidence=(
                f"Páginas com mais de 10 visuais de dados visíveis: {', '.join(violations)}. "
                "Recomenda-se consolidar visuais para melhor performance no ambiente cloud."
            ),
            confidence=1.0,
            source_file=".Report/",
            _extra={"pages_over_limit": pages_over_limit},
        )

    return ValidationResult(
        rule_id="V03",
        status="ATENDE",
        evidence="Nenhuma página excede 10 visuais de dados visíveis.",
        confidence=1.0,
        source_file=".Report/",
    )


# ── V04 ──────────────────────────────────────────────────────────────────────

def _get_slicer_title(v: dict) -> str:
    content = v.get("content", {})
    visual = content.get("visual", {})

    title_blocks = visual.get("visualContainerObjects", {}).get("title", [])
    if title_blocks:
        text_val = (
            title_blocks[0]
            .get("properties", {})
            .get("text", {})
            .get("expr", {})
            .get("Literal", {})
            .get("Value", "")
        )
        if text_val and text_val.strip("'"):
            return text_val.strip("'")

    try:
        projections = (
            visual.get("query", {})
            .get("queryState", {})
            .get("Values", {})
            .get("projections", [])
        )
        if projections:
            entity = (
                projections[0]
                .get("field", {})
                .get("Column", {})
                .get("Expression", {})
                .get("SourceRef", {})
                .get("Entity", "")
            )
            prop = (
                projections[0]
                .get("field", {})
                .get("Column", {})
                .get("Property", "")
            )
            if entity and prop:
                return f"{entity}[{prop}]"
            if entity:
                return entity
    except Exception:
        pass

    visual_id = v.get("visual_id", "?")[:8]
    return f"slicer ({visual_id})"


def validate_v04_deterministic(visuals: list[dict]) -> ValidationResult:
    slicers = [
        v for v in visuals
        if v.get("content", {}).get("visual", {}).get("visualType") == "slicer"
        and not v.get("is_hidden", False)
    ]

    if not slicers:
        return ValidationResult(
            rule_id="V04",
            status="NA",
            evidence="Nenhum slicer visível encontrado no relatório.",
            confidence=1.0,
            source_file="visual.json",
        )

    violations: list[str] = []
    for v in slicers:
        visual = v.get("content", {}).get("visual", {})
        header_blocks = visual.get("objects", {}).get("header", [])

        header_visible = True
        if header_blocks:
            show_value = (
                header_blocks[0]
                .get("properties", {})
                .get("show", {})
                .get("expr", {})
                .get("Literal", {})
                .get("Value", "true")
            )
            header_visible = str(show_value).lower() != "false"

        if header_visible:
            violations.append(_get_slicer_title(v))

    if violations:
        return ValidationResult(
            rule_id="V04",
            status="NAO_ATENDE",
            evidence=(
                f"Slicer(s) com header ativo (botão limpar filtros visível): "
                f"{'; '.join(violations)}. "
                "Desative em Formatar visual > Header do slicer > desligado."
            ),
            confidence=1.0,
            source_file="visual.json",
        )

    return ValidationResult(
        rule_id="V04",
        status="ATENDE",
        evidence=f"Todos os {len(slicers)} slicer(s) visível(is) com header desativado.",
        confidence=1.0,
        source_file="visual.json",
    )


# ── V05 ──────────────────────────────────────────────────────────────────────

# Expandido para cobrir: "Atualização" isolado, padrão Refresh_Evolut (tabelas PowerQuery)
_UPDATE_LABEL_PATTERNS = re.compile(
    r"atualiz(a|ado|ação|acao|ando)|lastrefreshdate|DataAtualizacao|DadosAte|"
    r"dados\s*at[eé]|ultima\s*atualiza|última\s*atualiza|refresh\s*date|"
    r"com\s*dados|Refresh_Evolut",
    re.IGNORECASE,
)


def validate_v05_deterministic(model_bim: dict, visuals: list[dict]) -> ValidationResult:
    """
    V05 — Label de data de atualização presente.
    Cobre: medidas, tabelas PowerQuery com coluna de atualização, visuais.
    """
    # 1. Medidas com nome ou expressão correspondente ao padrão
    for table in model_bim.get("model", {}).get("tables", []):
        for measure in table.get("measures", []):
            name = measure.get("name", "")
            expr = measure.get("expression", "")
            if _UPDATE_LABEL_PATTERNS.search(name) or _UPDATE_LABEL_PATTERNS.search(expr):
                return ValidationResult(
                    rule_id="V05",
                    status="ATENDE",
                    evidence=f"Medida de atualização encontrada: '{name}'.",
                    confidence=1.0,
                    source_file="model.bim",
                )

    # 2. Tabelas ou colunas com nome correspondente ao padrão
    # Cobre abordagem via tabela PowerQuery com string de atualização
    for table in model_bim.get("model", {}).get("tables", []):
        table_name = table.get("name", "")
        if _UPDATE_LABEL_PATTERNS.search(table_name):
            return ValidationResult(
                rule_id="V05",
                status="ATENDE",
                evidence=f"Tabela de atualização encontrada: '{table_name}'.",
                confidence=0.9,
                source_file="model.bim",
            )
        for col in table.get("columns", []):
            col_name = col.get("name", "")
            if _UPDATE_LABEL_PATTERNS.search(col_name):
                return ValidationResult(
                    rule_id="V05",
                    status="ATENDE",
                    evidence=(
                        f"Coluna de atualização encontrada: "
                        f"'{table_name}[{col_name}]'."
                    ),
                    confidence=0.9,
                    source_file="model.bim",
                )

    # 3. Conteúdo dos visuais
    for v in visuals:
        content_str = json.dumps(v.get("content", {}), ensure_ascii=False)
        if _UPDATE_LABEL_PATTERNS.search(content_str):
            return ValidationResult(
                rule_id="V05",
                status="ATENDE",
                evidence="Label de data de atualização encontrado nos visuais.",
                confidence=1.0,
                source_file="definition.pbir",
            )

    return ValidationResult(
        rule_id="V05",
        status="NAO_ATENDE",
        evidence=(
            "Nenhuma medida, tabela, coluna ou visual com label de data de "
            "atualização encontrado. Adicione uma medida como 'Atualizado em' "
            "ou uma tabela PowerQuery com coluna 'Atualização'."
        ),
        confidence=1.0,
        source_file="model.bim",
    )


# ── V06 ──────────────────────────────────────────────────────────────────────

_GLOSSARY_PATTERNS = re.compile(
    r"gloss[aá]rio|legend[a]?|dicion[aá]rio|"
    r"solu[cç][aã]o\s*de\s*problema|ajuda|help",
    re.IGNORECASE,
)


def validate_v06_deterministic(definition_pbir: dict) -> ValidationResult:
    pages = definition_pbir.get("sections", definition_pbir.get("pages", []))

    if not pages:
        return ValidationResult(
            rule_id="V06",
            status="NA",
            evidence="Nenhuma página encontrada no relatório.",
            confidence=1.0,
            source_file="definition.pbir",
        )

    for page in pages:
        name = page.get("displayName", page.get("name", ""))
        if _GLOSSARY_PATTERNS.search(name):
            return ValidationResult(
                rule_id="V06",
                status="ATENDE",
                evidence=f"Página de glossário encontrada: '{name}'.",
                confidence=1.0,
                source_file="definition.pbir",
            )

    page_names = ", ".join(
        p.get("displayName", p.get("name", "")) for p in pages
    )
    return ValidationResult(
        rule_id="V06",
        status="NAO_ATENDE",
        evidence=f"Nenhuma página de glossário encontrada. Páginas: {page_names}.",
        confidence=1.0,
        source_file="definition.pbir",
    )


# ── G01 ──────────────────────────────────────────────────────────────────────

_REQUIRED_GITIGNORE_LINES = {
    "**/.pbi/localSettings.json",
    "**/.pbi/cache.abf",
}


def validate_g01(repo_path: Path) -> ValidationResult:
    gitignore = repo_path / ".gitignore"

    if not gitignore.exists():
        return ValidationResult(
            rule_id="G01",
            status="NAO_ATENDE",
            evidence="Arquivo .gitignore não encontrado na raiz do repositório.",
            confidence=1.0,
            source_file=".gitignore",
        )

    content = gitignore.read_text(encoding="utf-8")
    lines = {line.strip() for line in content.splitlines()}
    missing = _REQUIRED_GITIGNORE_LINES - lines

    if missing:
        return ValidationResult(
            rule_id="G01",
            status="NAO_ATENDE",
            evidence=f"Linhas obrigatórias ausentes no .gitignore: {', '.join(sorted(missing))}.",
            confidence=1.0,
            source_file=".gitignore",
        )

    return ValidationResult(
        rule_id="G01",
        status="ATENDE",
        evidence="Linhas obrigatórias presentes no .gitignore.",
        confidence=1.0,
        source_file=".gitignore",
    )


# ── G02 ──────────────────────────────────────────────────────────────────────

_PROJECT_NAME_PATTERN = re.compile(r"^.+ - .+$")


def validate_g02(repo_path: Path) -> ValidationResult:
    pbip_files = list(repo_path.glob("*.pbip"))
    if pbip_files:
        name = pbip_files[0].stem
    else:
        name = repo_path.name

    if _PROJECT_NAME_PATTERN.match(name):
        return ValidationResult(
            rule_id="G02",
            status="ATENDE",
            evidence=f"Nomenclatura '{name}' segue o padrão 'Nome Cliente - Nome Relatório'.",
            confidence=1.0,
            source_file="__project_root__",
        )

    return ValidationResult(
        rule_id="G02",
        status="NAO_ATENDE",
        evidence=(
            f"Nome '{name}' não segue o padrão 'Nome Cliente - Nome Relatório'. "
            "Exemplo correto: 'Acme - Relatório de Vendas'."
        ),
        confidence=1.0,
        source_file="__project_root__",
    )