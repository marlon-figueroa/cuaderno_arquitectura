---
chapter: 9
part: cloud_y_operaciones
status: complete
---

# Cap. 9: Serverless, edge y plataformas para desarrolladores

## Objetivos de aprendizaje

Al terminar este capítulo deberías poder:

- Distinguir **FaaS**, **BaaS**, contenedores y ejecución en el **borde**, y explicar qué responsabilidad asume el proveedor en cada modelo.
- Razonar sobre **cold start**, límites de tiempo/memoria/concurrencia y **coste por invocación** con números del marketplace, no con eslóganes.
- Diseñar un camino de petición que combine CDN, funciones en el borde y lógica de región, y nombrar el trade-off de consistencia que introduce.
- Describir una **plataforma interna para desarrolladores (IDP)**: golden paths, self-service y gobierno, sin convertirla en un portal decorativo.
- Decidir con criterios explícitos cuándo una capacidad del marketplace B2C encaja en serverless y cuándo debe vivir en un contenedor (continuidad del Capítulo 8).
- Redactar una mini decisión arquitectónica que fije runtime, límites operativos y métricas de coste.

## 1. De la máquina al evento: qué es serverless

El Capítulo 8 dejó el sistema en **contenedores orquestados**: unidades desplegables con CPU, memoria y red que el equipo sigue dimensionando. **Serverless** no elimina servidores; cambia **quién los opera** y **cuándo se paga**. El proveedor provisiona, parchea, escala y retira capacidad. El equipo declara un *handler*, un evento y unos límites. La unidad económica deja de ser “una VM encendida 24/7” y pasa a ser “una invocación que duró 180 ms con 512 MB”.

Esa frase es atractiva y peligrosa. Atractiva porque el marketplace B2C tiene picos (rebajas, un influencer, un fallo de stock viral) y valles (madrugada entre semana). Peligrosa porque “no hay servidor” no significa “no hay arquitectura”: hay contratos de evento, timeouts, idempotencia, identidad, observabilidad y un techo de concurrencia que, si se ignora, se convierte en una denegación de servicio autoinfligida.

### Tres lecturas del término

En la práctica profesional, “serverless” se usa para tres cosas distintas. Conviene nombrarlas por separado:

| Modelo | Qué compras | Quién escribe la lógica | Ejemplo en el marketplace |
|--------|-------------|-------------------------|---------------------------|
| **FaaS** (*Function as a Service*) | Ejecución de una función por evento | El equipo, en un runtime acotado | Webhook de la pasarela de pago; miniatura de imagen al publicar un SKU |
| **BaaS** (*Backend as a Service*) | APIs gestionadas (auth, archivos, notificaciones, a veces datos) | El equipo orquesta; el proveedor implementa el servicio | Login social del comprador; almacenamiento de fotos de producto |
| **CaaS / contenedor bajo demanda** | Contenedor que escala a cero y se factura por uso | El equipo empaqueta la app completa | Worker de conciliación de envíos que duerme fuera de horario |

FaaS y BaaS suelen ir juntos. Un checkout puede autenticar con un BaaS de identidad, ejecutar una función que reserva stock y dejar el motor de precios en un servicio contenedorizado. La arquitectura no es “todo Lambda” ni “todo Kubernetes”: es un **espectro de ejecución** con tres zonas de latencia y de estado.

![Figura 7.1 — Tres zonas de cómputo para una petición del marketplace: borde (CDN y funciones), región (FaaS y contenedores) y origen de datos.](imagenes/fig07_espectro_ejecucion.svg)

### Responsabilidad y relación con estilos anteriores

En FaaS el equipo parchea el **código, las dependencias del *handler* y los eventos**; el proveedor, el runtime y el *control plane*. Una clave de pasarela en texto plano sigue siendo un incidente. Lo que cambia es el **coste de no hacer nada**: el contenedor ocioso cobra réplicas; la función ociosa, en el modelo puro, cobra cero. Por eso serverless encaja en trabajo *spiky* y, a carga alta y estable, el contenedor suele ganar en euros y en control.

Serverless no rivaliza con microservicios ni con eventos: es un **modelo de despliegue y de facturación**. El Capítulo 4 fijó límites de servicio; el 4, productores y consumidores; el 5, APIs. Aquí la pregunta es si ese límite se materializa como función, contenedor o lógica en un punto de presencia.

## 2. FaaS y BaaS: invocación, cold start, límites y coste

Una función FaaS es un proceso efímero con un contrato estrecho: un evento entra, un resultado sale (o se encola), el runtime se reutiliza o se destruye. El equipo no elige el host; elige **memoria, timeout, concurrencia, desencadenador y permisos**.

### Ciclo de vida de una invocación

<!-- figura: Ciclo de vida de una invocación FaaS -->
```mermaid
stateDiagram-v2
  direction LR
  [*] --> Frio
  Frio --> Init: llega evento
  Init --> Caliente: runtime listo
  Caliente --> Caliente: invocaciones seguidas
  Caliente --> Frio: inactividad
```

1. **Frío**: no hay proceso. El proveedor reserva un *sandbox*, descarga el artefacto, arranca el runtime (Node, Python, JVM…) y ejecuta el código de inicialización (importaciones, clientes SDK, conexión a red privada).
2. **Caliente**: el proceso existe. La siguiente invocación reutiliza conexiones y memoria. La latencia cae.
3. **Reenfriamiento**: tras un periodo de inactividad (minutos, no horas predecibles) el *sandbox* desaparece. El siguiente evento vuelve a pagar el arranque.

El **cold start** no es un bug: es el precio de escalar a cero. Duele cuando el p99 de una API síncrona (búsqueda, precio, checkout) incluye el arranque. Duele menos en un webhook asíncrono o en un *cron* de conciliación.

Tácticas, cada una con coste: paquete e importaciones mínimas; runtime ligero (a menudo a costa del ecosistema); *provisioned concurrency* (dejas el pago puro por uso); sacar el camino síncrono a contenedor; lógica breve en el borde (sección 3). Un cold start de 1,2 s en “añadir al carrito” es inaceptable; el mismo 1,2 s al generar la miniatura que sube el vendedor es irrelevante.

### Cold start medido: webhook frente a ficha

Esta subsección **mide** el arranque. Los números son de **orden de magnitud didáctico**: hay que repetirlos en la cuenta, la región y el runtime reales.

Dos caminos del marketplace, dos presupuestos distintos:

| Camino | Quién espera | Presupuesto de latencia | Cold start tolerable |
|--------|--------------|-------------------------|----------------------|
| Webhook de pasarela (`PaymentConfirmed`) | La pasarela, con reintento propio | Segundos; el comprador ya vio “pago en verificación” | Sí, si el p95 de *handler* caliente sigue en cientos de ms y el reintento es idempotente |
| Ficha de producto (precio visible + “añadir”) | El comprador en LTE | p95 de API < 300 ms (Capítulo 10) | No: un arranque de 800–1 500 ms se come el presupuesto entero |
| Miniatura al publicar un SKU | El vendedor, asíncrono | Minutos | Sí: el cold start es ruido frente a la subida del *blob* |
| Clic de pagar | El comprador | p95 de checkout < 800 ms (Capítulo 10) | No: FaaS síncrono aquí está prohibido en el *golden path* |

