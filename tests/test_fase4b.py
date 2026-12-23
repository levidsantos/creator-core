import io
import subprocess
import wave

import imageio_ffmpeg
import pytest
from streamlit.testing.v1 import AppTest

from core import config, narration
from core import project_manager as pj
from core import video_dynamic as vd
from core import video_renderer as vr
from tests.test_fase4 import project, saida_temporaria  # noqa: F401


def wav(seconds: float) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as w:
        w.setparams((1, 2, 8000, 0, "NONE", ""))
        w.writeframes(b"\x10\x10" * int(8000 * seconds))
    return buffer.getvalue()


def info(video) -> str:
    return subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-i", str(video)],
                          capture_output=True, text=True).stderr


def test_legendas_mantem_o_texto():
    text = "Começando: Mouse Gamer. Conexão sem fio, base de carregamento inclusa e botões laterais."
    parts = vd.chunks(text)
    assert " ".join(parts) == text and all(len(p) <= 38 for p in parts)
    ends = vd.caption_times(parts, 6, 5.5)
    assert ends == sorted(ends) and ends[-1] == 1


def test_gravacao_define_a_duracao():
    pid = project()
    keys = [s["key"] for s in pj.load_script(pj.get_project(pid))]
    with pytest.raises(ValueError, match="pelo menos uma"):
        vr.render_project(pid, style="dinamico", voice="gravada")
    for key in keys:
        narration.save(pid, key, wav(1), ".wav", "frase antiga")
    assert narration.is_outdated(pid, keys[0], "frase nova")
    video = vr.render_project(pid, style="dinamico", voice="gravada", transition="cut")
    # 4 cenas x (0,15 + 1 + 0,35) s
    assert "00:00:06.0" in info(video) and "Audio: aac" in info(video)


def test_voz_mais_musica_e_somente_legenda(tmp_path, monkeypatch):
    def fake(text, output, speed=0):
        output.write_bytes(wav(0.5))
        return output

    monkeypatch.setattr(narration, "synthesize", fake)
    music = tmp_path / "m.wav"
    music.write_bytes(wav(1))
    pid = project()
    assert "Audio: aac" in info(vr.render_project(pid, style="dinamico", voice="artificial", music=music))
    assert "Audio" not in info(vr.render_project(pid, style="dinamico"))


def test_audio_invalido_e_exclusao():
    pid = project()
    narration.save(pid, "intro", wav(1), ".wav", "a")
    with pytest.raises(ValueError):
        narration.save(pid, "intro", b"nao sou audio", ".mp3", "a")
    assert narration.find(pid, "intro").suffix == ".wav"
    copy = pj.duplicate_project(pid)
    pj.delete_project(pid)
    assert narration.find(copy, "intro") and not narration.folder(pid).exists()


def test_voz_do_windows_fora_do_windows(tmp_path, monkeypatch):
    monkeypatch.setattr(narration.sys, "platform", "linux")
    with pytest.raises(ValueError, match="Windows"):
        narration.synthesize("oi", tmp_path / "a.wav")


def test_tela_dinamica():
    pid = project()
    narration.save(pid, "intro", wav(1), ".wav", "outra frase")
    app = AppTest.from_file(str(config.ROOT / "app" / "main.py"), default_timeout=90).run()
    app.session_state["project"] = pid
    app.session_state[f"section_{pid}"] = "Vídeo"
    app.session_state[f"style_{pid}"] = "dinamico"
    app.switch_page("views/projects.py").run()
    assert not app.exception
    next(b for b in app.button if b.label == "Gerar vídeo").click().run()
    assert not app.exception and app.success
