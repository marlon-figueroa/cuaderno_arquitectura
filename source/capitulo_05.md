---
chapter: 5
part: estilos_y_patrones
status: complete
---

# Cap. 5: APIs, integración y ecosistemas

## Objetivos de aprendizaje

Al terminar este capítulo deberías poder:

- Distinguir contratos **REST**, **GraphQL** y **gRPC**, y elegirlos según consumidores, latencia y acoplamiento.
- Versionar APIs y evolucionar esquemas sin romper clientes (compatibilidad hacia atrás).
- Diseñar un **API Gateway** y un **BFF** con autenticación, enrutado y *rate limiting*.
- Comparar integración **punto a punto** frente a un **hub**, y usar **webhooks** con idempotencia.
- Aplicar una **anti-corruption layer** hacia el inventario legacy del marketplace (introducido en el [Capítulo 1](capitulo_01.md)).
- Mapear el ecosistema de partners (pasarela de pago, vendedores) y sus contratos públicos.

## 1. Contratos de API: el lenguaje entre sistemas

Una **API** es un contrato: un acuerdo sobre recursos, operaciones, datos, errores y semántica temporal (síncrono, asíncrono, *timeouts*). La arquitectura no “expone endpoints”; decide **quién puede hablar con quién**, con qué garantías y a qué coste de cambio. En el marketplace B2C del [Capítulo 1](capitulo_01.md), el catálogo, el checkout, los pedidos, la pasarela de pago y los vendedores externos no comparten una base de datos: comparten **contratos**.

Un contrato útil responde a cinco preguntas:

| Pregunta | Ejemplo en el marketplace |
|----------|---------------------------|
| ¿Quién es el consumidor? | SPA web, app móvil, partner, servicio interno |
| ¿Qué operación de negocio representa? | Reservar stock, autorizar cobro, publicar oferta |
| ¿Qué es estable y qué puede cambiar? | `orderId` estable; campos de promoción extensibles |
| ¿Qué ocurre si falla o llega tarde? | Reintento idempotente; webhook con *backoff* |
| ¿Cómo se prueba el acuerdo? | *Contract tests*, ejemplos en OpenAPI o proto |

No es lo mismo un contrato **público** (vendedores, pasarela) que uno **interno** (catálogo hacia checkout). Los públicos se versionan con más rigor: hay clientes que no controlas. Los internos pueden evolucionar más rápido si equipos y *pipelines* están alineados, pero siguen siendo decisiones caras si cruzan *bounded contexts* (véase [Capítulo 3](capitulo_03.md)).

### Fuente de verdad del contrato

El código no es un buen contrato si cada consumidor interpreta un JSON distinto. Tres artefactos suelen ser la fuente de verdad, según el estilo:

| Estilo | Artefacto | Qué congela |
|--------|-----------|-------------|
| REST / HTTP | OpenAPI (YAML/JSON) | Rutas, verbos, esquemas, códigos |
| GraphQL | *Schema* (`schema.graphql`) | Tipos, queries, mutaciones, *directives* |
| gRPC | Protocol Buffers (`.proto`) | Mensajes, RPCs, compatibilidad binaria |

Esos artefactos alimentan *stubs*, validación en el borde y pruebas. Duplicar el contrato “a mano” en una wiki y en el código es la forma más rápida de mentir a los consumidores.

```typescript
// Puerto de dominio: el checkout no conoce Stripe ni Adyen
interface PaymentGateway {
  authorize(cmd: AuthorizePayment): Promise<PaymentIntent>;
  capture(intentId: string): Promise<CaptureResult>;
}
```

La inversión de dependencias del [Capítulo 1](capitulo_01.md) se aplica aquí: el dominio habla un puerto; el adaptador habla REST o gRPC hacia la pasarela real.

### REST, GraphQL y gRPC en una mirada

| Criterio | REST | GraphQL | gRPC |
|----------|------|---------|------|
| Modelo | Recursos y verbos HTTP | Grafo de tipos y consultas | RPC con mensajes binarios |
| Forma del payload | JSON (habitual) | JSON (habitual) | Protobuf (binario) |
| Consumidores típicos | Web, partners, públicos | BFF, móviles, agregación | Servicio a servicio |
| Caché HTTP | Natural (GET, ETag) | Más difícil (POST único) | No aplica el mismo modelo |
| Streaming | Limitado (SSE, chunked) | *Subscriptions* | Streams bidireccionales |
| Herramientas de borde | Maduras (API Gateway) | Gateway + complejidad de query | Sidecar / mesh, HTTP/2 |
| Acoplamiento | Medio (URL + esquema) | Alto si el esquema crece sin gobierno | Alto en `.proto` compartido |

