---
chapter: 7
part: cloud_y_operaciones
status: complete
---

# Cap. 7: Serverless, edge y plataformas para desarrolladores

## Objetivos de aprendizaje

Al terminar este capítulo deberías poder:

- Distinguir **FaaS**, **BaaS**, contenedores y ejecución en el **borde**, y explicar qué responsabilidad asume el proveedor en cada modelo.
- Razonar sobre **cold start**, límites de tiempo/memoria/concurrencia y **coste por invocación** con números del marketplace, no con eslóganes.
- Diseñar un camino de petición que combine CDN, funciones en el borde y lógica de región, y nombrar el trade-off de consistencia que introduce.
- Describir una **plataforma interna para desarrolladores (IDP)**: golden paths, self-service y gobierno, sin convertirla en un portal decorativo.
- Decidir con criterios explícitos cuándo una capacidad del marketplace B2C encaja en serverless y cuándo debe vivir en un contenedor (continuidad del Capítulo 6).
- Redactar una mini decisión arquitectónica que fije runtime, límites operativos y métricas de coste.

## 1. De la máquina al evento: qué es serverless

El Capítulo 6 dejó el sistema en **contenedores orquestados**: unidades desplegables con CPU, memoria y red que el equipo sigue dimensionando. **Serverless** no elimina servidores; cambia **quién los opera** y **cuándo se paga**. El proveedor provisiona, parchea, escala y retira capacidad. El equipo declara un *handler*, un evento y unos límites. La unidad económica deja de ser “una VM encendida 24/7” y pasa a ser “una invocación que duró 180 ms con 512 MB”.

Esa frase es atractiva y peligrosa. Atractiva porque el marketplace B2C tiene picos (rebajas, un influencer, un fallo de stock viral) y valles (madrugada entre semana). Peligrosa porque “no hay servidor” no significa “no hay arquitectura”: hay contratos de evento, timeouts, idempotencia, identidad, observabilidad y un techo de concurrencia que, si se ignora, se convierte en un denegación de servicio autoinfligida.

### Tres lecturas del término

En la práctica profesional, “serverless” se usa para tres cosas distintas. Conviene nombrarlas por separado:

| Modelo | Qué compras | Quién escribe la lógica | Ejemplo en el marketplace |
|--------|-------------|-------------------------|---------------------------|
| **FaaS** (*Function as a Service*) | Ejecución de una función por evento | El equipo, en un runtime acotado | Webhook de la pasarela de pago; miniatura de imagen al publicar un SKU |
| **BaaS** (*Backend as a Service*) | APIs gestionadas (auth, archivos, notificaciones, a veces datos) | El equipo orquesta; el proveedor implementa el servicio | Login social del comprador; almacenamiento de fotos de producto |
| **CaaS / contenedor bajo demanda** | Contenedor que escala a cero y se factura por uso | El equipo empaqueta la app completa | Worker de conciliación de envíos que duerme fuera de horario |

FaaS y BaaS suelen ir juntos. Un checkout puede autenticar con un BaaS de identidad, ejecutar una función que reserva stock y dejar el motor de precios en un servicio contenedorizado. La arquitectura no es “todo Lambda” ni “todo Kubernetes”: es un **espectro de ejecución** con tres zonas de latencia y de estado.

![Figura 7 — Tres zonas de computo para una peticion del marketplace: borde (CDN y funciones), region (FaaS y contenedores) y origen de datos.](imagenes/fig07_espectro_ejecucion.svg)

### Responsabilidad compartida, otra vez

En IaaS el equipo parchea el sistema operativo. En contenedores parchea la imagen y el *chart*. En FaaS parchea el **código, las dependencias del *handler* y la configuración de eventos**. El proveedor parchea el hipervisor, el runtime base y la red del *control plane*. Eso no transfiere la seguridad de la aplicación: una función con una clave de pasarela en texto plano es un incidente igual de grave que el mismo secreto en un pod.

Lo que sí cambia es el **coste de no hacer nada**. Un contenedor ocioso consume réplicas mínimas. Una función ociosa, en el modelo puro, cuesta cero. Esa asimetría explica por qué serverless encaja en trabajo *spiky* y por qué, a carga alta y estable, el contenedor suele ganar en euros y en control.