Una medición útil separa **cuatro tramos**, no un único “tardó 1,4 s”:

1. **Reserva del *sandbox***: runtime ligero, decenas o pocos cientos de ms; JVM o .NET con muchas dependencias, 1–3 s.
2. **Descarga e init del artefacto**: un zip de 8 MB arranca distinto que una imagen de 180 MB con ORM, pasarela y tres *drivers*.
3. **Código de inicialización**: SDK, TLS y, si hay VPC, la interfaz de red privada. Un ORM que calienta el *pool* en el init abre una conexión extra por cold start.
4. **Primera ejecución del *handler***: verificar firma, inbox, aplicar pago. En un webhook recortado, 40–180 ms en caliente.

Órdenes de magnitud que un equipo puede usar como hipótesis de trabajo, **antes** de medir:

| Configuración | Cold start típico (p95, orden de magnitud) | Caliente (p95) | Lectura |
|---------------|--------------------------------------------|----------------|---------|
| Node 20, paquete 12 MB, sin VPC, 512 MB | 250–700 ms | 40–90 ms | Aceptable en webhook; justo o alto para ficha |
| Python 3.12, paquete 18 MB, sin VPC | 300–900 ms | 50–120 ms | Similar; cuidar importaciones de *pandas* u ORM |
| JVM, *uber-jar* 40 MB, sin VPC | 1,5–4 s | 30–80 ms | Webhook aún viable; ficha y checkout, no |
| Cualquiera de los anteriores **con VPC + ORM** | +400 ms a varios segundos extra | 60–150 ms | El init de red y el *pool* dominan |
| Isolate de borde (reescritura, geo) | microsegundos a pocos ms | igual | No sustituye al origen de pedidos |
| Misma función con *provisioned concurrency* = 5 | ~caliente en el 95 % de invocaciones de valle | 40–90 ms | Pagas capacidad reservada; deja de ser “cero en idle” |

El **webhook** ilustra el caso favorable. La pasarela reintenta si no recibe 2xx en 5–15 s. Un cold start de 600 ms más 120 ms de *handler* cabe. No cabe un *handler* que, además de arrancar, espera 8 s a un SOAP de envíos: el reintento duplica invocaciones y el techo de concurrencia se ocupa con trabajo que no es el pago. Mide p95 **en frío**, p95 **en caliente**, tasa de cold start en valle y reintentos sin doble cobro.

La **ficha** ilustra el caso desfavorable. El Capítulo 10 parte un p95 de listado en tramos de decenas de milisegundos. FaaS síncrono detrás de `GET /listings/{sku}` añade el arranque entero al peor percentil. Aunque el p50 caliente sea 70 ms, el p99 de un martes a las 7:00 incluye el cold start. La ficha vive en CDN + origen contenedorizado caliente (Capítulo 8).

**Mitigaciones**, en este orden:

1. **Paquete**. Sacar SDK de catálogo, *locales* y *source maps*. Objetivo didáctico: artefacto < 20 MB comprimido.
2. **Runtime**. Quédate con el que el equipo ya opera y midió. Pasar de JVM a Node para ganar 2 s de arranque es una ADR: cambia librerías y observabilidad.
3. **Init perezoso**. Reutilizar el cliente de la pasarela en caliente. No abrir el *pool* de PostgreSQL si el *handler* habla con una API de pedidos.
4. **Sin VPC por defecto**. Si el origen exige camino privado, medir el extra y valorar proxy o contenedor (Capítulo 8).
5. ***Provisioned concurrency***. Reservar N instancias calientes para el webhook en 11.11. El coste se parece a una réplica parcial; el Capítulo 10 la compara con un Deployment 24/7.
6. **Sacar el camino síncrono**. Si el p99 de ficha o checkout incluye arranque, el runtime es un proceso largo (Capítulo 8).

<!-- figura: Cold start: webhook frente a ficha -->
```mermaid
flowchart LR
  evento[Evento o peticion]
  frio{Sandbox frio}
  init[Init runtime y paquete]
  handler[Handler]
  origen[API de pedidos]
  evento --> frio
  frio -->|si| init --> handler
  frio -->|no| handler
  handler --> origen
```

La IDP exporta `coldStart`, `initDurationMs`, `handlerDurationMs`, tamaño del artefacto y si había VPC. Recortar un *handler* de 80 ms deja intacto un init de 1,8 s. El laboratorio pide un número de webhook y uno de ficha, aunque sean hipotéticos documentados como en el Capítulo 1.

### Límites que son arquitectura, no letra pequeña

Los proveedores publican techos. Tratarlos como detalle de operaciones es un error: **el techo es un requisito no funcional**. Valores ilustrativos (orden de magnitud; hay que leer la cuota real de la cuenta):

- **Timeout**: segundos a ~15 minutos. Una conciliación de 40 minutos no es una función; es un *job* o un *step function* con pasos cortos.
- **Memoria**: de 128 MB a varios GB. Más memoria suele dar más CPU. Subdimensionar produce timeouts opacos; sobredimensionar infla el coste por GB-segundo.
- **Tamaño de payload** síncrono: pocos MB. Un CSV de catálogo de 80 MB no entra por la pasarela de funciones; entra por almacenamiento de objetos y un evento de “objeto creado”.
- **Concurrencia**: un número de ejecuciones simultáneas por cuenta, región y a veces por función. Un flash sale puede chocar con el techo y devolver 429. El techo hay que **reservarlo** para el checkout y dejar el redimensionado de imágenes en una cola con concurrencia acotada.
- **Disco efímero** (`/tmp`) y **conexiones**: `/tmp` no es disco de producto; un pool de PostgreSQL por invocación agota el `max_connections`. Usa proxy de conexiones o una API de datos.

```typescript
// Handler de webhook: corto, idempotente, sin pool propio a la BD de pedidos
export async function onPaymentEvent(event: PaymentEvent): Promise<void> {
  const already = await inbox.get(event.eventId);
  if (already) return;

  await orders.applyPayment({
    orderId: event.orderId,
    eventId: event.eventId,
    status: event.status,
  });
}
```

El código es deliberadamente aburrido. La arquitectura está en el **inbox de idempotencia**, en el timeout (un webhook no debe reintentar 15 minutos de lógica de envíos) y en el permiso mínimo: esta función no lee el catálogo ni escribe en facturación fiscal.

### Coste por invocación: la cuenta que sí hay que hacer

La factura FaaS típica tiene dos ejes: **número de invocaciones** y **GB-segundo** (memoria configurada × duración facturable). A veces hay cargo por transferencia, por gateway y por logs. Una regla útil: *estima el camino feliz y el camino de pico; ignora el promedio*.

Ejemplo de orden de magnitud para el marketplace. Webhook de pago: 2 millones de invocaciones al mes, 512 MB, 200 ms.

- GB-segundo ~ 2e6 x 0,5 GB x 0,2 s = 200 000 GB-s.
- En tarifas públicas habituales de hiperescalador, esa línea es barata frente a una réplica de contenedor 24/7.
- Si la misma función hace un `sleep` de 8 s esperando a un SOAP legacy, el GB-segundo se dispara ×40 y además ocupas concurrencia. Ahí serverless se vuelve caro **y** frágil.

