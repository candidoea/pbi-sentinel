"""Testes unitários — measures_validator (M01–M04)."""
from pbi_auditor.validators.measures_validator import (
    validate_m01, validate_m02, validate_m03, validate_m04,
)


def _model(tables: list = None) -> dict:
    return {"model": {"tables": tables or []}}


def _data_table(name: str, measures: list = None, columns: list = None) -> dict:
    return {
        "name": name,
        "partitions": [{"source": {"expression": "Sql.Database()"}}],
        "measures": measures or [],
        "columns": columns or [],
    }


def _measure_table(name: str = "_Medidas", measures: list = None) -> dict:
    return {
        "name": name,
        "partitions": [{"source": {"expression": ""}}],
        "measures": measures or [{"name": "Total Vendas", "expression": "SUM(factVendas[valor])"}],
        "columns": [],
    }


def _calculated_col(name: str) -> dict:
    return {"name": name, "type": "calculated", "expression": "1+1"}


def _calculated_table(name: str) -> dict:
    return {
        "name": name,
        "partitions": [{"source": {"type": "calculated", "expression": "DATATABLE(...)"}}],
        "columns": [{"name": "col1", "type": "data"}],
    }


# ── M01 ──────────────────────────────────────────────────────────────────────

class TestM01:
    def test_atende_medidas_em_tabela_dedicada(self):
        r = validate_m01(_model([
            _data_table("factVendas"),
            _measure_table(),
        ]))
        assert r.status == "ATENDE"

    def test_nao_atende_medida_em_tabela_de_dados(self):
        r = validate_m01(_model([
            _data_table("factVendas", measures=[{"name": "Total", "expression": "SUM(...)"}]),
        ]))
        assert r.status == "NAO_ATENDE"
        assert "factVendas" in r.evidence

    def test_atende_sem_medidas(self):
        r = validate_m01(_model([_data_table("factVendas")]))
        assert r.status == "ATENDE"


# ── M02 ──────────────────────────────────────────────────────────────────────

class TestM02:
    def test_atende_tabela_medidas_blank(self):
        r = validate_m02(_model([_measure_table()]))
        assert r.status == "ATENDE"

    def test_nao_atende_medidas_com_fonte_de_dados(self):
        r = validate_m02(_model([
            _data_table("factVendas", measures=[{"name": "Total", "expression": "SUM(...)"}]),
        ]))
        assert r.status == "NAO_ATENDE"

    def test_atende_sem_medidas(self):
        r = validate_m02(_model([_data_table("factVendas")]))
        assert r.status == "ATENDE"


# ── M03 ──────────────────────────────────────────────────────────────────────

class TestM03:
    def test_atende_sem_colunas_calculadas(self):
        r = validate_m03(_model([_data_table("factVendas")]))
        assert r.status == "ATENDE"

    def test_nao_atende_coluna_calculada(self):
        r = validate_m03(_model([
            _data_table("factVendas", columns=[_calculated_col("ColCalculada")]),
        ]))
        assert r.status == "NAO_ATENDE"
        assert "factVendas.ColCalculada" in r.evidence

    def test_atende_coluna_normal(self):
        r = validate_m03(_model([
            _data_table("factVendas", columns=[{"name": "valor", "type": "data"}]),
        ]))
        assert r.status == "ATENDE"


# ── M04 ──────────────────────────────────────────────────────────────────────

class TestM04:
    def test_atende_sem_tabelas_calculadas(self):
        r = validate_m04(_model([_data_table("factVendas")]))
        assert r.status == "ATENDE"

    def test_nao_atende_tabela_calculada(self):
        r = validate_m04(_model([_calculated_table("tblCalculada")]))
        assert r.status == "NAO_ATENDE"
        assert "tblCalculada" in r.evidence

    def test_atende_tabela_medidas_nao_e_calculada(self):
        """Tabela de medidas (blank) não deve ser classificada como calculada."""
        r = validate_m04(_model([_measure_table()]))
        assert r.status == "ATENDE"