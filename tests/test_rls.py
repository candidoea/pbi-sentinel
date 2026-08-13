"""Testes unitários — rls_validator (R01, R02, R03)."""
from pbi_auditor.validators.rls_validator import validate_r01, validate_r02, validate_r03


def _model(tables: list = None, roles: list = None) -> dict:
    return {
        "model": {
            "tables": tables or [],
            "roles": roles or [],
        }
    }


def _table_with_partition(expr: str, name: str = "RlsUserRoles") -> dict:
    return {
        "name": name,
        "partitions": [{"source": {"expression": expr}}],
    }


def _role(name: str, filter_expr: str = "") -> dict:
    return {
        "name": name,
        "tablePermissions": [{"filterExpression": filter_expr}],
    }


# ── R01 ──────────────────────────────────────────────────────────────────────

class TestR01:
    def test_atende_referencia_presente(self):
        table = _table_with_partition(
            'PowerPlatform.Dataflows(null){[entity="RlsUserRoles"]}'
        )
        r = validate_r01(_model(tables=[table]))
        assert r.status == "ATENDE"

    def test_nao_atende_sem_referencia(self):
        table = _table_with_partition(
            'PowerPlatform.Dataflows(null){[entity="dimCompanyDate"]}',
            name="dimCompanyDate",
        )
        r = validate_r01(_model(tables=[table]))
        assert r.status == "NAO_ATENDE"

    def test_nao_atende_sem_tabelas(self):
        r = validate_r01(_model())
        assert r.status == "NAO_ATENDE"

    def test_atende_case_insensitive(self):
        table = _table_with_partition('entity="rlsuserroles"')
        r = validate_r01(_model(tables=[table]))
        assert r.status == "ATENDE"

    def test_atende_expressao_como_lista(self):
        table = {
            "name": "RlsUserRoles",
            "partitions": [{
                "source": {
                    "expression": [
                        'let Source = PowerPlatform.Dataflows(null),',
                        '    data = Source{[entity="RlsUserRoles"]}',
                        'in data',
                    ]
                }
            }],
        }
        r = validate_r01(_model(tables=[table]))
        assert r.status == "ATENDE"


# ── R02 ──────────────────────────────────────────────────────────────────────

class TestR02:
    def test_atende_uma_role(self):
        r = validate_r02(_model(roles=[_role("RLS_Padrao")]))
        assert r.status == "ATENDE"
        assert "RLS_Padrao" in r.evidence

    def test_atende_multiplas_roles(self):
        r = validate_r02(_model(roles=[_role("RLS_Padrao"), _role("RLS_Admin")]))
        assert r.status == "ATENDE"
        assert "RLS_Admin" in r.evidence

    def test_nao_atende_sem_roles(self):
        r = validate_r02(_model())
        assert r.status == "NAO_ATENDE"
        assert "model.roles" in r.evidence


# ── R03 ──────────────────────────────────────────────────────────────────────

class TestR03:
    def test_atende_username_presente(self):
        r = validate_r03(_model(roles=[
            _role("RLS_Padrao", '[login_id] = USERNAME()')
        ]))
        assert r.status == "ATENDE"

    def test_atende_username_case_insensitive(self):
        r = validate_r03(_model(roles=[
            _role("RLS_Padrao", '[login_id] = username()')
        ]))
        assert r.status == "ATENDE"

    def test_nao_atende_sem_username(self):
        r = validate_r03(_model(roles=[
            _role("RLS_Padrao", '[ccms_id] = 1')
        ]))
        assert r.status == "NAO_ATENDE"
        assert "USERNAME()" in r.evidence

    def test_nao_atende_sem_roles(self):
        r = validate_r03(_model())
        assert r.status == "NAO_ATENDE"

    def test_atende_username_em_segunda_role(self):
        r = validate_r03(_model(roles=[
            _role("RLS_Estatico", '[ccms_id] = 1'),
            _role("RLS_Dinamico", '[login_id] = USERNAME()'),
        ]))
        assert r.status == "ATENDE"