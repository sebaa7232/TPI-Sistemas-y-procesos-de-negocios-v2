"""Crea (o recrea) la base de datos con los datos demo.

Uso:   python init_db.py            -> BD con datos demo
       python init_db.py --vacia    -> solo tablas, sin datos
ATENCIÓN: borra data/capaz.db si ya existe.
"""
import sys

from core.db import DB_PATH, consultar
from core.schema import TABLAS
from core.seed import inicializar_bd

if __name__ == "__main__":
    inicializar_bd(con_datos_demo="--vacia" not in sys.argv)
    print(f"Base creada en: {DB_PATH}\n")
    for t in sorted(TABLAS):
        print(f"  {t:<16} {consultar(f'SELECT COUNT(*) n FROM {t}')[0]['n']:>4} filas")
