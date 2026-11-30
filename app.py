"""Punto de entrada web del prototipo (Streamlit).   Ejecutar:  streamlit run app.py

Flujo: si no hay sesión -> pantalla de login; si hay sesión -> menú lateral según el rol
y la pantalla elegida. Cada sección vive en vistas/<modulo>.py con una función
`mostrar(sesion)`. Si el módulo todavía no existe, se muestra un aviso provisorio.
"""
import importlib

import streamlit as st

from core.db import bd_existe
from core.navegacion import ROL_LABEL, item_por_id, menu_para, puede_acceder
from core.seed import inicializar_bd
from vistas import login, placeholder

st.set_page_config(page_title="CaPaz S.A.", page_icon="🎭", layout="wide")


def asegurar_bd():
    """Si no existe la base de datos, la crea con datos demo (fechas relativas a hoy)."""
    if not bd_existe():
        with st.spinner("Creando la base de datos con datos de demostración..."):
            inicializar_bd()
        st.rerun()


def cerrar_sesion():
    for clave in list(st.session_state.keys()):
        del st.session_state[clave]


def barra_lateral(sesion: dict, items: list[dict]):
    por_id = {i["id"]: i for i in items}
    if st.session_state.get("menu") not in por_id:
        st.session_state["menu"] = "inicio"
    with st.sidebar:
        st.markdown("### 🎭 CaPaz S.A.")
        st.markdown(f"**{sesion['nombre']}**")
        st.caption(ROL_LABEL[sesion["rol"]])
        st.radio("Menú", list(por_id), key="menu", label_visibility="collapsed",
                 format_func=lambda k: f"{por_id[k]['icono']}  {por_id[k]['titulo']}")
        if sesion["rol"] == "administrativo":
            with st.expander("Datos de demostración"):
                st.caption("Borra TODO y vuelve a cargar los datos demo con fechas actualizadas a hoy (útil antes de una demostración).")
                confirma = st.checkbox("Confirmo que quiero reiniciar los datos", key="confirmar_reinicio")
                if st.button("Reiniciar datos demo", key="reiniciar_demo"):
                    if confirma:
                        inicializar_bd()
                        st.session_state["menu"] = "inicio"
                        st.session_state.pop("confirmar_reinicio", None)
                        st.rerun()
                    else:
                        st.warning("Marcá la casilla para confirmar.")
        st.divider()
        st.button("Cerrar sesión", on_click=cerrar_sesion)


def mostrar_seccion(item: dict, sesion: dict):
    """Carga vistas/<modulo>.py si existe; si no, muestra la pantalla provisoria."""
    nombre = f"vistas.{item['modulo']}"
    try:
        modulo = importlib.import_module(nombre)
    except ModuleNotFoundError as e:
        if e.name != nombre:
            raise  # el módulo existe pero falla una importación interna: que se vea el error real
        placeholder.mostrar(item, sesion)
        return
    modulo.mostrar(sesion)


asegurar_bd()
sesion = st.session_state.get("sesion")
if not sesion:
    login.mostrar()
    st.stop()

items = menu_para(sesion["rol"])
barra_lateral(sesion, items)
item = item_por_id(st.session_state["menu"])
if not puede_acceder(sesion["rol"], item["id"]):
    st.error("No tenés permiso para ver esta sección.")
    st.stop()
mostrar_seccion(item, sesion)
