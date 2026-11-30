"""P03 a P08 – Administración (ABM) de los catálogos de soporte.

Un único componente dibuja el ABM de cualquier catálogo leyendo su definición en
`core/abm.py` (ENTIDADES). Cada catálogo tiene tres pestañas: Consultar, Registrar, Modificar.
Los componentes viven en vistas/componentes.py (también los usa vistas/obras.py).
"""
import streamlit as st

from core import abm
from vistas import componentes as ui


def mostrar(sesion: dict):
    st.title("⚙️ Administración (ABM)")
    st.caption("Catálogos de soporte del sistema: Registrar · Modificar · Consultar")
    ui.mostrar_mensajes()

    claves = [k for k, v in abm.ENTIDADES.items() if v.get("en_maestros", True)]
    clave = st.selectbox("Catálogo", claves, key="abm_catalogo",
                         format_func=lambda c: f"{abm.ENTIDADES[c]['icono']}  {abm.ENTIDADES[c]['titulo']}")
    e = ui.entidad(clave)

    st.subheader(f"{e['icono']} {e['titulo']}")
    st.caption(f"Pantalla {e['pantalla']} · {e['objetivo']}")
    if e.get("nota"):
        st.info(e["nota"])

    tab_consultar, tab_registrar, tab_modificar = st.tabs(["📋 Consultar", "➕ Registrar", "✏️ Modificar"])
    with tab_consultar:
        ui.abm_consultar(e)
    with tab_registrar:
        ui.abm_registrar(e)
    with tab_modificar:
        ui.abm_modificar(e)
