"""P14 – Venta en boletería.

Circuito (BPMN de la 2da entrega): elegir función y cantidad -> identificar al cliente y consultar si es
socio -> el sistema calcula descuento e importe -> cobrar -> registrar la venta -> emitir entradas.
Toda la lógica (descuento, asientos, registro) está en core/reglas.py y core/ventas.py.
"""
import re

import pandas as pd
import streamlit as st

from core import reglas, ventas
from vistas import componentes as ui

FLASH = "boleteria_flash"
MAX_UI = reglas.MAX_ENTRADAS_POR_COMPRA


def _plata(x) -> str:
    return f"${x:,.0f}".replace(",", ".")


def _limpiar_formulario(fid: int, disponibilidad: list):
    for k in ["bol_doc", "bol_socio", "bol_tipo_doc"] + [f"bol_cant_{fid}_{d['tipo_ubicacion_id']}" for d in disponibilidad]:
        st.session_state.pop(k, None)


def _nueva_venta(sesion: dict):
    cartelera = reglas.cartelera_vendible()
    if not cartelera:
        st.info("No hay funciones a la venta en este momento.")
        return

    # ---- 1. Función
    st.markdown("#### 1. Función")
    por_id = {f["id"]: f for f in cartelera}
    fid = st.selectbox("Función", list(por_id), key="bol_funcion", format_func=lambda i: (
        f"{por_id[i]['fecha']} {por_id[i]['hora']} – {por_id[i]['obra']} (sala {por_id[i]['sala']}) · {por_id[i]['libres']} libres"))
    f = por_id[fid]
    promos = reglas.promociones_vigentes(fid)
    st.caption(f"Platea {_plata(f['precio_platea'])} · Palco {_plata(f['precio_palco'])}"
               + (" · Promociones vigentes: " + ", ".join(f"{p['descripcion']} ({p['porcentaje']:g}%)" for p in promos) if promos else ""))

    # ---- 2. Entradas
    st.markdown("#### 2. Entradas")
    disp = reglas.disponibilidad_funcion(fid)
    cols = st.columns(len(disp))
    cant = {}
    for col, d in zip(cols, disp):
        precio = f["precio_palco"] if d["planta"].lower().startswith("palco") else f["precio_platea"]
        tope = min(MAX_UI, d["libres"])
        cant[d["tipo_ubicacion_id"]] = col.number_input(
            f"{d['planta']} · {_plata(precio)} · {d['libres']} libres", min_value=0, max_value=tope,
            value=min(1 if d is disp[0] else 0, tope), step=1, key=f"bol_cant_{fid}_{d['tipo_ubicacion_id']}")
    total_entradas = sum(cant.values())
    if total_entradas == 0:
        st.info("Elegí al menos 1 entrada.")
        return
    errores_cant = reglas.validar_cantidad_entradas(total_entradas)
    if errores_cant:
        ui.mostrar_errores(errores_cant)
        return

    # ---- 3. Cliente y socio
    st.markdown("#### 3. Cliente")
    c1, c2 = st.columns([2, 1])
    doc = c1.text_input("Número de documento del cliente *", key="bol_doc", placeholder="Sin puntos")
    es_socio = c2.radio("¿Es socio?", ["No", "Sí"], key="bol_socio", horizontal=True) == "Sí"
    socio_id = None
    if es_socio:
        tipo = st.selectbox("Tipo de documento", ["DNI", "LE", "LC", "Pasaporte"], key="bol_tipo_doc")
        doc_limpio = re.sub(r"[.\s]", "", doc)
        if doc_limpio:
            est = reglas.estado_socio_por_documento(doc_limpio.upper() if tipo == "Pasaporte" else doc_limpio, tipo)
            if not est["existe"]:
                st.warning("No figura como socio con ese documento: se vende sin beneficio de socio.")
            else:
                s = est["socio"]
                socio_id = s["id"]
                (st.success if est["al_dia"] else st.warning)(f"{s['apellido']}, {s['nombre']} — {est['mensaje']}")
                if est["cuotas_adeudadas"] and est["activo"]:
                    st.caption("La deuda se puede cobrar en Socios → Cobro de cuotas; el descuento se habilita al instante.")

    # ---- Resumen (calculado por el sistema en este momento)
    imp = reglas.calcular_importe(fid, cant, socio_id)
    st.markdown("#### Resumen")
    st.dataframe(pd.DataFrame(imp["items"]).drop(columns=["tipo_ubicacion_id"]).assign(
        precio_unitario=lambda d: d["precio_unitario"].map(_plata), subtotal=lambda d: d["subtotal"].map(_plata)
    ).rename(columns={"planta": "Ubicación", "cantidad": "Cantidad", "precio_unitario": "Precio unitario",
                      "subtotal": "Subtotal"}), hide_index=True)
    m1, m2, m3 = st.columns(3)
    m1.metric("Subtotal", _plata(imp["subtotal"]))
    m2.metric("Descuento", f"-{_plata(imp['descuento_monto'])}", f"{imp['descuento_pct']:g}%" if imp["descuento_pct"] else None,
              delta_color="off")
    m3.metric("TOTAL A COBRAR", _plata(imp["total"]))
    st.caption(f"Descuento aplicado: {imp['motivo_descuento']}" if imp["motivo_descuento"] else "Sin descuento.")

    # ---- 4. Cobro
    st.markdown("#### 4. Cobro")
    forma = st.selectbox("Forma de pago", ventas.FORMAS_PAGO, key="bol_forma")
    if st.button("Cobrar y emitir entradas", type="primary", key="bol_cobrar"):
        res, errores = ventas.registrar_venta_boleteria(fid, cant, forma, sesion["id"], doc, socio_id)
        if errores:
            ui.mostrar_errores(errores)
        else:
            _limpiar_formulario(fid, disp)
            ui.avisar("success", f"Venta registrada (N° {res['venta_id']:06d}): {len(res['entradas'])} entrada(s), "
                                 f"total {_plata(res['total'])}.", FLASH)
            ui.avisar("codigo", ventas.texto_tickets(res["venta_id"]), FLASH)
            st.rerun()


def _recientes():
    filas = ventas.ventas_recientes(20)
    if not filas:
        st.info("Todavía no hay ventas.")
        return
    df = pd.DataFrame(filas)
    df["canal"] = df["canal"].map({"boleteria": "Boletería", "web": "Web"})
    df["total"] = df["total"].map(_plata)
    df["funcion"] = df["obra"] + " · " + df["fecha"] + " " + df["hora"]
    st.dataframe(df[["id", "fecha_hora", "canal", "funcion", "entradas", "descuento_pct", "total", "forma_pago", "estado"]]
                 .rename(columns={"id": "N° venta", "fecha_hora": "Fecha y hora", "canal": "Canal", "funcion": "Función",
                                  "entradas": "Entradas", "descuento_pct": "Desc. %", "total": "Total",
                                  "forma_pago": "Forma de pago", "estado": "Estado"}), hide_index=True)
    sel = st.selectbox("Ver / reimprimir entradas de la venta", [f["id"] for f in filas],
                       format_func=lambda i: f"N° {i:06d}", key="bol_reimprimir")
    st.code(ventas.texto_tickets(sel), language=None)


def mostrar(sesion: dict):
    st.title("🎟️ Venta en boletería")
    ui.mostrar_mensajes(FLASH)
    t_venta, t_recientes = st.tabs(["🛒 Nueva venta", "🧾 Ventas recientes"])
    with t_venta:
        _nueva_venta(sesion)
    with t_recientes:
        _recientes()
