import pytest
from streamlit.testing.v1 import AppTest

from core import batch_renderer as br
from core import config
from core import template_manager as tm
from core import video_renderer as vr
from core.look import FONTS, Look
from tests.test_fase4 import project, saida_temporaria  # noqa: F401
from tests.test_fase4b import wav


@pytest.fixture(autouse=True)
def fila_limpa():
    br._jobs.clear()
    yield
    br.cancel_waiting()
    br.wait()


def test_fontes_cores_e_previa():
    pid = project()
    for name in FONTS:
        look = Look(font=name, background="#ff0000", brand="")
        images = vr.preview(pid, look=look)
        assert len(images) == 4 and images[0].getpixel((5, 5)) == (255, 0, 0)
    assert len(vr.preview(pid, style="dinamico")) == 4


def test_templates_e_musica():
    name = tm.add_music("minha música.wav", wav(1))
    tm.save_template("Padrão", {**tm.DEFAULTS, "music": name, "accent": "#00ff00"})
    tm.save_template("padrão", {**tm.DEFAULTS, "music": name})
    assert list(tm.list_templates()) == ["Padrão"]
    assert tm.render_kwargs(tm.list_templates()["Padrão"])["music"].name == name
    with pytest.raises(ValueError):
        tm.add_music("ruim.mp3", b"nao sou audio")
    assert tm.list_music() == [name]
    with pytest.raises(ValueError, match="não está mais salva"):
        tm.render_kwargs({"music": "sumiu.mp3"})
    tm.delete_template("Padrão")
    assert tm.list_templates() == {}


def test_fila_continua_depois_de_erro():
    good, bad = project(), project(script=False)
    options = {**tm.DEFAULTS, "product_seconds": 3}
    assert br.add([bad, good, good], options) == 2
    br.wait()
    assert [j["status"] for j in br.jobs()] == [br.FAILED, br.DONE]
    br.retry(br.jobs()[0]["id"])
    br.wait()
    assert br.jobs()[0]["status"] == br.FAILED
    br.clear_finished()
    assert br.jobs() == []


def test_telas():
    pid = project()
    app = AppTest.from_file(str(config.ROOT / "app" / "main.py"), default_timeout=90).run()
    app.session_state["project"] = pid
    app.session_state[f"section_{pid}"] = "Vídeo"
    app.switch_page("views/projects.py").run()
    next(b for b in app.button if b.label == "Ver prévia").click().run()
    assert not app.exception and not app.error
    app.text_input(key="template_name").input("Meu")
    next(b for b in app.button if b.label == "Salvar template").click().run()
    app.selectbox(key="template").select("Meu").run()
    assert not app.exception and "Meu" in tm.list_templates()
    app.switch_page("views/batch.py").run()
    assert not app.exception