Ninguno es “el correcto”. En el marketplace suele convivir: REST público para partners, GraphQL (o REST agregado) en el BFF web/móvil, y gRPC entre checkout e inventario cuando la latencia y el contrato cerrado importan.

## 2. REST en el marketplace: recursos, semántica e idempotencia

REST no es “JSON por HTTP”. Es modelar **recursos** con identificadores estables, usar la semántica de los verbos y hacer explícitos los errores. Un listado de productos no es un RPC `getProducts()` disfrazado: es `GET /v1/products` con paginación, filtros y caché.

### Recursos del marketplace (extracto)

| Recurso | Operaciones habituales | Notas |
|:--------------------------|:-----------------------|:-----------------------------------------------|
| `/v1/products` | GET lista, GET por id | Lectura intensa; candidata a caché (Cap. 1) |
| `/v1/carts/{id}` | GET, PATCH | Estado de sesión; no es el pedido |
| `/v1/orders` | POST crear, GET por id | POST debe ser **idempotente** con clave |
| `/v1/orders/{id}/` `cancellations` | POST | Subrecurso: acción con efecto de negocio |
| `/v1/vendors/{id}/` `offers` | PUT/PATCH | El vendedor es dueño del *offer*, no del catálogo canónico |

: Recursos del marketplace {tbl-colwidths="[36,28,36]"}

Evita verbos en la URL (`/createOrder`). Si la operación no encaja en un recurso, suele ser un **comando** (POST a un subrecurso) o un evento ([Capítulo 4](capitulo_04.md)), no un GET con efectos.

### Idempotencia en cobros y pedidos

Crear un pedido o autorizar un pago **no** es seguro de reintentar sin diseño. La red, el API Gateway y el cliente reenviarán. El contrato debe incluir una clave de idempotencia (`Idempotency-Key`) cuyo alcance sea el consumidor y la operación.

```yaml
openapi: 3.1.0
info:
  title: Marketplace Orders API
  version: "1.3.0"
paths:
  /v1/orders:
    post:
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            format: uuid
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CreateOrder"
      responses:
        "201":
          description: Pedido creado o replay de la misma clave
        "409":
          description: Clave reutilizada con cuerpo distinto
```

El mismo cuerpo + la misma clave = la misma respuesta. Un cuerpo distinto con la misma clave = conflicto. Sin esta regla, un doble clic en checkout duplica cobros.

> **Detén y diseña.** Escribe la `Idempotency-Key` de `POST /v1/orders` en tu marketplace: qué incluye (`userId`, carrito, monto) y qué pasa si el segundo POST trae otro cuerpo. Una frase basta.

### Errores y compatibilidad de forma

Un modelo de error estable (`code`, `message`, `details`) es parte del contrato. Cambiar `stock_insufficient` a `inventory.outOfStock` sin periodo de deprecación rompe *fronts* y partners. Los códigos HTTP comunican la clase (4xx cliente, 5xx servidor); el `code` de negocio permite ramificar sin *parsear* texto libre.

## 3. GraphQL y gRPC: cuándo compensan su coste

### GraphQL en el BFF

La SPA y la app móvil no necesitan el mismo grafo de datos. GraphQL brilla cuando el consumidor **agrega** catálogo, precio, disponibilidad y *badges* de envío en una ronda, y cuando los equipos de cliente evolucionan pantallas más rápido que los recursos REST internos.

```graphql
# schema.graphql (extracto conceptual en el BFF)
type Product {
  id: ID!
  title: String!
  price: Money!
  availability: Availability
}

type Query {
  product(id: ID!): Product
  search(q: String!, first: Int = 20): ProductConnection!
}
```

Costes reales: autorización **por campo**, queries costosas (`first: 10000`), caché más difícil que en GET REST, y un esquema que se convierte en un modelo canónico accidental si nadie lo gobierna. Un BFF GraphQL **no** sustituye el catálogo interno: lo *orquesta*.

### gRPC entre servicios

