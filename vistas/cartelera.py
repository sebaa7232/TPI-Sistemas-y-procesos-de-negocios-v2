"""P10 – Cartelera y funciones.

Todos los roles con acceso consultan la cartelera. El personal administrativo además
programa, reprograma y cancela funciones (validadas con core/reglas.py).
"""
from datetime import date, time, timedelta

import pandas as pd
import streamlit as st

from core import abm, programacion
from core.db import consultar
from vistas import componentes as ui

FLASH = "cartelera_flash"
COLUMNAS = {"id": "ID", "fecha": "Fecha", "hora": "Hora", "obra": "Obra", "genero": "Género", "sala": "Sala",
            "estado_visible": "Estado", "precio_platea": "Precio platea", "precio_palco": "Precio palco",
            "vendidas": "Vendidas", "libres": "Libres"}


def _etq(f: dict) -> str:
    return f"{f['fecha']} {f['hora']} – {f['obra']} (sala {f['sala']})"


# ------------------------------------------------------------------ consulta
def _cartelera():
    c1, c2, c3 = st.columns(3)
    desde = c1.date_input("Desde", value=date.today(), key="cart_desde")
    hasta = c2.date_input("Hasta", value=date.today() + timedelta(days=60), key="cart_hasta")
    obras = [(None, "Todas las obras")] + abm.opciones_registro("obra")
    obra_id = c3.selectbox("Obra", [o[0] for o in obras], format_func=dict(obras).get, key="cart_obra")
    todas = st.checkbox("Incluir canceladas y finalizadas", key="cart_todas")

    funciones = programacion.listar_funciones(desde, hasta, obra_id, solo_programadas=not todas)
    st.caption(f"{len(funciones)} función(es)")
    if not funciones:
        st.info("No hay funciones para los filtros elegidos.")
        return
    st.dataframe(pd.DataFrame(funciones)[list(COLUMNAS)].rename(columns=COLUMNAS), hide_index=True)

    st.subheader("Detalle de una función")
    ids = [f["id"] for f in funciones]
    por_id = {f["id"]: f for f in funciones}
    elegido = st.selectbox("Función", ids, format_func=lambda i: _etq(por_id[i]), key="cart_detalle")
    d = programacion.detalle_funcion(elegido)
    f = d["funcion"]
    m1, m2, m3 = st.columns(3)
    m1.metric("Estado", f["estado_visible"])
    m2.metric("Entradas vendidas", f["vendidas"], f"{f['libres']} libres", delta_color="off")
    m3.metric("Recaudación", f"${d['recaudacion_total']:,.0f}")
    st.dataframe(pd.DataFrame(d["disponibilidad"]).drop(columns=["tipo_ubicacion_id"]).rename(columns={
        "planta": "Ubicación", "capacidad": "Capacidad", "ocupados": "Ocupados", "libres": "Libres"}), hide_index=True)
    if d["ventas_por_canal"]:
        st.caption("Ventas por canal: " + " · ".join(
            f"{'Boletería' if c == 'boleteria' else 'Web'}: {v['ventas']} venta(s), ${v['recaudacion']:,.0f}"
            for c, v in d["ventas_por_canal"].items()))
    if d["promociones"]:
        st.caption("Promociones vigentes: " + ", ".join(f"{p['descripcion']} ({p['porcentaje']:g}%)" for p in d["promociones"]))


# ------------------------------------------------------------------ programar
def _tab_programar():
    obras = abm.opciones_registro("obra")
    salas = [(s["id"], f"Sala {s['numero']}") for s in
             consultar("SELECT id, numero FROM sala WHERE estado = 'habilitada' ORDER BY numero")]
    if not obras:
        st.info("Primero registrá al menos una obra en la sección Obras.")
        return
    if not salas:
        st.warning("No hay salas habilitadas.")
        return
    st.caption("Solo se listan las salas habilitadas. Una sala no puede tener dos funciones al mismo día y horario.")
    with st.form("form_programar"):
        obra = st.selectbox("Obra *", [o[0] for o in obras], format_func=dict(obras).get, key="prog_obra")
        c1, c2, c3 = st.columns(3)
        sala = c1.selectbox("Sala *", [s[0] for s in salas], format_func=dict(salas).get, key="prog_sala")
        fecha = c2.date_input("Fecha *", value=date.today() + timedelta(days=1), min_value=date.today(), key="prog_fecha")
        hora = c3.time_input("Hora *", value=time(21, 0), step=900, key="prog_hora")
        p1, p2 = st.columns(2)
        pp = p1.number_input("Precio platea ($) *", min_value=0.0, value=9000.0, step=500.0, key="prog_pp")
        pc = p2.number_input("Precio palco ($) *", min_value=0.0, value=6000.0, step=500.0, key="prog_pc")
        enviar = st.form_submit_button("Programar función", type="primary")
    if enviar:
        nuevo, errores = programacion.programar_funcion(obra, sala, fecha, hora, pp, pc)
        if errores:
            ui.mostrar_errores(errores)
        else:
            ui.avisar("success", f"Función programada (ID {nuevo}): {dict(obras)[obra]} el {fecha} a las "
                                 f"{hora.strftime('%H:%M')} en {dict(salas)[sala]}.", FLASH)
            st.rerun()