A 200 req/día con picos, FaaS gana (casi todo el mes a cero). A 3 000 req/s estables 14 h, el GB-segundo y el gateway suelen perder frente a 2–3 réplicas reservadas. En una cola de imágenes 0–50 000/h ambos sirven; el criterio es el ecosistema de colas. El coste oculto está en **trazas**, **reintentos** que duplican invocaciones y tiempo de ingeniería. Una función “gratis” que nadie puede depurar es cara.

### BaaS: velocidad con forma de producto

BaaS cubre *commodities*: autenticación, objetos, push, a veces una base con reglas. Encaja si aceptas el **modelo de datos y el IAM del proveedor**. En la ADR hay que escribir lock-in de SDK y de reglas de auth, cuotas que aparecen en producción, residencia/DPA (Capítulo 12) y el riesgo de un cliente que habla al BaaS sin *gateway*. Regla: BaaS para *commodity*; FaaS o contenedor para precio, stock, fraude y liquidación.

## 3. Edge: CDN, funciones en el borde y latencia

El **borde** es un conjunto de puntos de presencia (PoP) cercanos al comprador. Históricamente sirvió archivos estáticos. Hoy también ejecuta lógica breve: reescritura de URL, A/B, autenticación de cookie, ensamblado de HTML, personalización grosera, bloqueo de bots.

La motivación es física. Un RTT de Ciudad de México a una región en Virginia puede ser 40–80 ms; a un PoP metropolitano, unos pocos milisegundos. Si el catálogo renderiza 12 recursos y 4 API, esos RTT se multiplican. El CDN recorta **latencia de red y de origen**; las funciones en el borde recortan **viajes de ida y vuelta de lógica que no necesita el origen**.

<!-- figura: CDN, borde y origen regional -->
```mermaid
flowchart LR
  comprador[Comprador]
  pop[PoP CDN y edge]
  origen[Origen de region]
  api[API de catalogo]
  db[(Datos)]
  comprador -->|HTTPS| pop
  pop -->|cache hit| comprador
  pop -->|cache miss o API| origen
  origen --> api --> db
```

### Qué sí y qué no poner en el borde

| Encaja en el borde | No encaja (o encaja mal) |
|--------------------|--------------------------|
| HTML/CSS/JS versionado, imágenes con TTL | Pedido con stock fuerte y pago |
| Redirecciones, geo, idioma, *feature flag* de UI | Transacción con consistencia inmediata |
| Autorización grosera (JWT válido, no roles finos de vendedor) | Consulta a la BD de pedidos |
| Recorte de imagen y WebP si el *blob* ya está en el CDN | Entrenamiento o inferencia pesada de ranking |
| WAF, rate limit, bot management | Secretos de pasarela de pago |

Las funciones en el borde suelen tener **menos CPU, menos tiempo y un modelo de I/O distinto** (a menudo *fetch* a orígenes, no sockets arbitrarios). Algunas plataformas arrancan en microsegundos (aislados tipo V8); otras se parecen más a FaaS regional. No son intercambiables: hay que leer el runtime.

### Caché como decisión de consistencia

Un CDN no es un acelerador inocente: es una **réplica de lectura con TTL**. El marketplace puede cachear la ficha de un producto 60 s y aceptar que un precio promocional se vea tarde. No puede cachear “unidades disponibles = 1” si dos compradores pagan el último artículo. El patrón habitual es:

- **Estático y semiestático** en borde (ficha, reseñas agregadas, banners).
- **Dinámico barato** en borde con *stale-while-revalidate* (listados).
- **Dinámico crítico** en región, a menudo con caché de aplicación de segundos y reserva de stock en el checkout (Capítulos 3 y 4).

Personalizar en el borde (geo, moneda, experimento) choca con la tasa de acierto: si cada cookie genera una clave, el CDN se vuelve un *proxy* caro. La táctica es **variar poco**: un encabezado de experimento con 2–3 valores, no el `userId` en la clave.

Un escenario de calidad para la home: *comprador en LTE, p95 de primer contenido útil menor que 1,5 s; p95 de API de listado menor que 300 ms*. El borde ayuda al primer contenido. El listado sigue dependiendo del origen salvo que se **replique un índice de lectura** (no la BD de escritura). Esa es la **gravedad de datos**: las fotos sí viven en el borde; el saldo de un cupón, no.

## 4. Plataformas internas para desarrolladores (IDP)

Cuando el marketplace tiene un equipo, “abrir un ticket a infra” es molesto. Cuando tiene doce equipos (catálogo, checkout, crecimiento, vendedores, fraude, datos), es un cuello de botella organizacional. Una **plataforma interna para desarrolladores (IDP)** es el producto que esos equipos usan para crear, desplegar, observar y operar software **sin reinventar el *paved road***.

No es un portal con logos. Es un **conjunto de golden paths**: plantillas, pipelines, runtimes, cuentas y políticas que ya cumplen lo mínimo de seguridad, observabilidad y coste. El desarrollador elige “API HTTP en contenedor”, “función de evento” o “job de lote” y obtiene un repositorio, CI, identidad, *dashboards* y un entorno de *preview*.

<!-- figura: Catálogo de golden paths del IDP -->
```mermaid
flowchart TD
  dev[Desarrollador]
  portal[Catalogo IDP]
  path[Golden path]
  ci[Pipeline CI]
  runtime[Runtime]
  dev --> portal --> path --> ci --> runtime
  runtime --> faas[FaaS]
  runtime --> k8s[Contenedor]
  runtime --> edge[Edge]
```

### Golden paths, no jaulas

Un *golden path* (o *paved road*) es el camino **por defecto** que el 80 % de los servicios debería seguir. Ejemplo para el marketplace:

1. Plantilla `http-service`: contenedor, probes, OpenTelemetry, PDB, cuota de CPU, *pipeline* con tests de contrato.
2. Plantilla `event-function`: FaaS con *dead letter*, idempotencia, timeout 10 s, concurrencia reservada opcional.
3. Plantilla `edge-worker`: función de borde con tests de *cache key* y presupuesto de CPU.
4. Plantilla `batch-job`: contenedor de ejecución única, reintentos, sin servicio ClusterIP.

Self-service significa que un equipo de catálogo **crea** el servicio un martes y despliega a *staging* el mismo día, dentro de guardarraíles: regiones permitidas, registries internos, no internet egress libre, secretos en el almacén de la empresa.

Lo que no es self-service: un formulario que abre un ticket de tres semanas. Lo que tampoco es: libertad total para que cada equipo invente su runtime. El IDP **reduce carga cognitiva** (Team Topologies: equipo de plataforma que habilita equipos alineados al flujo). El gobierno vive en la plantilla y en las políticas, no en un comité que revisa cada YAML.

### Golden path `event-function`: defaults que sí se revisan

Un *golden path* es un **contrato de operación**: el equipo crea la función un martes y hereda techos, señales y prohibiciones. Si se puede subir el timeout a 30 s porque el ORM tarda, la plantilla es un ejemplo.

Defaults didácticos (ajustar a la cuota real y al SLO del Capítulo 10):

