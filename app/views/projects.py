import streamlit as st

from core import collection_manager as cm
from core import product_manager as pm
from core import project_manager as pj
from core import script_generator as sg
from core import video_library as lib
from core import video_renderer as vr
from ui import flash, md, show_flash
from video_section import video_section

state = st.session_state


def open_project(project_id: int | None) -> None:
    state["project"] = project_id
    st.rerun()


@st.dialog("Excluir projeto")
def confirm_delete(project: dict) -> None:
    st.write(f"Excluir **{md(project['title'])}**? Somem o roteiro, as gravações e, na Biblioteca, "
             "os vídeos deste projeto com os resultados deles. Os produtos continuam cadastrados e "
             "os arquivos já gerados ficam na pasta output.")
    if st.button("Excluir projeto", type="primary"):
        pj.delete_project(project["id"])
        flash("Projeto excluído.")
        open_project(None)


@st.dialog("Gerar outra versão")
def confirm_regenerate(project: dict, seed: int, with_price: bool, affiliate: bool) -> None:
    st.write("Isso substitui todo o roteiro, **inclusive as frases que você editou**.")
    if st.button("Substituir roteiro", type="primary"):
        save_new_script(project, sg.generate(project, pj.get_items(project["id"]), seed, with_price, affiliate))


def save_new_script(project: dict, scenes: list[dict]) -> None:
    pj.save_script(project["id"], scenes)
    state["version"] = state.get("version", 0) + 1  # recria as caixas de texto
    flash("Roteiro salvo.")
    st.rerun()


def list_screen() -> None:
    collections = {c["id"]: c["name"] for c in cm.list_collections()}
    with st.expander("Novo projeto", expanded=not pj.list_projects()):
        with st.form("new_project", clear_on_submit=False):
            title = st.text_input("Título do vídeo *", placeholder="5 itens que todo DEV deveria ter no setup")
            theme = st.text_input("Tema", placeholder="Setup de DEV")
            video_format = st.selectbox("Formato", list(pj.FORMATS), format_func=pj.FORMATS.get)
            collection = st.selectbox("Começar com uma coleção (opcional)", list(collections),
                                      index=None, format_func=collections.get, placeholder="Nenhuma")
            if st.form_submit_button("Criar projeto", type="primary"):
                items = []
                if collection:
                    active = {p["id"] for p in pm.list_products(active=True)}
                    items = [i for i in cm.get_items(collection) if i in active]
                try:
                    open_project(pj.create_project(title, theme, video_format, items))
                except ValueError as error:
                    st.error(str(error))

    for project in pj.list_projects():
        with st.container(border=True):
            info, actions = st.columns([3, 2], vertical_alignment="center")
            info.markdown(f"**{md(project['title'])}**")
            info.caption(f"{pj.FORMATS[project['format']]} · {project['items']} produto(s) · "
                         f"{lib.STATUSES.get(project['status'], 'Rascunho')}")
            first, second, third = actions.columns(3)
            key = project["id"]
            if first.button("Abrir", key=f"open_{key}", width="stretch"):
                open_project(key)
            if second.button("Duplicar", key=f"dup_{key}", width="stretch"):
                pj.duplicate_project(key)
                flash("Projeto duplicado.")
                st.rerun()
            if third.button("Excluir", key=f"del_{key}", width="stretch"):
                confirm_delete(project)


def products_section(project: dict) -> None:
    items = pj.get_items(project["id"])
    ids = [p["id"] for p in items]

    def save(new_ids: list[int]) -> None:
        pj.set_items(project["id"], new_ids)
        st.rerun()

    available = {p["id"]: p for p in pm.list_products(active=True) if p["id"] not in ids}
    with st.form("add_products", clear_on_submit=True):
        chosen = st.multiselect(
            "Adicionar produtos", list(available), placeholder="Digite para pesquisar",
            format_func=lambda i: " · ".join(filter(None, [available[i]["name"], available[i]["category"],
                                                          available[i]["tags"]])))
        if st.form_submit_button("Adicionar") and chosen:
            save(ids + chosen)

    collections = {c["id"]: c["name"] for c in cm.list_collections()}
    if collections:
        left, right = st.columns([3, 1], vertical_alignment="bottom")
        collection = left.selectbox("Carregar coleção", list(collections), index=None,
                                    format_func=collections.get, placeholder="Escolha")
        if right.button("Carregar", width="stretch") and collection:
            save(ids + [i for i in cm.get_items(collection) if i in available])

    if not items:
        st.info("Nenhum produto no projeto. Adicione acima ou carregue uma coleção.")
    for index, product in enumerate(items):
        with st.container(border=True):
            info, up, down, remove = st.columns([6, 1, 1, 2], vertical_alignment="center")
            info.markdown(f"{index + 1}. **{md(product['name'])}**"
                          + ("" if product["active"] else " (inativo)"))
            if up.button("", icon=":material/arrow_upward:", help="Subir",
                         key=f"up_{product['id']}", disabled=index == 0):
                save(pj.move(ids, index, -1))
            if down.button("", icon=":material/arrow_downward:", help="Descer",
                           key=f"down_{product['id']}", disabled=index == len(items) - 1):
                save(pj.move(ids, index, 1))
            if remove.button("Remover", key=f"rm_{product['id']}"):
                save([i for i in ids if i != product["id"]])


