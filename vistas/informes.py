"""P19 – Informes (Gerencia y Administración). Tres informes:

  1. Ventas de entradas por período (diario, semanal, mensual) – boletería y web unificadas.
  2. Asistencia y ocupación por función (diario o semanal).
  3. Estado de cuenta y cuotas de socios (mensual).

Una sola fuente para todos los canales. En el informe 1 solo cuentan las ventas pagadas; las reservas pendientes,
pagos rechazados y devoluciones se muestran aparte. Lógica en core/informes.py.
"""
from datetime import date

import pandas as pd
import streamlit as st

from core import informes as I, programacion
from core.db import consultar
from vistas import componentes as ui

CANALES = {None: "Todos", "boleteria": "Boletería", "web": "Web"}


def _plata(x) -> str:
    return f"${x:,.0f}".replace(",", ".")


def _csv(df: pd.DataFrame, nombre: str, key: str):
    st.download_button("⬇️ Descargar CSV", df.to_csv(index=False).encode("utf-8-sig"), file_name=nombre,
                       mime="text/csv", key=key)


def _filtros() -> dict:
    with st.expander("Filtros", expanded=True):
        c1, c2, c3 = st.columns([1, 1, 1])
        preset = c1.selectbox("Período de ventas", I.PRESETS + ["Personalizado"], index=2, key="inf_preset")
        if preset == "Personalizado":
            desde = c2.date_input("Desde", value=date.today().replace(day=1), key="inf_desde")
            hasta = c3.date_input("Hasta", value=date.today(), key="inf_hasta")
        else:
            desde, hasta = I.rango_preset(preset)
            c2.caption("Desde: " + (str(desde) if desde else "el inicio"))
            c3.caption("Hasta: " + (str(hasta) if hasta else "hoy"))
        c4, c5, c6, c7 = st.columns(4)
        obras = [(None, "Todas las obras")] + [(r["id"], r["nombre"]) for r in consultar("SELECT id, nombre FROM obra ORDER BY nombre")]
        obra_id = c4.selectbox("Obra", [o[0] for o in obras], format_func=dict(obras).get, key="inf_obra")
        funciones = programacion.listar_funciones(obra_id=obra_id)
        opciones_f = [(None, "Todas las funciones")] + [(f["id"], f"{f['fecha']} {f['hora']} – {f['obra']} (sala {f['sala']})") for f in funciones]
        funcion_id = c5.selectbox("Función", [o[0] for o in opciones_f], format_func=dict(opciones_f).get, key="inf_funcion")
        canal = c6.selectbox("Canal", list(CANALES), format_func=CANALES.get, key="inf_canal")
        formas = [None] + I.formas_de_pago()
        forma = c7.selectbox("Forma de pago", formas, format_func=lambda x: x or "Todas", key="inf_forma")
    return {"desde": desde, "hasta": hasta, "obra_id": obra_id, "funcion_id": funcion_id, "canal": canal, "forma_pago": forma}


# ------------------------------------------------------------------ resumen
def _tab_resumen(f: dict):
    r = I.resumen(**f)
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Ventas", r["ventas"])
    c2.metric("Entradas", r["entradas"])
    c3.metric("Total vendido", _plata(r["total"]))
    c4.metric("Descuentos otorgados", _plata(r["descuentos"]))
    c5.metric("Ticket promedio", _plata(r["ticket_promedio"]))
    if not r["ventas"]:
        st.info("No hay ventas para los filtros elegidos.")
        return
    izq, der = st.columns(2)
    with izq:
        st.markdown("**Por canal**")
        canal_df = pd.DataFrame([{"Canal": "Boletería" if c == "boleteria" else "Web", "Ventas": v["ventas"],
                                  "Entradas": v["entradas"], "Total": v["total"]} for c, v in r["por_canal"].items()])
        canal_df["% del total"] = (100 * canal_df["Total"] / r["total"]).round(1)
        st.bar_chart(canal_df.set_index("Canal")[["Total"]])
        st.dataframe(canal_df.assign(Total=canal_df["Total"].map(_plata)), hide_index=True)
    with der:
        st.markdown("**Por forma de pago**")
        pago_df = pd.DataFrame([{"Forma de pago": x["forma_pago"], "Ventas": x["ventas"], "Entradas": x["entradas"],
                                 "Total": x["total"], "% del total": x["pct"]} for x in r["por_forma_pago"]])
        st.bar_chart(pago_df.set_index("Forma de pago")[["Total"]])
        st.dataframe(pago_df.assign(Total=pago_df["Total"].map(_plata)), hide_index=True)
    st.markdown("**Ventas por día**")
    dia_df = pd.DataFrame(r["por_dia"]).rename(columns={"boleteria": "Boletería", "web": "Web"})
    st.bar_chart(dia_df.set_index("fecha")[["Boletería", "Web"]])


