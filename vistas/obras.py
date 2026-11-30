"""P09 – Obras: registrar, consultar y modificar (reutiliza el ABM genérico)."""
import streamlit as st

from vistas import componentes as ui


def mostrar(sesion: dict):
    st.title("🎭 Obras")
    ui.mostrar_mensajes("obras_flash")
    e = ui.entidad("obra")
    st.caption(f"Pantalla {e['pantalla']} · {e['objetivo']}")
    tab_consultar, tab_registrar, tab_modificar = st.tabs(["📋 Consultar", "➕ Registrar", "✏️ Modificar"])
    with tab_consultar:
        ui.abm_consultar(e)
    with tab_registrar:
        ui.abm_registrar(e, "obras_flash")
    with tab_modificar:
        ui.abm_modificar(e, "obras_flash")
