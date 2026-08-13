"""Testes unitários — config_validator (C01–C04) e visual_validator G01, G02."""
from pathlib import Path
import tempfile
from pbi_auditor.validators.config_validator import (
    validate_c01, validate_c02, validate_c03, validate_c04,
)
from pbi_auditor.validators.visual_validator import validate_g01, validate_g02


def _model(annotations: list = None, extra: dict = None) -> dict:
    m = {"model": {"annotations": annotations or [], "tables": []}}
    if extra:
        m["model"].update(extra)
    return m


def _ann(name: str, value: str) -> dict:
    return {"name": name, "value": value}


def _pbir(settings: dict = None) -> dict:
    return {"reportSettings": settings or {}}


# ── C01 ──────────────────────────────────────────────────────────────────────

class TestC01:
    def test_atende_sem_campo(self):
        """Campo ausente → padrão seguro → ATENDE com confidence 0.7."""
        r = validate_c01(_model())
        assert r.status == "ATENDE"

    def test_atende_discourage_true(self):
        """discourageImplicitMeasures = True → Q&A desabilitado → ATENDE."""
        r = validate_c01(_model(extra={"discourageImplicitMeasures": True}))
        assert r.status == "ATENDE"

    def test_nao_atende_discourage_false(self):
        """discourageImplicitMeasures = False → Q&A habilitado → NAO_ATENDE."""
        r = validate_c01(_model(extra={"discourageImplicitMeasures": False}))
        assert r.status == "NAO_ATENDE"

    def test_pbi_query_order_nao_influencia(self):
        """PBI_QueryOrder não indica Q&A habilitado — deve ATENDE."""
        r = validate_c01(_model([_ann("PBI_QueryOrder", "1")]))
        assert r.status == "ATENDE"


# ── C02 ──────────────────────────────────────────────────────────────────────

class TestC02:
    def test_atende_sem_annotation(self):
        r = validate_c02(_model())
        assert r.status == "ATENDE"

    def test_nao_atende_auto_detect_true(self):
        r = validate_c02(_model([_ann("AutoDetectRelationships", "true")]))
        assert r.status == "NAO_ATENDE"

    def test_atende_auto_detect_false(self):
        r = validate_c02(_model([_ann("AutoDetectRelationships", "false")]))
        assert r.status == "ATENDE"


# ── C03 ──────────────────────────────────────────────────────────────────────

class TestC03:
    def test_atende_sem_annotation(self):
        r = validate_c03(_model())
        assert r.status == "ATENDE"

    def test_atende_time_intel_zero(self):
        r = validate_c03(_model([_ann("__PBI_TimeIntelligenceEnabled", "0")]))
        assert r.status == "ATENDE"

    def test_nao_atende_time_intel_um(self):
        r = validate_c03(_model([_ann("__PBI_TimeIntelligenceEnabled", "1")]))
        assert r.status == "NAO_ATENDE"


# ── C04 ──────────────────────────────────────────────────────────────────────

class TestC04:
    def test_atende_disabled(self):
        r = validate_c04(_pbir({"exportDataMode": "disabled"}))
        assert r.status == "ATENDE"

    def test_atende_sem_configuracao(self):
        r = validate_c04(_pbir())
        assert r.status == "ATENDE"

    def test_nao_atende_enabled(self):
        r = validate_c04(_pbir({"exportDataMode": "enabled"}))
        assert r.status == "NAO_ATENDE"
        assert "enabled" in r.evidence


# ── G01 ──────────────────────────────────────────────────────────────────────

class TestG01:
    def test_atende_linhas_presentes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / ".gitignore").write_text(
                "**/.pbi/localSettings.json\n**/.pbi/cache.abf\n",
                encoding="utf-8",
            )
            r = validate_g01(path)
            assert r.status == "ATENDE"

    def test_nao_atende_linha_faltando(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / ".gitignore").write_text(
                "**/.pbi/localSettings.json\n",
                encoding="utf-8",
            )
            r = validate_g01(path)
            assert r.status == "NAO_ATENDE"
            assert "cache.abf" in r.evidence

    def test_nao_atende_sem_gitignore(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = validate_g01(Path(tmp))
            assert r.status == "NAO_ATENDE"


# ── G02 ──────────────────────────────────────────────────────────────────────

class TestG02:
    def test_atende_nomenclatura_correta(self):
        r = validate_g02(Path("Acme - Relatório de Vendas"))
        assert r.status == "ATENDE"

    def test_nao_atende_sem_separador(self):
        r = validate_g02(Path("RelatorioVendas"))
        assert r.status == "NAO_ATENDE"

    def test_atende_com_espacos(self):
        r = validate_g02(Path("Acme Brasil - Dashboard Operacional"))
        assert r.status == "ATENDE"