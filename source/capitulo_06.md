---
chapter: 6
part: estilos_y_patrones
status: complete
---

# Cap. 6: APIs, integración y ecosistemas

## Objetivos de aprendizaje

Al terminar este capítulo deberías poder:

- Distinguir contratos **REST**, **GraphQL** y **gRPC**, y elegirlos según consumidores, latencia y acoplamiento.
- Versionar APIs y evolucionar esquemas sin romper clientes (compatibilidad hacia atrás).
- Elegir **paginación** por cursor o por offset, y distinguir errores **4xx**, **5xx** y **409** de negocio.
- Diseñar un **API Gateway** y un **BFF** con autenticación, enrutado y *rate limiting*.
- Publicar un contrato **AsyncAPI** breve para un webhook de partner (`order.paid`).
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

No es lo mismo un contrato **público** (vendedores, pasarela) que uno **interno** (catálogo hacia checkout). Los públicos se versionan con más rigor: hay clientes que no controlas. Los internos pueden evolucionar más rápido si equipos y *pipelines* están alineados, pero siguen siendo decisiones caras si cruzan *bounded contexts* (véase [Capítulo 4](capitulo_04.md)).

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

Evita verbos en la URL (`/createOrder`). Si la operación no encaja en un recurso, suele ser un **comando** (POST a un subrecurso) o un evento ([Capítulo 5](capitulo_05.md)), no un GET con efectos.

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

### Paginación: cursor frente a offset

Un listado de catálogo o de “mis pedidos” no devuelve la tabla entera. El contrato de página es tan parte de la API como el recurso. Dos estilos habituales:

| Estilo | Cómo pide el cliente | Encaja | Riesgo |
|--------|----------------------|--------|--------|
| **Offset** (`?page=3&size=20` o `offset=40`) | “Dame el salto N” | Backoffice pequeño, páginas numeradas, saltar a la página 12 | En catálogo vivo, un alta desplaza filas: ves duplicados o huecos; `OFFSET 100000` es caro |
| **Cursor** (`?cursor=eyJvcmRlcklkIjoiODg5MSJ9&limit=20`) | “Sigue desde este punto opaco” | Feeds, “mis pedidos”, catálogo con altas constantes | No saltas a la página 47; el cursor debe ser estable (clave + desempate) |

En el marketplace, la SPA de búsqueda y el historial del comprador piden **cursor**: el catálogo se mueve mientras paginas. El backoffice de soporte, con pocos miles de filas y necesidad de “página 4”, puede usar offset. El cursor es opaco: el cliente no parsea el Base64; lo reenvía. Incluye orden (`created_at`, `orderId`) para que dos pedidos del mismo segundo no se pisen.

```yaml
# GET /v1/orders?limit=20&cursor=...
components:
  schemas:
    OrderPage:
      type: object
      required: [items, page]
      properties:
        items:
          type: array
          items:
            $ref: "#/components/schemas/OrderSummary"
        page:
          type: object
          required: [limit]
          properties:
            limit: { type: integer, maximum: 50 }
            nextCursor: { type: string, nullable: true }
```

`limit` tiene techo (aquí 50). Sin techo, un partner pide `limit=10000` y convierte el listado en un *dump*. El Capítulo 7 proyecta “mis pedidos”; esta API lee esa proyección o el registro, con la frescura ya decidida. GraphQL usa `first`/`after` (cursor) por la misma razón: `search(q, first: 20, after: $cursor)`.

El cursor se firma o se cifra si no quieres que el cliente invente posiciones. Un cursor caducado (el pedido ancla se borró, o cambió el orden) responde 400 `page.cursor_invalid`, no una página vacía silenciosa. Orden estable: `ORDER BY created_at DESC, order_id DESC`. Sin desempate, dos pedidos del mismo milisegundo saltan o se duplican al pasar de página.

Offset sigue siendo válido en un informe de soporte con filtro de fechas cerrado y `COUNT` barato. Documenta el techo: `page` máximo, o prohíbe `offset > 1000`. Un partner que recorre el catálogo entero para sincronizar ofertas no debería paginar la API pública de la SPA: o hay un *feed* de cambios (`updatedSince` + cursor) o un webhook `offer.updated`. Recorrer `OFFSET` creciente sobre un catálogo vivo es el síntoma de que faltaba un contrato de sincronización.

Caché: una página por cursor es menos cacheable en CDN que `GET /v1/products/{id}`, pero la primera página del listado anónimo sí puede ir a CDN con TTL corto (ADR-012, Capítulo 7). No caches páginas autenticadas de “mis pedidos” en una clave compartida.