# ------------------------------------------------------------------ por función
def _tab_por_funcion(f: dict):
    st.caption("Informe diario de ventas por función: boletería y web unificadas. La ocupación es la actual de cada función.")
    inf = I.informe_por_funcion(**f)
    filas, tot = inf["filas"], inf["totales"]
    if not filas:
        st.info("No hay funciones para los filtros elegidos.")
        return
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total boletería", _plata(tot["total_boleteria"]))
    m2.metric("Total web", _plata(tot["total_web"]))
    m3.metric("TOTAL", _plata(tot["total"]))
    m4.metric("Entradas vendidas", int(tot["entradas"]))

    df = pd.DataFrame(filas)
    st.bar_chart(df.assign(Función=df["obra"] + " " + df["fecha"] + " " + df["hora"]).set_index("Función")[["total_boleteria", "total_web"]]
                 .rename(columns={"total_boleteria": "Boletería", "total_web": "Web"}))
    cols = {"fecha": "Fecha", "hora": "Hora", "obra": "Obra", "sala": "Sala", "estado": "Estado",
            "ventas_boleteria": "Ventas boletería", "ventas_web": "Ventas web", "entradas": "Entradas",
            "total_boleteria": "Total boletería", "total_web": "Total web", "total": "Total",
            "descuentos": "Descuentos", "ocupacion_pct": "Ocupación %", "sugerencia": "Sugerencia"}
    numerico = df[list(cols)].rename(columns=cols)
    visible = numerico.copy()
    for c in ("Total boletería", "Total web", "Total", "Descuentos"):
        visible[c] = visible[c].map(_plata)
    st.dataframe(visible, hide_index=True)
    st.caption("Sugerencias: alta demanda (≥ %g%% de ocupación) y baja convocatoria (< %g%%), solo para funciones futuras." %
               (I.ALTA_DEMANDA_PCT, I.BAJA_CONVOCATORIA_PCT))
    _csv(numerico, "ventas_por_funcion.csv", "inf_csv_funcion")


# ------------------------------------------------------------------ detalle
def _tab_detalle(f: dict):
    filas = I.ventas(**f)
    if not filas:
        st.info("No hay ventas para los filtros elegidos.")
        return
    df = pd.DataFrame(filas)
    df["canal"] = df["canal"].map({"boleteria": "Boletería", "web": "Web"})
    df["funcion"] = df["obra"] + " · " + df["fecha"] + " " + df["hora"]
    cols = {"id": "N° venta", "fecha_hora": "Fecha y hora", "canal": "Canal", "funcion": "Función", "entradas": "Entradas",
            "forma_pago": "Forma de pago", "subtotal": "Subtotal", "descuento_pct": "Desc. %", "descuento_monto": "Descuento ($)",
            "motivo_descuento": "Motivo del descuento", "total": "Total"}
    numerico = df[list(cols)].rename(columns=cols)
    visible = numerico.copy()
    for c in ("Subtotal", "Descuento ($)", "Total"):
        visible[c] = visible[c].map(_plata)
    st.caption(f"{len(df)} venta(s)")
    st.dataframe(visible, hide_index=True)
    _csv(numerico, "detalle_de_ventas.csv", "inf_csv_detalle")