### Relación con estilos anteriores

Serverless no es un estilo rival de los microservicios ni de los eventos: es un **modelo de despliegue y de facturación** que se apoya en ambos. El Capítulo 3 habló de límites de servicio; el 4, de productores y consumidores; el 5, de APIs. Aquí la pregunta es: *¿ese límite se materializa como función, como contenedor o como lógica en un punto de presencia?* El resto del capítulo da criterios, no una moda.

## 2. FaaS y BaaS: invocación, cold start, límites y coste

Una función FaaS es un proceso efímero con un contrato estrecho: un evento entra, un resultado sale (o se encola), el runtime se reutiliza o se destruye. El equipo no elige el host; elige **memoria, timeout, concurrencia, desencadenador y permisos**.

### Ciclo de vida de una invocación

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

Tácticas habituales, con su coste:

| Táctica | Qué mejora | Qué empeora |
|---------|------------|-------------|
| Reducir el paquete y las importaciones en el *handler* | Init más corto | Disciplina de dependencias |
| Runtime ligero (por ejemplo JavaScript o Go frente a JVM fría) | Arranque | Ecosistema y bibliotecas del equipo |
| *Provisioned concurrency* / instancias mínimas calientes | p99 estable | Dejas de pagar solo por uso; te acercas al modelo de contenedor |
| Mover el camino crítico a contenedor y dejar FaaS para eventos | UX predecible | Dos runtimes que operar |
| Ejecutar en el borde (sección 3) | Latencia de red y a menudo arranque | Estado y APIs disponibles en el PoP |

En el marketplace, un cold start de 1,2 s en “añadir al carrito” es inaceptable. El mismo 1,2 s en “generar miniatura de la foto que acaba de subir el vendedor” es irrelevante: el vendedor espera un *job*, no un clic.

### Límites que son arquitectura, no letra pequeña

Los proveedores publican techos. Tratarlos como detalle de operaciones es un error: **el techo es un requisito no funcional**. Valores ilustrativos (orden de magnitud; hay que leer la cuota real de la cuenta):

- **Timeout**: segundos a ~15 minutos. Una conciliación de 40 minutos no es una función; es un *job* o un *step function* con pasos cortos.
- **Memoria**: de 128 MB a varios GB. Más memoria suele dar más CPU. Subdimensionar produce timeouts opacos; sobredimensionar infla el coste por GB-segundo.
- **Tamaño de payload** síncrono: pocos MB. Un CSV de catálogo de 80 MB no entra por la pasarela de funciones; entra por almacenamiento de objetos y un evento de “objeto creado”.
- **Concurrencia**: un número de ejecuciones simultáneas por cuenta, región y a veces por función. Un flash sale puede chocar con el techo y devolver 429. El techo hay que **reservarlo** para el checkout y dejar el redimensionado de imágenes en una cola con concurrencia acotada.
- **Disco efímero** (`/tmp`): no es un disco de producto. Un zip de fotos puede caber; un índice de búsqueda no.
- **Conexiones salientes**: abrir un pool de PostgreSQL por invocación agota el `max_connections` del origen. El patrón correcto es un proxy de conexiones o un API de datos, no mil funciones hablando SQL a pelo.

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

- GB-segundo ≈ 2e6 × 0,5 GB × 0,2 s = 200 000 GB-s.
- En tarifas públicas habituales de hiperescalador, esa línea es barata frente a una réplica de contenedor 24/7.
- Si la misma función hace un `sleep` de 8 s esperando a un SOAP legacy, el GB-segundo se dispara ×40 y además ocupas concurrencia. Ahí serverless se vuelve caro **y** frágil.

Comparación honesta con contenedor:

| Escenario | Serverless (FaaS) | Contenedor siempre encendido |
|-----------|-------------------|------------------------------|
| 200 req/día, picos a 2 000 | Gana FaaS (casi todo el mes a cero) | Pagas el mínimo de réplicas |
| 3 000 req/s estables 14 h al día | El GB-segundo y el gateway superan a 2–3 réplicas reservadas | Gana el contenedor, sobre todo con *savings plans* |
| Cola de imágenes, 0 a 50 000/hora | FaaS o contenedor que escala a cero | Un Deployment con HPA también sirve; el criterio es el ecosistema de colas |