### 4xx, 5xx y 409 de negocio en el checkout

El código HTTP dice **quién debe actuar**. Un 4xx: el cliente puede corregir (cuerpo, auth, conflicto de clave). Un 5xx: el servidor o un dependiente falló; el cliente reintenta con la misma `Idempotency-Key` si la operación es un POST de cobro. Un **409** no es “error del servidor”: es un **conflicto de negocio** o de idempotencia. Tratarlo como 500 dispara reintentos ciegos y tickets falsos.

| Situación en checkout | HTTP | `code` de negocio | ¿Reintentar? | Qué ve el comprador |
|-----------------------|------|-------------------|--------------|---------------------|
| Cuerpo sin `cartId` | 400 | `checkout.invalid_body` | No | Formulario incompleto |
| Token caducado | 401 | `auth.unauthenticated` | Tras renovar sesión | Login |
| Carrito de otro comprador | 403 | `checkout.forbidden` | No | No autorizado |
| Pedido inexistente | 404 | `order.not_found` | No | No encontrado |
| Misma `Idempotency-Key`, cuerpo distinto | 409 | `idempotency.conflict` | No | Error de cliente; no segundo cobro |
| Stock insuficiente al reservar | 409 | `stock.insufficient` | No (salvo nueva reserva) | “Ya no hay unidades” |
| Pedido ya cancelado | 409 | `order.not_payable` | No | Estado incompatible |
| Rate limit | 429 | `rate.limited` | Sí, tras `Retry-After` | Espera breve |
| Pasarela 503 / breaker abierto | 503 | `payment.unavailable` | Sí, misma clave, backoff | “No pudimos cobrar; reintenta” |
| Timeout interno no clasificado | 500 | `internal.error` | Con cuidado e idempotencia | Error genérico; soporte mira traza |

```json
{
  "code": "stock.insufficient",
  "message": "No hay unidades suficientes para una o mas lineas.",
  "details": [{ "sku": "SKU-19", "requested": 2, "available": 0 }]
}
```

Un 409 `stock.insufficient` es el invariante del Capítulo 5 traducido a HTTP: el pedido no se vendió de más. Un 503 `payment.unavailable` es el Circuit Breaker: el checkout no inventó “pagado”. Mezclar ambos en un 500 genérico obliga a la SPA a parsear `message`. El *contract test* del laboratorio debe fallar si `POST /v1/orders` devuelve 500 para stock agotado.

La SPA ramifica por `code`, no por el texto. `stock.insufficient` muestra las líneas y ofrece quitar unidades. `payment.unavailable` ofrece reintentar el mismo intento (misma `Idempotency-Key`). `idempotency.conflict` es un bug de cliente: no se reintenta con otro cuerpo bajo la misma clave. Un 409 de negocio **no** abre el Circuit Breaker: el dependiente respondió bien; el invariante rechazó. Un 503 **sí** cuenta como fallo del breaker. Esa distinción evita abrir el circuito porque se agotó un SKU en rebajas.

Idempotencia y códigos: el replay de un POST exitoso devuelve el mismo 201 (o 200) y el mismo cuerpo. El replay mientras el primero sigue en vuelo puede ser 409 `idempotency.in_progress` o esperar, pero se documenta. Un timeout de red **después** de capturar no autoriza a la SPA a crear otro pedido con otra clave: consulta `GET /v1/orders/{id}` o reintenta la misma clave. El Capítulo 5 ya lo dijo para el cobro; aquí es contrato HTTP.

<!-- figura: POST /v1/orders: 4xx, 5xx y 409 -->
```mermaid
flowchart TD
  postOrder[POST v1 orders]
  postOrder --> bodyOk{Cuerpo y auth validos?}
  bodyOk -->|No| err4xx[4xx cliente corrige]
  bodyOk -->|Si| stockOk{Reserva de stock?}
  stockOk -->|Conflicto| err409[409 stock insufficient]
  stockOk -->|Ok| payOk{Pasarela y breaker?}
  payOk -->|Caida| err503[503 payment unavailable]
  payOk -->|Capturado| ok201[201 pedido pagado]
```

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

<!-- figura: Borde con BFF y checkout por gRPC -->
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

El detalle de identidad, mTLS y secretos se profundiza en el [Capítulo 12](capitulo_12.md). Aquí basta: el gateway **aplica** política; no la inventa ad hoc por *endpoint*.

