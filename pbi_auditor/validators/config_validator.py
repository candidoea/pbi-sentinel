"""Validador de configurações gerais — C01, C02, C03, C04."""
from __future__ import annotations
from pbi_auditor.models import ValidationResult


def _get_model(model_bim: dict) -> dict:
    return model_bim.get("model", {})


def _get_annotations(obj: dict) -> dict[str, str]:
    """Retorna {name: value} das annotations de um objeto."""
    return {
        a.get("name", ""): a.get("value", "")
        for a in obj.get("annotations", [])
    }


# ── C01 ──────────────────────────────────────────────────────────────────────

def validate_c01(model_bim: dict) -> ValidationResult:
    """
    C01 — Q&A (P&R) deve estar desabilitado.

    discourageImplicitMeasures = True  → Q&A desabilitado → ATENDE
    discourageImplicitMeasures = False → Q&A habilitado   → NAO_ATENDE
    ausente                            → padrão seguro    → ATENDE (confidence 0.7)

    PBI_QueryOrder é annotation de ordem de carregamento — irrelevante para Q&A.
    """
    model = _get_model(model_bim)
    annotations = _get_annotations(model)

    discourage = model.get("discourageImplicitMeasures")

    if discourage is None:
        ann_val = annotations.get("DiscourageImplicitMeasures", "").lower()
        if ann_val == "true":
            discourage = True
        elif ann_val == "false":
            discourage = False

    if discourage is False:
        return ValidationResult(
            rule_id="C01",
            status="NAO_ATENDE",
            evidence=(
                "Q&A (P&R) habilitado (discourageImplicitMeasures = false). "
                "Desative em Opções do modelo no Power BI Desktop."
            ),
            confidence=1.0,
            source_file="model.bim",
        )

    if discourage is True:
        return ValidationResult(
            rule_id="C01",
            status="ATENDE",
            evidence="Q&A (P&R) desabilitado (discourageImplicitMeasures = true).",
            confidence=1.0,
            source_file="model.bim",
        )

    # Campo ausente — padrão do Power BI é Q&A desabilitado
    return ValidationResult(
        rule_id="C01",
        status="ATENDE",
        evidence=(
            "Q&A (P&R) não configurado explicitamente — "
            "padrão do Power BI é desabilitado. "
            "Confirme em Opções > Arquivo Atual > P e R."
        ),
        confidence=0.7,
        source_file="model.bim",
    )

# ── C02 ──────────────────────────────────────────────────────────────────────

def validate_c02(model_bim: dict) -> ValidationResult:
    """
    C02 — Detecção automática de relacionamentos deve estar desabilitada.
    Verifica annotation 'AutoDetectRelationships'.
    """
    model = _get_model(model_bim)
    annotations = _get_annotations(model)

    auto_detect = annotations.get("AutoDetectRelationships", "").lower()

    if auto_detect == "true":
        return ValidationResult(
            rule_id="C02",
            status="NAO_ATENDE",
            evidence="Detecção automática de relacionamentos está habilitada.",
            confidence=1.0,
            source_file="model.bim",
        )

    return ValidationResult(
        rule_id="C02",
        status="ATENDE",
        evidence="Detecção automática de relacionamentos desabilitada ou não configurada.",
        confidence=1.0,
        source_file="model.bim",
    )


# ── C03 ──────────────────────────────────────────────────────────────────────

def validate_c03(model_bim: dict) -> ValidationResult:
    """
    C03 — Auto date/time (tabelas subjacentes) deve estar desabilitado.
    Verifica annotation '__PBI_TimeIntelligenceEnabled' = '0' ou ausente.
    """
    model = _get_model(model_bim)
    annotations = _get_annotations(model)

    time_intel = annotations.get("__PBI_TimeIntelligenceEnabled", "0")

    if time_intel == "1":
        return ValidationResult(
            rule_id="C03",
            status="NAO_ATENDE",
            evidence=(
                "Auto date/time habilitado (__PBI_TimeIntelligenceEnabled=1). "
                "Desative em Opções > Arquivo > Carregamento de Dados."
            ),
            confidence=1.0,
            source_file="model.bim",
        )

    return ValidationResult(
        rule_id="C03",
        status="ATENDE",
        evidence="Auto date/time desabilitado.",
        confidence=1.0,
        source_file="model.bim",
    )


# ── C04 ──────────────────────────────────────────────────────────────────────

def validate_c04(definition_pbir: dict) -> ValidationResult:
    """
    C04 — Exportação de dados deve estar desabilitada.
    Verifica settings.exportDataMode no report.json (formato moderno)
    e reportSettings.exportDataMode no definition.pbir (formato legado).
    """
    # Formato moderno: report.json
    report_settings = definition_pbir.get("_report_settings", {})
    export_mode = report_settings.get("settings", {}).get("exportDataMode", "")

    # Formato legado: definition.pbir
    if not export_mode:
        export_mode = definition_pbir.get("reportSettings", {}).get("exportDataMode", "")

    export_mode_lower = export_mode.lower()

    if export_mode_lower in ("", "disabled", "0", "none"):
        return ValidationResult(
            rule_id="C04",
            status="ATENDE",
            evidence="Exportação de dados desabilitada.",
            confidence=1.0,
            source_file="report.json",
        )

    return ValidationResult(
        rule_id="C04",
        status="NAO_ATENDE",
        evidence=(
            f"Exportação de dados habilitada (exportDataMode={export_mode!r}). "
            "Desative em Opções do relatório."
        ),
        confidence=1.0,
        source_file="report.json",
    )