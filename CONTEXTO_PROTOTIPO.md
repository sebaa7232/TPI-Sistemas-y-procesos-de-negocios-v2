# CONTEXTO DEL PROTOTIPO – Sistema de Información Teatro CaPaz S.A.

> **Para qué sirve este archivo:** contiene TODO lo necesario para continuar el prototipo en otro chat o cuenta, sin depender de los PDFs originales. Se actualiza al terminar cada parte.
>
> **Cómo retomar en un chat nuevo:** subir el `.zip` del proyecto (o este archivo + los archivos que se indiquen en la sección 11) y escribir: *"Leé el CONTEXTO_PROTOTIPO.md y seguí con la Parte N"*.

---

## 1. Estado actual

**Última parte completada:** Parte 10 + ajuste de informes (Parte 11) (**PROTOTIPO TERMINADO**)
**Próxima parte:** ninguna. Solo quedan la verificación visual con Streamlit real y las capturas de pantalla (ver `MANUAL_PANTALLAS.md`)

### Checklist de partes

| Parte | Descripción | Estado |
|---|---|---|
| 0 | Base y contexto (alcance, pantallas, circuito demo, este archivo) | ✅ Hecha |
| 1 | Estructura del proyecto, modelo de datos, creación de tablas, datos demo | ✅ Hecha |
| 2 | Reglas de negocio (módulo de lógica en Python puro) | ✅ Hecha |
| 3 | App base: navegación y login simple por rol | ✅ Hecha |
| 4 | ABM de soporte (maestros), componente genérico | ✅ Hecha |
| 5 | Programación de funciones (obras, funciones, reprogramar, cancelar) | ✅ Hecha |
| 6 | Gestión de socios (alta, estado, cuota, pago de deuda, recibo) | ✅ Hecha |
| 7 | Venta en boletería | ✅ Hecha |
| 8 | Venta web | ✅ Hecha |
| 9 | Informes de ventas unificados | ✅ Hecha |
| 10 | Revisión final, README y manual de ejecución | ✅ Hecha |

---

## 2. Objetivo del prototipo

Maqueta **funcional** (no productiva) del sistema de información de CaPaz S.A. (teatro de Villa Carlos Paz) para la entrega final del TPI de *Sistemas y Procesos de Negocio* (UTN FRVM, 2026, Grupo 18 "Turtle S.A.").

El sistema debe resolver los problemas del caso:
- Estado de cuenta del socio desactualizado al momento de vender (conflictos con el descuento).
- Ventas de boletería y ventas web que no coinciden en los reportes.
- Precios y promociones que no se reflejan igual en todos los canales.
- Tickets electrónicos con demoras o inconsistencias tras el pago online.
- Reportes de ventas fragmentados para la Gerencia General.

**Solución en el prototipo:** una única base de datos y todas las reglas de negocio centralizadas en un solo módulo, usado por todos los canales (boletería y web).

**Nivel de calidad buscado:** prototipo liviano. Se omiten cosas de un software real (seguridad robusta, hash fuerte de contraseñas, concurrencia, pagos reales, optimización, tests exhaustivos). Debe funcionar de punta a punta y verse prolijo para capturas.

---

## 3. Tecnología elegida

| Capa | Tecnología | Motivo |
|---|---|---|
| Lógica y reglas | **Python 3.10+** | Pedido del equipo |
| Base de datos | **SQLite** (módulo `sqlite3` estándar) | Un solo archivo, sin instalar nada |
| Front web | **Streamlit** | Es web (servidor local, se abre en el navegador), se arma rápido, ideal para maqueta y capturas |
| Otras libs | `pandas` (tablas e informes) | Streamlit la usa de todos modos |

Ejecución prevista: `pip install -r requirements.txt` y luego `streamlit run app.py`.

Si en alguna parte hace falta otra tecnología, se documenta acá y en la explicación de esa parte.

---

## 4. Reglas del caso (resumen del enunciado)

**Estructura física**
- 5 salas de igual capacidad; pueden quedar **inhabilitadas** (mantenimiento o requerimientos técnicos de una obra).
- Ubicaciones por sala: **plateas bajas numeradas 1–350** y **palcos en planta alta numerados 1–250**, con precios diferenciados.
- Una obra puede tener una o más funciones por día, incluso **superpuestas en distintas salas**.
- Eventos especiales: precios promocionales, descuentos adicionales.

**Programación**
- Obra: nombre, género, director, actores principales, país de origen, año de realización.
- Función: fecha, hora, sala, precio. Puede **modificarse, reprogramarse o cancelarse**.

**Socios**
- Datos: tipo y número de documento, nombre, apellido, teléfono, correo, fecha de nacimiento.
- Pagan **cuota mensual**, de forma presencial; la registra personal administrativo.
- Si un socio **debe más de un período**, se le consulta si quiere pagar el **total adeudado**; se calcula el monto y se emite **recibo**.
- Socio con cuotas al día → **30% de descuento** en entradas.

**Venta en boletería**
- Cliente indica cantidad de entradas → boletero consulta si es socio → pide documento → verifica estado → aplica 30% si corresponde → verifica disponibilidad de ubicaciones → cobra → registra venta → emite ticket.

**Venta web**
- Usuario se registra (datos personales + **validar mayoría de edad**), entra con correo y contraseña, elige función, ubicaciones y cantidad, ve el importe total, es redirigido a **plataforma externa de pagos**, al confirmarse el pago se generan **tickets electrónicos** que se envían por correo.

**Informes**
- La Gerencia General pide **reportes de ventas por función** (diarios) para decidir nuevas funciones, precios o cancelaciones por baja convocatoria. Deben unificar boletería + web.

---

## 5. Alcances del sistema de información (de la 3ra entrega)

**Objetivo del SI:** brindar información sobre ventas, socios, obras y funciones para emitir informes que ayuden a la toma de decisiones de las distintas áreas.

**Límite:** desde registrar datos de usuarios, ventas, socios, funciones y obras, promociones y precios, hasta emitir tickets e informes de ventas.

### Alcances generales (circuito principal)
1. **Gestionar ventas de entradas**
   - Boletería: registrar cliente [nro documento | cantidad de entradas], consultar membresía, consultar promociones, calcular precio, registrar venta, emitir entradas.
   - Web: registrar usuario [nro documento | nombre | apellido | correo | contraseña], calcular mayoría de edad, registrar entradas [cantidad | ubicación], calcular importe total, emitir entradas electrónicas.
2. **Gestionar programación de funciones:** registrar obra [nombre | género | director | actores principales | país de origen | año].
3. **Gestionar socios:** registrar [tipo y nro documento | nombre | apellido | teléfono | correo | fecha de nacimiento], consultar estado de socio, calcular total de cuota, actualizar estado, emitir recibo.
4. **Gestionar informes:** registrar [ventas | fecha | forma de pago | nombre de función], emitir informe de ventas.

### Alcances de soporte (ABM, versión simplificada)
Obras de teatro [nombre | fecha | hora | sala | precio | estado] · Salas [número | estado] · RR HH [fecha nac. | nro doc | cargo | nombre | apellido | fecha ingreso] · Cargos [departamento] · Géneros [nombre] · Tipo de ubicación [planta] · Ubicación [nro asiento] · Promociones [porcentaje descuento] · Localidades [nombre | código postal] · Provincias [nombre] · Países [nombre].

---

## 6. Supuestos y decisiones de diseño (el enunciado no los define)

Estas decisiones se tomaron para poder implementar. **Se pueden cambiar** avisando antes de la Parte 1.

| # | Tema | Decisión |
|---|---|---|
| S1 | Capacidad por sala | 350 plateas + 250 palcos = **600 asientos** por sala, iguales en las 5 salas |
| S2 | Asiento vendido | Un asiento se identifica por (función, tipo de ubicación, número). No puede venderse dos veces para la misma función |
| S3 | Precios | Cada función tiene **precio de platea** y **precio de palco** (dos valores) |
| S4 | Descuento socio | 30% sobre el subtotal, solo si el socio está **al día** |
| S5 | Socio "al día" | **0 cuotas impagas vencidas**. Se calcula siempre en el momento de la venta desde la BD (no hay estado cacheado), eliminando el problema de desactualización |
| S6 | Cuota mensual | Monto único configurable (valor demo: $5.000). Cada mes es un "período" |
| S7 | Deuda | Cantidad de períodos impagos × monto de cuota. Si **debe más de 1 período**, el sistema ofrece pagar el total adeudado y emite recibo |
| S8 | Promociones | Tabla de promociones con porcentaje, aplicables a una función o a toda una obra, con vigencia. **Regla de combinación: se aplica la mayor de (30% socio, promoción)**, no se suman. *(simplificación; ajustable)* |
| S9 | Mayoría de edad | 18 años, calculada desde la fecha de nacimiento |
| S10 | Pago web | Pantalla que **simula** la plataforma externa (botones "Aprobar pago" / "Rechazar pago"). Sin integración real |
| S11 | Ticket electrónico | Se genera en pantalla (con código único) y se **simula** el envío por correo (queda registrado, no se envía realmente) |
| S12 | Roles / login | 3 roles: **boletero**, **administrativo**, **gerencia**; más el **cliente web** con correo y contraseña. Contraseñas simples (prototipo) |
| S13 | Funciones cancelables | Cancelar una función con entradas vendidas la marca "cancelada" y deja las ventas marcadas para devolución (sin lógica de reembolso) |
| S14 | Superposición | Se permiten funciones de una misma obra en distintas salas a la misma hora, pero **nunca dos funciones en la misma sala a la misma hora** |
| S15 | Sala inhabilitada | No se pueden programar funciones nuevas en ella; si ya hay funciones, se avisa |
| S16 | Moneda | Pesos argentinos (ARS) |

