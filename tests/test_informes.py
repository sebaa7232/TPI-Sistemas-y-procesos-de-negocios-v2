"""Pruebas de informes de ventas:  python -m unittest tests.test_informes -v"""
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

from core import auth, informes as I, programacion, reglas, ventas as V
from core.db import consultar, consultar_uno, ejecutar
from core.seed import inicializar_bd


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db = Path(self._tmp.name) / "t.db"
        inicializar_bd(self.db)
        self.platea = consultar_uno("SELECT id FROM tipo_ubicacion WHERE planta LIKE 'Platea%'", db_path=self.db)["id"]
        self.palco = consultar_uno("SELECT id FROM tipo_ubicacion WHERE planta LIKE 'Palco%'", db_path=self.db)["id"]
        self.rock = self.funcion("Rock en Escena")
        self.noches = self.funcion("Noches de Verano")
        self.magico = self.funcion("Mundo Mágico")
        self.juan = auth.autenticar_web("juan@demo.com", "demo123", self.db)["id"]
        self.ana = auth.autenticar_web("ana@demo.com", "demo123", self.db)["id"]
        self.garcia = reglas.buscar_socio("30111222", db_path=self.db)["id"]

    def tearDown(self):
        self._tmp.cleanup()

    def funcion(self, obra):
        return consultar_uno("""SELECT f.id FROM funcion f JOIN obra o ON o.id=f.obra_id
                                WHERE o.nombre=? AND f.estado='programada' ORDER BY f.fecha, f.hora""", (obra,), self.db)["id"]

    def boleteria(self, f, cant, socio=None, forma="Efectivo"):
        r, err = V.registrar_venta_boleteria(f, cant, forma, 1, "40111222", socio, db_path=self.db)
        self.assertEqual(err, [])
        return r

    def web_pagada(self, f, asientos, uid=None):
        r, err = V.iniciar_compra_web(uid or self.juan, f, asientos, db_path=self.db)
        self.assertEqual(err, [])
        self.assertEqual(V.confirmar_pago(r["venta_id"], db_path=self.db)[1], [])
        return r

    def escenario_rock(self):
        """Rock: boletería 2 platea (24000) + socio 1 platea y 1 palco (20000 -> 14000) ; web 3 platea (36000)."""
        self.boleteria(self.rock, {self.platea: 2})
        self.boleteria(self.rock, {self.platea: 1, self.palco: 1}, self.garcia, "Débito")
        self.web_pagada(self.rock, [(self.platea, 100), (self.platea, 101), (self.platea, 102)])