| Default | Valor del *golden path* | Qué evita | Excepción escrita |
|---------|-------------------------|-----------|-------------------|
| `timeoutSeconds` | 10 | Webhook convertido en *batch*; espera síncrona a un SOAP | Job corto documentado <= 60 s, nunca en el clic de pagar |
| `memoryMb` | 512 | CPU implícita insuficiente; timeouts opacos | 1 024 MB si el perfil de CPU lo justifica y el GB-segundo cabe |
| `slo.handlerP95Ms` | 800 en caliente | Función “correcta” que tarda 4 s | Webhook puede aceptar p95 frío < 2 000 ms |
| `slo.errorRate` | < 0,5 % en 30 días | Reintentos silenciosos | Pico 11.11 con presupuesto de error acordado |
| `tracing` | OpenTelemetry, `traceId` desde el *gateway* | Función opaca en el incidente | Ninguna: tracing es mínimo |
| `concurrencyCeiling` | 100 por función | Una ráfaga de miniaturas come el techo de cuenta del checkout | Subir el techo **después** de reservar cupo al camino de pago |
| `reservedConcurrency` | 0 por defecto | Pagar idle todo el año | 5–20 en webhook durante campaña, con fecha de baja |
| `dlq` | obligatoria | Evento perdido tras N reintentos | Ninguna en consumidores de dinero |
| `idempotency` | inbox por `eventId` | Doble cobro o doble correo | Ninguna en webhooks |
| `vpc` | `false` | Cold start y agotar `max_connections` | Camino privado al origen, medido, con proxy |
| `payloadMaxMb` | 1 síncrono; si no, *object storage* | CSV de 80 MB por la pasarela de funciones | Ninguna |
| `secrets` | inyección en runtime desde el almacén | Clave de pasarela en el zip | Ninguna |
| `logs` | `orderId` / `eventId`; sin cuerpo de tarjeta | PII y PAN en CloudWatch o equivalente | Ninguna |
| `costMetric` | GB-segundo / mes y por 1 000 invocaciones | “La función es gratis” | Comparar con réplica 24/7 (Capítulo 10) |
| `forbiddenIn` | `checkout.syncPath`, `search.syncPath` | Cold start en el clic del comprador | Ninguna: es prohibición de plantilla |

La cuenta tiene un cupo regional de concurrencia. Si miniaturas, correos y webhooks escalan sin techo, el 11.11 las miniaturas ocupan el cupo y el webhook de pago recibe 429. El *golden path* **reserva** concurrencia para el dinero y **acota** el resto. El Capítulo 10 trata el mismo problema con réplicas y HPA.

Fragmento de plantilla (defaults, no un producto de un hiperescalador):

```yaml
# idp/golden-paths/event-function.yaml
id: event-function
runtime: faas
owner: platform
defaults:
  timeoutSeconds: 10
  memoryMb: 512
  concurrencyCeiling: 100
  reservedConcurrency: 0
  vpc: false
  dlq: true
  idempotency: inboxByEventId
  tracing: otel
  logFields: [orderId, eventId, traceId]
  secrets: runtimeFromVault
slo:
  handlerP95MsWarm: 800
  errorRateMax: 0.005
  coldStartP95MsWebhook: 2000
cost:
  metric: gbSecondsPerMonth
  compareWith: replica247
  alertIfGbSecondsGrow: 3x
forbiddenIn:
  - checkout.syncPath
  - search.syncPath
  - listing.syncPath
exceptionsRequireAdr:
  - vpc
  - timeoutSecondsAbove10
  - reservedConcurrencyAbove0
```

Tres reglas cierran la plantilla. **Excepción = ADR** (Capítulo 2). El *pipeline* falla si falta DLQ, tracing o techo de concurrencia. El tablero muestra GB-segundo, cold start, throttles y si alguien puso `event-function` detrás de checkout síncrono: eso es un incidente de arquitectura.

Si el trabajo no cabe —proceso largo, *websocket*, ORM pesado, p99 de clic—, el camino es `http-service` o `batch-job` en contenedor (Capítulo 8).

<!-- figura: Golden path event-function -->
```mermaid
flowchart TD
  pedido[Equipo pide runtime]
  cabe{Cabe en event function}
  plantilla[Defaults timeout SLO tracing techo]
  adr[ADR de excepcion]
  contenedor[Golden path contenedor]
  pedido --> cabe
  cabe -->|si| plantilla
  cabe -->|no| contenedor
  plantilla -->|vpc o timeout alto| adr
```

### Producto, no proyecto

Una IDP tiene usuarios, *backlog*, SLOs (tiempo hasta el primer *deploy*, adopción del *golden path*) y soporte. Si nadie mide, el portal se pudre y los equipos copian un repo de 2022. Aquí es donde se **industrializa** serverless vs contenedor vs edge: el debate ocurre una vez por plantilla y se revisa por ADR cuando cambian cuotas, precios o incidentes.

Mini-ADR de ejemplo:

- *Contexto*: 9 equipos, 40 servicios, 3 formas distintas de desplegar funciones, cold starts en checkout por experimentos no gobernados.
- *Decisión*: dos golden paths oficiales (HTTP contenedor, evento FaaS); edge solo vía plantilla de *frontend platform*; prohibido FaaS síncrono en el camino de pago.
- *Alternativas*: dejar libertad total (caos operativo); todo en Kubernetes (encarece los webhooks esporádicos).
- *Consecuencias*: menos flexibilidad puntual; p99 de checkout más predecible; el equipo de plataforma mantiene dos runtimes, no doce.
- *Estado*: aceptada.

## 5. Cuándo serverless y cuándo contenedor

Esta es la pregunta que el laboratorio pide clasificar. No se responde con “somos una empresa cloud-native”. Se responde con **atributos de calidad, forma de carga, estado y ecosistema**.

### Criterios de decisión

| Pregunta | Inclina a FaaS / BaaS | Inclina a contenedor (Cap. 8) | Inclina a edge |
|----------|----------------------|-------------------------------|----------------|
| ¿La carga es irregular o con valles profundos? | Sí | Carga alta y plana | Tráfico de lectura global |
| ¿La unidad de trabajo cabe en segundos o pocos minutos? | Sí | Jobs largos, *streaming*, *websocket* | Microtareas de petición |
| ¿El p99 de arranque importa al usuario? | Solo si hay instancias calientes | Sí, procesos largos | Runtimes de isolate suelen arrancar rápido |
| ¿Necesitas estado local, GPU, kernel, sidecar complejo? | No | Sí | No |
| ¿El runtime del proveedor basta (lenguaje, VPC, GPU)? | Sí | Imagen y sidecars propios | Casi nunca GPU/VPC |
| ¿El coste a régimen es GB-segundo o réplica? | Spiky | Estable | Ancho de banda y *compute* de PoP |

El marketplace mezcla los tres: ficha y banner en edge; búsqueda, checkout y chat en contenedor caliente; webhooks, miniaturas y *fan-out* en FaaS; comisiones en *batch*. Eso es **heterogeneidad justificada**, no incoherencia. Patrones estables: contenedor en el núcleo y FaaS en los radios (eventos); edge delante y origen detrás; nunca el borde como fuente de verdad del pedido. Anti-patrón: “migrar todo a funciones” y acabar en un *distributed monolith* de 200 *handlers* con cold starts en cadena. El simétrico: “nada de serverless” con workers de imagen al 2 % de CPU.

### Puente con el Capítulo 8 y el Capítulo 10

