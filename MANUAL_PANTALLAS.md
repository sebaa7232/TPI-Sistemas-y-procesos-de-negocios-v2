# Manual de pantallas – Prototipo CaPaz S.A.

Para cada pantalla del prototipo: **objetivo**, **cómo llegar**, **qué hacer para obtener la captura** y **qué tiene que verse**.
La consigna pide "la captura de cada una de las pantallas del prototipo, como así también el objetivo de estas": el texto de
**Objetivo** de cada ficha se puede copiar tal cual junto a la captura.

> **Antes de empezar:** reiniciá los datos demo (menú lateral con `admin` → *Datos de demostración*, o `python init_db.py`)
> para que las fechas y los estados de los socios sean los esperados. Ejecución: `streamlit run app.py`.

## Usuarios

| Rol | Usuario / contraseña |
|---|---|
| Boletero | `boletero` / `boletero123` |
| Personal administrativo | `admin` / `admin123` |
| Gerencia | `gerencia` / `gerencia123` |
| Cliente web | `juan@demo.com` / `demo123` |

## Índice de pantallas

| N° | Pantalla | Rol | Ruta |
|---|---|---|---|
| P01 | Login | Todos | Pantalla inicial |
| P02 | Inicio | Todos | Menú → Inicio |
| P03 | ABM Géneros | Administrativo | Administración (ABM) → Géneros |
| P04 | ABM Tipos de ubicación | Administrativo | Administración (ABM) → Tipos de ubicación |
| P05 | ABM Salas | Administrativo | Administración (ABM) → Salas |
| P06 | ABM Promociones | Administrativo | Administración (ABM) → Promociones |
| P07 | ABM Cargos y RR HH | Administrativo | Administración (ABM) → Cargos / RR HH (empleados) |
| P08 | ABM Países, Provincias y Localidades | Administrativo | Administración (ABM) → Países / Provincias / Localidades |
| P09 | Obras | Administrativo | Obras |
| P10 | Cartelera y funciones | Boletero, Gerencia, Administrativo | Cartelera y funciones |
| P11 | Alta de socio | Administrativo | Socios → Alta de socio |
| P12 | Consulta y estado de socio | Administrativo | Socios → Consulta y estado |
| P13 | Cobro de cuotas y recibo | Administrativo | Socios → Cobro de cuotas |
| P14 | Venta en boletería | Boletero, Administrativo | Venta en boletería |
| P15 | Registro de usuario web | Cliente | Login → Cliente web → Registrarme |
| P16 | Compra web | Cliente web | Comprar entradas → Comprar |
| P17 | Pago externo (simulado) | Cliente web | Comprar entradas → Continuar al pago |
| P18 | Ticket electrónico | Cliente web | Tras aprobar el pago / Mis compras |
| P19 | Informes: ventas por período, ocupación por función y cuotas y estado de cuenta de socios | Gerencia, Administrativo | Informes |

---

## P01 – Login
**Objetivo:** ingresar al sistema según el rol (personal del teatro o cliente web).
**Captura:** pantalla inicial con las dos pestañas y el desplegable "Usuarios de demostración" abierto.
**Debe verse:** pestañas *Personal del teatro* / *Cliente web*, campos de usuario y contraseña. Variante: contraseña mal → mensaje de error.

## P02 – Inicio
**Objetivo:** panel principal con un resumen y acceso a las secciones que corresponden al rol.
**Captura:** ingresar con `admin`.
**Debe verse:** métricas (funciones a la venta, socios activos, ventas de 7 días), lista "Tus secciones" y la tabla de funciones a la venta. Con `juan@demo.com` se ve solo la cartelera.

## P03 – ABM Géneros
**Objetivo:** administrar los géneros con los que se clasifican las obras.
**Captura:** `admin` → Administración (ABM) → Géneros, pestaña *Consultar*. Variante: *Registrar* con un género repetido ("drama") para mostrar el rechazo.
**Debe verse:** tabla de géneros, buscador y las tres pestañas Consultar / Registrar / Modificar.

## P04 – ABM Tipos de ubicación
**Objetivo:** administrar las plantas del teatro (platea baja, palco) y su cantidad de asientos.
**Captura:** catálogo *Tipos de ubicación*, pestaña *Consultar*.
**Debe verse:** Platea baja = 350 y Palco = 250, más la nota sobre precios.

## P05 – ABM Salas
**Objetivo:** administrar las salas y su estado (habilitada o inhabilitada por mantenimiento).
**Captura:** catálogo *Salas*, pestaña *Consultar* (la sala 5 figura inhabilitada). Variante: *Modificar* sala 1 → inhabilitada para mostrar el aviso de funciones futuras afectadas (después volver a habilitarla).
**Debe verse:** las 5 salas con su estado.