# ------------------------------------------------------------------ pendientes y devoluciones
def _tab_pendientes(f: dict):
    st.markdown("**Ventas no concretadas** (no se suman a las ventas del informe)")
    nc = I.ventas_no_concretadas(f["desde"], f["hasta"], f["obra_id"], f["funcion_id"], f["canal"])
    st.dataframe(pd.DataFrame([{"Situación": r["detalle"], "Ventas": r["ventas"], "Importe": _plata(r["monto"])} for r in nc]),
                 hide_index=True)
    st.markdown("**Devoluciones pendientes** (funciones canceladas con ventas pagadas)")
    dev = I.devoluciones()
    if not dev["filas"]:
        st.success("No hay devoluciones pendientes.")
        return
    st.metric("Total a devolver", _plata(dev["total"]))
    df = pd.DataFrame(dev["filas"])
    df["canal"] = df["canal"].map({"boleteria": "Boletería", "web": "Web"})
    df["total"] = df["total"].map(_plata)
    df["funcion"] = df["obra"] + " · " + df["fecha"] + " " + df["hora"]
    st.dataframe(df[["venta_id", "fecha_hora", "canal", "funcion", "total"]].rename(columns={
        "venta_id": "N° venta", "fecha_hora": "Fecha de venta", "canal": "Canal", "funcion": "Función", "total": "Importe"}),
        hide_index=True)


# ------------------------------------------------------------------ INFORME 2: ocupación por función
def _informe_ocupacion():
    st.caption("Entradas vendidas y lugares disponibles de cada función, con el porcentaje de ocupación sobre la capacidad "
               "habilitada. El período se elige según la **fecha de la función** (no la de la venta).")
    c1, c2, c3 = st.columns(3)
    preset = c1.selectbox("Período (fecha de la función)", I.PRESETS_FUNCION + ["Personalizado"], index=2, key="oc_preset")
    if preset == "Personalizado":
        desde = c2.date_input("Desde", value=date.today(), key="oc_desde")
        hasta = c3.date_input("Hasta", value=date.today(), key="oc_hasta")
    else:
        desde, hasta = I.rango_funciones(preset)
        c2.caption("Desde: " + (str(desde) if desde else "el inicio"))
        c3.caption("Hasta: " + (str(hasta) if hasta else "sin límite"))
    obras = [(None, "Todas las obras")] + [(r["id"], r["nombre"]) for r in consultar("SELECT id, nombre FROM obra ORDER BY nombre")]
    c4, c5 = st.columns(2)
    obra_id = c4.selectbox("Obra", [o[0] for o in obras], format_func=dict(obras).get, key="oc_obra")
    canceladas = c5.checkbox("Incluir funciones canceladas", key="oc_canceladas")

    res = I.ocupacion_por_funcion(desde, hasta, obra_id, incluir_canceladas=canceladas)
    filas, t = res["filas"], res["totales"]
    if not filas:
        st.info("No hay funciones en el período elegido.")
        return
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Funciones", t["funciones"])
    m2.metric("Capacidad habilitada", t["capacidad_habilitada"])
    m3.metric("Entradas vendidas", t["entradas_vendidas"])
    m4.metric("Lugares disponibles", t["disponibles"])
    m5.metric("Ocupación", f"{t['ocupacion_pct']}%" if t["ocupacion_pct"] is not None else "—")

    filas_tabla = []
    for f in filas:
        fila = {"Fecha": f["fecha"], "Hora": f["hora"], "Obra": f["obra"], "Sala": f["sala"], "Estado": f["estado"],
                "Capacidad habilitada": f["capacidad_habilitada"]}
        for u in f["por_ubicacion"]:
            fila[f"{u['planta']} vendidas"] = u["vendidas"]
            fila[f"{u['planta']} disponibles"] = u["disponibles"]
        fila.update({"Entradas vendidas": f["entradas_vendidas"], "Reservadas (sin pagar)": f["reservadas"],
                     "Lugares disponibles": f["disponibles"], "Ocupación %": f["ocupacion_pct"],
                     "Asistencia efectiva": "No registrada"})
        filas_tabla.append(fila)
    df = pd.DataFrame(filas_tabla)
    st.bar_chart(df.assign(Función=df["Obra"] + " " + df["Fecha"] + " " + df["Hora"]).set_index("Función")[["Ocupación %"]].fillna(0))
    st.dataframe(df, hide_index=True)
    st.info("**Entradas vendidas ≠ asistencia efectiva.** Este informe muestra las entradas vendidas (boletería y web). "
            "La cantidad de espectadores que realmente asistieron no se puede informar porque el sistema no registra el ingreso "
            "al teatro: haría falta incorporar un proceso de validación de entradas en la puerta.")
    _csv(df, "ocupacion_por_funcion.csv", "inf_csv_ocupacion")