---

## 7. Roles y pantallas del prototipo

| Rol | Accede a |
|---|---|
| **Boletero** | Venta en boletería, consulta de cartelera |
| **Administrativo** | Socios, programación de funciones, ABM de soporte, venta en boletería |
| **Gerencia** | Informes de ventas, cartelera (consulta) |
| **Cliente web** | Registro, login, compra web |

### Lista de pantallas (cada una con su objetivo; sirve para las capturas)

| N° | Pantalla | Objetivo | Parte |
|---|---|---|---|
| P01 | Login / selección de rol | Ingresar al sistema según el rol | 3 |
| P02 | Inicio / panel principal | Menú de navegación según rol | 3 |
| P03 | ABM Géneros | Administrar géneros de obras | 4 |
| P04 | ABM Tipos de ubicación | Administrar plantas (platea/palco) | 4 |
| P05 | ABM Salas | Administrar salas y su estado (habilitada/inhabilitada) | 4 |
| P06 | ABM Promociones | Administrar porcentajes de descuento y vigencia | 4 |
| P07 | ABM Cargos y RR HH | Administrar cargos y empleados | 4 |
| P08 | ABM Países / Provincias / Localidades | Administrar datos geográficos | 4 |
| P09 | Obras | Registrar y consultar obras | 5 |
| P10 | Funciones (cartelera) | Programar, reprogramar y cancelar funciones | 5 |
| P11 | Alta de socio | Registrar un nuevo socio | 6 |
| P12 | Consulta / estado de socio | Ver estado y deuda de un socio | 6 |
| P13 | Cobro de cuotas y recibo | Pagar cuota o deuda total y emitir recibo | 6 |
| P14 | Venta en boletería | Vender entradas presenciales y emitir tickets | 7 |
| P15 | Registro de usuario web | Alta de cliente con validación de edad | 8 |
| P16 | Compra web | Elegir función, ubicaciones, ver importe | 8 |
| P17 | Pago externo (simulado) | Simular plataforma de pagos | 8 |
| P18 | Ticket electrónico | Mostrar/“enviar” entradas tras el pago | 8 |
| P19 | Informes (3) | Ventas por período, ocupación por función y cuotas y estado de cuenta de socios | 9 y 11 |

---

## 8. Circuito de demostración principal

Es el recorrido que el prototipo debe poder hacer sin errores:

1. **Programación:** cargar una obra y programar una función (sala habilitada, precios de platea y palco).
2. **Socios:** dar de alta un socio; mostrar un socio **al día** y otro **con deuda de más de un período**; pagar el total adeudado y emitir recibo (el estado se actualiza al instante).
3. **Boletería:** vender entradas a un socio al día (se aplica 30%) y a un cliente no socio; ver que el asiento ya no está disponible.
4. **Web:** registrar un usuario (rechazar a un menor de edad), comprar entradas, pasar por el pago simulado y recibir el ticket electrónico.
5. **Informe:** ver el informe de ventas por función con **boletería y web unificadas**, con filtros.

Esto demuestra la solución a las inconsistencias del caso (una sola fuente de verdad).

---

## 9. Modelo de datos (DEFINITIVO, implementado en `core/schema.py`)

Convenciones: fechas `'YYYY-MM-DD'`, horas `'HH:MM'`, fecha-hora `'YYYY-MM-DD HH:MM:SS'`, período de cuota `'YYYY-MM'`. Estados con `CHECK`. Claves foráneas activadas (`PRAGMA foreign_keys=ON`).

| Tabla | Columnas principales | Notas |
|---|---|---|
| `pais` | id, nombre (UNIQUE) | |
| `provincia` | id, nombre, pais_id | UNIQUE(nombre, pais_id) |
| `localidad` | id, nombre, codigo_postal, provincia_id | UNIQUE(nombre, provincia_id) |
| `genero` | id, nombre (UNIQUE) | |
| `tipo_ubicacion` | id, planta (UNIQUE), cantidad_asientos | 'Platea baja'=350, 'Palco'=250 |
| `sala` | id, numero (UNIQUE), estado | estado: `habilitada` / `inhabilitada` |
| `obra` | id, nombre, genero_id, director, actores, pais_id, anio | |
| `funcion` | id, obra_id, sala_id, fecha, hora, precio_platea, precio_palco, estado | estado: `programada` / `cancelada` / `finalizada`. **Índice único parcial** (sala, fecha, hora) cuando estado <> 'cancelada' |
| `promocion` | id, descripcion, porcentaje, fecha_desde, fecha_hasta, obra_id?, funcion_id?, activa | obra_id y funcion_id NULL = aplica a todo; si no, al alcance indicado |
| `cargo` | id, nombre, departamento | UNIQUE(nombre, departamento) |
| `empleado` | id, nro_documento (UNIQUE), nombre, apellido, fecha_nacimiento, fecha_ingreso, cargo_id | |
| `socio` | id, tipo_documento, nro_documento, nombre, apellido, telefono, correo, fecha_nacimiento, localidad_id?, fecha_alta, estado | estado: `activo` / `baja`. UNIQUE(tipo_documento, nro_documento) |
| `cuota` | id, socio_id, periodo, monto, estado, fecha_pago?, recibo_id? | estado: `pendiente` / `pagada`. UNIQUE(socio_id, periodo). **Cuota pendiente = deuda** |
| `recibo` | id, socio_id, fecha_hora, monto_total, detalle | |
| `usuario_sistema` | id, usuario (UNIQUE), password, nombre, rol | rol: `boletero` / `administrativo` / `gerencia` |
| `usuario_web` | id, tipo_documento, nro_documento (UNIQUE), nombre, apellido, correo (UNIQUE), password, fecha_nacimiento | |
| `venta` | id, fecha_hora, canal, funcion_id, socio_id?, usuario_web_id?, usuario_sistema_id?, cliente_documento?, subtotal, descuento_pct, descuento_monto, motivo_descuento?, total, forma_pago, estado | canal: `boleteria` / `web`. estado: `pendiente_pago` / `pagada` / `rechazada` / `anulada` |
| `entrada` | id, venta_id, funcion_id, tipo_ubicacion_id, numero_asiento, precio, codigo (UNIQUE), estado | estado: `valida` / `anulada`. **Índice único parcial** (funcion, tipo_ubicacion, asiento) cuando estado='valida' → impide la doble venta |
| `envio_correo` | id, venta_id, destinatario, asunto, fecha_hora | registro del "envío" simulado del ticket |
| `configuracion` | clave (PK), valor | `monto_cuota`=5000, `descuento_socio_pct`=30, `mayoria_edad`=18 (valores en texto) |

Relaciones clave: país→provincia→localidad; obra→función→venta→entrada; socio→cuota/recibo; cargo→empleado; usuario_web y usuario_sistema→venta.

### Decisiones tomadas en la Parte 1 (agregadas a la sección 6)
| # | Tema | Decisión |
|---|---|---|
| S17 | Superposición | Se garantiza con índice único parcial (sala+fecha+hora) en funciones no canceladas; una función cancelada libera el horario |
| S18 | Doble venta | Se garantiza con índice único parcial en `entrada`; una entrada anulada libera el asiento |
| S19 | Sala 5 de la demo | Queda **inhabilitada** a propósito para demostrar la validación de sala (las funciones demo usan salas 1–4) |
| S20 | Promoción | Va ligada a una obra, a una función o a todo (ambos NULL), con vigencia y flag `activa` |
| S21 | Configuración | Monto de cuota, % de descuento de socio y mayoría de edad viven en la tabla `configuracion` (no hardcodeados). Valores demo: 5000 / 30 / 18 |
| S22 | Fechas relativas | El seed calcula fechas respecto de **hoy**: así siempre hay funciones futuras y ventas pasadas |

### Decisiones tomadas en la Parte 2 (agregadas a la sección 6)
| # | Tema | Decisión |
|---|---|---|
| S23 | Cálculo de deuda | No se guarda "estado de deuda": se calcula en el momento. Períodos adeudados = meses desde `fecha_alta` hasta el mes actual **sin cuota pagada** (el mes en curso ya cuenta). Pasar a un mes nuevo genera deuda automáticamente sin ejecutar ningún proceso |
| S24 | Socio de baja | No tiene beneficio de socio ni deuda calculada |
| S25 | Promoción vs socio | Se confirma S8: se aplica el **mayor**, nunca se suman. Un socio con deuda sí puede recibir una promoción general/de obra, pero no el 30% |
| S26 | Vigencia de promoción | Se compara contra la fecha de la **venta** (hoy), no contra la fecha de la función |
| S27 | Venta bloqueada | No se vende si la función está cancelada/finalizada, ya comenzó, o su sala está inhabilitada |
| S28 | Asignación en boletería | El boletero no elige asiento: el sistema propone asientos consecutivos libres (`proponer_asientos`). En la web el usuario elige asientos específicos |
| S29 | Límite por compra | Máximo 10 entradas por compra (constante `MAX_ENTRADAS_POR_COMPRA`) |
| S30 | Programación | No se puede programar en el pasado ni en sala inhabilitada ni en sala/fecha/hora ocupada; funciones de la misma obra en distintas salas a la misma hora sí se permiten |

