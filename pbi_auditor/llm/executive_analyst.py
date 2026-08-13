"""Análise executiva — score determinístico + resumo Python + diagnóstico LLM."""
from __future__ import annotations
from pbi_auditor.models import ValidationResult
from pbi_auditor.llm.prompts import prompt_root_cause

_SEVERITY = {
    "P01": "BLOCKER", "P02": "BLOCKER", "P03": "BLOCKER", "P04": "BLOCKER",
    "R01": "BLOCKER", "R02": "BLOCKER", "R03": "BLOCKER",
    "D01": "BLOCKER", "D02": "BLOCKER", "D03": "BLOCKER", "D04": "WARNING",
    "S01": "BLOCKER", "S02": "BLOCKER", "S03": "BLOCKER",
    "S04": "BLOCKER", "S05": "BLOCKER", "S06": "BLOCKER",
    "I01": "BLOCKER",
    "M01": "BLOCKER", "M02": "BLOCKER", "M03": "BLOCKER",
    "M04": "BLOCKER", "M05": "WARNING",
    "C01": "BLOCKER", "C02": "WARNING", "C03": "BLOCKER", "C04": "BLOCKER",
    "V01": "BLOCKER", "V02": "WARNING", "V03": "WARNING",
    "V04": "WARNING", "V05": "WARNING", "V06": "WARNING",
    "G01": "BLOCKER", "G02": "WARNING",
}

_CLASSIFICATION = [
    (86, "Excelente"),
    (66, "Maduro"),
    (41, "Em desenvolvimento"),
    (0,  "Inicial"),
]


def _is_approved(results: list[ValidationResult]) -> bool:
    return not any(
        r.status == "NAO_ATENDE" and _SEVERITY.get(r.rule_id) == "BLOCKER"
        for r in results
    )


def _compute_maturity(results: list[ValidationResult]) -> dict:
    """
    Score de maturidade revisado (v0.8.5).

    Regras de contagem:
      - ATENDE: conta como atendida (conformidade plena)
      - AVISO:  conta como atendida (conformidade com confiança reduzida — não é falha)
      - NAO_ATENDE BLOCKER: não conta + penalidade de 5 pontos
      - NAO_ATENDE WARNING: não conta, sem penalidade adicional
      - N/A: excluído do total aplicável
    """
    aplicaveis = [r for r in results if r.status != "N/A"]
    total = len(aplicaveis)

    if total == 0:
        return {"score": 0, "classification": "Inicial", "nao_atende_blocker": 0}

    # ATENDE e AVISO ambos contam como atendidos
    atendidas = sum(
        1 for r in aplicaveis
        if r.status in ("ATENDE", "AVISO")
    )

    blockers_falhos = sum(
        1 for r in aplicaveis
        if r.status == "NAO_ATENDE" and _SEVERITY.get(r.rule_id) == "BLOCKER"
    )

    base = (atendidas / total) * 100
    penalidade = blockers_falhos * 5
    score = max(0, round(base - penalidade))

    classification = "Inicial"
    for threshold, label in _CLASSIFICATION:
        if score >= threshold:
            classification = label
            break

    return {
        "score": score,
        "classification": classification,
        "nao_atende_blocker": blockers_falhos,
    }


