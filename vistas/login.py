"""P01 – Login. Dos accesos: personal del teatro (usuario) y cliente web (correo)."""
from datetime import date

import streamlit as st

from core.auth import TIPOS_DOC, autenticar_sistema, autenticar_web, registrar_usuario_web


def _ingresar(sesion: dict):
    st.session_state["sesion"] = sesion
    st.session_state["menu"] = "inicio"
    st.rerun()


def mostrar():
    _, centro, _ = st.columns([1, 2, 1])
    with centro:
        st.title("🎭 CaPaz S.A.")
        st.caption("Sistema de información – Ingresá para continuar")
        tab_personal, tab_web = st.tabs(["Personal del teatro", "Cliente web"])

        with tab_personal:
            with st.form("login_personal"):
                usuario = st.text_input("Usuario")
                password = st.text_input("Contraseña", type="password")
                enviar = st.form_submit_button("Ingresar", type="primary")
            if enviar:
                sesion = autenticar_sistema(usuario, password)
                if sesion:
                    _ingresar(sesion)
                else:
                    st.error("Usuario o contraseña incorrectos.")

        with tab_web:
            t_ingresar, t_registro = st.tabs(["Ingresar", "Registrarme"])
            with t_ingresar:
                with st.form("login_web"):
                    correo = st.text_input("Correo electrónico")
                    password = st.text_input("Contraseña", type="password", key="pw_web")
                    enviar = st.form_submit_button("Ingresar", type="primary")
                if enviar:
                    sesion = autenticar_web(correo, password)
                    if sesion:
                        _ingresar(sesion)
                    else:
                        st.error("Correo o contraseña incorrectos.")
            with t_registro:   # P15 – Registro de usuario web
                st.caption("Para comprar por la web tenés que registrarte. Solo pueden registrarse mayores de 18 años.")
                with st.form("registro_web"):
                    c1, c2 = st.columns([1, 2])
                    tipo = c1.selectbox("Tipo de documento *", TIPOS_DOC, key="reg_tipo")
                    nro = c2.text_input("Número de documento *", key="reg_nro")
                    c3, c4 = st.columns(2)
                    nombre = c3.text_input("Nombre *", key="reg_nombre")
                    apellido = c4.text_input("Apellido *", key="reg_apellido")
                    nac = st.date_input("Fecha de nacimiento *", value=date(2000, 1, 1), min_value=date(1900, 1, 1),
                                        max_value=date.today(), key="reg_nac")
                    mail = st.text_input("Correo electrónico *", key="reg_mail")
                    c5, c6 = st.columns(2)
                    pw1 = c5.text_input("Contraseña * (mínimo 6 caracteres)", type="password", key="reg_pw1")
                    pw2 = c6.text_input("Repetir contraseña *", type="password", key="reg_pw2")
                    registrar = st.form_submit_button("Crear mi cuenta", type="primary")
                if registrar:
                    uid, errores = registrar_usuario_web({
                        "tipo_documento": tipo, "nro_documento": nro, "nombre": nombre, "apellido": apellido,
                        "fecha_nacimiento": nac, "correo": mail, "password": pw1, "password2": pw2})
                    if errores:
                        for e in errores:
                            st.error(e)
                    else:
                        _ingresar(autenticar_web(mail, pw1))

        with st.expander("Usuarios de demostración"):
            st.markdown(
                "**Personal:** `boletero` / `boletero123` · `admin` / `admin123` · `gerencia` / `gerencia123`  \n"
                "**Cliente web:** `juan@demo.com` / `demo123`")
