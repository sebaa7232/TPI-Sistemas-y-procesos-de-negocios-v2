"""Pruebas de programación de funciones:  python -m unittest tests.test_programacion -v"""
import tempfile
import unittest
from datetime import date, datetime, time, timedelta
from pathlib import Path

from core import abm, programacion as P, reglas
from core.db import consultar, consultar_uno, ejecutar
from core.seed import inicializar_bd


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db = Path(self._tmp.name) / "t.db"
        inicializar_bd(self.db)
        self.manana = date.today() + timedelta(days=1)
        self.pasado = date.today() + timedelta(days=20)

    def tearDown(self):
        self._tmp.cleanup()

    def sala(self, n):
        return consultar_uno("SELECT id FROM sala WHERE numero=?", (n,), self.db)["id"]

    def obra(self, nombre="Mundo Mágico"):
        return consultar_uno("SELECT id FROM obra WHERE nombre=?", (nombre,), self.db)["id"]

    def funcion(self, nombre="Noches de Verano"):
        return consultar_uno("""SELECT f.id FROM funcion f JOIN obra o ON o.id=f.obra_id
                                WHERE o.nombre=? AND f.estado='programada' ORDER BY f.fecha, f.hora""", (nombre,), self.db)["id"]

    def vender(self, funcion_id, asientos=(1, 2), total=18000.0, estado="pagada", canal="boleteria"):
        platea = consultar_uno("SELECT id FROM tipo_ubicacion WHERE planta LIKE 'Platea%'", db_path=self.db)["id"]
        vid = ejecutar("""INSERT INTO venta (fecha_hora,canal,funcion_id,subtotal,total,forma_pago,estado)
                          VALUES (?,?,?,?,?,'Efectivo',?)""", (datetime.now().isoformat(" "), canal, funcion_id, total, total, estado), self.db)
        for n in asientos:
            ejecutar("""INSERT INTO entrada (venta_id,funcion_id,tipo_ubicacion_id,numero_asiento,precio,codigo)
                        VALUES (?,?,?,?,9000,?)""", (vid, funcion_id, platea, n, f"V{vid}-{n}"), self.db)
        return vid


class TestProgramar(Base):
    def test_programar_ok_y_aparece_en_cartelera(self):
        fid, err = P.programar_funcion(self.obra(), self.sala(3), self.pasado, time(18, 30), 7000, 4500, db_path=self.db)
        self.assertEqual(err, [])
        f = P.obtener_funcion(fid, self.db)
        self.assertEqual((f["hora"], f["estado_visible"], f["libres"]), ("18:30", "Programada", 600))
        self.assertIn(fid, [c["id"] for c in reglas.cartelera_vendible(db_path=self.db)])   # se puede vender

    def test_errores_de_validacion(self):
        o = self.obra()
        casos = {
            "sala inhabilitada": (o, self.sala(5), self.manana, "18:00", 100, 100),
            "choque de horario": (o, self.sala(1), self.manana, "21:00", 100, 100),   # f1 ya está ahí
            "fecha pasada": (o, self.sala(1), date.today() - timedelta(days=1), "18:00", 100, 100),
            "hora inválida": (o, self.sala(1), self.manana, "99:99", 100, 100),
            "precio cero": (o, self.sala(1), self.manana, "16:00", 0, 100),
            "precio texto": (o, self.sala(1), self.manana, "16:00", "abc", 100),
            "obra inexistente": (9999, self.sala(1), self.manana, "16:00", 100, 100),
            "sin obra": (None, self.sala(1), self.manana, "16:00", 100, 100),
        }
        for nombre, args in casos.items():
            fid, err = P.programar_funcion(*args, db_path=self.db)
            self.assertIsNone(fid, nombre)
            self.assertTrue(err, nombre)

    def test_misma_obra_misma_hora_distinta_sala_es_valido(self):
        fid, err = P.programar_funcion(self.obra("Noches de Verano"), self.sala(3), self.manana, "21:00", 100, 100, db_path=self.db)
        self.assertEqual(err, [])


