"""Consolida resultados de todos os validadores."""
from __future__ import annotations
from pathlib import Path

from pbi_auditor.models import ValidationResult
from pbi_auditor.validators.params_validator import (
    validate_p01, validate_p02, validate_p03, validate_p04,
)
from pbi_auditor.validators.rls_validator import validate_r01, validate_r02, validate_r03
from pbi_auditor.validators.dataflow_validator import (
    validate_d01, validate_d02, validate_d03, validate_d04,
)
from pbi_auditor.validators.data_validator import validate_d05
from pbi_auditor.validators.sql_validator import (
    validate_s01, validate_s02, validate_s03,
    validate_s04, validate_s05, validate_s06,
)
from pbi_auditor.validators.incremental_validator import validate_i01
from pbi_auditor.validators.measures_validator import (
    validate_m01, validate_m02, validate_m03, validate_m04,
)
from pbi_auditor.validators.config_validator import (
    validate_c01, validate_c02, validate_c03, validate_c04,
)
from pbi_auditor.validators.visual_validator import (
    validate_v01, validate_v02, validate_v03,
    validate_g01, validate_g02,
    validate_v04_deterministic,
    validate_v05_deterministic,
    validate_v06_deterministic,
)
from pbi_auditor.llm.llm_validator import validate_m05
from pbi_auditor.validators.usage_validator import validate_m06, validate_c05


class Aggregator:
    def __init__(
        self,
        metadata: dict,
        ollama_url: str = "http://localhost:11434",
        check_data: bool = False,
    ):
        self.metadata = metadata
        self.ollama_url = ollama_url
        self.repo_path = Path(metadata.get("repo_path", "."))
        self.check_data = check_data

    def run_all(self) -> list[ValidationResult]:
        bim = self.metadata.get("model_bim", {})
        pbir = self.metadata.get("definition_pbir", {})
        repo = self.repo_path
        visuals = self.metadata.get("visuals", [])
        server = _extract_server(bim)

        results: list[ValidationResult] = []

        # ── Parâmetros ────────────────────────────────────────────────────────
        results += [
            validate_p01(bim),
            validate_p02(bim),
            validate_p03(bim),
            validate_p04(bim),
        ]

        # ── RLS ───────────────────────────────────────────────────────────────
        results += [
            validate_r01(bim),
            validate_r02(bim),
            validate_r03(bim),
        ]

        # ── Dataflows ─────────────────────────────────────────────────────────
        results += [
            validate_d01(bim),
            validate_d02(bim),
            validate_d03(bim),
            validate_d04(bim),
        ]

        # ── SQL ───────────────────────────────────────────────────────────────
        results += [
            validate_s01(bim),
            validate_s02(bim),
            validate_s03(bim),
            validate_s04(bim),
            validate_s05(bim),
            validate_s06(bim),
        ]

        # ── Incremental ───────────────────────────────────────────────────────
        results.append(validate_i01(bim))

        # ── Medidas DAX ───────────────────────────────────────────────────────
        results += [
            validate_m01(bim),
            validate_m02(bim),
            validate_m03(bim),
            validate_m04(bim),
        ]

        # ── Configurações ─────────────────────────────────────────────────────
        results += [
            validate_c01(bim),
            validate_c02(bim),
            validate_c03(bim),
            validate_c04(pbir),
        ]

        # ── Visuais e Layout ──────────────────────────────────────────────────
        results += [
            validate_v01(pbir),
            validate_v02(pbir),
            validate_v03(repo),
        ]

        # ── Git ───────────────────────────────────────────────────────────────
        results += [
            validate_g01(repo),
            validate_g02(repo),
        ]

        # ── LLM (M05) ─────────────────────────────────────────────────────────
        results += validate_m05(bim, self.ollama_url)

        # ── Determinísticos V04, V05, V06 ─────────────────────────────────────
        results.append(validate_v04_deterministic(visuals))
        results.append(validate_v05_deterministic(bim, visuals))
        results.append(validate_v06_deterministic(pbir))

        # ── Uso de medidas e colunas ──────────────────────────────────────────
        results.append(validate_m06(bim, visuals))
        results.append(validate_c05(bim, visuals))

        # ── Integridade referencial D05 (apenas com --check-data) ────────────
        d05_results = validate_d05(bim, server=server, check_data=self.check_data)
        results.extend(d05_results)

        # Extrai dados detalhados de M06, C05, V03 e D05 para o reporter
        usage_detail: dict = {}
        for r in results:
            if r.rule_id in ("M06", "C05", "V03", "D05") and r._extra:
                usage_detail[r.rule_id] = r._extra

        self.metadata["_usage_detail"] = usage_detail

        return results


def _extract_server(model_bim: dict) -> str:
    """Extrai o Server dos parâmetros M (P01)."""
    for expr in model_bim.get("model", {}).get("expressions", []):
        if expr.get("name") == "Server":
            val = expr.get("expression", "CorporateSqlServer")
            return val.strip().strip('"').strip("'")
    return "CorporateSqlServer"