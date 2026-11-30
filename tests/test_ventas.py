"""Pruebas de ventas:  python -m unittest tests.test_ventas -v"""
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from core import programacion, reglas, socios, ventas as V
from core.db import consultar, consultar_uno, ejecutar
from core.seed import inicializar_bd


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db = Path(self._tmp.name) / "t.db"
        inicializar_bd(self.db)
        self.platea = consultar_uno("SELECT id FROM tipo_ubicacion WHERE planta LIKE 'Platea%'", db_path=self.db)["id"]
        self.palco = consultar_uno("SELECT id FROM tipo_ubicacion WHERE planta LIKE 'Palco%'", db_path=self.db)["id"]
        self.boletero = consultar_uno("SELECT id FROM usuario_sistema WHERE rol='boletero'", db_path=self.db)["id"]
        self.rock = self.funcion("Rock en Escena")        # platea 12000, palco 8000, sin promoción
        self.noches = self.funcion("Noches de Verano")    # platea 9000, palco 6000, promo 15%

    def tearDown(self):
        self._tmp.cleanup()

    def funcion(self, obra):
        return consultar_uno("""SELECT f.id FROM funcion f JOIN obra o ON o.id=f.obra_id
                                WHERE o.nombre=? AND f.estado='programada' ORDER BY f.fecha, f.hora""", (obra,), self.db)["id"]

    def socio(self, doc):
        return reglas.buscar_socio(doc, db_path=self.db)["id"]

    def vender(self, funcion, cant=None, socio_id=None, forma="Efectivo", doc="40111222"):
        return V.registrar_venta_boleteria(funcion, cant or {self.platea: 2}, forma, self.boletero, doc,
                                           socio_id, db_path=self.db)

    def n_ventas(self):
        return consultar_uno("SELECT COUNT(*) n FROM venta", db_path=self.db)["n"]


