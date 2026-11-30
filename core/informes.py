"""Informes de ventas (Parte 9): una única fuente que UNIFICA boletería y web.

Como toda venta (de cualquier canal) vive en las mismas tablas `venta` y `entrada`, el informe nunca
puede mostrar diferencias entre canales (problema del caso: "diferencias entre las ventas registradas en
boletería y las ventas online"). Solo las ventas con estado 'pagada' cuentan como venta real; las
reservas web pendientes, los pagos rechazados/vencidos y las anuladas se informan aparte.
No depende de Streamlit.
"""
import calendar
from datetime import date, datetime, timedelta

from core import programacion, reglas
from core.db import consultar

ALTA_DEMANDA_PCT = 80.0     # ocupación desde la cual conviene evaluar nueva función o ajustar precios
BAJA_CONVOCATORIA_PCT = 20.0  # ocupación por debajo de la cual conviene evaluar promoción o cancelación
PRESETS = ["Hoy", "Últimos 7 días", "Últimos 30 días", "Este mes", "Todo"]
ESTADOS_NO_CONCRETADOS = {
    "pendiente_pago": "Reservas web esperando el pago",
    "rechazada": "Pagos rechazados, cancelados o vencidos",
    "anulada": "Ventas anuladas (función cancelada: devolución pendiente)",
}


def rango_preset(nombre: str, hoy=None):
    """(desde, hasta) como date; (None, None) para 'Todo'."""
    hoy = reglas._a_fecha(hoy) if hoy else date.today()
    if nombre == "Hoy":
        return hoy, hoy
    if nombre == "Últimos 7 días":
        return hoy - timedelta(days=6), hoy
    if nombre == "Últimos 30 días":
        return hoy - timedelta(days=29), hoy
    if nombre == "Este mes":
        return hoy.replace(day=1), hoy
    return None, None


def _where(desde, hasta, obra_id, funcion_id, canal, forma_pago, estados):
    donde, params = [f"v.estado IN ({', '.join('?' * len(estados))})"], list(estados)
    if desde:
        donde.append("date(v.fecha_hora) >= ?")
        params.append(str(desde)[:10])
    if hasta:
        donde.append("date(v.fecha_hora) <= ?")
        params.append(str(hasta)[:10])
    for cond, valor in (("f.obra_id = ?", obra_id), ("v.funcion_id = ?", funcion_id),
                        ("v.canal = ?", canal), ("v.forma_pago = ?", forma_pago)):
        if valor:
            donde.append(cond)
            params.append(valor)
    return " AND ".join(donde), params


def ventas(desde=None, hasta=None, obra_id=None, funcion_id=None, canal=None, forma_pago=None,
           estados=("pagada",), db_path=None) -> list[dict]:
    """Detalle de ventas (por defecto solo las pagadas), de la más nueva a la más vieja."""
    donde, params = _where(desde, hasta, obra_id, funcion_id, canal, forma_pago, estados)
    return consultar(f"""
        SELECT v.id, v.fecha_hora, date(v.fecha_hora) AS fecha_venta, v.canal, v.funcion_id, f.obra_id,
               o.nombre AS obra, f.fecha, f.hora, s.numero AS sala, v.forma_pago, v.estado, v.subtotal,
               v.descuento_pct, v.descuento_monto, v.motivo_descuento, v.total,
               (SELECT COUNT(*) FROM entrada e WHERE e.venta_id = v.id) AS entradas
        FROM venta v JOIN funcion f ON f.id = v.funcion_id JOIN obra o ON o.id = f.obra_id
        JOIN sala s ON s.id = f.sala_id
        WHERE {donde} ORDER BY v.fecha_hora DESC, v.id DESC""", tuple(params), db_path)


def formas_de_pago(db_path=None) -> list[str]:
    return [r["forma_pago"] for r in consultar("SELECT DISTINCT forma_pago FROM venta ORDER BY forma_pago", db_path=db_path)]


# =====================================================================
# Resumen general
# =====================================================================
def resumen(**filtros) -> dict:
    """Totales del período y apertura por canal, forma de pago y día."""
    filas = ventas(**filtros)
    total = round(sum(v["total"] for v in filas), 2)
    out = {"ventas": len(filas), "entradas": sum(v["entradas"] for v in filas),
           "subtotal": round(sum(v["subtotal"] for v in filas), 2),
           "descuentos": round(sum(v["descuento_monto"] for v in filas), 2), "total": total,
           "ticket_promedio": round(total / len(filas), 2) if filas else 0.0}
    out["por_canal"] = {c: _agrupar([v for v in filas if v["canal"] == c]) for c in ("boleteria", "web")}
    formas = {}
    for v in filas:
        formas.setdefault(v["forma_pago"], []).append(v)
    out["por_forma_pago"] = sorted(({"forma_pago": k, **_agrupar(vs), "pct": round(100 * sum(x["total"] for x in vs) / total, 1) if total else 0.0}
                                    for k, vs in formas.items()), key=lambda r: -r["total"])
    dias = {}
    for v in filas:
        d = dias.setdefault(v["fecha_venta"], {"fecha": v["fecha_venta"], "boleteria": 0.0, "web": 0.0})
        d[v["canal"]] += v["total"]
    out["por_dia"] = [{**d, "total": round(d["boleteria"] + d["web"], 2)} for _, d in sorted(dias.items())]
    return out


