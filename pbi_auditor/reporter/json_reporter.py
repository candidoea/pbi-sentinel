"""Gera sentinel_report.json e retorna exit code."""
from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path
from pbi_auditor.models import ValidationResult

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
    "M06": "WARNING",
    "C05": "WARNING",
}


class JsonReporter:
    def __init__(
        self,
        results: list[ValidationResult],
        project_name: str = "",
        elapsed: float = 0.0,
        analysis: dict | None = None,
    ):
        self.results = results
        self.project_name = project_name
        self.elapsed = elapsed
        self.analysis = analysis or {}

    def write(self, output_path: Path) -> int:
        """Escreve o JSON e retorna exit code: 0 = aprovado, 1 = reprovado."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        approved = not any(
            r.status == "NAO_ATENDE" and _SEVERITY.get(r.rule_id) == "BLOCKER"
            for r in self.results
        )
        payload = {
            "project_name": self.project_name,
            "generated_at": datetime.now().isoformat(),
            "elapsed_seconds": round(self.elapsed, 1),
            "approved": approved,
            "maturity": self.analysis.get("maturity", {}),
            "executive_summary": self.analysis.get("executive_summary", ""),
            "root_causes": self.analysis.get("root_causes", []),
            "summary": {
                "ATENDE": sum(1 for r in self.results if r.status == "ATENDE"),
                "NAO_ATENDE": sum(1 for r in self.results if r.status == "NAO_ATENDE"),
                "AVISO": sum(1 for r in self.results if r.status == "AVISO"),
                "NA": sum(1 for r in self.results if r.status == "NA"),
            },
            "results": [
                {
                    "rule_id": r.rule_id,
                    "severity": _SEVERITY.get(r.rule_id, "UNKNOWN"),
                    "status": r.status,
                    "evidence": r.evidence or "",
                    "confidence": r.confidence,
                    "source_file": r.source_file,
                }
                for r in self.results
            ],
        }
        output_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return 0 if approved else 1