def _build_executive_summary(
    project_name: str,
    results: list[ValidationResult],
    maturity: dict,
    approved: bool,
) -> str:
    """Resumo executivo determinístico em Python — sem LLM."""
    verdict = "aprovado" if approved else "reprovado"
    score = maturity["score"]
    classification = maturity["classification"]
    nao_atende_blocker = maturity["nao_atende_blocker"]

    blockers = [
        r for r in results
        if r.status == "NAO_ATENDE" and _SEVERITY.get(r.rule_id) == "BLOCKER"
    ]
    warnings_nao_atende = [
        r for r in results
        if r.status == "NAO_ATENDE" and _SEVERITY.get(r.rule_id) == "WARNING"
    ]
    warnings_aviso = [
        r for r in results
        if r.status == "AVISO" and _SEVERITY.get(r.rule_id) == "WARNING"
    ]

    # Frase 1 — resultado e score
    frase1 = (
        f"O projeto {project_name} foi {verdict} na auditoria de deploy, "
        f"obtendo score de maturidade {score}/100 ({classification})."
    )

    # Frase 2 — BLOCKERs
    if not blockers:
        frase2 = "Nenhum item BLOCKER foi identificado."
    else:
        itens = "; ".join(
            f"{r.rule_id}: {(r.evidence or '').rstrip('.')}"
            for r in blockers
        )
        frase2 = (
            f"{'Foi identificado' if nao_atende_blocker == 1 else 'Foram identificados'} "
            f"{nao_atende_blocker} "
            f"item{'' if nao_atende_blocker == 1 else 's'} "
            f"BLOCKER que impedem o deploy: {itens}."
        )

    # Frase 3 — ação necessária + WARNINGs em NAO_ATENDE
    partes: list[str] = []

    if blockers:
        ids_blocker = ", ".join(r.rule_id for r in blockers)
        partes.append(
            f"Para aprovação do deploy, é necessário corrigir os itens {ids_blocker}"
        )

    if warnings_nao_atende:
        # Separa M06/C05 (análise estática) dos demais (determinísticos)
        estaticos = [r for r in warnings_nao_atende if r.rule_id in ("M06", "C05")]
        deterministicos = [r for r in warnings_nao_atende if r.rule_id not in ("M06", "C05")]

        if deterministicos:
            ids = ", ".join(r.rule_id for r in deterministicos)
            partes.append(f"corrigir os itens {ids}")

        if estaticos:
            ids = ", ".join(r.rule_id for r in estaticos)
            partes.append(
                f"validar os itens {ids} via Measure Killer "
                f"(análise estática — possibilidade de falso negativo)"
            )

    if warnings_aviso:
        ids = ", ".join(r.rule_id for r in warnings_aviso)
        partes.append(f"revisar os avisos {ids}")

    if partes:
        frase3 = "; ".join(partes) + "."
        frase3 = frase3[0].upper() + frase3[1:]
    elif not blockers:
        frase3 = "O projeto está em conformidade com todas as regras de deploy."
    else:
        frase3 = ""

    return f"{frase1} {frase2} {frase3}".strip()


def generate_executive_analysis(
    results: list,
    project_name: str,
    ollama_url: str,
    model: str = "llama3.2:1b",
) -> dict:
    from pbi_auditor.llm.ollama_client import OllamaClient

    client = OllamaClient(base_url=ollama_url, model=model)

    maturity = _compute_maturity(results)
    approved = _is_approved(results)
    executive_summary = _build_executive_summary(project_name, results, maturity, approved)

    blockers_failed = [
        r for r in results
        if r.status == "NAO_ATENDE" and _SEVERITY.get(r.rule_id) == "BLOCKER"
    ]

    root_causes: list[dict] = []
    for r in blockers_failed:
        if client.budget_exceeded:
            root_causes.append({
                "rule_id": r.rule_id,
                "evidence": r.evidence,
                "diagnosis": (
                    f"Budget LLM esgotado ({client.elapsed:.0f}s acumulados). "
                    "Diagnóstico pulado — revise manualmente."
                ),
            })
            continue

        prompt = prompt_root_cause(r.rule_id, r.evidence or "", project_name)
        diagnosis = client.generate_text(prompt, model=model)

        root_causes.append({
            "rule_id": r.rule_id,
            "evidence": r.evidence,
            "diagnosis": diagnosis or "Diagnóstico não gerado.",
        })

    budget = client._budget
    elapsed = client.elapsed
    budget_note = ""
    if client.budget_exceeded:
        budget_note = (
            f" Budget LLM de {budget}s atingido ({elapsed:.0f}s acumulados) — "
            "diagnósticos restantes pulados."
        )

    return {
        "maturity": maturity,
        "executive_summary": executive_summary + budget_note,
        "root_causes": root_causes,
        "approved": approved,
        "llm_elapsed": elapsed,
        "llm_budget_exceeded": client.budget_exceeded,
    }