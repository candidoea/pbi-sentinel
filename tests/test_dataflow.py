"""Testes unitários — dataflow_validator (D01–D04)."""
from pbi_auditor.validators.dataflow_validator import (
    validate_d01, validate_d02, validate_d03, validate_d04,
)


def _model(tables: list = None) -> dict:
    return {"model": {"tables": tables or [], "expressions": []}}


def _table(name: str, expr: str, extra: dict = None) -> dict:
    t = {
        "name": name,
        "partitions": [{"source": {"expression": expr}}],
    }
    if extra:
        t.update(extra)
    return t


_DATAFLOW_EXPR = 'PowerPlatform.Dataflows(null){[entity="dimCompanyDate"]}'
_SQL_EXPR = "Sql.Database(Server, Database)"
_MIXED_EXPR = (
    'let src = PowerPlatform.Dataflows(null), '
    'merged = Table.NestedJoin(src, Sql.Database(x,y)) in merged'
)


# ── D01 ──────────────────────────────────────────────────────────────────────

class TestD01:
    def test_atende_dim_via_dataflow(self):
        r = validate_d01(_model([_table("dimCompanyDate", _DATAFLOW_EXPR)]))
        assert r.status == "ATENDE"

    def test_nao_atende_dim_via_sql(self):
        r = validate_d01(_model([_table("dimClientes", _SQL_EXPR)]))
        assert r.status == "NAO_ATENDE"
        assert "dimClientes" in r.evidence

    def test_atende_fact_via_sql(self):
        """Tabelas fato podem usar SQL — apenas dims são verificadas."""
        r = validate_d01(_model([_table("factVendas", _SQL_EXPR)]))
        assert r.status == "ATENDE"

    def test_atende_sem_tabelas(self):
        r = validate_d01(_model())
        assert r.status == "ATENDE"


# ── D02 ──────────────────────────────────────────────────────────────────────

class TestD02:
    def test_atende_sem_mescla(self):
        r = validate_d02(_model([
            _table("dimCompanyDate", _DATAFLOW_EXPR),
            _table("factVendas", _SQL_EXPR),
        ]))
        assert r.status == "ATENDE"

    def test_nao_atende_mescla_na_mesma_partition(self):
        r = validate_d02(_model([_table("dimMesclada", _MIXED_EXPR)]))
        assert r.status == "NAO_ATENDE"
        assert "dimMesclada" in r.evidence

    def test_atende_sem_tabelas(self):
        r = validate_d02(_model())
        assert r.status == "ATENDE"


# ── D03 ──────────────────────────────────────────────────────────────────────

class TestD03:
    def test_atende_referencia_presente(self):
        r = validate_d03(_model([_table("dimCompanyDate", _DATAFLOW_EXPR)]))
        assert r.status == "ATENDE"

    def test_nao_atende_sem_referencia(self):
        r = validate_d03(_model([_table("factVendas", _SQL_EXPR)]))
        assert r.status == "NAO_ATENDE"

    def test_nao_atende_sem_tabelas(self):
        r = validate_d03(_model())
        assert r.status == "NAO_ATENDE"

    def test_atende_case_insensitive(self):
        r = validate_d03(_model([_table("dimcompanydate", 'entity="dimcompanydate"')]))
        assert r.status == "ATENDE"


# ── D04 ──────────────────────────────────────────────────────────────────────

class TestD04:
    def test_atende_is_date_table(self):
        table = _table("dimCompanyDate", _DATAFLOW_EXPR, {"isDateTable": True})
        r = validate_d04(_model([table]))
        assert r.status == "ATENDE"

    def test_atende_annotation_temporal(self):
        table = _table("dimCompanyDate", _DATAFLOW_EXPR, {
            "annotations": [{"name": "__PBI_TemporalBaseColumn", "value": "Data"}]
        })
        r = validate_d04(_model([table]))
        assert r.status == "ATENDE"

    def test_nao_atende_sem_marcacao(self):
        table = _table("dimCompanyDate", _DATAFLOW_EXPR)
        r = validate_d04(_model([table]))
        assert r.status == "NAO_ATENDE"

    def test_nao_atende_sem_tabela_data(self):
        r = validate_d04(_model([_table("factVendas", _SQL_EXPR)]))
        assert r.status == "NAO_ATENDE"

    def test_atende_annotation_isDateTable(self):
        table = _table("dimCompanyDate", _DATAFLOW_EXPR, {
            "annotations": [{"name": "isDateTable", "value": "True"}]
        })
        r = validate_d04(_model([table]))
        assert r.status == "ATENDE"