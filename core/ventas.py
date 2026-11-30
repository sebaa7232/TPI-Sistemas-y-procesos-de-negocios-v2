"""Ventas de entradas (Parte 7): registra la venta y sus entradas en UNA transacción y emite los tickets.

`crear_venta` es la función central y sirve para los DOS canales:
  - Boletería: el sistema asigna los asientos (`cantidades`), la venta nace 'pagada'.
  - Web (Parte 8): el usuario elige asientos concretos (`asientos`) y la venta nace 'pendiente_pago'
    hasta que la plataforma externa confirma o rechaza el pago.
Descuentos, precios y disponibilidad salen SIEMPRE de core/reglas.py, y se recalculan en el instante de
registrar la venta (nunca se confía en lo que mostró la pantalla antes). Eso evita las inconsistencias
entre canales y el "estado de socio desactualizado" del caso.
No depende de Streamlit.
"""
import re
import sqlite3
from datetime import datetime, timedelta

from core import reglas
from core.db import conexion, consultar, consultar_uno

FORMAS_PAGO = ["Efectivo", "Débito", "Crédito", "Transferencia"]
CANALES = ("boleteria", "web")
INTENTOS_ASIGNACION = 3
RESERVA_MINUTOS = 10   # tiempo que una compra web retiene los asientos esperando el pago


def _plata(x) -> str:
    return f"${x:,.0f}".replace(",", ".")


