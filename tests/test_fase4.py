import io
import subprocess
import wave

import imageio_ffmpeg
import pytest
from PIL import Image
from streamlit.testing.v1 import AppTest

from core import config
from core import product_manager as pm
from core import project_manager as pj
from core import script_generator as sg
from core import video_renderer as vr
from core.dashboard import get_counts


@pytest.fixture(autouse=True)
def saida_temporaria(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "OUTPUT_DIR", tmp_path / "output")


def project(photo=True, script=True):
    pid = pm.create_product({"name": "Mouse", "features": "A\nB", "tags": "Setup, pc gamer"})
    if photo:
        buffer = io.BytesIO()
        Image.new("RGB", (100, 80), "red").save(buffer, "PNG")
        pm.add_image(pid, buffer.getvalue())
    project_id = pj.create_project("Meu Vídeo!", product_ids=[pid])
    if script:
        p = pj.get_project(project_id)
        pj.save_script(project_id, sg.generate(p, pj.get_items(project_id)))
    return project_id


@pytest.mark.parametrize("kwargs,message", [({"photo": False}, "sem foto"), ({"script": False}, "roteiro")])
def test_avisa_o_que_falta(kwargs, message):
    with pytest.raises(ValueError, match=message):
        vr.render_project(project(**kwargs))
    assert get_counts()["videos"] == 0


def test_gera_video_com_musica(tmp_path):
    music = tmp_path / "m.wav"
    with wave.open(str(music), "wb") as w:
        w.setparams((1, 2, 8000, 0, "NONE", ""))
        w.writeframes(b"\x00\x00" * 8000)
    steps = []
    video = vr.render_project(project(), 3, "slide", music=music, on_progress=steps.append)
    info = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-i", str(video)],
                          capture_output=True, text=True).stderr
    assert "1080x1920" in info and "Audio: aac" in info and "00:00:14.0" in info
    assert steps[-1] == 1
    for name in ("roteiro.txt", "legenda.txt", "thumbnail.png"):
        assert (video.parent / name).exists()
    assert "#publi #setup #pcgamer" in (video.parent / "legenda.txt").read_text(encoding="utf-8")
    assert get_counts()["videos"] == 1 and get_counts()["review"] == 1


def test_musica_invalida_nao_deixa_lixo(tmp_path):
    bad = tmp_path / "ruim.mp3"
    bad.write_text("nao sou audio")
    with pytest.raises(RuntimeError):
        vr.render_project(project(), 3, music=bad)
    assert get_counts()["videos"] == 0 and not list(config.OUTPUT_DIR.rglob("*.mp4"))


def test_aba_video_abre():
    project_id = project()
    app = AppTest.from_file(str(config.ROOT / "app" / "main.py"), default_timeout=90).run()
    app.session_state["project"] = project_id
    app.session_state[f"section_{project_id}"] = "Vídeo"
    app.switch_page("views/projects.py").run()
    next(b for b in app.button if b.label == "Gerar vídeo").click().run()
    assert not app.exception and app.success