El coste oculto no está en la línea de factura: está en **observabilidad** (millones de trazas), en **reintentos** que duplican invocaciones, y en el tiempo de ingeniería para pelearse con límites. Una función “gratis” que el equipo no puede depurar es cara.

### BaaS: velocidad con forma de producto

BaaS cubre capacidades transversales que no son el diferenciador del marketplace: autenticación, almacenamiento de objetos, notificaciones push, a veces una base documental con reglas. Encaja cuando el equipo acepta el **modelo de datos y el IAM del proveedor** a cambio de semanas de entrega.

Riesgos que hay que escribir en la ADR, no en una nota al pie:

- **Vendor lock-in de datos y de SDK**. Migrar fotos de un *bucket* es viable; migrar reglas de seguridad embebidas en un BaaS de auth es un proyecto.
- **Límites de consulta** que aparecen en producción (lecturas por segundo, tamaño de archivo, regiones).
- **Cumplimiento**: residencia, retención, derecho de supresión. El Capítulo 9 vuelve sobre esto; aquí basta con no poner PII de compradores en un BaaS “de prototipo” que no tiene DPA.
- **Falsa sensación de backend**. Un cliente móvil que habla directo con el BaaS sin *gateway* propio convierte las reglas del proveedor en tu superficie de ataque.

Regla práctica: BaaS para *commodity*; FaaS o contenedor para reglas de negocio (precio, stock, fraude, liquidación al vendedor).

## 3. Edge: CDN, funciones en el borde y latencia

El **borde** es un conjunto de puntos de presencia (PoP) cercanos al comprador. Históricamente sirvió archivos estáticos. Hoy también ejecuta lógica breve: reescritura de URL, A/B, autenticación de cookie, ensamblado de HTML, personalización grosera, bloqueo de bots.

La motivación es física. Un RTT de Ciudad de México a una región en Virginia puede ser 40–80 ms; a un PoP metropolitano, unos pocos milisegundos. Si el catálogo renderiza 12 recursos y 4 API, esos RTT se multiplican. El CDN recorta **latencia de red y de origen**; las funciones en el borde recortan **viajes de ida y vuelta de lógica que no necesita el origen**.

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

Personalizar en el borde (geo, moneda, experimento) choca con la tasa de acierto de caché: si cada cookie genera una clave distinta, el CDN se convierte en un *proxy* caro. La táctica es **variar poco**: un encabezado de experimento con 2–3 valores, no un identificador de usuario en la clave.

### Latencia: presupuesto, no sensación

Un escenario de calidad para la home del marketplace podría ser: *comprador en LTE, p95 de primer contenido útil menor que 1,5 s; p95 de API de listado menor que 300 ms*. El borde ayuda al primer contenido. La API de listado sigue dependiendo del origen salvo que se **replique un índice de lectura** cerca del usuario (búsqueda regional, no la BD de escritura).

Eso introduce **gravedad de datos**. Las fotos sí viven en el borde. El saldo de un cupón, no. Arquitectura de edge seria es, en gran parte, decidir **qué proyección de datos** se materializa cerca del usuario y con qué retraso máximo.

## 4. Plataformas internas para desarrolladores (IDP)

Cuando el marketplace tiene un equipo, “abrir un ticket a infra” es molesto. Cuando tiene doce equipos (catálogo, checkout, crecimiento, vendedores, fraude, datos), es un cuello de botella organizacional. Una **plataforma interna para desarrolladores (IDP)** es el producto que esos equipos usan para crear, desplegar, observar y operar software **sin reinventar el *paved road***.

No es un portal con logos. Es un **conjunto de golden paths**: plantillas, pipelines, runtimes, cuentas y políticas que ya cumplen lo mínimo de seguridad, observabilidad y coste. El desarrollador elige “API HTTP en contenedor”, “función de evento” o “job de lote” y obtiene un repositorio, CI, identidad, *dashboards* y un entorno de *preview*.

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

### Producto, no proyecto

