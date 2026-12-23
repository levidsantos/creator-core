"""Aba Vídeo do projeto."""
import hashlib
import subprocess
import tempfile
from pathlib import Path

import streamlit as st

from core import narration
from core import project_manager as pj
from core import video_renderer as vr
from ui import md

state = st.session_state


def recordings(project: dict) -> None:
    """Um áudio por cena: gravado aqui ou enviado como arquivo."""
    script = pj.load_script(project)
    if not script:
        st.info("Gere e salve o roteiro para gravar as falas.")
        return
    pid = project["id"]
    done = sum(1 for s in script if narration.find(pid, s["key"]))
    st.caption(f"{done} de {len(script)} cenas com áudio. Cenas sem áudio ficam só com legenda.")
    for scene in script:
        key, text = scene["key"], scene["text"]
        saved = narration.find(pid, key)
        label = f"{'✓' if saved else '○'} {md(scene['label'])}"
        with st.expander(label, expanded=state.get("open_scene") == f"{pid}_{key}"):
            st.text(text)
            widget = f"{pid}_{key}_{state.get('audio_version', 0)}"
            recorded = st.audio_input("Gravar", key=f"rec_{widget}", sample_rate=48000)
            uploaded = st.file_uploader("ou enviar um arquivo", type=["wav", "mp3", "m4a", "ogg"],
                                        key=f"up_{widget}")
            for source in (recorded, uploaded):
                if source is None:
                    continue
                content = source.getvalue()
                mark = f"saved_{widget}_{hashlib.md5(content).hexdigest()}"
                if mark in state:
                    continue
                try:
                    narration.save(pid, key, content, Path(source.name).suffix or ".wav", text)
                except (ValueError, OSError) as error:
                    st.error(str(error))
                    continue
                state[mark] = True
                state["open_scene"] = f"{pid}_{key}"
                st.rerun()
            if saved:
                if narration.is_outdated(pid, key, text):
                    st.warning("A frase mudou depois desta gravação. Vale gravar de novo.")
                st.audio(str(saved))
                if st.button("Apagar áudio", key=f"del_{widget}"):
                    narration.delete(pid, key)
                    state["audio_version"] = state.get("audio_version", 0) + 1
                    st.rerun()


SAMPLE = "Este mouse custa R$ 150,00 - e vem com base de carregamento. O link está na bio."


def voice_options(voice: str, options: dict) -> None:
    """Velocidade, escolha da voz e amostra para comparar antes de gerar."""
    if voice == "piper":
        chosen = st.selectbox("Voz", list(narration.PIPER_VOICES), format_func=narration.PIPER_VOICES.get,
                              key="piper_voice")
        options["piper_voice"] = chosen
        if not narration.piper_installed(chosen):
            st.info("Essa voz ainda não foi baixada. Precisa de internet só desta vez.")
            if st.button("Baixar voz"):
                try:
                    with st.spinner("Baixando..."):
                        narration.download_piper(chosen)
                    st.rerun()
                except ValueError as error:
                    st.error(str(error))
            return
    options["speed"] = st.slider("Velocidade da voz", -5, 5, 0, key=f"speed_{voice}")
    text = st.text_input("Frase de teste", SAMPLE, key="sample_text")
    if st.button("Ouvir amostra") and text.strip():
        try:
            with tempfile.TemporaryDirectory() as folder:
                output = Path(folder) / "amostra.wav"
                if voice == "piper":
                    narration.synthesize_piper(text, output, options["piper_voice"], options["speed"])
                else:
                    narration.synthesize(text, output, options["speed"])
                st.audio(output.read_bytes(), format="audio/wav")
        except (ValueError, OSError, subprocess.TimeoutExpired) as error:
            st.error(str(error))


def video_section(project: dict) -> None:
    pid = project["id"]
    style = st.radio("Estilo", list(vr.STYLES), format_func=vr.STYLES.get, horizontal=True,
                     key=f"style_{pid}")
    options: dict = {"style": style}
    left, right = st.columns(2)
    options["transition"] = right.selectbox("Transição", list(vr.TRANSITIONS), key=f"tr_{style}_{pid}",
                                            index=0 if style == "visual" else 2,
                                            format_func=vr.TRANSITIONS.get)
    if style == "visual":
        options["product_seconds"] = left.slider("Segundos por produto", 3, 10, 5, key=f"sec_{pid}")
        options["show_features"] = st.toggle("Mostrar até 3 características na tela", True, key=f"ft_{pid}")
    else:
        voice = left.selectbox("Narração", list(vr.VOICES), format_func=vr.VOICES.get, key=f"voice_{pid}")
        options["voice"] = voice
        if voice == "gravada":
            recordings(project)
        elif voice in ("piper", "artificial"):
            voice_options(voice, options)

    music = st.file_uploader("Música de fundo (opcional)", type=["mp3", "wav", "m4a", "ogg"], key=f"mus_{pid}")
    default = 60 if style == "visual" else 15
    volume = st.slider("Volume da música (%)", 0, 100, default, key=f"vol_{style}_{pid}")
    st.caption("Use só músicas que você tem autorização para publicar.")

    if st.button("Gerar vídeo", type="primary"):
        bar = st.progress(0.0, "Preparando. Não mude de tela até terminar.")
        try:
            with tempfile.TemporaryDirectory() as folder:
                track = None
                if music:
                    track = Path(folder) / f"musica{Path(music.name).suffix.lower()}"
                    track.write_bytes(music.getvalue())
                vr.render_project(pid, music=track, volume=volume / 100,
                                  on_progress=lambda v: bar.progress(min(v, 1.0), "Gerando o vídeo..."),
                                  **options)
            bar.empty()
            st.success("Vídeo pronto.")
        except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired) as error:
            bar.empty()
            st.error(str(error))

    video = vr.latest_video(pid)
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