# ------------------------------------------------------------------ reprogramar
def _tab_reprogramar():
    funciones = programacion.listar_funciones(solo_programadas=True)
    if not funciones:
        st.info("No hay funciones programadas para modificar.")
        return
    por_id = {f["id"]: f for f in funciones}
    elegido = st.selectbox("Función a reprogramar", list(por_id), format_func=lambda i: _etq(por_id[i]), key="rep_sel")
    f = por_id[elegido]
    if f["vendidas"]:
        st.warning(f"Esta función ya tiene {f['vendidas']} entrada(s) vendida(s). Si cambiás sala, fecha u hora, "
                   "hay que avisar a los compradores.")
    salas = [(s["id"], f"Sala {s['numero']}" + ("" if s["estado"] == "habilitada" else " (inhabilitada)")) for s in
            consultar("SELECT id, numero, estado FROM sala ORDER BY numero")]
    ids_salas = [s[0] for s in salas]
    h, m = (int(x) for x in f["hora"].split(":"))
    with st.form("form_reprogramar"):
        st.markdown(f"**Obra:** {f['obra']} (para cambiar de obra, cancelá y programá una nueva función)")
        c1, c2, c3 = st.columns(3)
        sala = c1.selectbox("Sala *", ids_salas, index=ids_salas.index(f["sala_id"]), format_func=dict(salas).get,
                            key=f"rep_sala_{elegido}")
        fecha = c2.date_input("Fecha *", value=date.fromisoformat(f["fecha"]), min_value=date.today(), key=f"rep_fecha_{elegido}")
        hora = c3.time_input("Hora *", value=time(h, m), step=900, key=f"rep_hora_{elegido}")
        p1, p2 = st.columns(2)
        pp = p1.number_input("Precio platea ($) *", min_value=0.0, value=float(f["precio_platea"]), step=500.0, key=f"rep_pp_{elegido}")
        pc = p2.number_input("Precio palco ($) *", min_value=0.0, value=float(f["precio_palco"]), step=500.0, key=f"rep_pc_{elegido}")
        enviar = st.form_submit_button("Guardar cambios", type="primary")
    if enviar:
        ok, errores, avisos = programacion.reprogramar_funcion(elegido, sala, fecha, hora, pp, pc)
        if not ok:
            ui.mostrar_errores(errores)
        else:
            ui.avisar("success", f"Función reprogramada (ID {elegido}).", FLASH)
            for a in avisos:
                ui.avisar("warning", a, FLASH)
            st.rerun()


# ------------------------------------------------------------------ cancelar
def _tab_cancelar():
    funciones = programacion.listar_funciones(solo_programadas=True)
    if not funciones:
        st.info("No hay funciones programadas para cancelar.")
        return
    por_id = {f["id"]: f for f in funciones}
    elegido = st.selectbox("Función a cancelar", list(por_id), format_func=lambda i: _etq(por_id[i]), key="can_sel")
    imp = programacion.impacto_cancelacion(elegido)
    c1, c2, c3 = st.columns(3)
    c1.metric("Entradas que se anulan", imp["entradas_anuladas"])
    c2.metric("Ventas afectadas", imp["ventas_afectadas"])
    c3.metric("Monto a devolver", f"${imp['monto_a_devolver']:,.0f}")
    st.caption("Al cancelar, la función libera su horario en la sala y sus ventas pagadas quedan anuladas "
               "como devoluciones pendientes. Esta acción no se puede deshacer.")
    confirma = st.checkbox("Confirmo que quiero cancelar esta función", key=f"can_ok_{elegido}")
    if st.button("Cancelar función", type="primary", key=f"can_btn_{elegido}"):
        if not confirma:
            st.warning("Marcá la casilla de confirmación para continuar.")
        else:
            ok, errores, resumen = programacion.cancelar_funcion(elegido)
            if not ok:
                ui.mostrar_errores(errores)
            else:
                ui.avisar("success", f"Función cancelada (ID {elegido}). Se anularon {resumen['entradas_anuladas']} "
                                     f"entrada(s); a devolver: ${resumen['monto_a_devolver']:,.0f}.", FLASH)
                st.rerun()


def mostrar(sesion: dict):
    programacion.actualizar_estados_finalizadas()
    st.title("🎬 Cartelera y funciones")
    ui.mostrar_mensajes(FLASH)
    es_admin = sesion["rol"] == "administrativo"
    nombres = ["📋 Cartelera"] + (["➕ Programar", "✏️ Reprogramar", "🚫 Cancelar"] if es_admin else [])
    tabs = st.tabs(nombres)
    with tabs[0]:
        _cartelera()
    if es_admin:
        with tabs[1]:
            _tab_programar()
        with tabs[2]:
            _tab_reprogramar()
        with tabs[3]:
            _tab_cancelar()