def crear_venta(canal: str, funcion_id: int, forma_pago: str, *, cantidades: dict = None, asientos: list = None,
                socio_id=None, usuario_sistema_id=None, usuario_web_id=None, cliente_documento=None,
                estado: str = "pagada", hoy=None, ahora=None, db_path=None):
    """Registra una venta con sus entradas. Devuelve (resultado | None, errores).

    - `cantidades` = {tipo_ubicacion_id: cantidad}  -> el sistema asigna los asientos.
    - `asientos`   = [(tipo_ubicacion_id, numero), ...] -> asientos elegidos por el cliente.
    - `socio_id`: socio identificado. Solo se GUARDA en la venta si realmente se le aplicó el beneficio de
      socio (al día y mayor que cualquier promoción); si no, el descuento es el de la promoción o ninguno.
    Resultado: venta_id, subtotal, descuento_pct, descuento_monto, motivo_descuento, total, estado, entradas[].
    """
    if (cantidades is None) == (asientos is None):
        raise ValueError("Indicar `cantidades` o `asientos` (uno solo).")
    ahora = ahora or datetime.now()
    cant = dict(cantidades) if cantidades is not None else reglas.contar_por_tipo(asientos)
    cant = {t: n for t, n in cant.items() if n > 0}

    errores = []
    if canal not in CANALES:
        errores.append("Canal de venta inválido.")
    if estado not in ("pagada", "pendiente_pago"):
        errores.append("Estado de venta inválido.")
    if forma_pago not in FORMAS_PAGO and canal == "boleteria":
        errores.append("Elegí una forma de pago válida.")
    ok, motivo = reglas.funcion_vendible(funcion_id, ahora, db_path)
    if not ok:
        errores.append(motivo)
    errores += reglas.validar_cantidad_entradas(sum(cant.values()))
    for tipo_id in cant:
        if reglas.capacidad_tipo(tipo_id, db_path) == 0:
            errores.append(f"Tipo de ubicación inexistente ({tipo_id}).")
    if asientos is not None and not errores:
        errores += reglas.validar_asientos(funcion_id, asientos, db_path)
    if errores:
        return None, errores

    # Importe y descuento: se calculan AHORA, con el estado de socio de este instante.
    imp = reglas.calcular_importe(funcion_id, cant, socio_id, hoy, db_path)
    precios = {i["tipo_ubicacion_id"]: i["precio_unitario"] for i in imp["items"]}
    socio_guardado = socio_id if imp["origen_descuento"] == "socio" else None

    for _ in range(INTENTOS_ASIGNACION):
        if asientos is not None:
            lista = list(asientos)
        else:
            lista = []
            for tipo_id, n in cant.items():
                propuesta = reglas.proponer_asientos(funcion_id, tipo_id, n, db_path)
                if not propuesta:
                    planta = consultar_uno("SELECT planta FROM tipo_ubicacion WHERE id = ?", (tipo_id,), db_path)["planta"]
                    return None, [f"No hay {n} lugar(es) disponible(s) en {planta}."]
                lista += [(tipo_id, a) for a in propuesta]
        try:
            with conexion(db_path) as conn:
                venta_id = conn.execute("""
                    INSERT INTO venta (fecha_hora, canal, funcion_id, socio_id, usuario_web_id, usuario_sistema_id,
                                       cliente_documento, subtotal, descuento_pct, descuento_monto, motivo_descuento,
                                       total, forma_pago, estado)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (ahora.strftime("%Y-%m-%d %H:%M:%S"), canal, funcion_id, socio_guardado, usuario_web_id,
                     usuario_sistema_id, cliente_documento, imp["subtotal"], imp["descuento_pct"],
                     imp["descuento_monto"], imp["motivo_descuento"], imp["total"], forma_pago, estado)).lastrowid
                entradas = []
                for i, (tipo_id, nro) in enumerate(lista, 1):
                    codigo = f"CP{venta_id:06d}-{i:02d}"
                    conn.execute("""INSERT INTO entrada (venta_id, funcion_id, tipo_ubicacion_id, numero_asiento, precio, codigo)
                                    VALUES (?, ?, ?, ?, ?, ?)""", (venta_id, funcion_id, tipo_id, nro, precios[tipo_id], codigo))
                    entradas.append({"codigo": codigo, "tipo_ubicacion_id": tipo_id, "asiento": nro, "precio": precios[tipo_id]})
            return {"venta_id": venta_id, "subtotal": imp["subtotal"], "descuento_pct": imp["descuento_pct"],
                    "descuento_monto": imp["descuento_monto"], "motivo_descuento": imp["motivo_descuento"],
                    "total": imp["total"], "estado": estado, "entradas": entradas}, []
        except sqlite3.IntegrityError:
            # Otro canal ocupó un asiento justo antes (el índice único lo impide). Se deshizo todo.
            if asientos is not None:
                return None, ["Alguno de los asientos elegidos se acaba de ocupar. Elegí otros e intentá de nuevo."]
    return None, ["No se pudo asignar asientos (la función se está llenando). Intentá de nuevo."]


def registrar_venta_boleteria(funcion_id: int, cantidades: dict, forma_pago: str, usuario_sistema_id: int,
                              cliente_documento: str, socio_id=None, hoy=None, ahora=None, db_path=None):
    """Venta presencial: el sistema asigna asientos y la venta queda pagada. -> (resultado | None, errores)"""
    doc = re.sub(r"[.\s]", "", cliente_documento or "")
    if not doc:
        return None, ["Ingresá el número de documento del cliente."]
    if not re.fullmatch(r"[A-Za-z0-9]{6,12}", doc):
        return None, ["Documento inválido: de 6 a 12 caracteres, sin puntos."]
    return crear_venta("boleteria", funcion_id, forma_pago, cantidades=cantidades, socio_id=socio_id,
                       usuario_sistema_id=usuario_sistema_id, cliente_documento=doc, hoy=hoy, ahora=ahora,
                       db_path=db_path)


# =====================================================================
# Consulta y tickets
# =====================================================================
def obtener_venta(venta_id: int, db_path=None):
    v = consultar_uno("""SELECT v.*, o.nombre AS obra, f.fecha, f.hora, s.numero AS sala
                         FROM venta v JOIN funcion f ON f.id = v.funcion_id JOIN obra o ON o.id = f.obra_id
                         JOIN sala s ON s.id = f.sala_id WHERE v.id = ?""", (venta_id,), db_path)
    if not v:
        return None
    v["entradas"] = consultar("""SELECT e.*, t.planta FROM entrada e JOIN tipo_ubicacion t ON t.id = e.tipo_ubicacion_id
                                 WHERE e.venta_id = ? ORDER BY e.id""", (venta_id,), db_path)
    return v


def texto_tickets(venta_id: int, db_path=None):
    """Entradas y detalle de cobro en texto plano (para mostrar, imprimir o 'enviar')."""
    v = obtener_venta(venta_id, db_path)
    if not v:
        return None
    fecha = datetime.fromisoformat(f"{v['fecha']}T{v['hora']}")
    canal = "Boletería" if v["canal"] == "boleteria" else "Web"
    bloques = []
    for e in v["entradas"]:
        bloques.append("\n".join([
            "=" * 42, f" CAPAZ S.A.       ENTRADA {e['codigo']}", f" Obra:      {v['obra']}",
            f" Función:   {fecha:%d/%m/%Y %H:%M} hs · Sala {v['sala']}",
            f" Ubicación: {e['planta']} · Asiento {e['numero_asiento']}", f" Precio:    {_plata(e['precio'])}",
            "=" * 42]))
    pie = [f"Venta N° {v['id']:06d} · {datetime.fromisoformat(v['fecha_hora']):%d/%m/%Y %H:%M} · {canal}",
           f"Subtotal: {_plata(v['subtotal'])}"]
    if v["descuento_monto"]:
        pie.append(f"Descuento {v['descuento_pct']:g}% ({v['motivo_descuento']}): -{_plata(v['descuento_monto'])}")
    pie += [f"TOTAL: {_plata(v['total'])} · {v['forma_pago']}"]
    return "\n".join(bloques + [""] + pie)


def ventas_recientes(limite: int = 20, canal: str = None, db_path=None) -> list[dict]:
    where, params = ("WHERE v.canal = ?", (canal,)) if canal else ("", ())
    return consultar(f"""
        SELECT v.id, v.fecha_hora, v.canal, o.nombre AS obra, f.fecha, f.hora, s.numero AS sala,
               (SELECT COUNT(*) FROM entrada e WHERE e.venta_id = v.id) AS entradas,
               v.descuento_pct, v.total, v.forma_pago, v.estado
        FROM venta v JOIN funcion f ON f.id = v.funcion_id JOIN obra o ON o.id = f.obra_id JOIN sala s ON s.id = f.sala_id
        {where} ORDER BY v.fecha_hora DESC, v.id DESC LIMIT ?""", params + (limite,), db_path)


# =====================================================================
# Venta web (Parte 8)
# =====================================================================
def expirar_ventas_pendientes(minutos: int = RESERVA_MINUTOS, ahora=None, db_path=None) -> int:
    """Libera las reservas web que no se pagaron a tiempo: venta -> 'rechazada', entradas -> 'anulada'.
    Devuelve cuántas ventas venció. Se llama al abrir la compra web y al iniciar/confirmar un pago."""
    limite = ((ahora or datetime.now()) - timedelta(minutes=minutos)).strftime("%Y-%m-%d %H:%M:%S")
    with conexion(db_path) as conn:
        conn.execute("""UPDATE entrada SET estado = 'anulada' WHERE estado = 'valida' AND venta_id IN (
                            SELECT id FROM venta WHERE canal = 'web' AND estado = 'pendiente_pago' AND fecha_hora <= ?)""",
                     (limite,))
        return conn.execute("""UPDATE venta SET estado = 'rechazada'
                               WHERE canal = 'web' AND estado = 'pendiente_pago' AND fecha_hora <= ?""", (limite,)).rowcount


def venta_pendiente_web(usuario_web_id: int, ahora=None, db_path=None):
    """Compra web del usuario esperando el pago (o None). Incluye `vence` (datetime)."""
    expirar_ventas_pendientes(ahora=ahora, db_path=db_path)
    v = consultar_uno("""SELECT id, fecha_hora FROM venta WHERE usuario_web_id = ? AND estado = 'pendiente_pago'
                         ORDER BY id DESC LIMIT 1""", (usuario_web_id,), db_path)
    if not v:
        return None
    venta = obtener_venta(v["id"], db_path)
    venta["vence"] = datetime.fromisoformat(v["fecha_hora"]) + timedelta(minutes=RESERVA_MINUTOS)
    return venta


def iniciar_compra_web(usuario_web_id: int, funcion_id: int, asientos: list, hoy=None, ahora=None, db_path=None):
    """Paso 1 de la compra web: valida al usuario y RESERVA los asientos elegidos (venta 'pendiente_pago').
    Solo aplican promociones (el usuario web no recibe descuento de socio, S64). -> (resultado | None, errores)"""
    ahora = ahora or datetime.now()
    u = consultar_uno("SELECT * FROM usuario_web WHERE id = ?", (usuario_web_id,), db_path)
    if not u:
        return None, ["El usuario no existe."]
    if not reglas.es_mayor_de_edad(u["fecha_nacimiento"], hoy, db_path):
        return None, [f"Solo pueden comprar personas mayores de {reglas.mayoria_edad(db_path)} años."]
    pendiente = venta_pendiente_web(usuario_web_id, ahora, db_path)
    if pendiente:
        return None, [f"Ya tenés una compra pendiente de pago (N° {pendiente['id']:06d}). Completá o cancelá ese pago primero."]
    return crear_venta("web", funcion_id, "Plataforma externa", asientos=asientos, usuario_web_id=usuario_web_id,
                       cliente_documento=u["nro_documento"], estado="pendiente_pago", hoy=hoy, ahora=ahora, db_path=db_path)


def confirmar_pago(venta_id: int, ahora=None, db_path=None):
    """La plataforma de pagos APROBÓ el pago: la venta pasa a 'pagada', las entradas ya existentes quedan
    emitidas y se registra el envío del ticket por correo (simulado). Todo en una transacción, por lo que el
    ticket nunca queda 'demorado' respecto del pago (problema del caso). -> (resultado | None, errores)"""
    ahora = ahora or datetime.now()
    expirar_ventas_pendientes(ahora=ahora, db_path=db_path)
    v = consultar_uno("""SELECT v.*, u.correo FROM venta v LEFT JOIN usuario_web u ON u.id = v.usuario_web_id
                         WHERE v.id = ?""", (venta_id,), db_path)
    if not v or v["canal"] != "web":
        return None, ["La compra web no existe."]
    if v["estado"] == "rechazada":
        return None, ["La reserva venció o fue rechazada: los asientos pueden haberse liberado. Hacé una nueva compra."]
    if v["estado"] != "pendiente_pago":
        return None, ["Esta compra no está pendiente de pago."]
    info = obtener_venta(venta_id, db_path)
    with conexion(db_path) as conn:
        conn.execute("UPDATE venta SET estado = 'pagada' WHERE id = ?", (venta_id,))
        conn.execute("""INSERT INTO envio_correo (venta_id, destinatario, asunto, fecha_hora) VALUES (?, ?, ?, ?)""",
                     (venta_id, v["correo"], f"Tus entradas para {info['obra']} – {info['fecha']} {info['hora']}",
                      ahora.strftime("%Y-%m-%d %H:%M:%S")))
    return {"venta_id": venta_id, "destinatario": v["correo"], "total": v["total"]}, []


def rechazar_pago(venta_id: int, db_path=None):
    """El pago fue rechazado o el cliente canceló: venta 'rechazada' y asientos liberados. -> (ok, errores)"""
    v = consultar_uno("SELECT canal, estado FROM venta WHERE id = ?", (venta_id,), db_path)
    if not v or v["canal"] != "web":
        return False, ["La compra web no existe."]
    if v["estado"] != "pendiente_pago":
        return False, ["Esta compra no está pendiente de pago."]
    with conexion(db_path) as conn:
        conn.execute("UPDATE entrada SET estado = 'anulada' WHERE venta_id = ? AND estado = 'valida'", (venta_id,))
        conn.execute("UPDATE venta SET estado = 'rechazada' WHERE id = ?", (venta_id,))
    return True, []


def ventas_web_usuario(usuario_web_id: int, db_path=None) -> list[dict]:
    """'Mis compras': todas las compras web del usuario, de la más nueva a la más vieja."""
    return consultar("""
        SELECT v.id, v.fecha_hora, o.nombre AS obra, f.fecha, f.hora, s.numero AS sala, v.total, v.estado,
               (SELECT COUNT(*) FROM entrada e WHERE e.venta_id = v.id) AS entradas
        FROM venta v JOIN funcion f ON f.id = v.funcion_id JOIN obra o ON o.id = f.obra_id JOIN sala s ON s.id = f.sala_id
        WHERE v.usuario_web_id = ? ORDER BY v.id DESC""", (usuario_web_id,), db_path)


def correos_de_venta(venta_id: int, db_path=None) -> list[dict]:
    return consultar("SELECT * FROM envio_correo WHERE venta_id = ? ORDER BY id", (venta_id,), db_path)