El [Capítulo 8](capitulo_08.md) dejó el contenedor con *probes*, réplicas y proceso largo. Pasa a contenedor cuando el p99 del clic incluye arranque, hay *websocket*, el *handler* necesita ORM y VPC contra pedidos, o el trabajo supera el timeout del *golden path*. El contenedor paga réplicas y ofrece proceso caliente y *pool* de conexiones.

El [Capítulo 10](capitulo_10.md) cierra la cuenta. El GB-segundo gana en webhook, miniatura y correo. Pierde en búsqueda a 3 000 qps durante 12 h y en checkout en meseta: dos o tres réplicas ganan en euros y en p95. *Provisioned concurrency* todo el mes se compara con el Deployment 24/7. La mini-ADR lleva un número de latencia y uno de coste (GB-segundo o réplica).

## 6. Operar serverless: eventos, seguridad y observabilidad

El runtime cambia; las obligaciones no. Una función es un **despliegue independiente** (Cap. 4) con un contrato de evento (Cap. 5) y una superficie de API (Cap. 6). La operación debe tratarla como servicio, no como *script*.

### Composición y fallos

Las funciones se componen con colas, *buses* y orquestadores. Encadenar síncronamente función A → B → C replica el peor acoplamiento de un monolito, con timeouts multiplicados y triple cold start. Prefiere:

- Un **orquestador** (máquina de estados) cuando el flujo es de negocio (pago → reserva → factura).
- Una **coreografía** por eventos cuando los consumidores son independientes (indexar búsqueda, generar miniatura, avisar al vendedor).
- **Idempotencia** en todos los consumidores: el proveedor reintenta.

Si el indexador falla, el pago no debe revertirse. Si el webhook se reintenta, pedidos no debe cobrar dos veces. Esos invariantes son arquitectura; el logo del FaaS es irrelevante.

### Seguridad y señales (puentes a los Capítulos 9 y 10)

Identidad por función con *least privilege*; secretos en almacén; camino privado al origen de pedidos (el cold start de VPC se mitiga con instancias calientes o proxy, no abriendo la BD); URL autenticadas, no un `Function URL` público sin gobierno; *lockfile* auditado como en cualquier contenedor.

Mínimo de señales: invocaciones, errores, throttles, duración p50/p95/p99, concurrencia, cold starts, `trace id` de borde a pedidos, logs con `orderId`/`eventId` (sin cuerpos de tarjeta), y **coste** (GB-segundo por *golden path*). Sin eso el cold start es anécdota, no dato.

## 7. El marketplace como mapa de runtimes

El mapa no es una lista de productos de un hiperescalador. **Borde:** home, fichas, imágenes, *flags* de UI, WAF. **FaaS:** webhooks, correo, miniaturas, validación de CSV en *object storage*. **Contenedores:** escritura de catálogo, carrito, checkout, reserva de stock, búsqueda, backoffice. **BaaS:** identidad y push, nunca el libro de pedidos.

Se revisa cuando cambia un atributo de calidad: un checkout global no se “pone en el borde”; se replican lecturas y el stock sigue teniendo un líder. Un vídeo de 2 GB sale de FaaS y entra en un *job*. La IDP evita que un equipo nuevo descubra este mapa por Slack: el *golden path* ya trae zona, SLO, techo de concurrencia y presupuesto de GB-segundo.

## 8. Errores frecuentes en el marketplace

Serverless se rompe cuando el runtime se elige por moda y no por forma de carga, p99 o techo de cuenta. El síntoma es un clic de pagar que espera un cold start, un webhook de cobro que recibe 429 porque las miniaturas ocuparon el cupo, o una factura de GB-segundo que supera a tres réplicas calientes. Esta sección recoge esos fallos con causa y corrección, anclados al marketplace B2C.

| Error | Síntoma | Causa | Corrección |
|-------|---------|-------|------------|
| Checkout en FaaS síncrono | El p99 de pagar incluye arranque; en valle el clic tarda segundos | `POST /checkout` entra a una función con VPC y ORM | Contenedor caliente (Capítulo 8); FaaS prohibido en `checkout.syncPath` |
| Miniaturas sin techo de concurrencia | El 11.11 el webhook de pago recibe 429 de la cuenta | Todas las funciones escalan contra el mismo cupo regional | `concurrencyCeiling` en miniaturas; concurrencia reservada al dinero |
| Cadena síncrona de tres funciones | Timeouts multiplicados y triple cold start en un solo clic | A llama a B y B llama a C por HTTP | Evento + consumidores idempotentes, u orquestador si el flujo es de negocio |
| Webhook sin inbox ni DLQ | Doble correo o cobro duplicado; evento perdido tras N reintentos | El *handler* asume entrega exactamente una vez | Inbox por `eventId`; DLQ obligatoria; reintento seguro |
| Ficha HTML en función regional | Cada GET paga cold start; el origen sirve HTML cacheable | Se ignoró el borde y el TTL | CDN / edge con TTL; precio promocional puede ir atrasado; stock de cobro no se cachea |
| Función de 40 minutos | Timeout, reintentos caros y payload enorme | Un *batch* de comisiones o un vídeo se metió en FaaS | Job en contenedor; el evento lleva referencia al objeto, no el blob |

<!-- figura: Error: ficha HTML servida como función regional -->
```mermaid
flowchart LR
  comprador[Comprador]
  cdn[CDN ficha]
  bff[BFF contenedor]
  checkoutSvc[Checkout caliente]
  pasarela[Pasarela]
  hookFn[Funcion webhook]
  thumbsFn[Funcion miniaturas]
  cupo[Cupo de cuenta]
  comprador --> cdn
  comprador --> bff --> checkoutSvc --> pasarela
  pasarela --> hookFn
  thumbsFn --> cupo
  hookFn --> cupo
  checkoutSvc -.->|FaaS sincrono| hookFn
```

La flecha punteada es el atajo prohibido: el clic de pagar no entra a una función. Ficha vive en el borde; checkout permanece caliente; webhook y miniaturas comparten cupo, así que el techo de las miniaturas protege al dinero.

> **Detén y diseña.** Elige webhook de pasarela o ficha de producto. Escribe runtime, timeout, techo de concurrencia y un número de p95 en frío. Si la ficha acepta cold start en el GET síncrono, o si el webhook no tiene inbox, corrige el mapa de runtimes antes del laboratorio.

### El clic de pagar que espera el sandbox

Martes a las 7:10, valle de tráfico. Una compradora confirma el carrito. El API Gateway invoca una función `checkout` que no se ha ejecutado en veinte minutos. El runtime descarga el paquete, abre el sandbox, inicializa el ORM y entra en VPC para alcanzar PostgreSQL. El p95 en caliente del *handler* era 400 ms; el p95 en frío supera 2 s. El presupuesto de 800 ms del [Capítulo 10](capitulo_10.md) ya se rompió antes de llamar a la pasarela.

El cold start no es un detalle de proveedor: es el coste de escalar a cero. En el webhook de `payment.succeeded` esos cientos de milisegundos caben, porque la pasarela reintenta y el comprador ya vio la confirmación asíncrona. En el clic síncrono no caben. *Provisioned concurrency* todo el mes acerca el coste al de un Deployment y pierde la ventaja del valle. El *golden path* `event-function` declara `forbiddenIn: checkout.syncPath` precisamente para que el *pipeline* falle si alguien “prueba Lambda en pagar”.