> **Detén y diseña.** ¿El gateway de tu mapa calcula precios o stock? Si la respuesta es sí, esa regla debe bajar al dominio: anótalo como olor para el laboratorio.

### Backend for Frontend (BFF)

Un **BFF** es una API pensada para **un tipo de cliente**. El BFF web agrega listados, sesión y fragmentos de CMS. El BFF móvil recorta payloads y usa *push*. El BFF de partners no existe como “página”: es un producto de API con *scopes* y webhooks.

<!-- figura: BFF por canal hacia el API Gateway -->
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

Combina cuotas con *circuit breaker* y *timeouts* del [Capítulo 5](capitulo_05.md): un partner lento no debe agotar hilos del gateway. El *bulkhead* (aislar pools) evita que el catálogo público se coma el presupuesto del checkout.

## 6. Integración: punto a punto, hub y webhooks

Integrar es decidir **topología** y **tiempo**. Dos servicios que se llaman HTTP en cadena son integración **punto a punto**. Tres partners que publican al mismo *broker* o *event bus* se acercan a un **hub**. Los **webhooks** son HTTP *push* hacia un consumidor que no quieres acoplar a tu bus interno.

### Punto a punto frente a hub

<!-- figura: Integración punto a punto frente a hub -->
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
| Riesgo | “Espagueti” de HTTP | Complejidad del [Capítulo 5](capitulo_05.md) |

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

No uses webhooks como cola interna entre tus propios servicios: perderás orden, *backpressure* y trazas. Para eso está el estilo del [Capítulo 5](capitulo_05.md). Los webhooks son el adaptador hacia **sistemas que no son tuyos**. Recibir esos POST con *burst* irregular es un candidato a runtime por invocación en el [Capítulo 9](capitulo_09.md); el contrato (firma, idempotencia, `eventId`) no cambia.

### Contrato AsyncAPI breve: `order.paid` al vendedor

OpenAPI congela el HTTP síncrono. El webhook al vendedor es un **mensaje**: canal, payload, cabeceras de firma y semántica de reintento. Un extracto **AsyncAPI** hace ese acuerdo tan revisable como el YAML de Orders. No sustituye al bus interno; documenta el adaptador de salida.

```yaml
asyncapi: 3.0.0
info:
  title: Marketplace Vendor Webhooks
  version: 1.1.0
channels:
  vendorOrderPaid:
    address: https://{vendorHost}/hooks/order-paid
    messages:
      orderPaid:
        $ref: "#/components/messages/OrderPaid"
operations:
  sendOrderPaid:
    action: send
    channel:
      $ref: "#/channels/vendorOrderPaid"
    messages:
      - $ref: "#/channels/vendorOrderPaid/messages/orderPaid"
components:
  messages:
    OrderPaid:
      name: order.paid
      headers:
        type: object
        required: [X-Event-Id, X-Signature]
        properties:
          X-Event-Id: { type: string }
          X-Signature: { type: string, description: HMAC del cuerpo }
      payload:
        type: object
        required: [id, type, occurredAt, data]
        properties:
          id: { type: string }
          type: { type: string, const: order.paid }
          occurredAt: { type: string, format: date-time }
          data:
            type: object
            required: [orderId, vendorId, amount]
            properties:
              orderId: { type: string }
              vendorId: { type: string }
              amount:
                type: object
                required: [cents, currency]
                properties:
                  cents: { type: integer }
                  currency: { type: string }
              promisedShipBy: { type: string, format: date }  # v1.1 opcional
```

El vendedor responde 2xx para ack. 5xx o timeout: reintento con backoff, mismo `X-Event-Id`. 4xx persistente (URL muerta, firma rechazada): DLQ de webhooks y aviso al partner, no un bucle eterno. El campo `promisedShipBy` es aditivo (Capítulo 5): un receptor v1 lo ignora. El *contract test* exige `id`, `orderId` y HMAC; un payload sin `X-Event-Id` no sale del worker.

Cabeceras mínimas: `X-Event-Id` (idempotencia en el receptor), `X-Signature` (HMAC del cuerpo crudo, no del JSON re-serializado), `X-Timestamp` si quieres rechazar *replays* viejos. El secreto HMAC vive en el gestor de secretos (Capítulo 8 y 12), no en el YAML del worker. Rotación: dos secretos válidos durante una ventana; el partner verifica contra ambos.

