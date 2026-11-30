"""P11, P12 y P13 – Gestión de socios: listado, alta, consulta/estado y cobro de cuotas.

La lógica vive en core/socios.py (escrituras) y core/reglas.py (estado y deuda calculados en el momento).
"""
import re
from datetime import date

import pandas as pd
import streamlit as st

from core import reglas, socios as S
from vistas import componentes as ui

FLASH = "socios_flash"
ICONO = {"Al día": "🟢", "Con deuda": "🔴", "Baja": "⚪"}


def _plata(x) -> str:
    return f"${x:,.0f}".replace(",", ".")


def _buscar(prefijo: str):
    """Pide tipo y número de documento; devuelve el estado del socio (dict) o None."""
    c1, c2 = st.columns([1, 3])
    tipo = c1.selectbox("Tipo", S.TIPOS_DOC, key=f"{prefijo}_tipo")
    nro = c2.text_input("Número de documento", key=f"{prefijo}_nro", placeholder="Ingresá el número y presioná Enter")
    nro = re.sub(r"[.\s]", "", nro)
    if not nro:
        return None
    est = reglas.estado_socio_por_documento(nro.upper() if tipo == "Pasaporte" else nro, tipo)
    if not est["existe"]:
        st.warning("No existe un socio con ese documento. Podés darlo de alta en la pestaña «Alta de socio».")
        return None
    return est


def _tarjeta(est: dict):
    s, cond = est["socio"], S.condicion(est)
    st.markdown(f"### {ICONO[cond]} {s['apellido']}, {s['nombre']}  ·  {s['tipo_documento']} {s['nro_documento']}")
    c1, c2, c3 = st.columns(3)
    c1.metric("Condición", cond)
    c2.metric("Cuotas adeudadas", est["cuotas_adeudadas"])
    c3.metric("Deuda total", _plata(est["deuda_total"]))
    st.caption(est["mensaje"])


# ------------------------------------------------------------------ listado
def _tab_listado():
    filtro = st.text_input("Buscar por documento, apellido o nombre", key="soc_filtro")
    filas = S.listar_socios(filtro)
    todos = S.listar_socios()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Socios", len(todos))
    c2.metric("Al día", sum(s["condicion"] == "Al día" for s in todos))
    c3.metric("Con deuda", sum(s["condicion"] == "Con deuda" for s in todos))
    c4.metric("De baja", sum(s["condicion"] == "Baja" for s in todos))
    if not filas:
        st.info("No hay socios para mostrar.")
        return
    df = pd.DataFrame(filas)
    df["deuda_total"] = df["deuda_total"].map(_plata)
    df["documento"] = df["tipo_documento"] + " " + df["nro_documento"]
    st.dataframe(df[["id", "documento", "apellido", "nombre", "condicion", "cuotas_adeudadas", "deuda_total",
                     "fecha_alta", "telefono", "correo"]].rename(columns={
        "id": "ID", "documento": "Documento", "apellido": "Apellido", "nombre": "Nombre", "condicion": "Condición",
        "cuotas_adeudadas": "Cuotas adeudadas", "deuda_total": "Deuda", "fecha_alta": "Alta", "telefono": "Teléfono",
        "correo": "Correo"}), hide_index=True)


