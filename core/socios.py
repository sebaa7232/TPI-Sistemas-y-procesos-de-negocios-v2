"""Gestión de socios (Parte 6): alta, actualización, baja/reingreso, cobro de cuotas y recibos.

Las REGLAS de estado y deuda están en core/reglas.py (`estado_socio`, `periodos_adeudados`, ...).
Este módulo ESCRIBE en la base: cada operación que toca varias tablas (socio + cuota + recibo) se hace
en UNA transacción (`with conexion(...)`), así nunca queda un cobro sin recibo ni un recibo sin cobro.

Circuito de asociación del caso (BPMN de la 2da entrega):
  cliente nuevo -> solicitar datos -> registrar socio -> cobrar primera cuota -> emitir recibo
  socio existente -> verificar deuda -> si debe más de 1 período: ofrecer pagar el total
        -> si acepta: calcular monto, cobrar, emitir recibo
        -> si no acepta: emitir comprobante con el total de la deuda
No depende de Streamlit.
"""
import re
from datetime import date, datetime

from core import reglas
from core.db import conexion, consultar, consultar_uno

TIPOS_DOC = ["DNI", "LE", "LC", "Pasaporte"]
FORMAS_PAGO = ["Efectivo", "Débito", "Crédito", "Transferencia"]


def _hoy(hoy):
    return reglas._a_fecha(hoy) if hoy else date.today()


def _plata(x) -> str:
    return f"${x:,.0f}".replace(",", ".")


# =====================================================================
# Validación de datos personales
# =====================================================================
def validar_datos(datos: dict, id_actual=None, hoy=None, db_path=None):
    """Devuelve (datos_limpios, errores). Todos los campos son obligatorios (según el caso)."""
    hoy, err, d = _hoy(hoy), [], {}
    tipo = (datos.get("tipo_documento") or "").strip()
    if tipo not in TIPOS_DOC:
        err.append("Tipo de documento inválido.")
    d["tipo_documento"] = tipo
    nro = re.sub(r"[.\s]", "", str(datos.get("nro_documento") or ""))
    patron, ayuda = (r"[A-Za-z0-9]{6,12}", "alfanumérico de 6 a 12 caracteres") if tipo == "Pasaporte" \
        else (r"\d{6,9}", "entre 6 y 9 dígitos, sin puntos")
    if not re.fullmatch(patron, nro):
        err.append(f"Nº de documento inválido: debe ser {ayuda}.")
    d["nro_documento"] = nro.upper() if tipo == "Pasaporte" else nro
    for campo, etq in (("nombre", "Nombre"), ("apellido", "Apellido")):
        v = (datos.get(campo) or "").strip()
        if not v or len(v) > 60 or not re.search(r"[A-Za-zÁ-ÿ]", v):
            err.append(f"{etq}: obligatorio (hasta 60 caracteres, con letras).")
        d[campo] = v
    tel = (datos.get("telefono") or "").strip()
    if not re.fullmatch(r"[0-9+\-\s()]{6,20}", tel):
        err.append("Teléfono inválido (solo números, espacios, + - ( ); de 6 a 20 caracteres).")
    d["telefono"] = tel
    mail = (datos.get("correo") or "").strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", mail):
        err.append("Correo electrónico inválido.")
    d["correo"] = mail
    try:
        nac = reglas._a_fecha(datos.get("fecha_nacimiento"))
        if nac >= hoy:
            err.append("La fecha de nacimiento debe ser anterior a hoy.")
        elif reglas.calcular_edad(nac, hoy) > 110:
            err.append("La fecha de nacimiento no es razonable.")
        d["fecha_nacimiento"] = nac.isoformat()
    except (ValueError, TypeError):
        err.append("Fecha de nacimiento inválida.")
        d["fecha_nacimiento"] = None
    if not err and consultar_uno("SELECT 1 x FROM socio WHERE tipo_documento = ? AND nro_documento = ? AND id <> ?",
                                 (d["tipo_documento"], d["nro_documento"], id_actual or -1), db_path):
        err.append("Ya existe un socio con ese tipo y número de documento.")
    return d, err