class TestVentaBoleteria(Base):
    def test_venta_sin_descuento(self):
        r, err = self.vender(self.rock, {self.platea: 2, self.palco: 1})
        self.assertEqual(err, [])
        self.assertEqual((r["subtotal"], r["descuento_monto"], r["total"], r["estado"]), (32000, 0, 32000, "pagada"))
        self.assertEqual([e["asiento"] for e in r["entradas"]], [1, 2, 1])                  # platea 1,2 y palco 1
        self.assertEqual([e["codigo"] for e in r["entradas"]], [f"CP{r['venta_id']:06d}-0{i}" for i in (1, 2, 3)])
        v = V.obtener_venta(r["venta_id"], self.db)
        self.assertEqual((v["canal"], v["socio_id"], v["cliente_documento"], v["usuario_sistema_id"]),
                         ("boleteria", None, "40111222", self.boletero))
        self.assertEqual(sum(e["precio"] for e in v["entradas"]), v["subtotal"])
        libres = {d["planta"]: d["libres"] for d in reglas.disponibilidad_funcion(self.rock, self.db)}
        self.assertEqual((libres["Platea baja"], libres["Palco"]), (348, 249))

    def test_documento_se_normaliza(self):
        r, _ = self.vender(self.rock, doc="40.111.222")
        self.assertEqual(V.obtener_venta(r["venta_id"], self.db)["cliente_documento"], "40111222")

    def test_las_ventas_siguientes_no_repiten_asientos(self):
        a, _ = self.vender(self.rock, {self.platea: 3})
        b, _ = self.vender(self.rock, {self.platea: 3})
        asientos = [e["asiento"] for e in a["entradas"] + b["entradas"]]
        self.assertEqual(sorted(asientos), [1, 2, 3, 4, 5, 6])

    def test_socio_al_dia_30_por_ciento(self):
        garcia = self.socio("30111222")
        r, err = self.vender(self.rock, {self.platea: 2, self.palco: 1}, garcia)
        self.assertEqual((r["descuento_pct"], r["descuento_monto"], r["total"], r["motivo_descuento"]),
                         (30, 9600, 22400, "Socio al día"))
        self.assertEqual(V.obtener_venta(r["venta_id"], self.db)["socio_id"], garcia)

    def test_socio_con_deuda_no_recibe_30(self):
        perez = self.socio("28999888")                                          # debe 3 cuotas
        r, _ = self.vender(self.rock, socio_id=perez)
        self.assertEqual((r["descuento_pct"], r["total"]), (0, 24000))
        self.assertIsNone(V.obtener_venta(r["venta_id"], self.db)["socio_id"])  # no se aplicó beneficio de socio

    def test_promocion_y_socio_no_se_suman(self):
        r, _ = self.vender(self.noches, socio_id=None)                           # promo 15%
        self.assertEqual((r["descuento_pct"], r["motivo_descuento"]), (15, "Promoción: Promo Verano Comedia"))
        r, _ = self.vender(self.noches, socio_id=self.socio("30111222"))        # socio 30 > promo 15 -> 30, no 45
        self.assertEqual((r["descuento_pct"], r["motivo_descuento"]), (30, "Socio al día"))
        r, _ = self.vender(self.noches, socio_id=self.socio("28999888"))        # socio con deuda: igual recibe la promo
        self.assertEqual(r["descuento_pct"], 15)
        self.assertIsNone(V.obtener_venta(r["venta_id"], self.db)["socio_id"])

    def test_pagar_la_deuda_habilita_el_descuento_al_instante(self):
        perez = self.socio("28999888")
        antes, _ = self.vender(self.rock, {self.platea: 1}, perez)
        socios.cobrar_deuda_total(perez, db_path=self.db)
        despues, _ = self.vender(self.rock, {self.platea: 1}, perez)
        self.assertEqual((antes["descuento_pct"], despues["descuento_pct"]), (0, 30))   # sin estado desactualizado

    def test_validaciones(self):
        cancelada = consultar_uno("SELECT id FROM funcion WHERE estado='cancelada'", db_path=self.db)["id"]
        finalizada = consultar_uno("SELECT id FROM funcion WHERE estado='finalizada'", db_path=self.db)["id"]
        sala5 = consultar_uno("SELECT id FROM sala WHERE numero=5", db_path=self.db)["id"]
        obra = consultar_uno("SELECT id FROM obra LIMIT 1", db_path=self.db)["id"]
        en_sala5 = ejecutar("""INSERT INTO funcion (obra_id,sala_id,fecha,hora,precio_platea,precio_palco)
                               VALUES (?,?,?,'18:00',1,1)""", (obra, sala5, (datetime.now() + timedelta(days=3)).date().isoformat()), self.db)
        n = self.n_ventas()
        casos = {
            "cancelada": self.vender(cancelada), "finalizada": self.vender(finalizada), "sala inhabilitada": self.vender(en_sala5),
            "inexistente": self.vender(9999), "cantidad 0": self.vender(self.rock, {self.platea: 0}),
            "cantidad 11": self.vender(self.rock, {self.platea: 11}), "tipo inexistente": self.vender(self.rock, {999: 1}),
            "forma de pago": self.vender(self.rock, forma="Bitcoin"), "sin documento": self.vender(self.rock, doc="  "), "documento corto": self.vender(self.rock, doc="123"),
        }
        for nombre, (r, err) in casos.items():
            self.assertIsNone(r, nombre)
            self.assertTrue(err, nombre)
        self.assertEqual(self.n_ventas(), n)                                      # nada quedó a medio guardar

    def test_sin_lugares_suficientes(self):
        vid = ejecutar("""INSERT INTO venta (fecha_hora,canal,funcion_id,subtotal,total,forma_pago)
                          VALUES ('2026-01-01 10:00:00','boleteria',?,0,0,'Efectivo')""", (self.rock,), self.db)
        for n in range(1, 349):                                                    # quedan 2 lugares en platea
            ejecutar("""INSERT INTO entrada (venta_id,funcion_id,tipo_ubicacion_id,numero_asiento,precio,codigo)
                        VALUES (?,?,?,?,0,?)""", (vid, self.rock, self.platea, n, f"X{n}"), self.db)
        r, err = self.vender(self.rock, {self.platea: 3})
        self.assertIsNone(r)
        self.assertIn("No hay 3 lugar(es)", err[0])
        r, err = self.vender(self.rock, {self.platea: 2})
        self.assertEqual([e["asiento"] for e in r["entradas"]], [349, 350])

    def test_si_otro_canal_ocupa_el_asiento_se_reintenta(self):
        reales = reglas.proponer_asientos
        llamadas = []

        def propuesta(funcion_id, tipo_id, n, db_path=None):
            llamadas.append(1)
            if len(llamadas) == 1:                  # primera propuesta: queda desactualizada (alguien ocupó el 1 y 2)
                self.vender(self.rock, {self.platea: 2})
                return [1, 2]
            return reales(funcion_id, tipo_id, n, db_path)

        with patch("core.ventas.reglas.proponer_asientos", side_effect=propuesta):
            r, err = self.vender(self.rock, {self.platea: 2})
        self.assertEqual(err, [])
        self.assertEqual([e["asiento"] for e in r["entradas"]], [3, 4])
        self.assertEqual(self.n_ventas(), 25 + 2)                                  # sin ventas huérfanas del intento fallido
        self.assertEqual(consultar_uno("SELECT COUNT(*) n FROM entrada WHERE venta_id NOT IN (SELECT id FROM venta)", db_path=self.db)["n"], 0)


