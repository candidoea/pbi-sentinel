"""Testes unitários — incremental_validator (I01)."""
from pbi_auditor.validators.incremental_validator import validate_i01


def _model(tables: list = None) -> dict:
    return {"model": {"tables": tables or []}}


def _fact(name: str = "factVendas", extra: dict = None) -> dict:
    t = {"name": name, "partitions": [{"source": {"expression": "Sql.Database()"}}]}
    if extra:
        t.update(extra)
    return t


def _dim(name: str = "dimCompanyDate") -> dict:
    return {"name": name, "partitions": [{"source": {"expression": "PowerPlatform.Dataflows()"}}]}


class TestI01:
    def test_na_sem_fact(self):
        r = validate_i01(_model([_dim()]))
        assert r.status == "NA"

    def test_nao_atende_fact_sem_incremental(self):
        r = validate_i01(_model([_fact()]))
        assert r.status == "NAO_ATENDE"
        assert "factVendas" in r.evidence

    def test_atende_com_refresh_policy(self):
        r = validate_i01(_model([_fact(extra={"refreshPolicy": {"rollingWindowGranularity": "month"}})]))
        assert r.status == "ATENDE"

    def test_atende_com_annotation(self):
        r = validate_i01(_model([_fact(extra={
            "annotations": [{"name": "IncrementalGranularity", "value": "Day"}]
        })]))
        assert r.status == "ATENDE"

    def test_nao_atende_apenas_um_sem_incremental(self):
        tables = [
            _fact("factVendas", {"refreshPolicy": {"rollingWindowGranularity": "month"}}),
            _fact("factChamadas"),
        ]
        r = validate_i01(_model(tables))
        assert r.status == "NAO_ATENDE"
        assert "factChamadas" in r.evidence

    def test_atende_tabela_historica(self):
        r = validate_i01(_model([_fact("histCorpData", {"refreshPolicy": {}})]))
        assert r.status == "ATENDE"