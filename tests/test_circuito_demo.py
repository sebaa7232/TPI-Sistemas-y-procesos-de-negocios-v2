"""Circuito de demostración de punta a punta (sección 8 del contexto), usando solo las capas de lógica.

    python -m unittest tests.test_circuito_demo -v

Recorre, en orden, lo que se muestra en la demo: programar una función, socios (al día / con deuda / pago del
total / recibo), boletería (con y sin descuento), web (menor de edad rechazado, compra, pago externo, ticket)
e informe unificado. Si este test pasa, el circuito completo funciona.
"""
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from core import auth, informes, programacion, reglas, socios, ventas
from core.db import consultar_uno
from core.seed import inicializar_bd


class TestCircuitoDemo(unittest.TestCase):
    def test_circuito_completo(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "demo.db"
            inicializar_bd(db)
            platea = consultar_uno("SELECT id FROM tipo_ubicacion WHERE planta LIKE 'Platea%'", db_path=db)["id"]
            palco = consultar_uno("SELECT id FROM tipo_ubicacion WHERE planta LIKE 'Palco%'", db_path=db)["id"]
            obra = consultar_uno("SELECT id FROM obra WHERE nombre='La Cena de los Tontos'", db_path=db)["id"]
            sala = lambda n: consultar_uno("SELECT id FROM sala WHERE numero=?", (n,), db)["id"]

            # 1) PROGRAMACIÓN: sala inhabilitada rechazada; sala libre aceptada
            fecha = date.today() + timedelta(days=9)
            _, err = programacion.programar_funcion(obra, sala(5), fecha, "21:00", 8000, 5000, db_path=db)
            self.assertTrue(any("inhabilitada" in e for e in err))
            fid, err = programacion.programar_funcion(obra, sala(2), fecha, "21:00", 8000, 5000, db_path=db)
            self.assertEqual(err, [])
            self.assertIn(fid, [f["id"] for f in reglas.cartelera_vendible(db_path=db)])

            # 2) SOCIOS: uno al día, uno con deuda de más de un período
            garcia = reglas.buscar_socio("30111222", db_path=db)["id"]
            perez = reglas.buscar_socio("28999888", db_path=db)["id"]
            self.assertTrue(reglas.estado_socio(garcia, db_path=db)["al_dia"])
            self.assertTrue(reglas.debe_ofrecerse_pago_total(perez, db_path=db))
            nuevo, err = socios.alta_socio({"tipo_documento": "DNI", "nro_documento": "44555666", "nombre": "Nuevo", "apellido": "Socio",
                                            "telefono": "351-111111", "correo": "n@s.com", "fecha_nacimiento": date(1990, 1, 1)}, db_path=db)
            self.assertEqual(err, [])
            self.assertIn("RECIBO", socios.texto_recibo(nuevo["recibo_id"], db))

            # 3) BOLETERÍA: no socio / socio al día (30%) / socio con deuda (sin 30%) -> paga la deuda -> 30% al instante
            vend = lambda socio=None, cant=None: ventas.registrar_venta_boleteria(
                fid, cant or {platea: 2}, "Efectivo", 1, "40111222", socio, db_path=db)
            self.assertEqual(vend()[0]["total"], 16000)
            self.assertEqual(vend(garcia)[0]["total"], 11200)
            self.assertEqual(vend(perez)[0]["descuento_pct"], 0)
            recibo, err = socios.cobrar_deuda_total(perez, db_path=db)
            self.assertEqual((err, recibo["monto"]), ([], 15000.0))
            self.assertEqual(vend(perez)[0]["descuento_pct"], 30)                  # el estado se actualizó al instante
            ocupados_boleteria = reglas.asientos_ocupados(fid, platea, db)
            self.assertEqual(len(ocupados_boleteria), 8)

            # 4) WEB: menor de edad rechazado; mayor compra, pago externo aprobado, ticket y correo
            _, err = auth.registrar_usuario_web({"tipo_documento": "DNI", "nro_documento": "50111222", "nombre": "Menor", "apellido": "Edad",
                                                 "correo": "menor@mail.com", "password": "clave123", "fecha_nacimiento": date.today() - timedelta(days=365 * 15)}, db_path=db)
            self.assertTrue(err)
            uid, err = auth.registrar_usuario_web({"tipo_documento": "DNI", "nro_documento": "50333444", "nombre": "Cliente", "apellido": "Web",
                                                   "correo": "cliente@mail.com", "password": "clave123", "fecha_nacimiento": date(1995, 5, 5)}, db_path=db)
            self.assertEqual(err, [])
            libres = reglas.asientos_libres(fid, palco, db)[:2]
            r, err = ventas.iniciar_compra_web(uid, fid, [(palco, n) for n in libres], db_path=db)
            self.assertEqual((err, r["estado"], r["total"]), ([], "pendiente_pago", 10000))
            self.assertEqual(ventas.confirmar_pago(r["venta_id"], db_path=db)[1], [])
            self.assertIn("ENTRADA CP", ventas.texto_tickets(r["venta_id"], db))
            self.assertEqual(len(ventas.correos_de_venta(r["venta_id"], db)), 1)
            # un asiento ya vendido por boletería no se puede elegir en la web
            otro, _ = auth.registrar_usuario_web({"tipo_documento": "DNI", "nro_documento": "50999888", "nombre": "Otro", "apellido": "Web",
                                                  "correo": "otro@mail.com", "password": "clave123", "fecha_nacimiento": date(1990, 1, 1)}, db_path=db)
            r2, err = ventas.iniciar_compra_web(otro, fid, [(platea, sorted(ocupados_boleteria)[0])], db_path=db)
            self.assertIsNone(r2)

            # 5) INFORME: boletería y web unificadas en la misma función
            fila = informes.informe_por_funcion(funcion_id=fid, db_path=db)["filas"][0]
            self.assertEqual((fila["ventas_boleteria"], fila["ventas_web"]), (4, 1))
            self.assertEqual(fila["total_boleteria"], 16000 + 11200 + 16000 + 11200)
            self.assertEqual(fila["total_web"], 10000)
            self.assertEqual(fila["total"], fila["total_boleteria"] + fila["total_web"])
            self.assertEqual(informes.resumen(funcion_id=fid, db_path=db)["total"], fila["total"])

            # 6) CANCELACIÓN: la función cancelada libera todo y deja devoluciones pendientes
            ok, err, resumen = programacion.cancelar_funcion(fid, db_path=db)
            self.assertTrue(ok)
            self.assertEqual(resumen["monto_a_devolver"], fila["total"])
            self.assertEqual(informes.devoluciones(db)["total"], fila["total"])
            self.assertEqual(informes.resumen(funcion_id=fid, db_path=db)["total"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