El worker de webhooks es un consumidor más del hecho interno `OrderPaid` (outbox + inbox, Capítulo 5). El AsyncAPI no describe el log interno: describe el POST hacia fuera. Si el vendedor tarda 8 s, el timeout del worker es corto (p. ej. 3 s) y el reintento es asíncrono; checkout ya respondió 201 al comprador. Operación: métrica de entregas 2xx, tamaño de DLQ de hooks, y *replay* por `eventId` desde una herramienta de soporte. Sin esa herramienta, el partner llama por teléfono y alguien reenvía a mano el agregado entero.

<!-- figura: Webhook order.paid al vendedor -->
```mermaid
sequenceDiagram
  autonumber
  participant ordersApi as orders
  participant webhookWorker as worker webhooks
  participant vendorHook as vendor hook
  ordersApi->>webhookWorker: order.paid eventId
  webhookWorker->>vendorHook: POST firmado X-Event-Id
  alt 2xx
    vendorHook-->>webhookWorker: ack
  else 503 o timeout
    vendorHook-->>webhookWorker: reintento mismo eventId
  else 4xx persistente
    vendorHook-->>webhookWorker: DLQ y aviso al partner
  end
```

## 7. Anti-corruption layer hacia el inventario legacy

El [Capítulo 1](capitulo_01.md) sitúa un **inventario legacy** fuera de la tienda: sistema maestro de stock, a menudo un ERP con identificadores, unidades y estados que no coinciden con el dominio del marketplace (“SKU comercial” frente a “material SAP”, “disponible a la venta” frente a “en almacén pero reservado”).

Una **anti-corruption layer (ACL)** es un adaptador que **traduce** modelos y no deja filtrar el lenguaje legacy hacia catálogo, checkout o la SPA. Es el patrón de DDD (Evans) aplicado a integración: el dominio permanece limpio; el legado permanece inevitable.

<!-- figura: ACL hacia el inventario legado -->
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

Sin ACL, cada equipo copia un cliente SOAP, interpreta mal un estado y el checkout vende lo que el almacén no puede servir. Con ACL, hay **una** traducción, *timeouts* y un *circuit breaker* hacia el ERP (patrón del [Capítulo 1](capitulo_01.md) y resiliencia del [Capítulo 5](capitulo_05.md)).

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

El [Capítulo 14](capitulo_14.md) retomará modernizar ese legado; aquí el objetivo es **no contagiar** el modelo nuevo.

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

Este mapa es el entregable del laboratorio: no es un inventario de microservicios ([Capítulo 4](capitulo_04.md)), es un inventario de **contratos**.

## 9. Errores frecuentes en el marketplace

Los contratos del marketplace se rompen de formas repetibles. El síntoma aparece en la SPA, en el partner o en la factura de reintentos; la causa suele estar en el borde, en el código de error o en un payload que cruzó un *bounded context* sin traducir. Esta sección no inventa un estilo nuevo: recoge fallos que el laboratorio debe poder diagnosticar con la tabla, el diagrama y un ejemplo B2C concreto.

| Error | Síntoma | Causa | Corrección |
|-------|---------|-------|------------|
| POST de pedido sin clave | Dos pedidos y dos cobros tras un doble clic o un reintento de red | `POST /v1/orders` trata cada intento como alta nueva | Exigir `Idempotency-Key`; misma clave y mismo cuerpo devuelve el mismo `orderId` |
| Stock agotado como 500 | La SPA reintenta el pago; soporte ve “error interno” | El checkout mapea un conflicto de negocio a fallo de infraestructura | 409 `stock.insufficient`; la SPA no reintenta igual que ante un 503 |
| Gateway con reglas de precio | Cada campaña 11.11 redespliega el perímetro; BFF y checkout discrepan | Descuentos y envío gratis viven en el API Gateway | Precios en catálogo y checkout; el gateway autentica, enruta y limita |
| Webhook con el agregado entero | El vendedor parsea campos internos; un cambio de `Order` rompe partners | El worker publica el modelo de persistencia, no un evento de integración | Payload mínimo `order.paid` + AsyncAPI; `eventId` y HMAC |
| Offset en el feed vivo | Páginas duplicadas o huecos cuando entran pedidos nuevos | `GET /v1/orders` del comprador usa `page=3` sobre un conjunto que cambia | Cursor opaco y `limit` máximo; offset solo en backoffice con rango de fechas |
| SPA habla con el ERP | La ficha muestra códigos SAP; un timeout SOAP bloquea el clic | No hay ACL; el cliente conoce el legado | ACL única; la SPA ve `availableForSale`; HIS o ERP quedan detrás |