Una IDP tiene usuarios (desarrolladores), *backlog*, SLOs (tiempo hasta el primer *deploy*, tasa de *golden path* usado, tiempo medio de recuperación de un entorno) y soporte. Si nadie mide adopción, el portal se pudre: las plantillas quedan en Node 16, el *chart* no tiene *topology spread*, y los equipos “rebeldes” copian un repo de 2022.

Relación con este capítulo: la IDP es el sitio donde se **industrializa** la decisión serverless vs contenedor vs edge. Sin plataforma, cada equipo reabre el debate; con plataforma, el debate ocurre una vez por *golden path* y se revisa por ADR cuando cambian cuotas, precios o incidentes.

Mini-ADR de ejemplo:

- *Contexto*: 9 equipos, 40 servicios, 3 formas distintas de desplegar funciones, cold starts en checkout por experimentos no gobernados.
- *Decisión*: dos golden paths oficiales (HTTP contenedor, evento FaaS); edge solo vía plantilla de *frontend platform*; prohibido FaaS síncrono en el camino de pago.
- *Alternativas*: dejar libertad total (caos operativo); todo en Kubernetes (encarece los webhooks esporádicos).
- *Consecuencias*: menos flexibilidad puntual; p99 de checkout más predecible; el equipo de plataforma mantiene dos runtimes, no doce.
- *Estado*: aceptada.

## 5. Cuándo serverless y cuándo contenedor

Esta es la pregunta que el laboratorio pide clasificar. No se responde con “somos una empresa cloud-native”. Se responde con **atributos de calidad, forma de carga, estado y ecosistema**.

### Criterios de decisión

| Pregunta | Inclina a FaaS / BaaS | Inclina a contenedor (Cap. 6) | Inclina a edge |
|----------|----------------------|-------------------------------|----------------|
| ¿La carga es irregular o con valles profundos? | Sí | Carga alta y plana | Tráfico de lectura global |
| ¿La unidad de trabajo cabe en segundos o pocos minutos? | Sí | Jobs largos, *streaming*, *websocket* | Microtareas de petición |
| ¿El p99 de arranque importa al usuario? | Solo si hay instancias calientes | Sí, procesos largos | Runtimes de isolate suelen arrancar rápido |
| ¿Necesitas estado local, GPU, kernel, sidecar complejo? | No | Sí | No |
| ¿El lenguaje y las libs caben en el runtime del proveedor? | Sí | Imagen propia | Runtime aún más estrecho |
| ¿Hay que hablar con VPC, NFS, drivers raros? | Friction alta | Natural | Casi nunca |
| ¿El coste a régimen es el GB-segundo o la réplica? | Spiky | Estable | Ancho de banda y *compute* de PoP |
| ¿El equipo ya opera Kubernetes bien? | FaaS para los bordes del sistema | Default razonable | Complemento de frontend |

### Capacidades típicas del marketplace

El mismo producto mezcla los tres. Eso no es incoherencia: es **heterogeneidad justificada**.

- **Ficha de producto y assets**: edge + CDN.
- **Búsqueda y ranking**: contenedor (o servicio gestionado de search) por índices largos, memoria y latencia estable.
- **Checkout y pasarela**: contenedor o servicio con instancias calientes; nada de cold start en el clic de pagar.
- **Webhook de pago y de transportista**: FaaS + cola + idempotencia.
- **Procesado de imagen y vídeo corto**: FaaS o *jobs* que escalan a cero.
- **Notificaciones** (email/push): BaaS o FaaS fan-out.
- **Conciliación nocturna de comisiones**: *batch* en contenedor o *step orchestration* con funciones cortas, no una función de 45 minutos.
- **Panel del vendedor con sesiones largas y websockets de chat**: contenedor.
- **Banner geo y experimento de home**: edge.

### Híbridos que funcionan

No hay que elegir un bando. Patrones estables:

1. **Contenedor para el núcleo, FaaS para los radios.** El radio es un evento del mundo (S3, EventBridge, webhook, cron).
2. **API Gateway + FaaS** solo para APIs de baja QPS y alta irregularidad (integraciones B2B de un vendedor pequeño).
3. **Contenedor que escala a cero** cuando quieres empaquetado Docker sin operar el clúster 24/7, aceptando un arranque peor que un isolate de borde.
4. **Edge delante, origen detrás.** El borde nunca es la fuente de verdad del pedido.

