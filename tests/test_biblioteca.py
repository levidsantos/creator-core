from pathlib import Path

from streamlit.testing.v1 import AppTest

from core import config
from core import project_manager as pj
from core import video_library as lib
from core.dashboard import get_counts, get_history
from core.database import connect
from tests.test_fase4 import project, saida_temporaria  # noqa: F401


def fake_video(project_id: int, name: str) -> int:
    folder = config.OUTPUT_DIR / name
    folder.mkdir(parents=True)
    (folder / "video.mp4").write_bytes(b"x")
    with connect() as conn:
        return conn.execute("INSERT INTO videos (project_id, file_path) VALUES (?, ?)",
                            (project_id, str(folder / "video.mp4"))).lastrowid


def test_status_arquivar_e_recusar():
    pid = project()
    a, b = fake_video(pid, "a"), fake_video(pid, "b")
    lib.set_status(a, "publicado")
    assert pj.get_project(pid)["status"] == "publicado"
    lib.set_status(a, "recusado")
    assert pj.get_project(pid)["status"] == "aguardando_revisao"
    assert get_counts()["review"] == 1
    lib.set_archived(b, True)
    assert get_counts()["review"] == 0 and len(get_history()) == 1
    assert pj.get_project(pid)["status"] == "rascunho"
    assert [v["id"] for v in lib.list_videos(archived=True)] == [b]
    assert [v["id"] for v in lib.list_videos("recusado")] == [a]


def test_excluir_apaga_so_dentro_de_output(tmp_path):
    pid = project()
    video = fake_video(pid, "a")
    lib.delete_video(video)
    assert not (config.OUTPUT_DIR / "a").exists() and get_counts()["videos"] == 0
    outside = tmp_path / "fora"
    outside.mkdir()
    (outside / "video.mp4").write_bytes(b"x")
    with connect() as conn:
        other = conn.execute("INSERT INTO videos (project_id, file_path) VALUES (?, ?)",
                             (pid, str(outside / "video.mp4"))).lastrowid
    lib.delete_video(other)
    assert Path(outside / "video.mp4").exists() and lib.list_videos() == []


def test_tela():
    pid = project()
    fake_video(pid, "a")
    app = AppTest.from_file(str(config.ROOT / "app" / "main.py"), default_timeout=60).run()
    app.switch_page("views/library.py").run()
    next(b for b in app.button if b.label == "Selecionar todos da página").click().run()
    next(b for b in app.button if b.label == "Arquivar selecionados").click().run()
    assert not app.exception and len(lib.list_videos(archived=True)) == 1