## P06 – ABM Promociones
**Objetivo:** administrar promociones: porcentaje, vigencia y alcance (general, por obra o por función).
**Captura:** catálogo *Promociones*, *Consultar*.
**Debe verse:** "Promo Verano Comedia" (15%, Vigente) y "Promo Lanzamiento" (20%, Vencida), con su alcance y estado.

## P07 – ABM Cargos y RR HH
**Objetivo:** administrar los cargos con su departamento y registrar al personal del teatro.
**Captura:** catálogos *Cargos* y *RR HH (empleados)*, *Consultar*.
**Debe verse:** cargos por departamento y la tabla de empleados con su cargo.

## P08 – ABM Países, Provincias y Localidades
**Objetivo:** administrar los datos geográficos (país → provincia → localidad con código postal).
**Captura:** catálogos *Países*, *Provincias* y *Localidades*, *Consultar* (una captura por catálogo o una sola de *Localidades*, que muestra la jerarquía completa).
**Debe verse:** Villa Carlos Paz (5152), Villa María (5900), etc.

## P09 – Obras
**Objetivo:** registrar y consultar las obras: nombre, género, director, actores principales, país de origen y año.
**Captura:** `admin` → Obras → *Consultar*; variante *Registrar* con los campos completos.
**Debe verse:** las 5 obras con su cantidad de funciones.

## P10 – Cartelera y funciones
**Objetivo:** consultar la cartelera con su ocupación; el personal administrativo programa, reprograma y cancela funciones.
**Capturas sugeridas (con `admin`):**
1. *Cartelera*: tabla de funciones y el detalle de una función (ocupación por ubicación, ventas por canal, promociones).
2. *Programar*: formulario completo. Probar sala 1 mañana a las 21:00 → rechaza por choque de horario.
3. *Reprogramar* y *Cancelar* (muestra entradas que se anulan y monto a devolver; pide confirmación).

Con `boletero` o `gerencia` se ve solo la pestaña de consulta.

## P11 – Alta de socio
**Objetivo:** registrar un nuevo socio y cobrar su primera cuota, emitiendo el recibo.
**Captura:** completar el formulario (por ejemplo DNI 41222333, Ana Díaz) y registrar.
**Debe verse:** mensaje de éxito y el **recibo** con número, socio, concepto e importe ($5.000).

## P12 – Consulta y estado de socio
**Objetivo:** consultar la condición de un socio (al día, con deuda o de baja), su deuda calculada en el momento y su historial.
**Captura:** Socios → *Consulta y estado* con el documento `28999888` (Pérez).
**Debe verse:** condición "Con deuda", 3 cuotas adeudadas, $15.000, historial de cuotas y, en el desplegable, modificar datos / cambiar estado. Variante: documento `30111222` → "Al día".

## P13 – Cobro de cuotas y recibo
**Objetivo:** cobrar la cuota adeudada o, si debe más de un período, ofrecer el pago del total adeudado y emitir el recibo (o un comprobante de deuda si no abona).
**Capturas sugeridas:**
1. Documento `28999888`: aviso de "debe 3 cuotas", pregunta "¿Desea abonar el total adeudado?".
2. Opción "No abona ahora" → comprobante de deuda.
3. Opción "Sí, abona el total" → recibo por $15.000 y el socio queda "Al día".
4. Documento `32777666` (debe 1): cobro de una sola cuota.

## P14 – Venta en boletería
**Objetivo:** vender entradas presenciales: consultar si el cliente es socio, aplicar el descuento, cobrar y emitir las entradas.
**Capturas sugeridas (con `boletero`):**
1. Cliente no socio, 2 plateas: resumen sin descuento.
2. Socio al día (documento `30111222`, "¿Es socio? Sí"): 30% de descuento con el motivo "Socio al día".
3. Socio con deuda (`28999888`): aviso de deuda y precio sin descuento.
4. Cobro realizado: mensaje de éxito y las **entradas** con sus códigos.
5. Pestaña *Ventas recientes*.

## P15 – Registro de usuario web
**Objetivo:** registrar a un cliente para comprar por la web, validando que sea mayor de edad.
**Captura:** Login → *Cliente web* → *Registrarme*. Una captura con una fecha de nacimiento de menor (mensaje de rechazo) y otra con un registro exitoso.
**Debe verse:** formulario completo y el mensaje "Solo pueden registrarse personas mayores de 18 años".

## P16 – Compra web
**Objetivo:** elegir función y asientos concretos, y ver el importe total antes de pagar.
**Captura:** `juan@demo.com` → Comprar entradas: elegir una función y varios asientos de platea.
**Debe verse:** el mapa de asientos (verde libre, azul elegido, gris ocupado), el importe con el descuento de promoción y el botón *Continuar al pago*.

