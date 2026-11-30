"""Pruebas de la venta web y el registro de usuarios:  python -m unittest tests.test_web -v"""
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

from core import auth, reglas, ventas as V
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
        self.juan = auth.autenticar_web("juan@demo.com", "demo123", self.db)["id"]
        self.ana = auth.autenticar_web("ana@demo.com", "demo123", self.db)["id"]

    def tearDown(self):
        self._tmp.cleanup()

    def funcion(self, obra):
        return consultar_uno("""SELECT f.id FROM funcion f JOIN obra o ON o.id=f.obra_id
                                WHERE o.nombre=? AND f.estado='programada' ORDER BY f.fecha, f.hora""", (obra,), self.db)["id"]

    def iniciar(self, uid, funcion, asientos, ahora=None):
        return V.iniciar_compra_web(uid, funcion, asientos, ahora=ahora, db_path=self.db)

    def estado(self, vid):
        return consultar_uno("SELECT estado FROM venta WHERE id=?", (vid,), self.db)["estado"]

    def libres(self, funcion, tipo):
        return len(reglas.asientos_libres(funcion, tipo, self.db))


class TestRegistro(Base):
    DATOS = {"tipo_documento": "DNI", "nro_documento": "42.333.444", "nombre": "Lucas", "apellido": "Gómez",
             "correo": "Lucas.Gomez@Mail.com", "password": "secreta1", "password2": "secreta1",
             "fecha_nacimiento": date(2000, 1, 15)}

    def test_registro_ok_y_login(self):
        uid, err = auth.registrar_usuario_web(self.DATOS, db_path=self.db)
        self.assertEqual(err, [])
        s = auth.autenticar_web("LUCAS.gomez@mail.com", "secreta1", self.db)
        self.assertEqual((s["id"], s["nombre"], s["rol"]), (uid, "Lucas Gómez", "cliente"))
        self.assertEqual(consultar_uno("SELECT nro_documento FROM usuario_web WHERE id=?", (uid,), self.db)["nro_documento"], "42333444")

    def test_mayoria_de_edad(self):
        hoy = date(2026, 10, 29)
        cumple_hoy = {**self.DATOS, "fecha_nacimiento": date(2008, 10, 29)}
        cumple_manana = {**self.DATOS, "nro_documento": "50000001", "correo": "m@m.com", "fecha_nacimiento": date(2008, 10, 30)}
        menor = {**self.DATOS, "nro_documento": "50000002", "correo": "n@n.com", "fecha_nacimiento": date(2015, 5, 5)}
        self.assertEqual(auth.registrar_usuario_web(cumple_hoy, hoy, self.db)[1], [])      # cumple 18 hoy: puede
        for caso in (cumple_manana, menor):
            uid, err = auth.registrar_usuario_web(caso, hoy, self.db)
            self.assertIsNone(uid)
            self.assertIn("mayores", err[0])

    def test_validaciones(self):
        casos = {
            "correo repetido": {"correo": "JUAN@demo.com", "nro_documento": "50000003"},
            "documento repetido": {"nro_documento": "40111222", "correo": "x@x.com"},
            "correo inválido": {"correo": "sin-arroba", "nro_documento": "50000004"},
            "contraseña corta": {"password": "123", "password2": "123", "correo": "y@y.com", "nro_documento": "50000005"},
            "contraseñas distintas": {"password2": "otra", "correo": "z@z.com", "nro_documento": "50000006"},
            "nombre vacío": {"nombre": " ", "correo": "w@w.com", "nro_documento": "50000007"},
            "dni inválido": {"nro_documento": "12ab", "correo": "v@v.com"},
            "nacimiento futuro": {"fecha_nacimiento": date.today() + timedelta(days=1), "correo": "u@u.com", "nro_documento": "50000008"},
        }
        for nombre, cambio in casos.items():
            uid, err = auth.registrar_usuario_web({**self.DATOS, **cambio}, db_path=self.db)
            self.assertIsNone(uid, nombre)
            self.assertTrue(err, nombre)


