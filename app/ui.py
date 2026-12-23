"""Pequenos auxiliares de interface."""
import re

import streamlit as st


def md(text: str) -> str:
    """Mostra o texto do usuário sem virar formatação (inclusive o $ de R$)."""
    return re.sub(r"([\\`*_{}\[\]()#+\-.!|>~$:<])", r"\\\1", text)


def flash(message: str) -> None:
    """Guarda um aviso para aparecer depois que a tela recarregar."""
    st.session_state["flash"] = message


def show_flash() -> None:
    if message := st.session_state.pop("flash", None):
        st.success(message)
