"""Pruebas de login y permisos por rol:  python -m unittest tests.test_auth -v"""
import tempfile
import unittest
from pathlib import Path

from core.auth import autenticar_sistema, autenticar_web
from core.navegacion import MENU, menu_para, puede_acceder
from core.seed import inicializar_bd


class TestAuth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.db = Path(cls._tmp.name) / "t.db"
        inicializar_bd(cls.db)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_login_personal(self):
        s = autenticar_sistema("boletero", "boletero123", self.db)
        self.assertEqual((s["tipo"], s["rol"]), ("sistema", "boletero"))
        self.assertEqual(autenticar_sistema(" admin ", "admin123", self.db)["rol"], "administrativo")
        self.assertEqual(autenticar_sistema("gerencia", "gerencia123", self.db)["rol"], "gerencia")

    def test_login_personal_invalido(self):
        for u, p in [("boletero", "mal"), ("nadie", "x"), ("", ""), ("admin", ""), ("' OR 1=1 --", "x")]:
            self.assertIsNone(autenticar_sistema(u, p, self.db), (u, p))

    def test_login_web(self):
        s = autenticar_web("JUAN@demo.com ", "demo123", self.db)   # sin distinguir mayúsculas ni espacios
        self.assertEqual((s["tipo"], s["rol"], s["nombre"]), ("web", "cliente", "Juan Demo"))
        self.assertIsNone(autenticar_web("juan@demo.com", "otra", self.db))
        self.assertIsNone(autenticar_web("", "demo123", self.db))


class TestMenu(unittest.TestCase):
    def ids(self, rol):
        return [i["id"] for i in menu_para(rol)]

    def test_menu_por_rol(self):
        self.assertEqual(self.ids("boletero"), ["inicio", "boleteria", "cartelera"])
        self.assertEqual(self.ids("gerencia"), ["inicio", "cartelera", "informes"])
        self.assertEqual(self.ids("cliente"), ["inicio", "compra_web"])
        self.assertEqual(self.ids("administrativo"),
                         ["inicio", "boleteria", "cartelera", "obras", "socios", "maestros", "informes"])

    def test_permisos(self):
        self.assertFalse(puede_acceder("boletero", "socios"))
        self.assertFalse(puede_acceder("cliente", "informes"))
        self.assertFalse(puede_acceder("gerencia", "boleteria"))
        self.assertFalse(puede_acceder("administrativo", "compra_web"))
        self.assertFalse(puede_acceder("boletero", "no_existe"))
        self.assertTrue(puede_acceder("gerencia", "informes"))

    def test_todo_item_tiene_inicio_y_datos_completos(self):
        self.assertEqual(len({i["id"] for i in MENU}), len(MENU))   # sin ids repetidos
        for i in MENU:
            self.assertTrue(all(i[k] for k in ("id", "titulo", "icono", "modulo", "objetivo", "pantallas", "roles")))
        for rol in ("boletero", "administrativo", "gerencia", "cliente"):
            self.assertEqual(self.ids(rol)[0], "inicio")


if __name__ == "__main__":
    unittest.main(verbosity=2)
