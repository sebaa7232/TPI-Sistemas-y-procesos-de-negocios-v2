"""ABM genérico (Alta, Modificación, Consulta) para los maestros de soporte (Parte 4).

Cada catálogo se describe de forma DECLARATIVA en `ENTIDADES` (campos, tipos, validaciones,
listado). Las mismas funciones (`crear`, `actualizar`, `listar`, ...) sirven para todos, y la
pantalla `vistas/maestros.py` dibuja los formularios leyendo esa descripción. Así no se repite código.

No hay baja física: el alcance de la 3ra entrega es Registrar / Actualizar / Consultar.
(Las promociones se desactivan con el campo `activa`; las salas con su estado.)
Este módulo no depende de Streamlit, por eso se puede probar solo.
"""
import re
import sqlite3
from datetime import date

from core import reglas
from core.db import conexion, consultar, consultar_uno

TIPOS = ("texto", "entero", "decimal", "fecha", "select_fk", "select_fijo", "bool")


# =====================================================================
# Validaciones propias de cada catálogo: fn(datos, id_actual, db_path) -> lista de errores
# =====================================================================
def _v_tipo_ubicacion(d, id_actual, db_path):
    if id_actual and d.get("cantidad_asientos"):
        r = consultar_uno("""SELECT MAX(numero_asiento) m FROM entrada
                             WHERE tipo_ubicacion_id = ? AND estado = 'valida'""", (id_actual,), db_path)
        if r and r["m"] and d["cantidad_asientos"] < r["m"]:
            return [f"No se puede reducir la capacidad a {d['cantidad_asientos']}: hay entradas vendidas "
                    f"hasta el asiento {r['m']}."]
    return []


def _v_promocion(d, id_actual, db_path):
    err = []
    if d.get("fecha_desde") and d.get("fecha_hasta") and d["fecha_hasta"] < d["fecha_desde"]:
        err.append("La fecha 'Hasta' no puede ser anterior a 'Desde'.")
    if d.get("funcion_id") and d.get("obra_id"):
        f = consultar_uno("SELECT obra_id FROM funcion WHERE id = ?", (d["funcion_id"],), db_path)
        if f and f["obra_id"] != d["obra_id"]:
            err.append("La función elegida no pertenece a la obra elegida.")
    return err


def _v_empleado(d, id_actual, db_path):
    err, hoy = [], date.today().isoformat()
    nac, ing = d.get("fecha_nacimiento"), d.get("fecha_ingreso")
    if nac and nac >= hoy:
        err.append("La fecha de nacimiento debe ser anterior a hoy.")
    if ing and ing > hoy:
        err.append("La fecha de ingreso no puede ser futura.")
    if nac and ing and nac < ing and not reglas.es_mayor_de_edad(nac, ing, db_path):
        err.append("El empleado debe ser mayor de edad a la fecha de ingreso.")
    elif nac and ing and nac >= ing:
        err.append("La fecha de ingreso debe ser posterior al nacimiento.")
    return err


# Avisos (no bloquean): fn(anterior, nuevo, db_path) -> lista de textos
def _a_sala(anterior, nuevo, db_path):
    if anterior["estado"] == "habilitada" and nuevo["estado"] == "inhabilitada":
        sala = consultar_uno("SELECT id FROM sala WHERE numero = ?", (nuevo["numero"],), db_path)
        afectadas = reglas.funciones_afectadas_por_sala(sala["id"], db_path=db_path) if sala else []
        if afectadas:
            lista = ", ".join(f"{f['obra']} ({f['fecha']} {f['hora']})" for f in afectadas)
            return [f"La sala {nuevo['numero']} tiene {len(afectadas)} función(es) futura(s): {lista}. "
                    "No se podrán vender entradas hasta que se rehabilite o se reprogramen."]
    return []