### Decisiones tomadas en la Parte 3 (agregadas a la sección 6)
| # | Tema | Decisión |
|---|---|---|
| S31 | Navegación | Menú lateral con `st.radio` y despacho por `importlib` (en vez de `st.navigation`) para ser compatible con más versiones de Streamlit |
| S32 | Permisos | Se validan en `app.py` con `puede_acceder`; un rol no ve ni puede abrir secciones ajenas. Cartelera es de consulta para boletero/gerencia y de gestión para administrativo (la vista de Parte 5 decide según `sesion["rol"]`) |
| S33 | Registro web (P15) | No está en el menú: se hace desde la pestaña "Cliente web" del login en la Parte 8. Hoy el login solo muestra un aviso |
| S34 | Inicio (P02) | Para el personal muestra 3 métricas (funciones a la venta, socios activos, ventas de 7 días), sus secciones y la cartelera vendible; el cliente web ve solo la cartelera |
| S35 | Cerrar sesión | Limpia todo `st.session_state` |

### Decisiones tomadas en la Parte 4 (agregadas a la sección 6)
| # | Tema | Decisión |
|---|---|---|
| S36 | Sin bajas | No se elimina nada (el alcance dice Registrar/Actualizar/Consultar). Promociones se desactivan con `activa`; salas con su estado. Evita romper ventas históricas |
| S37 | Pantallas del ABM | Un solo módulo con selector de catálogo. P07 agrupa Cargos y RR HH (empleados); P08 agrupa Países, Provincias y Localidades |
| S38 | Tipos de ubicación | Se pueden registrar plantas nuevas, pero las funciones solo tienen precio de platea y de palco (una planta nueva cobra el precio de platea). No se permite bajar la capacidad por debajo del mayor asiento ya vendido |
| S39 | Sala inhabilitada | Se puede inhabilitar aunque tenga funciones futuras: se muestra un aviso con la lista y la venta de esas funciones queda bloqueada (S27) |
| S40 | Empleados | Documento de 6 a 9 dígitos, debe ser mayor de edad a la fecha de ingreso, ingreso no futuro |
| S41 | Promoción | Función opcional y obra opcional (ambas vacías = general). Si se eligen las dos, deben coincidir. Se puede crear con vigencia futura |
| S42 | Obras | **No** están en este ABM: se hacen en la Parte 5 junto con funciones |

### Decisiones tomadas en la Parte 5 (agregadas a la sección 6)
| # | Tema | Decisión |
|---|---|---|
| S43 | Cancelar función | En una sola transacción: la función pasa a `cancelada` (libera el horario de la sala), sus entradas pasan a `anulada` (liberan asientos), las ventas **pagadas** pasan a `anulada` y las compras web **pendiente_pago** a `rechazada`. **Devoluciones pendientes = venta `anulada` de una función `cancelada`** (se derivan, no hay tabla ni reembolso real) |
| S44 | Qué se puede modificar | Solo funciones programadas que **no empezaron**. No se cambia la obra de una función (para eso se cancela y se programa otra). Se pueden cambiar sala, fecha, hora y precios |
| S45 | Reprogramar con ventas | Permitido, con avisos: hay que avisar a los compradores si cambia sala/fecha/hora, y los nuevos precios solo valen para ventas futuras (las entradas vendidas conservan su precio). Los asientos siguen válidos porque todas las salas tienen igual capacidad |
| S46 | Reprogramar a sala inhabilitada | Se rechaza (misma validación que programar) |
| S47 | Estado "Finalizada" | Una función programada cuyo horario pasó se muestra "Finalizada" siempre (`estado_visible`) y se persiste al abrir la cartelera (`actualizar_estados_finalizadas`) |
| S48 | Precios | Deben ser mayores a 0 (programar y reprogramar) |
| S49 | Roles en cartelera | Boletero y gerencia solo consultan (cartelera + detalle); administrativo además ve las pestañas Programar, Reprogramar y Cancelar |

### Decisiones tomadas en la Parte 6 (agregadas a la sección 6)
| # | Tema | Decisión |
|---|---|---|
| S50 | Alta | El alta **siempre cobra la primera cuota** (la del mes de alta) y emite recibo, tal como el BPMN de asociación. Todo en una transacción |
| S51 | Circuito de deuda | Debe 1 cuota: se cobra esa cuota. Debe más de 1: se pregunta si abona el total (se cobra todo con UN recibo) o no abona (se emite un **comprobante de deuda**, que no es un recibo y no registra nada) |
| S52 | Orden de pago | Las cuotas se pagan desde la más antigua (la API admite pagar solo las N más antiguas, la pantalla ofrece 1 o el total, como el caso) |
| S53 | Documento | Tipo y nº de documento no se pueden modificar una vez dado el alta |
| S54 | Baja | Solo se puede dar de baja a un socio **sin deuda** |
| S55 | Reingreso | Al reactivar, `fecha_alta` pasa a hoy (no arrastra deuda por los meses de baja) y se cobra la cuota del mes, salvo que ese mes ya esté pagado |
| S56 | Recibo | Un recibo por cobro; forma de pago y períodos van en `recibo.detalle` (no se cambió el esquema). Número = `id` con 6 dígitos |
| S57 | Validaciones de socio | Todos los datos son obligatorios; DNI/LE/LC de 6 a 9 dígitos, pasaporte alfanumérico de 6 a 12; teléfono y correo con formato válido; nacimiento anterior a hoy |

### Decisiones tomadas en la Parte 7 (agregadas a la sección 6)
| # | Tema | Decisión |
|---|---|---|
| S58 | Estado de socio en la venta | El boletero **no decide** si aplica el descuento: el sistema lo calcula al registrar la venta desde las cuotas pagadas (elimina el problema del caso). Si el socio debe cuotas, la pantalla lo avisa, no se aplica el 30% y sugiere cobrarle la deuda (al pagar, el descuento se habilita al instante: hay una prueba) |
| S59 | Cliente | En boletería el documento del cliente es obligatorio (se guarda en `venta.cliente_documento`). "¿Es socio?" = Sí busca ese documento (tipo configurable); si no figura, se vende sin beneficio y se avisa |
| S60 | Asientos en boletería | El boletero elige cantidad por ubicación (platea/palco); el sistema asigna asientos consecutivos libres. Máximo 10 entradas por compra |
| S61 | Cobro | La boletería registra la venta ya `pagada` con la forma de pago elegida (efectivo/débito/crédito/transferencia); no hay vuelto ni caja |
| S62 | Concurrencia | Boletería y web comparten el mismo mecanismo: índice único de asientos + reintento automático (hasta 3 veces) |
| S63 | Ticket | Texto plano con una entrada por asiento (código, obra, función, sala, ubicación, asiento, precio) y el detalle de cobro (subtotal, descuento y motivo, total, forma de pago). La pestaña "Ventas recientes" permite reimprimirlo |

### Decisiones tomadas en la Parte 8 (agregadas a la sección 6)
| # | Tema | Decisión |
|---|---|---|
| S64 | Descuento en la web | El usuario web **no recibe descuento de socio** (el enunciado y el BPMN web no lo contemplan): solo promociones vigentes. `venta.socio_id` queda `NULL` en ventas web. *(Era el punto a confirmar; si el equipo quiere vincular usuario web con socio por documento, es un cambio en `iniciar_compra_web`.)* |
| S65 | Reserva de asientos | Al "Continuar al pago" los asientos quedan reservados 10 minutos (venta `pendiente_pago`, entradas válidas). Si no se paga, la reserva vence y se liberan. Un usuario tiene una sola compra pendiente a la vez |
| S66 | Pago externo | Pantalla simulada con tres botones: Aprobar, Rechazar y Cancelar compra. Aprobar → `pagada` + ticket + correo simulado; Rechazar/Cancelar → `rechazada` + asientos liberados |
| S67 | Ticket electrónico | Las entradas se crean al reservar y se **emiten en el mismo instante en que se confirma el pago** (misma transacción que el registro del correo), por lo que no puede haber "pago ok con ticket demorado" (problema del caso). El ticket siempre se puede reconstruir desde la BD ("Mis compras") |
| S68 | Correo | Simulado: se registra en `envio_correo` (destinatario, asunto, fecha) y el ticket se muestra en pantalla |
| S69 | Selección de asientos | Por ubicación: multiselect de números libres + mapa HTML (verde libre, gris ocupado, azul elegido). Máximo 10 en total |
| S70 | Mayoría de edad | Se valida al registrarse y también al comprar |
| S71 | Registro | Pestaña "Registrarme" dentro de "Cliente web" del login (P15). Tras registrarse, el usuario queda logueado |
| S72 | Cancelar función | Las compras web pendientes de una función cancelada pasan a `rechazada` (ya lo hacía la Parte 5) y no se pueden pagar (hay una prueba) |

