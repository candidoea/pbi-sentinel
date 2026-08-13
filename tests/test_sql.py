"""Testes unitários — sql_validator (S01–S06)."""
from pbi_auditor.validators.sql_validator import (
    validate_s01, validate_s02, validate_s03,
    validate_s04, validate_s05, validate_s06,
)


def _model(tables: list = None) -> dict:
    return {"model": {"tables": tables or [], "expressions": []}}


def _sql_table(name: str, expr: str) -> dict:
    return {
        "name": name,
        "partitions": [{"source": {"expression": f"Sql.Database(...)\n{expr}"}}],
    }


def _dim_table(name: str = "dimCompanyDate") -> dict:
    """Tabela sem SQL nativo — usa Dataflow."""
    return {
        "name": name,
        "partitions": [{"source": {"expression": "PowerPlatform.Dataflows(null)"}}],
    }


_ISOLATION = "SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED"
_MULTISUBNET = "MultiSubnetFailover=true"
_NAVPROPS = "CreateNavigationProperties=false"
_VALID_SQL = f"{_ISOLATION}\nSELECT * FROM tabela"


# ── S01 ──────────────────────────────────────────────────────────────────────

class TestS01:
    def test_atende(self):
        r = validate_s01(_model([_sql_table("factVendas", _VALID_SQL)]))
        assert r.status == "ATENDE"

    def test_nao_atende_ausente(self):
        r = validate_s01(_model([_sql_table("factVendas", "SELECT * FROM tabela")]))
        assert r.status == "NAO_ATENDE"
        assert "factVendas" in r.evidence

    def test_na_sem_sql(self):
        r = validate_s01(_model([_dim_table()]))
        assert r.status == "NA"

    def test_nao_atende_apenas_em_uma_tabela(self):
        tables = [
            _sql_table("factVendas", _VALID_SQL),
            _sql_table("factChamadas", "SELECT * FROM outra"),
        ]
        r = validate_s01(_model(tables))
        assert r.status == "NAO_ATENDE"
        assert "factChamadas" in r.evidence


# ── S02 ──────────────────────────────────────────────────────────────────────

class TestS02:
    def test_atende(self):
        r = validate_s02(_model([_sql_table("factVendas", f"Sql.Database([{_MULTISUBNET}])")]))
        assert r.status == "ATENDE"

    def test_nao_atende(self):
        r = validate_s02(_model([_sql_table("factVendas", "Sql.Database()")]))
        assert r.status == "NAO_ATENDE"

    def test_na_sem_sql(self):
        r = validate_s02(_model([_dim_table()]))
        assert r.status == "NA"


# ── S03 ──────────────────────────────────────────────────────────────────────

class TestS03:
    def test_atende(self):
        r = validate_s03(_model([_sql_table("factVendas", f"Sql.Database([{_NAVPROPS}])")]))
        assert r.status == "ATENDE"

    def test_nao_atende(self):
        r = validate_s03(_model([_sql_table("factVendas", "Sql.Database()")]))
        assert r.status == "NAO_ATENDE"

    def test_na_sem_sql(self):
        r = validate_s03(_model([_dim_table()]))
        assert r.status == "NA"


# ── S04 ──────────────────────────────────────────────────────────────────────

class TestS04:
    def test_atende_sem_cte(self):
        r = validate_s04(_model([_sql_table("factVendas", "SELECT * FROM tabela")]))
        assert r.status == "ATENDE"

    def test_nao_atende_cte(self):
        expr = "WITH cte AS (SELECT * FROM tabela) SELECT * FROM cte"
        r = validate_s04(_model([_sql_table("factVendas", expr)]))
        assert r.status == "NAO_ATENDE"

    def test_nao_atende_tabela_temporaria(self):
        expr = "SELECT * INTO #TempTable FROM tabela"
        r = validate_s04(_model([_sql_table("factVendas", expr)]))
        assert r.status == "NAO_ATENDE"

    def test_nao_atende_exec(self):
        expr = "EXEC sp_minhaproc"
        r = validate_s04(_model([_sql_table("factVendas", expr)]))
        assert r.status == "NAO_ATENDE"

    def test_na_sem_sql(self):
        r = validate_s04(_model([_dim_table()]))
        assert r.status == "NA"


# ── S05 ──────────────────────────────────────────────────────────────────────

class TestS05:
    def test_atende_sem_directquery(self):
        table = {"name": "factVendas", "partitions": [{"mode": "import"}]}
        r = validate_s05(_model([table]))
        assert r.status == "ATENDE"

    def test_nao_atende_directquery(self):
        table = {"name": "factVendas", "partitions": [{"mode": "directQuery"}]}
        r = validate_s05(_model([table]))
        assert r.status == "NAO_ATENDE"
        assert "factVendas" in r.evidence

    def test_atende_sem_mode_definido(self):
        table = {"name": "factVendas", "partitions": [{}]}
        r = validate_s05(_model([table]))
        assert r.status == "ATENDE"


# ── S06 ──────────────────────────────────────────────────────────────────────

class TestS06:
    def test_atende_operadores_corretos(self):
        expr = "WHERE Data >= RangeStart AND Data < RangeEnd"
        r = validate_s06(_model([_sql_table("factVendas", expr)]))
        assert r.status == "ATENDE"

    def test_nao_atende_operador_errado(self):
        expr = "WHERE Data > RangeStart AND Data <= RangeEnd"
        r = validate_s06(_model([_sql_table("factVendas", expr)]))
        assert r.status == "NAO_ATENDE"

    def test_na_sem_range(self):
        r = validate_s06(_model([_sql_table("factVendas", "SELECT * FROM tabela")]))
        assert r.status == "NA"

    def test_na_sem_sql(self):
        r = validate_s06(_model([_dim_table()]))
        assert r.status == "NA"