# ------------------------------------------------------------------ alta (P11)
def _tab_alta():
    st.caption(f"Se registra el socio, se cobra la primera cuota ({_plata(reglas.monto_cuota())}) y se emite el recibo.")
    claves = ["alta_tipo", "alta_nro", "alta_nombre", "alta_apellido", "alta_tel", "alta_mail", "alta_nac", "alta_pago"]
    with st.form("form_alta_socio"):
        c1, c2 = st.columns([1, 2])
        tipo = c1.selectbox("Tipo de documento *", S.TIPOS_DOC, key="alta_tipo")
        nro = c2.text_input("Número de documento *", key="alta_nro")
        c3, c4 = st.columns(2)
        nombre = c3.text_input("Nombre *", key="alta_nombre")
        apellido = c4.text_input("Apellido *", key="alta_apellido")
        c5, c6 = st.columns(2)
        tel = c5.text_input("Teléfono *", key="alta_tel")
        mail = c6.text_input("Correo electrónico *", key="alta_mail")
        c7, c8 = st.columns(2)
        nac = c7.date_input("Fecha de nacimiento *", value=date(1990, 1, 1), min_value=date(1900, 1, 1),
                            max_value=date.today(), key="alta_nac")
        pago = c8.selectbox("Forma de pago de la primera cuota *", S.FORMAS_PAGO, key="alta_pago")
        enviar = st.form_submit_button("Registrar socio y cobrar primera cuota", type="primary")
    if enviar:
        res, errores = S.alta_socio({"tipo_documento": tipo, "nro_documento": nro, "nombre": nombre,
                                     "apellido": apellido, "telefono": tel, "correo": mail,
                                     "fecha_nacimiento": nac}, pago)
        if errores:
            ui.mostrar_errores(errores)
        else:
            for k in claves:
                st.session_state.pop(k, None)
            ui.avisar("success", f"Socio registrado (ID {res['socio_id']}). Primera cuota cobrada: {_plata(res['monto'])}.", FLASH)
            ui.avisar("codigo", S.texto_recibo(res["recibo_id"]), FLASH)
            st.rerun()


# ------------------------------------------------------------------ consulta y estado (P12)
def _tab_consulta():
    est = _buscar("con")
    if not est:
        return
    s = est["socio"]
    _tarjeta(est)

    st.markdown("**Datos personales**")
    st.markdown(f"- Teléfono: {s['telefono']}  \n- Correo: {s['correo']}  \n- Fecha de nacimiento: {s['fecha_nacimiento']}"
                f"  \n- Socio desde: {s['fecha_alta']}")

    st.markdown("**Historial de cuotas**")
    hist = S.cuotas_socio(s["id"])
    st.dataframe(pd.DataFrame(hist).assign(monto=lambda d: d["monto"].map(_plata)).rename(columns={
        "periodo": "Período", "monto": "Monto", "estado": "Estado", "fecha_pago": "Fecha de pago",
        "recibo_id": "Recibo N°"}), hide_index=True)

    recibos = S.recibos_socio(s["id"])
    if recibos:
        with st.expander(f"Recibos emitidos ({len(recibos)})"):
            ids = [r["id"] for r in recibos]
            sel = st.selectbox("Recibo", ids, format_func=lambda i: f"N° {i:06d}", key=f"con_recibo_{s['id']}")
            st.code(S.texto_recibo(sel), language=None)

    with st.expander("Modificar datos / cambiar estado"):
        with st.form(f"form_datos_{s['id']}"):
            c1, c2 = st.columns(2)
            nombre = c1.text_input("Nombre *", value=s["nombre"], key=f"ed_nombre_{s['id']}")
            apellido = c2.text_input("Apellido *", value=s["apellido"], key=f"ed_apellido_{s['id']}")
            c3, c4 = st.columns(2)
            tel = c3.text_input("Teléfono *", value=s["telefono"] or "", key=f"ed_tel_{s['id']}")
            mail = c4.text_input("Correo *", value=s["correo"] or "", key=f"ed_mail_{s['id']}")
            nac = st.date_input("Fecha de nacimiento *", value=date.fromisoformat(s["fecha_nacimiento"]),
                                min_value=date(1900, 1, 1), max_value=date.today(), key=f"ed_nac_{s['id']}")
            st.caption("El tipo y número de documento no se pueden modificar.")
            guardar = st.form_submit_button("Guardar datos", type="primary")
        if guardar:
            ok, errores = S.actualizar_datos(s["id"], {"nombre": nombre, "apellido": apellido, "telefono": tel,
                                                        "correo": mail, "fecha_nacimiento": nac})
            if ok:
                ui.avisar("success", "Datos del socio actualizados.", FLASH)
                st.rerun()
            ui.mostrar_errores(errores)

        st.divider()
        if est["activo"]:
            if st.button("Dar de baja al socio", key=f"baja_{s['id']}"):
                ok, errores = S.dar_de_baja(s["id"])
                if ok:
                    ui.avisar("success", "El socio fue dado de baja.", FLASH)
                    st.rerun()
                ui.mostrar_errores(errores)
        else:
            pago = st.selectbox("Forma de pago de la cuota del mes", S.FORMAS_PAGO, key=f"react_pago_{s['id']}")
            st.caption("Al reactivarlo, el socio vuelve a empezar desde hoy (no arrastra deuda por los meses de baja).")
            if st.button("Reactivar socio", type="primary", key=f"react_{s['id']}"):
                res, errores = S.reactivar_socio(s["id"], pago)
                if errores:
                    ui.mostrar_errores(errores)
                else:
                    ui.avisar("success", "Socio reactivado.", FLASH)
                    if res["recibo_id"]:
                        ui.avisar("codigo", S.texto_recibo(res["recibo_id"]), FLASH)
                    st.rerun()