def script_section(project: dict) -> None:
    items = pj.get_items(project["id"])
    scenes = pj.load_script(project)
    if not items:
        st.info("Adicione produtos antes de gerar o roteiro.")
        return
    with_price = st.toggle("Citar o preço cadastrado", key=f"price_{project['id']}")
    affiliate = st.toggle("Incluir aviso de link de afiliado", key=f"aff_{project['id']}",
                          value=not scenes or vr.mentions_affiliate(scenes))
    if not affiliate:
        st.caption("Desligue só se o conteúdo não tiver link de afiliado nem outra parceria paga.")
    if not scenes:
        if st.button("Gerar roteiro", type="primary"):
            save_new_script(project, sg.generate(project, items, 0, with_price, affiliate))
        return

    seed = state.get("seed", 0)
    fresh = sg.generate(project, items, seed, with_price, affiliate)
    wanted = [s["key"] for s in fresh]
    if vr.mentions_affiliate(scenes) != affiliate:
        st.info("Clique em **Atualizar** para aplicar a mudança do aviso. "
                "Se você editou a chamada final, altere o texto dela à mão.")
    if [s["key"] for s in scenes] != wanted:
        st.warning("Os produtos ou a ordem mudaram. Atualize o roteiro.")
    left, right = st.columns(2)
    if left.button("Atualizar (mantém edições)", width="stretch"):
        save_new_script(project, sg.merge(scenes, fresh))
    if right.button("Gerar outra versão", width="stretch"):
        state["seed"] = seed + 1
        other = sg.generate(project, items, seed + 1, with_price, affiliate)
        if any(sg.is_edited(s) for s in scenes):
            confirm_regenerate(project, seed + 1, with_price, affiliate)
        else:
            save_new_script(project, other)

    with st.form("script"):
        texts = [st.text_area(md(s["label"]), s["text"], height=110,
                              key=f"sc_{project['id']}_{s['key']}_{state.get('version', 0)}")
                 for s in scenes]
        if st.form_submit_button("Salvar roteiro", type="primary"):
            save_new_script(project, [dict(s, text=t.strip()) for s, t in zip(scenes, texts)])
    st.download_button("Baixar roteiro (.txt)", sg.as_text(scenes), "roteiro.txt",
                       icon=":material/download:")
    st.caption("Confira o texto antes de usar. Ele repete o que está no cadastro dos produtos.")


def edit_screen(project: dict) -> None:
    if st.button("Voltar para os projetos", icon=":material/arrow_back:"):
        open_project(None)
    st.subheader(md(project["title"]))
    section = st.segmented_control("Etapa", ["Produtos", "Roteiro", "Vídeo", "Dados"], default="Produtos",
                                   key=f"section_{project['id']}", label_visibility="collapsed")
    if section == "Roteiro":
        script_section(project)
    elif section == "Vídeo":
        video_section(project)
    elif section == "Dados":
        with st.form("project_data"):
            title = st.text_input("Título do vídeo *", project["title"])
            theme = st.text_input("Tema", project["theme"])
            video_format = st.selectbox("Formato", list(pj.FORMATS), format_func=pj.FORMATS.get,
                                        index=list(pj.FORMATS).index(project["format"]))
            if st.form_submit_button("Salvar dados", type="primary"):
                try:
                    pj.update_project(project["id"], title, theme, video_format)
                    flash("Dados salvos. Atualize o roteiro se mudou o título ou o formato.")
                    st.rerun()
                except ValueError as error:
                    st.error(str(error))
    else:
        products_section(project)


st.title("Projetos")
show_flash()
current = pj.get_project(state["project"]) if state.get("project") else None
if current:
    edit_screen(current)
else:
    list_screen()
