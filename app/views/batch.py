import streamlit as st

from core import batch_renderer as br
from core import project_manager as pj
from core import template_manager as tm
from ui import flash, md, show_flash

CURRENT = "Ajustes usados por último na aba Vídeo"


@st.fragment(run_every=1)
def queue() -> None:
    jobs = br.jobs()
    if not jobs:
        st.caption("A fila está vazia.")
        return
    done = sum(j["status"] == br.DONE for j in jobs)
    st.caption(f"{done} de {len(jobs)} prontos")
    for job in jobs:
        with st.container(border=True):
            st.markdown(f"**{md(job['title'])}** · {job['status']}")
            if job["status"] == br.RUNNING:
                st.progress(min(job["progress"], 1.0))
            if job["status"] == br.FAILED:
                st.text(job["error"])
                if st.button("Tentar de novo", key=f"retry_{job['id']}"):
                    br.retry(job["id"])
    left, right = st.columns(2)
    if left.button("Cancelar os que aguardam", width="stretch"):
        br.cancel_waiting()
    if right.button("Limpar finalizados", width="stretch"):
        br.clear_finished()


st.title("Lote")
show_flash()
projects = {p["id"]: p for p in pj.list_projects()}
if not projects:
    st.info("Crie um projeto com produtos e roteiro para usar o lote.")
else:
    templates = tm.list_templates()
    with st.form("batch", clear_on_submit=True):
        chosen = st.multiselect("Projetos", list(projects), placeholder="Escolha quantos quiser",
                                format_func=lambda i: f"{projects[i]['title']} (#{i})")
        template = st.selectbox("Template", [CURRENT, *templates])
        if st.form_submit_button("Gerar em fila", type="primary") and chosen:
            options = templates.get(template) or st.session_state.get("video_options", tm.DEFAULTS)
            flash(f"{br.add(chosen, options)} projeto(s) adicionado(s) à fila.")
            st.rerun()
st.caption("Os vídeos são gerados um por vez. Pode mudar de tela, mas não feche a janela do terminal.")
queue()
