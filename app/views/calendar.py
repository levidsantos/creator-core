from datetime import date, timedelta

import streamlit as st

from core import publication_manager as pub
from core import video_library as lib
from ui import flash, md, show_flash

WEEKDAYS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
MONTHS = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho",
          "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"]
state = st.session_state

# Etiquetas baixas, em uma linha só, para caber mais de um vídeo por dia.
CHIP_CSS = """<style>
[class*="st-key-chip_"] button { min-height: 0; padding: 2px 6px; justify-content: flex-start; }
[class*="st-key-chip_"] button div, [class*="st-key-chip_"] button span { min-width: 0; gap: 4px; }
[class*="st-key-chip_"] button p { font-size: 12px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
</style>"""


def short(text: str, size: int) -> str:
    return text if len(text) <= size else text[: size - 1].rstrip() + "…"


@st.dialog("Publicação")
def edit(video: dict) -> None:
    vid = video["id"]
    published = video["status"] == "publicado"
    st.markdown(f"**{md(video['title'])}**")
    st.caption(f"{lib.STATUSES[video['status']]} · vídeo #{vid}")
    if video["products"]:
        st.caption(md(video["products"]))
    with st.form(f"pub_{vid}", border=False):
        planned = st.date_input(
            "Data planejada",
            date.fromisoformat(video["planned_date"]) if video["planned_date"] else None,
            format="DD/MM/YYYY")
        when = None
        if published:
            when = st.date_input("Publicado em", pub.day_of(video) or date.today(), format="DD/MM/YYYY")
        notes = st.text_area("Observações", video["notes"])
        link = st.text_input("Link da publicação", video["publication_link"], placeholder="https://")
        left, right = st.columns(2)
        saved = left.form_submit_button("Salvar", width="stretch")
        post = not published and right.form_submit_button(
            "Marcar como publicado", type="primary", width="stretch")
    if saved or post:
        try:
            pub.save(vid, planned, notes, link, when)
            if post:
                pub.mark_published(vid, date.today())
            flash("Marcado como publicado." if post else "Salvo.")
            st.rerun()
        except ValueError as error:
            st.error(str(error))
    if video["publication_link"]:
        st.link_button("Abrir publicação", video["publication_link"])


def chip(video: dict, size: int) -> None:
    """Etiqueta clicável de um vídeo."""
    if video["status"] == "publicado":
        icon = ":material/check_circle:"
    elif pub.is_late(video, date.today()):
        icon = ":material/warning:"
    else:
        icon = ":material/schedule:"
    if st.button(md(short(video["title"], size)), key=f"chip_{video['id']}", icon=icon,
                 help=md(f"{video['title']} · {lib.STATUSES[video['status']]}"), width="stretch"):
        edit(video)


def move(step: int) -> None:
    if step == 0:
        state["day"] = date.today()
    elif state["mode"] == "Semana":
        state["day"] += timedelta(weeks=step)
    else:
        state["day"] = pub.shift_month(state["day"], step)


st.title("Calendário")
st.html(CHIP_CSS)
show_flash()
videos = pub.list_publications()
if not videos:
    st.info("Gere um vídeo para começar a planejar as publicações.")
    st.stop()

state.setdefault("day", date.today())
state.setdefault("mode", "Mês")
# mantém a escolha ao trocar de tela
state["mode"] = state["mode"] or "Mês"

previous, today_button, following, title, mode = st.columns([1, 2, 1, 5, 3], vertical_alignment="center")
previous.button("", icon=":material/chevron_left:", on_click=move, args=(-1,), width="stretch",
                help="Anterior")
today_button.button("Hoje", on_click=move, args=(0,), width="stretch")
following.button("", icon=":material/chevron_right:", on_click=move, args=(1,), width="stretch",
                 help="Próximo")
mode.segmented_control("Visão", ["Mês", "Semana"], key="mode", label_visibility="collapsed")

day = state["day"]
weekly = state["mode"] == "Semana"
if weekly:
    start = pub.week_start(day)
    weeks = [[start + timedelta(days=i) for i in range(7)]]
    title.subheader(f"{start:%d/%m} a {weeks[0][-1]:%d/%m/%Y}")
else:
    weeks = pub.month_weeks(day)
    title.subheader(f"{MONTHS[day.month - 1]} de {day.year}")

by_day: dict[date, list[dict]] = {}
for video in videos:
    if pub.day_of(video):
        by_day.setdefault(pub.day_of(video), []).append(video)

for column, name in zip(st.columns(7, gap="xxsmall"), WEEKDAYS):
    column.caption(name)
for week in weeks:
    for column, current in zip(st.columns(7, gap="xxsmall"), week):
        with column.container(border=True, height=360 if weekly else 132, gap="xxsmall"):
            if current == date.today():
                st.markdown(f":blue-background[**{current.day}**]")
            elif weekly or current.month == day.month:
                st.markdown(f"{current.day}")
            else:
                st.caption(f"{current.day}")
            for video in by_day.get(current, []):
                chip(video, 30 if weekly else 20)

st.caption(":material/schedule: planejado · :material/check_circle: publicado · "
           ":material/warning: atrasado. Clique em um vídeo para editar. A postagem é feita "
           "por você, no TikTok Studio.")

visible = {current for week in weeks for current in week}
late = [v for v in videos if pub.is_late(v, date.today()) and pub.day_of(v) not in visible]
undated = [v for v in videos if pub.day_of(v) is None]
for heading, items in (("Atrasados", late), ("Sem data", undated)):
    if items:
        st.subheader(f"{heading} ({len(items)})")
        columns = st.columns(3)
        for index, video in enumerate(items):
            with columns[index % 3]:
                chip(video, 30)