### Decisiones tomadas en la Parte 9 (agregadas a la sección 6)
| # | Tema | Decisión |
|---|---|---|
| S73 | Qué es una venta | Solo las ventas `pagada` cuentan. Reservas web pendientes, pagos rechazados/vencidos y anuladas se muestran en otra pestaña, sin sumarse |
| S74 | Fecha del filtro | El período filtra por la fecha en que se hizo la **venta**, no por la fecha de la función |
| S75 | Ocupación | Es la actual de la función (todas sus entradas pagadas sobre las 600 butacas), sin importar el período filtrado |
| S76 | Sugerencias | Solo para funciones futuras: ≥ 80% de ocupación = "alta demanda: evaluar nueva función o ajustar precios"; < 20% = "baja convocatoria: evaluar promoción o cancelación". Umbrales en constantes de `core/informes.py` |
| S77 | Funciones sin ventas | Las funciones programadas sin ventas aparecen en cero (para detectar baja convocatoria); no aparecen las finalizadas ni canceladas sin ventas pagadas |
| S78 | Período por defecto | "Últimos 30 días" (la demo tiene ventas históricas de los últimos 3 días). Presets: Hoy, Últimos 7 días, Últimos 30 días, Este mes, Todo y Personalizado |
| S79 | Exportación | CSV (con BOM UTF-8 para abrir bien los acentos en Excel) del informe por función y del detalle de ventas |
| S80 | Acceso | Gerencia y administrativo |

---

## 10. Estructura de proyecto (REAL, tal como quedó)

```
capaz_prototipo/
├── app.py                  # Streamlit: login + menú por rol + despacho de vistas (crea la BD sola si falta; admin puede reiniciar datos demo)
├── README.md               # qué es, instalación, ejecución, usuarios demo, limitaciones (Parte 10)
├── MANUAL_PANTALLAS.md     # las 19 pantallas: objetivo, cómo llegar y cómo obtener cada captura (Parte 10)
├── .gitignore
├── .streamlit/config.toml  # tema (color) y sin estadísticas de uso
├── init_db.py              # crea/recrea la BD con datos demo  (python init_db.py)
├── verificar_bd.py         # chequeos de datos y restricciones (python verificar_bd.py)
├── requirements.txt        # streamlit, pandas
├── CONTEXTO_PROTOTIPO.md   # este archivo
├── data/
│   └── capaz.db            # base SQLite demo ya generada
├── core/
│   ├── __init__.py
│   ├── db.py               # conexión y helpers
│   ├── schema.py           # SQL de las tablas
│   ├── seed.py             # datos demo
│   ├── reglas.py           # REGLAS DE NEGOCIO (Parte 2)
│   ├── auth.py             # login personal y cliente web (Parte 3)
│   ├── abm.py              # ABM genérico declarativo (Parte 4; incluye 'obra' desde la Parte 5)
│   ├── programacion.py     # funciones: programar/reprogramar/cancelar/cartelera (Parte 5)
│   ├── socios.py           # socios: alta, cobro de cuotas, recibos, baja/reingreso (Parte 6)
│   ├── ventas.py           # ventas de entradas (boletería y web), tickets (Partes 7 y 8)
│   ├── informes.py         # informes de ventas unificados (Parte 9)
│   └── navegacion.py       # menú y permisos por rol (Parte 3)
├── tests/
│   ├── __init__.py
│   ├── test_reglas.py      # 18 pruebas (python -m unittest tests.test_reglas -v)
│   ├── test_auth.py        # 6 pruebas de login y permisos (python -m unittest tests.test_auth -v)
│   ├── test_abm.py         # 9 pruebas del ABM
│   ├── test_programacion.py # 15 pruebas de funciones y obras
│   ├── test_socios.py      # 15 pruebas de socios
│   ├── test_ventas.py      # 16 pruebas de ventas
│   ├── test_web.py         # 14 pruebas de venta web y registro
│   ├── test_informes.py    # 11 pruebas de informes
│   └── test_circuito_demo.py # 1 prueba del circuito completo de la demo (sección 8)
└── vistas/                 # una pantalla por módulo; cada uno expone mostrar(sesion)
    ├── __init__.py
    ├── login.py            # P01 (+ P15 registro web, Parte 8)
    ├── inicio.py           # P02
    ├── componentes.py      # piezas de UI compartidas: widget(), abm_consultar/registrar/modificar(), avisar(), mostrar_mensajes()
    ├── maestros.py         # P03–P08 (ABM de catálogos, Parte 4)
    ├── obras.py            # P09 (Parte 5)
    ├── cartelera.py        # P10 (Parte 5)
    ├── socios.py           # P11, P12, P13 (Parte 6)
    ├── boleteria.py        # P14 (Parte 7)
    ├── compra_web.py       # P16, P17, P18 (Parte 8)
    ├── informes.py         # P19 (Parte 9)
    └── placeholder.py      # aviso 'se construye en la Parte N' para secciones aún no hechas
```

### Funciones clave disponibles
**`core/db.py`**
- `get_connection(db_path=None)` → conexión sqlite3 con `row_factory=Row` y FK activadas.
- `conexion(db_path=None)` → context manager: commit si todo bien, rollback si hay excepción. Usar para operaciones de varios pasos (ej. una venta con sus entradas).
- `consultar(sql, params=(), db_path=None)` → lista de dicts.
- `consultar_uno(sql, params=(), db_path=None)` → dict o None.
- `ejecutar(sql, params=(), db_path=None)` → lastrowid (hace commit).
- `obtener_config(clave, default=None, db_path=None)` → valor (texto) de `configuracion`.
- `bd_existe(db_path=None)`; constantes `DB_PATH`, `BASE_DIR`.

**`core/schema.py`**: `SCHEMA`, `TABLAS`, `crear_tablas(conn)`, `borrar_bd()`, `recrear_bd()`.

**`core/seed.py`**: `cargar_datos_demo(conn, hoy=None)`, `inicializar_bd(db_path=None, con_datos_demo=True)` (borra y recrea todo).

**`core/reglas.py`** (solo LEE la BD; las escrituras van en cada pantalla/parte). Todas aceptan `db_path=None`; las de fecha aceptan `hoy`/`ahora` opcional para probar.
- *Parámetros:* `monto_cuota()`, `descuento_socio_pct()`, `mayoria_edad()` (leen `configuracion`).
- *Edad:* `calcular_edad(fecha_nac, hoy)`, `es_mayor_de_edad(fecha_nac, hoy)`.
- *Socios:* `buscar_socio(nro_doc, tipo_doc="DNI")` → dict|None · `periodos_adeudados(socio_id, hoy)` → lista de 'YYYY-MM' (desde el alta hasta el mes actual, sin cuota pagada) · `estado_socio(socio_id, hoy)` y `estado_socio_por_documento(nro, tipo, hoy)` → dict con `existe, socio, activo, periodos_adeudados, cuotas_adeudadas, deuda_total, al_dia, debe_mas_de_un_periodo, mensaje` · `debe_ofrecerse_pago_total(socio_id)`.
- *Descuentos:* `promociones_vigentes(funcion_id, hoy)` · `calcular_descuento(funcion_id, socio_id=None, hoy)` → `{porcentaje, motivo, origen('socio'/'promocion'/None), promocion_id, candidatos}`.
- *Precio:* `precio_unitario(funcion_id, tipo_id)` · `contar_por_tipo([(tipo_id, nro),...])` → `{tipo_id: cant}` · `calcular_importe(funcion_id, {tipo_id: cant}, socio_id=None, hoy)` → `{items, cantidad_entradas, subtotal, descuento_pct, descuento_monto, motivo_descuento, origen_descuento, total}` · `validar_cantidad_entradas(n)` (1 a `MAX_ENTRADAS_POR_COMPRA`=10) → lista de errores.
- *Asientos:* `capacidad_tipo`, `asientos_ocupados(funcion_id, tipo_id)` → set · `asientos_libres(...)` → lista · `disponibilidad_funcion(funcion_id)` → por tipo `{capacidad, ocupados, libres}` · `validar_asientos(funcion_id, [(tipo_id, nro),...])` → lista de errores · `proponer_asientos(funcion_id, tipo_id, cantidad)` → consecutivos si hay, si no los primeros libres; `[]` si no alcanzan.
- *Funciones/salas:* `funcion_vendible(funcion_id, ahora)` → `(bool, motivo)` · `cartelera_vendible(ahora)` → funciones a la venta con `libres` · `validar_programacion(sala_id, fecha, hora, funcion_id_excluir=None, ahora)` → lista de errores · `funciones_afectadas_por_sala(sala_id)`.

**Patrón para guardar una venta (Partes 7 y 8):** validar con `reglas` (funcion_vendible, validar_cantidad_entradas, validar_asientos, calcular_importe) y luego insertar `venta` + `entrada`s dentro de un solo `with conexion() as conn:` para que sea atómico. El índice único de `entrada` es la última barrera contra la doble venta (capturar `sqlite3.IntegrityError`).