Anti-patrón: “migrar todo a funciones” porque el informe anual del proveedor lo celebra. El síntoma es un *distributed monolith* de 200 funciones que comparten una capa de *libs* versionada a mano, con cold starts en cadena y un grafo de permisos ilegible. Anti-patrón simétrico: “nada de serverless” cuando el 90 % del tiempo los workers de imagen están a CPU 2 %.

## 6. Operar serverless: eventos, seguridad y observabilidad

El runtime cambia; las obligaciones no. Una función es un **despliegue independiente** (Cap. 3) con un contrato de evento (Cap. 4) y una superficie de API (Cap. 5). La operación debe tratarla como servicio, no como *script*.

### Composición y fallos

Las funciones se componen con colas, *buses* y orquestadores. Encadenar síncronamente función A → B → C replica el peor acoplamiento de un monolito, con timeouts multiplicados y triple cold start. Prefiere:

- Un **orquestador** (máquina de estados) cuando el flujo es de negocio (pago → reserva → factura).
- Una **coreografía** por eventos cuando los consumidores son independientes (indexar búsqueda, generar miniatura, avisar al vendedor).
- **Idempotencia** en todos los consumidores: el proveedor reintenta.

```mermaid
sequenceDiagram
  participant P as Pasarela de pago
  participant F as Funcion webhook
  participant Q as Cola
  participant O as Servicio pedidos
  participant I as Indexador
  P->>F: evento cobro
  F->>O: aplicar pago idempotente
  F->>Q: publicar OrderPaid
  Q->>I: actualizar busqueda
  F-->>P: 200
```

Si `I` falla, el pago no debe revertirse. Si `F` se reintenta, `O` no debe cobrar dos veces. Esos invariantes son arquitectura; el logo del FaaS es irrelevante.

### Seguridad mínima (puente al Capítulo 9)

- Identidad por función: rol con *least privilege*, no un usuario compartido “serverless-admin”.
- Secretos en almacén, rotación, nunca en variables de entorno commiteadas.
- Red: si la función toca el origen de pedidos, el camino es privado; el cold start de ENI/VPC se mitiga con instancias calientes o con un proxy, no con “abrimos la BD a internet un rato”.
- Superficie: URL firmadas o autenticadas; un `Function URL` público es un API sin el gobierno del *gateway*.
- Dependencias: el *lockfile* de una función se audita igual que el de un contenedor. La cadena de suministro no desaparece porque el *zip* pese 12 MB.

### Señales que hay que emitir

El Capítulo 10 profundiza en observabilidad. Aquí el mínimo serverless:

- **Métricas**: invocaciones, errores, throttles, duración p50/p95/p99, concurrencia usada vs reservada, cold starts (si el proveedor los expone o si los mides con un *init timestamp*).
- **Trazas**: un `trace id` desde el *gateway* o el borde hasta la función y el servicio de pedidos. Sin eso, un checkout lento es un mito.
- **Logs estructurados** con `orderId` y `eventId`, no con cuerpos de tarjeta.
- **Coste como señal**: GB-segundo y invocaciones por *golden path*, alertadas cuando un *deploy* dispara el p95 de duración (un SDK mal inicializado se ve antes en la factura que en el SLO).

Sin estas señales, el equipo no puede decidir si el cold start es un problema real o una anécdota de *staging*.

## 7. El marketplace como mapa de runtimes

Cerrar el capítulo exige bajar a un mapa, no a una lista de productos de un hiperescalador. El marketplace B2C del cuaderno (compradores, vendedores externos, soporte, pasarela) se deja partir así:

**Zona de borde.** Home, fichas cacheables, imágenes, *feature flags* de UI, WAF. Objetivo: p95 de estáticos bajo y origen protegido de bots.

**Zona de región elástica (FaaS).** Eventos del mundo exterior y trabajo a ráfagas: webhooks, *fan-out* de correo, transcodificado ligero, validación de CSV de catálogo subido por el vendedor (el CSV vive en objetos; la función valida y emite un evento “catálogo aceptado”).

