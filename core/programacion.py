"""Programación de funciones (Parte 5): programar, reprogramar, cancelar y consultar la cartelera.

Usa `reglas.validar_programacion` para todas las validaciones de sala/fecha/horario, de modo que
la cartelera, la boletería y la web comparten un único criterio. No depende de Streamlit.

Estados de una función en la BD: 'programada' / 'cancelada' / 'finalizada'.
Una función 'programada' cuyo horario ya pasó se muestra como "Finalizada" (estado_visible) y
`actualizar_estados_finalizadas()` la pasa a 'finalizada' en la BD.
"""
import sqlite3
from datetime import datetime

from core import reglas
from core.db import conexion, consultar, consultar_uno


# =====================================================================
# Utilidades
# =====================================================================
def _inicio(f: dict) -> datetime:
    return datetime.fromisoformat(f"{f['fecha']}T{f['hora']}")


def _hora_str(hora) -> str:
    return hora.strftime("%H:%M") if hasattr(hora, "strftime") else str(hora)


def _precio(valor):
    try:
        v = float(valor)
    except (TypeError, ValueError):
        return None
    return v if v > 0 else None


def estado_visible(f: dict, ahora=None) -> str:
    """Estado para mostrar al usuario (considera que ya pasó el horario o que la sala se inhabilitó)."""
    ahora = ahora or datetime.now()
    if f["estado"] == "cancelada":
        return "Cancelada"
    if f["estado"] == "finalizada" or _inicio(f) <= ahora:
        return "Finalizada"
    if f.get("estado_sala", "habilitada") != "habilitada":
        return "Programada (sala inhabilitada)"
    return "Programada"


def actualizar_estados_finalizadas(ahora=None, db_path=None) -> int:
    """Pasa a 'finalizada' las funciones programadas cuyo horario ya pasó. Devuelve cuántas cambió."""
    limite = (ahora or datetime.now()).strftime("%Y-%m-%d %H:%M")
    with conexion(db_path) as conn:
        return conn.execute("""UPDATE funcion SET estado = 'finalizada'
                               WHERE estado = 'programada' AND (fecha || ' ' || hora) <= ?""", (limite,)).rowcount


# =====================================================================
# Consulta
# =====================================================================
def listar_funciones(desde=None, hasta=None, obra_id=None, sala_id=None, solo_programadas=False,
                     ahora=None, db_path=None) -> list[dict]:
    """Funciones con obra, sala, ocupación y estado visible. `desde`/`hasta` en 'YYYY-MM-DD' (o date)."""
    donde, params = ["1 = 1"], []
    if desde:
        donde.append("f.fecha >= ?")
        params.append(str(desde)[:10])
    if hasta:
        donde.append("f.fecha <= ?")
        params.append(str(hasta)[:10])
    if obra_id:
        donde.append("f.obra_id = ?")
        params.append(obra_id)
    if sala_id:
        donde.append("f.sala_id = ?")
        params.append(sala_id)
    filas = consultar(f"""
        SELECT f.id, f.fecha, f.hora, f.obra_id, o.nombre AS obra, g.nombre AS genero,
               f.sala_id, s.numero AS sala, s.estado AS estado_sala,
               f.precio_platea, f.precio_palco, f.estado,
               (SELECT COUNT(*) FROM entrada e WHERE e.funcion_id = f.id AND e.estado = 'valida') AS vendidas,
               (SELECT COALESCE(SUM(cantidad_asientos), 0) FROM tipo_ubicacion) AS capacidad
        FROM funcion f JOIN obra o ON o.id = f.obra_id JOIN genero g ON g.id = o.genero_id
        JOIN sala s ON s.id = f.sala_id
        WHERE {' AND '.join(donde)} ORDER BY f.fecha, f.hora, s.numero""", tuple(params), db_path)
    for f in filas:
        f["libres"] = f["capacidad"] - f["vendidas"]
        f["estado_visible"] = estado_visible(f, ahora)
    if solo_programadas:
        filas = [f for f in filas if f["estado_visible"].startswith("Programada")]
    return filas


