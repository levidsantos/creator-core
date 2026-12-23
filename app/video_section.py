"""Aba Vídeo do projeto."""
import hashlib
import subprocess
import tempfile
from pathlib import Path

import streamlit as st

from core import narration
from core import project_manager as pj
from core import template_manager as tm
from core import video_renderer as vr
from core.look import FONTS
from ui import flash, md

state = st.session_state
SAMPLE = "Este mouse custa R$ 150,00 - e vem com base de carregamento. O link está na bio."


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


def voice_options(voice: str) -> None:
    """Velocidade, escolha da voz e amostra para comparar antes de gerar."""
    if voice == "piper":
        chosen = st.selectbox("Voz", list(narration.PIPER_VOICES), key="opt_piper_voice",
                              format_func=narration.PIPER_VOICES.get)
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
    st.slider("Velocidade da voz", -5, 5, key="opt_speed")
    text = st.text_input("Frase de teste", SAMPLE, key="sample_text")
    if st.button("Ouvir amostra") and text.strip():
        try:
            with tempfile.TemporaryDirectory() as folder:
                output = Path(folder) / "amostra.wav"
                if voice == "piper":
                    narration.synthesize_piper(text, output, state["opt_piper_voice"], state["opt_speed"])
                else:
                    narration.synthesize(text, output, state["opt_speed"])
                st.audio(output.read_bytes(), format="audio/wav")
        except (ValueError, OSError, subprocess.TimeoutExpired) as error:
            st.error(str(error))


# ---------- opções ----------

def init_options() -> None:
    """Mantém os ajustes ao trocar de tela, projeto ou estilo."""
    saved = state.get("video_options", tm.DEFAULTS)
    for name, default in tm.DEFAULTS.items():
        state[f"opt_{name}"] = state.get(f"opt_{name}", saved.get(name, default))
    if state["opt_music"] not in ["", *tm.list_music()]:
        state["opt_music"] = ""


def current_options() -> dict:
    return {name: state[f"opt_{name}"] for name in tm.DEFAULTS}


def apply_template() -> None:
    options = tm.list_templates().get(state.get("template"))
    if options:
        for name, value in options.items():
            if name != "music" or value in ["", *tm.list_music()]:
                state[f"opt_{name}"] = value


def style_changed() -> None:
    visual = state["opt_style"] == "visual"
    state["opt_music_volume"] = 60 if visual else 15
    state["opt_transition"] = "fade" if visual else "cut"


def music_section() -> None:
    uploaded = st.file_uploader("Adicionar música", type=["mp3", "wav", "m4a", "ogg"],
                                key=f"mus_{state.get('music_count', 0)}")
    if uploaded:
        try:
            state["opt_music"] = tm.add_music(uploaded.name, uploaded.getvalue())
            state["music_count"] = state.get("music_count", 0) + 1
            st.rerun()
        except (ValueError, OSError) as error:
            st.error(str(error))
    st.selectbox("Música de fundo", ["", *tm.list_music()], key="opt_music",
                 format_func=lambda n: n or "Sem música")
    st.slider("Volume da música (%)", 0, 100, key="opt_music_volume")
    st.caption("Use só músicas que você tem autorização para publicar.")


def look_section() -> None:
    with st.expander("Aparência"):
        st.selectbox("Fonte do vídeo", list(FONTS), key="opt_font")
        first, second, third = st.columns(3)
        first.color_picker("Fundo", key="opt_background")
        second.color_picker("Texto", key="opt_text")
        third.color_picker("Destaque", key="opt_accent")
        st.text_input("Marca no topo (deixe vazio para ocultar)", max_chars=30, key="opt_brand")
        st.slider("Posição dos textos (negativo sobe)", -100, 100, step=10, key="opt_text_offset")
        st.slider("Intensidade do zoom (%)", 0, 200, step=10, key="opt_zoom")
        st.slider("Duração da transição (s)", 0.1, 1.0, step=0.1, key="opt_transition_seconds")
        st.toggle("Animar a entrada dos textos", key="opt_animate")
        st.toggle("Barra de progresso", key="opt_progress_bar")


def templates_section() -> None:
    with st.expander("Salvar ou excluir template"):
        name = st.text_input("Nome do template", key="template_name", placeholder="Meu padrão")
        if st.button("Salvar template"):
            try:
                tm.save_template(name, current_options())
                flash("Template salvo.")
                st.rerun()
            except ValueError as error:
                st.error(str(error))
        chosen = state.get("template")
        if chosen and st.button(f"Excluir o template “{chosen}”"):
            tm.delete_template(chosen)
            del state["template"]
            flash("Template excluído.")
            st.rerun()


def video_section(project: dict) -> None:
    pid = project["id"]
    init_options()
    templates = list(tm.list_templates())
    if templates:
        st.selectbox("Carregar template", templates, index=None, key="template",
                     on_change=apply_template, placeholder="Escolha um template salvo")
    style = st.radio("Estilo", list(vr.STYLES), format_func=vr.STYLES.get, horizontal=True,
                     key="opt_style", on_change=style_changed)
    left, right = st.columns(2)
    right.selectbox("Transição", list(vr.TRANSITIONS), format_func=vr.TRANSITIONS.get,
                    key="opt_transition")
    if style == "visual":
        left.slider("Segundos por produto", 3, 10, key="opt_product_seconds")
        st.toggle("Mostrar até 3 características na tela", key="opt_show_features")
    else:
        voice = left.selectbox("Narração", list(vr.VOICES), format_func=vr.VOICES.get, key="opt_voice")
        if voice != "nenhuma":
            st.slider("Volume da narração (%)", 0, 150, step=10, key="opt_narration_volume")
        if voice == "gravada":
            recordings(project)
        elif voice in ("piper", "artificial"):
            voice_options(voice)
    music_section()
    look_section()
    templates_section()
    state["video_options"] = options = current_options()

    first, second = st.columns(2)
    if first.button("Ver prévia", width="stretch"):
        try:
            kwargs = tm.render_kwargs(options)
            names = ("style", "product_seconds", "show_features", "voice", "look")
            images = vr.preview(pid, **{k: kwargs[k] for k in names})
            columns = [c for _ in range(0, len(images), 4) for c in st.columns(4)]
            for column, image in zip(columns, images):
                column.image(image, width="stretch")
            st.caption("Um quadro por cena. Animações e som só aparecem no vídeo gerado.")
        except (ValueError, OSError) as error:
            st.error(str(error))

    if second.button("Gerar vídeo", type="primary", width="stretch"):
        bar = st.progress(0.0, "Preparando. Não mude de tela até terminar.")
        try:
            vr.render_project(pid, on_progress=lambda v: bar.progress(min(v, 1.0), "Gerando o vídeo..."),
                              **tm.render_kwargs(options))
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
