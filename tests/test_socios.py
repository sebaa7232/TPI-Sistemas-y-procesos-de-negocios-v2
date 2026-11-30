"""Pruebas de gestión de socios:  python -m unittest tests.test_socios -v"""
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

from core import reglas, socios as S
from core.db import consultar, consultar_uno
from core.seed import inicializar_bd


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db = Path(self._tmp.name) / "t.db"
        inicializar_bd(self.db)

    def tearDown(self):
        self._tmp.cleanup()

    def sid(self, doc):
        return reglas.buscar_socio(doc, db_path=self.db)["id"]

    def est(self, sid, hoy=None):
        return reglas.estado_socio(sid, hoy, self.db)

    def n_recibos(self):
        return consultar_uno("SELECT COUNT(*) n FROM recibo", db_path=self.db)["n"]

    DATOS = {"tipo_documento": "DNI", "nro_documento": "41.222.333", "nombre": "Ana", "apellido": "Díaz",
             "telefono": "351-555-1234", "correo": "Ana.Diaz@Mail.com", "fecha_nacimiento": date(1992, 3, 4)}


class TestAlta(Base):
    def test_alta_cobra_primera_cuota_y_emite_recibo(self):
        r, err = S.alta_socio(self.DATOS, "Débito", db_path=self.db)
        self.assertEqual(err, [])
        self.assertEqual(r["monto"], 5000.0)
        e = self.est(r["socio_id"])
        self.assertTrue(e["al_dia"])                                   # queda al día al instante
        self.assertEqual(e["socio"]["nro_documento"], "41222333")      # se limpian los puntos
        self.assertEqual(e["socio"]["correo"], "ana.diaz@mail.com")   # correo en minúsculas
        txt = S.texto_recibo(r["recibo_id"], self.db)
        for esperado in ("RECIBO", "Díaz, Ana", "$5.000", "Débito"):
            self.assertIn(esperado, txt)
        self.assertEqual(consultar_uno("SELECT estado, recibo_id FROM cuota WHERE socio_id=?", (r["socio_id"],), self.db)["recibo_id"], r["recibo_id"])

    def test_documento_duplicado_y_datos_invalidos(self):
        self.assertTrue(S.alta_socio(self.DATOS, db_path=self.db)[0])
        n = self.n_recibos()
        casos = {
            "duplicado": {},
            "dni con letras": {"nro_documento": "12AB56"},
            "dni corto": {"nro_documento": "123", "nombre": "Z"},
            "nombre vacío": {"nro_documento": "50000001", "nombre": " "},
            "tel inválido": {"nro_documento": "50000002", "telefono": "abc"},
            "mail inválido": {"nro_documento": "50000003", "correo": "sin-arroba"},
            "nacimiento futuro": {"nro_documento": "50000004", "fecha_nacimiento": date.today() + timedelta(days=1)},
            "nacimiento absurdo": {"nro_documento": "50000005", "fecha_nacimiento": date(1800, 1, 1)},
            "tipo inválido": {"nro_documento": "50000006", "tipo_documento": "XX"},
        }
        for nombre, cambio in casos.items():
            r, err = S.alta_socio({**self.DATOS, **cambio}, db_path=self.db)
            self.assertIsNone(r, nombre)
            self.assertTrue(err, nombre)
        r, err = S.alta_socio({**self.DATOS, "nro_documento": "50000007"}, "Bitcoin", db_path=self.db)   # forma de pago
        self.assertTrue(err)
        self.assertEqual(self.n_recibos(), n)                           # los rechazos no dejan recibos sueltos

    def test_pasaporte_alfanumerico(self):
        r, err = S.alta_socio({**self.DATOS, "tipo_documento": "Pasaporte", "nro_documento": "ab123456"}, db_path=self.db)
        self.assertEqual(err, [])
        self.assertEqual(self.est(r["socio_id"])["socio"]["nro_documento"], "AB123456")