def obtener_funcion(funcion_id: int, db_path=None):
    return next((f for f in listar_funciones(db_path=db_path) if f["id"] == funcion_id), None)


def detalle_funcion(funcion_id: int, hoy=None, db_path=None) -> dict:
    """Ocupación por ubicación, ventas por canal y promociones vigentes de una función."""
    ventas = consultar("""SELECT canal, COUNT(*) AS ventas, COALESCE(SUM(total), 0) AS recaudacion
                          FROM venta WHERE funcion_id = ? AND estado = 'pagada' GROUP BY canal""", (funcion_id,), db_path)
    return {"funcion": obtener_funcion(funcion_id, db_path),
            "disponibilidad": reglas.disponibilidad_funcion(funcion_id, db_path),
            "ventas_por_canal": {v["canal"]: v for v in ventas},
            "recaudacion_total": sum(v["recaudacion"] for v in ventas),
            "promociones": reglas.promociones_vigentes(funcion_id, hoy, db_path)}


# =====================================================================
# Programar
# =====================================================================
def _validar_datos(obra_id, sala_id, fecha, hora, precio_platea, precio_palco, funcion_id_excluir, ahora, db_path):
    errores = []
    if obra_id is not None and not consultar_uno("SELECT 1 x FROM obra WHERE id = ?", (obra_id,), db_path):
        errores.append("La obra elegida no existe.")
    pp, pc = _precio(precio_platea), _precio(precio_palco)
    if pp is None:
        errores.append("El precio de platea debe ser mayor a 0.")
    if pc is None:
        errores.append("El precio de palco debe ser mayor a 0.")
    try:
        fecha_iso = reglas._a_fecha(fecha).isoformat()
    except (ValueError, TypeError):
        return errores + ["La fecha no es válida."], None
    hora = _hora_str(hora)
    errores += reglas.validar_programacion(sala_id, fecha_iso, hora, funcion_id_excluir, ahora, db_path)
    return errores, {"fecha": fecha_iso, "hora": hora, "precio_platea": pp, "precio_palco": pc}


def programar_funcion(obra_id, sala_id, fecha, hora, precio_platea, precio_palco, ahora=None, db_path=None):
    """Alta de una función. Devuelve (id | None, errores)."""
    if not obra_id:
        return None, ["Elegí una obra."]
    errores, datos = _validar_datos(obra_id, sala_id, fecha, hora, precio_platea, precio_palco, None, ahora, db_path)
    if errores:
        return None, errores
    try:
        with conexion(db_path) as conn:
            cur = conn.execute("""INSERT INTO funcion (obra_id, sala_id, fecha, hora, precio_platea, precio_palco)
                                  VALUES (?, ?, ?, ?, ?, ?)""",
                               (obra_id, sala_id, datos["fecha"], datos["hora"], datos["precio_platea"], datos["precio_palco"]))
            return cur.lastrowid, []
    except sqlite3.IntegrityError:
        return None, ["La sala ya tiene una función en ese día y horario."]


# =====================================================================
# Reprogramar
# =====================================================================
def _modificable(f, ahora):
    if not f:
        return "La función no existe."
    if f["estado"] == "cancelada":
        return "La función está cancelada: no se puede modificar."
    if f["estado"] == "finalizada" or _inicio(f) <= (ahora or datetime.now()):
        return "La función ya comenzó o finalizó: no se puede modificar."
    return None


