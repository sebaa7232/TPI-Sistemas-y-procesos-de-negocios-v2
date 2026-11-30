"""Reglas de negocio de CaPaz S.A. (Parte 2).

TODA la lógica del negocio vive acá. Las pantallas (boletería y web) llaman a estas
mismas funciones, así los dos canales aplican exactamente las mismas reglas:
descuento de socio, promociones, precios, disponibilidad, etc. Es la solución al
problema del caso: "información distinta según el canal".

Convenciones:
- Las funciones LEEN la base de datos pero no escriben (las escrituras van en cada
  pantalla/parte: venta, cobro de cuotas, programación).
- `hoy` / `ahora` se pueden pasar por parámetro para poder probar con fechas fijas.
- `db_path=None` usa la BD por defecto (data/capaz.db); los tests pasan una temporal.
"""
import re
from datetime import date, datetime

from core.db import consultar, consultar_uno, obtener_config

MAX_ENTRADAS_POR_COMPRA = 10


# =====================================================================
# Utilidades
# =====================================================================
def _a_fecha(valor) -> date:
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    return date.fromisoformat(str(valor)[:10])


def _periodo(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def _periodos_entre(desde: date, hasta: date) -> list[str]:
    """Lista de períodos 'YYYY-MM' desde el mes de `desde` hasta el mes de `hasta` (inclusive)."""
    out, y, m = [], desde.year, desde.month
    while (y, m) <= (hasta.year, hasta.month):
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


# =====================================================================
# Parámetros (tabla configuracion)
# =====================================================================
def monto_cuota(db_path=None) -> float:
    return float(obtener_config("monto_cuota", 5000, db_path))


def descuento_socio_pct(db_path=None) -> float:
    return float(obtener_config("descuento_socio_pct", 30, db_path))


def mayoria_edad(db_path=None) -> int:
    return int(float(obtener_config("mayoria_edad", 18, db_path)))


# =====================================================================
# Mayoría de edad (venta web)
# =====================================================================
def calcular_edad(fecha_nacimiento, hoy=None) -> int:
    nac = _a_fecha(fecha_nacimiento)
    hoy = _a_fecha(hoy) if hoy else date.today()
    return hoy.year - nac.year - ((hoy.month, hoy.day) < (nac.month, nac.day))


def es_mayor_de_edad(fecha_nacimiento, hoy=None, db_path=None) -> bool:
    return calcular_edad(fecha_nacimiento, hoy) >= mayoria_edad(db_path)


# =====================================================================
# Socios: estado, deuda y pago del total adeudado
# =====================================================================
def buscar_socio(nro_documento: str, tipo_documento: str = "DNI", db_path=None):
    return consultar_uno(
        "SELECT * FROM socio WHERE tipo_documento = ? AND nro_documento = ?",
        (tipo_documento, str(nro_documento).strip()), db_path)


def periodos_adeudados(socio_id: int, hoy=None, db_path=None) -> list[str]:
    """Períodos mensuales desde el alta hasta el mes actual que NO están pagados.

    Se calcula SIEMPRE en el momento a partir de las cuotas pagadas: no hay un
    "estado" guardado que pueda quedar desactualizado (problema central del caso).
    """
    socio = consultar_uno("SELECT fecha_alta FROM socio WHERE id = ?", (socio_id,), db_path)
    if not socio:
        return []
    hoy = _a_fecha(hoy) if hoy else date.today()
    pagados = {r["periodo"] for r in consultar(
        "SELECT periodo FROM cuota WHERE socio_id = ? AND estado = 'pagada'", (socio_id,), db_path)}
    return [p for p in _periodos_entre(_a_fecha(socio["fecha_alta"]), hoy) if p not in pagados]


def estado_socio(socio_id: int, hoy=None, db_path=None) -> dict:
    """Estado completo de un socio, calculado en el momento.

    Claves: existe, socio, activo, periodos_adeudados, cuotas_adeudadas, deuda_total,
            al_dia, debe_mas_de_un_periodo, mensaje.
    `al_dia` = socio activo y SIN períodos adeudados (decisión S5).
    """
    socio = consultar_uno("SELECT * FROM socio WHERE id = ?", (socio_id,), db_path)
    if not socio:
        return {"existe": False, "socio": None, "activo": False, "periodos_adeudados": [],
                "cuotas_adeudadas": 0, "deuda_total": 0.0, "al_dia": False,
                "debe_mas_de_un_periodo": False, "mensaje": "No existe un socio con ese dato."}
    activo = socio["estado"] == "activo"
    periodos = periodos_adeudados(socio_id, hoy, db_path) if activo else []
    n = len(periodos)
    deuda = round(n * monto_cuota(db_path), 2)
    al_dia = activo and n == 0
    if not activo:
        msg = "El socio está dado de baja: no tiene beneficios."
    elif al_dia:
        msg = f"Socio al día: corresponde {descuento_socio_pct(db_path):g}% de descuento."
    elif n == 1:
        msg = f"Socio con 1 cuota adeudada ({periodos[0]}): no corresponde descuento."
    else:
        msg = f"Socio con {n} cuotas adeudadas ({f'${deuda:,.0f}'.replace(',', '.')}): no corresponde descuento."
    return {"existe": True, "socio": socio, "activo": activo, "periodos_adeudados": periodos,
            "cuotas_adeudadas": n, "deuda_total": deuda, "al_dia": al_dia,
            "debe_mas_de_un_periodo": n > 1, "mensaje": msg}


def estado_socio_por_documento(nro_documento: str, tipo_documento: str = "DNI", hoy=None, db_path=None) -> dict:
    socio = buscar_socio(nro_documento, tipo_documento, db_path)
    if not socio:
        return estado_socio(-1, hoy, db_path)
    return estado_socio(socio["id"], hoy, db_path)


def debe_ofrecerse_pago_total(socio_id: int, hoy=None, db_path=None) -> bool:
    """Regla del caso: si debe MÁS DE UN período, se le consulta si quiere pagar el total adeudado."""
    return estado_socio(socio_id, hoy, db_path)["debe_mas_de_un_periodo"]


# =====================================================================
# Promociones y descuentos
# =====================================================================
def promociones_vigentes(funcion_id: int, hoy=None, db_path=None) -> list[dict]:
    """Promociones activas, dentro de su vigencia y que aplican a la función (por función, por obra o generales)."""
    f = consultar_uno("SELECT obra_id FROM funcion WHERE id = ?", (funcion_id,), db_path)
    if not f:
        return []
    hoy = _a_fecha(hoy).isoformat() if hoy else date.today().isoformat()
    return consultar("""
        SELECT * FROM promocion
        WHERE activa = 1 AND fecha_desde <= ? AND fecha_hasta >= ?
          AND (funcion_id IS NULL OR funcion_id = ?)
          AND (obra_id IS NULL OR obra_id = ?)
        ORDER BY porcentaje DESC""", (hoy, hoy, funcion_id, f["obra_id"]), db_path)


def calcular_descuento(funcion_id: int, socio_id=None, hoy=None, db_path=None) -> dict:
    """Descuento que corresponde a una compra. Decisión S8: NO se suman; se aplica el MAYOR
    entre el beneficio de socio al día y la mejor promoción vigente.

    Devuelve: porcentaje, motivo, origen ('socio' / 'promocion' / None), promocion_id, candidatos.
    """
    candidatos = []
    if socio_id:
        if estado_socio(socio_id, hoy, db_path)["al_dia"]:
            candidatos.append({"porcentaje": descuento_socio_pct(db_path), "motivo": "Socio al día",
                               "origen": "socio", "promocion_id": None})
    for p in promociones_vigentes(funcion_id, hoy, db_path):
        candidatos.append({"porcentaje": float(p["porcentaje"]), "motivo": f"Promoción: {p['descripcion']}",
                           "origen": "promocion", "promocion_id": p["id"]})
    if not candidatos:
        return {"porcentaje": 0.0, "motivo": None, "origen": None, "promocion_id": None, "candidatos": []}
    mejor = max(candidatos, key=lambda c: c["porcentaje"])
    return {**mejor, "candidatos": candidatos}


# =====================================================================
# Precios e importe total
# =====================================================================
def precio_unitario(funcion_id: int, tipo_ubicacion_id: int, db_path=None) -> float:
    r = consultar_uno("""
        SELECT f.precio_platea, f.precio_palco, t.planta
        FROM funcion f, tipo_ubicacion t WHERE f.id = ? AND t.id = ?""",
                      (funcion_id, tipo_ubicacion_id), db_path)
    if not r:
        raise ValueError("Función o tipo de ubicación inexistente.")
    return float(r["precio_palco"] if r["planta"].lower().startswith("palco") else r["precio_platea"])


def contar_por_tipo(asientos: list) -> dict:
    """[(tipo_id, numero), ...] -> {tipo_id: cantidad}. Útil para la venta web (asientos elegidos)."""
    out = {}
    for tipo_id, _ in asientos:
        out[tipo_id] = out.get(tipo_id, 0) + 1
    return out


def calcular_importe(funcion_id: int, cantidades: dict, socio_id=None, hoy=None, db_path=None) -> dict:
    """Importe de una compra. `cantidades` = {tipo_ubicacion_id: cantidad}.

    Devuelve: items, cantidad_entradas, subtotal, descuento_pct, descuento_monto,
              motivo_descuento, origen_descuento, total.
    """
    items, subtotal, total_entradas = [], 0.0, 0
    for tipo_id, cant in cantidades.items():
        if cant <= 0:
            continue
        tipo = consultar_uno("SELECT planta FROM tipo_ubicacion WHERE id = ?", (tipo_id,), db_path)
        pu = precio_unitario(funcion_id, tipo_id, db_path)
        items.append({"tipo_ubicacion_id": tipo_id, "planta": tipo["planta"], "cantidad": cant,
                      "precio_unitario": pu, "subtotal": round(pu * cant, 2)})
        subtotal += pu * cant
        total_entradas += cant
    subtotal = round(subtotal, 2)
    desc = calcular_descuento(funcion_id, socio_id, hoy, db_path) if total_entradas else \
        {"porcentaje": 0.0, "motivo": None, "origen": None}
    monto = round(subtotal * desc["porcentaje"] / 100, 2)
    return {"items": items, "cantidad_entradas": total_entradas, "subtotal": subtotal,
            "descuento_pct": desc["porcentaje"], "descuento_monto": monto,
            "motivo_descuento": desc["motivo"], "origen_descuento": desc["origen"],
            "total": round(subtotal - monto, 2)}


def validar_cantidad_entradas(cantidad: int) -> list[str]:
    if cantidad < 1:
        return ["Debe elegir al menos 1 entrada."]
    if cantidad > MAX_ENTRADAS_POR_COMPRA:
        return [f"Máximo {MAX_ENTRADAS_POR_COMPRA} entradas por compra."]
    return []


# =====================================================================
# Disponibilidad de asientos
# =====================================================================
def capacidad_tipo(tipo_ubicacion_id: int, db_path=None) -> int:
    r = consultar_uno("SELECT cantidad_asientos FROM tipo_ubicacion WHERE id = ?", (tipo_ubicacion_id,), db_path)
    return int(r["cantidad_asientos"]) if r else 0


def asientos_ocupados(funcion_id: int, tipo_ubicacion_id: int, db_path=None) -> set:
    return {r["numero_asiento"] for r in consultar(
        """SELECT numero_asiento FROM entrada
           WHERE funcion_id = ? AND tipo_ubicacion_id = ? AND estado = 'valida'""",
        (funcion_id, tipo_ubicacion_id), db_path)}


def asientos_libres(funcion_id: int, tipo_ubicacion_id: int, db_path=None) -> list[int]:
    ocupados = asientos_ocupados(funcion_id, tipo_ubicacion_id, db_path)
    return [n for n in range(1, capacidad_tipo(tipo_ubicacion_id, db_path) + 1) if n not in ocupados]


def disponibilidad_funcion(funcion_id: int, db_path=None) -> list[dict]:
    """Por cada tipo de ubicación: capacidad, ocupados y libres."""
    out = []
    for t in consultar("SELECT * FROM tipo_ubicacion ORDER BY id", db_path=db_path):
        oc = len(asientos_ocupados(funcion_id, t["id"], db_path))
        out.append({"tipo_ubicacion_id": t["id"], "planta": t["planta"],
                    "capacidad": t["cantidad_asientos"], "ocupados": oc,
                    "libres": t["cantidad_asientos"] - oc})
    return out


def validar_asientos(funcion_id: int, asientos: list, db_path=None) -> list[str]:
    """Valida [(tipo_id, numero), ...]: existen, no se repiten y están libres. Devuelve lista de errores."""
    errores, vistos = [], set()
    for tipo_id, nro in asientos:
        cap = capacidad_tipo(tipo_id, db_path)
        tipo = consultar_uno("SELECT planta FROM tipo_ubicacion WHERE id = ?", (tipo_id,), db_path)
        nombre = tipo["planta"] if tipo else f"tipo {tipo_id}"
        if cap == 0:
            errores.append(f"Tipo de ubicación inexistente ({tipo_id}).")
        elif not 1 <= nro <= cap:
            errores.append(f"{nombre}: el asiento {nro} no existe (1 a {cap}).")
        elif (tipo_id, nro) in vistos:
            errores.append(f"{nombre}: el asiento {nro} está repetido en la selección.")
        elif nro in asientos_ocupados(funcion_id, tipo_id, db_path):
            errores.append(f"{nombre}: el asiento {nro} ya está ocupado.")
        vistos.add((tipo_id, nro))
    return errores


def proponer_asientos(funcion_id: int, tipo_ubicacion_id: int, cantidad: int, db_path=None) -> list[int]:
    """Asigna asientos automáticamente (boletería): primero busca `cantidad` asientos
    CONSECUTIVOS libres; si no hay, toma los primeros libres. Lista vacía si no alcanzan."""
    libres = asientos_libres(funcion_id, tipo_ubicacion_id, db_path)
    if len(libres) < cantidad:
        return []
    racha = []
    for n in libres:
        racha = racha + [n] if racha and n == racha[-1] + 1 else [n]
        if len(racha) == cantidad:
            return racha
    return libres[:cantidad]


# =====================================================================
# Funciones y salas
# =====================================================================
def funcion_vendible(funcion_id: int, ahora=None, db_path=None) -> tuple[bool, str]:
    """¿Se pueden vender entradas para esta función? Devuelve (True/False, motivo)."""
    f = consultar_uno("""SELECT f.*, s.estado AS estado_sala, s.numero AS nro_sala
                         FROM funcion f JOIN sala s ON s.id = f.sala_id WHERE f.id = ?""", (funcion_id,), db_path)
    if not f:
        return False, "La función no existe."
    if f["estado"] == "cancelada":
        return False, "La función fue cancelada."
    if f["estado"] == "finalizada":
        return False, "La función ya finalizó."
    ahora = ahora or datetime.now()
    if datetime.fromisoformat(f"{f['fecha']}T{f['hora']}") <= ahora:
        return False, "La función ya comenzó o pasó."
    if f["estado_sala"] != "habilitada":
        return False, f"La sala {f['nro_sala']} está inhabilitada."
    return True, "Disponible para la venta."


def cartelera_vendible(ahora=None, db_path=None) -> list[dict]:
    """Funciones a la venta (futuras, programadas, sala habilitada) con sus entradas libres."""
    out = []
    for f in consultar("""
            SELECT f.id, f.fecha, f.hora, f.precio_platea, f.precio_palco,
                   o.nombre AS obra, g.nombre AS genero, s.numero AS sala
            FROM funcion f JOIN obra o ON o.id = f.obra_id JOIN genero g ON g.id = o.genero_id
            JOIN sala s ON s.id = f.sala_id
            ORDER BY f.fecha, f.hora""", db_path=db_path):
        if funcion_vendible(f["id"], ahora, db_path)[0]:
            f["libres"] = sum(d["libres"] for d in disponibilidad_funcion(f["id"], db_path))
            out.append(f)
    return out


def validar_programacion(sala_id: int, fecha, hora: str, funcion_id_excluir=None, ahora=None, db_path=None) -> list[str]:
    """Valida programar/reprogramar una función. Devuelve lista de errores (vacía = OK).

    Reglas: sala existente y habilitada (S15), fecha/hora válidas y futuras, y ninguna
    otra función ACTIVA en la misma sala, fecha y hora (S14). Funciones de la misma obra
    en distintas salas a la misma hora SÍ se permiten.
    """
    errores = []
    sala = consultar_uno("SELECT * FROM sala WHERE id = ?", (sala_id,), db_path)
    if not sala:
        return ["La sala no existe."]
    if sala["estado"] != "habilitada":
        errores.append(f"La sala {sala['numero']} está inhabilitada.")
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", str(hora)):
        errores.append("La hora debe tener formato HH:MM (00:00 a 23:59).")
        return errores
    try:
        fecha_iso = _a_fecha(fecha).isoformat()
    except ValueError:
        return errores + ["La fecha no es válida."]
    if datetime.fromisoformat(f"{fecha_iso}T{hora}") <= (ahora or datetime.now()):
        errores.append("La fecha y hora deben ser futuras.")
    choque = consultar_uno("""
        SELECT id FROM funcion WHERE sala_id = ? AND fecha = ? AND hora = ?
          AND estado <> 'cancelada' AND id <> ?""", (sala_id, fecha_iso, hora, funcion_id_excluir or -1), db_path)
    if choque:
        errores.append(f"La sala {sala['numero']} ya tiene una función el {fecha_iso} a las {hora}.")
    return errores


def funciones_afectadas_por_sala(sala_id: int, ahora=None, db_path=None) -> list[dict]:
    """Funciones futuras activas de una sala (para avisar al inhabilitarla, decisión S15)."""
    ahora = ahora or datetime.now()
    return [f for f in consultar("""
        SELECT f.id, f.fecha, f.hora, o.nombre AS obra FROM funcion f JOIN obra o ON o.id = f.obra_id
        WHERE f.sala_id = ? AND f.estado = 'programada' ORDER BY f.fecha, f.hora""", (sala_id,), db_path)
        if datetime.fromisoformat(f"{f['fecha']}T{f['hora']}") > ahora]