gRPC encaja en llamadas **internas**, de baja latencia, con contrato cerrado: checkout pregunta stock al adaptador de inventario; el worker de envíos confirma con el servicio de pedidos. Protobuf fuerza tipos y da compatibilidad binaria si respetas las reglas de campos (añadir opcionales, no reutilizar *tags*).

Trade-off: peor experiencia para partners (herramientas HTTP/JSON, *debugging* en el navegador) y más fricción en el API Gateway clásico. No expongas gRPC como API pública del marketplace salvo que el partner sea un sistema, no un equipo web.

```mermaid
%% bw
%%{init: {'theme': 'base', 'themeVariables': {
  'background': '#ffffff',
  'primaryColor': '#ffffff',
  'primaryTextColor': '#000000',
  'primaryBorderColor': '#000000',
  'lineColor': '#000000',
  'textColor': '#000000',
  'mainBkg': '#ffffff',
  'nodeBorder': '#000000',
  'edgeLabelBackground': '#ffffff'
}, 'flowchart': {'useMaxWidth': false, 'nodeSpacing': 56, 'rankSpacing': 64}}}%%
flowchart LR
  spaWeb[SPA Web]
  appMovil[App movil]
  bffWeb[BFF Web]
  bffMovil[BFF Movil]
  apiGw[API Gateway]
  catalogo[Catalogo REST]
  checkout[Checkout gRPC]
  spaWeb --> bffWeb
  appMovil --> bffMovil
  bffWeb --> apiGw
  bffMovil --> apiGw
  apiGw --> catalogo
  apiGw --> checkout
  classDef bw fill:#ffffff,stroke:#000000,stroke-width:1.5px,color:#000000
  class spaWeb,appMovil,bffWeb,bffMovil,apiGw,catalogo,checkout bw
  linkStyle default stroke:#000000,stroke-width:1.5px
```

La figura resume una decisión frecuente: **diversidad en el borde, pocos protocolos hacia el dominio**.

## 4. Versionado y compatibilidad

Versionar no es poner `/v2` en cada cambio de campo. Es una política de **compatibilidad** más un calendario de deprecación. El atributo de calidad aquí es **mantenibilidad de consumidores** frente a **velocidad de evolución** del proveedor ([Capítulo 1](capitulo_01.md), trade-offs).

### Cambios compatibles e incompatibles

| Tipo de cambio | ¿Rompe clientes? | Ejemplo |
|----------------|------------------|---------|
| Añadir campo opcional en JSON | No, si ignoran desconocidos | `badges: ["express"]` |
| Añadir valor de enumeración | A veces | Nuevo `status: HELD` |
| Renombrar o quitar campo | Sí | `title` → `name` |
| Cambiar semántica de un código | Sí | `201` ahora significa “aceptado asíncrono” |
| Cambiar URL o verbo | Sí | `POST /orders` → `PUT /orders` |

Regla práctica: los clientes **deben ignorar campos desconocidos**; el servidor **no debe exigir** campos nuevos en la misma versión mayor. En Protobuf: no reutilices números de campo; marca *deprecated* antes de retirar.

### Estrategias de versionado

| Estrategia | Cómo se ve | Encaja cuando… | Riesgo |
|------------|------------|----------------|--------|
| URL (`/v1`, `/v2`) | Explícita para partners | Contratos públicos, SLAs | Duplicar superficie para siempre |
| Cabecera (`Accept-Version`) | Una ruta, varias versiones | Mismo recurso, evoluciones | Más difícil de probar a ojo |
| Evolución compatible sin versión mayor | Un solo contrato | APIs internas disciplinadas | Un cambio “pequeño” rompe a todos |

En el marketplace: **`/v1` para partners y pasarela**; evolución aditiva en APIs internas con *contract tests*. Una v2 se justifica cuando el modelo de negocio cambia (por ejemplo, pedidos multi-vendedor con *split payment*), no cuando un campo se llama distinto.

```typescript
type OrderV1 = {
  id: string;
  status: "CREATED" | "PAID" | "SHIPPED";
  total: Money;
};

// Compatible: nuevo campo opcional, mismos estados
type OrderV1_1 = OrderV1 & {
  estimatedDelivery?: string;
};
```

Deprecación: anuncia fecha, métricas de uso por consumidor, y un periodo en el que v1 y v1.1 coexisten. Sin observabilidad de quién llama qué, la v2 es un acto de fe.

## 5. API Gateway, BFF y *rate limiting*