class TestReprogramar(Base):
    def test_cambiar_hora_sala_y_precio(self):
        f = self.funcion()
        ok, err, avisos = P.reprogramar_funcion(f, self.sala(3), self.manana, "19:00", 9500, 6500, db_path=self.db)
        self.assertEqual((ok, err, avisos), (True, [], []))
        n = P.obtener_funcion(f, self.db)
        self.assertEqual((n["sala"], n["hora"], n["precio_platea"]), (3, "19:00", 9500))

    def test_reprogramar_sobre_si_misma_y_choque_con_otra(self):
        f = self.funcion()
        orig = P.obtener_funcion(f, self.db)
        ok, _, _ = P.reprogramar_funcion(f, orig["sala_id"], orig["fecha"], orig["hora"], 8000, 5000, db_path=self.db)
        self.assertTrue(ok)                                     # mismo horario propio, solo cambia el precio
        otra = consultar_uno("SELECT * FROM funcion WHERE estado='programada' AND id<>? AND sala_id<>? LIMIT 1",
                             (f, orig["sala_id"]), self.db)
        ok, err, _ = P.reprogramar_funcion(f, otra["sala_id"], otra["fecha"], otra["hora"], 8000, 5000, db_path=self.db)
        self.assertFalse(ok)
        self.assertTrue(any("ya tiene" in e for e in err))

    def test_avisos_con_entradas_vendidas(self):
        f = self.funcion()
        self.vender(f)
        ok, _, avisos = P.reprogramar_funcion(f, self.sala(3), self.manana, "19:00", 9000, 6000, db_path=self.db)
        self.assertTrue(ok)
        self.assertEqual(len(avisos), 1)
        self.assertIn("avisar a los compradores", avisos[0])
        ok, _, avisos = P.reprogramar_funcion(f, self.sala(3), self.manana, "19:00", 10000, 6000, db_path=self.db)
        self.assertIn("conservan el precio", avisos[0])

    def test_no_se_modifica_cancelada_ni_finalizada_ni_inexistente(self):
        canc = consultar_uno("SELECT id FROM funcion WHERE estado='cancelada'", db_path=self.db)["id"]
        fin = consultar_uno("SELECT id FROM funcion WHERE estado='finalizada'", db_path=self.db)["id"]
        for fid in (canc, fin, 9999):
            ok, err, _ = P.reprogramar_funcion(fid, self.sala(1), self.pasado, "18:00", 1000, 1000, db_path=self.db)
            self.assertFalse(ok)
            self.assertTrue(err)


class TestCancelar(Base):
    def test_cancelar_con_ventas(self):
        f = self.funcion("Rock en Escena")
        v_pagada = self.vender(f, (1, 2), 24000.0)
        v_web_pend = self.vender(f, (3,), 12000.0, estado="pendiente_pago", canal="web")
        imp = P.impacto_cancelacion(f, self.db)
        self.assertEqual((imp["entradas_anuladas"], imp["ventas_afectadas"], imp["monto_a_devolver"]), (3, 2, 24000.0))
        ok, err, res = P.cancelar_funcion(f, db_path=self.db)
        self.assertEqual((ok, err), (True, []))
        self.assertEqual(res["monto_a_devolver"], 24000.0)
        self.assertEqual(P.obtener_funcion(f, self.db)["estado_visible"], "Cancelada")
        estados = {r["id"]: r["estado"] for r in consultar("SELECT id, estado FROM venta WHERE funcion_id=?", (f,), self.db)}
        self.assertEqual(estados, {v_pagada: "anulada", v_web_pend: "rechazada"})
        self.assertEqual(consultar_uno("SELECT COUNT(*) n FROM entrada WHERE funcion_id=? AND estado='valida'", (f,), self.db)["n"], 0)
        self.assertEqual([d["venta_id"] for d in P.devoluciones_pendientes(self.db)], [v_pagada])
        self.assertFalse(reglas.funcion_vendible(f, db_path=self.db)[0])

    def test_cancelar_libera_el_horario(self):
        f = self.funcion()
        info = P.obtener_funcion(f, self.db)
        P.cancelar_funcion(f, db_path=self.db)
        fid, err = P.programar_funcion(self.obra(), info["sala_id"], info["fecha"], info["hora"], 100, 100, db_path=self.db)
        self.assertEqual(err, [])

    def test_no_se_cancela_dos_veces_ni_finalizada(self):
        f = self.funcion()
        self.assertTrue(P.cancelar_funcion(f, db_path=self.db)[0])
        ok, err, _ = P.cancelar_funcion(f, db_path=self.db)
        self.assertFalse(ok)
        self.assertIn("cancelar", err[0])
        fin = consultar_uno("SELECT id FROM funcion WHERE estado='finalizada'", db_path=self.db)["id"]
        self.assertFalse(P.cancelar_funcion(fin, db_path=self.db)[0])