# =====================================================================
# Definición de catálogos
# =====================================================================
ENTIDADES = {
    "genero": {
        "titulo": "Géneros", "singular": "género", "icono": "🎭", "pantalla": "P03", "tabla": "genero",
        "objetivo": "Administrar los géneros con los que se clasifican las obras.",
        "campos": [{"nombre": "nombre", "etiqueta": "Nombre", "tipo": "texto", "requerido": True, "max": 50}],
        "unicos": [("nombre",)],
        "listado": 'SELECT id AS "ID", nombre AS "Nombre" FROM genero ORDER BY nombre',
        "etiqueta_sql": "SELECT id, nombre AS etiqueta FROM genero ORDER BY nombre",
    },
    "tipo_ubicacion": {
        "titulo": "Tipos de ubicación", "singular": "tipo de ubicación", "icono": "💺", "pantalla": "P04",
        "tabla": "tipo_ubicacion",
        "objetivo": "Administrar las plantas del teatro (platea baja, palco) y su cantidad de asientos.",
        "nota": "Las funciones tienen precio de platea y de palco: cualquier planta nueva usa el precio de platea.",
        "campos": [
            {"nombre": "planta", "etiqueta": "Planta", "tipo": "texto", "requerido": True, "max": 40},
            {"nombre": "cantidad_asientos", "etiqueta": "Cantidad de asientos", "tipo": "entero",
             "requerido": True, "min": 1, "max": 2000, "default": 100}],
        "unicos": [("planta",)], "validar": _v_tipo_ubicacion,
        "listado": 'SELECT id AS "ID", planta AS "Planta", cantidad_asientos AS "Asientos" FROM tipo_ubicacion ORDER BY id',
        "etiqueta_sql": "SELECT id, planta AS etiqueta FROM tipo_ubicacion ORDER BY id",
    },
    "sala": {
        "titulo": "Salas", "singular": "sala", "icono": "🚪", "pantalla": "P05", "tabla": "sala",
        "objetivo": "Administrar las salas y su estado (habilitada o inhabilitada por mantenimiento).",
        "campos": [
            {"nombre": "numero", "etiqueta": "Número de sala", "tipo": "entero", "requerido": True,
             "min": 1, "max": 99, "default": 6},
            {"nombre": "estado", "etiqueta": "Estado", "tipo": "select_fijo", "requerido": True,
             "opciones": ["habilitada", "inhabilitada"], "default": "habilitada"}],
        "unicos": [("numero",)], "avisos": _a_sala,
        "listado": 'SELECT id AS "ID", numero AS "Sala", estado AS "Estado" FROM sala ORDER BY numero',
        "etiqueta_sql": "SELECT id, 'Sala ' || numero || ' (' || estado || ')' AS etiqueta FROM sala ORDER BY numero",
    },
    "promocion": {
        "titulo": "Promociones", "singular": "promoción", "icono": "🏷️", "pantalla": "P06", "tabla": "promocion",
        "objetivo": "Administrar promociones: porcentaje, vigencia y alcance (general, por obra o por función).",
        "nota": "Si elegís obra y función, la función debe ser de esa obra. Sin ninguna de las dos, la promoción es general. "
                "Si un socio al día también tiene derecho a su descuento, se aplica el mayor (no se suman).",
        "campos": [
            {"nombre": "descripcion", "etiqueta": "Descripción", "tipo": "texto", "requerido": True, "max": 80},
            {"nombre": "porcentaje", "etiqueta": "Porcentaje de descuento (%)", "tipo": "decimal",
             "requerido": True, "min": 0.01, "max": 100.0, "default": 10.0},
            {"nombre": "fecha_desde", "etiqueta": "Vigente desde", "tipo": "fecha", "requerido": True, "default": "hoy"},
            {"nombre": "fecha_hasta", "etiqueta": "Vigente hasta", "tipo": "fecha", "requerido": True, "default": "hoy+30"},
            {"nombre": "obra_id", "etiqueta": "Obra (opcional)", "tipo": "select_fk", "tabla_fk": "obra",
             "sql": "SELECT id, nombre AS etiqueta FROM obra ORDER BY nombre"},
            {"nombre": "funcion_id", "etiqueta": "Función (opcional)", "tipo": "select_fk", "tabla_fk": "funcion",
             "sql": """SELECT f.id, o.nombre || ' – ' || f.fecha || ' ' || f.hora || ' (sala ' || s.numero || ')' AS etiqueta
                       FROM funcion f JOIN obra o ON o.id = f.obra_id JOIN sala s ON s.id = f.sala_id
                       WHERE f.estado <> 'cancelada' ORDER BY f.fecha, f.hora"""},
            {"nombre": "activa", "etiqueta": "Activa", "tipo": "bool", "default": True}],
        "validar": _v_promocion,
        "listado": """
            SELECT p.id AS "ID", p.descripcion AS "Descripción", p.porcentaje AS "%",
                   p.fecha_desde AS "Desde", p.fecha_hasta AS "Hasta",
                   CASE WHEN p.funcion_id IS NOT NULL THEN 'Función: ' || fo.nombre || ' ' || f.fecha || ' ' || f.hora
                        WHEN p.obra_id IS NOT NULL THEN 'Obra: ' || o.nombre ELSE 'General' END AS "Alcance",
                   CASE WHEN p.activa = 0 THEN 'Inactiva'
                        WHEN date('now', 'localtime') < p.fecha_desde THEN 'Futura'
                        WHEN date('now', 'localtime') > p.fecha_hasta THEN 'Vencida'
                        ELSE 'Vigente' END AS "Estado"
            FROM promocion p LEFT JOIN obra o ON o.id = p.obra_id
            LEFT JOIN funcion f ON f.id = p.funcion_id LEFT JOIN obra fo ON fo.id = f.obra_id
            ORDER BY p.fecha_hasta DESC, p.id DESC""",
        "etiqueta_sql": "SELECT id, descripcion || ' (' || porcentaje || '%)' AS etiqueta FROM promocion ORDER BY id DESC",
    },
    "obra": {
        "titulo": "Obras", "singular": "obra", "icono": "🎭", "pantalla": "P09", "tabla": "obra",
        "en_maestros": False,   # se administra desde su propia sección (vistas/obras.py)
        "objetivo": "Registrar y consultar las obras: nombre, género, director, actores principales, país y año.",
        "campos": [
            {"nombre": "nombre", "etiqueta": "Nombre de la obra", "tipo": "texto", "requerido": True, "max": 100},
            {"nombre": "genero_id", "etiqueta": "Género", "tipo": "select_fk", "requerido": True, "tabla_fk": "genero",
             "sql": "SELECT id, nombre AS etiqueta FROM genero ORDER BY nombre"},
            {"nombre": "director", "etiqueta": "Director", "tipo": "texto", "requerido": True, "max": 80},
            {"nombre": "actores", "etiqueta": "Actores principales", "tipo": "texto", "requerido": True, "max": 200},
            {"nombre": "pais_id", "etiqueta": "País de origen", "tipo": "select_fk", "requerido": True, "tabla_fk": "pais",
             "sql": "SELECT id, nombre AS etiqueta FROM pais ORDER BY nombre"},
            {"nombre": "anio", "etiqueta": "Año de realización", "tipo": "entero", "requerido": True,
             "min": 1800, "max": date.today().year + 1, "default": date.today().year}],
        "unicos": [("nombre", "anio")],
        "listado": """SELECT o.id AS "ID", o.nombre AS "Obra", g.nombre AS "Género", o.director AS "Director",
                             o.actores AS "Actores principales", p.nombre AS "País", o.anio AS "Año",
                             (SELECT COUNT(*) FROM funcion f WHERE f.obra_id = o.id) AS "Funciones"
                      FROM obra o JOIN genero g ON g.id = o.genero_id JOIN pais p ON p.id = o.pais_id
                      ORDER BY o.nombre""",
        "etiqueta_sql": "SELECT id, nombre || ' (' || anio || ')' AS etiqueta FROM obra ORDER BY nombre",
    },
    "cargo": {
        "titulo": "Cargos", "singular": "cargo", "icono": "🪪", "pantalla": "P07", "tabla": "cargo",
        "objetivo": "Administrar los cargos y el departamento al que pertenecen.",
        "campos": [
            {"nombre": "nombre", "etiqueta": "Cargo", "tipo": "texto", "requerido": True, "max": 60},
            {"nombre": "departamento", "etiqueta": "Departamento", "tipo": "texto", "requerido": True, "max": 60}],
        "unicos": [("nombre", "departamento")],
        "listado": 'SELECT id AS "ID", nombre AS "Cargo", departamento AS "Departamento" FROM cargo ORDER BY departamento, nombre',
        "etiqueta_sql": "SELECT id, nombre || ' – ' || departamento AS etiqueta FROM cargo ORDER BY departamento, nombre",
    },
    "empleado": {
        "titulo": "RR HH (empleados)", "singular": "empleado", "icono": "🧑‍💼", "pantalla": "P07", "tabla": "empleado",
        "objetivo": "Registrar y consultar el personal del teatro y su cargo.",
        "campos": [
            {"nombre": "nro_documento", "etiqueta": "Nº de documento", "tipo": "texto", "requerido": True,
             "patron": r"\d{6,9}", "patron_msg": "El documento debe tener entre 6 y 9 dígitos, sin puntos."},
            {"nombre": "nombre", "etiqueta": "Nombre", "tipo": "texto", "requerido": True, "max": 60},
            {"nombre": "apellido", "etiqueta": "Apellido", "tipo": "texto", "requerido": True, "max": 60},
            {"nombre": "fecha_nacimiento", "etiqueta": "Fecha de nacimiento", "tipo": "fecha",
             "requerido": True, "default": "1990-01-01"},
            {"nombre": "fecha_ingreso", "etiqueta": "Fecha de ingreso", "tipo": "fecha", "requerido": True, "default": "hoy"},
            {"nombre": "cargo_id", "etiqueta": "Cargo", "tipo": "select_fk", "requerido": True, "tabla_fk": "cargo",
             "sql": "SELECT id, nombre || ' – ' || departamento AS etiqueta FROM cargo ORDER BY departamento, nombre"}],
        "unicos": [("nro_documento",)], "validar": _v_empleado,
        "listado": """SELECT e.id AS "ID", e.nro_documento AS "Documento", e.apellido AS "Apellido", e.nombre AS "Nombre",
                             c.nombre || ' – ' || c.departamento AS "Cargo", e.fecha_nacimiento AS "Nacimiento",
                             e.fecha_ingreso AS "Ingreso"
                      FROM empleado e JOIN cargo c ON c.id = e.cargo_id ORDER BY e.apellido, e.nombre""",
        "etiqueta_sql": "SELECT id, apellido || ', ' || nombre || ' (' || nro_documento || ')' AS etiqueta FROM empleado ORDER BY apellido, nombre",
    },
    "pais": {
        "titulo": "Países", "singular": "país", "icono": "🌎", "pantalla": "P08", "tabla": "pais",
        "objetivo": "Administrar los países (origen de las obras y datos geográficos).",
        "campos": [{"nombre": "nombre", "etiqueta": "Nombre del país", "tipo": "texto", "requerido": True, "max": 60}],
        "unicos": [("nombre",)],
        "listado": 'SELECT id AS "ID", nombre AS "País" FROM pais ORDER BY nombre',
        "etiqueta_sql": "SELECT id, nombre AS etiqueta FROM pais ORDER BY nombre",
    },
    "provincia": {
        "titulo": "Provincias", "singular": "provincia", "icono": "🗺️", "pantalla": "P08", "tabla": "provincia",
        "objetivo": "Administrar las provincias de cada país.",
        "campos": [
            {"nombre": "nombre", "etiqueta": "Nombre de la provincia", "tipo": "texto", "requerido": True, "max": 60},
            {"nombre": "pais_id", "etiqueta": "País", "tipo": "select_fk", "requerido": True, "tabla_fk": "pais",
             "sql": "SELECT id, nombre AS etiqueta FROM pais ORDER BY nombre"}],
        "unicos": [("nombre", "pais_id")],
        "listado": """SELECT p.id AS "ID", p.nombre AS "Provincia", pa.nombre AS "País"
                      FROM provincia p JOIN pais pa ON pa.id = p.pais_id ORDER BY pa.nombre, p.nombre""",
        "etiqueta_sql": """SELECT p.id, p.nombre || ' (' || pa.nombre || ')' AS etiqueta
                           FROM provincia p JOIN pais pa ON pa.id = p.pais_id ORDER BY pa.nombre, p.nombre""",
    },
    "localidad": {
        "titulo": "Localidades", "singular": "localidad", "icono": "📍", "pantalla": "P08", "tabla": "localidad",
        "objetivo": "Administrar las localidades con su código postal y provincia.",
        "campos": [
            {"nombre": "nombre", "etiqueta": "Nombre de la localidad", "tipo": "texto", "requerido": True, "max": 80},
            {"nombre": "codigo_postal", "etiqueta": "Código postal", "tipo": "texto", "requerido": True,
             "patron": r"[A-Za-z]?\d{4}[A-Za-z]{0,3}", "patron_msg": "Código postal inválido (ej.: 5152)."},
            {"nombre": "provincia_id", "etiqueta": "Provincia", "tipo": "select_fk", "requerido": True,
             "tabla_fk": "provincia",
             "sql": """SELECT p.id, p.nombre || ' (' || pa.nombre || ')' AS etiqueta
                       FROM provincia p JOIN pais pa ON pa.id = p.pais_id ORDER BY pa.nombre, p.nombre"""}],
        "unicos": [("nombre", "provincia_id")],
        "listado": """SELECT l.id AS "ID", l.nombre AS "Localidad", l.codigo_postal AS "CP", p.nombre AS "Provincia",
                             pa.nombre AS "País"
                      FROM localidad l JOIN provincia p ON p.id = l.provincia_id JOIN pais pa ON pa.id = p.pais_id
                      ORDER BY pa.nombre, p.nombre, l.nombre""",
        "etiqueta_sql": """SELECT l.id, l.nombre || ' (' || l.codigo_postal || ')' AS etiqueta
                           FROM localidad l ORDER BY l.nombre""",
    },
}