**`core/abm.py`** (sin Streamlit): ABM genérico y declarativo. `ENTIDADES` describe 9 catálogos: `genero, tipo_ubicacion, sala, promocion, cargo, empleado, pais, provincia, localidad`. Cada uno tiene `titulo, singular, icono, pantalla, tabla, objetivo, campos[], unicos, validar, avisos, listado (SQL con alias en español), etiqueta_sql`. Tipos de campo: `texto, entero, decimal, fecha, select_fk, select_fijo, bool` (con `requerido, min, max, patron, default, opciones, sql, tabla_fk`).
- `listar(clave)` → lista de dicts (columnas en español, incluye "ID") · `opciones_registro(clave)` → `[(id, etiqueta)]` · `opciones_campo(campo)` · `obtener(clave, id)` → fila cruda.
- `validar(clave, datos, id_actual)` → `(limpios, errores)` · `crear(clave, datos)` → `(id|None, errores)` · `actualizar(clave, id, datos)` → `(ok, errores, avisos)`.
- Los errores son textos listos para mostrar. Los *avisos* no bloquean (ej.: sala inhabilitada con funciones futuras). Únicos se comparan sin distinguir mayúsculas. **No hay baja** (el alcance es Registrar/Actualizar/Consultar).
- **Reutilizable en Partes 5 y 6:** para obras y funciones se puede AGREGAR una entrada a `ENTIDADES` (obras es un ABM simple) o escribir validaciones aparte con `reglas.validar_programacion`; las funciones tienen lógica propia (reprogramar/cancelar), por eso conviene una vista dedicada.

**`core/programacion.py`** (sin Streamlit; usa `reglas.validar_programacion`):
- `listar_funciones(desde, hasta, obra_id, sala_id, solo_programadas=False, ahora)` → dicts con `id, fecha, hora, obra_id, obra, genero, sala_id, sala, estado_sala, precio_platea, precio_palco, estado, vendidas, capacidad, libres, estado_visible`.
- `estado_visible(f, ahora)` → "Programada" / "Programada (sala inhabilitada)" / "Finalizada" / "Cancelada" · `obtener_funcion(id)` · `detalle_funcion(id)` → `{funcion, disponibilidad, ventas_por_canal, recaudacion_total, promociones}` · `actualizar_estados_finalizadas()` → pasa a 'finalizada' las programadas cuyo horario ya pasó (la vista de cartelera lo llama al abrir).
- `programar_funcion(obra_id, sala_id, fecha, hora, precio_platea, precio_palco)` → `(id|None, errores)` · `reprogramar_funcion(id, sala_id, fecha, hora, precio_platea, precio_palco)` → `(ok, errores, avisos)` · `impacto_cancelacion(id)` → `{entradas_anuladas, ventas_afectadas, monto_a_devolver}` · `cancelar_funcion(id)` → `(ok, errores, resumen)` · `devoluciones_pendientes()` → ventas pagadas anuladas de funciones canceladas (**úsese en el informe de la Parte 9**).
- `hora` acepta `'HH:MM'` o `datetime.time`; `fecha` acepta `date` o ISO.

**`core/abm.py`** ahora incluye la entidad `obra` (con `en_maestros: False`, así no aparece en el ABM de maestros). Año de la obra entre 1800 y año actual + 1; único por (nombre, año).

**`core/informes.py`** (sin Streamlit; solo lee). Constantes `ALTA_DEMANDA_PCT = 80`, `BAJA_CONVOCATORIA_PCT = 20`, `PRESETS`, `ESTADOS_NO_CONCRETADOS`. Todas las funciones aceptan los mismos filtros: `desde, hasta` (fecha de la **venta**), `obra_id, funcion_id, canal ('boleteria'/'web'), forma_pago`.
- `ventas(..., estados=('pagada',))` → detalle de ventas (id, fecha_hora, canal, obra, función, forma_pago, subtotal, descuento_pct, descuento_monto, motivo_descuento, total, entradas, estado).
- `resumen(...)` → `{ventas, entradas, subtotal, descuentos, total, ticket_promedio, por_canal{boleteria,web}, por_forma_pago[], por_dia[]}`.
- `informe_por_funcion(..., incluir_sin_ventas=True)` → `{filas, totales}`: una fila por función con boletería y web unificadas (ventas, entradas, totales por canal, descuentos, `ocupacion_pct` actual, `sugerencia`). Incluye funciones programadas sin ventas (si no hay filtro de canal ni de forma de pago).
- `sugerencia(ocupacion_pct, estado_visible)` → texto solo para funciones futuras (alta demanda / baja convocatoria).
- `ventas_no_concretadas(...)` → por estado (`pendiente_pago`, `rechazada`, `anulada`) cantidad e importe · `devoluciones()` → `{filas, total}` (envuelve `programacion.devoluciones_pendientes`).
- `formas_de_pago()` · `rango_preset(nombre, hoy)` → `(desde, hasta)`.
- **Regla clave:** solo `estado = 'pagada'` es venta real. El resumen y el informe por función suman exactamente lo mismo (hay una prueba).

**`core/ventas.py`** (sin Streamlit). `FORMAS_PAGO = [Efectivo, Débito, Crédito, Transferencia]`, `CANALES = (boleteria, web)`.
- **`crear_venta(canal, funcion_id, forma_pago, *, cantidades=None, asientos=None, socio_id=None, usuario_sistema_id=None, usuario_web_id=None, cliente_documento=None, estado='pagada', hoy=None, ahora=None)` → `(resultado | None, errores)`**. Función central para AMBOS canales. Se indica `cantidades={tipo_id: n}` (el sistema asigna asientos consecutivos) **o** `asientos=[(tipo_id, nro), ...]` (asientos elegidos; es lo que usará la web), nunca los dos (si no, `ValueError`). `estado` = `'pagada'` o `'pendiente_pago'` (web, hasta confirmar el pago).
  - Valida: canal, estado, forma de pago (solo en boletería), `reglas.funcion_vendible`, 1–10 entradas, tipos existentes, asientos libres (si son explícitos).
  - Recalcula el importe y el descuento **en el instante** con `reglas.calcular_importe` (no confía en lo que mostró la pantalla). `venta.socio_id` solo se guarda si el beneficio aplicado fue el de socio (`origen_descuento == 'socio'`).
  - Inserta `venta` + `entrada`s en una transacción; el código de entrada es `CP{venta_id:06d}-{n:02d}`; `entrada.precio` = precio unitario SIN descuento (la suma da `venta.subtotal`).
  - Si el índice único de asientos salta (otro canal ocupó un asiento), deshace todo y **reintenta hasta 3 veces** reasignando asientos; con asientos explícitos devuelve error.
  - Resultado: `{venta_id, subtotal, descuento_pct, descuento_monto, motivo_descuento, total, estado, entradas: [{codigo, tipo_ubicacion_id, asiento, precio}]}`.
- `registrar_venta_boleteria(funcion_id, cantidades, forma_pago, usuario_sistema_id, cliente_documento, socio_id=None)` → igual resultado. Documento del cliente obligatorio (6–12 alfanuméricos, se quitan puntos).
- `obtener_venta(venta_id)` (con `entradas` y datos de función) · `texto_tickets(venta_id)` (entradas + totales en texto plano, para `avisar("codigo", ...)`) · `ventas_recientes(limite=20, canal=None)`.
- **Flujo web (Parte 8), todo en `core/ventas.py`:** `RESERVA_MINUTOS = 10`.
  - `iniciar_compra_web(usuario_web_id, funcion_id, asientos, hoy, ahora)` → `(resultado | None, errores)`: valida que el usuario exista y sea **mayor de edad**, vence reservas viejas, rechaza si ya tiene una compra pendiente, y llama a `crear_venta('web', ..., asientos=..., estado='pendiente_pago', forma_pago='Plataforma externa', socio_id=None)`. Los asientos quedan **reservados** (entradas válidas).
  - `venta_pendiente_web(usuario_web_id)` → venta (con `entradas` y `vence`) o `None` (permite retomar el pago tras recargar).
  - `confirmar_pago(venta_id, ahora)` → `({venta_id, destinatario, total} | None, errores)`: pendiente → `pagada` + registra el correo en `envio_correo`, en una transacción. Falla si la reserva venció.
  - `rechazar_pago(venta_id)` → `(ok, errores)`: venta `rechazada` y entradas `anulada` (libera asientos). También sirve para "cancelar compra".
  - `expirar_ventas_pendientes(minutos, ahora)` → cantidad vencida (pendiente → `rechazada`, entradas → `anulada`).
  - `ventas_web_usuario(usuario_web_id)` ("Mis compras") · `correos_de_venta(venta_id)`.
  - **Estados de venta y su efecto en informes (Parte 9):** contar SOLO `estado = 'pagada'` como venta real; `pendiente_pago` es una reserva; `rechazada` = pago rechazado/vencido/cancelado; `anulada` = pagada pero anulada (función cancelada → devolución pendiente).