La misma función con pool de ORM agrava el origen. Ochenta invocaciones concurrentes abren ochenta conexiones y agotan `max_connections`. El contenedor caliente reutiliza un pool acotado. VPC se reserva a caminos privados medidos, con ADR, no como default de toda función.

### Miniaturas que se comen el cupo del cobro

Un vendedor publica 200 SKU con seis fotos cada uno. El bucket dispara 1 200 eventos. La función de miniaturas no tiene techo propio y escala hasta el cupo regional de la cuenta. En paralelo, la pasarela envía webhooks de pago. Esas invocaciones reciben 429. El pedido queda autorizado en la pasarela y pendiente en Orders. Soporte ve “pagos que no confirman”; la causa es un vecino de ráfaga, no la pasarela.

La cuenta tiene un techo; la arquitectura reparte ese techo. Miniaturas declaran `concurrencyCeiling` (por ejemplo 50) y una DLQ si el objeto no se puede leer. El webhook de dinero tiene concurrencia reservada en campaña, con fecha de baja el 12.11. El correo y el *fan-out* al vendedor viven en el mismo régimen: trabajo útil, nunca por delante del inbox de pagos. El tablero de la IDP muestra throttles por función, no solo errores del *handler*.

El payload también importa. El evento lleva la clave del objeto en *storage*, no el JPEG. Un *handler* que recibe 8 MB por foto alarga duración, GB-segundo y riesgo de timeout. El *golden path* limita el payload síncrono y empuja el binario al almacén.

### Tres funciones en serie detrás de “confirmar pedido”

Un diseño “todo serverless” encadena `reserveStock`, `capturePayment` y `createShipment` como llamadas HTTP síncronas entre funciones. Cada salto suma timeout y, en frío, un arranque. Si `createShipment` tarda, el comprador espera; si `capturePayment` reintenta sin idempotencia, hay dos capturas. El fallo de una miniatura no debería revertir un cobro, pero la cadena síncrona acopla destinos que el [Capítulo 5](capitulo_05.md) ya había separado.

El flujo de dinero usa orquestación explícita o un checkout contenedorizado que reserva y cobra con timeouts. Los efectos laterales (indexar, miniatura, aviso al vendedor, correo) salen por evento. Cada consumidor es idempotente. Si el indexador falla, el pago permanece. Si el webhook se reintenta, el inbox ignora el `eventId` ya visto. Encadenar FaaS síncrono replica el peor acoplamiento de un monolito distribuido, con factura de gateway y de reintentos.

El laboratorio clasifica cada capacidad con esa pregunta: ¿el usuario espera en el clic, o el trabajo puede ocurrir después del hecho `OrderPaid`? La primera familia se queda en proceso caliente. La segunda puede escalar a cero.

## Resumen del capítulo

1. Serverless transfiere operación de servidores al proveedor; no transfiere diseño, seguridad ni límites. FaaS, BaaS y contenedores bajo demanda no son el mismo modelo.
2. El **cold start** es el coste de escalar a cero. Se mide por tramos (sandbox, paquete, init, handler) y se compara webhook frente a ficha: el primero tolera cientos de milisegundos; la segunda, no. Mitigación: paquete, runtime, *provisioned* o contenedor (Capítulo 8).
3. Los **límites** (timeout, memoria, payload, concurrencia, conexiones) son requisitos de arquitectura. Un webhook no es un *batch* de 40 minutos.
4. El **coste por invocación** gana en carga irregular y pierde en régimen alto y estable; hay que contar reintentos, logs y gateway. El Capítulo 10 compara GB-segundo con réplica 24/7.
5. El **borde** recorta RTT y descarga al origen; introduce consistencia por TTL y restricciones de runtime. No es el sitio del pago.
6. Una **IDP** industrializa golden paths y self-service. `event-function` declara timeout, memoria, SLO, tracing, techo de concurrencia y prohibición en checkout. Sin adopción medida, es un portal muerto; sin guardarraíles, es un caos de runtimes.
7. La decisión serverless vs contenedor se hace por **forma de carga, estado, p99, ecosistema y coste a régimen**, no por moda. El marketplace es heterogéneo a propósito. Checkout en FaaS con VPC, ORM y timeout 30 s es el anti-ejemplo.
8. Operar funciones exige idempotencia, privilegio mínimo y las mismas señales (latencia, errores, throttles, coste) que un servicio del Capítulo 8, como puente al 10.

## Preguntas de repaso

1. ¿En qué se diferencia FaaS de BaaS en términos de quién escribe la lógica y quién posee el modelo de datos?
2. Explica el cold start con las fases frío / init / caliente. ¿Para qué camino del marketplace lo aceptarías y para cuál no?
3. Un equipo pone un pool de PostgreSQL dentro del *handler*. ¿Qué límite aparece en el origen y qué alternativa de diseño usarías?
4. Calcula en orden de magnitud por qué 8 s de espera síncrona dentro de una función destruyen el modelo de coste y el de concurrencia.
5. ¿Qué atributo de calidad mejora un CDN y cuál empeora si la *cache key* incluye el `userId`?
6. Nombra dos tareas que encajan en una función de borde y dos que no, usando el checkout como contrapunto.
7. ¿Qué es un *golden path* y cómo evita que doce equipos reinventen el despliegue de webhooks?
8. Formula tres preguntas de la tabla de la sección 5 para decidir si el procesado de imágenes del vendedor va a FaaS o a un *job* en contenedor.
9. ¿Por qué encadenar tres funciones síncronas es peor, en timeouts y cold starts, que un evento más un consumidor idempotente?
10. ¿Qué métricas mínimas pediría una IDP para saber si el *golden path* FaaS está sano (técnicamente y en coste)?

## Laboratorio práctico: clasificar capacidades del marketplace

**Objetivo**: partir un marketplace B2C en runtimes (serverless / contenedor / edge) con criterios explícitos, no con preferencia de equipo. Usa el mismo dominio del Capítulo 1: compradores, vendedores externos, soporte y pasarela de pago.

### Pasos

1. **Inventario de capacidades**  
   Lista al menos ocho: ficha de producto, listado/búsqueda, carrito, checkout, webhook de pago, procesado de imagen, notificaciones, chat de soporte, conciliación de comisiones, banner geo de home (elige ocho o más).

2. **Clasificación**  
   Para cada capacidad, elige **una** zona primaria: *edge*, *FaaS/BaaS* o *contenedor*. Escribe una frase con el criterio dominante (carga, estado, p99, tamaño de payload, consistencia).

3. **Excepciones y híbridos**  
   Marca al menos dos capacidades que usen dos zonas (por ejemplo: ficha en edge + API de precio en región). Nombra el dato que **no** puede cachearse.

4. **Límites y coste**  
   Elige una capacidad FaaS y estima orden de magnitud: invocaciones/mes, memoria, duración, riesgo de cold start, techo de concurrencia en un flash sale. Elige una capacidad contenedor y explica por qué el GB-segundo perdería.

5. **Golden path**  
   Propón tres plantillas de IDP. Para `event-function`, copia o adapta la tabla de defaults de la sección 4: timeout, memoria, SLO, tracing, techo de concurrencia, DLQ, VPC por defecto apagada. Di cuál plantilla está prohibida en el camino de pago y en la ficha síncrona.

