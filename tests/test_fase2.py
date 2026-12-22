import io
import sqlite3

import pytest
from PIL import Image
from streamlit.testing.v1 import AppTest

from core import collection_manager as cm
from core import config, database
from core import product_manager as pm

LINK = "https://exemplo.com/p?id=1&ref=Ab_C%20d#x"


def png() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (10, 10), "white").save(buffer, "PNG")
    return buffer.getvalue()


@pytest.mark.parametrize("text,cents", [
    ("", None), ("99", 9900), ("R$ 1.299,90", 129990), ("1299.9", 129990),
    ("1.299", 129900), ("0,05", 5),
])
def test_preco(text, cents):
    assert pm.parse_price(text) == cents


@pytest.mark.parametrize("text", ["abc", "-5", "1,2,3", "10,999"])
def test_preco_invalido(text):
    with pytest.raises(ValueError):
        pm.parse_price(text)


def test_cadastro_edicao_busca_e_link_intacto():
    pid = pm.create_product({"name": "Cadeira Ergonômica", "category": "Móveis",
                             "tags": "setup, Dev, dev", "affiliate_link": LINK})
    p = pm.get_product(pid)
    assert p["affiliate_link"] == LINK and p["tags"] == "setup, Dev"
    assert pm.list_products("ergonomica", "Móveis", ["DEV"])
    assert not pm.list_products("teclado")
    pm.update_product(pid, {"name": "Cadeira", "active": False})
    assert not pm.list_products(active=True)
    for bad in ({"name": " "}, {"name": "x", "affiliate_link": "javascript:alert(1)"}):
        with pytest.raises(ValueError):
            pm.create_product(bad)


def test_imagens_e_exclusao():
    pid = pm.create_product({"name": "Mouse"})
    with pytest.raises(ValueError):
        pm.add_image(pid, b"isto nao e imagem")
    pm.add_image(pid, png())
    path = pm.list_images(pid)[0][1]
    cid = cm.create_collection("Setup")
    cm.set_items(cid, [pid])
    pm.delete_product(pid)
    assert not path.exists() and cm.get_items(cid) == []


def test_colecoes():
    a, b = (pm.create_product({"name": n}) for n in ("A", "B"))
    cid = cm.create_collection("Setup")
    cm.set_items(cid, [b, a, b])
    assert cm.get_items(cid) == [b, a]
    with pytest.raises(ValueError):
        cm.create_collection("setup")
    cm.delete_collection(cid)
    assert cm.list_collections() == [] and len(pm.list_products()) == 2


def test_csv_ida_e_volta():
    pm.create_product({"name": "Suporte; monitor", "price": "1.299,90", "affiliate_link": LINK,
                       "features": "linha 1\nlinha 2", "active": False})
    content = pm.export_csv()
    original = pm.list_products()[0]
    assert pm.import_csv(content) == (0, 1)
    pm.delete_product(original["id"])
    assert pm.import_csv(content) == (1, 0)
    new = pm.list_products()[0]
    for field in ("name", "price_cents", "affiliate_link", "features", "active"):
        assert new[field] == original[field]


def test_csv_com_erro_nao_importa_nada():
    with pytest.raises(ValueError, match="Linha 3"):
        pm.import_csv(b"nome,preco\nMouse,10\nTeclado,abc\n")
    assert pm.list_products() == []
    assert pm.import_csv("Nome,Preço\nMáquina,5\n".encode("cp1252")) == (1, 0)


def test_atualiza_banco_da_fase_1_sem_perder_dados(tmp_path):
    path = tmp_path / "antigo.db"
    conn = sqlite3.connect(path)
    conn.executescript(database.MIGRATIONS[0] + "PRAGMA user_version = 1;"
                       "INSERT INTO products (name) VALUES ('antigo');")
    conn.close()
    database.init_db(path)
    with database.connect(path) as conn:
        assert conn.execute("SELECT name FROM products").fetchone()[0] == "antigo"
        conn.execute("SELECT * FROM collections")


def app_on(page: str) -> AppTest:
    app = AppTest.from_file(str(config.ROOT / "app" / "main.py"), default_timeout=30).run()
    return app.switch_page(f"views/{page}.py").run()


def test_tela_cadastra_produto():
    app = app_on("products")
    app.text_input(key="form_new_0_name").input("Mouse X11")
    app.text_input(key="form_new_0_price").input("150")
    next(b for b in app.button if b.label == "Salvar produto").click().run()
    assert not app.exception
    assert pm.list_products()[0]["price_cents"] == 15000
    next(b for b in app.button if b.label == "Editar").click().run()
    assert not app.exception


def test_tela_de_colecoes():
    app = app_on("collections")
    app.text_input[0].input("Setup Gamer")
    app.button[0].click().run()
    assert not app.exception
    assert cm.list_collections()[0]["name"] == "Setup Gamer"
