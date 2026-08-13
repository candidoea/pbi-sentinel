"""Teste de integração — fixture valid_report aprovado end-to-end."""
from pathlib import Path
import pytest
from pbi_auditor.parser.metadata_parser import MetadataParser
from pbi_auditor.aggregator import Aggregator

FIXTURE = Path(__file__).parent / "fixtures" / "valid_report"


@pytest.fixture(scope="module")
def results():
    """Executa o Aggregator uma única vez para toda a suite de integração."""
    metadata = MetadataParser(FIXTURE).extract()
    all_results = Aggregator(metadata).run_all()
    return {r.rule_id: r for r in all_results}


class TestIntegrationValidReport:
    def test_parser_carrega_model_bim(self):
        metadata = MetadataParser(FIXTURE).extract()
        assert metadata["model_bim"] != {}

    def test_parser_carrega_definition_pbir(self):
        metadata = MetadataParser(FIXTURE).extract()
        assert metadata["definition_pbir"] != {}

    def test_p01_atende(self, results):
        assert results["P01"].status == "ATENDE"

    def test_p02_atende(self, results):
        assert results["P02"].status == "ATENDE"

    def test_p03_atende(self, results):
        assert results["P03"].status == "ATENDE"

    def test_r01_atende(self, results):
        assert results["R01"].status == "ATENDE"

    def test_r02_atende(self, results):
        assert results["R02"].status == "ATENDE"

    def test_r03_atende(self, results):
        assert results["R03"].status == "ATENDE"

    def test_d01_atende(self, results):
        assert results["D01"].status == "ATENDE"

    def test_d02_atende(self, results):
        assert results["D02"].status == "ATENDE"

    def test_d03_atende(self, results):
        assert results["D03"].status == "ATENDE"

    def test_d04_atende(self, results):
        assert results["D04"].status == "ATENDE"

    def test_c01_atende(self, results):
        assert results["C01"].status == "ATENDE"

    def test_c03_atende(self, results):
        assert results["C03"].status == "ATENDE"

    def test_c04_atende(self, results):
        assert results["C04"].status == "ATENDE"

    def test_v01_atende(self, results):
        assert results["V01"].status == "ATENDE"

    def test_v02_atende(self, results):
        assert results["V02"].status == "ATENDE"

    def test_g01_atende(self, results):
        assert results["G01"].status == "ATENDE"

    def test_g02_nao_atende_nome_fixture(self, results):
        """
        G02 falha intencionalmente — o diretório 'valid_report'
        não segue o padrão 'Nome Cliente - Nome Relatório'.
        Comportamento esperado e documentado.
        """
        assert results["G02"].status == "NAO_ATENDE"

    def test_nenhum_blocker_inesperado(self, results):
        """
        Apenas G02 deve falhar como BLOCKER na fixture válida.
        V05, V06 são LLM — resultado pode variar, não verificado aqui.
        M06, C05 são WARNING de análise estática — fixture sintética não tem
        visuais reais para referenciar todas as medidas e colunas.
        """
        blockers_failed = [
            r.rule_id for r in results.values()
            if r.status == "NAO_ATENDE"
            and r.rule_id not in ("G02", "V05", "V06", "M06", "C05")
        ]
        assert blockers_failed == [], f"BLOCKERs inesperados: {blockers_failed}"