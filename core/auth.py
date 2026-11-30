"""Autenticación (prototipo).

IMPORTANTE: las contraseñas se guardan y comparan en texto plano. Es una simplificación
aceptada para la maqueta (decisión S12); un sistema real usaría hash (bcrypt/argon2).

Una "sesión" es un dict: {tipo, id, nombre, rol, identificador}
  - personal:  tipo='sistema', rol in (boletero, administrativo, gerencia)
  - cliente:   tipo='web',     rol='cliente'
"""
import re
from datetime import date

from core import reglas
from core.db import conexion, consultar_uno

TIPOS_DOC = ["DNI", "LE", "LC", "Pasaporte"]
PASSWORD_MIN = 6


def autenticar_sistema(usuario: str, password: str, db_path=None):
    """Login del personal. Devuelve la sesión o None si los datos no coinciden."""
    usuario, password = (usuario or "").strip(), password or ""
    if not usuario or not password:
        return None
    u = consultar_uno("SELECT * FROM usuario_sistema WHERE usuario = ? AND password = ?",
                      (usuario, password), db_path)
    if not u:
        return None
    return {"tipo": "sistema", "id": u["id"], "nombre": u["nombre"], "rol": u["rol"],
            "identificador": u["usuario"]}


def autenticar_web(correo: str, password: str, db_path=None):
    """Login del cliente web (correo + contraseña). Devuelve la sesión o None."""
    correo, password = (correo or "").strip().lower(), password or ""
    if not correo or not password:
        return None
    u = consultar_uno("SELECT * FROM usuario_web WHERE lower(correo) = ? AND password = ?",
                      (correo, password), db_path)
    if not u:
        return None
    return {"tipo": "web", "id": u["id"], "nombre": f"{u['nombre']} {u['apellido']}", "rol": "cliente",
            "identificador": u["correo"], "fecha_nacimiento": u["fecha_nacimiento"]}


def registrar_usuario_web(datos: dict, hoy=None, db_path=None):
    """Registro de un cliente web (P15). Devuelve (usuario_id | None, errores).

    Valida datos personales, MAYORÍA DE EDAD, correo único y documento único. La contraseña se guarda en
    texto plano (simplificación de prototipo, S12). Se llama desde la pestaña "Registrarme" del login.
    """
    hoy = reglas._a_fecha(hoy) if hoy else date.today()
    err = []
    tipo = (datos.get("tipo_documento") or "").strip()
    if tipo not in TIPOS_DOC:
        err.append("Tipo de documento inválido.")
    nro = re.sub(r"[.\s]", "", str(datos.get("nro_documento") or ""))
    patron, ayuda = (r"[A-Za-z0-9]{6,12}", "alfanumérico de 6 a 12 caracteres") if tipo == "Pasaporte" \
        else (r"\d{6,9}", "entre 6 y 9 dígitos, sin puntos")
    if not re.fullmatch(patron, nro):
        err.append(f"Nº de documento inválido: debe ser {ayuda}.")
    if tipo == "Pasaporte":
        nro = nro.upper()
    nombre, apellido = (datos.get("nombre") or "").strip(), (datos.get("apellido") or "").strip()
    for valor, etq in ((nombre, "Nombre"), (apellido, "Apellido")):
        if not valor or len(valor) > 60 or not re.search(r"[A-Za-zÁ-ÿ]", valor):
            err.append(f"{etq}: obligatorio (hasta 60 caracteres, con letras).")
    correo = (datos.get("correo") or "").strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", correo):
        err.append("Correo electrónico inválido.")
    password = datos.get("password") or ""
    if len(password) < PASSWORD_MIN:
        err.append(f"La contraseña debe tener al menos {PASSWORD_MIN} caracteres.")
    if datos.get("password2") is not None and datos["password2"] != password:
        err.append("Las contraseñas no coinciden.")
    nac = None
    try:
        nac = reglas._a_fecha(datos.get("fecha_nacimiento"))
        if nac >= hoy:
            err.append("La fecha de nacimiento debe ser anterior a hoy.")
        elif not reglas.es_mayor_de_edad(nac, hoy, db_path):
            err.append(f"Solo pueden registrarse personas mayores de {reglas.mayoria_edad(db_path)} años.")
    except (ValueError, TypeError):
        err.append("Fecha de nacimiento inválida.")
    if err:
        return None, err
    if consultar_uno("SELECT 1 x FROM usuario_web WHERE lower(correo) = ?", (correo,), db_path):
        err.append("Ya existe una cuenta con ese correo electrónico.")
    if consultar_uno("SELECT 1 x FROM usuario_web WHERE nro_documento = ?", (nro,), db_path):
        err.append("Ya existe una cuenta con ese número de documento.")
    if err:
        return None, err
    with conexion(db_path) as conn:
        uid = conn.execute("""INSERT INTO usuario_web (tipo_documento, nro_documento, nombre, apellido, correo,
                                                       password, fecha_nacimiento)
                              VALUES (?, ?, ?, ?, ?, ?, ?)""",
                           (tipo, nro, nombre, apellido, correo, password, nac.isoformat())).lastrowid
    return uid, []
