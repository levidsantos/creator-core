"""Ponto de entrada: streamlit run app/main.py"""
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st

from core import backup
from core.database import init_db

st.set_page_config(page_title="Tech no Radar Studio", page_icon=":material/radar:", layout="wide")

try:
    backup.auto_backup()  # antes do init_db, para copiar o banco antes de atualizá-lo
    init_db()
except (sqlite3.Error, OSError) as error:
    st.error(
        "Não foi possível abrir o banco de dados. Feche outros programas que "
        f"usem a pasta data e recarregue a página. Se continuar, há cópias do banco em data/backups. "
        f"Detalhe: {error}"
    )
    st.stop()


pages = [st.Page("views/dashboard.py", title="Dashboard", icon=":material/dashboard:", default=True)]
pages.append(st.Page("views/products.py", title="Produtos", url_path="produtos", icon=":material/inventory_2:"))
pages.append(st.Page("views/collections.py", title="Coleções", url_path="colecoes", icon=":material/folder:"))
pages.append(st.Page("views/projects.py", title="Projetos", url_path="projetos", icon=":material/movie:"))
pages.append(st.Page("views/library.py", title="Biblioteca", url_path="biblioteca", icon=":material/video_library:"))
pages.append(st.Page("views/batch.py", title="Lote", url_path="lote", icon=":material/playlist_play:"))
for file, title, url, icon in [
    ("calendar", "Calendário", "calendario", "calendar_month"),
    ("results", "Resultados", "resultados", "bar_chart"),
    ("backups", "Backups", "backups", "save"),
]:
    pages.append(st.Page(f"views/{file}.py", title=title, url_path=url, icon=f":material/{icon}:"))

st.navigation({"tech_no_radar": pages}).run()