El **API Gateway** es el borde HTTP del sistema: TLS, autenticación, enrutado, cuotas, correlación de trazas y, a menudo, transformación ligera. No es el lugar para reglas de precio o de stock. Si el gateway conoce “cómo se calcula el envío”, has movido dominio al borde y cada cambio de negocio exige redeploy del perímetro.

### Qué sí y qué no en el gateway

| Sí (preocupaciones transversales) | No (dominio) |
|-----------------------------------|--------------|
| Autenticación y validación de *tokens* | Cálculo de descuentos |
| *Rate limiting* y *throttling* | Orquestación de sagas de pedido |
| Enrutado `/v1/catalog/**` | Traducir el modelo SAP a dominio (eso es ACL) |
| Terminación TLS, CORS | Persistir pedidos |
| Cabeceras de correlación | Decidir el transportista |

El detalle de identidad, mTLS y secretos se profundiza en el [Capítulo 9](capitulo_09.md). Aquí basta: el gateway **aplica** política; no la inventa ad hoc por *endpoint*.

> **Detén y diseña.** ¿El gateway de tu mapa calcula precios o stock? Si la respuesta es sí, esa regla debe bajar al dominio: anótalo como olor para el laboratorio.

### Backend for Frontend (BFF)

Un **BFF** es una API pensada para **un tipo de cliente**. El BFF web agrega listados, sesión y fragmentos de CMS. El BFF móvil recorta payloads y usa *push*. El BFF de partners no existe como “página”: es un producto de API con *scopes* y webhooks.

```mermaid
%% bw
%%{init: {'theme': 'base', 'themeVariables': {
  'background': '#ffffff',
  'primaryColor': '#ffffff',
  'primaryTextColor': '#000000',
  'primaryBorderColor': '#000000',
  'lineColor': '#000000',
  'textColor': '#000000',
  'mainBkg': '#ffffff',
  'nodeBorder': '#000000',
  'edgeLabelBackground': '#ffffff'
}, 'flowchart': {'useMaxWidth': false, 'nodeSpacing': 70, 'rankSpacing': 70}}}%%
flowchart TB
  spa[SPA Web]
  movil[App movil]
  partner[Partner vendedor]
  bffWeb[BFF Web]
  bffMovil[BFF Movil]
  gw[API Gateway]
  cat[Catalogo]
  chk[Checkout]
  spa --> bffWeb --> gw
  movil --> bffMovil --> gw
  partner --> gw
  gw --> cat
  gw --> chk
  classDef bw fill:#ffffff,stroke:#000000,stroke-width:1.5px,color:#000000
  class spa,movil,partner,bffWeb,bffMovil,gw,cat,chk bw
  linkStyle default stroke:#000000,stroke-width:1.5px
```

Sin BFF, la SPA acaba haciendo ocho *round-trips* o el catálogo acaba con un DTO “para la home” que no sirve a nadie más. El anti-patrón simétrico es un único “BFF dios” que conoce todas las pantallas de todos los canales.

### *Rate limiting*

Limitar ritmo protege disponibilidad y coste. No es un detalle de infraestructura: es un escenario de calidad (“en rebajas, un *scraper* no tumba el checkout”).

| Dimensión | Ejemplo marketplace |
|-----------|---------------------|
| Clave | `consumerId`, IP, `userId`, API key de partner |
| Ventana | 120 lecturas/min en catálogo público; 10 POST/s en checkout |
| Respuesta | `429` + `Retry-After` |
| Excepciones | Tráfico interno de BFF con cuota más alta |

```yaml
rateLimits:
  - id: publicCatalog
    window: 1m
    maxRequests: 120
    key: consumerId
  - id: checkoutWrite
    window: 1s
    maxRequests: 10
    key: userId
  - id: partnerIngest
    window: 1h
    maxRequests: 5000
    key: apiKey
```

Combina cuotas con *circuit breaker* y *timeouts* del [Capítulo 4](capitulo_04.md): un partner lento no debe agotar hilos del gateway. El *bulkhead* (aislar pools) evita que el catálogo público se coma el presupuesto del checkout.

## 6. Integración: punto a punto, hub y webhooks

Integrar es decidir **topología** y **tiempo**. Dos servicios que se llaman HTTP en cadena son integración **punto a punto**. Tres partners que publican al mismo *broker* o *event bus* se acercan a un **hub**. Los **webhooks** son HTTP *push* hacia un consumidor que no quieres acoplar a tu bus interno.

