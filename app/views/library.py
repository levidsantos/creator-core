from pathlib import Path

import streamlit as st

from core import video_library as lib
from ui import flash, md, show_flash

PER_PAGE = 10
state = st.session_state


def clear_selection() -> None:
    for key in [k for k in state if str(k).startswith("pick_")]:
        del state[key]


@st.dialog("Excluir vídeos")
def confirm_delete(ids: list[int]) -> None:
    st.write(f"Excluir **{len(ids)} vídeo(s)**, com arquivos, legenda, capa e resultados registrados? Não dá para desfazer.")
    if st.button("Excluir definitivamente", type="primary"):
        errors = 0
        for video_id in ids:
            try:
                lib.delete_video(video_id)
            except OSError:
                errors += 1
        clear_selection()
        flash(f"{len(ids) - errors} vídeo(s) excluído(s)."
              + (f" {errors} em uso: feche o player ou a pasta e tente de novo." if errors else ""))
        st.rerun()


def card(video: dict, archived: bool) -> None:
    vid = video["id"]
    path = Path(video["file_path"])
    with st.container(border=True):
        cover, info, actions = st.columns([1, 4, 3])
        thumbnail = path.parent / "thumbnail.png"
        if thumbnail.exists():
            cover.image(str(thumbnail), width="stretch")
        info.markdown(f"**{md(video['title'])}**")
        info.caption(" · ".join(filter(None, [video["created_at"], video["style"]])))
        if video["products"]:
            info.caption(md(video["products"]))
        info.checkbox("Selecionar", key=f"pick_{vid}")

        keys = list(lib.STATUSES)
        chosen = actions.selectbox("Status", keys, index=keys.index(video["status"]),
                                   format_func=lib.STATUSES.get, key=f"status_{vid}_{video['status']}")
        if chosen != video["status"]:
            lib.set_status(vid, chosen)
            st.rerun()
        left, right = actions.columns(2)
        if left.button("Restaurar" if archived else "Arquivar", key=f"arc_{vid}", width="stretch"):
            lib.set_archived(vid, not archived)
            flash("Vídeo restaurado." if archived else "Vídeo arquivado. Ele continua salvo.")
            st.rerun()
        if right.button("Excluir", key=f"del_{vid}", width="stretch"):
            confirm_delete([vid])

        if not path.exists():
            st.warning("O arquivo não está mais na pasta. Você pode excluir este registro.")
        elif st.toggle("Ver vídeo e legenda", key=f"show_{vid}"):
            player, details = st.columns([1, 2])
            player.video(str(path))
            legend = path.parent / "legenda.txt"
            if legend.exists():
                details.code(legend.read_text(encoding="utf-8"), language=None, wrap_lines=True)
            details.code(str(path.parent), language=None)


st.title("Biblioteca")
show_flash()
left, right = st.columns([2, 1], vertical_alignment="bottom")
status = left.selectbox("Filtrar por status", list(lib.STATUSES), index=None,
                        format_func=lib.STATUSES.get, placeholder="Todos")
archived = right.toggle("Ver arquivados")
videos = lib.list_videos(status, archived)
if not videos:
    st.info("Nenhum vídeo aqui. Os vídeos gerados nos projetos aparecem nesta tela.")
    st.stop()

pages = (len(videos) - 1) // PER_PAGE + 1
page = st.number_input("Página", 1, pages) if pages > 1 else 1
shown = videos[(page - 1) * PER_PAGE : page * PER_PAGE]
selected = [v["id"] for v in shown if state.get(f"pick_{v['id']}")]

first, second, third = st.columns(3)
if first.button("Selecionar todos da página", width="stretch"):
    for video in shown:
        state[f"pick_{video['id']}"] = True
    st.rerun()
if second.button("Restaurar selecionados" if archived else "Arquivar selecionados", width="stretch"):
    if selected:
        for video_id in selected:
            lib.set_archived(video_id, not archived)
        clear_selection()
        flash(f"{len(selected)} vídeo(s) " + ("restaurado(s)." if archived else "arquivado(s)."))
        st.rerun()
    st.warning("Selecione pelo menos um vídeo.")
if third.button("Excluir selecionados", width="stretch"):
    if selected:
        confirm_delete(selected)
    else:
        st.warning("Selecione pelo menos um vídeo.")
st.caption(f"{len(videos)} vídeo(s)")
for video in shown:
    card(video, archived)