<!-- figura: Error: SPA acoplada a varios servicios -->
```mermaid
flowchart LR
  spa[SPA comprador]
  gw[API Gateway]
  checkoutApi[Checkout]
  ordersApi[Orders]
  vendorHook[Vendor webhook]
  aclStock[ACL inventario]
  erpLegacy[ERP legado]
  spa --> gw --> checkoutApi
  checkoutApi --> aclStock --> erpLegacy
  checkoutApi --> ordersApi
  ordersApi --> vendorHook
  spa -.->|sin ACL| erpLegacy
```

La flecha punteada es el atajo que hay que rechazar en revisión: el canal del comprador no conoce el maestro de stock. El camino sólido pasa por checkout, ACL y un webhook mínimo hacia el vendedor.

> **Detén y diseña.** Elige un error de la tabla que ya hayas visto en un marketplace o en un laboratorio. Escribe el síntoma que vería el comprador, el código HTTP que debería salir y quién es dueño de la corrección (gateway, checkout, ACL o worker de webhooks). Si tu frase culpa a “la red” sin nombrar el contrato, reescríbela.

### Doble cobro por reintento de `POST /v1/orders`

Una compradora pulsa **Pagar** en el móvil. El BFF envía `POST /v1/orders` con el carrito de 79,90 EUR. La red del operador corta la respuesta: el pedido ya existe en checkout, pero la app solo ve un timeout. El usuario reintenta. Sin `Idempotency-Key`, el segundo POST crea `ord-8842` además de `ord-8841`, reserva stock dos veces y dispara dos autorizaciones en la pasarela.

El contrato correcto trata la clave como parte del recurso de creación. El cliente genera una clave estable por intento de compra (por ejemplo el identificador del carrito más un nonce de sesión). Checkout guarda la clave, el hash del cuerpo y el `orderId` resultante. El segundo POST con la misma clave y el mismo cuerpo responde 200 con `ord-8841`. Si la clave se reutiliza con otro importe, responde 409 `idempotency.conflict`: no es un 500 y no se cobra “por si acaso”.

La pasarela exige la misma disciplina. El adaptador de pagos envía su propia clave de autorización ligada al `orderId`. Un webhook `payment.succeeded` duplicado no vuelve a marcar el pedido: el inbox del [Capítulo 5](capitulo_05.md) ya vio ese `eventId`. El mapa de APIs del laboratorio debe mostrar las dos claves: la del POST del comprador y la del cobro.

### 409 de negocio frente a 503 de dependiente

En el 11.11 el SKU `sku-2044` llega a cero unidades reservables. Un comprador confirma el carrito. Si checkout responde 500, la SPA interpreta un fallo transitorio y reintenta cada dos segundos. Cada reintento golpea la ACL y el ERP. El síntoma en métricas es un pico de 5xx y de latencia de inventario; el síntoma de negocio es stock fantasma y colas de soporte.

La tabla de códigos separa causas. Stock insuficiente, hueco de envío ya tomado o clave de idempotencia en conflicto son **409** con un `code` estable. Pasarela en *circuit breaker*, ERP fuera de timeout o PostgreSQL no disponible son **503** con `Retry-After` cuando aplique. Un 400 cubre el JSON inválido. Un 429 cubre la cuota del gateway. El *contract test* del laboratorio falla si stock 0 sale como 500 o si la pasarela caída sale como 409: el cliente no puede adivinar si debe corregir el carrito o esperar.

La SPA muestra mensajes distintos. En 409 `stock.insufficient` pide quitar la línea. En 503 `payment.unavailable` ofrece reintentar más tarde y no vacía el carrito. Esa UX es parte del contrato, no un detalle de *frontend*.

### Partner que recibe el `Order` interno

Un vendedor mediano integra el marketplace para enterarse de pedidos pagados. El primer *sprint* “funciona”: el worker hace POST del JSON completo de `orders`, con `internalWarehouseCode`, `fraudScore` y el snapshot de la pasarela. Tres meses después catálogo añade `promisedShipBy` y renombra un campo de línea. El partner rompe en producción. El equipo de pedidos descubre que hay catorce conectores distintos, cada uno con un *fork* del agregado.