# =====================================================================
# Cobro y recibos (uso interno: SIEMPRE dentro de una transacción abierta)
# =====================================================================
def _cobrar(conn, socio_id: int, periodos: list[str], forma_pago: str, ahora: datetime, monto_defecto: float) -> tuple:
    """Marca como pagadas las cuotas de `periodos` (las crea si no existen) y emite UN recibo. -> (recibo_id, total)"""
    filas, total = [], 0.0
    for per in periodos:
        fila = conn.execute("SELECT id, monto, estado FROM cuota WHERE socio_id = ? AND periodo = ?",
                            (socio_id, per)).fetchone()
        if fila and fila["estado"] == "pagada":
            raise ValueError(f"La cuota {per} ya está pagada.")
        monto = float(fila["monto"]) if fila else float(monto_defecto)
        filas.append((per, fila["id"] if fila else None, monto))
        total += monto
    detalle = f"Cuotas: {', '.join(periodos)} | Pago: {forma_pago}"
    recibo_id = conn.execute("INSERT INTO recibo (socio_id, fecha_hora, monto_total, detalle) VALUES (?, ?, ?, ?)",
                             (socio_id, ahora.strftime("%Y-%m-%d %H:%M:%S"), total, detalle)).lastrowid
    for per, cuota_id, monto in filas:
        if cuota_id:
            conn.execute("UPDATE cuota SET estado = 'pagada', fecha_pago = ?, recibo_id = ? WHERE id = ?",
                         (ahora.date().isoformat(), recibo_id, cuota_id))
        else:
            conn.execute("""INSERT INTO cuota (socio_id, periodo, monto, estado, fecha_pago, recibo_id)
                            VALUES (?, ?, ?, 'pagada', ?, ?)""",
                         (socio_id, per, monto, ahora.date().isoformat(), recibo_id))
    return recibo_id, total


def _forma_valida(forma_pago):
    return [] if forma_pago in FORMAS_PAGO else ["Elegí una forma de pago válida."]


# =====================================================================
# Alta, actualización, baja y reingreso
# =====================================================================
def alta_socio(datos: dict, forma_pago: str = "Efectivo", hoy=None, ahora=None, db_path=None):
    """Registra un socio y cobra su primera cuota (emite recibo). Devuelve (resultado | None, errores)."""
    hoy, ahora = _hoy(hoy), ahora or datetime.now()
    limpios, errores = validar_datos(datos, None, hoy, db_path)
    errores += _forma_valida(forma_pago)
    if errores:
        return None, errores
    monto = reglas.monto_cuota(db_path)
    with conexion(db_path) as conn:
        socio_id = conn.execute("""INSERT INTO socio (tipo_documento, nro_documento, nombre, apellido, telefono,
                                                       correo, fecha_nacimiento, fecha_alta, estado)
                                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'activo')""",
                                (limpios["tipo_documento"], limpios["nro_documento"], limpios["nombre"],
                                 limpios["apellido"], limpios["telefono"], limpios["correo"],
                                 limpios["fecha_nacimiento"], hoy.isoformat())).lastrowid
        recibo_id, total = _cobrar(conn, socio_id, [f"{hoy.year:04d}-{hoy.month:02d}"], forma_pago, ahora, monto)
    return {"socio_id": socio_id, "recibo_id": recibo_id, "monto": total}, []


def actualizar_datos(socio_id: int, datos: dict, hoy=None, db_path=None):
    """Modifica nombre, apellido, teléfono, correo y fecha de nacimiento. El documento NO se modifica (S53)."""
    socio = consultar_uno("SELECT * FROM socio WHERE id = ?", (socio_id,), db_path)
    if not socio:
        return False, ["El socio no existe."]
    limpios, errores = validar_datos({**datos, "tipo_documento": socio["tipo_documento"],
                                      "nro_documento": socio["nro_documento"]}, socio_id, hoy, db_path)
    if errores:
        return False, errores
    with conexion(db_path) as conn:
        conn.execute("""UPDATE socio SET nombre = ?, apellido = ?, telefono = ?, correo = ?, fecha_nacimiento = ?
                        WHERE id = ?""", (limpios["nombre"], limpios["apellido"], limpios["telefono"],
                                          limpios["correo"], limpios["fecha_nacimiento"], socio_id))
    return True, []


