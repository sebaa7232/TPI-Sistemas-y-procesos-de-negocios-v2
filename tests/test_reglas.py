"""Pruebas de las reglas de negocio. Ejecutar desde la carpeta del proyecto:

    python -m unittest tests.test_reglas -v

Usan una BD temporal con los datos demo; no tocan data/capaz.db.
"""
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

from core import reglas as R
from core.db import consultar, consultar_uno, ejecutar
from core.seed import inicializar_bd


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.db = Path(cls._tmp.name) / "test.db"
        inicializar_bd(cls.db)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    # --- helpers ---
    def socio(self, doc):
        return R.buscar_socio(doc, db_path=self.db)["id"]

    def funcion(self, obra, offset_dias=None, sala=None):
        sql = ("SELECT f.id FROM funcion f JOIN obra o ON o.id=f.obra_id JOIN sala s ON s.id=f.sala_id "
               "WHERE o.nombre = ? AND f.estado='programada'")
        return consultar_uno(sql + " ORDER BY f.fecha, f.hora", (obra,), self.db)["id"]

    def tipo(self, planta):
        return consultar_uno("SELECT id FROM tipo_ubicacion WHERE planta LIKE ?", (planta + "%",), self.db)["id"]


class TestEdad(Base):
    def test_edad_y_mayoria(self):
        self.assertEqual(R.calcular_edad("2000-05-10", date(2026, 5, 9)), 25)
        self.assertEqual(R.calcular_edad("2000-05-10", date(2026, 5, 10)), 26)
        self.assertFalse(R.es_mayor_de_edad("2010-01-01", date(2026, 10, 28), self.db))
        self.assertTrue(R.es_mayor_de_edad("2008-10-28", date(2026, 10, 28), self.db))   # cumple 18 hoy
        self.assertFalse(R.es_mayor_de_edad("2008-10-29", date(2026, 10, 28), self.db))  # cumple 18 mañana


class TestSocios(Base):
    def test_estados(self):
        casos = {"30111222": (0, True, False), "35888999": (0, True, False), "32777666": (1, False, False),
                 "28999888": (3, False, True), "27123456": (4, False, True)}
        for doc, (n, al_dia, mas_uno) in casos.items():
            e = R.estado_socio(self.socio(doc), db_path=self.db)
            self.assertEqual(e["cuotas_adeudadas"], n, doc)
            self.assertEqual(e["al_dia"], al_dia, doc)
            self.assertEqual(e["debe_mas_de_un_periodo"], mas_uno, doc)
            self.assertEqual(e["deuda_total"], n * 5000.0, doc)

    def test_socio_inexistente(self):
        self.assertFalse(R.estado_socio_por_documento("99999999", db_path=self.db)["existe"])

    def test_el_estado_se_actualiza_al_pagar(self):
        sid = self.socio("32777666")  # debe 1 cuota
        per = R.periodos_adeudados(sid, db_path=self.db)[0]
        ejecutar("UPDATE cuota SET estado='pagada' WHERE socio_id=? AND periodo=?", (sid, per), self.db)
        self.assertTrue(R.estado_socio(sid, db_path=self.db)["al_dia"])   # sin caché: se ve al instante
        ejecutar("UPDATE cuota SET estado='pendiente' WHERE socio_id=? AND periodo=?", (sid, per), self.db)

    def test_pasa_el_tiempo_aparece_deuda_nueva(self):
        sid = self.socio("30111222")  # al día hoy
        en_dos_meses = date.today() + timedelta(days=62)
        self.assertGreaterEqual(R.estado_socio(sid, en_dos_meses, self.db)["cuotas_adeudadas"], 1)

    def test_socio_de_baja_no_tiene_beneficio(self):
        sid = self.socio("35888999")
        ejecutar("UPDATE socio SET estado='baja' WHERE id=?", (sid,), self.db)
        self.assertFalse(R.estado_socio(sid, db_path=self.db)["al_dia"])
        ejecutar("UPDATE socio SET estado='activo' WHERE id=?", (sid,), self.db)