El arreglo es productizar el borde. El webhook `order.paid` lleva `eventId`, `orderId`, `vendorId`, importe y, en v1.1, `promisedShipBy` opcional. El AsyncAPI de la sección 6 congela canal, firma y payload. El partner responde 2xx; 5xx dispara reintento con el mismo `X-Event-Id`; 4xx persistente va a DLQ. Si una cadena grande no puede cumplir el contrato público, se aísla **su** ACL, no se ensucia el núcleo de pedidos. El sandbox usa la misma semántica con otros datos, para que el *contract test* del vendedor corra antes del *go-live*.

El mismo criterio aplica a la pasarela: el marketplace no almacena PAN; consume *intents* y webhooks firmados. Un BFF que reenvía el cuerpo crudo de Stripe o Adyen a la SPA acopla el canal a un proveedor y filtra datos que el comprador no necesita.

## Resumen del capítulo

1. Una API es un **contrato** con consumidores, semántica de fallo y pruebas; no un listado de URLs.
2. **REST**, **GraphQL** y **gRPC** conviven: públicos y caché frente a agregación de BFF frente a RPC interno.
3. POST de pedido y pago exigen **idempotencia**; los errores de negocio son parte del contrato. Cursor para feeds vivos; offset solo donde el salto de página importa. 409 de stock o de clave no es un 500.
4. Versionar es política de **compatibilidad** y deprecación, no solo `/v2`.
5. El **API Gateway** aplica TLS, identidad, cuotas y enrutado; el **BFF** adapta a un canal.
6. **Punto a punto** encaja en pocos enlaces síncronos; el **hub** de eventos desacopla muchos consumidores.
7. Los **webhooks** hablan con sistemas ajenos; no sustituyen el bus interno del [Capítulo 5](capitulo_05.md). Un extracto **AsyncAPI** congela canal, firma, `eventId` y payload de `order.paid`.
8. La **ACL** traduce el inventario legacy y evita que SAP/ERP dicte el lenguaje del marketplace.
9. Pasarela y vendedores son **productos de integración**: *scopes*, firmas, sandbox y SLAs.
10. El mapa de APIs conecta vistas C4 ([Capítulo 1](capitulo_01.md)) con operación y seguridad ([Capítulo 12](capitulo_12.md)).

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
11. ¿Cuándo usarías cursor y cuándo offset en `GET /v1/orders` del comprador frente al backoffice de soporte?
12. Stock agotado al reservar y pasarela en 503: ¿qué HTTP y qué `code` devuelves, y cuál de los dos reintenta la SPA?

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

7. **Paginación, errores y AsyncAPI**  
   Declara cursor u offset en un listado público y el techo de `limit`. Copia o adapta la tabla de códigos del checkout (al menos 400, 409 de negocio, 429, 503). Si el flujo del paso 5 es el webhook al vendedor, entrega el extracto AsyncAPI de `order.paid` (canal, firma, payload, campo opcional v1.1).

### Criterios de autoevaluación

- [ ] Ningún contrato público comparte el modelo interno del ERP.
- [ ] Hay al menos una clave de idempotencia en un POST de efecto de negocio.
- [ ] El gateway no calcula precios ni stock.
- [ ] Los webhooks de partner tienen identificador de evento y estrategia ante duplicados.
- [ ] La mini-ADR nombra un trade-off (latencia percibida vs acoplamiento, o similar).
- [ ] El contract test nombra productor, consumidor y al menos un fallo incompatible.
- [ ] El listado público declara cursor u offset y un `limit` máximo.
- [ ] Stock agotado no sale como 500; la pasarela caída no sale como 409 de negocio.
- [ ] El webhook `order.paid` tiene AsyncAPI o equivalente: `eventId`, firma y payload mínimo.
- [ ] El gateway no calcula precios; un GraphQL público, si existe, declara profundidad máxima.

Entrega sugerida: `imagenes/lab06-mapa-apis.md` con la tabla, un diagrama Mermaid (puedes partir de la figura 5.1) y la mini-ADR.

### Ejemplo A — Marketplace B2C (referencia)

**Consumidores**: comprador (SPA), vendedor (API + webhook), pasarela (SDK + webhook), ERP de stock (SOAP detrás de ACL).

**Contratos**: `Catalog Public` REST `/v1`; `BFF Web` GraphQL; `Checkout` REST síncrono a pasarela; `Vendor API` REST `/v1`; eventos internos `order.paid` hacia notificaciones ([Capítulo 5](capitulo_05.md)).

**Rate limiting**: 120 GET/min por IP en catálogo; 10 POST/s por usuario en checkout; 5 000 PUT/h por API key en ofertas.