6. **Cold start medido**  
   Escribe dos números de orden de magnitud: p95 en frío del webhook y p95 en frío (o prohibición) de la ficha. Nombra la mitigación elegida (paquete, runtime, *provisioned*, o contenedor).

7. **Mini-ADR de runtime y coste**  
   Elige **una** capacidad (webhook, búsqueda o checkout). Redacta los cinco campos del [Capítulo 1](capitulo_01.md): runtime elegido, techo (timeout, memoria, réplicas o concurrencia) y **una** métrica de coste (GB-segundo, réplica 24/7 o invocaciones/mes). Alternativa descartada obligatoria. Enlaza el Capítulo 10 si la alternativa es réplica frente a GB-segundo, y el Capítulo 8 si la alternativa es contenedor.

### Criterios de autoevaluación

- [ ] Ninguna capacidad crítica de pago tiene cold start en el clic del comprador.
- [ ] Al menos una capacidad está en edge con TTL y un dato explícitamente no cacheable.
- [ ] El webhook es FaaS (o equivalente a escala a cero) e **idempotente**.
- [ ] Hay un *batch* o job largo que **no** es una sola función de 40 minutos.
- [ ] Cada elección cita un criterio de la sección 5 (no “nos gusta Kubernetes”).
- [ ] Las tres plantillas de IDP tienen un default de observabilidad y un techo (timeout o réplicas).
- [ ] `event-function` declara SLO, tracing, techo de concurrencia y prohibición en checkout.
- [ ] Hay un número de cold start de webhook y una razón para no poner FaaS en la ficha síncrona.
- [ ] La mini-ADR fija runtime, un límite operativo y una métrica de coste.

Entrega sugerida: tabla en el cuaderno más un diagrama Mermaid de zonas (borde / región FaaS / región contenedor / origen).

### Ejemplo A — Marketplace B2C (referencia)

**Contexto**: marketplace B2C con vendedores que suben fotos y un pico 11.11 en checkout.

| Capacidad | Zona primaria | Criterio dominante |
|-----------|---------------|--------------------|
| Ficha HTML e imagen | Edge | Lectura global, TTL 60 s, precio promocional puede retrasarse |
| Búsqueda | Contenedor | Índice en memoria, p95 estable, sin arranque por consulta |
| Checkout | Contenedor | p99 y consistencia de stock; instancias calientes |
| Webhook de pasarela | FaaS | Evento irregular, segundos, idempotencia por `eventId` |
| Miniaturas | FaaS | Ráfaga al publicar SKU, payload en *object storage* |
| Chat de soporte | Contenedor | Websocket y sesión larga |
| Banner geo | Edge | Variación grosera (pais), no `userId` en la *cache key* |
| Comisiones nocturnas | Contenedor *batch* | 70 minutos de cruce contable; no cabe en timeout FaaS |

<!-- figura: Laboratorio A: borde, región y origen -->
```mermaid
flowchart LR
  subgraph borde [Borde]
    ficha[Ficha e imagen]
    banner[Banner geo]
  end
  subgraph faas [Region FaaS]
    hook[Webhook pago]
    thumbs[Miniaturas]
  end
  subgraph k8s [Region contenedor]
    search[Busqueda]
    checkout[Checkout]
    batch[Comisiones]
  end
  subgraph origen [Origen]
    db[(Pedidos y stock)]
  end
  ficha --> search
  hook --> checkout
  checkout --> db
  batch --> db
```

**Coste (webhook)**: ~2e6 invocaciones/mes × 512 MB × 200 ms: línea barata frente a una réplica 24/7. **Coste (búsqueda)**: 3 000 qps durante 12 h; FaaS perdería en GB-segundo, gateway y cold start. **IDP**: plantillas `edge-static`, `event-function` (timeout 10 s, DLQ, sin VPC salvo excepción), `http-service` (mínimo 2 réplicas en checkout). Prohibido: `event-function` síncrono detrás del botón pagar.

```yaml
# Plantilla IDP event-function (defaults, no un producto)
id: event-function
runtime: faas
defaults:
  timeoutSeconds: 10
  memoryMb: 512
  concurrencyCeiling: 100
  dlq: true
  tracing: otel
forbiddenIn:
  - checkout.syncPath
costMetric: gbSecondsPerMonth
```

**Mini-ADR (webhook de pasarela):** *Contexto*: picos irregulares, idempotencia por `eventId`, no hay SLO de p95 en el clic. *Decisión*: FaaS `event-function`, 512 MB, 10 s, DLQ. *Alternativa*: Deployment 24/7 (paga ocio). *Consecuencias*: cold start aceptable; techo de concurrencia en 11.11. *Estado*: aceptada.

**Cold start (números didácticos):** webhook Node sin VPC, p95 frío ~500 ms, caliente ~70 ms: cabe en el reintento de la pasarela. Ficha síncrona con el mismo runtime: el p99 de las 7:00 incluiría el arranque y rompería el presupuesto de 300 ms del Capítulo 10. Mitigación de ficha: CDN + contenedor caliente (Capítulo 8), no *provisioned concurrency* “por si acaso”.

### Ejemplo B — Media: miniaturas, CDN y job de transcodificación

**Contexto.** Plataforma de cursos en vídeo (mismo método, otro dominio). El autor sube un MP4 de 400 MB–2 GB. El alumno ve la ficha del curso, una miniatura y, al reproducir, un manifiesto HLS. Hay picos al publicar un curso popular y valles de madrugada.

| Capacidad | Zona primaria | Criterio dominante |
|-----------|---------------|--------------------|
| Ficha del curso e imagen | Edge | Lectura global, TTL 60–120 s |
| Miniatura al subir el *asset* | FaaS `event-function` | Evento “objeto creado”, trabajo de segundos, ráfaga |
| Transcodificar a HLS (varios *bitrates*) | Contenedor *batch* / *job* | 8–40 min, CPU alta, no cabe en timeout 10 s |
| Manifiesto y segmentos | Edge / CDN | *Egress* y RTT; el origen no sirve cada segmento |
| Progreso del alumno y pago del curso | Contenedor | Estado, p99, consistencia de matrícula |
| Webhook de la pasarela de matrícula | FaaS | Igual que el marketplace: idempotente, DLQ |

<!-- figura: Laboratorio B: miniaturas, CDN y transcodificación -->
```mermaid
flowchart LR
  autor[Autor]
  bucket[(Object storage)]
  thumbs[Funcion miniaturas]
  cola[Cola transcode]
  job[Job contenedor]
  cdn[CDN]
  alumno[Alumno]
  autor --> bucket
  bucket -->|objeto creado| thumbs
  bucket -->|objeto creado| cola --> job
  thumbs --> cdn
  job --> cdn
  cdn --> alumno
```

**Golden path.** Miniaturas heredan `event-function`: timeout 10 s, 512–1 024 MB, techo 50, DLQ, tracing, payload = referencia al objeto. El *job* de transcodificación usa `batch-job` (Capítulo 8): reintentos, minutos, no ClusterIP.

**Cold start.** 700 ms al generar la miniatura es irrelevante: el autor ya subió 400 MB. El mismo arranque en `GET /cursos/{id}` no lo es: la ficha va a CDN.

