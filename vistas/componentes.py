"""Piezas de interfaz reutilizables por varias pantallas (formularios ABM y mensajes diferidos)."""
from datetime import date, timedelta

import pandas as pd
import streamlit as st

from core import abm

FECHA_MIN, FECHA_MAX = date(1900, 1, 1), date(2100, 12, 31)


# ---------- mensajes diferidos (sobreviven al st.rerun) ----------
def avisar(nivel: str, texto: str, clave: str = "abm_flash"):
    st.session_state.setdefault(clave, []).append((nivel, texto))


def mostrar_mensajes(clave: str = "abm_flash"):
    """Muestra y borra los mensajes diferidos. Niveles: success, warning, error, info y 'codigo'
    (texto de ancho fijo: recibos, tickets, comprobantes)."""
    for nivel, texto in st.session_state.pop(clave, []):
        if nivel == "codigo":
            st.code(texto, language=None)
        else:
            {"warning": st.warning, "error": st.error, "info": st.info}.get(nivel, st.success)(texto)


def mostrar_errores(errores):
    for err in errores:
        st.error(err)


# ---------- controles según el tipo de campo ----------
def _fecha_por_defecto(texto):
    if texto == "hoy":
        return date.today()
    if isinstance(texto, str) and texto.startswith("hoy+"):
        return date.today() + timedelta(days=int(texto[4:]))
    return date.fromisoformat(texto) if texto else date.today()


def widget(campo: dict, valor, key: str):
    """Dibuja el control adecuado según el tipo de campo y devuelve el valor ingresado."""
    etq, tipo = campo["etiqueta"] + (" *" if campo.get("requerido") else ""), campo["tipo"]
    if tipo == "texto":
        return st.text_input(etq, value=valor or "", key=key)
    if tipo == "entero":
        ini = int(valor) if valor is not None else int(campo.get("default", campo.get("min", 0)))
        return st.number_input(etq, min_value=int(campo.get("min", 0)), max_value=int(campo.get("max", 10**9)),
                               value=ini, step=1, key=key)
    if tipo == "decimal":
        ini = float(valor) if valor is not None else float(campo.get("default", campo.get("min", 0.0)))
        return st.number_input(etq, min_value=float(campo.get("min", 0.0)), max_value=float(campo.get("max", 10.0**9)),
                               value=ini, step=0.5, key=key)
    if tipo == "fecha":
        ini = date.fromisoformat(valor) if valor else _fecha_por_defecto(campo.get("default"))
        return st.date_input(etq, value=ini, min_value=FECHA_MIN, max_value=FECHA_MAX, key=key)
    if tipo == "bool":
        ini = bool(valor) if valor is not None else bool(campo.get("default", False))
        return st.checkbox(campo["etiqueta"], value=ini, key=key)
    if tipo in ("select_fk", "select_fijo"):
        opciones = abm.opciones_campo(campo)
        etiquetas = dict(opciones)
        ids = [o[0] for o in opciones]
        if tipo == "select_fk" and not campo.get("requerido"):
            ids = [None] + ids
            etiquetas[None] = "(ninguna)"
        actual = valor if valor is not None else campo.get("default")
        indice = ids.index(actual) if actual in ids else 0
        return st.selectbox(etq, ids, index=indice, format_func=lambda v: etiquetas.get(v, str(v)), key=key)
    return None


# ---------- las tres pestañas de un ABM ----------
def entidad(clave: str) -> dict:
    return {**abm.ENTIDADES[clave], "clave": clave}


def abm_consultar(e: dict):
    filas = abm.listar(e["clave"])
    filtro = st.text_input("Buscar", key=f"{e['clave']}_buscar", placeholder="Escribí para filtrar la tabla")
    if filtro:
        filas = [f for f in filas if filtro.lower() in " ".join(str(v) for v in f.values()).lower()]
    st.caption(f"{len(filas)} registro(s)")
    if filas:
        st.dataframe(pd.DataFrame(filas), hide_index=True)
    else:
        st.info("No hay registros para mostrar.")


def abm_registrar(e: dict, flash: str = "abm_flash"):
    k = e["clave"]
    claves = {c["nombre"]: f"{k}_reg_{c['nombre']}" for c in e["campos"]}
    with st.form(f"{k}_form_reg"):
        datos = {c["nombre"]: widget(c, None, claves[c["nombre"]]) for c in e["campos"]}
        enviar = st.form_submit_button(f"Registrar {e['singular']}", type="primary")
    if enviar:
        nuevo_id, errores = abm.crear(k, datos)
        if errores:
            mostrar_errores(errores)
        else:
            for clave in claves.values():          # limpia el formulario para el próximo alta
                st.session_state.pop(clave, None)
            avisar("success", f"Se registró el/la {e['singular']} (ID {nuevo_id}).", flash)
            st.rerun()


def abm_modificar(e: dict, flash: str = "abm_flash"):
    k = e["clave"]
    opciones = abm.opciones_registro(k)
    if not opciones:
        st.info("Todavía no hay registros para modificar.")
        return
    etiquetas = dict(opciones)
    elegido = st.selectbox(f"Elegí el/la {e['singular']} a modificar", [o[0] for o in opciones],
                           format_func=lambda i: etiquetas[i], key=f"{k}_mod_sel")
    actual = abm.obtener(k, elegido)
    with st.form(f"{k}_form_mod"):
        datos = {c["nombre"]: widget(c, actual[c["nombre"]], f"{k}_mod_{elegido}_{c['nombre']}")
                 for c in e["campos"]}
        enviar = st.form_submit_button("Guardar cambios", type="primary")
    if enviar:
        ok, errores, avisos = abm.actualizar(k, elegido, datos)
        if not ok:
            mostrar_errores(errores)
        else:
            avisar("success", f"Se actualizó el/la {e['singular']} (ID {elegido}).", flash)
            for texto in avisos:
                avisar("warning", texto, flash)
            st.rerun()