**ACL**: `offerId` mapea a material SAP; `availableForSale` proyectado desde tres estados de almacén; no se expone el centro logístico interno en la SPA.

**Mini-ADR**: *Contexto*: el vendedor necesita saber el pedido pagado en menos de un minuto. *Decisión*: webhook `order.paid` firmado, reintentos 3 veces, idempotencia por `eventId`. *Alternativa descartada*: el vendedor hace *polling* cada 5 s (tumba Orders API). *Consecuencias*: eventual consistency; hay que operar DLQ de webhooks. *Estado*: aceptada.

**Contract test (extracto):** productor = Orders; consumidor = worker de webhooks al vendedor. Falla el build si `eventId` o `orderId` faltan, si `amount.currency` no es ISO-4217, o si un segundo POST con la misma `Idempotency-Key` no es 200 con el mismo cuerpo.

**Paginación y errores (extracto):** `GET /v1/orders` del comprador usa cursor y `limit` máximo 50. Soporte puede usar offset en un rango de fechas acotado. `POST /v1/orders` con stock 0 → 409 `stock.insufficient`. Pasarela en breaker → 503 `payment.unavailable`. Misma clave y otro cuerpo → 409 `idempotency.conflict`.

**AsyncAPI:** el YAML de la sección 6; v1.1 añade `promisedShipBy` opcional. El vendedor v1 ignora el campo.

### Ejemplo B — Telemedicina (citas, BFF móvil, ACL hacia HIS)

El dominio: una red de clínicas ofrece **teleconsulta**. Actores: paciente (app), médico, pasarela de copago, **HIS** hospitalario (historia clínica, maestro de agendas). Los artefactos son los mismos: consumidores, mapa, gateway/BFF, ACL, ADR, *contract test*.

**Consumidores:** app del paciente, portal del médico, HIS (sistema), pasarela (webhook de copago), laboratorio externo (resultados).

**Mapa (extracto):**

| API | Audiencia | Estilo | Versión | Integración |
|-----|-----------|--------|---------|-------------|
| Appointments | BFF, interno | REST | `/v1` | Huecos, reserva, cancelación |
| BFF móvil | App paciente | REST recortado | acoplado a la app | Agrega cita + copago + sala |
| HIS ACL | Interno | REST hacia dentro | interno | Traduce `slotId` HIS <-> hueco propio |
| Copago | App + webhook | REST + webhook | `/v1` | Pasarela; no PAN |
| Clinical notes | Portal médico | REST | interno | No sale por el BFF del paciente |

**BFF móvil:** la app no llama al HIS ni arma tres round-trips. El BFF pide huecos al API de citas, estado de copago y URL de sala. Payload corto, *push* de “el médico entra”. GraphQL, si se usa, vive **en el BFF**, con profundidad máxima 4 y coste por query.

**ACL hacia HIS:** `availableSlots` se proyecta desde la agenda HIS; `reserve` traduce a un bloqueo HIS con timeout y breaker. El BFF **no** ve el identificador interno de episodio ni el código de prestación crudo. Un 409 `slot.taken` es conflicto de negocio; un HIS caído es 503 `his.unavailable`.

**Rate limiting:** 60 GET/min por paciente en huecos; 5 POST/min de reserva; 1 000 callbacks/h de la pasarela.

**Mini-ADR:** *Contexto:* el paciente reserva desde el móvil; el HIS es maestro de agenda y a menudo lento. *Decisión:* BFF móvil + ACL; reserva síncrona con timeout 2 s; 503 si el HIS no responde (no confirmar cita a ciegas). *Alternativa descartada:* la app llama al HIS con el modelo HL7. *Consecuencias:* una traducción; degradación visible. *Estado:* aceptada.

**Contract test:** productor = Appointments; consumidor = BFF móvil. Falla si `slotId` falta, si un hueco ocupado no es 409 `slot.taken`, o si el BFF recibe un campo `hisEpisodeId`.

**Reserva idempotente (extracto YAML del contrato de citas):**

```yaml
# appointments-v1: POST /v1/appointments
operationId: createAppointment
headers:
  Idempotency-Key:
    required: true
    description: estable por intento de reserva del paciente
request:
  required: [slotId, patientId, copayIntentId]
  properties:
    slotId: { type: string }
    patientId: { type: string }
    copayIntentId: { type: string }
responses:
  "201":
    body: { appointmentId: string, status: reserved, startsAt: date-time }
  "200":
    description: replay de la misma clave y el mismo cuerpo
  "409":
    codes: [slot.taken, idempotency.conflict, copay.required]
  "503":
    codes: [his.unavailable, copay.unavailable]
webhook:
  event: appointment.confirmed
  headers: [X-Event-Id, X-Signature]
  payloadMin: [eventId, appointmentId, patientId, startsAt]
```

