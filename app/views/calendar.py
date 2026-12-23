from datetime import date, timedelta

import streamlit as st

from core import publication_manager as pub
from core import video_library as lib
from ui import flash, md, show_flash

WEEKDAYS = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]
state = st.session_state


def move(days: int | None) -> None:
    state["week"] = pub.week_start(date.today()) if days is None else state["week"] + timedelta(days=days)


def card(video: dict) -> None:
    vid = video["id"]
    published = video["status"] == "publicado"
    day = pub.day_of(video)
    mark = "✓ " if published else ""
    label = f"{mark}{md(video['title'])} · {lib.STATUSES[video['status']]} (#{vid})"
    with st.expander(label, expanded=state.get("open_video") == vid):
        if video["products"]:
            st.caption(md(video["products"]))
        with st.form(f"pub_{vid}", border=False):
            planned = st.date_input(
                "Data planejada",
                date.fromisoformat(video["planned_date"]) if video["planned_date"] else None,
                format="DD/MM/YYYY")
            when = None
            if published:
                when = st.date_input("Publicado em", day or date.today(), format="DD/MM/YYYY")
            notes = st.text_area("Observações", video["notes"])
            link = st.text_input("Link da publicação", video["publication_link"],
                                 placeholder="https://")
            left, right = st.columns(2)
            saved = left.form_submit_button("Salvar", width="stretch")
            post = not published and right.form_submit_button("Marcar como publicado", width="stretch")
        if saved or post:
            try:
                pub.save(vid, planned, notes, link, when)
                if post:
                    pub.mark_published(vid, date.today())
                flash("Marcado como publicado." if post else "Salvo.")
                state["open_video"] = vid
                st.rerun()
            except ValueError as error:
                st.error(str(error))
        if video["publication_link"]:
            st.link_button("Abrir publicação", video["publication_link"])


st.title("Calendário")
show_flash()
st.caption("Aqui você só planeja e registra. A postagem é feita por você, no TikTok Studio.")
videos = pub.list_publications()
if not videos:
    st.info("Gere um vídeo para começar a planejar as publicações.")
    st.stop()

state.setdefault("week", pub.week_start(date.today()))
start = state["week"]
end = start + timedelta(days=6)
previous, current, following = st.columns(3)
previous.button("Semana anterior", on_click=move, args=(-7,), width="stretch")
current.button("Semana atual", on_click=move, args=(None,), width="stretch")
following.button("Próxima semana", on_click=move, args=(7,), width="stretch")
st.subheader(f"{start:%d/%m} a {end:%d/%m/%Y}")

for offset, name in enumerate(WEEKDAYS):
    day = start + timedelta(days=offset)
    items = [v for v in videos if pub.day_of(v) == day]
    st.markdown(f"**{name}, {day:%d/%m}**" + (" · hoje" if day == date.today() else ""))
    if not items:
        st.caption("Nada planejado.")
    for video in items:
        card(video)

late = [v for v in videos if v["status"] != "publicado" and pub.day_of(v)
        and pub.day_of(v) < date.today() and not start <= pub.day_of(v) <= end]
if late:
    st.subheader("Atrasados")
    for video in late:
        card(video)

undated = [v for v in videos if pub.day_of(v) is None]
if undated:
    st.subheader(f"Sem data ({len(undated)})")
    for video in undated:
        card(video)