class TestConsultas(Base):
    def test_listado_y_filtros(self):
        todas = P.listar_funciones(db_path=self.db)
        self.assertEqual(len(todas), 11)
        prog = P.listar_funciones(solo_programadas=True, db_path=self.db)
        self.assertEqual(len(prog), 7)
        self.assertEqual({f["estado_visible"] for f in todas}, {"Programada", "Finalizada", "Cancelada"})
        mañana = P.listar_funciones(self.manana, self.manana, db_path=self.db)
        self.assertEqual(len(mañana), 2)
        self.assertEqual(len(P.listar_funciones(obra_id=self.obra("Noches de Verano"), db_path=self.db)), 3)
        self.assertEqual(len(P.listar_funciones(sala_id=self.sala(1), db_path=self.db)), 3)

    def test_estado_visible_sala_inhabilitada_y_hora_pasada(self):
        f = self.funcion()
        ejecutar("UPDATE sala SET estado='inhabilitada' WHERE numero=1", db_path=self.db)
        self.assertEqual(P.obtener_funcion(f, self.db)["estado_visible"], "Programada (sala inhabilitada)")
        lejos = datetime.now() + timedelta(days=400)
        self.assertEqual(P.estado_visible(P.obtener_funcion(f, self.db), lejos), "Finalizada")

    def test_actualizar_estados_finalizadas(self):
        ejecutar("""INSERT INTO funcion (obra_id,sala_id,fecha,hora,precio_platea,precio_palco)
                    VALUES (?,?,?,'10:00',1,1)""", (self.obra(), self.sala(4), (date.today() - timedelta(days=2)).isoformat()), self.db)
        self.assertEqual(P.actualizar_estados_finalizadas(db_path=self.db), 1)
        self.assertEqual(P.actualizar_estados_finalizadas(db_path=self.db), 0)

    def test_detalle(self):
        f = self.funcion()
        self.vender(f, (1, 2), 18000.0)
        self.vender(f, (3,), 9000.0, canal="web")
        d = P.detalle_funcion(f, db_path=self.db)
        self.assertEqual(d["recaudacion_total"], 27000.0)
        self.assertEqual({c: v["ventas"] for c, v in d["ventas_por_canal"].items()}, {"boleteria": 1, "web": 1})
        self.assertEqual({x["planta"]: x["ocupados"] for x in d["disponibilidad"]}["Platea baja"], 3)
        self.assertEqual(d["funcion"]["vendidas"], 3)
        self.assertTrue(d["promociones"])      # Noches de Verano tiene la promo vigente


class TestObras(Base):
    def test_obra_abm(self):
        base = {"nombre": "Nueva Obra", "genero_id": 1, "director": "Alguien", "actores": "A, B", "pais_id": 1, "anio": 2025}
        oid, err = abm.crear("obra", base, self.db)
        self.assertEqual(err, [])
        _, err = abm.crear("obra", base, self.db)                              # mismo nombre y año
        self.assertTrue(err)
        _, err = abm.crear("obra", {**base, "nombre": "Otra", "anio": date.today().year + 5}, self.db)
        self.assertTrue(err)
        _, err = abm.crear("obra", {**base, "nombre": "Otra", "anio": 1700}, self.db)
        self.assertTrue(err)
        fila = next(o for o in abm.listar("obra", self.db) if o["ID"] == oid)
        self.assertEqual(fila["Funciones"], 0)
        self.assertFalse(abm.ENTIDADES["obra"]["en_maestros"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
