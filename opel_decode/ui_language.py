"""Streamlit language helpers; values and exported data stay unchanged."""
from .i18n import LANGUAGES, translate

def t(text):
    import streamlit as st
    return translate(text,st.session_state.get("ui_language","de"))


def option_formatter():
    """Capture locale at render time; formatter does not depend on later context."""
    from functools import partial
    import streamlit as st
    return partial(translate,language=st.session_state.get("ui_language","de"))
