"""Aba Vídeo do projeto."""
import tempfile
from pathlib import Path

import streamlit as st

from core import video_renderer as vr


def video_section(project: dict) -> None:
    with st.form("video"):
        left, right = st.columns(2)
        seconds = left.slider("Segundos por produto", 3, 10, 5)
        transition = right.selectbox("Transição", list(vr.TRANSITIONS), format_func=vr.TRANSITIONS.get)
        features = st.toggle("Mostrar até 3 características na tela", True)
        music = st.file_uploader("Música de fundo (opcional)", type=["mp3", "wav", "m4a", "ogg"])
        volume = st.slider("Volume da música (%)", 0, 100, 60)
        st.caption("Use só músicas que você tem autorização para publicar.")
        submitted = st.form_submit_button("Gerar vídeo", type="primary")

    if submitted:
        bar = st.progress(0.0, "Gerando o vídeo. Não mude de tela até terminar.")
        try:
            with tempfile.TemporaryDirectory() as folder:
                track = None
                if music:
                    track = Path(folder) / f"musica{Path(music.name).suffix.lower()}"
                    track.write_bytes(music.getvalue())
                vr.render_project(project["id"], seconds, transition, features, track,
                                  volume / 100, lambda v: bar.progress(min(v, 1.0), "Gerando o vídeo..."))
            bar.empty()
            st.success("Vídeo pronto.")
        except (ValueError, RuntimeError, OSError) as error:
            bar.empty()
            st.error(str(error))

    video = vr.latest_video(project["id"])
    if video:
        st.subheader("Último vídeo")
        preview, info = st.columns([1, 2])
        preview.video(str(video))
        info.caption("Arquivos (vídeo, roteiro, legenda e capa):")
        info.code(str(video.parent), language=None)
        legend = video.parent / "legenda.txt"
        if legend.exists():
            info.caption("Legenda sugerida:")
            info.code(legend.read_text(encoding="utf-8"), language=None, wrap_lines=True)
