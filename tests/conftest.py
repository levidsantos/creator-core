import pytest

from core import config, database


@pytest.fixture(autouse=True)
def banco_temporario(tmp_path, monkeypatch):
    """Nenhum teste toca nos dados reais."""
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "database.db")
    database.init_db()