**`core/socios.py`** (sin Streamlit; escribe en BD, cada operación en UNA transacción). Constantes `TIPOS_DOC = [DNI, LE, LC, Pasaporte]`, `FORMAS_PAGO = [Efectivo, Débito, Crédito, Transferencia]`.
- `validar_datos(datos, id_actual, hoy)` → `(limpios, errores)` (todos los campos obligatorios; documento sin puntos; correo en minúsculas; único por tipo+nro).
- `alta_socio(datos, forma_pago, hoy, ahora)` → `({socio_id, recibo_id, monto} | None, errores)`: registra el socio y **cobra la primera cuota** (mes de hoy) emitiendo recibo.
- `actualizar_datos(socio_id, datos)` → `(ok, errores)` (nombre, apellido, teléfono, correo, nacimiento; el documento no se modifica).
- `dar_de_baja(socio_id)` → `(ok, errores)` (solo sin deuda) · `reactivar_socio(socio_id, forma_pago, hoy, ahora)` → `({socio_id, recibo_id|None, monto} | None, errores)`.
- `cobrar_cuotas(socio_id, periodos, forma_pago, hoy, ahora)` → `({socio_id, recibo_id, monto, periodos} | None, errores)` (se paga **en orden**, desde la más antigua; crea las cuotas de períodos sin fila) · `cobrar_deuda_total(socio_id, ...)` · `comprobante_deuda(socio_id)` → `(texto | None, errores)` (ticket de deuda, no registra nada).
- Consultas: `condicion(estado)` → "Al día"/"Con deuda"/"Baja" · `listar_socios(texto)` → dicts con `condicion, cuotas_adeudadas, deuda_total` · `cuotas_socio(socio_id)` (historial, nueva→vieja) · `recibos_socio(socio_id)` · `texto_recibo(recibo_id)` (texto plano imprimible; la forma de pago va dentro de `recibo.detalle`).
- **Para ventas (Partes 7 y 8):** el socio se identifica con `reglas.estado_socio_por_documento(nro, tipo)` y el descuento sale de `reglas.calcular_descuento(funcion_id, socio_id)`; no hace falta nada de `socios.py` salvo `FORMAS_PAGO` si se quiere reutilizar.

**`vistas/componentes.py`** ahora soporta el nivel de mensaje diferido `"codigo"` (`avisar("codigo", texto, clave)`) que muestra el texto en un bloque de ancho fijo: **usarlo para tickets y recibos**.

**`vistas/componentes.py`** (piezas base): `widget(campo, valor, key)`, `entidad(clave)`, `abm_consultar(e)`, `abm_registrar(e, flash)`, `abm_modificar(e, flash)`, `avisar(nivel, texto, clave)`, `mostrar_mensajes(clave)`, `mostrar_errores(lista)`. Cada pantalla usa su propia clave de mensajes diferidos (`abm_flash`, `obras_flash`, `cartelera_flash`). **Usar estas piezas en las Partes 6, 7 y 8** (formularios con `st.form` + `st.rerun()` tras éxito, mensajes con `avisar`).

**`vistas/maestros.py`**: selector de catálogo + pestañas Consultar (con buscador) / Registrar / Modificar. Helpers: `_widget(campo, valor, key)` (dibuja el control según el tipo) y mensajes diferidos con `st.session_state["abm_flash"]` (se muestran tras el `st.rerun()`). Patrón reutilizable para otras vistas con formularios.

**`core/auth.py`** también tiene `registrar_usuario_web(datos, hoy)` → `(usuario_id | None, errores)` (P15): valida documento, nombre/apellido, correo, contraseña (mín. 6, coincide con `password2` si viene), **mayoría de edad** (`reglas.es_mayor_de_edad`), correo único (sin distinguir mayúsculas) y documento único. Constantes `TIPOS_DOC`, `PASSWORD_MIN`.

**`core/auth.py`** (login): `autenticar_sistema(usuario, password)` y `autenticar_web(correo, password)` → **sesión** (dict) o `None`. Sesión = `{tipo ('sistema'/'web'), id, nombre, rol, identificador}` (la web agrega `fecha_nacimiento`). Roles: `boletero`, `administrativo`, `gerencia`, `cliente`. Contraseñas en texto plano (S12). Las consultas usan parámetros (`?`), no hay inyección SQL.

**`core/navegacion.py`** (sin Streamlit): `MENU` (lista de ítems con `id, titulo, icono, modulo, parte, roles, pantallas, objetivo`), `ROL_LABEL`, `menu_para(rol)`, `item_por_id(id)`, `puede_acceder(rol, id)`.

**Cómo agregar una pantalla real (Partes 4 a 9):** crear `vistas/<modulo>.py` (el nombre = campo `modulo` del ítem en `MENU`) con `def mostrar(sesion): ...`. `app.py` lo detecta solo (reemplaza al placeholder); NO hay que tocar `app.py`. Solo se edita `MENU` si cambia el menú o los permisos.

**Menú por rol (id → módulo, parte):** `inicio`→inicio (3) · `boleteria`→boleteria (7) · `cartelera`→cartelera (5) · `obras`→obras (5) · `socios`→socios (6) · `maestros`→maestros (4) · `informes`→informes (9) · `compra_web`→compra_web (8).
- boletero: inicio, boleteria, cartelera · administrativo: inicio, boleteria, cartelera, obras, socios, maestros, informes · gerencia: inicio, cartelera, informes · cliente: inicio, compra_web.

**Convenciones de las vistas:** usar `st.session_state["sesion"]` (llega como parámetro `sesion`); datos siempre vía `core.db` y `core.reglas`; **no** pasar `use_container_width` (deprecado en versiones nuevas de Streamlit; `st.dataframe` ya ocupa el ancho); usar `hide_index=True` en tablas.

### Datos demo cargados
- **Usuarios internos:** `boletero/boletero123`, `admin/admin123`, `gerencia/gerencia123`. **Cliente web:** `juan@demo.com/demo123` (también `ana@demo.com`, `pablo@demo.com`, misma clave).
- **Socios (cuotas impagas):** García María DNI 30111222 (0, al día) · Sosa Sofía 35888999 (0, alta este mes) · Rodríguez Laura 32777666 (1) · Pérez Carlos 28999888 (3) · López Martín 27123456 (4).
- **Salas:** 1–4 habilitadas, 5 inhabilitada.
- **Obras (5):** Noches de Verano, El Gran Reencuentro, Rock en Escena, La Cena de los Tontos, Mundo Mágico.
- **Funciones (11):** 3 pasadas (finalizadas, con ventas), 7 futuras programadas (días +1 a +4; f1 y f2 son la misma obra, misma hora, salas 1 y 2) y 1 cancelada.
- **Promociones:** "Promo Verano Comedia" 15% (vigente, sobre *Noches de Verano*) y "Promo Lanzamiento" 20% (vencida, general).
- **Ventas históricas:** 25 (boletería y web) con sus 57 entradas, sobre las funciones pasadas.
- Geografía (7 países, 3 provincias, 5 localidades), 6 géneros, 6 cargos, 5 empleados.

### Cómo ejecutar
```
pip install -r requirements.txt
python init_db.py                         # (opcional: ya viene data/capaz.db generada; BORRA y recrea)
python verificar_bd.py                    # debe terminar en "todo correcto"
python -m unittest discover -s tests -t . -v   # 24 pruebas (si falla discover: tests.test_reglas y tests.test_auth por separado)
streamlit run app.py                      # abre el login en el navegador
```

---

## 11. Archivos a pasar para continuar en un chat nuevo

- Siempre: el **`.zip` completo** del proyecto (incluye este archivo y la BD demo).
- Alternativa liviana para la Parte 3: este `CONTEXTO_PROTOTIPO.md` + `core/db.py` + `core/reglas.py` + `app.py` (y `core/seed.py` para ver los usuarios demo). Para las Partes 5 a 9 conviene el zip completo.

---

## 12. Reglas de trabajo con el asistente

1. Se avanza **de a una parte**; no se adelanta trabajo de partes siguientes.
2. Al terminar cada parte se entrega: código funcionando, **explicación** (qué se usó y cómo funciona), el **`.zip`** actualizado y este **contexto actualizado**.
3. Se ignora todo lo relativo a la exposición oral; solo importa el prototipo.
4. Las decisiones nuevas se agregan a la sección 6 y las funciones clave a la sección 13.

---

## 13. Registro de lo hecho (se completa parte por parte)

### Parte 0 – Base y contexto ✅
- Se fijó el alcance, la tecnología (Python + SQLite + Streamlit), los supuestos (sección 6), los roles, la lista de 19 pantallas (sección 7) y el circuito de demostración (sección 8).
- Se creó este archivo.
- **No hay código todavía.**

