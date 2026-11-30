"""Verifica que la BD demo esté bien armada y que las restricciones funcionen.
Uso: python verificar_bd.py   (usa una copia temporal, no toca data/capaz.db)
"""
import sqlite3
import tempfile
from pathlib import Path

from core.db import consultar, get_connection
from core.seed import inicializar_bd

ok = True


def chequear(desc, condicion):
    global ok
    ok &= bool(condicion)
    print(("  OK   " if condicion else "  FALLA") + " " + desc)


def debe_fallar(desc, conn, sql, params=()):
    try:
        conn.execute(sql, params)
        chequear(desc, False)
    except sqlite3.IntegrityError:
        chequear(desc, True)


with tempfile.TemporaryDirectory() as tmp:
    ruta = Path(tmp) / "test.db"
    inicializar_bd(ruta)
    conn = get_connection(ruta)

    print("Datos:")
    chequear("5 salas, una inhabilitada", consultar("SELECT COUNT(*) n FROM sala WHERE estado='inhabilitada'", db_path=ruta)[0]["n"] == 1)
    chequear("tipos de ubicación 350 + 250", sum(r["cantidad_asientos"] for r in consultar("SELECT * FROM tipo_ubicacion", db_path=ruta)) == 600)
    deudas = {r["apellido"]: r["n"] for r in consultar(
        "SELECT s.apellido, COUNT(c.id) n FROM socio s LEFT JOIN cuota c ON c.socio_id=s.id AND c.estado='pendiente' GROUP BY s.id", db_path=ruta)}
    chequear("socios: García 0, Sosa 0, Rodríguez 1, Pérez 3, López 4 cuotas impagas",
             deudas == {"García": 0, "Sosa": 0, "Rodríguez": 1, "Pérez": 3, "López": 4})
    desv = consultar("""SELECT v.id FROM venta v JOIN entrada e ON e.venta_id=v.id
                        GROUP BY v.id HAVING ABS(SUM(e.precio) - v.subtotal) > 0.01
                           OR ABS(v.subtotal - v.descuento_monto - v.total) > 0.01""", db_path=ruta)
    chequear("totales de ventas coherentes con sus entradas", not desv)

    print("Restricciones:")
    e = conn.execute("SELECT funcion_id, tipo_ubicacion_id, numero_asiento, venta_id FROM entrada LIMIT 1").fetchone()
    debe_fallar("no se puede vender dos veces el mismo asiento", conn,
                "INSERT INTO entrada (venta_id,funcion_id,tipo_ubicacion_id,numero_asiento,precio,codigo) VALUES (?,?,?,?,1,'X-1')",
                (e["venta_id"], e["funcion_id"], e["tipo_ubicacion_id"], e["numero_asiento"]))
    f = conn.execute("SELECT * FROM funcion WHERE estado='programada' LIMIT 1").fetchone()
    debe_fallar("no se pueden superponer dos funciones en la misma sala y horario", conn,
                "INSERT INTO funcion (obra_id,sala_id,fecha,hora,precio_platea,precio_palco) VALUES (?,?,?,?,1,1)",
                (f["obra_id"], f["sala_id"], f["fecha"], f["hora"]))
    debe_fallar("no se puede duplicar un socio (mismo documento)", conn,
                "INSERT INTO socio (tipo_documento,nro_documento,nombre,apellido,fecha_nacimiento,fecha_alta) VALUES ('DNI','30111222','X','Y','1990-01-01','2026-01-01')")
    debe_fallar("estado de sala inválido es rechazado", conn, "UPDATE sala SET estado='roto' WHERE id=1")
    conn.close()

print("\nRESULTADO:", "todo correcto" if ok else "HAY FALLAS")
raise SystemExit(0 if ok else 1)