class TestPorFuncion(Base):
    def test_unifica_boleteria_y_web_en_una_fila(self):
        self.escenario_rock()
        inf = I.informe_por_funcion(funcion_id=self.rock, db_path=self.db)
        self.assertEqual(len(inf["filas"]), 1)
        f = inf["filas"][0]
        self.assertEqual((f["ventas_boleteria"], f["ventas_web"], f["ventas"]), (2, 1, 3))
        self.assertEqual((f["entradas_boleteria"], f["entradas_web"], f["entradas"]), (4, 3, 7))
        self.assertEqual((f["subtotal"], f["descuentos"], f["total"]), (80000, 6000, 74000))
        self.assertEqual((f["total_boleteria"], f["total_web"]), (38000, 36000))
        self.assertEqual(f["total_boleteria"] + f["total_web"], f["total"])
        self.assertEqual(inf["totales"]["total"], 74000)

    def test_reservas_y_rechazos_no_cuentan(self):
        self.escenario_rock()
        pend, _ = V.iniciar_compra_web(self.ana, self.rock, [(self.platea, 200)], db_path=self.db)          # reserva sin pagar
        rech, _ = V.iniciar_compra_web(self.juan, self.rock, [(self.platea, 201)], db_path=self.db)
        V.rechazar_pago(rech["venta_id"], self.db)
        f = I.informe_por_funcion(funcion_id=self.rock, db_path=self.db)["filas"][0]
        self.assertEqual((f["ventas"], f["total"]), (3, 74000))                                              # igual que antes
        nc = {r["estado"]: r for r in I.ventas_no_concretadas(funcion_id=self.rock, db_path=self.db)}
        self.assertEqual((nc["pendiente_pago"]["ventas"], nc["pendiente_pago"]["monto"]), (1, 12000))
        self.assertEqual((nc["rechazada"]["ventas"], nc["anulada"]["ventas"]), (1, 0))

    def test_ocupacion_y_sugerencias(self):
        self.escenario_rock()
        f = I.informe_por_funcion(funcion_id=self.rock, db_path=self.db)["filas"][0]
        self.assertEqual(f["ocupacion_pct"], round(100 * 7 / 600, 1))
        self.assertIn("Baja convocatoria", f["sugerencia"])
        # llenar la función de Noches de Verano al 90%
        vid = ejecutar("""INSERT INTO venta (fecha_hora,canal,funcion_id,subtotal,total,forma_pago,estado)
                          VALUES (?, 'boleteria', ?, 0, 0, 'Efectivo', 'pagada')""", (datetime.now().isoformat(" "), self.noches), self.db)
        for n in range(1, 351):
            ejecutar("INSERT INTO entrada (venta_id,funcion_id,tipo_ubicacion_id,numero_asiento,precio,codigo) VALUES (?,?,?,?,0,?)",
                     (vid, self.noches, self.platea, n, f"A{n}"), self.db)
        for n in range(1, 191):
            ejecutar("INSERT INTO entrada (venta_id,funcion_id,tipo_ubicacion_id,numero_asiento,precio,codigo) VALUES (?,?,?,?,0,?)",
                     (vid, self.noches, self.palco, n, f"B{n}"), self.db)
        n = I.informe_por_funcion(funcion_id=self.noches, db_path=self.db)["filas"][0]
        self.assertEqual(n["ocupacion_pct"], round(100 * 540 / 600, 1))
        self.assertIn("Alta demanda", n["sugerencia"])
        self.assertEqual(I.sugerencia(50, "Programada"), "")
        self.assertEqual(I.sugerencia(5, "Finalizada"), "")                                                   # solo funciones futuras

    def test_funciones_sin_ventas(self):
        self.escenario_rock()
        con = {f["funcion_id"]: f for f in I.informe_por_funcion(db_path=self.db)["filas"]}
        self.assertIn(self.magico, con)                                                                       # programada, sin ventas
        self.assertEqual((con[self.magico]["ventas"], con[self.magico]["total"]), (0, 0))
        sin = {f["funcion_id"] for f in I.informe_por_funcion(incluir_sin_ventas=False, db_path=self.db)["filas"]}
        self.assertNotIn(self.magico, sin)
        self.assertIn(self.rock, sin)
        canceladas = [f for f in con.values() if f["estado"] == "Cancelada"]
        self.assertEqual(canceladas, [])                                                                      # la cancelada sin ventas no aparece

    def test_filtros(self):
        self.escenario_rock()
        solo_web = I.informe_por_funcion(funcion_id=self.rock, canal="web", db_path=self.db)["filas"][0]
        self.assertEqual((solo_web["ventas_boleteria"], solo_web["ventas_web"], solo_web["total"]), (0, 1, 36000))
        efectivo = I.informe_por_funcion(funcion_id=self.rock, forma_pago="Efectivo", db_path=self.db)["filas"][0]
        self.assertEqual((efectivo["ventas"], efectivo["total"]), (1, 24000))
        ayer = date.today() - timedelta(days=1)
        self.assertEqual(I.informe_por_funcion(funcion_id=self.rock, hasta=ayer, incluir_sin_ventas=False, db_path=self.db)["filas"], [])
        sin_periodo = I.informe_por_funcion(funcion_id=self.rock, hasta=ayer, db_path=self.db)["filas"]       # sigue visible, en cero
        self.assertEqual((len(sin_periodo), sin_periodo[0]["ventas"]), (1, 0))
        self.assertEqual(I.informe_por_funcion(funcion_id=self.rock, desde=date.today(), hasta=date.today(),
                                               db_path=self.db)["filas"][0]["ventas"], 3)
        obra = consultar_uno("SELECT id FROM obra WHERE nombre='Rock en Escena'", db_path=self.db)["id"]
        self.assertTrue(all(f["obra"] == "Rock en Escena" for f in I.informe_por_funcion(obra_id=obra, db_path=self.db)["filas"]))