### Punto a punto frente a hub

```mermaid
flowchart LR
  subgraph p2p [Punto a punto]
    chkA[Checkout]
    payA[Pasarela]
    invA[Inventario]
    vendA[Vendedor]
    chkA --> payA
    chkA --> invA
    chkA --> vendA
  end
  subgraph hub [Hub de integracion]
    chkB[Checkout]
    busB[Hub eventos]
    payB[Pasarela]
    invB[Inventario]
    vendB[Vendedor]
    chkB --> busB
    busB --> payB
    busB --> invB
    busB --> vendB
  end
```

| | Punto a punto | Hub (eventos / broker) |
|--|---------------|-------------------------|
| Acoplamiento | Alto: cada nuevo destino toca al origen | Bajo: se suscribe quien necesita |
| Operación | Fácil de seguir en un par | Requiere esquema, DLQ, replay |
| Encaja | 2–3 integraciones estables | Muchos consumidores, auditoría |
| Riesgo | “Espagueti” de HTTP | Complejidad del [Capítulo 4](capitulo_04.md) |

En el marketplace: checkout **sí** llama a la pasarela de forma síncrona para autorizar (el comprador espera). Notificar al vendedor, al motor de fraude y al analítico **no** debe ser tres HTTP más en esa misma petición: ahí el hub (o al menos una cola) paga su coste.

Un ESB clásico que contiene reglas de negocio es un hub que se convierte en monolito de integración. Prefiere un *broker* tonto y consumidores inteligentes, o un iPaaS solo para partners que no puedes reescribir.

### Webhooks

Un webhook es: “cuando ocurra X, POST JSON a la URL que registraste”. Los vendedores reciben `order.paid`; la pasarela nos llama `payment.succeeded`. El contrato incluye firma HMAC, reintentos, *timeout* corto y **idempotencia** en el receptor (el mismo evento puede llegar dos veces).

```typescript
type OrderPaidWebhook = {
  id: string;
  type: "order.paid";
  occurredAt: string;
  data: { orderId: string; vendorId: string };
};

async function handleVendorWebhook(evt: OrderPaidWebhook): Promise<void> {
  if (await alreadyProcessed(evt.id)) return;
  await markProcessed(evt.id);
  await notifyVendor(evt.data);
}
```

No uses webhooks como cola interna entre tus propios servicios: perderás orden, *backpressure* y trazas. Para eso está el estilo del [Capítulo 4](capitulo_04.md). Los webhooks son el adaptador hacia **sistemas que no son tuyos**. Recibir esos POST con *burst* irregular es un candidato a runtime por invocación en el [Capítulo 7](capitulo_07.md); el contrato (firma, idempotencia, `eventId`) no cambia.

## 7. Anti-corruption layer hacia el inventario legacy

El [Capítulo 1](capitulo_01.md) sitúa un **inventario legacy** fuera de la tienda: sistema maestro de stock, a menudo un ERP con identificadores, unidades y estados que no coinciden con el dominio del marketplace (“SKU comercial” frente a “material SAP”, “disponible a la venta” frente a “en almacén pero reservado”).

Una **anti-corruption layer (ACL)** es un adaptador que **traduce** modelos y no deja filtrar el lenguaje legacy hacia catálogo, checkout o la SPA. Es el patrón de DDD (Evans) aplicado a integración: el dominio permanece limpio; el legado permanece inevitable.

```mermaid
flowchart LR
  checkout[Checkout]
  catalogo[Catalogo]
  acl[ACL inventario]
  erp[Inventario legacy]
  checkout --> acl
  catalogo --> acl
  acl --> erp
```

### Qué traduce la ACL

| Concepto marketplace | Concepto legacy típico | Responsabilidad de la ACL |
|----------------------|------------------------|---------------------------|
| `sku` / `offerId` | Código material + centro | Tabla de correspondencia |
| `availableForSale` | Varios estados de almacén | Regla de proyección |
| Reserva al crear pedido | Documento de reserva ERP | Mapeo de comando + timeout |
| Error de negocio | Código RFC / *fault* SOAP | `code` estable en la API |

Sin ACL, cada equipo copia un cliente SOAP, interpreta mal un estado y el checkout vende lo que el almacén no puede servir. Con ACL, hay **una** traducción, *timeouts* y un *circuit breaker* hacia el ERP (patrón del [Capítulo 1](capitulo_01.md) y resiliencia del [Capítulo 4](capitulo_04.md)).