class TestCobro(Base):
    def test_cobrar_una_cuota(self):
        sid = self.sid("32777666")                                      # Rodríguez, debe 1
        r, err = S.cobrar_cuotas(sid, self.est(sid)["periodos_adeudados"], "Efectivo", db_path=self.db)
        self.assertEqual((err, r["monto"]), ([], 5000.0))
        self.assertTrue(self.est(sid)["al_dia"])

    def test_cobrar_deuda_total(self):
        sid = self.sid("28999888")                                      # Pérez, debe 3
        self.assertTrue(reglas.debe_ofrecerse_pago_total(sid, db_path=self.db))
        r, err = S.cobrar_deuda_total(sid, "Crédito", db_path=self.db)
        self.assertEqual((err, r["monto"], len(r["periodos"])), ([], 15000.0, 3))
        self.assertTrue(self.est(sid)["al_dia"])
        self.assertEqual(len(consultar("SELECT 1 FROM cuota WHERE recibo_id=?", (r["recibo_id"],), self.db)), 3)   # un recibo, 3 cuotas
        txt = S.texto_recibo(r["recibo_id"], self.db)
        self.assertIn("$15.000", txt)
        self.assertEqual(S.cobrar_deuda_total(sid, db_path=self.db)[0], None)                                    # ya no debe

    def test_se_paga_en_orden(self):
        sid = self.sid("28999888")
        deuda = self.est(sid)["periodos_adeudados"]
        n = self.n_recibos()
        r, err = S.cobrar_cuotas(sid, deuda[1:2], db_path=self.db)                                              # saltea la más antigua
        self.assertIsNone(r)
        self.assertTrue(err)
        r, err = S.cobrar_cuotas(sid, deuda[:2], db_path=self.db)                                               # las 2 más antiguas: OK
        self.assertEqual(err, [])
        self.assertEqual(self.est(sid)["cuotas_adeudadas"], 1)
        self.assertEqual(self.n_recibos(), n + 1)

    def test_rechazos(self):
        al_dia, baja = self.sid("30111222"), self.sid("35888999")
        self.assertTrue(S.cobrar_cuotas(al_dia, ["2026-01"], db_path=self.db)[1])           # no debe
        self.assertTrue(S.cobrar_cuotas(9999, ["2026-01"], db_path=self.db)[1])             # no existe
        self.assertTrue(S.cobrar_cuotas(self.sid("32777666"), [], db_path=self.db)[1])      # sin cuotas elegidas
        self.assertTrue(S.cobrar_cuotas(self.sid("32777666"), self.est(self.sid("32777666"))["periodos_adeudados"], "Cheque", db_path=self.db)[1])
        self.assertTrue(S.dar_de_baja(baja, db_path=self.db)[0])
        self.assertTrue(S.cobrar_cuotas(baja, ["2026-10"], db_path=self.db)[1])             # de baja

    def test_cuotas_de_meses_sin_fila_se_crean_al_pagar(self):
        sid, futuro = self.sid("30111222"), date.today() + timedelta(days=75)               # pasan ~2 meses
        deuda = self.est(sid, futuro)["periodos_adeudados"]
        self.assertGreaterEqual(len(deuda), 2)
        r, err = S.cobrar_cuotas(sid, deuda, hoy=futuro, ahora=datetime.now() + timedelta(days=75), db_path=self.db)
        self.assertEqual(err, [])
        self.assertTrue(self.est(sid, futuro)["al_dia"])
        self.assertEqual(r["monto"], 5000.0 * len(deuda))

    def test_comprobante_de_deuda(self):
        txt, err = S.comprobante_deuda(self.sid("28999888"), db_path=self.db)
        self.assertEqual(err, [])
        for esperado in ("COMPROBANTE DE DEUDA", "no es un recibo", "$15.000", "Pérez"):
            self.assertIn(esperado, txt)
        self.assertEqual(self.n_recibos(), 0)                                             # no registra nada
        self.assertTrue(S.comprobante_deuda(self.sid("30111222"), db_path=self.db)[1])