def dar_de_baja(socio_id: int, hoy=None, db_path=None):
    """Baja del socio. Solo si NO tiene deuda (S54). Devuelve (ok, errores)."""
    est = reglas.estado_socio(socio_id, hoy, db_path)
    if not est["existe"]:
        return False, [est["mensaje"]]
    if not est["activo"]:
        return False, ["El socio ya está dado de baja."]
    if est["cuotas_adeudadas"]:
        return False, [f"No se puede dar de baja: debe {est['cuotas_adeudadas']} cuota(s) "
                       f"({_plata(est['deuda_total'])}). Primero hay que regularizar la deuda."]
    with conexion(db_path) as conn:
        conn.execute("UPDATE socio SET estado = 'baja' WHERE id = ?", (socio_id,))
    return True, []


def reactivar_socio(socio_id: int, forma_pago: str = "Efectivo", hoy=None, ahora=None, db_path=None):
    """Reingreso de un socio de baja: la fecha de alta pasa a hoy (no arrastra deuda por los meses de baja, S55)
    y se cobra la cuota del mes salvo que ya esté paga. Devuelve (resultado | None, errores)."""
    hoy, ahora = _hoy(hoy), ahora or datetime.now()
    socio = consultar_uno("SELECT * FROM socio WHERE id = ?", (socio_id,), db_path)
    errores = _forma_valida(forma_pago)
    if not socio:
        errores.append("El socio no existe.")
    elif socio["estado"] != "baja":
        errores.append("El socio no está dado de baja.")
    if errores:
        return None, errores
    periodo = f"{hoy.year:04d}-{hoy.month:02d}"
    ya_paga = consultar_uno("SELECT 1 x FROM cuota WHERE socio_id = ? AND periodo = ? AND estado = 'pagada'",
                            (socio_id, periodo), db_path)
    monto = reglas.monto_cuota(db_path)
    with conexion(db_path) as conn:
        conn.execute("UPDATE socio SET estado = 'activo', fecha_alta = ? WHERE id = ?", (hoy.isoformat(), socio_id))
        recibo_id, total = (None, 0.0) if ya_paga else _cobrar(conn, socio_id, [periodo], forma_pago, ahora, monto)
    return {"socio_id": socio_id, "recibo_id": recibo_id, "monto": total}, []


# =====================================================================
# Cobro de cuotas
# =====================================================================
def cobrar_cuotas(socio_id: int, periodos: list[str], forma_pago: str = "Efectivo", hoy=None, ahora=None, db_path=None):
    """Cobra las cuotas indicadas y emite un recibo. Deben ser las MÁS ANTIGUAS adeudadas (se paga en orden).
    Devuelve (resultado | None, errores)."""
    ahora = ahora or datetime.now()
    est = reglas.estado_socio(socio_id, hoy, db_path)
    errores = _forma_valida(forma_pago)
    if not est["existe"]:
        errores.append(est["mensaje"])
    elif not est["activo"]:
        errores.append("El socio está dado de baja: primero hay que reactivarlo.")
    elif not est["periodos_adeudados"]:
        errores.append("El socio no tiene cuotas adeudadas.")
    elif not periodos:
        errores.append("Elegí al menos una cuota.")
    elif list(periodos) != est["periodos_adeudados"][:len(periodos)]:
        errores.append("Las cuotas se abonan en orden, empezando por la más antigua adeudada.")
    if errores:
        return None, errores
    monto = reglas.monto_cuota(db_path)
    with conexion(db_path) as conn:
        recibo_id, total = _cobrar(conn, socio_id, list(periodos), forma_pago, ahora, monto)
    return {"socio_id": socio_id, "recibo_id": recibo_id, "monto": total, "periodos": list(periodos)}, []


def cobrar_deuda_total(socio_id: int, forma_pago: str = "Efectivo", hoy=None, ahora=None, db_path=None):
    """Cobra TODO lo adeudado con un único recibo (opción que se ofrece si debe más de un período)."""
    return cobrar_cuotas(socio_id, reglas.periodos_adeudados(socio_id, hoy, db_path), forma_pago, hoy, ahora, db_path)


