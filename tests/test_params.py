"""Testes unitários — params_validator (P01, P02, P03, P04)."""
from pbi_auditor.validators.params_validator import validate_p01, validate_p02, validate_p03, validate_p04


def _model(expressions: list[dict]) -> dict:
    """Monta um model.bim mínimo com as expressions fornecidas."""
    return {"model": {"expressions": expressions, "tables": []}}


def _expr(name: str, value: str) -> dict:
    return {"name": name, "expression": value}


# ── P01 ──────────────────────────────────────────────────────────────────────

class TestP01:
    def test_atende_valor_correto(self):
        model = _model([_expr("Server", '"CorporateSqlServer"')])
        r = validate_p01(model)
        assert r.status == "ATENDE"
        assert r.confidence == 1.0

    def test_nao_atende_valor_errado(self):
        model = _model([_expr("Server", '"DevServer"')])
        r = validate_p01(model)
        assert r.status == "NAO_ATENDE"
        assert "DevServer" in r.evidence

    def test_nao_atende_parametro_ausente(self):
        model = _model([])
        r = validate_p01(model)
        assert r.status == "NAO_ATENDE"
        assert "não encontrado" in r.evidence

    def test_atende_case_insensitive(self):
        model = _model([_expr("Server", '"corporatesqlserver"')])
        r = validate_p01(model)
        assert r.status == "ATENDE"


# ── P02 ──────────────────────────────────────────────────────────────────────

class TestP02:
    def test_atende_valor_correto(self):
        model = _model([_expr("Database", '"CorporateDatabase"')])
        r = validate_p02(model)
        assert r.status == "ATENDE"

    def test_nao_atende_valor_errado(self):
        model = _model([_expr("Database", '"DevDB"')])
        r = validate_p02(model)
        assert r.status == "NAO_ATENDE"
        assert "DevDB" in r.evidence

    def test_nao_atende_parametro_ausente(self):
        model = _model([])
        r = validate_p02(model)
        assert r.status == "NAO_ATENDE"

    def test_atende_case_insensitive(self):
        model = _model([_expr("Database", '"corporatedatabase"')])
        r = validate_p02(model)
        assert r.status == "ATENDE"


# ── P03 ──────────────────────────────────────────────────────────────────────

class TestP03:
    def test_atende_period_months(self):
        model = _model([_expr("PeriodMonths", "6")])
        r = validate_p03(model)
        assert r.status == "ATENDE"
        assert "PeriodMonths" in r.evidence

    def test_atende_period_years(self):
        model = _model([_expr("PeriodYears", "2")])
        r = validate_p03(model)
        assert r.status == "ATENDE"

    def test_nao_atende_ausente(self):
        model = _model([])
        r = validate_p03(model)
        assert r.status == "NAO_ATENDE"
        assert "período" in r.evidence

    def test_nao_atende_valor_nao_numerico(self):
        model = _model([_expr("PeriodMonths", "seis")])
        r = validate_p03(model)
        assert r.status == "NAO_ATENDE"
        assert "não numérico" in r.evidence

    def test_atende_ambos_presentes(self):
        model = _model([
            _expr("PeriodMonths", "6"),
            _expr("PeriodYears", "1"),
        ])
        r = validate_p03(model)
        assert r.status == "ATENDE"


def _fact_table(name: str = "factVendas") -> dict:
    return {"name": name, "partitions": []}


def _hist_table(name: str = "histCorpData") -> dict:
    return {"name": name, "partitions": []}


class TestP04:
    def test_atende_com_fact_e_range(self):
        model = {
            "model": {
                "expressions": [
                    _expr("RangeStart", "2024-01-01"),
                    _expr("RangeEnd", "2024-12-31"),
                ],
                "tables": [_fact_table()],
            }
        }
        r = validate_p04(model)
        assert r.status == "ATENDE"

    def test_nao_atende_fact_sem_range(self):
        model = {
            "model": {
                "expressions": [],
                "tables": [_fact_table()],
            }
        }
        r = validate_p04(model)
        assert r.status == "NAO_ATENDE"
        assert "RangeEnd" in r.evidence or "RangeStart" in r.evidence

    def test_nao_atende_fact_range_parcial(self):
        model = {
            "model": {
                "expressions": [_expr("RangeStart", "2024-01-01")],
                "tables": [_fact_table()],
            }
        }
        r = validate_p04(model)
        assert r.status == "NAO_ATENDE"
        assert "RangeEnd" in r.evidence

    def test_nao_atende_range_sem_fact(self):
        model = {
            "model": {
                "expressions": [
                    _expr("RangeStart", "2024-01-01"),
                    _expr("RangeEnd", "2024-12-31"),
                ],
                "tables": [{"name": "dimCompanyDate", "partitions": []}],
            }
        }
        r = validate_p04(model)
        assert r.status == "NAO_ATENDE"
        assert "não deve ser configurada" in r.evidence

    def test_na_sem_fact_sem_range(self):
        model = {
            "model": {
                "expressions": [],
                "tables": [{"name": "dimCompanyDate", "partitions": []}],
            }
        }
        r = validate_p04(model)
        assert r.status == "NA"

    def test_atende_tabela_historica(self):
        model = {
            "model": {
                "expressions": [
                    _expr("RangeStart", "2024-01-01"),
                    _expr("RangeEnd", "2024-12-31"),
                ],
                "tables": [_hist_table()],
            }
        }
        r = validate_p04(model)
        assert r.status == "ATENDE"        