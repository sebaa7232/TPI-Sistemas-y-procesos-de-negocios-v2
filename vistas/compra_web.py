"""P16, P17 y P18 – Compra web: elegir función y asientos, pago externo (simulado) y ticket electrónico.

Flujo (BPMN web): elegir función -> elegir ubicaciones -> ver importe -> redirigir a la plataforma de pagos
-> si se aprueba: tickets electrónicos por correo; si se rechaza: se liberan los asientos.
Los asientos elegidos quedan RESERVADOS (venta 'pendiente_pago') durante `RESERVA_MINUTOS`.
Lógica en core/ventas.py (iniciar_compra_web, confirmar_pago, rechazar_pago).
"""
import pandas as pd
import streamlit as st

from core import reglas, ventas
from vistas import componentes as ui

FLASH = "web_flash"
MAX_UI = reglas.MAX_ENTRADAS_POR_COMPRA


def _plata(x) -> str:
    return f"${x:,.0f}".replace(",", ".")


def _mapa(capacidad: int, ocupados: set, elegidos: set, por_fila: int = 25) -> str:
    """Mapa de asientos en HTML: verde libre, gris ocupado, azul elegido."""
    celdas = []
    for n in range(1, capacidad + 1):
        fondo = "#9aa0a6" if n in ocupados else ("#1F4E8C" if n in elegidos else "#2e9e5b")
        celdas.append(f'<div title="Asiento {n}" style="background:{fondo};color:#fff;border-radius:2px">{n}</div>')
    return (f'<div style="display:grid;grid-template-columns:repeat({por_fila},minmax(0,1fr));gap:2px;'
            f'font-size:9px;text-align:center;line-height:17px">{"".join(celdas)}</div>')


# ------------------------------------------------------------------ P16: elegir
def _elegir(sesion: dict):
    cartelera = reglas.cartelera_vendible()
    if not cartelera:
        st.info("No hay funciones a la venta en este momento.")
        return
    por_id = {f["id"]: f for f in cartelera}
    fid = st.selectbox("1. Elegí la función", list(por_id), key="web_funcion", format_func=lambda i: (
        f"{por_id[i]['fecha']} {por_id[i]['hora']} – {por_id[i]['obra']} ({por_id[i]['genero']}) · {por_id[i]['libres']} lugares libres"))
    f = por_id[fid]
    promos = reglas.promociones_vigentes(fid)
    st.caption(f"Platea {_plata(f['precio_platea'])} · Palco {_plata(f['precio_palco'])}"
               + (" · Promoción vigente: " + ", ".join(f"{p['descripcion']} ({p['porcentaje']:g}%)" for p in promos) if promos else ""))

    st.markdown("**2. Elegí tus asientos** (máximo 10 por compra)")
    disp = reglas.disponibilidad_funcion(fid)
    tabs = st.tabs([f"{d['planta']} ({d['libres']} libres)" for d in disp])
    elegidos = []
    for tab, d in zip(tabs, disp):
        with tab:
            tipo = d["tipo_ubicacion_id"]
            libres = reglas.asientos_libres(fid, tipo)
            clave = f"web_{fid}_{tipo}"
            sel = st.multiselect(f"Asientos de {d['planta'].lower()}", libres, key=clave,
                                 placeholder="Buscá o elegí los números de asiento")
            st.markdown(_mapa(d["capacidad"], reglas.asientos_ocupados(fid, tipo), set(sel)), unsafe_allow_html=True)
            st.caption("🟩 libre · 🟦 elegido · ⬜ ocupado")
            elegidos += [(tipo, n) for n in sel]
    if not elegidos:
        st.info("Elegí al menos un asiento para continuar.")
        return
    errores = reglas.validar_cantidad_entradas(len(elegidos))
    if errores:
        ui.mostrar_errores(errores)
        return

    imp = reglas.calcular_importe(fid, reglas.contar_por_tipo(elegidos), None)
    st.markdown("**3. Importe**")
    m1, m2, m3 = st.columns(3)
    m1.metric("Entradas", imp["cantidad_entradas"])
    m2.metric("Descuento", f"-{_plata(imp['descuento_monto'])}", f"{imp['descuento_pct']:g}%" if imp["descuento_pct"] else None,
              delta_color="off")
    m3.metric("TOTAL", _plata(imp["total"]))
    st.caption(f"Descuento: {imp['motivo_descuento']}" if imp["motivo_descuento"] else "Sin descuento.")

    if st.button("Continuar al pago", type="primary", key="web_continuar"):
        res, errores = ventas.iniciar_compra_web(sesion["id"], fid, elegidos)
        if errores:
            ui.mostrar_errores(errores)
        else:
            for d in disp:
                st.session_state.pop(f"web_{fid}_{d['tipo_ubicacion_id']}", None)
            st.rerun()


