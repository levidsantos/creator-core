import sqlite3
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from core import config, database
from core.dashboard import get_counts, get_history, get_metrics


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "teste.db"
    database.init_db(path)
    return path


def test_banco_vazio(db):
    assert set(get_counts(db).values()) == {0}
    assert get_history(db_path=db) == []
    assert set(get_metrics(db).values()) == {0}


def test_iniciar_de_novo_nao_apaga_dados(db):
    with database.connect(db) as conn:
        conn.execute("INSERT INTO products (name) VALUES ('Teclado')")
    database.init_db(db)
    assert get_counts(db)["products"] == 1


def test_contagens_historico_e_metricas(db):
    with database.connect(db) as conn:
        conn.execute("INSERT INTO projects (id, title) VALUES (1, 'Setup DEV')")
        conn.execute("INSERT INTO projects (id, title, status) VALUES (2, 'Antigo', 'publicado')")
        conn.execute("INSERT INTO videos (id, project_id, file_path) VALUES (1, 1, 'a.mp4')")
        conn.execute("INSERT INTO videos (id, project_id, file_path, status) VALUES (2, 1, 'b.mp4', 'pronto')")
        conn.execute("INSERT INTO metrics (video_id, views, commission_cents) VALUES (1, 100, 250)")
        conn.execute("INSERT INTO metrics (video_id, views) VALUES (2, 50)")
    assert get_counts(db) == {"products": 0, "videos": 2, "review": 1, "ready": 1, "projects": 1}
    assert len(get_history(db_path=db)) == 2
    assert get_metrics(db)["views"] == 150
    assert get_metrics(db)["commission_cents"] == 250


def test_status_invalido_e_video_sem_projeto(db):
    for sql in (
        "INSERT INTO projects (title, status) VALUES ('x', 'qualquer')",
        "INSERT INTO videos (project_id, file_path) VALUES (99, 'x.mp4')",
    ):
        with pytest.raises(sqlite3.IntegrityError):
            with database.connect(db) as conn:
                conn.execute(sql)


def test_app_abre_sem_erros():
    app = AppTest.from_file(str(config.ROOT / "app" / "main.py"), default_timeout=30).run()
    assert not app.exception
    assert app.title[0].value == "Dashboard"
    assert len(app.metric) == 12
