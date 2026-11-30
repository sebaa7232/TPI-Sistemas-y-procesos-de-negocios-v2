"""Pantalla provisoria para secciones que se construyen en partes posteriores."""
import streamlit as st


def mostrar(item: dict, sesion: dict):
    st.title(f"{item['icono']} {item['titulo']}")
    st.info(f"Esta sección se construye en la **Parte {item['parte']}** del prototipo.")
    st.markdown(f"**Objetivo:** {item['objetivo']}")
    st.caption("Pantallas previstas: " + ", ".join(item["pantallas"]))