### Parte 1 – Estructura y base de datos ✅
- Se creó el proyecto, el modelo de datos de 20 tablas, el seed con datos demo y la pantalla mínima `app.py`.
- Restricciones en la BD: doble venta de asiento imposible, superposición de funciones en sala y horario imposible, socio duplicado imposible, estados con CHECK.
- Verificado con `verificar_bd.py` (8 chequeos OK). `app.py` compila, pero **no se pudo ejecutar con Streamlit en el entorno del asistente** (sin acceso a internet para instalarlo): hay que probarlo localmente.
- **Pendiente para Parte 2:** crear `core/reglas.py`. Las reglas leen `configuracion` y las tablas ya existentes; no se modifica el esquema salvo que aparezca una necesidad (se anotaría acá).
### Parte 2 – Reglas de negocio ✅
- Se creó `core/reglas.py` (ver funciones clave en sección 10) y `tests/test_reglas.py` con 18 pruebas que pasan (`python -m unittest tests.test_reglas -v`).
- Cubre: mayoría de edad, estado/deuda de socio (calculado en el momento), pago total ofrecido si debe más de 1 período, promociones vigentes, descuento (mayor entre socio y promoción), precio e importe, disponibilidad y asignación de asientos, validación de programación de funciones, funciones vendibles y cartelera.
- No se modificó el esquema de la BD ni el seed (la `capaz.db` de la Parte 1 sigue sirviendo).
- **Pendiente para Parte 3:** crear login por rol (boletero/administrativo/gerencia + cliente web), `app.py` con navegación y carpeta `vistas/`. Las funciones de autenticación van en la Parte 3 (no están en `reglas.py`).
### Parte 3 – App base ✅
- Se crearon `core/auth.py`, `core/navegacion.py`, `vistas/login.py` (P01), `vistas/inicio.py` (P02), `vistas/placeholder.py`, `.streamlit/config.toml` y se reescribió `app.py` (la pantalla de estado de la Parte 1 ya no existe).
- Pruebas: `tests/test_auth.py` (6 pruebas) → junto con las 18 de reglas, **24 pruebas OK**.
- Además se hizo una prueba de humo con Streamlit **simulado (mock)**: login válido e inválido y las 15 combinaciones rol×sección corrieron sin errores. **No se pudo probar con Streamlit real** en el entorno del asistente (sin internet): hay que verificar visualmente con `streamlit run app.py`.
- Las secciones que aún no existen muestran "Esta sección se construye en la Parte N".
- **Pendiente para Parte 4:** crear `vistas/maestros.py` con un componente genérico de ABM (alta, modificación, consulta) para géneros, tipos de ubicación, salas, promociones, cargos, empleados (RR HH), países, provincias y localidades. Debe avisar con `reglas.funciones_afectadas_por_sala` al inhabilitar una sala.
### Parte 4 – ABM de soporte ✅
- Se crearon `core/abm.py` (9 catálogos descritos de forma declarativa), `vistas/maestros.py` (P03–P08) y `tests/test_abm.py` (9 pruebas). En total, **33 pruebas OK** (`python -m unittest discover -s tests -t . -v`).
- Prueba de humo con Streamlit **simulado**: la pantalla se dibuja para los 9 catálogos, "Guardar cambios" sin modificar nada funciona en los 9, y "Registrar" con datos vacíos muestra errores sin romperse. **No se probó con Streamlit real**: verificar visualmente (en especial que el formulario se limpie tras registrar, que usa `st.session_state.pop` + `st.rerun`).
- Efecto en reglas: una promoción creada o desactivada desde el ABM se refleja de inmediato en `reglas.calcular_descuento` (hay una prueba).
- **Pendiente para Parte 5:** crear `vistas/obras.py` (alta/consulta/modificación de obras: nombre, género, director, actores, país, año) y `vistas/cartelera.py` (consulta para boletero/gerencia; para administrativo además programar, reprogramar y cancelar funciones con `reglas.validar_programacion`). Cancelar una función con ventas: marcarla `cancelada` y las ventas/entradas quedan marcadas para devolución (S13; sin lógica de reembolso). Reprogramar = actualizar fecha/hora/sala validando con `funcion_id_excluir`. Si la función tiene entradas vendidas, avisar antes de cambiar sala/fecha.
### Parte 5 – Obras y cartelera ✅
- Se crearon `core/programacion.py`, `vistas/cartelera.py` (P10), `vistas/obras.py` (P09), `vistas/componentes.py` (refactor: se movieron ahí las piezas de `maestros.py`) y `tests/test_programacion.py` (15 pruebas). Total: **48 pruebas OK** (`python -m unittest discover -s tests -t . -v`).
- Cartelera: filtros (fechas, obra, incluir canceladas/finalizadas), tabla con ocupación y detalle por función (ocupación por ubicación, ventas por canal, recaudación, promociones vigentes). Administrativo: programar, reprogramar y cancelar (con vista previa de impacto y confirmación).
- Prueba de humo con Streamlit **simulado**: cartelera con los 3 roles, obras, maestros, programar (detectó el choque de la sala 1 como debe), cancelar sin confirmar (pide confirmación) y cancelar confirmado. **No se probó con Streamlit real**.
- **Pendiente para Parte 6:** crear `vistas/socios.py` con tres pestañas: Alta de socio (P11), Consulta/estado de socio (P12) y Cobro de cuotas y recibo (P13). Reglas ya hechas en `reglas.py`: `estado_socio_por_documento`, `periodos_adeudados`, `debe_ofrecerse_pago_total`, `monto_cuota`. Falta **escribir** en BD: alta de socio (+ cobro de la primera cuota, como indica el BPMN de asociación), pago de una cuota o de todo el total adeudado, y emisión de recibo (`recibo` + marcar `cuota` como `pagada` con `fecha_pago` y `recibo_id`; las cuotas de períodos sin fila en `cuota` se **crean** al pagarlas, porque la deuda se calcula por períodos sin cuota pagada). Conviene crear `core/socios.py` con esa lógica y pruebas, y que la pantalla solo la llame.
### Parte 6 – Gestión de socios ✅
- Se crearon `core/socios.py`, `vistas/socios.py` (4 pestañas: Listado, Alta P11, Consulta y estado P12, Cobro de cuotas P13) y `tests/test_socios.py` (15 pruebas). Total: **63 pruebas OK** (`python -m unittest discover -s tests -t . -v`).
- Verificado el circuito del caso: socio con 1 cuota (cobra la cuota), con 3 cuotas (ofrece el total, cobra con un solo recibo; o emite comprobante de deuda), y que el estado cambia **al instante** al pagar (era el problema del caso). También: el mes siguiente reaparece la deuda sola.
- Prueba de humo con Streamlit **simulado**: las 4 pestañas, búsqueda por documento, baja con deuda rechazada, comprobante, cobro total, cobro de una cuota, alta válida e inválida, baja y reactivación. **No se probó con Streamlit real**.
- **Pendiente para Parte 7:** crear `core/ventas.py` (lógica de escritura: registrar venta + entradas en UNA transacción, atrapando `sqlite3.IntegrityError` del índice único de asientos) y `vistas/boleteria.py` (P14). Circuito (BPMN): elegir función de `reglas.cartelera_vendible` → cantidad de entradas y tipo de ubicación → consultar si es socio (documento) con `estado_socio_por_documento` → mostrar estado y descuento con `calcular_importe`/`calcular_descuento` → asignar asientos con `proponer_asientos` → cobrar (forma de pago) → registrar venta (`canal='boleteria'`, `usuario_sistema_id` de la sesión, `cliente_documento`, `socio_id` solo si se aplicó beneficio de socio, `motivo_descuento`) → emitir tickets (códigos `CP{venta_id:06d}-{n:02d}`) como texto con `avisar("codigo", ...)`. Caso especial del enunciado: si el estado de socio no está actualizado, el boletero NO decide: el sistema lo calcula siempre en el momento (por eso se elimina la ambigüedad).
### Parte 7 – Venta en boletería ✅
- Se crearon `core/ventas.py`, `vistas/boleteria.py` (P14: pestañas "Nueva venta" y "Ventas recientes") y `tests/test_ventas.py` (16 pruebas). Total: **79 pruebas OK** (`python -m unittest discover -s tests -t . -v`).
- Verificado: venta sin descuento, socio al día (30%), socio con deuda (sin 30%), promoción vs socio (se aplica el mayor, no se suman), pagar la deuda habilita el descuento al instante, validaciones (función cancelada/finalizada/sala inhabilitada/cantidades/forma de pago/documento), falta de lugares, asientos que no se repiten, reintento si otro canal ocupa el asiento, sin ventas "a medias", totales coherentes con las entradas.
- Se unificó el formato de moneda con punto de miles (`$15.000`) también en el mensaje de `reglas.estado_socio`.
- Prueba de humo con Streamlit **simulado** (render, cobro sin documento, cobro a no socio, socio al día / con deuda / inexistente, tope de 10 entradas) y de toda la app (15 combinaciones rol×sección). **No se probó con Streamlit real**: verificar visualmente que los campos se limpien tras cobrar y que el resumen se actualice al cambiar cantidades.
- **Pendiente para Parte 8:** `vistas/compra_web.py` (P16–P18) y el registro de usuario web (P15) dentro de la pestaña "Cliente web" de `vistas/login.py` (hoy solo hay un aviso; el login web ya existe en `core/auth.py`). Circuito (BPMN web): registrar usuario (validar mayoría de edad con `reglas.es_mayor_de_edad`, correo único, documento único, contraseña mínima) → login → elegir función → elegir asientos concretos (platea 1–350, palco 1–250, mostrar libres/ocupados con `reglas.asientos_ocupados`) → ver importe → "redirigir" a plataforma externa SIMULADA (botones Aprobar/Rechazar) → si aprueba: `confirmar_pago` + generar tickets electrónicos + simular envío por correo (`envio_correo`); si rechaza: `rechazar_pago` libera asientos. La venta web nace con `crear_venta('web', ..., asientos=[...], usuario_web_id=sesion['id'], estado='pendiente_pago', forma_pago='Plataforma externa')`. **Decidir en la Parte 8** si el usuario web aplica descuento de socio (el enunciado y el BPMN web no lo contemplan: por defecto solo promociones, `socio_id=None`). Considerar también el caso del enunciado "pago ok pero ticket demorado": el ticket se genera al confirmar el pago en la misma transacción.
### Parte 8 – Venta web ✅
- Se crearon `vistas/compra_web.py` (P16 elegir función y asientos con mapa, P17 pago externo simulado, P18 ticket electrónico / "Mis compras"), el registro de usuarios web en `vistas/login.py` (P15) y `core/auth.registrar_usuario_web`; se ampliaron `core/ventas.py` (flujo web) y se agregó `tests/test_web.py` (14 pruebas). Total: **93 pruebas OK** (`python -m unittest discover -s tests -t . -v`).
- Verificado: registro (menor de edad rechazado, cumple 18 hoy sí, correo/documento únicos, contraseñas), reserva que retiene asientos y aplica solo promoción, aprobar (ticket + correo), rechazar (libera), reserva vencida (no se puede pagar), una pendiente por usuario, choque con boletería, función cancelada, "Mis compras".
- Prueba de humo con Streamlit **simulado** (elegir, continuar al pago, pantalla de pago, aprobar, rechazar, registro válido y de menor de edad, tabla de compras). **No se probó con Streamlit real**: verificar visualmente el mapa de asientos (HTML), el multiselect de 350 números y el flujo completo con `juan@demo.com / demo123`.
- **Pendiente para Parte 9:** `vistas/informes.py` (P19) y `core/informes.py` con el informe de ventas por función UNIFICANDO boletería y web (contar solo `estado='pagada'`), filtros (fechas, forma de pago, función/obra, canal), totales, descuento otorgado, gráficos simples (`st.bar_chart`) y la lista de devoluciones pendientes (`programacion.devoluciones_pendientes()`). Alcance de la 3ra entrega: "Registrar [Ventas | Fecha | Forma de pago | Nombre de función]" y "Emitir Informe de Ventas". Mostrar también ventas pendientes/rechazadas como información aparte. Acceso: gerencia y administrativo (ya está en el menú). Ofrecer descarga CSV (`st.download_button`).
### Parte 9 – Informes de ventas ✅
- Se crearon `core/informes.py`, `vistas/informes.py` (P19: filtros + 4 pestañas: Resumen, Por función, Detalle de ventas, Pendientes y devoluciones) y `tests/test_informes.py` (11 pruebas). Total: **104 pruebas OK** (`python -m unittest discover -s tests -t . -v`).
- Verificado: boletería + web en una sola fila por función, totales coherentes (suma por canal = total; resumen = informe por función), reservas/rechazos que no cuentan, ocupación y sugerencias, funciones sin ventas, filtros (canal, forma de pago, fechas, obra, función), cancelación de función → ventas anuladas → devolución pendiente.
- Prueba de humo con Streamlit **simulado** (los 6 escenarios: períodos, sin ventas, con ventas, devoluciones, filtros combinados). **No se probó con Streamlit real**: verificar visualmente los gráficos (`st.bar_chart`) y la descarga de CSV.
- **Pendiente para Parte 10:** (1) revisión de punta a punta del circuito de demostración (sección 8) con Streamlit REAL; (2) escribir `README.md` (qué es, requisitos, instalación, cómo ejecutar, usuarios demo, estructura, cómo correr las pruebas, limitaciones del prototipo); (3) manual de ejecución / guion de uso por pantalla (P01–P19) con su objetivo, útil para las capturas que pide la consigna; (4) revisar que `requirements.txt` esté completo y que `python init_db.py` regenere todo; (5) opcional: limpiar `verificar_bd.py`/tests duplicados y agregar un `.gitignore`. NO hay exposición oral (fuera de alcance).
### Parte 10 – Cierre ✅
- **Revisión de punta a punta:** se agregó `tests/test_circuito_demo.py`, que recorre el circuito de la sección 8 con las capas de lógica (programar función con rechazo por sala inhabilitada, socios al día/con deuda/alta con recibo, boletería con y sin descuento, pago de la deuda y descuento inmediato, registro web con menor de edad rechazado, compra y pago externo, choque de asientos entre canales, informe unificado y cancelación con devoluciones). Total: **105 pruebas OK** (`python -m unittest discover -s tests -t . -v`), también sin advertencias de deprecación (`python -W error::DeprecationWarning ...`).
- **README.md** y **MANUAL_PANTALLAS.md** (fichas de P01–P19 con objetivo, ruta, qué hacer y qué debe verse en la captura; trazabilidad de los alcances de la 3ra entrega a pantallas; problemas del caso → solución).
- **`app.py`:** si no existe la BD, se crea sola con datos demo; el usuario administrativo tiene en el menú lateral "Datos de demostración → Reiniciar datos demo" (con confirmación) para regenerar las fechas antes de una presentación. `vistas/inicio.py` sugiere reiniciarlos si la cartelera quedó vacía.
- **Entrega:** el zip final NO incluye `data/capaz.db` (se crea al primer arranque con fechas actualizadas); `data/.gitkeep` mantiene la carpeta. `.gitignore` agregado.
- Prueba de humo de toda la app (15 combinaciones rol×sección, auto-creación de la BD, reinicio con y sin confirmar) con Streamlit **simulado**.