class TestResumen(Base):
    def test_resumen_suma_lo_mismo_que_el_informe_por_funcion(self):
        base = I.resumen(db_path=self.db)
        self.escenario_rock()
        self.boleteria(self.noches, {self.palco: 1})                                                           # promo 15% -> 5100
        r = I.resumen(db_path=self.db)
        self.assertEqual((r["ventas"] - base["ventas"], r["entradas"] - base["entradas"]), (4, 8))
        self.assertEqual(round(r["total"] - base["total"], 2), 74000 + 5100)
        self.assertEqual(round(r["descuentos"] - base["descuentos"], 2), 6000 + 900)
        inf = I.informe_por_funcion(incluir_sin_ventas=False, db_path=self.db)
        self.assertEqual(inf["totales"]["total"], r["total"])                                                  # misma cifra por dos caminos
        self.assertEqual(inf["totales"]["ventas"], r["ventas"])

    def test_aperturas_son_consistentes(self):
        self.escenario_rock()
        r = I.resumen(funcion_id=self.rock, db_path=self.db)
        self.assertEqual(r["por_canal"]["boleteria"], {"ventas": 2, "entradas": 4, "total": 38000})
        self.assertEqual(r["por_canal"]["web"], {"ventas": 1, "entradas": 3, "total": 36000})
        self.assertEqual(sum(x["total"] for x in r["por_forma_pago"]), r["total"])
        self.assertEqual(round(sum(x["pct"] for x in r["por_forma_pago"])), 100)
        self.assertEqual({x["forma_pago"] for x in r["por_forma_pago"]}, {"Efectivo", "Débito", "Plataforma externa"})
        self.assertEqual(sum(d["total"] for d in r["por_dia"]), r["total"])
        self.assertEqual(r["ticket_promedio"], round(74000 / 3, 2))

    def test_resumen_vacio(self):
        r = I.resumen(desde=date(2000, 1, 1), hasta=date(2000, 1, 2), db_path=self.db)
        self.assertEqual((r["ventas"], r["total"], r["ticket_promedio"], r["por_dia"]), (0, 0, 0.0, []))

    def test_detalle_de_ventas_y_formas_de_pago(self):
        self.escenario_rock()
        det = I.ventas(funcion_id=self.rock, db_path=self.db)
        self.assertEqual(len(det), 3)
        self.assertEqual({d["canal"] for d in det}, {"boleteria", "web"})
        self.assertIn("Plataforma externa", I.formas_de_pago(self.db))
        self.assertEqual(len(I.ventas(funcion_id=self.rock, estados=("pagada", "pendiente_pago"), db_path=self.db)), 3)

    def test_presets_de_fechas(self):
        hoy = date(2026, 10, 29)
        self.assertEqual(I.rango_preset("Hoy", hoy), (hoy, hoy))
        self.assertEqual(I.rango_preset("Últimos 7 días", hoy), (date(2026, 10, 23), hoy))
        self.assertEqual(I.rango_preset("Últimos 30 días", hoy), (date(2026, 9, 30), hoy))
        self.assertEqual(I.rango_preset("Este mes", hoy), (date(2026, 10, 1), hoy))
        self.assertEqual(I.rango_preset("Todo", hoy), (None, None))


class TestDevoluciones(Base):
    def test_cancelar_una_funcion_genera_devolucion_y_sale_de_las_ventas(self):
        self.escenario_rock()
        antes = I.resumen(db_path=self.db)
        programacion.cancelar_funcion(self.rock, db_path=self.db)
        despues = I.resumen(db_path=self.db)
        self.assertEqual(round(antes["total"] - despues["total"], 2), 74000)                                   # ya no es venta real
        dev = I.devoluciones(self.db)
        self.assertEqual((len(dev["filas"]), dev["total"]), (3, 74000))
        nc = {r["estado"]: r for r in I.ventas_no_concretadas(funcion_id=self.rock, db_path=self.db)}
        self.assertEqual((nc["anulada"]["ventas"], nc["anulada"]["monto"]), (3, 74000))
        filas = I.informe_por_funcion(funcion_id=self.rock, db_path=self.db)["filas"]
        self.assertEqual(filas, [])                                                                              # cancelada y sin ventas pagadas


