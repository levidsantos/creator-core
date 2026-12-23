import streamlit as st

from core import collection_manager as cm
from core import product_manager as pm
from ui import flash, md, show_flash


@st.dialog("Excluir coleção")
def confirm_delete(collection: dict) -> None:
    st.write(f"Excluir a coleção **{md(collection['name'])}**? Os produtos continuam cadastrados.")
    if st.button("Excluir coleção", type="primary"):
        cm.delete_collection(collection["id"])
        st.session_state.pop("collection", None)
        flash("Coleção excluída.")
        st.rerun()


st.title("Coleções")
show_flash()

with st.form("new_collection", clear_on_submit=True):
    name = st.text_input("Nova coleção", placeholder="Setup de DEV")
    if st.form_submit_button("Criar coleção"):
        try:
            st.session_state["collection"] = cm.create_collection(name)
            flash("Coleção criada.")
            st.rerun()
        except ValueError as error:
            st.error(str(error))

collections = {c["id"]: c for c in cm.list_collections()}
if not collections:
    st.info("Nenhuma coleção ainda. Crie a primeira acima.")
    st.stop()

if st.session_state.get("collection") not in collections:
    st.session_state.pop("collection", None)
selected = st.selectbox("Coleção", list(collections), key="collection",
                        format_func=lambda i: collections[i]["name"])
collection = collections[selected]

products = {p["id"]: p for p in pm.list_products()}
if not products:
    st.info("Cadastre produtos para adicioná-los à coleção.")
else:
    chosen = st.multiselect(
        "Produtos da coleção", list(products), default=cm.get_items(selected),
        key=f"items_{selected}", placeholder="Adicione produtos",
        format_func=lambda i: f"{products[i]['name']}" + ("" if products[i]["active"] else " (inativo)"),
    )
    if st.button("Salvar produtos", type="primary"):
        cm.set_items(selected, chosen)
        flash("Coleção salva.")
        st.rerun()

with st.expander("Renomear ou excluir"):
    new_name = st.text_input("Nome", collection["name"], key=f"rename_{selected}")
    if st.button("Renomear coleção"):
        try:
            cm.rename_collection(selected, new_name)
            flash("Coleção renomeada.")
            st.rerun()
        except ValueError as error:
            st.error(str(error))
    if st.button("Excluir coleção"):
        confirm_delete(collection)