# =====================================================================
# Lectura
# =====================================================================
def listar(clave: str, db_path=None) -> list[dict]:
    return consultar(ENTIDADES[clave]["listado"], db_path=db_path)


def opciones_registro(clave: str, db_path=None) -> list[tuple]:
    """[(id, etiqueta), ...] para elegir qué registro modificar."""
    return [(r["id"], r["etiqueta"]) for r in consultar(ENTIDADES[clave]["etiqueta_sql"], db_path=db_path)]


def opciones_campo(campo: dict, db_path=None) -> list[tuple]:
    """Opciones de un campo select_fk (lista de (id, etiqueta)) o select_fijo (lista de (valor, valor))."""
    if campo["tipo"] == "select_fk":
        return [(r["id"], r["etiqueta"]) for r in consultar(campo["sql"], db_path=db_path)]
    return [(o, o) for o in campo["opciones"]]


def obtener(clave: str, registro_id: int, db_path=None):
    return consultar_uno(f"SELECT * FROM {ENTIDADES[clave]['tabla']} WHERE id = ?", (registro_id,), db_path)


# =====================================================================
# Validación y normalización
# =====================================================================
def _normalizar(campo: dict, valor, db_path):
    """Devuelve (valor_limpio, error|None)."""
    etq, tipo = campo["etiqueta"], campo["tipo"]
    if tipo == "bool":
        return (1 if valor else 0), None
    vacio = valor is None or (isinstance(valor, str) and not valor.strip())
    if vacio:
        return None, (f"{etq}: es obligatorio." if campo.get("requerido") else None)
    try:
        if tipo == "texto":
            v = str(valor).strip()
            if campo.get("max") and len(v) > campo["max"]:
                return None, f"{etq}: máximo {campo['max']} caracteres."
            if campo.get("patron") and not re.fullmatch(campo["patron"], v):
                return None, f"{etq}: {campo.get('patron_msg', 'formato inválido.')}"
            return v, None
        if tipo in ("entero", "decimal"):
            if isinstance(valor, float) and tipo == "entero" and not valor.is_integer():
                return None, f"{etq}: debe ser un número entero."
            v = int(valor) if tipo == "entero" else float(valor)
            if campo.get("min") is not None and v < campo["min"]:
                return None, f"{etq}: no puede ser menor a {campo['min']}."
            if campo.get("max") is not None and v > campo["max"]:
                return None, f"{etq}: no puede ser mayor a {campo['max']}."
            return v, None
        if tipo == "fecha":
            return reglas._a_fecha(valor).isoformat(), None
        if tipo == "select_fk":
            v = int(valor)
            if not consultar_uno(f"SELECT 1 x FROM {campo['tabla_fk']} WHERE id = ?", (v,), db_path):
                return None, f"{etq}: el valor elegido no existe."
            return v, None
        if tipo == "select_fijo":
            if valor not in campo["opciones"]:
                return None, f"{etq}: valor no permitido."
            return valor, None
    except (ValueError, TypeError):
        return None, f"{etq}: valor inválido."
    return None, f"{etq}: tipo de campo desconocido."


