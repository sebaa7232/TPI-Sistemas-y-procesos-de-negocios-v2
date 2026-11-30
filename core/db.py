"""Acceso a la base de datos SQLite.

Todas las pantallas y reglas de negocio usan estas funciones, así hay una
única forma de hablar con la BD (una sola fuente de verdad).
"""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "capaz.db"


def get_connection(db_path=None) -> sqlite3.Connection:
    """Abre una conexión con claves foráneas activadas y filas tipo diccionario."""
    path = Path(db_path) if db_path else DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def conexion(db_path=None):
    """Context manager: confirma (commit) si todo sale bien, deshace si hay error."""
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def consultar(sql: str, params=(), db_path=None) -> list[dict]:
    """SELECT -> lista de diccionarios."""
    with conexion(db_path) as conn:
        return [dict(f) for f in conn.execute(sql, params).fetchall()]


def consultar_uno(sql: str, params=(), db_path=None):
    """SELECT -> un diccionario o None."""
    filas = consultar(sql, params, db_path)
    return filas[0] if filas else None


def ejecutar(sql: str, params=(), db_path=None) -> int:
    """INSERT/UPDATE/DELETE -> devuelve el id insertado (lastrowid)."""
    with conexion(db_path) as conn:
        return conn.execute(sql, params).lastrowid


def obtener_config(clave: str, default=None, db_path=None):
    fila = consultar_uno("SELECT valor FROM configuracion WHERE clave = ?", (clave,), db_path)
    return fila["valor"] if fila else default


def bd_existe(db_path=None) -> bool:
    return Path(db_path or DB_PATH).exists()