class TestInforme2Ocupacion(Base):
    """Informe 2: asistencia y ocupación por función (diario o semanal, por fecha de la función)."""

    def fila(self, funcion_id, **kw):
        res = I.ocupacion_por_funcion(funcion_id=funcion_id, db_path=self.db, **kw)
        return res["filas"][0] if res["filas"] else None

    def test_vendidas_reservadas_disponibles_y_porcentaje(self):
        self.escenario_rock()                                                    # 2+2 en boletería y 3 web = 7 vendidas
        pend, _ = V.iniciar_compra_web(self.ana, self.rock, [(self.platea, 200)], db_path=self.db)   # 1 reservada sin pagar
        f = self.fila(self.rock)
        self.assertEqual((f["capacidad_habilitada"], f["entradas_vendidas"], f["reservadas"], f["disponibles"]), (600, 7, 1, 592))
        self.assertEqual(f["ocupacion_pct"], round(100 * 7 / 600, 1))
        ubic = {u["planta"]: u for u in f["por_ubicacion"]}
        self.assertEqual((ubic["Platea baja"]["vendidas"], ubic["Platea baja"]["reservadas"], ubic["Platea baja"]["disponibles"]), (6, 1, 343))
        self.assertEqual((ubic["Palco"]["vendidas"], ubic["Palco"]["disponibles"]), (1, 249))
        self.assertIsNone(f["asistencia_efectiva"])                              # no se registra el ingreso al teatro

    def test_unifica_canales_y_coincide_con_el_informe_de_ventas(self):
        self.escenario_rock()
        f = self.fila(self.rock)
        self.assertEqual(f["entradas_vendidas"], I.informe_por_funcion(funcion_id=self.rock, db_path=self.db)["filas"][0]["entradas"])

    def test_filtra_por_fecha_de_la_funcion(self):
        fn = consultar_uno("SELECT fecha FROM funcion WHERE id=?", (self.rock,), self.db)["fecha"]
        d = date.fromisoformat(fn)
        self.assertIsNotNone(self.fila(self.rock, desde=d, hasta=d))
        self.assertIsNone(self.fila(self.rock, desde=d + timedelta(days=1)))
        self.assertIsNone(self.fila(self.rock, hasta=d - timedelta(days=1)))
        hoy_d, hoy_h = I.rango_funciones("Hoy")
        self.assertEqual((hoy_d, hoy_h), (date.today(), date.today()))
        self.assertEqual(I.rango_funciones("Próximos 7 días", date(2026, 11, 2)), (date(2026, 11, 2), date(2026, 11, 8)))
        self.assertEqual(I.rango_funciones("Mañana", date(2026, 11, 2)), (date(2026, 11, 3), date(2026, 11, 3)))
        self.assertEqual(I.rango_funciones("Todo"), (None, None))

    def test_sala_inhabilitada_y_cancelada(self):
        sala = consultar_uno("SELECT sala_id FROM funcion WHERE id=?", (self.rock,), self.db)["sala_id"]
        ejecutar("UPDATE sala SET estado='inhabilitada' WHERE id=?", (sala,), self.db)
        f = self.fila(self.rock)
        self.assertEqual((f["capacidad_habilitada"], f["disponibles"], f["ocupacion_pct"]), (0, 0, None))
        ejecutar("UPDATE sala SET estado='habilitada' WHERE id=?", (sala,), self.db)
        programacion.cancelar_funcion(self.rock, db_path=self.db)
        self.assertIsNone(self.fila(self.rock))                                  # canceladas fuera por defecto
        self.assertEqual(self.fila(self.rock, incluir_canceladas=True)["estado"], "Cancelada")

    def test_totales(self):
        self.escenario_rock()
        res = I.ocupacion_por_funcion(db_path=self.db)
        t = res["totales"]
        self.assertEqual(t["funciones"], len(res["filas"]))
        self.assertEqual(t["entradas_vendidas"], sum(f["entradas_vendidas"] for f in res["filas"]))
        self.assertEqual(t["capacidad_habilitada"], 600 * len(res["filas"]))
        self.assertEqual(t["ocupacion_pct"], round(100 * t["entradas_vendidas"] / t["capacidad_habilitada"], 1))


