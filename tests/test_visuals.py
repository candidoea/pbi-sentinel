"""Testes unitários — visual_validator (V01, V02, V03)."""
from pbi_auditor.validators.visual_validator import validate_v01, validate_v02


def _pbir(settings: dict = None, pages: list = None) -> dict:
    return {
        "reportSettings": settings or {},
        "sections": pages or [],
    }


def _page(name: str, display: str) -> dict:
    return {"displayName": name, "displayOption": display}


# ── V01 ──────────────────────────────────────────────────────────────────────

class TestV01:
    def test_atende_filter_pane_false(self):
        r = validate_v01(_pbir({"filterPaneEnabled": False}))
        assert r.status == "ATENDE"

    def test_nao_atende_filter_pane_true(self):
        r = validate_v01(_pbir({"filterPaneEnabled": True}))
        assert r.status == "NAO_ATENDE"

    def test_nao_atende_sem_configuracao(self):
        r = validate_v01(_pbir())
        assert r.status == "NAO_ATENDE"


# ── V02 ──────────────────────────────────────────────────────────────────────

class TestV02:
    def test_atende_todas_fit_to_width(self):
        pages = [_page("Página 1", "FitToWidth"), _page("Página 2", "FitToWidth")]
        r = validate_v02(_pbir(pages=pages))
        assert r.status == "ATENDE"

    def test_nao_atende_pagina_diferente(self):
        pages = [_page("Página 1", "FitToWidth"), _page("Página 2", "ActualSize")]
        r = validate_v02(_pbir(pages=pages))
        assert r.status == "NAO_ATENDE"
        assert "Página 2" in r.evidence

    def test_na_sem_paginas(self):
        r = validate_v02(_pbir())
        assert r.status == "NA"