## 14. Limitaciones conocidas y puntos a verificar con Streamlit REAL

Todo el desarrollo se verificó con pruebas de la lógica y con un Streamlit **simulado** (el entorno del asistente no tenía internet para instalarlo). Antes de entregar, mirar en el navegador:
1. Login por rol y cierre de sesión (P01, P02).
2. ABM: que el formulario se limpie tras registrar (usa `st.session_state.pop` + `st.rerun`) y los avisos de sala inhabilitada (P03–P08).
3. Cartelera: formularios Programar / Reprogramar / Cancelar con `st.time_input` y `st.date_input` (P10).
4. Socios: búsqueda por documento (se actualiza al apretar Enter) y los recibos en bloque de código (P11–P13).
5. Boletería: que el resumen se actualice al cambiar cantidades y que el formulario se limpie tras cobrar (P14).
6. Web: mapa de asientos en HTML, multiselect de hasta 350 números, y el flujo reserva → pago → ticket (P15–P18).
7. Informes: gráficos `st.bar_chart` y descarga de CSV (P19).

Limitaciones de diseño (aceptadas para una maqueta): contraseñas en texto plano, pago y correo simulados, SQLite sin concurrencia real, sin bajas físicas, sin auditoría. Si algo falla con Streamlit real, el síntoma típico sería un parámetro de widget que cambió entre versiones: revisar `vistas/componentes.py` (widget) y `vistas/*.py`.

## 15. Parte 11 – Ajuste de los 3 informes pedidos por la cátedra

La cátedra indicó, a modo de orientación, tres informes (cada uno debe responder a una necesidad concreta y sus datos deben salir de operaciones ya definidas en los alcances):
1. **Ventas de entradas por período** (diario, semanal, mensual): fecha, función, cantidad de entradas, canal, descuentos e importes; comparar boletería y online.
2. **Asistencia y ocupación por función** (diario o semanal): entradas vendidas, ubicaciones disponibles, % de ocupación sobre la capacidad habilitada; distinguir entradas vendidas de asistencia efectiva.
3. **Estado de cuenta y cuotas de socios** (mensual): socios, cuotas correspondientes, pagos realizados y saldos pendientes.

Qué se hizo:
- `vistas/informes.py` (P19) ahora tiene esas tres pestañas. El informe 1 contiene las pestañas anteriores (Resumen, Detalle de ventas, Por función, Pendientes y devoluciones); en *Detalle de ventas* se agregó la columna "Descuento ($)". El menú pasó a llamarse **"Informes"**.
- `core/informes.py` agrega: `PRESETS_FUNCION`, `rango_funciones(nombre, hoy)`, `ocupacion_por_funcion(desde, hasta, obra_id, funcion_id, incluir_canceladas)` → `{filas, totales}` (por función: capacidad habilitada, vendidas, reservadas, disponibles, % ocupación, `por_ubicacion[]`, `asistencia_efectiva=None`), `meses_disponibles(cantidad, hoy)` y `estado_cuenta_socios(periodo, hoy, texto, solo_con_saldo)` → `{periodo, filas, totales}`.
- 10 pruebas nuevas en `tests/test_informes.py` (total del proyecto: **115 pruebas**).

Decisiones (S81 a S88):
| # | Tema | Decisión |
|---|---|---|
| S81 | Período del informe 2 | Se filtra por la **fecha de la función** (el informe 1 filtra por fecha de la venta). Presets: Hoy, Mañana, Próximos 7 días, Últimos 7 días, Próximos 30 días, Todo y Personalizado |
| S82 | Entradas vendidas | Solo ventas pagadas (boletería + web). Las reservas web sin pagar se muestran aparte como "Reservadas" y restan de los disponibles |
| S83 | Capacidad habilitada | Platea + palco (600); si la sala está inhabilitada es 0 y la ocupación se muestra como "—". Las funciones canceladas no se incluyen salvo que se tilde la opción |
| S84 | Asistencia efectiva | **No se informa**: el sistema no registra el ingreso al teatro. La pantalla lo aclara y la columna figura "No registrada". Para informarla haría falta un proceso de validación de entradas en la puerta (fuera de los alcances) |
| S85 | Cuota del mes | Pagada (pago registrado hasta el fin del mes) / Adeudada / No corresponde (alta posterior al mes, o socio de baja sin cuota paga ese mes) |
| S86 | Saldo pendiente | Es el saldo **al cierre del mes elegido**: cuotas adeudadas hasta fin de mes (sin contar lo pagado después) × monto de cuota. Por eso cobrar una deuda hoy no modifica el saldo de un mes anterior |
| S87 | Cobrado en el mes | Importe de las cuotas cuyo pago se registró durante el mes (incluye deudas de meses anteriores) |
| S88 | Morosidad | Socios activos con saldo pendiente / socios activos del informe |

Nota para la demo: el ticket, el recibo de pago de cuota y el detalle de ventas **no son** los informes pedidos; siguen existiendo (P14, P18, P11, P13) como comprobantes.