La ACL puede hablar REST hacia dentro y SOAP, ficheros o tablas hacia fuera. Lo que no debe hacer es **persistir reglas de precio** ni convertirse en el segundo catálogo. Si el ERP es lento, la táctica es caché de lectura y reserva asíncrona con compensación, no “llamar al ERP desde la SPA”.

```typescript
interface InventoryPort {
  available(sku: string, qty: number): Promise<Availability>;
  reserve(orderId: string, lines: Line[]): Promise<Reservation>;
}

class LegacyInventoryAcl implements InventoryPort {
  constructor(private sap: SapMaterialsClient) {}

  async available(sku: string, qty: number): Promise<Availability> {
    const material = await this.sap.readMaterial(toSapId(sku));
    return toAvailability(material, qty);
  }
}
```

El [Capítulo 11](capitulo_11.md) retomará modernizar ese legado; aquí el objetivo es **no contagiar** el modelo nuevo.

## 8. Ecosistema de partners: pasarela y vendedores

Un marketplace B2C es un **ecosistema**: compradores, operadores, vendedores, pasarela de pago, a veces logística y antifraude. Cada partner es un *stakeholder* con contrato, SLA y amenaza (abuso de API, datos personales, PCI). La vista de contexto C4 del [Capítulo 1](capitulo_01.md) deja de ser un dibujo cuando esos bordes tienen versión, cuotas y *runbooks*.

![Figura 5.1 — Consumidores (SPA, movil, partners) llegan al API Gateway; el dominio (catalogo, checkout, pedidos) se integra con inventario via ACL, pasarela de pago y vendedores.](imagenes/fig05_mapa_apis.svg)

### Pasarela de pago

Nunca guardes números de tarjeta en tu API. El flujo habitual es: el BFF obtiene un *intent* o *token* de la pasarela; el checkout confirma con el identificador; los **webhooks** de la pasarela (`payment.succeeded`, `payment.failed`) son la fuente de verdad asíncrona. El contrato interno (`PaymentGateway` de la sección 1) oculta si el proveedor es uno u otro.

Requisitos de integración típicos: idempotencia, firma de webhooks, *timeouts* cortos en la petición síncrona, y un estado de pedido que tolere “autorizado en pasarela / aún no confirmado en pedidos”. Eso es consistencia eventual entre bounded contexts, no un bug.

### API de vendedores

Los vendedores publican ofertas, actualizan stock propio y reciben pedidos. Productizan esa API:

- Identidad: API keys o OAuth2 con *scopes* (`offers.write`, `orders.read`).
- Volumen: *rate limiting* de ingesta y ventanas de *batch*.
- Eventos de salida: webhooks `order.paid`, `order.cancelled`.
- Sandbox: misma semántica, otros datos.

Un error frecuente es dejar que cada vendedor grande tenga un **adaptador punto a punto** distinto (“el conector de la cadena X”). Estandariza el contrato público y, si un *enterprise* no puede cumplirlo, aísla la excepción en **su** ACL, no en el núcleo de pedidos.

### Mapa de APIs (artefacto vivo)

| API | Audiencia | Estilo | Versionado | Integración destacada |
|-----|-----------|--------|------------|------------------------|
| Catalog Public | SPA, BFF | REST | `/v1` aditivo | Caché, 429 |
| BFF Web | SPA | REST o GraphQL | acoplado al front | Agregación |
| Checkout | BFF, interno | REST + gRPC | interno | Pasarela, ACL stock |
| Orders | Interno + webhooks | REST + eventos | `/v1` | Vendedores |
| Vendor API | Partners | REST | `/v1` estricto | Ingesta ofertas |
| Payments adapter | Interno | REST/SDK | puerto de dominio | Webhooks pasarela |

Este mapa es el entregable del laboratorio: no es un inventario de microservicios ([Capítulo 3](capitulo_03.md)), es un inventario de **contratos**.

## Resumen del capítulo

