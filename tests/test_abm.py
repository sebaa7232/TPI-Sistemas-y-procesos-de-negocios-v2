"""Pruebas del ABM genérico:  python -m unittest tests.test_abm -v"""
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from core import abm
from core.db import consultar, consultar_uno
from core.seed import inicializar_bd


class TestABM(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db = Path(self._tmp.name) / "t.db"
        inicializar_bd(self.db)

    def tearDown(self):
        self._tmp.cleanup()

    def id_de(self, tabla, col, valor):
        return consultar_uno(f"SELECT id FROM {tabla} WHERE {col} = ?", (valor,), self.db)["id"]

    # ---------- lectura ----------
    def test_todos_los_listados_y_opciones_funcionan(self):
        for k in abm.ENTIDADES:
            self.assertTrue(abm.listar(k, self.db), k)
            self.assertTrue(abm.opciones_registro(k, self.db), k)
            for c in abm.ENTIDADES[k]["campos"]:
                if c["tipo"] in ("select_fk", "select_fijo"):
                    self.assertTrue(abm.opciones_campo(c, self.db), (k, c["nombre"]))

    # ---------- alta / modificación básica ----------
    def test_genero_alta_modificacion_y_duplicado(self):
        nid, err = abm.crear("genero", {"nombre": "  Terror  "}, self.db)
        self.assertEqual(err, [])
        self.assertEqual(abm.obtener("genero", nid, self.db)["nombre"], "Terror")      # se limpian espacios
        _, err = abm.crear("genero", {"nombre": "terror"}, self.db)                    # duplicado sin importar mayúsculas
        self.assertTrue(err)
        ok, err, _ = abm.actualizar("genero", nid, {"nombre": "Suspenso"}, self.db)
        self.assertTrue(ok)
        ok, err, _ = abm.actualizar("genero", nid, {"nombre": "Suspenso"}, self.db)    # misma fila no cuenta como duplicado
        self.assertTrue(ok)
        ok, err, _ = abm.actualizar("genero", nid, {"nombre": "Drama"}, self.db)       # ya existe en otra fila
        self.assertFalse(ok)

    def test_obligatorios_y_largos(self):
        _, err = abm.crear("genero", {"nombre": "   "}, self.db)
        self.assertIn("obligatorio", err[0])
        _, err = abm.crear("genero", {"nombre": "x" * 51}, self.db)
        self.assertTrue(err)
        ok, err, _ = abm.actualizar("genero", 9999, {"nombre": "A"}, self.db)
        self.assertFalse(ok)

    # ---------- tipos de ubicación ----------
    def test_no_reducir_capacidad_bajo_asientos_vendidos(self):
        platea = self.id_de("tipo_ubicacion", "planta", "Platea baja")
        mx = consultar_uno("SELECT MAX(numero_asiento) m FROM entrada WHERE tipo_ubicacion_id=?", (platea,), self.db)["m"]
        ok, err, _ = abm.actualizar("tipo_ubicacion", platea, {"planta": "Platea baja", "cantidad_asientos": mx - 1}, self.db)
        self.assertFalse(ok)
        ok, _, _ = abm.actualizar("tipo_ubicacion", platea, {"planta": "Platea baja", "cantidad_asientos": 350}, self.db)
        self.assertTrue(ok)

    # ---------- salas ----------
    def test_sala_alta_y_aviso_al_inhabilitar(self):
        nid, err = abm.crear("sala", {"numero": 6, "estado": "habilitada"}, self.db)
        self.assertEqual(err, [])
        _, err = abm.crear("sala", {"numero": 6, "estado": "habilitada"}, self.db)     # número repetido
        self.assertTrue(err)
        _, err = abm.crear("sala", {"numero": 7, "estado": "rota"}, self.db)           # estado inválido
        self.assertTrue(err)
        sala1 = self.id_de("sala", "numero", 1)
        ok, err, avisos = abm.actualizar("sala", sala1, {"numero": 1, "estado": "inhabilitada"}, self.db)
        self.assertTrue(ok)
        self.assertEqual(len(avisos), 1)                                                # tiene funciones futuras
        self.assertIn("Noches de Verano", avisos[0])
        ok, _, avisos = abm.actualizar("sala", sala1, {"numero": 1, "estado": "habilitada"}, self.db)
        self.assertEqual(avisos, [])

    # ---------- promociones ----------
    def promo(self, **kw):
        base = {"descripcion": "Test", "porcentaje": 10, "fecha_desde": date.today(),
                "fecha_hasta": date.today() + timedelta(days=5), "obra_id": None, "funcion_id": None, "activa": True}
        return {**base, **kw}

    def test_promocion_validaciones(self):
        _, err = abm.crear("promocion", self.promo(), self.db)
        self.assertEqual(err, [])
        for malo in (self.promo(porcentaje=0), self.promo(porcentaje=150), self.promo(descripcion=""),
                     self.promo(fecha_hasta=date.today() - timedelta(days=1))):
            _, err = abm.crear("promocion", malo, self.db)
            self.assertTrue(err, malo)
        # función de otra obra
        f = consultar_uno("SELECT f.id, f.obra_id FROM funcion f WHERE estado='programada' LIMIT 1", db_path=self.db)
        otra = consultar_uno("SELECT id FROM obra WHERE id <> ? LIMIT 1", (f["obra_id"],), self.db)["id"]
        _, err = abm.crear("promocion", self.promo(obra_id=otra, funcion_id=f["id"]), self.db)
        self.assertTrue(any("no pertenece" in e for e in err))
        _, err = abm.crear("promocion", self.promo(obra_id=f["obra_id"], funcion_id=f["id"]), self.db)
        self.assertEqual(err, [])

    def test_promocion_creada_se_aplica_en_las_reglas(self):
        from core import reglas
        f = consultar_uno("""SELECT f.id FROM funcion f JOIN obra o ON o.id=f.obra_id
                              WHERE f.estado='programada' AND o.nombre='Rock en Escena' LIMIT 1""", db_path=self.db)["id"]
        abm.crear("promocion", self.promo(porcentaje=45, funcion_id=f), self.db)
        self.assertEqual(reglas.calcular_descuento(f, None, db_path=self.db)["porcentaje"], 45)
        pid = consultar_uno("SELECT id FROM promocion WHERE porcentaje=45", db_path=self.db)["id"]
        abm.actualizar("promocion", pid, self.promo(porcentaje=45, funcion_id=f, activa=False), self.db)  # desactivar
        self.assertEqual(reglas.calcular_descuento(f, None, db_path=self.db)["porcentaje"], 0)

    # ---------- cargos y empleados ----------
    def test_cargo_y_empleado(self):
        _, err = abm.crear("cargo", {"nombre": "Boletero", "departamento": "Ventas"}, self.db)   # ya existe
        self.assertTrue(err)
        cid, err = abm.crear("cargo", {"nombre": "Boletero", "departamento": "Marketing"}, self.db)
        self.assertEqual(err, [])
        emp = {"nro_documento": "40123456", "nombre": "Eva", "apellido": "Luna",
               "fecha_nacimiento": date(1995, 5, 5), "fecha_ingreso": date(2023, 1, 2), "cargo_id": cid}
        eid, err = abm.crear("empleado", emp, self.db)
        self.assertEqual(err, [])
        _, err = abm.crear("empleado", emp, self.db)                                             # documento repetido
        self.assertTrue(err)
        for malo in ({"nro_documento": "12ab"}, {"fecha_nacimiento": date(2020, 1, 1)},          # doc inválido / menor al ingresar
                     {"fecha_ingreso": date.today() + timedelta(days=3), "nro_documento": "41000000"},
                     {"cargo_id": 9999, "nro_documento": "41000001"}):
            _, err = abm.crear("empleado", {**emp, **malo}, self.db)
            self.assertTrue(err, malo)

    # ---------- geografía ----------
    def test_geografia(self):
        arg = self.id_de("pais", "nombre", "Argentina")
        _, err = abm.crear("pais", {"nombre": "ARGENTINA"}, self.db)
        self.assertTrue(err)
        cba = self.id_de("provincia", "nombre", "Córdoba")
        _, err = abm.crear("provincia", {"nombre": "Córdoba", "pais_id": arg}, self.db)          # duplicada en el mismo país
        self.assertTrue(err)
        uy = self.id_de("pais", "nombre", "Uruguay")
        _, err = abm.crear("provincia", {"nombre": "Córdoba", "pais_id": uy}, self.db)           # mismo nombre, otro país: OK
        self.assertEqual(err, [])
        _, err = abm.crear("localidad", {"nombre": "Cosquín", "codigo_postal": "5166", "provincia_id": cba}, self.db)
        self.assertEqual(err, [])
        _, err = abm.crear("localidad", {"nombre": "Cosquín", "codigo_postal": "5166", "provincia_id": cba}, self.db)
        self.assertTrue(err)
        _, err = abm.crear("localidad", {"nombre": "X", "codigo_postal": "ABC", "provincia_id": cba}, self.db)
        self.assertTrue(err)


if __name__ == "__main__":
    unittest.main(verbosity=2)