**Coste (Capítulo 10).** Miniaturas: GB-segundo bajo si el *handler* redimensiona un JPEG ya en *storage*. Transcode en FaaS pierde por duración y timeout; un *job* que escala a cero gana frente a 4 réplicas 24/7 de *ffmpeg*. En el alumno, el coste dominante es *egress* de CDN.

**Qué sí entregar.** Tabla de zonas, Mermaid del *pipeline*, defaults de miniaturas, transcode fuera de FaaS, un dato no cacheable (progreso o matrícula), mini-ADR miniatura FaaS / transcode job.

**Defaults de la función de miniaturas (extracto YAML):**

```yaml
# idp/golden-paths/event-function-thumbs.yaml
id: event-function-thumbs
runtime: faas
trigger: object.created
defaults:
  timeoutSeconds: 10
  memoryMb: 1024
  concurrencyCeiling: 50
  reservedConcurrency: 0
  vpc: false
  dlq: true
  idempotency: inboxByObjectKeyAndEtag
  payload: objectRefOnly
  tracing: otel
slo:
  handlerP95MsWarm: 800
  coldStartP95Ms: 2000
forbiddenIn:
  - course.syncPath
  - checkout.syncPath
costMetric: gbSecondsPerMonth
exceptionsRequireAdr:
  - timeoutSecondsAbove10
  - payloadInlineBlob
```

La miniatura tolera cold start porque el autor ya subió cientos de megabytes. El GET de la ficha del curso no usa esta plantilla: va a CDN. Si el *handler* recibiera el JPEG en el evento, `payloadInlineBlob` exigiría ADR y casi siempre se rechazaría. El techo 50 evita que una publicación masiva deje sin cupo al webhook de matrícula. Transcodificar HLS sigue fuera de este YAML: es `batch-job` con minutos de CPU, no una función de 10 s. El progreso del alumno y la matrícula pagada no se cachean en el borde: un TTL de ficha no puede servir un “ya estás inscrito” falso.

### Ejemplo C — Anti-ejemplo: checkout en FaaS con VPC, ORM y timeout 30 s

Entregables **inválidos**. Si el laboratorio se parece a esto, no está terminado.

**Anti-entrega 1: `POST /checkout` como función.** API *gateway* → FaaS → VPC → PostgreSQL con ORM. Timeout 30 s. Sin techo propio ni `forbiddenIn`. **Qué no entregar:** el clic de pagar entra a una función; `timeoutSeconds: 30` en el dinero; pool de ORM por invocación.

**Por qué falla.** El p95 de checkout (Capítulo 10) es 800 ms. VPC + ORM añade cientos de ms o segundos al p99 de valle. A 80 pagos/s, 30 s de timeout retienen miles de ejecuciones si la pasarela se pone lenta. El ORM agota `max_connections`. El GB-segundo en meseta pierde frente a 4 réplicas calientes. Timeout largo más reintento duplica cobros sin idempotencia.

**Anti-entrega 2: una función para todo el media.** Miniaturas, HLS y aviso en un *handler* de 15 minutos, payload el MP4, sin cola. **Qué no entregar:** FaaS como *batch* largo; el *blob* en el evento; CDN ausente.

**Anti-entrega 3: IDP de escaparate.** Tres nombres de plantilla sin timeout, SLO, tracing, techo ni `forbiddenIn`. **Qué no entregar:** portal con logos; golden path sin defaults; VPC sin ADR.

**Cómo corregirlo.** Checkout y ficha: contenedor caliente (Capítulo 8) y presupuesto 800 / 300 ms (Capítulo 10). Webhook: `event-function`, 10 s, inbox, DLQ, API de pedidos. Miniaturas en FaaS; transcode en job; segmentos en CDN. VPC y timeout > 10 s solo con ADR. Mini-ADR que descarte checkout en FaaS y compare GB-segundo con réplica 24/7.

**Qué sí entregar, en una frase.** Mapa de zonas, webhook idempotente en FaaS, checkout y ficha fuera del cold start, `event-function` con techos, un número de cold start y una ADR de coste.

Sustituye números por los de tu pico real o por un pico hipotético documentado (fuente, estímulo, medida, como en el Capítulo 1).

## Glosario

| Término | Definición breve |
|---------|------------------|
| **BaaS** | Backend como servicio: auth, archivos, notificaciones u otros *commodities* gestionados por un proveedor. |
| **Cold start** | Latencia extra de la primera invocación cuando no hay *sandbox* caliente. |
| **Concurrencia (FaaS)** | Número de ejecuciones simultáneas; un techo de arquitectura, no solo de cuota. |
| **CDN** | Red de distribución que cachea y sirve cerca del usuario. |
| **Edge / borde** | PoP cercano al cliente donde corre caché y, a veces, funciones breves. |
| **Escala a cero** | Capacidad de no reservar instancias cuando no hay trabajo; origen del cold start. |
| **FaaS** | Función como servicio: código invocado por evento, facturado por uso. |
| **GB-segundo** | Unidad de coste: memoria configurada multiplicada por duración facturable. |
| **Golden path** | Camino por defecto (plantilla + pipeline + políticas) que la plataforma recomienda. |
| **IDP** | Plataforma interna para desarrolladores: producto que habilita self-service con guardarraíles. |
| **Idempotencia** | Procesar el mismo evento más de una vez no cambia el resultado de negocio. |
| **Isolate** | Modelo de aislamiento ligero (p. ej. V8) habitual en algunos runtimes de borde. |
| **Payload limit** | Tamaño máximo del evento síncrono; empuja artefactos grandes a *object storage*. |
| **Provisioned concurrency** | Instancias FaaS mantenidas calientes a cambio de dejar el modelo puro de pago por uso. |
| **Self-service** | El equipo de producto provisiona y despliega sin un ticket de infra por cada servicio. |
| **Serverless** | Modelo en el que el proveedor opera la capacidad y el cobro se acerca al uso real. |
| **Stale-while-revalidate** | Servir caché caducada mientras se refresca, priorizando latencia sobre frescura. |
| **Timeout** | Techo de duración de una invocación; define qué no puede ser una función. |
| **Vendor lock-in** | Coste de salir de APIs, datos o runtimes de un proveedor. |
| **Webhook** | HTTP de callback de un sistema externo; candidato clásico a FaaS idempotente. |

## Lecturas recomendadas

- Mike Roberts — ensayos sobre serverless (operación, límites y coste de composición).
- AWS — *Serverless Lens* del Well-Architected Framework (cuotas y resiliencia; adaptar el proveedor que uses).
- Matthew Skelton, Manuel Pais — *Team Topologies* (equipo de plataforma y *thinnest viable platform*).
- Evan Bottcher / Thoughtworks — *platform engineering* y *paved roads*.
- Ilya Grigorik — *High Performance Browser Networking* (RTT y por qué existe el borde).
- Tablas de timeout, concurrencia y aislamiento de tu FaaS y tu CDN: son requisitos, no anexos.

**Anterior:** [Capítulo 8](capitulo_08.md) — Arquitectura cloud-native, contenedores y orquestación

**Siguiente:** [Capítulo 10](capitulo_10.md) — Rendimiento, capacidad y coste