1. Una API es un **contrato** con consumidores, semántica de fallo y pruebas; no un listado de URLs.
2. **REST**, **GraphQL** y **gRPC** conviven: públicos y caché frente a agregación de BFF frente a RPC interno.
3. POST de pedido y pago exigen **idempotencia**; los errores de negocio son parte del contrato.
4. Versionar es política de **compatibilidad** y deprecación, no solo `/v2`.
5. El **API Gateway** aplica TLS, identidad, cuotas y enrutado; el **BFF** adapta a un canal.
6. **Punto a punto** encaja en pocos enlaces síncronos; el **hub** de eventos desacopla muchos consumidores.
7. Los **webhooks** hablan con sistemas ajenos; no sustituyen el bus interno del [Capítulo 4](capitulo_04.md).
8. La **ACL** traduce el inventario legacy y evita que SAP/ERP dicte el lenguaje del marketplace.
9. Pasarela y vendedores son **productos de integración**: *scopes*, firmas, sandbox y SLAs.
10. El mapa de APIs conecta vistas C4 ([Capítulo 1](capitulo_01.md)) con operación y seguridad ([Capítulo 9](capitulo_09.md)).

## Preguntas de repaso

1. ¿Qué cinco preguntas debería responder un contrato de API antes de publicar el primer *endpoint*?
2. ¿Por qué un GET `/createOrder` es un olor de diseño en REST? Propón el recurso equivalente.
3. Compara REST y GraphQL para la home de la SPA: ¿qué ganas y qué pierdes en caché y autorización?
4. ¿Cuándo expondrías gRPC a un vendedor externo y cuándo no?
5. Pon un ejemplo de cambio **compatible** y uno **incompatible** sobre `GET /v1/products/{id}`.
6. ¿Qué responsabilidades pondrías en el API Gateway y cuáles dejarías fuera a propósito?
7. ¿En qué se diferencia un BFF web de “una API más” del catálogo?
8. Un partner reintenta `POST /v1/orders` tres veces. ¿Qué debe garantizar el contrato?
9. Explica con un ejemplo del inventario legacy qué traduce una ACL y qué no debe absorber.
10. ¿Por qué el webhook `payment.succeeded` no debería actualizar la SPA en la misma petición HTTP del checkout?

## Laboratorio práctico: mapa de APIs e integración del marketplace B2C

**Objetivo**: describir los contratos del marketplace (el de este cuaderno o uno equivalente) y decidir topología de integración, incluyendo la ACL hacia inventario y al menos un partner.

### Pasos

1. **Inventario de consumidores**  
   Lista SPA, app móvil, equipo interno, pasarela y al menos un vendedor. Para cada uno, anota canal (síncrono HTTP vs webhook vs evento).

2. **Mapa de APIs**  
   Completa una tabla como la de la sección 8 (nombre, audiencia, estilo, versión, autenticación aproximada). Marca cuáles son públicas.

3. **Gateway y BFF**  
   Decide si hay un gateway único y cuántos BFF. Escribe tres reglas de *rate limiting* (catálogo público, checkout, ingesta de partner).

4. **ACL de inventario**  
   Dibuja checkout/catálogo → ACL → legacy. Nombra tres campos que se traducen y uno que **no** debe filtrarse al dominio.

5. **Mini-ADR de integración**  
   Elige un flujo (pago o “pedido pagado al vendedor”): punto a punto, hub o webhook. Usa los cinco campos del [Capítulo 1](capitulo_01.md). Incluye una alternativa descartada.

6. **Contract test**  
   Elige **un** contrato (Orders API, `OrderPaid` o el webhook del paso 5). Escribe 4–6 aserciones que el CI debería fallar si el productor o el consumidor se desvían: campo obligatorio, tipo, código de error de negocio, idempotencia. No hace falta una herramienta concreta (Pact, Schemathesis, JSON Schema): basta el esquema y las aserciones.

### Criterios de autoevaluación

- [ ] Ningún contrato público comparte el modelo interno del ERP.
- [ ] Hay al menos una clave de idempotencia en un POST de efecto de negocio.
- [ ] El gateway no calcula precios ni stock.
- [ ] Los webhooks de partner tienen identificador de evento y estrategia ante duplicados.
- [ ] La mini-ADR nombra un trade-off (latencia percibida vs acoplamiento, o similar).
- [ ] El contract test nombra productor, consumidor y al menos un fallo incompatible.

Entrega sugerida: `imagenes/lab05-mapa-apis.md` con la tabla, un diagrama Mermaid (puedes partir de la figura 5.1) y la mini-ADR.

### Ejemplo trabajado (referencia)

