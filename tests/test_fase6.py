import pytest

from core import config, narration
from core import product_manager as pm
from core import project_manager as pj
from core import script_generator as sg
from core import video_renderer as vr
from core.dashboard import get_counts
from tests.test_fase4 import project, saida_temporaria  # noqa: F401
from tests.test_fase4b import wav


def test_produto_novo_nao_herda_texto_nem_gravacao_do_excluido():
    pid = project()
    old = pj.get_items(pid)[0]["id"]
    scenes = pj.load_script(pj.get_project(pid))
    for scene in scenes:
        if scene["product_id"] == old:
            scene["text"] = "Texto editado do produto antigo."
    pj.save_script(pid, scenes)
    narration.save(pid, f"product-{old}", wav(1), ".wav", "antigo")

    pm.delete_product(old)
    new = pm.create_product({"name": "Teclado"})
    pj.set_items(pid, [new])

    merged = sg.merge(pj.load_script(pj.get_project(pid)),
                      sg.generate(pj.get_project(pid), pj.get_items(pid)))
    assert not any("antigo" in s["text"] for s in merged)
    assert narration.find(pid, f"product-{new}") is None


def test_csv_quebrado_vira_aviso():
    with pytest.raises(ValueError, match="CSV"):
        pm.import_csv(("nome\n" + "x" * 200_000).encode())
    assert pm.list_products() == []


def test_falha_depois_do_video_nao_deixa_pasta(monkeypatch):
    def fail(*_):
        raise OSError("disco cheio")

    monkeypatch.setattr(vr, "caption", fail)
    with pytest.raises(OSError):
        vr.render_project(project(), 3)
    assert not list(config.OUTPUT_DIR.rglob("*.mp4")) and get_counts()["videos"] == 0


def test_aviso_de_afiliado_e_opcional():
    pid = project()
    p, items = pj.get_project(pid), pj.get_items(pid)
    with_notice = sg.generate(p, items)
    without = sg.generate(p, items, affiliate=False)
    assert vr.mentions_affiliate(with_notice) and not vr.mentions_affiliate(without)
    assert "#publi" in vr.caption(p, items)
    plain = vr.caption(p, items, False)
    assert "#publi" not in plain and "afiliado" not in plain and "#setup" in plain