La app genera la clave al pulsar **Reservar**. Si el HIS tarda y el móvil reintenta, el segundo POST no bloquea un segundo hueco. Un `slot.taken` pide elegir otra hora; un `his.unavailable` pide esperar, sin confirmar la cita a ciegas. El webhook `appointment.confirmed` no incluye `hisEpisodeId` ni el código de prestación: el BFF del paciente no es el portal clínico. El laboratorio de telemedicina se considera incompleto si la reserva puede duplicarse o si el HIS aparece en el payload de la app.

### Ejemplo C — Anti-ejemplo: gateway que calcula precios y GraphQL público sin profundidad

**Qué no entregar:** un API Gateway con reglas “si campaña 11.11 entonces −15 %” y “envío gratis si el carrito supera 40 EUR”; un único `/graphql` público donde la SPA, el partner y el backoffice lanzan queries anidadas `orders { lines { listing { seller { offers { … } } } } }` sin `maxDepth` ni coste; errores siempre 500 con `message: "error"`; listados sin `limit`; webhook al vendedor = POST del agregado `Order` entero.

**Por qué falla:** el precio vive en el borde: cada campaña redespliega el perímetro y el BFF miente distinto que checkout. El GraphQL público sin profundidad es un *denial of wallet* y un bypass de autorización por campo. Un 500 en stock agotado dispara reintentos. El partner parsea el modelo interno. El HIS, si aparece, se filtra a la app.

**Cómo corregirlo:**

1. Precios y stock en dominio (catálogo, checkout); el gateway autentica, enruta y limita.
2. GraphQL, si existe, en el BFF, con profundidad máxima, coste y autorización por campo. Partners: REST `/v1` versionado.
3. Tabla de códigos: 409 de negocio, 503 de dependiente, 429 de cuota.
4. Cursor + `limit` en listados públicos.
5. Webhook `order.paid` mínimo + AsyncAPI; ACL delante del HIS o del ERP.
6. Mini-ADR que descarte “el gateway orquesta el checkout”.

Si el entregable es “un GraphQL para todos y el gateway pone las promos”, el laboratorio no está hecho.

## Glosario

| Término | Definición breve |
|---------|------------------|
| **ACL (anti-corruption layer)** | Adaptador que traduce un modelo legado o externo para no contaminar el dominio. |
| **API Gateway** | Componente de borde que aplica TLS, identidad, enrutado y cuotas. |
| **AsyncAPI** | Especificación descriptiva de APIs orientadas a mensajes (canales, payloads, operaciones). |
| **Cursor (paginación)** | Marca opaca que el cliente reenvía para pedir la página siguiente sin offset numérico. |
| **BFF** | Backend for Frontend: API ajustada a un canal (web, móvil, partner). |
| **Contrato de API** | Acuerdo sobre operaciones, datos, errores y semántica temporal entre consumidor y proveedor. |
| **Contract test** | Prueba que verifica que proveedor y consumidor respetan el mismo esquema. |
| **Compatibilidad hacia atrás** | Capacidad de evolucionar el contrato sin romper clientes existentes. |
| **Deprecación** | Periodo anunciado en el que una versión o campo sigue vivo pero no se recomienda. |
| **gRPC** | RPC binario sobre HTTP/2 con Protocol Buffers. |
| **GraphQL** | Lenguaje de consulta sobre un esquema de tipos, típico en agregación de BFF. |
| **Hub de integración** | Topología donde productores y consumidores se desacoplan vía broker o bus. |
| **Idempotencia** | Repetir la misma operación no cambia el resultado de negocio. |
| **Offset (paginación)** | Salto numérico (`page`/`offset`) para listados; frágil si el conjunto cambia entre páginas. |
| **OpenAPI** | Especificación descriptiva de APIs HTTP (rutas, esquemas, respuestas). |
| **409 de negocio** | Conflicto de estado o de idempotencia; el cliente no reintenta igual que ante un 503. |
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

**Anterior:** [Capítulo 5](capitulo_05.md) — Arquitecturas orientadas a eventos y sistemas distribuidos

**Siguiente:** [Capítulo 7](capitulo_07.md) — Arquitectura de datos, persistencia y consistencia
