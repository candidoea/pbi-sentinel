"""Extrai metadados dos arquivos .pbip — suporta BIM e TMDL."""
from __future__ import annotations
from pathlib import Path
import json
from pbi_auditor.parser.tmdl_reader import read_tmdl_model


class MetadataParser:
    def __init__(self, repo_path: Path):
        self.repo_path = Path(repo_path)

    def _find_file(self, pattern: str) -> Path | None:
        matches = list(self.repo_path.rglob(pattern))
        return matches[0] if matches else None

    def _find_dir(self, pattern: str) -> Path | None:
        matches = [p for p in self.repo_path.rglob(pattern) if p.is_dir()]
        return matches[0] if matches else None

    def _load_json(self, path: Path) -> dict:
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except UnicodeDecodeError:
            with open(path, encoding="latin-1") as f:
                return json.load(f)

    def _load_model_bim(self) -> dict:
        bim_path = self._find_file("model.bim")
        if bim_path:
            return self._load_json(bim_path)
        semantic_dir = self._find_dir("*.SemanticModel")
        if semantic_dir:
            return read_tmdl_model(semantic_dir)
        return {}

    def _load_definition_pbir(self) -> dict:
        pbir_path = self._find_file("definition.pbir")
        if pbir_path:
            return self._load_json(pbir_path)
        return {}

    def _load_report_settings(self) -> dict:
        report_json = self._find_file("definition/report.json")
        if report_json:
            return self._load_json(report_json)
        return {}

    def _load_pages(self, definition_pbir: dict) -> list[dict]:
        pages = definition_pbir.get("sections", definition_pbir.get("pages", []))
        if pages:
            return pages

        report_dir = self._find_dir("*.Report")
        if not report_dir:
            return []

        pages_dir = report_dir / "definition" / "pages"
        if not pages_dir.exists():
            return []

        loaded: list[dict] = []
        for page_dir in sorted(pages_dir.iterdir()):
            if not page_dir.is_dir():
                continue
            page_json = page_dir / "page.json"
            if page_json.exists():
                data = self._load_json(page_json)
                loaded.append({
                    "displayName": data.get("displayName", page_dir.name),
                    "displayOption": data.get("displayOption", ""),
                    "name": page_dir.name,
                })
                continue
            report_json = page_dir / "report.json"
            if report_json.exists():
                data = self._load_json(report_json)
                loaded.append({
                    "displayName": data.get("displayName", page_dir.name),
                    "displayOption": data.get("displayOption", ""),
                    "name": page_dir.name,
                })
        return loaded

    def extract(self) -> dict:
        model_bim = self._load_model_bim()
        definition_pbir = self._load_definition_pbir()
        pages = self._load_pages(definition_pbir)
        report_settings = self._load_report_settings()

        if pages and "sections" not in definition_pbir:
            definition_pbir["sections"] = pages

        if report_settings:
            definition_pbir["_report_settings"] = report_settings

        # Injeta repo_path no model_bim para acesso a arquivos do relatório nos validadores
        if model_bim:
            model_bim["_repo_path"] = str(self.repo_path)

        metadata: dict = {
            "repo_path": str(self.repo_path),
            "project_name": self.repo_path.name,
            "model_bim": model_bim,
            "definition_pbir": definition_pbir,
            "visuals": [],
            "gitignore_content": "",
            "mashup_expressions": [],
        }

        for visual_file in self.repo_path.rglob("visual.json"):
            try:
                with open(visual_file, encoding="utf-8") as f:
                    content = json.load(f)
                    metadata["visuals"].append({
                        "page": visual_file.parent.parent.parent.name,
                        "visual_id": visual_file.parent.name,
                        "file": str(visual_file),
                        "content": content,
                        "is_hidden": content.get("isHidden", False),
                    })
            except Exception:
                pass

        gitignore = self.repo_path / ".gitignore"
        if gitignore.exists():
            metadata["gitignore_content"] = gitignore.read_text(encoding="utf-8")

        return metadata