# ------------------------------------------------------------------ P17: pago externo simulado
def _pago(sesion: dict, venta: dict):
    st.subheader("💳 Plataforma de pagos (simulada)")
    st.warning(f"Tus asientos están reservados hasta las {venta['vence']:%H:%M} hs. Pasado ese horario se liberan.")
    st.markdown(f"**{venta['obra']}** · {venta['fecha']} {venta['hora']} hs · Sala {venta['sala']}")
    st.dataframe(pd.DataFrame([{"Ubicación": e["planta"], "Asiento": e["numero_asiento"], "Precio": _plata(e["precio"])}
                               for e in venta["entradas"]]), hide_index=True)
    if venta["descuento_monto"]:
        st.caption(f"Subtotal {_plata(venta['subtotal'])} · {venta['motivo_descuento']}: -{_plata(venta['descuento_monto'])}")
    st.metric("Total a pagar", _plata(venta["total"]))
    st.caption("Simulación: en un sistema real, acá el cliente ingresaría los datos de su tarjeta en la plataforma externa.")

    c1, c2, c3 = st.columns(3)
    if c1.button("✅ Aprobar pago", type="primary", key="web_aprobar"):
        res, errores = ventas.confirmar_pago(venta["id"])
        if errores:
            ui.mostrar_errores(errores)
            if "venció" in errores[0]:
                st.rerun()
        else:
            ui.avisar("success", f"¡Pago aprobado! Se enviaron tus entradas a {res['destinatario']} (simulado).", FLASH)
            ui.avisar("codigo", ventas.texto_tickets(venta["id"]), FLASH)
            st.rerun()
    if c2.button("❌ Rechazar pago", key="web_rechazar"):
        ventas.rechazar_pago(venta["id"])
        ui.avisar("error", "El pago fue rechazado. No se realizó ningún cargo y los asientos fueron liberados.", FLASH)
        st.rerun()
    if c3.button("↩️ Cancelar compra", key="web_cancelar"):
        ventas.rechazar_pago(venta["id"])
        ui.avisar("info", "Cancelaste la compra. Los asientos fueron liberados.", FLASH)
        st.rerun()


# ------------------------------------------------------------------ P18: mis compras / ticket electrónico
def _mis_compras(sesion: dict):
    compras = ventas.ventas_web_usuario(sesion["id"])
    if not compras:
        st.info("Todavía no realizaste compras.")
        return
    nombres = {"pagada": "Pagada", "pendiente_pago": "Pendiente de pago", "rechazada": "Rechazada / vencida", "anulada": "Anulada"}
    df = pd.DataFrame(compras)
    df["estado"] = df["estado"].map(nombres)
    df["total"] = df["total"].map(_plata)
    df["funcion"] = df["obra"] + " · " + df["fecha"] + " " + df["hora"]
    st.dataframe(df[["id", "fecha_hora", "funcion", "entradas", "total", "estado"]].rename(columns={
        "id": "N° compra", "fecha_hora": "Fecha", "funcion": "Función", "entradas": "Entradas", "total": "Total",
        "estado": "Estado"}), hide_index=True)
    pagadas = [c["id"] for c in compras if c["estado"] == "pagada"]
    if pagadas:
        sel = st.selectbox("Ver ticket electrónico", pagadas, format_func=lambda i: f"Compra N° {i:06d}", key="web_ticket")
        for c in ventas.correos_de_venta(sel):
            st.caption(f"📧 Enviado a {c['destinatario']} el {c['fecha_hora']} — «{c['asunto']}»")
        st.code(ventas.texto_tickets(sel), language=None)


def mostrar(sesion: dict):
    st.title("🛒 Comprar entradas")
    ui.mostrar_mensajes(FLASH)
    ventas.expirar_ventas_pendientes()
    t_comprar, t_compras = st.tabs(["🛒 Comprar", "🎫 Mis compras"])
    with t_comprar:
        pendiente = ventas.venta_pendiente_web(sesion["id"])
        if pendiente:
            _pago(sesion, pendiente)
        else:
            _elegir(sesion)
    with t_compras:
        _mis_compras(sesion)
