"""Menú de la aplicación y permisos por rol (sin dependencias de Streamlit, así se puede probar).

Roles: boletero, administrativo, gerencia (personal) y cliente (compra web).
Cada ítem del menú apunta a un módulo en `vistas/<modulo>.py` que debe exponer `mostrar(sesion)`.
Si el módulo todavía no existe, la app muestra una pantalla "se construye en la Parte N".
"""

ROL_LABEL = {
    "boletero": "Boletero",
    "administrativo": "Personal administrativo",
    "gerencia": "Gerencia",
    "cliente": "Cliente web",
}

PERSONAL = {"boletero", "administrativo", "gerencia"}

MENU = [
    {"id": "inicio", "titulo": "Inicio", "icono": "🏠", "modulo": "inicio", "parte": 3,
     "roles": PERSONAL | {"cliente"}, "pantallas": ["P02"],
     "objetivo": "Panel principal con resumen y acceso a las secciones del rol."},
    {"id": "boleteria", "titulo": "Venta en boletería", "icono": "🎟️", "modulo": "boleteria", "parte": 7,
     "roles": {"boletero", "administrativo"}, "pantallas": ["P14"],
     "objetivo": "Vender entradas presenciales: consultar socio, aplicar descuento, cobrar y emitir tickets."},
    {"id": "cartelera", "titulo": "Cartelera y funciones", "icono": "🎬", "modulo": "cartelera", "parte": 5,
     "roles": {"boletero", "administrativo", "gerencia"}, "pantallas": ["P10"],
     "objetivo": "Consultar la cartelera; el personal administrativo programa, reprograma y cancela funciones."},
    {"id": "obras", "titulo": "Obras", "icono": "🎭", "modulo": "obras", "parte": 5,
     "roles": {"administrativo"}, "pantallas": ["P09"],
     "objetivo": "Registrar y consultar las obras (género, director, actores, país y año)."},
    {"id": "socios", "titulo": "Socios", "icono": "👥", "modulo": "socios", "parte": 6,
     "roles": {"administrativo"}, "pantallas": ["P11", "P12", "P13"],
     "objetivo": "Alta de socios, consulta de estado y deuda, cobro de cuotas y emisión de recibos."},
    {"id": "maestros", "titulo": "Administración (ABM)", "icono": "⚙️", "modulo": "maestros", "parte": 4,
     "roles": {"administrativo"}, "pantallas": ["P03", "P04", "P05", "P06", "P07", "P08"],
     "objetivo": "Administrar géneros, tipos de ubicación, salas, promociones, cargos, RR HH y datos geográficos."},
    {"id": "informes", "titulo": "Informes", "icono": "📊", "modulo": "informes", "parte": 9,
     "roles": {"gerencia", "administrativo"}, "pantallas": ["P19"],
     "objetivo": "Informes de ventas por período, de ocupación por función y de cuotas y estado de cuenta de socios."},
    {"id": "compra_web", "titulo": "Comprar entradas", "icono": "🛒", "modulo": "compra_web", "parte": 8,
     "roles": {"cliente"}, "pantallas": ["P16", "P17", "P18"],
     "objetivo": "Elegir función y ubicaciones, pagar en la plataforma externa y recibir el ticket electrónico."},
]


def menu_para(rol: str) -> list[dict]:
    """Ítems de menú a los que puede acceder un rol, en orden de aparición."""
    return [i for i in MENU if rol in i["roles"]]


def item_por_id(item_id: str):
    return next((i for i in MENU if i["id"] == item_id), None)


def puede_acceder(rol: str, item_id: str) -> bool:
    item = item_por_id(item_id)
    return bool(item and rol in item["roles"])