def _agrupar(filas: list[dict]) -> dict:
    return {"ventas": len(filas), "entradas": sum(v["entradas"] for v in filas),
            "total": round(sum(v["total"] for v in filas), 2)}


# =====================================================================
# Informe de ventas por función (el pedido diario de la Gerencia General)
# =====================================================================
def sugerencia(ocupacion_pct: float, estado_visible: str) -> str:
    """Ayuda a la decisión de Gerencia (nueva función, precios, cancelación por baja convocatoria)."""
    if not estado_visible.startswith("Programada"):
        return ""
    if ocupacion_pct >= ALTA_DEMANDA_PCT:
        return "Alta demanda: evaluar nueva función o ajustar precios"
    if ocupacion_pct < BAJA_CONVOCATORIA_PCT:
        return "Baja convocatoria: evaluar promoción o cancelación"
    return ""


def informe_por_funcion(desde=None, hasta=None, obra_id=None, funcion_id=None, canal=None, forma_pago=None,
                        incluir_sin_ventas=True, ahora=None, db_path=None) -> dict:
    """Una fila por función con ventas de boletería y web unificadas.

    Incluye las funciones con ventas en el período y, si `incluir_sin_ventas`, también las programadas
    que todavía no vendieron nada (para detectar baja convocatoria). La ocupación es la ACTUAL de la
    función (todas sus entradas pagadas), no solo la del período filtrado.
    """
    pagadas = ventas(desde, hasta, obra_id, funcion_id, canal, forma_pago, db_path=db_path)
    por_funcion = {}
    for v in pagadas:
        por_funcion.setdefault(v["funcion_id"], []).append(v)
    ocupadas = {r["funcion_id"]: r["n"] for r in consultar("""
        SELECT e.funcion_id, COUNT(*) AS n FROM entrada e JOIN venta v ON v.id = e.venta_id
        WHERE v.estado = 'pagada' AND e.estado = 'valida' GROUP BY e.funcion_id""", db_path=db_path)}
    filas = []
    for f in programacion.listar_funciones(obra_id=obra_id, ahora=ahora, db_path=db_path):
        if funcion_id and f["id"] != funcion_id:
            continue
        vs = por_funcion.get(f["id"], [])
        if not vs and not (incluir_sin_ventas and f["estado_visible"].startswith("Programada") and not canal and not forma_pago):
            continue
        b, w = [v for v in vs if v["canal"] == "boleteria"], [v for v in vs if v["canal"] == "web"]
        ocup = round(100 * ocupadas.get(f["id"], 0) / f["capacidad"], 1) if f["capacidad"] else 0.0
        filas.append({
            "funcion_id": f["id"], "obra": f["obra"], "fecha": f["fecha"], "hora": f["hora"], "sala": f["sala"],
            "estado": f["estado_visible"], "ventas_boleteria": len(b), "ventas_web": len(w), "ventas": len(vs),
            "entradas_boleteria": sum(v["entradas"] for v in b), "entradas_web": sum(v["entradas"] for v in w),
            "entradas": sum(v["entradas"] for v in vs), "subtotal": round(sum(v["subtotal"] for v in vs), 2),
            "descuentos": round(sum(v["descuento_monto"] for v in vs), 2),
            "total_boleteria": round(sum(v["total"] for v in b), 2), "total_web": round(sum(v["total"] for v in w), 2),
            "total": round(sum(v["total"] for v in vs), 2), "ocupacion_pct": ocup,
            "sugerencia": sugerencia(ocup, f["estado_visible"])})
    claves = ("ventas", "entradas", "subtotal", "descuentos", "total_boleteria", "total_web", "total")
    return {"filas": filas, "totales": {k: round(sum(r[k] for r in filas), 2) for k in claves}}


# =====================================================================
# Ventas no concretadas y devoluciones
# =====================================================================
def ventas_no_concretadas(desde=None, hasta=None, obra_id=None, funcion_id=None, canal=None, db_path=None) -> list[dict]:
    """Cantidad e importe de reservas pendientes, pagos rechazados/vencidos y ventas anuladas (información aparte)."""
    out = []
    for estado, detalle in ESTADOS_NO_CONCRETADOS.items():
        vs = ventas(desde, hasta, obra_id, funcion_id, canal, None, (estado,), db_path)
        out.append({"estado": estado, "detalle": detalle, "ventas": len(vs),
                    "monto": round(sum(v["total"] for v in vs), 2)})
    return out