# ------------------------------------------------------------------ cobro de cuotas (P13)
def _tab_cobro():
    est = _buscar("cob")
    if not est:
        return
    s = est["socio"]
    _tarjeta(est)
    if not est["activo"]:
        st.info("El socio está de baja. Reactivalo desde la pestaña «Consulta y estado» para cobrarle.")
        return
    if est["al_dia"]:
        st.success("El socio no tiene cuotas pendientes.")
        return

    pago = st.selectbox("Forma de pago", S.FORMAS_PAGO, key=f"cob_pago_{s['id']}")
    if not reglas.debe_ofrecerse_pago_total(s["id"]):
        st.write(f"Cuota adeudada: **{est['periodos_adeudados'][0]}** · {_plata(est['deuda_total'])}")
        if st.button("Cobrar cuota y emitir recibo", type="primary", key=f"cob_uno_{s['id']}"):
            res, errores = S.cobrar_cuotas(s["id"], est["periodos_adeudados"], pago)
            _resultado_cobro(res, errores)
        return

    st.warning(f"El socio debe {est['cuotas_adeudadas']} cuotas ({', '.join(est['periodos_adeudados'])}). "
               f"Total adeudado: {_plata(est['deuda_total'])}.")
    opcion = st.radio("¿Desea abonar el total adeudado?", ["Sí, abona el total", "No abona ahora"],
                      key=f"cob_op_{s['id']}", horizontal=True)
    if opcion.startswith("Sí"):
        if st.button(f"Cobrar {_plata(est['deuda_total'])} y emitir recibo", type="primary", key=f"cob_total_{s['id']}"):
            res, errores = S.cobrar_deuda_total(s["id"], pago)
            _resultado_cobro(res, errores)
    elif st.button("Emitir comprobante de deuda", key=f"cob_comp_{s['id']}"):
        texto, errores = S.comprobante_deuda(s["id"])
        ui.mostrar_errores(errores)
        if texto:
            st.code(texto, language=None)


def _resultado_cobro(res, errores):
    if errores:
        ui.mostrar_errores(errores)
        return
    ui.avisar("success", f"Cobro registrado: {_plata(res['monto'])}. El estado del socio ya está actualizado.", FLASH)
    ui.avisar("codigo", S.texto_recibo(res["recibo_id"]), FLASH)
    st.rerun()


def mostrar(sesion: dict):
    st.title("👥 Socios")
    ui.mostrar_mensajes(FLASH)
    t_lista, t_alta, t_consulta, t_cobro = st.tabs(
        ["📋 Listado", "➕ Alta de socio", "🔎 Consulta y estado", "💳 Cobro de cuotas"])
    with t_lista:
        _tab_listado()
    with t_alta:
        _tab_alta()
    with t_consulta:
        _tab_consulta()
    with t_cobro:
        _tab_cobro()
