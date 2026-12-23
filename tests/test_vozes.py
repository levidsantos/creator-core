import wave

import piper_tts
import pytest
from streamlit.testing.v1 import AppTest

from core import config, narration
from core import video_renderer as vr
from tests.test_fase4 import project, saida_temporaria  # noqa: F401

VOICE = "pt_BR-faber-medium"


def test_texto_falado():
    assert narration.spoken("Custa R$ 1.299,90 - hoje") == "Custa 1299 reais e 90 centavos, hoje."
    assert narration.spoken("R$ 150,00.") == "150 reais."
    assert narration.spoken("- Sem fio\n- RGB") == "Sem fio. RGB."


@pytest.fixture
def piper_falso(monkeypatch):
    """Substitui o motor: o teste não baixa nenhum modelo."""
    class Fake:
        @classmethod
        def load(cls, path):
            return cls()

        def synthesize_wav(self, text, target, syn_config):
            target.setparams((1, 2, 22050, 0, "NONE", ""))
            target.writeframes(b"\x00\x00" * 11025)

    monkeypatch.setattr(piper_tts, "PiperVoice", Fake)
    narration.voices_folder().mkdir(parents=True)
    for ext in (".onnx", ".onnx.json"):
        (narration.voices_folder() / f"{VOICE}{ext}").write_text("x")


def test_video_com_piper(piper_falso):
    video = vr.render_project(project(), style="dinamico", voice="piper", piper_voice=VOICE)
    assert video.exists()


def test_voz_nao_baixada():
    with pytest.raises(ValueError, match="Baixe"):
        vr.render_project(project(), style="dinamico", voice="piper", piper_voice=VOICE)


def test_tela_amostra(piper_falso):
    pid = project()
    app = AppTest.from_file(str(config.ROOT / "app" / "main.py"), default_timeout=90).run()
    for key, value in {"project": pid, f"section_{pid}": "Vídeo", f"style_{pid}": "dinamico",
                       f"voice_{pid}": "piper"}.items():
        app.session_state[key] = value
    app.switch_page("views/projects.py").run()
    next(b for b in app.button if b.label == "Ouvir amostra").click().run()
    assert not app.exception and not app.error