class TestInforme3CuotasSocios(Base):
    """Informe 3: estado de cuenta y cuotas de socios (mensual)."""

    def setUp(self):
        super().setUp()
        hoy = date.today()
        self.periodo = f"{hoy.year:04d}-{hoy.month:02d}"
        self.anterior = (hoy.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")

    def por_apellido(self, res):
        return {f["apellido"]: f for f in res["filas"]}

    def test_mes_actual(self):
        res = I.estado_cuenta_socios(db_path=self.db)
        f = self.por_apellido(res)
        self.assertEqual({k: (v["cuota_periodo"], v["cuotas_adeudadas"], v["saldo_pendiente"]) for k, v in f.items()},
                         {"García": ("Pagada", 0, 0), "Sosa": ("Pagada", 0, 0), "Rodríguez": ("Adeudada", 1, 5000),
                          "Pérez": ("Adeudada", 3, 15000), "López": ("Adeudada", 4, 20000)})
        t = res["totales"]
        self.assertEqual((t["socios"], t["activos"], t["cuotas_correspondientes"], t["importe_correspondiente"]), (5, 5, 5, 25000))
        self.assertEqual((t["cuotas_pagadas"], t["cobrado_en_mes"], t["saldo_pendiente"]), (2, 10000, 40000))
        self.assertEqual((t["socios_con_deuda"], t["morosidad_pct"]), (3, 60.0))

    def test_cobrar_la_deuda_actualiza_el_informe(self):
        perez = reglas.buscar_socio("28999888", db_path=self.db)["id"]
        from core import socios
        socios.cobrar_deuda_total(perez, db_path=self.db)
        res = I.estado_cuenta_socios(db_path=self.db)
        p = self.por_apellido(res)["Pérez"]
        self.assertEqual((p["cuota_periodo"], p["saldo_pendiente"], p["cobrado_en_mes"], p["condicion"]), ("Pagada", 0, 15000, "Al día"))
        self.assertEqual((res["totales"]["cobrado_en_mes"], res["totales"]["saldo_pendiente"]), (25000, 25000))

    def test_saldo_al_cierre_del_mes_anterior_no_cambia_si_se_paga_despues(self):
        antes = self.por_apellido(I.estado_cuenta_socios(self.anterior, db_path=self.db))
        self.assertEqual((antes["Pérez"]["saldo_pendiente"], antes["López"]["saldo_pendiente"], antes["Rodríguez"]["saldo_pendiente"]),
                         (10000, 15000, 0))
        self.assertEqual(antes["Sosa"]["cuota_periodo"], "No corresponde")           # se asoció este mes
        from core import socios
        socios.cobrar_deuda_total(reglas.buscar_socio("28999888", db_path=self.db)["id"], db_path=self.db)
        despues = self.por_apellido(I.estado_cuenta_socios(self.anterior, db_path=self.db))
        self.assertEqual(despues["Pérez"]["saldo_pendiente"], 10000)                 # al cierre de ese mes, todavía debía

    def test_filtros_y_baja(self):
        con_saldo = I.estado_cuenta_socios(solo_con_saldo=True, db_path=self.db)
        self.assertEqual(sorted(f["apellido"] for f in con_saldo["filas"]), ["López", "Pérez", "Rodríguez"])
        self.assertEqual([f["apellido"] for f in I.estado_cuenta_socios(texto="gar", db_path=self.db)["filas"]], ["García"])
        from core import socios
        socios.dar_de_baja(reglas.buscar_socio("30111222", db_path=self.db)["id"], db_path=self.db)
        res = I.estado_cuenta_socios(db_path=self.db)
        self.assertEqual((res["totales"]["socios"], res["totales"]["activos"]), (5, 4))
        self.assertEqual(self.por_apellido(res)["García"]["condicion"], "Baja")

    def test_meses_disponibles(self):
        m = I.meses_disponibles(14, date(2026, 11, 2))
        self.assertEqual((m[0], m[1], m[2], len(m)), ("2026-11", "2026-10", "2026-09", 14))
        self.assertEqual(m[-1], "2025-10")
        self.assertEqual(I.meses_disponibles(2, date(2026, 1, 15)), ["2026-01", "2025-12"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