def devoluciones(db_path=None) -> dict:
    """Devoluciones pendientes por funciones canceladas (ventas pagadas anuladas) y su total."""
    filas = programacion.devoluciones_pendientes(db_path)
    return {"filas": filas, "total": round(sum(f["total"] for f in filas), 2)}


# =====================================================================
# INFORME 2 – Ocupación por función (diario o semanal, según la fecha de la FUNCIÓN)
# =====================================================================
PRESETS_FUNCION = ["Hoy", "Mañana", "Próximos 7 días", "Últimos 7 días", "Próximos 30 días", "Todo"]


def rango_funciones(nombre: str, hoy=None):
    """(desde, hasta) sobre la fecha de la función; (None, None) para 'Todo'."""
    hoy = reglas._a_fecha(hoy) if hoy else date.today()
    return {"Hoy": (hoy, hoy), "Mañana": (hoy + timedelta(days=1),) * 2,
            "Próximos 7 días": (hoy, hoy + timedelta(days=6)), "Últimos 7 días": (hoy - timedelta(days=6), hoy),
            "Próximos 30 días": (hoy, hoy + timedelta(days=29))}.get(nombre, (None, None))


def ocupacion_por_funcion(desde=None, hasta=None, obra_id=None, funcion_id=None, incluir_canceladas=False,
                          ahora=None, db_path=None) -> dict:
    """Entradas vendidas, lugares disponibles y % de ocupación de cada función cuya FECHA está en el período.

    - Entradas vendidas = entradas de ventas pagadas (boletería + web). Las reservas web sin pagar se informan
      aparte (`reservadas`) y NO cuentan como vendidas, pero sí restan de los lugares disponibles.
    - Capacidad habilitada = platea + palco, o 0 si la sala está inhabilitada (no se puede vender).
    - La ASISTENCIA EFECTIVA no se puede informar: el sistema no registra el ingreso de los espectadores al teatro
      (haría falta un proceso de validación de entradas en la puerta). Se informan entradas vendidas, no asistentes.
    """
    por_tipo = consultar("SELECT id, planta, cantidad_asientos FROM tipo_ubicacion ORDER BY id", db_path=db_path)

    def contar(estado_venta):
        return {(r["funcion_id"], r["tipo_ubicacion_id"]): r["n"] for r in consultar("""
            SELECT e.funcion_id, e.tipo_ubicacion_id, COUNT(*) AS n FROM entrada e JOIN venta v ON v.id = e.venta_id
            WHERE v.estado = ? AND e.estado = 'valida' GROUP BY e.funcion_id, e.tipo_ubicacion_id""", (estado_venta,), db_path)}
    vendidas, reservadas = contar("pagada"), contar("pendiente_pago")

    filas = []
    for f in programacion.listar_funciones(desde, hasta, obra_id, ahora=ahora, db_path=db_path):
        if funcion_id and f["id"] != funcion_id:
            continue
        if f["estado_visible"] == "Cancelada" and not incluir_canceladas:
            continue
        habilitada = f["estado_visible"] != "Programada (sala inhabilitada)"
        ubic = []
        for t in por_tipo:
            cap = t["cantidad_asientos"] if habilitada else 0
            v, r = vendidas.get((f["id"], t["id"]), 0), reservadas.get((f["id"], t["id"]), 0)
            ubic.append({"planta": t["planta"], "capacidad": cap, "vendidas": v, "reservadas": r,
                         "disponibles": max(cap - v - r, 0)})
        cap_total, v_total = sum(u["capacidad"] for u in ubic), sum(u["vendidas"] for u in ubic)
        filas.append({
            "funcion_id": f["id"], "fecha": f["fecha"], "hora": f["hora"], "obra": f["obra"], "sala": f["sala"],
            "estado": f["estado_visible"], "capacidad_habilitada": cap_total, "entradas_vendidas": v_total,
            "reservadas": sum(u["reservadas"] for u in ubic), "disponibles": sum(u["disponibles"] for u in ubic),
            "ocupacion_pct": round(100 * v_total / cap_total, 1) if cap_total else None,
            "por_ubicacion": ubic, "asistencia_efectiva": None})
    cap, ven = sum(r["capacidad_habilitada"] for r in filas), sum(r["entradas_vendidas"] for r in filas)
    return {"filas": filas, "totales": {
        "funciones": len(filas), "capacidad_habilitada": cap, "entradas_vendidas": ven,
        "reservadas": sum(r["reservadas"] for r in filas), "disponibles": sum(r["disponibles"] for r in filas),
        "ocupacion_pct": round(100 * ven / cap, 1) if cap else None}}