## P17 – Pago externo (simulado)
**Objetivo:** simular la plataforma externa de pagos: el cliente aprueba o rechaza el pago mientras sus asientos están reservados.
**Captura:** tras *Continuar al pago*.
**Debe verse:** aviso de reserva con hora de vencimiento, detalle de entradas, total y los botones *Aprobar pago*, *Rechazar pago* y *Cancelar compra*.

## P18 – Ticket electrónico
**Objetivo:** emitir las entradas electrónicas al confirmarse el pago y dejar el historial de compras del cliente.
**Captura:** *Aprobar pago*, y luego la pestaña *Mis compras*.
**Debe verse:** mensaje "Se enviaron tus entradas a ... (simulado)", las entradas con código, obra, sala y asiento, y el historial con el estado de cada compra.

## P19 – Informes
**Objetivo:** emitir los tres informes del sistema a partir de la información registrada: ventas de entradas por período, ocupación por función y cuotas y estado de cuenta de socios. Cada informe responde a una necesidad concreta y sus datos provienen de procesos ya definidos en los alcances.

> **Antes de las capturas:** hacé algunas ventas por boletería y por web en funciones futuras, y cobrale la deuda a un socio (por ejemplo Pérez, `28999888`), así los tres informes tienen datos que mostrar.

### Informe 1 – Ventas de entradas por período (diario, semanal o mensual)
**Objetivo:** visualizar las ventas realizadas en un período, con fecha, función, cantidad de entradas, canal de venta, descuentos aplicados e importes recaudados, comparando boletería y web.
**Captura (con `gerencia`, pestaña *1️⃣ Ventas por período*):**
1. *Resumen*: métricas, ventas por canal (boletería vs. web), por forma de pago y por día. Probar los períodos "Hoy", "Últimos 7 días" y "Este mes".
2. *Detalle de ventas*: una fila por venta con fecha, canal, función, entradas, descuento y total.
3. *Por función*: boletería y web unificadas en la misma fila.
4. *Pendientes y devoluciones* (opcional).
**Debe verse:** solo ventas pagadas, el descuento aplicado con su motivo y los totales por canal.

### Informe 2 – Asistencia y ocupación por función (diario o semanal)
**Objetivo:** identificar las entradas vendidas y los lugares disponibles de cada función, y calcular el porcentaje de ocupación respecto de la capacidad habilitada.
**Captura (pestaña *2️⃣ Ocupación por función*):** período "Próximos 7 días".
**Debe verse:** por función, la capacidad habilitada, las entradas vendidas y los lugares disponibles de platea y de palco, el porcentaje de ocupación, el gráfico y el recuadro que aclara que **entradas vendidas no es asistencia efectiva**: el sistema no registra el ingreso al teatro, por lo que la asistencia real requeriría un proceso de validación de entradas en la puerta.

### Informe 3 – Estado de cuenta y cuotas de socios (mensual)
**Objetivo:** identificar los socios registrados, las cuotas correspondientes al mes, los pagos realizados y los saldos pendientes, para el seguimiento administrativo de las membresías.
**Captura (pestaña *3️⃣ Cuotas y estado de cuenta de socios*):** mes actual.
**Debe verse:** métricas (socios, cuotas del mes, cobrado en el mes, saldo pendiente, socios con deuda y morosidad) y la tabla por socio con el estado de la cuota del mes, lo cobrado y el saldo. Variantes: tildar "Solo con saldo pendiente", y elegir el mes anterior para ver el saldo al cierre de ese mes.

---

## Trazabilidad: alcances de la 3ra entrega → pantallas

### Alcances generales

| Alcance | Pantalla |
|---|---|
| Venta boletería: registrar datos del cliente, consultar membresía, consultar promociones, calcular precio, registrar venta, emitir entradas | P14 |
| Venta web: registrar usuario, calcular mayoría de edad, registrar entradas, calcular importe total, emitir entradas electrónicas | P15, P16, P17, P18 |
| Gestionar programación de funciones (registrar obra y funciones) | P09, P10 |
| Gestionar socios: registrar, consultar estado, calcular total de cuota, actualizar estado, emitir recibo | P11, P12, P13 |
| Gestionar informes: registrar ventas (queda en cada venta) y emitir los informes de ventas, de ocupación por función y de cuotas y estado de cuenta de socios | P14/P17 (registro), P19 |

### Alcances de soporte

| Alcance | Pantalla |
|---|---|
| Administrar obras | P09 |
| Administrar salas | P05 |
| Administrar RR HH y cargos | P07 |
| Administrar géneros | P03 |
| Administrar tipo de ubicación | P04 |
| Administrar promociones | P06 |
| Administrar localidades, provincias y países | P08 |
| Administrar ubicación (asientos) | Los asientos se numeran por tipo de ubicación (P04); su ocupación se ve en P10, P14 y P16 |
