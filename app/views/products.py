import streamlit as st

from core import product_manager as pm
from ui import flash, md, show_flash

PER_PAGE = 20
state = st.session_state


def product_form(product: dict | None) -> None:
    """Formulário único para cadastrar e editar."""
    current = product or {}
    key = f"form_{product['id']}" if product else f"form_new_{state.get('new_count', 0)}"

    def choice(label: str, column: str):
        options = pm.distinct_values(column)
        value = current.get(column) or None
        return st.selectbox(label, options, index=options.index(value) if value else None,
                            accept_new_options=True, placeholder="Escolha ou digite",
                            key=f"{key}_{column}")

    with st.form(key, enter_to_submit=False):
        name = st.text_input("Nome *", current.get("name", ""), key=f"{key}_name")
        left, right = st.columns(2)
        with left:
            category = choice("Categoria", "category")
            price = st.text_input("Preço (R$)", pm.format_price(current.get("price_cents")),
                                  placeholder="1.299,90", key=f"{key}_price")
        with right:
            subcategory = choice("Subcategoria", "subcategory")
            tags = st.text_input("Tags (separadas por vírgula)", current.get("tags", ""), key=f"{key}_tags")
        link = st.text_input("Link de afiliado", current.get("affiliate_link", ""), key=f"{key}_link")
        description = st.text_area("Descrição", current.get("description", ""), key=f"{key}_desc")
        features = st.text_area("Características técnicas (uma por linha)",
                                current.get("features", ""), key=f"{key}_feat")
        notes = st.text_area("Observações pessoais", current.get("notes", ""), key=f"{key}_notes")
        files = st.file_uploader("Adicionar imagens", type=["png", "jpg", "jpeg", "webp"],
                                 accept_multiple_files=True, key=f"{key}_files_{state.get('uploads', 0)}")
        active = st.toggle("Produto ativo", bool(current.get("active", 1)), key=f"{key}_active")
        submitted = st.form_submit_button("Salvar produto", type="primary")

    if not submitted:
        return
    data = {"name": name, "category": category, "subcategory": subcategory, "price": price,
            "tags": tags, "affiliate_link": link, "description": description,
            "features": features, "notes": notes, "active": active}
    try:
        for file in files:  # confere tudo antes de gravar qualquer coisa
            pm.check_image(file.getvalue(), file.name)
        if product:
            product_id = product["id"]
            pm.update_product(product_id, data)
        else:
            product_id = pm.create_product(data)
        for file in files:
            pm.add_image(product_id, file.getvalue(), file.name)
    except (ValueError, OSError) as error:
        st.error(str(error))
        return
    state["uploads"] = state.get("uploads", 0) + 1
    if not product:
        state["new_count"] = state.get("new_count", 0) + 1
    flash("Produto salvo.")
    st.rerun()


@st.dialog("Excluir produto")
def confirm_delete(product: dict) -> None:
    st.write(f"Excluir **{md(product['name'])}** e as imagens dele? Não dá para desfazer.")
    if st.button("Excluir produto", type="primary"):
        pm.delete_product(product["id"])
        state.pop("editing", None)
        flash("Produto excluído.")
        st.rerun()


def edit_screen(product: dict) -> None:
    if st.button("Voltar para a lista", icon=":material/arrow_back:"):
        del state["editing"]
        st.rerun()
    st.subheader(md(product["name"]))
    st.caption(f"Cadastrado em {product['created_at']}")
    images = pm.list_images(product["id"])
    if images:
        for column, (image_id, path) in zip([c for _ in range(0, len(images), 4) for c in st.columns(4)], images):
            column.image(str(path), width="stretch")
            if column.button("Remover imagem", key=f"img_{image_id}"):
                pm.delete_image(image_id)
                st.rerun()
    product_form(product)


def list_screen() -> None:
    search = st.text_input("Buscar", placeholder="Nome, característica, tag...")
    left, middle, right = st.columns(3)
    category = left.selectbox("Categoria", pm.distinct_values("category"), index=None, placeholder="Todas")
    tags = middle.multiselect("Tags", pm.all_tags(), placeholder="Todas")
    status = right.selectbox("Status", ["Todos", "Ativos", "Inativos"])
    products = pm.list_products(search, category, tags, {"Ativos": True, "Inativos": False}.get(status))

    if not products:
        st.info("Nenhum produto encontrado. Ajuste os filtros ou cadastre um na aba Novo produto.")
        return
    pages = (len(products) - 1) // PER_PAGE + 1
    page = st.number_input("Página", 1, pages) if pages > 1 else 1
    st.caption(f"{len(products)} produto(s)")
    for p in products[(page - 1) * PER_PAGE : page * PER_PAGE]:
        with st.container(border=True):
            picture, info, actions = st.columns([1, 5, 2], vertical_alignment="center")
            images = pm.list_images(p["id"])
            if images:
                picture.image(str(images[0][1]), width="stretch")
            else:
                picture.caption("sem foto")
            info.markdown(f"**{md(p['name'])}**")
            details = [p["category"], p["subcategory"],
                       f"R$ {pm.format_price(p['price_cents'])}" if p["price_cents"] is not None else "",
                       "" if p["active"] else "inativo"]
            info.caption(md(" · ".join(d for d in details if d) or "sem categoria"))
            if actions.button("Editar", key=f"edit_{p['id']}", width="stretch"):
                state["editing"] = p["id"]
                st.rerun()
            if actions.button("Excluir", key=f"del_{p['id']}", width="stretch"):
                confirm_delete(p)


def csv_screen() -> None:
    st.subheader("Exportar")
    st.download_button("Baixar CSV", pm.export_csv(), "produtos.csv", "text/csv",
                       icon=":material/download:")
    st.caption("As imagens não vão no CSV.")
    st.subheader("Importar")
    st.caption("Só a coluna 'nome' é obrigatória. Use o CSV exportado como modelo. "
               "Produtos com o mesmo nome e link são ignorados.")
    file = st.file_uploader("Arquivo CSV", type=["csv"], key=f"csv_{state.get('csv_count', 0)}")
    if file and st.button("Importar produtos", type="primary"):
        try:
            imported, skipped = pm.import_csv(file.getvalue())
        except ValueError as error:
            st.text(str(error))
            return
        state["csv_count"] = state.get("csv_count", 0) + 1
        flash(f"{imported} produto(s) importado(s), {skipped} repetido(s) ignorado(s).")
        st.rerun()


st.title("Produtos")
show_flash()
editing = pm.get_product(state["editing"]) if "editing" in state else None
if editing:
    edit_screen(editing)
else:
    listing, new, files_tab = st.tabs(["Lista", "Novo produto", "CSV"])
    with listing:
        list_screen()
    with new:
        product_form(None)
    with files_tab:
        csv_screen()