class TestVentaConAsientosElegidos(Base):
    """Base de la venta web (Parte 8): asientos concretos y venta pendiente de pago."""

    def test_asientos_elegidos_y_pendiente_de_pago(self):
        r, err = V.crear_venta("web", self.rock, "Plataforma externa", asientos=[(self.platea, 10), (self.palco, 5)],
                               usuario_web_id=1, estado="pendiente_pago", db_path=self.db)
        self.assertEqual(err, [])
        self.assertEqual((r["estado"], r["total"]), ("pendiente_pago", 20000))
        self.assertTrue(reglas.validar_asientos(self.rock, [(self.platea, 10)], self.db))   # los asientos quedan retenidos

    def test_asiento_ocupado_se_rechaza(self):
        V.crear_venta("web", self.rock, "Plataforma externa", asientos=[(self.platea, 7)], usuario_web_id=1, db_path=self.db)
        r, err = V.crear_venta("web", self.rock, "Plataforma externa", asientos=[(self.platea, 7)], usuario_web_id=1, db_path=self.db)
        self.assertIsNone(r)
        self.assertIn("ocupado", err[0])

    def test_argumentos_exclusivos(self):
        with self.assertRaises(ValueError):
            V.crear_venta("web", self.rock, "x", db_path=self.db)


class TestTicketsYConsultas(Base):
    def test_texto_tickets(self):
        r, _ = self.vender(self.rock, {self.platea: 1, self.palco: 1}, self.socio("30111222"))
        txt = V.texto_tickets(r["venta_id"], self.db)
        for esperado in ("Rock en Escena", "Sala 3", "Platea baja · Asiento 1", "Palco · Asiento 1", r["entradas"][0]["codigo"],
                         "Descuento 30% (Socio al día)", "TOTAL: $14.000", "Efectivo"):
            self.assertIn(esperado, txt)
        self.assertEqual(txt.count("ENTRADA CP"), 2)
        self.assertIsNone(V.texto_tickets(9999, self.db))

    def test_ventas_recientes(self):
        r, _ = self.vender(self.rock)
        filas = V.ventas_recientes(5, db_path=self.db)
        self.assertEqual(filas[0]["id"], r["venta_id"])
        self.assertEqual(len(filas), 5)
        self.assertTrue(all(f["canal"] == "web" for f in V.ventas_recientes(50, "web", self.db)))

    def test_integridad_de_totales_tras_varias_ventas(self):
        self.vender(self.rock, {self.platea: 2, self.palco: 2}, self.socio("30111222"))
        self.vender(self.noches, {self.palco: 3})
        malas = consultar("""SELECT v.id FROM venta v JOIN entrada e ON e.venta_id=v.id GROUP BY v.id
                             HAVING ABS(SUM(e.precio) - v.subtotal) > 0.01 OR ABS(v.subtotal - v.descuento_monto - v.total) > 0.01""",
                          db_path=self.db)
        self.assertEqual(malas, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
