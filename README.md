# CaPaz S.A. – Prototipo del sistema de información

Prototipo **web y funcional** del sistema de información del teatro CaPaz S.A. (Villa Carlos Paz), desarrollado para el
Trabajo Práctico Integrador de *Sistemas y Procesos de Negocio* (UTN FRVM, 2026 – Grupo 18 "Turtle S.A.").

Resuelve los problemas planteados en el caso de estudio con **una única base de datos** y **todas las reglas de negocio
en un solo módulo**, que usan por igual la boletería y la web:

| Problema del caso | Cómo lo resuelve el prototipo |
|---|---|
| El estado de cuenta del socio está desactualizado al vender | La deuda **se calcula en el momento** de cada venta desde las cuotas pagadas. No existe un "estado" guardado que pueda quedar viejo. Si el socio paga, el descuento se habilita al instante |
| El boletero debe decidir a ojo si aplica el descuento | El sistema decide; el boletero solo ve el resultado y el motivo |
| Ventas de boletería y web que no coinciden en los reportes | Todas las ventas viven en las mismas tablas: el informe unifica los dos canales y no puede mostrar diferencias |
| Precios y promociones que no se reflejan igual en todos los canales | Precio y descuento salen siempre de `core/reglas.py`, para cualquier canal |
| Pago web correcto pero ticket demorado o inconsistente | El ticket se emite en la **misma transacción** en que se confirma el pago |
| Dos canales venden el mismo asiento | Lo impide la propia base de datos (índice único) y el sistema reintenta con otros asientos |
| Cambios y cancelaciones de funciones | Programar, reprogramar y cancelar con validaciones; la cancelación anula las ventas y deja las devoluciones pendientes |
| Reportes fragmentados para Gerencia | Tres informes sobre la misma base: ventas por período (boletería y web unificadas, con filtros y gráficos), ocupación por función (vendidas, disponibles y %) y cuotas y estado de cuenta de socios |

## Tecnología

- **Python 3.10 o superior** – lógica y reglas de negocio.
- **SQLite** – base de datos (un archivo, sin instalar nada).
- **Streamlit** – interfaz web (se abre en el navegador).
- **pandas** – tablas e informes.

## Instalación y ejecución

Desde una terminal, **parada en la carpeta del proyecto** (`capaz_prototipo`):

```
pip install -r requirements.txt
streamlit run app.py
```

Se abre el navegador en `http://localhost:8501`. La primera vez, si no existe la base de datos, se crea sola con datos de
demostración (las fechas se calculan respecto del día actual). Si Streamlit pregunta por tu correo, dejalo en blanco y
apretá Enter. Para detener el servidor: cerrar la pestaña del navegador y luego `Ctrl + C` en la terminal.

### Usuarios de demostración

| Rol | Usuario | Contraseña | Accede a |
|---|---|---|---|
| Boletero | `boletero` | `boletero123` | Inicio, Venta en boletería, Cartelera |
| Personal administrativo | `admin` | `admin123` | Todo salvo la compra web |
| Gerencia | `gerencia` | `gerencia123` | Inicio, Cartelera, Informes de ventas |
| Cliente web | `juan@demo.com` | `demo123` | Comprar entradas (también `ana@demo.com` y `pablo@demo.com`) |

Socios de demostración (documento → situación): `30111222` García, al día · `35888999` Sosa, al día · `32777666` Rodríguez,
debe 1 cuota · `28999888` Pérez, debe 3 cuotas · `27123456` López, debe 4 cuotas.

### Reiniciar los datos demo

Los datos demo tienen fechas relativas a hoy. Antes de una demostración (o si la cartelera quedó vacía por el paso del
tiempo) conviene regenerarlos, de cualquiera de estas dos formas:

- Desde la app, con el usuario `admin`: menú lateral → **Datos de demostración** → confirmar → **Reiniciar datos demo**.
- Desde la terminal: `python init_db.py` (con la app detenida).

Ambas **borran todo** y vuelven a cargar los datos iniciales.

## Pruebas automáticas

```
python -m unittest discover -s tests -t . -v
python verificar_bd.py
```

Hay más de 100 pruebas que cubren las reglas de negocio, el ABM, la programación de funciones, los socios, las ventas
(boletería y web), los informes y un test del circuito completo de demostración (`tests/test_circuito_demo.py`).
Usan bases temporales: no tocan tus datos.

## Estructura del proyecto

```
capaz_prototipo/
├── app.py                  Punto de entrada: login, menú por rol y despacho de pantallas
├── init_db.py              Crea/recrea la BD con datos demo
├── verificar_bd.py         Chequea datos y restricciones de la BD
├── requirements.txt
├── core/                   LÓGICA (no depende de Streamlit)
│   ├── db.py               Conexión y helpers de SQLite
│   ├── schema.py           Modelo de datos (20 tablas)
│   ├── seed.py             Datos de demostración
│   ├── reglas.py           Reglas de negocio: socio/deuda, descuentos, precios, asientos, salas
│   ├── abm.py              ABM genérico declarativo (catálogos)
│   ├── programacion.py     Funciones: programar, reprogramar, cancelar, cartelera
│   ├── socios.py           Socios: alta, cuotas, recibos, baja/reingreso
│   ├── ventas.py           Ventas de boletería y web, tickets, pagos
│   ├── informes.py         Informes de ventas unificados
│   ├── auth.py             Login y registro de usuarios web
│   └── navegacion.py       Menú y permisos por rol
├── vistas/                 PANTALLAS (Streamlit); una por sección del menú
├── tests/                  Pruebas automáticas
├── data/                   Acá se crea capaz.db
├── CONTEXTO_PROTOTIPO.md   Contexto técnico completo y decisiones de diseño
└── MANUAL_PANTALLAS.md     Las 19 pantallas con su objetivo y cómo obtener cada captura
```

Separación en capas: las **pantallas** solo piden datos y muestran resultados; toda decisión de negocio está en `core/`.
Por eso se puede probar sin abrir el navegador y por eso los dos canales de venta no pueden diferir.

## Limitaciones del prototipo (por ser una maqueta)

- Las contraseñas se guardan en **texto plano** (un sistema real usaría hash).
- El **pago externo** y el **envío de correos** están **simulados** (botones Aprobar/Rechazar; el envío queda registrado
  y el ticket se muestra en pantalla).
- SQLite y Streamlit alcanzan para una demostración con pocos usuarios; un sistema real usaría una base cliente-servidor
  y una arquitectura web con API.
- Sin auditoría, sin copias de seguridad, sin bajas físicas de registros (se desactivan o cambian de estado).
- Las decisiones que el enunciado no define (capacidad, cuota, reglas de combinación de descuentos, etc.) están
  documentadas una por una en `CONTEXTO_PROTOTIPO.md` (sección 6).

## Problemas frecuentes

- **"streamlit no se reconoce"**: usar `python -m streamlit run app.py`.
- **El puerto 8501 está ocupado**: cerrar la ejecución anterior o usar `streamlit run app.py --server.port 8502`.
- **"Stopping..." no termina al cerrar** (Windows): apretar `Ctrl + C` otra vez o cerrar la terminal.
- **La cartelera aparece vacía**: los datos demo quedaron viejos; reiniciarlos (ver arriba).