def validar(clave: str, datos: dict, id_actual=None, db_path=None):
    """Devuelve (datos_limpios, errores). Chequea tipos, obligatorios, rangos, únicos y reglas propias."""
    e = ENTIDADES[clave]
    limpios, errores = {}, []
    for c in e["campos"]:
        v, err = _normalizar(c, datos.get(c["nombre"]), db_path)
        limpios[c["nombre"]] = v
        if err:
            errores.append(err)
    if errores:
        return limpios, errores
    etiquetas = {c["nombre"]: c["etiqueta"] for c in e["campos"]}
    for cols in e.get("unicos", []):
        cond = " AND ".join(f"lower({c}) = lower(?)" if isinstance(limpios[c], str) else f"{c} = ?" for c in cols)
        hay = consultar_uno(f"SELECT 1 x FROM {e['tabla']} WHERE {cond} AND id <> ?",
                            tuple(limpios[c] for c in cols) + (id_actual or -1,), db_path)
        if hay:
            errores.append(f"Ya existe un/a {e['singular']} con el mismo " + " y ".join(etiquetas[c].lower() for c in cols) + ".")
    if e.get("validar"):
        errores += e["validar"](limpios, id_actual, db_path)
    return limpios, errores


# =====================================================================
# Escritura
# =====================================================================
def crear(clave: str, datos: dict, db_path=None):
    """Alta. Devuelve (id_nuevo | None, errores)."""
    e = ENTIDADES[clave]
    limpios, errores = validar(clave, datos, None, db_path)
    if errores:
        return None, errores
    cols = list(limpios)
    try:
        with conexion(db_path) as conn:
            cur = conn.execute(f"INSERT INTO {e['tabla']} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                               tuple(limpios[c] for c in cols))
            return cur.lastrowid, []
    except sqlite3.IntegrityError:
        return None, ["No se pudo guardar: los datos duplican o contradicen otro registro."]


def actualizar(clave: str, registro_id: int, datos: dict, db_path=None):
    """Modificación. Devuelve (ok, errores, avisos). Los avisos no bloquean (ej.: sala con funciones futuras)."""
    e = ENTIDADES[clave]
    anterior = obtener(clave, registro_id, db_path)
    if not anterior:
        return False, ["El registro no existe."], []
    limpios, errores = validar(clave, datos, registro_id, db_path)
    if errores:
        return False, errores, []
    cols = list(limpios)
    try:
        with conexion(db_path) as conn:
            conn.execute(f"UPDATE {e['tabla']} SET {', '.join(c + ' = ?' for c in cols)} WHERE id = ?",
                         tuple(limpios[c] for c in cols) + (registro_id,))
    except sqlite3.IntegrityError:
        return False, ["No se pudo guardar: los datos duplican o contradicen otro registro."], []
    avisos = e["avisos"](anterior, limpios, db_path) if e.get("avisos") else []
    return True, [], avisos
