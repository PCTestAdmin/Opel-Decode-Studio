"""Streamlit language helpers; values and exported data stay unchanged."""
from .i18n import LANGUAGES, translate

def t(text):
    import streamlit as st
    return translate(text,st.session_state.get("ui_language","de"))
