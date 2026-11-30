"""Datos de demostración.

Las fechas se calculan en relación al día de hoy, así la demo siempre tiene
funciones futuras y ventas pasadas sin tocar nada.

Usuarios demo (contraseñas simples, SOLO prototipo):
    boletero / boletero123    administrativo / admin123    gerencia / gerencia123
    Cliente web: juan@demo.com / demo123
"""
import random
from datetime import date, datetime, timedelta

from core.db import get_connection
from core.schema import crear_tablas

MONTO_CUOTA = 5000
DESCUENTO_SOCIO = 30
MAYORIA_EDAD = 18


# ---------- utilidades de fechas ----------
def _periodo(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def _sumar_meses(d: date, n: int) -> date:
    m = d.month - 1 + n
    return date(d.year + m // 12, m % 12 + 1, 1)


def _ins(conn, tabla: str, datos: dict) -> int:
    cols = ", ".join(datos)
    marcas = ", ".join("?" for _ in datos)
    cur = conn.execute(f"INSERT INTO {tabla} ({cols}) VALUES ({marcas})", tuple(datos.values()))
    return cur.lastrowid


# ---------- bloques de datos ----------
def _config(conn):
    for k, v in {"monto_cuota": MONTO_CUOTA, "descuento_socio_pct": DESCUENTO_SOCIO,
                 "mayoria_edad": MAYORIA_EDAD}.items():
        conn.execute("INSERT INTO configuracion VALUES (?, ?)", (k, str(v)))


def _geografia(conn) -> dict:
    ids = {}
    for p in ["Argentina", "Uruguay", "Chile", "España", "Estados Unidos", "Francia", "Reino Unido"]:
        ids[p] = _ins(conn, "pais", {"nombre": p})
    prov = {}
    for nombre in ["Córdoba", "Buenos Aires", "Santa Fe"]:
        prov[nombre] = _ins(conn, "provincia", {"nombre": nombre, "pais_id": ids["Argentina"]})
    loc = {}
    for nombre, cp, p in [("Villa Carlos Paz", "5152", "Córdoba"), ("Villa María", "5900", "Córdoba"),
                          ("Córdoba", "5000", "Córdoba"), ("La Plata", "1900", "Buenos Aires"),
                          ("Rosario", "2000", "Santa Fe")]:
        loc[nombre] = _ins(conn, "localidad", {"nombre": nombre, "codigo_postal": cp, "provincia_id": prov[p]})
    return {"pais": ids, "loc": loc}


def _catalogos(conn) -> dict:
    gen = {g: _ins(conn, "genero", {"nombre": g})
           for g in ["Comedia", "Drama", "Musical", "Infantil", "Concierto", "Stand-up"]}
    tipos = {"platea": _ins(conn, "tipo_ubicacion", {"planta": "Platea baja", "cantidad_asientos": 350}),
             "palco": _ins(conn, "tipo_ubicacion", {"planta": "Palco", "cantidad_asientos": 250})}
    # 5 salas; la 5 queda inhabilitada por mantenimiento (para mostrar la validación)
    salas = {n: _ins(conn, "sala", {"numero": n, "estado": "inhabilitada" if n == 5 else "habilitada"})
             for n in range(1, 6)}
    return {"gen": gen, "tipos": tipos, "salas": salas}


def _rrhh(conn):
    cargos = {}
    for nombre, dep in [("Gerente General", "Gerencia General"), ("Gerente Administrativo", "Gerencia Administrativa"),
                        ("Programador", "Programación"), ("Community Manager", "Marketing"),
                        ("Boletero", "Ventas"), ("Administrativo de Socios", "Socios")]:
        cargos[nombre] = _ins(conn, "cargo", {"nombre": nombre, "departamento": dep})
    for doc, nom, ape, nac, ing, cargo in [
        ("20111222", "Ricardo", "Molina", "1975-03-12", "2012-02-01", "Gerente General"),
        ("25333444", "Silvia", "Ortega", "1981-07-25", "2015-09-15", "Gerente Administrativo"),
        ("33444555", "Diego", "Paz", "1990-11-02", "2019-01-10", "Programador"),
        ("36555666", "Lucía", "Vega", "1993-05-18", "2021-03-01", "Community Manager"),
        ("38666777", "Tomás", "Acosta", "1996-09-30", "2022-12-05", "Boletero"),
    ]:
        _ins(conn, "empleado", {"nro_documento": doc, "nombre": nom, "apellido": ape,
                                "fecha_nacimiento": nac, "fecha_ingreso": ing, "cargo_id": cargos[cargo]})


def _usuarios(conn) -> dict:
    sis = {}
    for u, p, n, r in [("boletero", "boletero123", "Tomás Acosta", "boletero"),
                       ("admin", "admin123", "Silvia Ortega", "administrativo"),
                       ("gerencia", "gerencia123", "Ricardo Molina", "gerencia")]:
        sis[r] = _ins(conn, "usuario_sistema", {"usuario": u, "password": p, "nombre": n, "rol": r})
    web = {}
    for doc, nom, ape, mail, nac in [("40111222", "Juan", "Demo", "juan@demo.com", "1995-04-10"),
                                     ("41222333", "Ana", "Torres", "ana@demo.com", "1998-08-21"),
                                     ("39333444", "Pablo", "Ruiz", "pablo@demo.com", "1992-01-15")]:
        web[mail] = _ins(conn, "usuario_web", {"nro_documento": doc, "nombre": nom, "apellido": ape,
                                               "correo": mail, "password": "demo123", "fecha_nacimiento": nac})
    return {"sis": sis, "web": web}


def _socios(conn, hoy: date, loc: dict) -> dict:
    """Crea socios con cuotas desde su alta hasta el mes actual; las últimas `impagas` quedan pendientes."""
    socios = {}
    definiciones = [
        # clave, doc, nombre, apellido, nacimiento, meses desde el alta, cuotas impagas, localidad
        ("al_dia", "30111222", "María", "García", "1985-06-14", 6, 0, "Villa Carlos Paz"),
        ("deuda_3", "28999888", "Carlos", "Pérez", "1979-02-03", 5, 3, "Córdoba"),
        ("deuda_1", "32777666", "Laura", "Rodríguez", "1988-10-27", 4, 1, "Villa María"),
        ("deuda_4", "27123456", "Martín", "López", "1972-12-09", 8, 4, "Villa Carlos Paz"),
        ("nuevo", "35888999", "Sofía", "Sosa", "1994-07-07", 0, 0, "Rosario"),
    ]
    mes_actual = date(hoy.year, hoy.month, 1)
    for clave, doc, nom, ape, nac, meses, impagas, loc_n in definiciones:
        alta = _sumar_meses(mes_actual, -meses)
        sid = _ins(conn, "socio", {
            "tipo_documento": "DNI", "nro_documento": doc, "nombre": nom, "apellido": ape,
            "telefono": "3541-" + doc[-6:], "correo": f"{nom.lower()}.{ape.lower()}@mail.com".replace("í", "i").replace("á", "a").replace("ó", "o").replace("é", "e"),
            "fecha_nacimiento": nac, "localidad_id": loc[loc_n], "fecha_alta": alta.isoformat()})
        total = meses + 1
        for i in range(total):
            per = _sumar_meses(alta, i)
            pagada = i < total - impagas
            _ins(conn, "cuota", {"socio_id": sid, "periodo": _periodo(per), "monto": MONTO_CUOTA,
                                 "estado": "pagada" if pagada else "pendiente",
                                 "fecha_pago": per.isoformat() if pagada else None})
        socios[clave] = sid
    return socios


def _obras_y_funciones(conn, hoy: date, c: dict, geo: dict) -> dict:
    P = geo["pais"]
    obras = {}
    for clave, nom, gen, dire, act, pais, anio in [
        ("noches", "Noches de Verano", "Comedia", "Marcela Ibarra", "Jorge Leal, Ana Paredes, Nico Salas", "Argentina", 2024),
        ("reencuentro", "El Gran Reencuentro", "Drama", "Pablo Quiroga", "Elena Ríos, Hugo Barrios", "Argentina", 2023),
        ("rock", "Rock en Escena", "Musical", "Mark Hollis", "Cast internacional", "Estados Unidos", 2022),
        ("cena", "La Cena de los Tontos", "Comedia", "Jean Duval", "Luc Morel, Paul Girard", "Francia", 2021),
        ("magico", "Mundo Mágico", "Infantil", "Carla Benítez", "Payasos del Sol", "Argentina", 2025),
    ]:
        obras[clave] = _ins(conn, "obra", {"nombre": nom, "genero_id": c["gen"][gen], "director": dire,
                                           "actores": act, "pais_id": P[pais], "anio": anio})
    f = {}
    # clave, obra, sala, offset de días, hora, precio platea, precio palco, estado
    plan = [
        ("p1", "noches", 1, -3, "21:00", 9000, 6000, "finalizada"),
        ("p2", "rock", 2, -2, "20:30", 12000, 8000, "finalizada"),
        ("p3", "reencuentro", 3, -1, "21:30", 8000, 5500, "finalizada"),
        ("f1", "noches", 1, 1, "21:00", 9000, 6000, "programada"),
        ("f2", "noches", 2, 1, "21:00", 9000, 6000, "programada"),   # misma obra, misma hora, otra sala
        ("f3", "rock", 3, 2, "20:30", 12000, 8000, "programada"),
        ("f4", "reencuentro", 4, 2, "22:00", 8000, 5500, "programada"),
        ("f5", "cena", 1, 3, "20:00", 7500, 5000, "programada"),
        ("f6", "magico", 2, 3, "17:00", 5000, 3500, "programada"),
        ("f7", "rock", 3, 4, "21:00", 12000, 8000, "programada"),
        ("f8", "cena", 4, 5, "20:00", 7500, 5000, "cancelada"),      # cancelada por baja convocatoria
    ]
    for k, o, s, off, hora, pp, pc, est in plan:
        f[k] = _ins(conn, "funcion", {"obra_id": obras[o], "sala_id": c["salas"][s],
                                      "fecha": (hoy + timedelta(days=off)).isoformat(), "hora": hora,
                                      "precio_platea": pp, "precio_palco": pc, "estado": est})
    # Promociones: una vigente (sobre una obra) y una vencida
    _ins(conn, "promocion", {"descripcion": "Promo Verano Comedia", "porcentaje": 15,
                             "fecha_desde": (hoy - timedelta(days=10)).isoformat(),
                             "fecha_hasta": (hoy + timedelta(days=20)).isoformat(),
                             "obra_id": obras["noches"], "funcion_id": None})
    _ins(conn, "promocion", {"descripcion": "Promo Lanzamiento (vencida)", "porcentaje": 20,
                             "fecha_desde": (hoy - timedelta(days=60)).isoformat(),
                             "fecha_hasta": (hoy - timedelta(days=30)).isoformat(),
                             "obra_id": None, "funcion_id": None})
    return {"obras": obras, "func": f}


def _ventas_historicas(conn, hoy: date, c: dict, u: dict, socios: dict, f: dict, semilla: int = 42):
    """Ventas de las 3 funciones ya realizadas (mezcla de boletería y web) para que el informe tenga datos."""
    rnd = random.Random(semilla)
    usados = set()
    web_ids = list(u["web"].values())
    for k in ("p1", "p2", "p3"):
        fid = f[k]
        fn = conn.execute("SELECT * FROM funcion WHERE id = ?", (fid,)).fetchone()
        for _ in range(rnd.randint(7, 10)):
            canal = rnd.choice(["boleteria", "boleteria", "web"])
            cant = rnd.randint(1, 4)
            tipo_k = rnd.choice(["platea", "platea", "palco"])
            tipo_id = c["tipos"][tipo_k]
            max_a = 350 if tipo_k == "platea" else 250
            precio = fn["precio_platea"] if tipo_k == "platea" else fn["precio_palco"]
            asientos = []
            while len(asientos) < cant:
                n = rnd.randint(1, max_a)
                if (fid, tipo_id, n) not in usados:
                    usados.add((fid, tipo_id, n))
                    asientos.append(n)
            subtotal = precio * cant
            socio_id, pct, motivo = None, 0, None
            if canal == "boleteria" and rnd.random() < 0.35:
                socio_id, pct, motivo = socios["al_dia"], DESCUENTO_SOCIO, "Socio al día"
            desc = round(subtotal * pct / 100, 2)
            fecha_hora = f"{fn['fecha']} {rnd.randint(10, 19):02d}:{rnd.randint(0, 59):02d}:00"
            vid = _ins(conn, "venta", {
                "fecha_hora": fecha_hora, "canal": canal, "funcion_id": fid, "socio_id": socio_id,
                "usuario_web_id": rnd.choice(web_ids) if canal == "web" else None,
                "usuario_sistema_id": u["sis"]["boletero"] if canal == "boleteria" else None,
                "cliente_documento": str(rnd.randint(20000000, 45000000)) if canal == "boleteria" else None,
                "subtotal": subtotal, "descuento_pct": pct, "descuento_monto": desc, "motivo_descuento": motivo,
                "total": subtotal - desc,
                "forma_pago": rnd.choice(["Efectivo", "Débito", "Crédito"]) if canal == "boleteria" else "Plataforma externa",
                "estado": "pagada"})
            for i, n in enumerate(asientos, 1):
                _ins(conn, "entrada", {"venta_id": vid, "funcion_id": fid, "tipo_ubicacion_id": tipo_id,
                                       "numero_asiento": n, "precio": precio, "codigo": f"CP{vid:06d}-{i:02d}"})


def cargar_datos_demo(conn, hoy: date | None = None) -> None:
    hoy = hoy or date.today()
    _config(conn)
    geo = _geografia(conn)
    cat = _catalogos(conn)
    _rrhh(conn)
    usr = _usuarios(conn)
    socios = _socios(conn, hoy, geo["loc"])
    prog = _obras_y_funciones(conn, hoy, cat, geo)
    _ventas_historicas(conn, hoy, cat, usr, socios, prog["func"])


def inicializar_bd(db_path=None, con_datos_demo: bool = True) -> None:
    """Borra y recrea la BD completa. Punto de entrada para `python init_db.py`."""
    from core.schema import recrear_bd
    recrear_bd(db_path)
    conn = get_connection(db_path)
    try:
        if con_datos_demo:
            cargar_datos_demo(conn)
        conn.commit()
    finally:
        conn.close()
