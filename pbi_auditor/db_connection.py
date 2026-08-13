"""Conexão com SQL Server via SQLAlchemy + pyodbc — autenticação Windows integrada."""
from __future__ import annotations
import pyodbc
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError


class DatabaseConnection:
    def __init__(self, server: str, database: str):
        self.server = server
        self.database = database.replace("[", "").replace("]", "")

        driver_names = [x for x in pyodbc.drivers() if x.endswith("SQL Server")]
        if not driver_names:
            raise RuntimeError("Nenhum driver ODBC para SQL Server encontrado.")

        connection_string = (
            f"Driver={{{driver_names[-1]}}};"
            f"Server={self.server};"
            f"Database={self.database};"
            "Trusted_Connection=yes;"
            "Integrated Security=SSPI;"
            "Persist Security Info=True;"
            "Encrypt=yes;"
            "TrustServerCertificate=yes;"
            "APP=PBI-Auditor/0.8.5;"
        )
        sqlalchemy_url = f"mssql+pyodbc:///?odbc_connect={connection_string}"
        self.engine = create_engine(sqlalchemy_url)

    def test_connection(self) -> bool:
        """Testa a conexão executando SELECT 1."""
        try:
            with self.engine.connect() as conn:
                result = conn.execute(text("SELECT 1"))
                return result.scalar() == 1
        except Exception:
            return False

    def get_data(self, query: str) -> list:
        """Executa uma query e retorna todas as linhas."""
        try:
            with self.engine.connect() as conn:
                result = conn.execute(text(query))
                return result.fetchall()
        except SQLAlchemyError as e:
            raise RuntimeError(f"Erro ao executar query: {e.args[0]}")
        except Exception as e:
            raise RuntimeError(f"Erro inesperado ao executar query: {e}")

    def close(self) -> None:
        """Fecha o engine e libera conexões."""
        if self.engine:
            self.engine.dispose()