class TestEstadoYConsultas(Base):
    def test_actualizar_datos(self):
        sid = self.sid("30111222")
        ok, err = S.actualizar_datos(sid, {"nombre": "María", "apellido": "García", "telefono": "351-000000",
                                           "correo": "nuevo@mail.com", "fecha_nacimiento": "1985-06-14"}, db_path=self.db)
        self.assertTrue(ok)
        s = reglas.buscar_socio("30111222", db_path=self.db)
        self.assertEqual((s["telefono"], s["correo"], s["nro_documento"]), ("351-000000", "nuevo@mail.com", "30111222"))
        ok, err = S.actualizar_datos(sid, {"nombre": "M", "apellido": "G", "telefono": "x", "correo": "mal",
                                           "fecha_nacimiento": "1985-06-14"}, db_path=self.db)
        self.assertFalse(ok)
        self.assertFalse(S.actualizar_datos(9999, self.DATOS, db_path=self.db)[0])

    def test_baja_solo_sin_deuda_y_reingreso_sin_deuda_fantasma(self):
        con_deuda, al_dia = self.sid("28999888"), self.sid("30111222")
        ok, err = S.dar_de_baja(con_deuda, db_path=self.db)
        self.assertFalse(ok)
        self.assertIn("$15.000", err[0])
        self.assertTrue(S.dar_de_baja(al_dia, db_path=self.db)[0])
        self.assertFalse(S.dar_de_baja(al_dia, db_path=self.db)[0])                      # ya está de baja
        e = self.est(al_dia)
        self.assertEqual((e["activo"], e["al_dia"]), (False, False))                      # de baja: sin beneficio
        # reingresa 3 meses después: no arrastra deuda por los meses de baja y paga la cuota del mes
        futuro = date.today() + timedelta(days=95)
        r, err = S.reactivar_socio(al_dia, "Efectivo", hoy=futuro, ahora=datetime.now() + timedelta(days=95), db_path=self.db)
        self.assertEqual((err, r["monto"]), ([], 5000.0))
        self.assertTrue(self.est(al_dia, futuro)["al_dia"])
        self.assertTrue(S.reactivar_socio(al_dia, db_path=self.db)[1])                   # ya está activo

    def test_reingreso_el_mismo_mes_no_cobra_dos_veces(self):
        sid = self.sid("30111222")                                                        # ya pagó el mes actual
        S.dar_de_baja(sid, db_path=self.db)
        r, err = S.reactivar_socio(sid, db_path=self.db)
        self.assertEqual((err, r["monto"], r["recibo_id"]), ([], 0.0, None))
        self.assertTrue(self.est(sid)["al_dia"])

    def test_listado_y_filtro(self):
        todos = S.listar_socios(db_path=self.db)
        self.assertEqual({s["apellido"]: s["condicion"] for s in todos},
                         {"García": "Al día", "Sosa": "Al día", "Rodríguez": "Con deuda", "Pérez": "Con deuda", "López": "Con deuda"})
        self.assertEqual([s["apellido"] for s in S.listar_socios("gar", db_path=self.db)], ["García"])
        self.assertEqual([s["apellido"] for s in S.listar_socios("28999", db_path=self.db)], ["Pérez"])
        self.assertEqual(S.listar_socios("zzz", db_path=self.db), [])

    def test_historial_de_cuotas_y_recibos(self):
        sid = self.sid("28999888")
        h = S.cuotas_socio(sid, db_path=self.db)
        self.assertEqual([c["estado"] for c in h].count("Adeudada"), 3)
        self.assertEqual(h[0]["periodo"], max(c["periodo"] for c in h))                   # más nueva primero
        r, _ = S.cobrar_deuda_total(sid, db_path=self.db)
        self.assertEqual([x["id"] for x in S.recibos_socio(sid, self.db)], [r["recibo_id"]])
        self.assertEqual({c["estado"] for c in S.cuotas_socio(sid, db_path=self.db)}, {"Pagada"})

    def test_pasa_un_mes_y_vuelve_la_deuda(self):
        r, _ = S.alta_socio(self.DATOS, db_path=self.db)
        mes_siguiente = (date.today().replace(day=1) + timedelta(days=32)).replace(day=1)
        self.assertEqual(self.est(r["socio_id"], mes_siguiente)["cuotas_adeudadas"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