def comprobante_deuda(socio_id: int, hoy=None, ahora=None, db_path=None):
    """Ticket con el total de la deuda (cuando el socio NO abona ahora). No registra nada. -> (texto | None, errores)"""
    est = reglas.estado_socio(socio_id, hoy, db_path)
    if not est["existe"]:
        return None, [est["mensaje"]]
    if not est["cuotas_adeudadas"]:
        return None, ["El socio no tiene deuda."]
    s, ahora = est["socio"], ahora or datetime.now()
    lineas = ["CAPAZ S.A. – COMPROBANTE DE DEUDA", "(no es un recibo de pago)", "-" * 40,
              f"Fecha: {ahora:%d/%m/%Y %H:%M}",
              f"Socio: {s['apellido']}, {s['nombre']} ({s['tipo_documento']} {s['nro_documento']})",
              f"Cuotas adeudadas ({est['cuotas_adeudadas']}): {', '.join(est['periodos_adeudados'])}",
              f"TOTAL ADEUDADO: {_plata(est['deuda_total'])}"]
    return "\n".join(lineas), []


# =====================================================================
# Consultas
# =====================================================================
def condicion(est: dict) -> str:
    if not est["activo"]:
        return "Baja"
    return "Al día" if est["al_dia"] else "Con deuda"


def listar_socios(texto: str = None, hoy=None, db_path=None) -> list[dict]:
    """Socios con su condición calculada en el momento (Al día / Con deuda / Baja). Filtra por documento, apellido o nombre."""
    filas = []
    for s in consultar("SELECT * FROM socio ORDER BY apellido, nombre", db_path=db_path):
        if texto and texto.strip().lower() not in f"{s['nro_documento']} {s['apellido']} {s['nombre']}".lower():
            continue
        est = reglas.estado_socio(s["id"], hoy, db_path)
        filas.append({"id": s["id"], "tipo_documento": s["tipo_documento"], "nro_documento": s["nro_documento"],
                      "apellido": s["apellido"], "nombre": s["nombre"], "correo": s["correo"],
                      "telefono": s["telefono"], "fecha_alta": s["fecha_alta"], "estado": s["estado"],
                      "condicion": condicion(est), "cuotas_adeudadas": est["cuotas_adeudadas"],
                      "deuda_total": est["deuda_total"]})
    return filas


def cuotas_socio(socio_id: int, hoy=None, db_path=None) -> list[dict]:
    """Historial de cuotas (pagadas y adeudadas), de la más nueva a la más vieja."""
    por_periodo = {c["periodo"]: {"periodo": c["periodo"], "monto": c["monto"], "estado": "Pagada",
                                  "fecha_pago": c["fecha_pago"], "recibo_id": c["recibo_id"]}
                   for c in consultar("SELECT * FROM cuota WHERE socio_id = ? AND estado = 'pagada'", (socio_id,), db_path)}
    monto = reglas.monto_cuota(db_path)
    for per in reglas.periodos_adeudados(socio_id, hoy, db_path):
        por_periodo[per] = {"periodo": per, "monto": monto, "estado": "Adeudada", "fecha_pago": None, "recibo_id": None}
    return [por_periodo[p] for p in sorted(por_periodo, reverse=True)]


def recibos_socio(socio_id: int, db_path=None) -> list[dict]:
    return consultar("SELECT * FROM recibo WHERE socio_id = ? ORDER BY fecha_hora DESC, id DESC", (socio_id,), db_path)


def texto_recibo(recibo_id: int, db_path=None):
    """Recibo listo para mostrar o imprimir (texto plano)."""
    r = consultar_uno("""SELECT r.*, s.nombre, s.apellido, s.tipo_documento, s.nro_documento
                         FROM recibo r JOIN socio s ON s.id = r.socio_id WHERE r.id = ?""", (recibo_id,), db_path)
    if not r:
        return None
    return "\n".join(["CAPAZ S.A. – RECIBO DE PAGO", "-" * 40, f"Recibo N°: {r['id']:06d}",
                      f"Fecha: {datetime.fromisoformat(r['fecha_hora']):%d/%m/%Y %H:%M}",
                      f"Socio: {r['apellido']}, {r['nombre']} ({r['tipo_documento']} {r['nro_documento']})",
                      f"Concepto: {r['detalle']}", f"IMPORTE TOTAL: {_plata(r['monto_total'])}"])
