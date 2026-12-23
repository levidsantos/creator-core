from datetime import datetime

import streamlit as st

from core import backup
from core import batch_renderer as br
from ui import flash, show_flash

KINDS = {"manual": "Manual", "auto": "Automático", "antes-restaurar": "Antes de restaurar"}


def label(path) -> str:
    kind = next((v for k, v in KINDS.items() if path.name.startswith(k + "-")), "Arquivo")
    when = datetime.fromtimestamp(path.stat().st_mtime)
    return f"{when:%d/%m/%Y %H:%M:%S} · {kind} · {path.name}"


st.title("Backups")
show_flash()
st.caption("Copia o banco: produtos, projetos, roteiros, calendário e resultados. Fotos, músicas, "
           "gravações e vídeos não entram; para guardá-los, copie as pastas data e output.")
if st.button("Criar backup agora", type="primary"):
    try:
        backup.create()
        flash("Backup criado.")
        st.rerun()
    except (ValueError, OSError) as error:
        st.error(str(error))

files = {p.name: p for p in backup.list_backups()}
if not files:
    st.info("Nenhum backup ainda.")
    st.stop()
chosen = files[st.selectbox("Backups salvos", list(files), format_func=lambda n: label(files[n]))]
st.download_button("Baixar este backup", chosen.read_bytes(), file_name=chosen.name)

st.subheader("Restaurar")
st.warning("Os dados atuais são substituídos pelos deste backup. Antes disso o app guarda uma cópia.")
confirmed = st.checkbox("Entendi e quero restaurar", key=f"confirm_{chosen.name}")
if st.button("Restaurar backup", disabled=not confirmed):
    if any(j["status"] in (br.WAITING, br.RUNNING) for j in br.jobs()):
        st.error("Há vídeos na fila. Espere terminar ou cancele antes de restaurar.")
    else:
        try:
            backup.restore(chosen)
            st.session_state.clear()
            flash("Backup restaurado.")
            st.rerun()
        except (ValueError, OSError) as error:
            st.error(str(error))