# ------------------------------------------------------------------ INFORME 3: cuotas y estado de cuenta de socios
def _informe_socios():
    st.caption("Socios registrados, cuota correspondiente al mes, pagos realizados y saldo pendiente al cierre del mes. "
               "Sale de las altas, cuotas y recibos registrados en la gestión de socios.")
    c1, c2, c3 = st.columns([1, 2, 1])
    periodo = c1.selectbox("Mes", I.meses_disponibles(12), key="so_mes")
    texto = c2.text_input("Buscar por documento, apellido o nombre", key="so_texto")
    solo_saldo = c3.checkbox("Solo con saldo pendiente", key="so_saldo")

    res = I.estado_cuenta_socios(periodo, texto=texto, solo_con_saldo=solo_saldo)
    filas, t = res["filas"], res["totales"]
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Socios", t["socios"])
    m2.metric("Cuotas del mes", t["cuotas_correspondientes"], _plata(t["importe_correspondiente"]), delta_color="off")
    m3.metric("Cobrado en el mes", _plata(t["cobrado_en_mes"]))
    m4.metric("Saldo pendiente", _plata(t["saldo_pendiente"]))
    m5.metric("Socios con deuda", t["socios_con_deuda"], f"{t['morosidad_pct']}%", delta_color="off")
    if not filas:
        st.info("No hay socios para los filtros elegidos.")
        return
    df = pd.DataFrame(filas)[["documento", "apellido", "nombre", "estado", "alta", "cuota_periodo", "monto_cuota",
                              "cobrado_en_mes", "cuotas_adeudadas", "saldo_pendiente", "condicion"]].rename(columns={
        "documento": "Documento", "apellido": "Apellido", "nombre": "Nombre", "estado": "Estado", "alta": "Socio desde",
        "cuota_periodo": f"Cuota {periodo}", "monto_cuota": "Importe de la cuota", "cobrado_en_mes": "Cobrado en el mes",
        "cuotas_adeudadas": "Cuotas adeudadas", "saldo_pendiente": "Saldo pendiente", "condicion": "Condición"})
    visible = df.copy()
    for c in ("Importe de la cuota", "Cobrado en el mes", "Saldo pendiente"):
        visible[c] = visible[c].map(_plata)
    st.dataframe(visible, hide_index=True)
    st.caption("El saldo pendiente es el que había al cierre del mes elegido (no incluye lo pagado después). "
               "\"Cobrado en el mes\" incluye cuotas de meses anteriores que se pagaron durante este mes.")
    _csv(df, f"estado_de_cuenta_socios_{periodo}.csv", "inf_csv_socios")


# ------------------------------------------------------------------ INFORME 1: ventas por período
def _informe_ventas():
    st.caption("Ventas de entradas de un período (diario, semanal o mensual): fecha, función, cantidad de entradas, canal, "
               "descuentos e importes, comparando boletería y web. Solo cuentan las ventas pagadas.")
    f = _filtros()
    t_resumen, t_detalle, t_funcion, t_pend = st.tabs(
        ["📈 Resumen", "🧾 Detalle de ventas", "🎭 Por función", "⚠️ Pendientes y devoluciones"])
    with t_resumen:
        _tab_resumen(f)
    with t_detalle:
        _tab_detalle(f)
    with t_funcion:
        _tab_por_funcion(f)
    with t_pend:
        _tab_pendientes(f)


def mostrar(sesion: dict):
    st.title("📊 Informes")
    st.caption("Los tres informes salen de la misma base de datos, que reúne boletería, web y socios.")
    t1, t2, t3 = st.tabs(["1️⃣ Ventas por período", "2️⃣ Ocupación por función", "3️⃣ Cuotas y estado de cuenta de socios"])
    with t1:
        _informe_ventas()
    with t2:
        _informe_ocupacion()
    with t3:
        _informe_socios()