**Consumidores**: comprador (SPA), vendedor (API + webhook), pasarela (SDK + webhook), ERP de stock (SOAP detrás de ACL).

**Contratos**: `Catalog Public` REST `/v1`; `BFF Web` GraphQL; `Checkout` REST síncrono a pasarela; `Vendor API` REST `/v1`; eventos internos `order.paid` hacia notificaciones ([Capítulo 4](capitulo_04.md)).

**Rate limiting**: 120 GET/min por IP en catálogo; 10 POST/s por usuario en checkout; 5 000 PUT/h por API key en ofertas.

**ACL**: `offerId` mapea a material SAP; `availableForSale` proyectado desde tres estados de almacén; no se expone el centro logístico interno en la SPA.

**Mini-ADR**: *Contexto*: el vendedor necesita saber el pedido pagado en menos de un minuto. *Decisión*: webhook `order.paid` firmado, reintentos 3 veces, idempotencia por `eventId`. *Alternativa descartada*: el vendedor hace *polling* cada 5 s (tumba Orders API). *Consecuencias*: eventual consistency; hay que operar DLQ de webhooks. *Estado*: aceptada.

**Contract test (extracto):** productor = Orders; consumidor = worker de webhooks al vendedor. Falla el build si `eventId` o `orderId` faltan, si `amount.currency` no es ISO-4217, o si un segundo POST con la misma `Idempotency-Key` no es 200 con el mismo cuerpo.

## Glosario

| Término | Definición breve |
|---------|------------------|
| **ACL (anti-corruption layer)** | Adaptador que traduce un modelo legado o externo para no contaminar el dominio. |
| **API Gateway** | Componente de borde que aplica TLS, identidad, enrutado y cuotas. |
| **BFF** | Backend for Frontend: API ajustada a un canal (web, móvil, partner). |
| **Contrato de API** | Acuerdo sobre operaciones, datos, errores y semántica temporal entre consumidor y proveedor. |
| **Contract test** | Prueba que verifica que proveedor y consumidor respetan el mismo esquema. |
| **Compatibilidad hacia atrás** | Capacidad de evolucionar el contrato sin romper clientes existentes. |
| **Deprecación** | Periodo anunciado en el que una versión o campo sigue vivo pero no se recomienda. |
| **gRPC** | RPC binario sobre HTTP/2 con Protocol Buffers. |
| **GraphQL** | Lenguaje de consulta sobre un esquema de tipos, típico en agregación de BFF. |
| **Hub de integración** | Topología donde productores y consumidores se desacoplan vía broker o bus. |
| **Idempotencia** | Repetir la misma operación no cambia el resultado de negocio. |
| **OpenAPI** | Especificación descriptiva de APIs HTTP (rutas, esquemas, respuestas). |
| **Punto a punto** | Integración directa entre dos sistemas, habitualmente HTTP síncrono. |
| **Rate limiting** | Límite de ritmo de peticiones por clave (usuario, IP, API key). |
| **REST** | Estilo de API basado en recursos, verbos HTTP y semántica de caché. |
| **Scope** | Permiso acotado en un *token* o API key (`orders.read`). |
| **Webhook** | Callback HTTP hacia un consumidor externo cuando ocurre un evento. |
| **Versionado por URL** | Política que expone `/v1`, `/v2` como contratos mayores distintos. |
| **Pasarela de pago** | Partner que tokeniza y cobra; el marketplace no almacena tarjetas. |
| **Idempotency-Key** | Cabecera que identifica una mutación para *replay* seguro. |

## Lecturas recomendadas

- James Higginbotham — *Principles of Web API Design* (contratos, recursos y evolución).
- Gregor Hohpe, Bobby Woolf — *Enterprise Integration Patterns* (punto a punto, hub, mensajería).
- Eric Evans — *Domain-Driven Design* (anti-corruption layer y lenguajes acotados).
- OpenAPI Initiative — [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) (contratos HTTP).
- GraphQL Foundation — [GraphQL](https://graphql.org/learn/) (esquema, consultas y costes).
- gRPC Authors — [gRPC Documentation](https://grpc.io/docs/) (contratos `.proto` y compatibilidad).

**Anterior:** [Capítulo 4](capitulo_04.md) — Arquitecturas orientadas a eventos y sistemas distribuidos

**Siguiente:** [Capítulo 6](capitulo_06.md) — Arquitectura cloud-native, contenedores y orquestación
