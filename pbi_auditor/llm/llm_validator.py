"""Validações qualitativas via Ollama LLM — M05, V04, V05, V06."""
from __future__ import annotations
import json
import re
from pbi_auditor.models import ValidationResult
from pbi_auditor.llm.ollama_client import classify
from pbi_auditor.llm.prompts import prompt_m05, prompt_v04, prompt_v05, prompt_v06

_CONFIDENCE_THRESHOLD = 0.0

_UPDATE_LABEL_PATTERNS = re.compile(
    r"atualizado\s*em|lastrefreshdate|DataAtualizacao|DadosAte|dados\s*at[eé]|"
    r"ultima\s*atualiza|última\s*atualiza|refresh\s*date",
    re.IGNORECASE,
)


def _safe_status(raw: dict, valid: set[str]) -> tuple[str, float]:
    if not isinstance(raw, dict):
        return "AVISO", 0.0
    value = raw.get("status")
    if not isinstance(value, str) or not value.strip():
        return "AVISO", 0.0
    status = value.strip().upper().replace(" ", "_")
    if status not in valid:
        return "AVISO", 0.5
    return status, 0.8


# ── M05 ──────────────────────────────────────────────────────────────────────

def validate_m05(model_bim: dict, ollama_url: str = "http://localhost:11434") -> list[ValidationResult]:
    """M05 — DISTINCTCOUNT em relação 1:N deve usar COUNTROWS na dimensão."""
    results: list[ValidationResult] = []
    pattern = re.compile(r"DISTINCTCOUNT(NONBLANK)?", re.IGNORECASE)

    relationships = json.dumps([
        {"from": r.get("fromTable"), "to": r.get("toTable"),
         "cardinality": r.get("crossFilteringBehavior", "?")}
        for r in model_bim.get("model", {}).get("relationships", [])
    ], ensure_ascii=False)

    for table in model_bim.get("model", {}).get("tables", []):
        for measure in table.get("measures", []):
            expr = measure.get("expression", "")
            name = measure.get("name", "?")
            if not pattern.search(expr):
                continue
            prompt = prompt_m05(name, expr, relationships)
            raw = classify(prompt)
            status, confidence = _safe_status(raw, {"ATENDE", "NAO_ATENDE", "NA", "AVISO"})
            results.append(ValidationResult(
                rule_id="M05",
                status=status,
                evidence=f"Medida '{name}': {raw.get('justificativa', '')}",
                confidence=confidence,
                source_file="model.bim",
            ))

    if not results:
        results.append(ValidationResult(
            rule_id="M05",
            status="ATENDE",
            evidence="Nenhuma medida com DISTINCTCOUNT encontrada — regra atendida.",
            confidence=1.0,
            source_file="model.bim",
        ))

    return results


# ── V04 ──────────────────────────────────────────────────────────────────────

def validate_v04(visuals: list[dict], ollama_url: str = "http://localhost:11434") -> ValidationResult:
    """V04 — Slicers sem opção de limpar filtros (slicer header desativado)."""
    slicer_visuals = [
        v for v in visuals
        if v.get("content", {}).get("singleVisual", {}).get("visualType") == "slicer"
    ]

    if not slicer_visuals:
        return ValidationResult(
            rule_id="V04",
            status="NA",
            evidence="Nenhum slicer encontrado no relatório.",
            confidence=1.0,
            source_file="definition.pbir",
        )

    violations: list[str] = []
    for v in slicer_visuals:
        prompt = prompt_v04(json.dumps(v.get("content", {}), ensure_ascii=False)[:2000])
        raw = classify(prompt)
        status, _ = _safe_status(raw, {"ATENDE", "NAO_ATENDE", "NA", "AVISO"})
        if status == "NAO_ATENDE":
            violations.append(f"página '{v.get('page', '?')}' — {raw.get('justificativa', '')}")

    if violations:
        return ValidationResult(
            rule_id="V04",
            status="NAO_ATENDE",
            evidence=f"Slicer(s) com header ativo: {'; '.join(violations)}.",
            confidence=0.8,
            source_file="definition.pbir",
        )

    return ValidationResult(
        rule_id="V04",
        status="ATENDE",
        evidence="Nenhum slicer com header ativo detectado.",
        confidence=0.8,
        source_file="definition.pbir",
    )


# ── V05 ──────────────────────────────────────────────────────────────────────

def validate_v05(visuals: list[dict], ollama_url: str = "http://localhost:11434") -> ValidationResult:
    """
    V05 — Label de data de atualização deve estar presente.
    Verifica: visuais carregados, depois fallback LLM.
    """
    # Verificação determinística nos visuais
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

    # Se não há visuais carregados, retorna AVISO em vez de NAO_ATENDE
    # pois o label pode existir como medida DAX não detectável sem os visuais
    if not visuals:
        return ValidationResult(
            rule_id="V05",
            status="AVISO",
            evidence=(
                "Visuais não carregados pelo parser. "
                "Verifique manualmente se há label de data de atualização "
                "(ex: medida 'Atualizado em' ou 'Com dados até')."
            ),
            confidence=0.0,
            source_file="definition.pbir",
        )

    # Fallback LLM
    summary = json.dumps([
        {"page": v.get("page"), "file": v.get("file")}
        for v in visuals
    ], ensure_ascii=False)[:2000]

    raw = classify(prompt_v05(summary))
    status, confidence = _safe_status(raw, {"ATENDE", "NAO_ATENDE", "AVISO"})
    evidence = raw.get("justificativa") or "Sem justificativa retornada pelo LLM."

    return ValidationResult(
        rule_id="V05",
        status=status,
        evidence=evidence,
        confidence=confidence,
        source_file="definition.pbir",
    )

# ── V06 ──────────────────────────────────────────────────────────────────────

def validate_v06(definition_pbir: dict, ollama_url: str = "http://localhost:11434") -> ValidationResult:
    """V06 — Glossário disponível como página do relatório."""
    pages = definition_pbir.get("sections", definition_pbir.get("pages", []))
    page_names = json.dumps([
        p.get("displayName", p.get("name", "")) for p in pages
    ], ensure_ascii=False)

    raw = classify(prompt_v06(page_names))
    status, confidence = _safe_status(raw, {"ATENDE", "NAO_ATENDE", "AVISO"})
    evidence = raw.get("justificativa") or "Sem justificativa retornada pelo LLM."

    return ValidationResult(
        rule_id="V06",
        status=status,
        evidence=evidence,
        confidence=confidence,
        source_file="definition.pbir",
    )