**Zona de región estable (contenedores).** Catálogo de escritura, carrito, checkout, inventario con reserva, liquidación, búsqueda, backoffice de soporte. Procesos calientes, SLOs estrictos, sidecars de malla o de telemetría si el Capítulo 6 los introdujo.

**Zona BaaS.** Identidad del comprador si el riesgo de lock-in es aceptable; notificaciones push; nunca el libro de pedidos.

Ese mapa se revisa cuando cambia un atributo de calidad. Si el checkout pasa a ser *global* con compradores en tres continentes, no “pones el checkout en el borde”: replicas lecturas, acercas el origen de pago y mantienes la consistencia del stock en un líder claro. Si las miniaturas se vuelven vídeo de 2 GB, sales de FaaS y entras en *jobs* con GPU o en un *transcoder* gestionado.

La IDP es el mecanismo para que un equipo nuevo no descubra este mapa por Slack. El *golden path* ya sabe en qué zona nace un servicio y qué SLO, qué techo de concurrencia y qué presupuesto de GB-segundo le corresponden.

## Resumen del capítulo

1. Serverless transfiere operación de servidores al proveedor; no transfiere diseño, seguridad ni límites. FaaS, BaaS y contenedores bajo demanda no son el mismo modelo.
2. El **cold start** es el coste de escalar a cero. Se mitiga con paquete pequeño, runtime adecuado, instancias calientes o sacando el camino síncrono a un proceso estable.
3. Los **límites** (timeout, memoria, payload, concurrencia, conexiones) son requisitos de arquitectura. Un webhook no es un *batch* de 40 minutos.
4. El **coste por invocación** gana en carga irregular y pierde en régimen alto y estable; hay que contar reintentos, logs y gateway.
5. El **borde** recorta RTT y descarga al origen; introduce consistencia por TTL y restricciones de runtime. No es el sitio del pago.
6. Una **IDP** industrializa golden paths y self-service. Sin adopción medida, es un portal muerto; sin guardarraíles, es un caos de runtimes.
7. La decisión serverless vs contenedor se hace por **forma de carga, estado, p99, ecosistema y coste a régimen**, no por moda. El marketplace es heterogéneo a propósito.
8. Operar funciones exige idempotencia, privilegio mínimo y las mismas señales (latencia, errores, throttles, coste) que un servicio del Capítulo 6, como puente al 10.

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
   Propón tres plantillas de IDP (nombres y *defaults*: timeout, SLO, telemetría). Di cuál está prohibida en el camino de pago.

### Criterios de autoevaluación

- [ ] Ninguna capacidad crítica de pago tiene cold start en el clic del comprador.
- [ ] Al menos una capacidad está en edge con TTL y un dato explícitamente no cacheable.
- [ ] El webhook es FaaS (o equivalente a escala a cero) e **idempotente**.
- [ ] Hay un *batch* o job largo que **no** es una sola función de 40 minutos.
- [ ] Cada elección cita un criterio de la sección 5 (no “nos gusta Kubernetes”).
- [ ] Las tres plantillas de IDP tienen un default de observabilidad y un techo (timeout o réplicas).

Entrega sugerida: tabla en el cuaderno más un diagrama Mermaid de zonas (borde / región FaaS / región contenedor / origen).

### Ejemplo trabajado (referencia breve)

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

- Mike Roberts, John Chapin — *What are Cloud Native Applications?* y ensayos de Roberts sobre serverless (modelo de operaciones y límites).
- AWS — *Serverless Lens* del Well-Architected Framework (cuotas, coste, resiliencia; adaptar el proveedor que uses).
- Matthew Skelton, Manuel Pais — *Team Topologies* (equipo de plataforma, carga cognitiva, *thinnest viable platform*).
- Evan Bottcher / Thoughtworks — artículos sobre *platform engineering* y *paved roads*.
- Ilya Grigorik — *High Performance Browser Networking* (RTT, TLS, por qué el borde existe).
- Documentación de tu CDN y de tu FaaS: tablas de timeout, concurrencia y modelo de aislamiento. Son requisitos, no anexos.

**Anterior:** [Capítulo 6](capitulo_06.md) — Arquitectura cloud-native, contenedores y orquestación

**Siguiente:** [Capítulo 8](capitulo_08.md) — Arquitecturas para IA, agentes y automatización
