import pytest
from streamlit.testing.v1 import AppTest

from core import config
from core import product_manager as pm
from core import project_manager as pj
from core import script_generator as sg


def make(*names):
    return [pm.create_product({"name": n}) for n in names]


def project(ids, **kw):
    pid = pj.create_project("5 itens para o setup", product_ids=ids, **kw)
    return pj.get_project(pid)


def test_ordem_exata_duplicar_e_excluir():
    a, b, c = make("A", "B", "C")
    p = project([c, a])
    assert [i["id"] for i in pj.get_items(p["id"])] == [c, a]
    assert pj.move([c, a, b], 2, -1) == [c, b, a]
    assert pj.move([c, a], 0, -1) == [c, a]
    pj.save_script(p["id"], sg.generate(p, pj.get_items(p["id"])))
    copy = pj.get_project(pj.duplicate_project(p["id"]))
    assert copy["script"] and copy["status"] == "rascunho"
    assert [i["id"] for i in pj.get_items(copy["id"])] == [c, a]
    pj.delete_project(p["id"])
    pm.delete_product(a)
    assert [i["id"] for i in pj.get_items(copy["id"])] == [c]


def test_roteiro_usa_so_o_cadastro():
    pid = pm.create_product({"name": "Mouse", "description": "Mouse sem fio",
                             "features": "Base de carga\n- RGB", "price": "150"})
    p = project([pid], video_format="destaque")
    text = sg.generate(p, pj.get_items(p["id"]))[1]["text"]
    assert "Mouse sem fio. Base de carga. RGB." in text and "150" not in text
    assert "R$ 150,00" in sg.generate(p, pj.get_items(p["id"]), with_price=True)[1]["text"]
    bare = project(make("Só nome"))
    scene = sg.generate(bare, pj.get_items(bare["id"]))[1]["text"]
    assert scene.endswith("Só nome.") and len(scene) < 40
    assert "afiliado" in sg.generate(bare, pj.get_items(bare["id"]))[-1]["text"]


def test_atualizar_mantem_edicoes():
    a, b = make("A", "B")
    p = project([a, b])
    saved = sg.generate(p, pj.get_items(p["id"]))
    saved[0]["text"] = "Minha abertura"
    pj.set_items(p["id"], [b, a])
    result = sg.merge(saved, sg.generate(p, pj.get_items(p["id"])))
    assert result[0]["text"] == "Minha abertura"
    assert [s["product_id"] for s in result[1:3]] == [b, a]


def test_sem_produtos_ou_titulo():
    with pytest.raises(ValueError):
        pj.create_project(" ")
    with pytest.raises(ValueError):
        sg.generate(project([]), [])


def click(app, label):
    return next(b for b in app.button if b.label == label).click().run()


def test_tela_criar_gerar_e_editar():
    make("Mouse", "Teclado")
    app = AppTest.from_file(str(config.ROOT / "app" / "main.py"), default_timeout=30).run()
    app.switch_page("views/projects.py").run()
    app.text_input[0].input("Meu vídeo")
    click(app, "Criar projeto")
    app.multiselect[0].select(pm.list_products()[0]["id"])
    click(app, "Adicionar")
    pid = pj.list_projects()[0]["id"]
    assert len(pj.get_items(pid)) == 1 and not app.exception
    app.session_state[f"section_{pid}"] = "Roteiro"
    app.run()
    click(app, "Gerar roteiro")
    app.text_area[0].input("Abertura editada")
    click(app, "Salvar roteiro")
    assert pj.load_script(pj.get_project(pid))[0]["text"] == "Abertura editada"
    click(app, "Gerar outra versão")
    assert not app.exception