class TestCompraWeb(Base):
    def test_reserva_retiene_asientos_y_solo_aplica_promocion(self):
        r, err = self.iniciar(self.juan, self.noches, [(self.platea, 10), (self.platea, 11), (self.palco, 3)])
        self.assertEqual(err, [])
        self.assertEqual((r["estado"], r["subtotal"], r["descuento_pct"], r["total"]), ("pendiente_pago", 24000, 15, 20400))
        v = V.obtener_venta(r["venta_id"], self.db)
        self.assertEqual((v["canal"], v["usuario_web_id"], v["socio_id"], v["forma_pago"], v["cliente_documento"]),
                         ("web", self.juan, None, "Plataforma externa", "40111222"))
        self.assertTrue(reglas.validar_asientos(self.noches, [(self.platea, 10)], self.db))       # ya reservado para otros
        self.assertEqual(self.libres(self.noches, self.platea), 348)

    def test_aprobar_pago_emite_ticket_y_correo(self):
        r, _ = self.iniciar(self.juan, self.rock, [(self.platea, 20), (self.platea, 21)])
        ok, err = V.confirmar_pago(r["venta_id"], db_path=self.db)
        self.assertEqual(err, [])
        self.assertEqual((ok["destinatario"], ok["total"]), ("juan@demo.com", 24000))
        self.assertEqual(self.estado(r["venta_id"]), "pagada")
        correos = V.correos_de_venta(r["venta_id"], self.db)
        self.assertEqual((len(correos), correos[0]["destinatario"]), (1, "juan@demo.com"))
        self.assertIn("Rock en Escena", correos[0]["asunto"])
        txt = V.texto_tickets(r["venta_id"], self.db)
        self.assertIn("Web", txt)
        self.assertEqual(txt.count("ENTRADA CP"), 2)
        self.assertTrue(V.confirmar_pago(r["venta_id"], db_path=self.db)[1])                      # no se confirma dos veces

    def test_rechazar_pago_libera_asientos(self):
        r, _ = self.iniciar(self.juan, self.rock, [(self.platea, 30), (self.palco, 8)])
        self.assertEqual(self.libres(self.rock, self.platea), 349)
        self.assertEqual(V.rechazar_pago(r["venta_id"], self.db), (True, []))
        self.assertEqual(self.estado(r["venta_id"]), "rechazada")
        self.assertEqual((self.libres(self.rock, self.platea), self.libres(self.rock, self.palco)), (350, 250))
        self.assertEqual(consultar("SELECT 1 FROM envio_correo", db_path=self.db), [])             # no hay correo
        self.assertFalse(V.rechazar_pago(r["venta_id"], self.db)[0])
        ana, err = self.iniciar(self.ana, self.rock, [(self.platea, 30)])                          # otro puede comprar ese asiento
        self.assertEqual(err, [])

    def test_reserva_vencida_libera_y_no_se_puede_pagar(self):
        hace_20 = datetime.now() - timedelta(minutes=20)
        r, _ = self.iniciar(self.juan, self.rock, [(self.platea, 40)], ahora=hace_20)
        self.assertEqual(V.venta_pendiente_web(self.juan, db_path=self.db), None)                  # vencida: ya no está pendiente
        self.assertEqual(self.estado(r["venta_id"]), "rechazada")
        self.assertEqual(self.libres(self.rock, self.platea), 350)
        ok, err = V.confirmar_pago(r["venta_id"], db_path=self.db)
        self.assertIsNone(ok)
        self.assertIn("venció", err[0])

    def test_reserva_vigente_no_se_vence(self):
        r, _ = self.iniciar(self.juan, self.rock, [(self.platea, 41)], ahora=datetime.now() - timedelta(minutes=3))
        self.assertEqual(V.expirar_ventas_pendientes(db_path=self.db), 0)
        p = V.venta_pendiente_web(self.juan, db_path=self.db)
        self.assertEqual(p["id"], r["venta_id"])
        self.assertGreater(p["vence"], datetime.now())

    def test_una_compra_pendiente_por_usuario(self):
        self.iniciar(self.juan, self.rock, [(self.platea, 50)])
        r, err = self.iniciar(self.juan, self.noches, [(self.platea, 1)])
        self.assertIsNone(r)
        self.assertIn("pendiente de pago", err[0])

    def test_asiento_ocupado_por_otro_canal(self):
        V.registrar_venta_boleteria(self.rock, {self.platea: 3}, "Efectivo", 1, "40111222", db_path=self.db)   # ocupa 1, 2, 3
        r, err = self.iniciar(self.juan, self.rock, [(self.platea, 2), (self.platea, 60)])
        self.assertIsNone(r)
        self.assertIn("ocupado", err[0])
        self.assertEqual(self.libres(self.rock, self.platea), 347)                                  # no quedó nada reservado a medias

    def test_menor_de_edad_no_compra(self):
        ejecutar("UPDATE usuario_web SET fecha_nacimiento=? WHERE id=?", ((date.today() - timedelta(days=365 * 15)).isoformat(), self.juan), self.db)
        r, err = self.iniciar(self.juan, self.rock, [(self.platea, 70)])
        self.assertIsNone(r)
        self.assertIn("mayores", err[0])

    def test_validaciones_de_la_compra(self):
        cancelada = consultar_uno("SELECT id FROM funcion WHERE estado='cancelada'", db_path=self.db)["id"]
        for nombre, (uid, f, asientos) in {
            "sin asientos": (self.juan, self.rock, []),
            "más de 10": (self.juan, self.rock, [(self.platea, n) for n in range(1, 12)]),
            "asiento inexistente": (self.juan, self.rock, [(self.platea, 351)]),
            "repetido": (self.juan, self.rock, [(self.platea, 5), (self.platea, 5)]),
            "función cancelada": (self.juan, cancelada, [(self.platea, 5)]),
            "usuario inexistente": (9999, self.rock, [(self.platea, 5)]),
        }.items():
            r, err = self.iniciar(uid, f, asientos)
            self.assertIsNone(r, nombre)
            self.assertTrue(err, nombre)

    def test_cancelar_funcion_rechaza_compras_web_pendientes(self):
        from core import programacion
        r, _ = self.iniciar(self.juan, self.rock, [(self.platea, 80)])
        programacion.cancelar_funcion(self.rock, db_path=self.db)
        self.assertEqual(self.estado(r["venta_id"]), "rechazada")
        self.assertIsNone(V.confirmar_pago(r["venta_id"], db_path=self.db)[0])

    def test_mis_compras(self):
        a, _ = self.iniciar(self.juan, self.rock, [(self.platea, 90)])
        V.confirmar_pago(a["venta_id"], db_path=self.db)
        b, _ = self.iniciar(self.juan, self.noches, [(self.platea, 91)])
        V.rechazar_pago(b["venta_id"], self.db)
        mis = V.ventas_web_usuario(self.juan, self.db)
        self.assertEqual([(m["id"], m["estado"]) for m in mis[:2]], [(b["venta_id"], "rechazada"), (a["venta_id"], "pagada")])


if __name__ == "__main__":
    unittest.main(verbosity=2)