def reprogramar_funcion(funcion_id, sala_id, fecha, hora, precio_platea, precio_palco, ahora=None, db_path=None):
    """Cambia sala, fecha, hora y/o precios. Devuelve (ok, errores, avisos).

    Avisos (no bloquean): si ya hay entradas vendidas y cambia sala/fecha/hora, hay que avisar a los
    compradores. Las entradas ya vendidas conservan el precio con el que se vendieron.
    Todas las salas tienen la misma capacidad (S1), por eso los asientos vendidos siguen siendo válidos.
    """
    actual = obtener_funcion(funcion_id, db_path)
    problema = _modificable(actual, ahora)
    if problema:
        return False, [problema], []
    errores, datos = _validar_datos(actual["obra_id"], sala_id, fecha, hora, precio_platea, precio_palco,
                                    funcion_id, ahora, db_path)
    if errores:
        return False, errores, []
    try:
        with conexion(db_path) as conn:
            conn.execute("""UPDATE funcion SET sala_id = ?, fecha = ?, hora = ?, precio_platea = ?, precio_palco = ?
                            WHERE id = ?""", (sala_id, datos["fecha"], datos["hora"],
                                              datos["precio_platea"], datos["precio_palco"], funcion_id))
    except sqlite3.IntegrityError:
        return False, ["La sala ya tiene una función en ese día y horario."], []
    avisos = []
    if actual["vendidas"]:
        if (actual["sala_id"], actual["fecha"], actual["hora"]) != (sala_id, datos["fecha"], datos["hora"]):
            avisos.append(f"La función tiene {actual['vendidas']} entrada(s) vendida(s): hay que avisar a los "
                          "compradores del cambio de sala, fecha u hora.")
        if (actual["precio_platea"], actual["precio_palco"]) != (datos["precio_platea"], datos["precio_palco"]):
            avisos.append("Los nuevos precios aplican solo a las ventas futuras; las entradas ya vendidas "
                          "conservan el precio que pagaron.")
    return True, [], avisos


# =====================================================================
# Cancelar
# =====================================================================
def impacto_cancelacion(funcion_id: int, db_path=None) -> dict:
    """Qué se vería afectado al cancelar (sin modificar nada)."""
    entradas = consultar_uno("""SELECT COUNT(*) n FROM entrada WHERE funcion_id = ? AND estado = 'valida'""",
                             (funcion_id,), db_path)["n"]
    v = consultar_uno("""SELECT COUNT(*) n, COALESCE(SUM(CASE WHEN estado = 'pagada' THEN total END), 0) monto
                         FROM venta WHERE funcion_id = ? AND estado IN ('pagada', 'pendiente_pago')""",
                      (funcion_id,), db_path)
    return {"entradas_anuladas": entradas, "ventas_afectadas": v["n"], "monto_a_devolver": float(v["monto"])}


def cancelar_funcion(funcion_id: int, ahora=None, db_path=None):
    """Cancela una función futura. Devuelve (ok, errores, resumen).

    En una sola transacción: la función pasa a 'cancelada' (libera el horario de la sala), sus
    entradas y ventas pagadas pasan a 'anulada' (las compras web aún sin pagar a 'rechazada'). Las ventas pagadas anuladas de una función cancelada son las
    DEVOLUCIONES PENDIENTES (decisión S13/S43; no hay lógica de reembolso en el prototipo).
    """
    problema = _modificable(obtener_funcion(funcion_id, db_path), ahora)
    if problema:
        return False, [problema.replace("modificar", "cancelar")], {}
    resumen = impacto_cancelacion(funcion_id, db_path)
    with conexion(db_path) as conn:
        conn.execute("UPDATE funcion SET estado = 'cancelada' WHERE id = ?", (funcion_id,))
        conn.execute("UPDATE entrada SET estado = 'anulada' WHERE funcion_id = ? AND estado = 'valida'", (funcion_id,))
        conn.execute("UPDATE venta SET estado = 'anulada' WHERE funcion_id = ? AND estado = 'pagada'", (funcion_id,))
        conn.execute("UPDATE venta SET estado = 'rechazada' WHERE funcion_id = ? AND estado = 'pendiente_pago'",
                     (funcion_id,))   # compras web sin pagar: no hay dinero que devolver
    return True, [], resumen


def devoluciones_pendientes(db_path=None) -> list[dict]:
    """Ventas pagadas anuladas por cancelación de función (a devolver)."""
    return consultar("""SELECT v.id AS venta_id, v.fecha_hora, v.canal, v.total, o.nombre AS obra, f.fecha, f.hora
                        FROM venta v JOIN funcion f ON f.id = v.funcion_id JOIN obra o ON o.id = f.obra_id
                        WHERE v.estado = 'anulada' AND f.estado = 'cancelada' ORDER BY v.fecha_hora""", db_path=db_path)
