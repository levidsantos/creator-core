import sqlite3
from datetime import date

import pytest
from streamlit.testing.v1 import AppTest

from core import backup, config, database
from core import product_manager as pm
from core import publication_manager as pub
from core import results
from core import video_library as lib
from core.dashboard import get_metrics
from core.database import connect
from tests.test_biblioteca import fake_video
from tests.test_fase4 import project, saida_temporaria  # noqa: F401


def test_calendario():
    vid = fake_video(project(), "a")
    link = "https://www.tiktok.com/@x/video/1?a=B&c=%20"
    pub.save(vid, date(2026, 1, 7), "  nota  ", link)
    video = pub.list_publications()[0]
    assert pub.day_of(video) == date(2026, 1, 7) and video["notes"] == "nota"
    assert video["publication_link"] == link
    assert pub.week_start(date(2026, 1, 7)) == date(2026, 1, 5)
    with pytest.raises(ValueError):
        pub.save(vid, None, "", "javascript:alert(1)")
    pub.mark_published(vid, date(2026, 1, 9))
    video = pub.list_publications()[0]
    assert video["status"] == "publicado" and pub.day_of(video) == date(2026, 1, 9)
    lib.set_status(vid, "publicado")
    assert pub.list_publications()[0]["published_at"] == "2026-01-09"
    lib.set_archived(vid, True)
    assert len(pub.list_publications()) == 1


def test_grade_do_mes_e_taxas():
    weeks = pub.month_weeks(date(2026, 12, 23))
    assert weeks[0][0] == date(2026, 11, 30) and weeks[-1][-1] == date(2027, 1, 3)
    assert pub.shift_month(date(2026, 12, 31), 1) == date(2027, 1, 1)
    assert pub.shift_month(date(2027, 1, 15), -1) == date(2026, 12, 1)
    assert results.rate(75, 400) == 18.75 and results.rate(1, 0) is None


def test_resultados():
    pid = project()
    a, b = fake_video(pid, "a"), fake_video(pid, "b")
    assert results.candidates() == []
    for vid, views in ((a, 100), (b, 300)):
        lib.set_status(vid, "publicado")
        results.save(vid, {"views": views, "commission_cents": 250})
    results.save(a, {"views": 200, "commission_cents": 250})
    assert get_metrics()["views"] == 500 and get_metrics()["commission_cents"] == 500
    group = results.compare(results.rows(), "format")
    assert len(group) == 1 and group[0]["views"] == 250 and group[0]["videos"] == 2
    with pytest.raises(ValueError):
        results.save(a, {"views": -1})
    lib.delete_video(a)
    assert get_metrics()["views"] == 300


def test_backup_e_restauracao(tmp_path):
    pm.create_product({"name": "Antes"})
    copy = backup.create()
    pm.create_product({"name": "Depois"})
    safety = backup.restore(copy)
    assert [p["name"] for p in pm.list_products()] == ["Antes"]
    backup.restore(safety)
    assert len(pm.list_products()) == 2
    bad = tmp_path / "ruim.db"
    bad.write_bytes(b"isto nao e um banco" * 100)
    with pytest.raises(ValueError):
        backup.restore(bad)
    newer = backup.create()
    with sqlite3.connect(newer) as conn:
        conn.execute("PRAGMA user_version = 999")
    with pytest.raises(ValueError, match="mais nova"):
        backup.restore(newer)
    assert len(pm.list_products()) == 2


def test_backup_automatico_um_por_dia(monkeypatch):
    assert backup.auto_backup() and backup.auto_backup() is None
    monkeypatch.setattr(backup, "KEEP_AUTO", 1)
    assert len(list(backup.folder().glob("auto-*.db"))) == 1


def test_atualiza_banco_antigo_sem_perder_dados(tmp_path):
    old = tmp_path / "antigo.db"
    with sqlite3.connect(old) as conn:
        for script in database.MIGRATIONS[:5]:
            conn.executescript(script)
        conn.execute("PRAGMA user_version = 5")
        conn.execute("INSERT INTO products (name) VALUES ('Mouse')")
    database.init_db(old)
    with connect(old) as conn:
        assert conn.execute("SELECT name FROM products").fetchone()[0] == "Mouse"
        conn.execute("SELECT planned_date, publication_link FROM videos")


def test_telas():
    vid = fake_video(project(), "a")
    app = AppTest.from_file(str(config.ROOT / "app" / "main.py"), default_timeout=90).run()
    app.switch_page("views/calendar.py").run()
    assert not app.exception
    next(b for b in app.button if b.key == f"chip_{vid}").click().run()
    assert not app.exception
    assert any(b.label == "Marcar como publicado" for b in app.button)
    pub.mark_published(vid, date.today())
    app.switch_page("views/results.py").run()
    app.session_state["results_tab"] = "Registrar"
    app.run()
    app.number_input(key=f"views_{vid}").set_value(1500)
    next(b for b in app.button if b.label == "Salvar números").click().run()
    assert not app.exception and results.get(vid)["views"] == 1500
    for tab in ("Visão geral", "Comparar"):
        app.session_state["results_tab"] = tab
        app.run()
        assert not app.exception
    app.switch_page("views/backups.py").run()
    next(b for b in app.button if b.label == "Criar backup agora").click().run()
    assert not app.exception and len(backup.list_backups()) >= 1