class TestDescuentos(Base):
    def test_combinaciones(self):
        noches, rock = self.funcion("Noches de Verano"), self.funcion("Rock en Escena")
        garcia, perez = self.socio("30111222"), self.socio("28999888")
        d = lambda f, s=None: R.calcular_descuento(f, s, db_path=self.db)
        self.assertEqual(d(rock)["porcentaje"], 0)                               # sin socio ni promo
        self.assertEqual(d(rock, garcia)["porcentaje"], 30)                      # socio al día
        self.assertEqual(d(rock, perez)["porcentaje"], 0)                        # socio con deuda: sin beneficio
        self.assertEqual(d(noches)["porcentaje"], 15)                            # solo promo vigente
        self.assertEqual(d(noches, perez)["porcentaje"], 15)                     # con deuda igual recibe la promo
        self.assertEqual(d(noches, garcia)["porcentaje"], 30)                    # mayor entre 30 y 15 (no suma)
        self.assertEqual(d(noches, garcia)["origen"], "socio")

    def test_promocion_vencida_no_aplica(self):
        self.assertNotIn("vencida", " ".join(p["descripcion"] for p in
                         R.promociones_vigentes(self.funcion("Rock en Escena"), db_path=self.db)))

    def test_promocion_mayor_que_socio_gana(self):
        rock = self.funcion("Rock en Escena")
        pid = ejecutar("""INSERT INTO promocion (descripcion,porcentaje,fecha_desde,fecha_hasta,funcion_id)
                          VALUES ('Flash 40',40,?,?,?)""",
                       ((date.today() - timedelta(days=1)).isoformat(),
                        (date.today() + timedelta(days=1)).isoformat(), rock), self.db)
        d = R.calcular_descuento(rock, self.socio("30111222"), db_path=self.db)
        self.assertEqual((d["porcentaje"], d["origen"]), (40, "promocion"))
        ejecutar("DELETE FROM promocion WHERE id=?", (pid,), self.db)


class TestImporte(Base):
    def test_importe_con_y_sin_descuento(self):
        rock, platea, palco = self.funcion("Rock en Escena"), self.tipo("Platea"), self.tipo("Palco")
        cant = {platea: 2, palco: 1}  # 2*12000 + 1*8000 = 32000
        sin = R.calcular_importe(rock, cant, db_path=self.db)
        self.assertEqual((sin["subtotal"], sin["descuento_monto"], sin["total"]), (32000, 0, 32000))
        con = R.calcular_importe(rock, cant, self.socio("30111222"), db_path=self.db)
        self.assertEqual((con["descuento_pct"], con["descuento_monto"], con["total"]), (30, 9600, 22400))
        self.assertEqual(con["motivo_descuento"], "Socio al día")
        self.assertEqual(con["cantidad_entradas"], 3)

    def test_contar_por_tipo_y_cantidad(self):
        self.assertEqual(R.contar_por_tipo([(1, 5), (1, 6), (2, 1)]), {1: 2, 2: 1})
        self.assertTrue(R.validar_cantidad_entradas(0))
        self.assertTrue(R.validar_cantidad_entradas(11))
        self.assertEqual(R.validar_cantidad_entradas(4), [])


class TestAsientos(Base):
    def test_validaciones(self):
        f, pl = self.funcion("La Cena de los Tontos"), self.tipo("Platea")
        self.assertEqual(R.validar_asientos(f, [(pl, 1), (pl, 2)], self.db), [])
        self.assertTrue(R.validar_asientos(f, [(pl, 351)], self.db))       # no existe
        self.assertTrue(R.validar_asientos(f, [(pl, 0)], self.db))         # no existe
        self.assertTrue(R.validar_asientos(f, [(pl, 5), (pl, 5)], self.db))  # repetido

    def test_ocupado_y_propuesta(self):
        f, pl = self.funcion("Mundo Mágico"), self.tipo("Platea")
        vid = ejecutar("""INSERT INTO venta (fecha_hora,canal,funcion_id,subtotal,total,forma_pago)
                          VALUES (?, 'boleteria', ?, 0, 0, 'Efectivo')""", (datetime.now().isoformat(" "), f), self.db)
        for n in (1, 2, 3, 6):
            ejecutar("""INSERT INTO entrada (venta_id,funcion_id,tipo_ubicacion_id,numero_asiento,precio,codigo)
                        VALUES (?,?,?,?,0,?)""", (vid, f, pl, n, f"T-{n}"), self.db)
        self.assertTrue(R.validar_asientos(f, [(pl, 2)], self.db))                    # ocupado
        self.assertEqual(R.proponer_asientos(f, pl, 2, self.db), [4, 5])              # consecutivos libres
        self.assertEqual(R.proponer_asientos(f, pl, 4, self.db), [7, 8, 9, 10])       # salta el hueco corto
        disp = {d["planta"]: d for d in R.disponibilidad_funcion(f, self.db)}
        self.assertEqual(disp["Platea baja"]["libres"], 346)
        self.assertEqual(disp["Palco"]["libres"], 250)

    def test_sin_lugar_suficiente(self):
        f, pl = self.funcion("Mundo Mágico"), self.tipo("Platea")
        self.assertEqual(R.proponer_asientos(f, pl, 9999, self.db), [])


