"""Definición del modelo de datos (tablas) de CaPaz S.A.

Convenciones:
- Fechas en texto ISO: 'YYYY-MM-DD'. Horas 'HH:MM'. Fecha-hora 'YYYY-MM-DD HH:MM:SS'.
- Períodos de cuota como 'YYYY-MM'.
- Estados como texto con CHECK para evitar valores inválidos.
"""
from pathlib import Path

from core.db import DB_PATH, get_connection

SCHEMA = """
-- ============ Geografía ============
CREATE TABLE pais (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre  TEXT NOT NULL UNIQUE
);
CREATE TABLE provincia (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre   TEXT NOT NULL,
    pais_id  INTEGER NOT NULL REFERENCES pais(id),
    UNIQUE (nombre, pais_id)
);
CREATE TABLE localidad (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre        TEXT NOT NULL,
    codigo_postal TEXT NOT NULL,
    provincia_id  INTEGER NOT NULL REFERENCES provincia(id),
    UNIQUE (nombre, provincia_id)
);

-- ============ Catálogos del teatro ============
CREATE TABLE genero (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre  TEXT NOT NULL UNIQUE
);
-- Tipo de ubicación = planta: 'Platea baja' (350) y 'Palco' (250)
CREATE TABLE tipo_ubicacion (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    planta            TEXT NOT NULL UNIQUE,
    cantidad_asientos INTEGER NOT NULL CHECK (cantidad_asientos > 0)
);
CREATE TABLE sala (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    numero  INTEGER NOT NULL UNIQUE,
    estado  TEXT NOT NULL DEFAULT 'habilitada'
            CHECK (estado IN ('habilitada', 'inhabilitada'))
);

-- ============ Programación ============
CREATE TABLE obra (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre     TEXT NOT NULL,
    genero_id  INTEGER NOT NULL REFERENCES genero(id),
    director   TEXT NOT NULL,
    actores    TEXT NOT NULL,
    pais_id    INTEGER NOT NULL REFERENCES pais(id),
    anio       INTEGER NOT NULL
);
CREATE TABLE funcion (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    obra_id        INTEGER NOT NULL REFERENCES obra(id),
    sala_id        INTEGER NOT NULL REFERENCES sala(id),
    fecha          TEXT NOT NULL,
    hora           TEXT NOT NULL,
    precio_platea  REAL NOT NULL CHECK (precio_platea >= 0),
    precio_palco   REAL NOT NULL CHECK (precio_palco >= 0),
    estado         TEXT NOT NULL DEFAULT 'programada'
                   CHECK (estado IN ('programada', 'cancelada', 'finalizada'))
);
-- Una sala no puede tener dos funciones activas a la misma fecha y hora
CREATE UNIQUE INDEX ux_funcion_sala_horario
    ON funcion (sala_id, fecha, hora) WHERE estado <> 'cancelada';

-- Promoción: si obra_id y funcion_id son NULL aplica a todo; si no, al alcance indicado
CREATE TABLE promocion (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    descripcion  TEXT NOT NULL,
    porcentaje   REAL NOT NULL CHECK (porcentaje > 0 AND porcentaje <= 100),
    fecha_desde  TEXT NOT NULL,
    fecha_hasta  TEXT NOT NULL,
    obra_id      INTEGER REFERENCES obra(id),
    funcion_id   INTEGER REFERENCES funcion(id),
    activa       INTEGER NOT NULL DEFAULT 1 CHECK (activa IN (0, 1))
);

-- ============ Recursos humanos ============
CREATE TABLE cargo (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre        TEXT NOT NULL,
    departamento  TEXT NOT NULL,
    UNIQUE (nombre, departamento)
);
CREATE TABLE empleado (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    nro_documento     TEXT NOT NULL UNIQUE,
    nombre            TEXT NOT NULL,
    apellido          TEXT NOT NULL,
    fecha_nacimiento  TEXT NOT NULL,
    fecha_ingreso     TEXT NOT NULL,
    cargo_id          INTEGER NOT NULL REFERENCES cargo(id)
);

-- ============ Socios ============
CREATE TABLE socio (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo_documento    TEXT NOT NULL DEFAULT 'DNI',
    nro_documento     TEXT NOT NULL,
    nombre            TEXT NOT NULL,
    apellido          TEXT NOT NULL,
    telefono          TEXT,
    correo            TEXT,
    fecha_nacimiento  TEXT NOT NULL,
    localidad_id      INTEGER REFERENCES localidad(id),
    fecha_alta        TEXT NOT NULL,
    estado            TEXT NOT NULL DEFAULT 'activo' CHECK (estado IN ('activo', 'baja')),
    UNIQUE (tipo_documento, nro_documento)
);
CREATE TABLE recibo (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    socio_id     INTEGER NOT NULL REFERENCES socio(id),
    fecha_hora   TEXT NOT NULL,
    monto_total  REAL NOT NULL,
    detalle      TEXT
);
-- Una fila por socio y período mensual. 'pendiente' = deuda.
CREATE TABLE cuota (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    socio_id    INTEGER NOT NULL REFERENCES socio(id),
    periodo     TEXT NOT NULL,
    monto       REAL NOT NULL,
    estado      TEXT NOT NULL DEFAULT 'pendiente' CHECK (estado IN ('pendiente', 'pagada')),
    fecha_pago  TEXT,
    recibo_id   INTEGER REFERENCES recibo(id),
    UNIQUE (socio_id, periodo)
);

-- ============ Usuarios ============
-- Usuarios internos (boletero / administrativo / gerencia). Contraseña en texto plano: SOLO prototipo.
CREATE TABLE usuario_sistema (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario   TEXT NOT NULL UNIQUE,
    password  TEXT NOT NULL,
    nombre    TEXT NOT NULL,
    rol       TEXT NOT NULL CHECK (rol IN ('boletero', 'administrativo', 'gerencia'))
);
-- Clientes de la venta web
CREATE TABLE usuario_web (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo_documento    TEXT NOT NULL DEFAULT 'DNI',
    nro_documento     TEXT NOT NULL UNIQUE,
    nombre            TEXT NOT NULL,
    apellido          TEXT NOT NULL,
    correo            TEXT NOT NULL UNIQUE,
    password          TEXT NOT NULL,
    fecha_nacimiento  TEXT NOT NULL
);

-- ============ Ventas ============
CREATE TABLE venta (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha_hora         TEXT NOT NULL,
    canal              TEXT NOT NULL CHECK (canal IN ('boleteria', 'web')),
    funcion_id         INTEGER NOT NULL REFERENCES funcion(id),
    socio_id           INTEGER REFERENCES socio(id),          -- si se le aplicó beneficio de socio
    usuario_web_id     INTEGER REFERENCES usuario_web(id),    -- solo canal web
    usuario_sistema_id INTEGER REFERENCES usuario_sistema(id),-- boletero que vendió
    cliente_documento  TEXT,                                  -- documento del cliente en boletería
    subtotal           REAL NOT NULL,
    descuento_pct      REAL NOT NULL DEFAULT 0,
    descuento_monto    REAL NOT NULL DEFAULT 0,
    motivo_descuento   TEXT,                                  -- 'Socio al día' / nombre de promoción
    total              REAL NOT NULL,
    forma_pago         TEXT NOT NULL,
    estado             TEXT NOT NULL DEFAULT 'pagada'
                       CHECK (estado IN ('pendiente_pago', 'pagada', 'rechazada', 'anulada'))
);
CREATE TABLE entrada (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    venta_id          INTEGER NOT NULL REFERENCES venta(id),
    funcion_id        INTEGER NOT NULL REFERENCES funcion(id),
    tipo_ubicacion_id INTEGER NOT NULL REFERENCES tipo_ubicacion(id),
    numero_asiento    INTEGER NOT NULL CHECK (numero_asiento > 0),
    precio            REAL NOT NULL,
    codigo            TEXT NOT NULL UNIQUE,
    estado            TEXT NOT NULL DEFAULT 'valida' CHECK (estado IN ('valida', 'anulada'))
);
-- CLAVE: impide vender dos veces el mismo asiento de la misma función
CREATE UNIQUE INDEX ux_entrada_asiento
    ON entrada (funcion_id, tipo_ubicacion_id, numero_asiento) WHERE estado = 'valida';

-- Registro del "envío" de tickets electrónicos (simulado, no se manda correo real)
CREATE TABLE envio_correo (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    venta_id      INTEGER NOT NULL REFERENCES venta(id),
    destinatario  TEXT NOT NULL,
    asunto        TEXT NOT NULL,
    fecha_hora    TEXT NOT NULL
);

-- ============ Parámetros ============
CREATE TABLE configuracion (
    clave  TEXT PRIMARY KEY,
    valor  TEXT NOT NULL
);
"""

# Todas las tablas (orden de borrado seguro: primero las que dependen de otras)
TABLAS = [
    "envio_correo", "entrada", "venta", "usuario_web", "usuario_sistema",
    "cuota", "recibo", "socio", "empleado", "cargo", "promocion", "funcion",
    "obra", "sala", "tipo_ubicacion", "genero", "localidad", "provincia", "pais",
    "configuracion",
]


def crear_tablas(conn) -> None:
    conn.executescript(SCHEMA)


def borrar_bd(db_path=None) -> None:
    p = Path(db_path or DB_PATH)
    if p.exists():
        p.unlink()


def recrear_bd(db_path=None) -> None:
    """Borra el archivo y crea todas las tablas vacías."""
    borrar_bd(db_path)
    conn = get_connection(db_path)
    try:
        crear_tablas(conn)
        conn.commit()
    finally:
        conn.close()
