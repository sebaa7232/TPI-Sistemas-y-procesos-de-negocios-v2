"""P02 – Inicio: resumen según el rol y funciones a la venta."""
import pandas as pd
import streamlit as st

from core import reglas
from core.db import consultar_uno
from core.navegacion import ROL_LABEL, menu_para


def mostrar(sesion: dict):
    st.title(f"Bienvenido/a, {sesion['nombre']}")
    st.caption(ROL_LABEL[sesion["rol"]])

    if sesion["rol"] != "cliente":
        socios = consultar_uno("SELECT COUNT(*) n FROM socio WHERE estado = 'activo'")["n"]
        ventas = consultar_uno("""SELECT COUNT(*) n, COALESCE(SUM(total), 0) t FROM venta
                                  WHERE estado = 'pagada'
                                    AND date(fecha_hora) >= date('now', 'localtime', '-7 day')""")
        cartelera = reglas.cartelera_vendible()
        c1, c2, c3 = st.columns(3)
        c1.metric("Funciones a la venta", len(cartelera))
        c2.metric("Socios activos", socios)
        c3.metric("Ventas (últimos 7 días)", f"${ventas['t']:,.0f}", f"{ventas['n']} ventas")

        st.subheader("Tus secciones")
        for i in menu_para(sesion["rol"]):
            if i["id"] != "inicio":
                st.markdown(f"- {i['icono']} **{i['titulo']}** — {i['objetivo']}")
    else:
        cartelera = reglas.cartelera_vendible()

    st.subheader("Funciones a la venta")
    if not cartelera:
        st.info("No hay funciones a la venta en este momento. Si los datos demo quedaron viejos, "
                "el personal administrativo puede reiniciarlos desde el menú lateral (\"Datos de demostración\").")
        return
    df = pd.DataFrame(cartelera).drop(columns=["id"]).rename(columns={
        "fecha": "Fecha", "hora": "Hora", "obra": "Obra", "genero": "Género", "sala": "Sala",
        "precio_platea": "Precio platea", "precio_palco": "Precio palco", "libres": "Lugares libres"})
    st.dataframe(df, hide_index=True)