# =====================================================================
# INFORME 3 – Estado de cuenta y cuotas de socios (mensual)
# =====================================================================
def meses_disponibles(cantidad: int = 12, hoy=None) -> list[str]:
    """Últimos `cantidad` períodos 'YYYY-MM' (el mes actual primero)."""
    hoy = reglas._a_fecha(hoy) if hoy else date.today()
    out, y, m = [], hoy.year, hoy.month
    for _ in range(cantidad):
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    return out


def estado_cuenta_socios(periodo: str = None, hoy=None, texto: str = None, solo_con_saldo: bool = False,
                         db_path=None) -> dict:
    """Informe mensual de socios: cuota correspondiente al mes, pagos del mes y saldo pendiente AL CIERRE del mes.

    - Cuota del período: Pagada (con pago hasta el fin del mes) / Adeudada / No corresponde (alta posterior o baja).
    - Cobrado en el mes: importe de las cuotas cuyo pago se registró durante el mes (incluye deuda de meses anteriores).
    - Saldo pendiente al cierre: cuotas adeudadas hasta el fin del mes (sin contar lo pagado después) x monto de cuota.
      Los datos salen de `socio`, `cuota` y `recibo`, es decir, de los procesos de gestión de socios y pagos.
    """
    hoy = reglas._a_fecha(hoy) if hoy else date.today()
    periodo = periodo or f"{hoy.year:04d}-{hoy.month:02d}"
    anio, mes = int(periodo[:4]), int(periodo[5:7])
    fin = date(anio, mes, calendar.monthrange(anio, mes)[1])
    monto_cuota = reglas.monto_cuota(db_path)
    filas = []
    for s in consultar("SELECT * FROM socio ORDER BY apellido, nombre", db_path=db_path):
        if texto and texto.strip().lower() not in f"{s['nro_documento']} {s['apellido']} {s['nombre']}".lower():
            continue
        pagos = consultar("SELECT periodo, monto, fecha_pago, recibo_id FROM cuota WHERE socio_id = ? AND estado = 'pagada'",
                          (s["id"],), db_path)
        pagadas_al_cierre = {c["periodo"] for c in pagos if c["fecha_pago"] and c["fecha_pago"] <= fin.isoformat()}
        activo = s["estado"] == "activo"
        adeudadas = [p for p in reglas._periodos_entre(reglas._a_fecha(s["fecha_alta"]), fin)
                     if p not in pagadas_al_cierre] if activo else []
        del_periodo = next((c for c in pagos if c["periodo"] == periodo), None)
        if periodo in pagadas_al_cierre:
            estado_cuota, monto = "Pagada", del_periodo["monto"]
        elif activo and s["fecha_alta"][:7] <= periodo:
            estado_cuota, monto = "Adeudada", monto_cuota
        else:
            estado_cuota, monto = "No corresponde", 0.0
        cobrado = sum(c["monto"] for c in pagos if c["fecha_pago"] and c["fecha_pago"][:7] == periodo)
        saldo = round(len(adeudadas) * monto_cuota, 2)
        if solo_con_saldo and not saldo:
            continue
        filas.append({"socio_id": s["id"], "documento": f"{s['tipo_documento']} {s['nro_documento']}",
                      "apellido": s["apellido"], "nombre": s["nombre"], "estado": s["estado"], "alta": s["fecha_alta"],
                      "cuota_periodo": estado_cuota, "monto_cuota": monto, "cobrado_en_mes": round(cobrado, 2),
                      "cuotas_adeudadas": len(adeudadas), "saldo_pendiente": saldo,
                      "condicion": "Baja" if not activo else ("Con deuda" if saldo else "Al día")})
    corresponden = [f for f in filas if f["cuota_periodo"] != "No corresponde"]
    activos = [f for f in filas if f["estado"] == "activo"]
    con_deuda = [f for f in activos if f["saldo_pendiente"]]
    return {"periodo": periodo, "filas": filas, "totales": {
        "socios": len(filas), "activos": len(activos),
        "cuotas_correspondientes": len(corresponden), "importe_correspondiente": round(sum(f["monto_cuota"] for f in corresponden), 2),
        "cuotas_pagadas": sum(f["cuota_periodo"] == "Pagada" for f in filas),
        "cobrado_en_mes": round(sum(f["cobrado_en_mes"] for f in filas), 2),
        "saldo_pendiente": round(sum(f["saldo_pendiente"] for f in filas), 2),
        "socios_con_deuda": len(con_deuda),
        "morosidad_pct": round(100 * len(con_deuda) / len(activos), 1) if activos else 0.0}}