class TestSalasYFunciones(Base):
    def setUp(self):
        self.manana = (date.today() + timedelta(days=1)).isoformat()

    def sala(self, n):
        return consultar_uno("SELECT id FROM sala WHERE numero=?", (n,), self.db)["id"]

    def test_programacion(self):
        v = lambda s, fecha, hora, excl=None: R.validar_programacion(self.sala(s), fecha, hora, excl, db_path=self.db)
        self.assertEqual(v(1, self.manana, "15:00"), [])                              # libre
        self.assertTrue(any("inhabilitada" in e for e in v(5, self.manana, "15:00")))  # sala 5
        self.assertTrue(any("ya tiene" in e for e in v(1, self.manana, "21:00")))     # choque con f1
        f1 = self.funcion("Noches de Verano")
        self.assertEqual(v(1, self.manana, "21:00", f1), [])                          # reprogramar sobre sí misma
        self.assertTrue(v(1, "2020-01-01", "21:00"))                                  # pasada
        self.assertTrue(v(1, self.manana, "25:99"))                                   # hora inválida

    def test_funcion_cancelada_libera_horario(self):
        canc = consultar_uno("SELECT sala_id, fecha, hora FROM funcion WHERE estado='cancelada'", db_path=self.db)
        self.assertEqual(R.validar_programacion(canc["sala_id"], canc["fecha"], canc["hora"], db_path=self.db), [])

    def test_funcion_vendible(self):
        ok, _ = R.funcion_vendible(self.funcion("Noches de Verano"), db_path=self.db)
        self.assertTrue(ok)
        pasada = consultar_uno("SELECT id FROM funcion WHERE estado='finalizada'", db_path=self.db)["id"]
        self.assertFalse(R.funcion_vendible(pasada, db_path=self.db)[0])
        canc = consultar_uno("SELECT id FROM funcion WHERE estado='cancelada'", db_path=self.db)["id"]
        self.assertFalse(R.funcion_vendible(canc, db_path=self.db)[0])
        # función en sala inhabilitada
        obra = consultar_uno("SELECT id FROM obra LIMIT 1", db_path=self.db)["id"]
        fid = ejecutar("""INSERT INTO funcion (obra_id,sala_id,fecha,hora,precio_platea,precio_palco)
                          VALUES (?,?,?,'18:00',1,1)""", (obra, self.sala(5), self.manana), self.db)
        ok, motivo = R.funcion_vendible(fid, db_path=self.db)
        self.assertFalse(ok)
        self.assertIn("inhabilitada", motivo)
        self.assertEqual([f["id"] for f in R.funciones_afectadas_por_sala(self.sala(5), db_path=self.db)], [fid])
        ejecutar("DELETE FROM funcion WHERE id=?", (fid,), self.db)

    def test_cartelera_vendible(self):
        cart = R.cartelera_vendible(db_path=self.db)
        self.assertEqual(len(cart), 7)  # 7 programadas futuras; ni pasadas ni cancelada
        self.assertTrue(all(c["libres"] > 0 for c in cart))


if __name__ == "__main__":
    unittest.main(verbosity=2)
