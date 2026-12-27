---
chapter: 5
part: estilos_y_patrones
status: complete
---

# Cap. 5: Arquitecturas orientadas a eventos y sistemas distribuidos

## Objetivos de aprendizaje

Al terminar este capítulo deberías poder:

- Elegir **síncrono o asíncrono** con un escenario de calidad (latencia percibida, acoplamiento temporal, degradación), no por moda.
- Distinguir **comando, evento de dominio, evento de integración y notificación**, y elegir **pub/sub** frente a **log** según retención y replay.
- Explicar **consistencia eventual**, CAP y PACELC en lenguaje de producto (stock, cobro, pedido) sin teoremas de pizarra.
- Diseñar consumidores **idempotentes**, políticas de **orden** y claves de duplicado.
- Versionar un evento de integración con **compatibilidad aditiva** y consumidores que ignoran campos desconocidos.
- Aplicar **outbox**, **inbox**, **saga** (orquestación o coreografía) y **compensación**, y retomar el **Circuit Breaker** del Capítulo 1 en llamadas remotas.
- Operar **fallos parciales**: timeouts, reintentos con backoff, mensajes venenosos y **DLQ**, sobre el checkout del marketplace B2C.

## 1. Síncrono y asíncrono no son morales

Una llamada **síncrona** espera una respuesta en el mismo hilo de la petición del usuario (o del worker). Una interacción **asíncrona** publica un hecho o un comando y sigue; el resultado llega después, por otro canal o por un estado que el cliente consulta. Ninguna es “más moderna”. El Capítulo 4 te dejó un monolito modular o un recorte de pagos: **el conector** entre esas piezas es lo que este capítulo diseña.

En el marketplace B2C del Capítulo 1 el comprador pulsa “Pagar”. Tres preguntas distintas:

| Pregunta | Síncrono encaja si… | Asíncrono encaja si… |
|----------|---------------------|----------------------|
| ¿El usuario necesita la respuesta ahora? | “¿Cobré o no?” | “¿Salió el correo de confirmación?” |
| ¿El otro sistema puede estar caído? | Debes fallar o degradar en la misma petición | Puedes diferir (envío, ranking, comisión) |
| ¿Acoplamiento temporal? | Checkout no puede continuar sin stock reservado | Catálogo no debe bloquearse porque el worker de mails esté lento |

<!-- figura: Checkout síncrono con la pasarela -->
```mermaid
sequenceDiagram
  autonumber
  participant C as Comprador
  participant Api as API checkout
  participant Pay as Pasarela
  participant Q as Cola o log
  participant Mail as Worker correo
  rect rgb(214, 228, 240)
    Note over C,Pay: cobro sincrono
    C->>Api: confirmar pedido
    activate Api
    Api->>Pay: cobro sincrono
    activate Pay
    Pay-->>Api: autorizado
    deactivate Pay
    Api-->>C: pedido pagado
  end
  rect rgb(232, 238, 244)
    Note over Api,Mail: notificacion asincrona
    Api->>Q: OrderPaid
    deactivate Api
    Q->>Mail: OrderPaid
    activate Mail
    Mail-->>Q: ack
    deactivate Mail
  end
```

El cobro es síncrono porque el escenario de calidad es “el comprador se va con un sí o un no en menos de N segundos”. El correo es asíncrono porque un SMTP caído no debe deshacer el cobro. Mezclar los dos en un solo `await sendEmail()` dentro de `placeOrder` es el acoplamiento que el Capítulo 4 ya señaló.

### Acoplamiento temporal y espacial

Hohpe y Woolf (EIP) distinguen **espacio** (¿conozco al otro extremo?) y **tiempo** (¿debe estar vivo ahora?). HTTP a un servicio de envíos acopla ambas. Un evento `OrderPaid` en un log desacopla tiempo (envíos puede ir atrasado) y, si el contrato es el esquema del evento, también espacio (catálogo no conoce la URL de envíos). El Capítulo 6 profundiza contratos de API; aquí importa que **el evento es un contrato**, no un log de depuración.

### Anti-patrón: asíncrono para esconder latencia mala

Meter en una cola una reserva de stock que el comprador necesita ver confirmada no hace el sistema más resiliente: hace la UI mentirosa. Si el invariante es “no vender de más”, o reservas de forma síncrona (módulo o servicio de inventario) o diseñas una compensación visible (“te avisaremos si no hay stock”) con política de negocio explícita. Lo asíncrono no borra invariantes; los **aplaza**.

## 2. Tipos de mensaje, pub/sub y log

Llamar “evento” a todo produce sagas accidentales. Cuatro tipos, con nombres en inglés en el cable y explicación en español:

| Tipo | Intención | Ejemplo en el marketplace | Quién lo consume |
|------|-----------|---------------------------|------------------|
| **Command** | “Haz esto”; hay un destinatario esperado | `ChargePayment`, `ReserveStock` | Un dueño (pagos, adaptador de inventario) |
| **Domain event** | “Esto ocurrió” dentro de un módulo | `OrderPlaced` en checkout | El propio módulo y, a veces, integraciones |
| **Integration event** | Hecho **estable** para otros contextos | `OrderPaid` con `orderId`, `amount`, `sellerId` | Envíos, comisiones, notificaciones |
| **Notification** | “Pasa algo; ve a mirar el detalle” | `OrderPaidNotice` con solo `orderId` | Quien luego llama a la API de pedidos |

Los eventos de integración se versionan como una API (Capítulo 6). Si publicas el agregado entero de pedidos, has acoplado el esquema interno al mundo. Prefiere un payload **mínimo y estable**.

```yaml
# Contrato de integracion (ejemplo)
type: OrderPaid
version: 1
occurredAt: "2026-11-11T15:04:05Z"
idempotencyKey: "order_8891_paid"
data:
  orderId: "8891"
  buyerId: "b-17"
  amount:
    cents: 4590
    currency: "EUR"
  sellerIds: ["s-4", "s-9"]
```

### Versionado de eventos: aditivo, rename y unknown

Un evento de integración vive más que el despliegue que lo publicó. Checkout, envíos, comisiones y el proyector de “mis pedidos” (Capítulo 7) no suben de versión el mismo minuto. El contrato tiene que sobrevivir a esa ventana: productor nuevo con consumidor viejo, y productor viejo con consumidor nuevo.

**Compatibilidad aditiva.** Añadir un campo **opcional** es el cambio barato. `promisedShipBy` en `OrderPaid` v1.1 no obliga a envíos v1 a leerlo. El consumidor viejo ignora lo que no conoce y sigue creando el manifiesto. El consumidor nuevo, si el campo falta (mensaje v1 aún en el log), aplica un valor por defecto de negocio o deja la fecha vacía. Esa es la misma regla que el Capítulo 6 pide a los clientes REST: **ignorar unknown**.

**Campo opcional frente a rename.** Renombrar `amount` a `total` rompe a todo consumidor que aún lee `amount`. El productor, durante una ventana, publica **los dos** campos (expand). Cuando las métricas de consumo muestran que nadie lee `amount`, se retira (contract). Quitar o renombrar en el mismo *release* es un corte de integración, no un “limpieza de YAML”.

**Consumidor que ignora unknown.** El deserializador no debe fallar porque llegó `promisedShipBy`. Un `additionalProperties: false` en el consumidor convierte cada campo aditivo en un incidente. El *contract test* del Capítulo 6 debe incluir un payload v1.1 contra el consumidor v1 y exigir que el efecto de negocio (manifiesto, comisión) ocurra igual.

```yaml
# OrderPaid v1 (publicado hoy)
type: OrderPaid
version: 1
eventId: "evt_7f3a"
occurredAt: "2026-11-11T15:04:05Z"
idempotencyKey: "order_8891_paid"
data:
  orderId: "8891"
  buyerId: "b-17"
  amount:
    cents: 4590
    currency: "EUR"
  sellerIds: ["s-4", "s-9"]
```

```yaml
# OrderPaid v1.1 (aditivo: campo opcional; v1 sigue valido)
type: OrderPaid
version: 1.1
eventId: "evt_7f3a"
occurredAt: "2026-11-11T15:04:05Z"
idempotencyKey: "order_8891_paid"
data:
  orderId: "8891"
  buyerId: "b-17"
  amount:
    cents: 4590
    currency: "EUR"
  sellerIds: ["s-4", "s-9"]
  promisedShipBy: "2026-11-14"   # opcional; consumidores v1 lo ignoran
```

| Cambio | ¿Compatible? | Qué hace el consumidor v1 | Qué documentas |
|--------|--------------|---------------------------|----------------|
| Añadir `promisedShipBy` opcional | Sí, si ignora unknown | Crea el envío; no usa la fecha | Changelog v1.1; campo no obligatorio |
| Añadir valor de enum `channel: APP` | A veces | Si el enum es cerrado, puede ir a DLQ | Periodo en el que el valor nuevo no es obligatorio para actuar |
| Renombrar `amount` → `total` | No, salvo dual-write | No encuentra el importe | Expand: publicar ambos; contract después |
| Quitar `sellerIds` | No | Comisión y envío multi-vendedor se rompen | Nueva versión mayor o no quitar |
| Meter el agregado `Order` entero | Acopla el esquema interno | Cualquier ALTER de checkout es un *breaking change* | Payload mínimo (sección 2) |

<!-- figura: Versionado aditivo de OrderPaid -->
```mermaid
flowchart LR
  prodV11[Productor OrderPaid v1.1]
  logPaid[Log OrderPaid]
  consV1[Consumidor envios v1]
  consV11[Consumidor comisiones v1.1]
  prodV11 --> logPaid
  logPaid --> consV1
  logPaid --> consV11
  consV1 -->|ignora promisedShipBy| shipOk[Manifiesto creado]
  consV11 -->|lee promisedShipBy| commOk[Comision con fecha]
```

El recorte del Capítulo 4 convierte este YAML en frontera de despliegue. Mientras checkout y envíos viven en el mismo proceso, un rename se recompila. Tras extraer pagos, `OrderPaid` es el lenguaje publicado: versionarlo mal obliga a coordinar tres *releases*. El Capítulo 7 proyecta lecturas a partir de estos hechos; un payload gordo o un rename silencioso deja el índice y “mis pedidos” a merced del esquema interno de checkout.

Una versión mayor (`OrderPaid` v2) se justifica cuando el hecho de negocio cambia (por ejemplo, *split payment* con importes por vendedor), no cuando un campo se llama distinto. Durante la coexistencia, publicas v1 y v2 o mantienes v1 aditivo. El log retiene mensajes viejos: un consumidor que hace replay (sección 2) debe seguir entendiendo v1 aunque el productor ya emita v1.1.

El sobre también se versiona. `eventId` identifica **esta** emisión; `idempotencyKey` identifica el **hecho de negocio** (`order_8891_paid`). Si el publicador de outbox reenvía, el `eventId` puede repetirse o ser nuevo según implementación: el inbox debe documentar cuál usa como PK. Lo estable para el consumidor es no crear dos manifiestos del mismo pedido pagado. Cambia `cents` de entero a texto y has publicado un incompatible disfrazado de “el JSON sigue parseando”. El tipo forma parte del contrato, igual que en OpenAPI (Capítulo 6).

Operación mínima: métrica de consumidores por `version`, alerta si aparece un `type` desconocido, y un *contract test* que alimente al consumidor v1 con el fixture v1.1. Sin esa prueba, el primer campo opcional se descubre en el 11.11, cuando checkout ya desplegó y envíos aún no.

### Pub/sub: fan-out, poca memoria

En **publicación/suscripción** un broker entrega el mensaje a los suscriptores vivos (o con colas por suscriptor, según el producto). Encaja con notificaciones, invalidación de caché, “el vendedor acaba de publicar”. La retención suele ser corta. Si el worker de envíos estuvo apagado tres días, **no esperes replay completo** salvo que el producto lo ofrezca con colas durables.

### Log: append-only, offset, replay

Un **log** (el modelo de Kafka y similares) persiste la secuencia. Cada consumidor guarda un **offset**. Puedes reconstruir una proyección de “pedidos pagados por vendedor” desde cero. Encaja con integraciones que deben **ponerse al día**, auditorías y varios consumidores independientes del mismo hecho `OrderPaid`.

![Figura 4.1 — Pub/sub entrega en fan-out con poca retencion; el log guarda la secuencia y cada consumidor avanza su offset.](imagenes/fig04_pubsub_vs_log.svg)

| Criterio | Pub/sub (colas / topics volatiles) | Log de eventos |
|----------|------------------------------------|----------------|
| Retención | Horas o hasta ack | Días a compactación por clave |
| Replay | Limitado; a menudo reinyectar a mano | Natural (mover offset) |
| Orden | Por cola o no hay | Por partición / clave |
| Fan-out | Fácil (N colas o N suscripciones) | Grupos de consumidores |
| Uso típico en el marketplace | Correos, webhooks de “aviso” | `OrderPaid` para envíos, comisiones, analítica |

No necesitas un log el día uno del monolito modular. Un outbox a una cola durable ya desacopla SMTP. El log aparece cuando **varios consumidores** deben leer la misma historia y **reconstruir** estado. Elegir Kafka “por si acaso” es el YAGNI del Capítulo 1 aplicado a infraestructura.

<!-- figura: Elegir cola pub/sub o log -->
```mermaid
flowchart TD
  q{Varios consumidores deben reconstruir la misma historia?}
  q -->|No: un aviso, un mail| pub[Cola o pub/sub durable]
  q -->|Si: envios + comisiones + analitica de OrderPaid| log[Log con offset]
  pub --> yagni[Outbox a una cola basta en el monolito modular]
  log --> replay[Replay y grupos de consumidores]
```

### Event sourcing no es obligatorio

**Event sourcing** guarda el estado como secuencia de hechos del agregado. Es un patrón de **persistencia**, no un sinónimo de “arquitectura orientada a eventos”. Puedes emitir `OrderPaid` desde un modelo CRUD en PostgreSQL (outbox) sin event sourcing. Introducir sourcing en checkout el mismo trimestre del recorte de pagos (Capítulo 4) suele ser dos migraciones a la vez. Este cuaderno no lo exige.

## 3. Consistencia, CAP y PACELC en el mostrador

El comprador cree que hay una sola verdad: “pagué, el pedido existe, el stock bajó, el vendedor se enteró”. En un proceso con una transacción (monolito clásico, Capítulo 4) casi es cierto. En distribución, **cada dueño de datos** confirma lo suyo. El sistema es correcto si las **inconsistencias transitorias** están acotadas y son observables.

### CAP, sin teatro

Brewer: en un particionado de red, un sistema de datos elige **consistencia** (todos ven lo mismo) o **disponibilidad** (sigo aceptando escrituras). No eliges CAP en un slide; eliges qué hace checkout si **no habla** con el adaptador de inventario:

- **Priorizar consistencia:** rechaza el pedido (“no pude reservar”). El comprador espera. No vendes de más.
- **Priorizar disponibilidad:** acepta el pedido y reconcilias después (compensación, cola de “stock pendiente”). Puedes vender de más o cancelar.

Ninguna es gratis. Documenta la elección en una mini-ADR (Capítulo 2) ligada a un escenario: “en partición con el legado, no vendemos; error explícito al comprador”.

### PACELC, el resto del tiempo

Abadi: si hay **Partición**, ¿A o C? **Else** (sin partición), ¿**Latencia** o **Consistencia**? Incluso con la red sana, replicar el catálogo a una caché o a un índice de búsqueda es elegir **L**: el precio en listado puede ir 60 s atrasado (la ADR de caché del Capítulo 1). El cobro, en cambio, elige **C** respecto a la pasarela: no prometes “pagado” con un saldo sucio.

| Flujo | Sin partición | Con partición hacia un dependiente |
|-------|---------------|-------------------------------------|
| Listado / búsqueda | Acepta staleness (L) | Sirve caché o réplica; no tumba el sitio |
| Checkout vs pasarela | Espera respuesta (C percibida) | Falla o reintenta acotado; no inventes “pagado” |
| Checkout vs inventario legado | Reserva síncrona si el SLA lo permite | Política de negocio: rechazar o pedido condicional |
| Envíos tras `OrderPaid` | Eventual: el manifiesto tarda segundos | El log retiene; envíos se pone al día |

### El pedido como máquina de estados, no como fila mágica

<!-- figura: Máquina de estados del pedido -->
```mermaid
stateDiagram-v2
  direction LR
  [*] --> PendienteCobro
  PendienteCobro --> Pagado: PaymentCaptured
  PendienteCobro --> Cancelado: cobro rechazado o timeout
  Pagado --> EnPreparacion: StockCommitted
  Pagado --> ReembolsoPendiente: stock insuficiente
  EnPreparacion --> Enviado: ShipmentDispatched
  ReembolsoPendiente --> Cancelado: refund OK
```

Cada transición la **dueña** un módulo o servicio. Pagos no pone `Enviado`. Envíos no pone `Pagado`. La consistencia del producto es la **composición** de esas máquinas, no un `UPDATE` global.

## 4. Idempotencia, duplicados y orden

En sistemas distribuidos el contrato de entrega más común es **al menos una vez**: el broker reentrega si no hubo ack, el cliente reintenta si hubo timeout, el comprador pulsa dos veces. “Exactamente una vez” de punta a punta es marketing o un recorte muy estrecho (una cola, un consumidor, un almacén). Diseña como si **todo llegara dos veces**.

### Idempotencia

Una operación es **idempotente** si aplicarla N veces deja el mismo estado que una. `chargeOrder` con `idempotencyKey` estable (`order_8891_paid`) debe devolver el mismo `ChargeResult` la segunda vez, no un segundo cargo. La pasarela suele ofrecer la misma semántica; tu tabla `payment_attempts` debe respetarla **antes** de llamar.

```typescript
async function chargeOrder(cmd: ChargeCommand, store: PaymentStore, gateway: PaymentGateway) {
  const existing = await store.findByKey(cmd.idempotencyKey);
  if (existing) return existing.result; // no segundo cobro

  const result = await gateway.charge(cmd);
  await store.save({ key: cmd.idempotencyKey, result });
  return result;
}
```

Los consumidores de `OrderPaid` también: insertar un `shipment` con clave `orderId` (unique) o guardar `processed_events`. Sin eso, dos entregas = dos manifiestos de envío.

```sql
-- Consumidor de envíos: la segunda entrega del mismo orderId no crea otro manifiesto
INSERT INTO shipments (order_id, status)
VALUES ('8891', 'scheduled')
ON CONFLICT (order_id) DO NOTHING;

-- Tabla de procesados si el efecto no tiene unique natural
INSERT INTO processed_events (idempotency_key, consumer)
VALUES ('order_8891_paid', 'shipping')
ON CONFLICT (idempotency_key, consumer) DO NOTHING;
```

### Orden: global es un mito útil

Orden **total** de todos los eventos del marketplace no escala y casi nunca se necesita. Orden **por clave** sí: los eventos de un `orderId` en la misma partición llegan en orden de append. Los de dos pedidos distintos pueden intercalarse. No diseñes un consumidor que asuma “todos los `ListingUpdated` del mundo en orden de reloj de pared”.

Si envíos recibe `OrderPaid` antes que un hipotético `FraudCleared` y ambos importan, o bien **unificas** el hecho (`OrderReadyToShip`) o bien el consumidor es una máquina de estados que **espera** (y tiene timeout). Reordenar en el consumidor con buffers infinitos es un sistema nuevo, peor.

### Relojes y “quién ganó”

No compares `updated_at` de dos bases para resolver conflictos de stock. Usa versiones de agregado, timestamps del log, o “el dueño gana” (el legado de inventario es maestro; tu `stock_snapshots` es caché). El Capítulo 4 ya prohibió dos escritores; este capítulo prohíbe **arbitraje por reloj local**.

## 5. Outbox, saga y compensación

Tres patrones que aparecen juntos en el checkout. No son adornos: son la respuesta a “ya no hay una transacción que cubra pedido + cobro + stock + correo”.

### El problema de la doble escritura

Checkout escribe `orders` y publica `OrderPaid` en el broker en dos I/O. Si el proceso muere en medio: pedido sin evento, o evento sin pedido. Los consumidores no pueden fiarse. El **outbox** mete el evento en **la misma transacción** que el estado:

1. Transacción local: `UPDATE orders` + `INSERT outbox`.
2. Un publicador lee el outbox, publica, marca enviado.
3. El publicador es idempotente (la misma fila no se publica como dos hechos distintos; el consumidor sigue siendo idempotente).

<!-- figura: Doble escritura sin outbox -->
```mermaid
sequenceDiagram
  autonumber
  participant Api as checkout
  participant Db as PostgreSQL
  participant Pub as Publicador outbox
  participant Log as Log o cola
  participant Ship as envios
  rect rgb(214, 228, 240)
    Note over Api,Db: misma transaccion
    Api->>Db: begin
    activate Api
    Api->>Db: insert order Pagado
    Api->>Db: insert outbox OrderPaid
    Api->>Db: commit
    deactivate Api
  end
  rect rgb(232, 238, 244)
    Note over Pub,Ship: publicacion asincrona
    Pub->>Db: leer outbox
    activate Pub
    Pub->>Log: OrderPaid
    Pub->>Db: marcar publicado
    deactivate Pub
    Log->>Ship: OrderPaid
    activate Ship
    deactivate Ship
  end
```

En un monolito modular el outbox puede ser una tabla por módulo (`payments.outbox`, `checkout.outbox`). Al extraer el servicio de pagos (Capítulo 4), el patrón **viaja con el servicio**; no lo inventes en el broker.

### Inbox además de outbox

El outbox garantiza que el hecho **salió** si el pedido quedó `Pagado`. El consumidor sigue expuesto a la entrega **al menos una vez**: el broker reentrega si no hubo ack; el publicador puede publicar dos veces si murió después de enviar y antes de marcar la fila; un replay del log (restore, Capítulo 7) reinyecta hechos ya aplicados. El unique `orderId` en `shipments` cubre un caso estrecho. El **inbox** es el patrón general: el consumidor registra “este `eventId` ya lo vi” **en la misma transacción** que el efecto local.

En envíos, la tabla vive en **su** base, no en el broker ni en checkout:

```sql
CREATE TABLE shipping.inbox (
  event_id     text PRIMARY KEY,
  event_type   text NOT NULL,
  received_at  timestamptz NOT NULL DEFAULT now(),
  processed_at timestamptz,
  status       text NOT NULL  -- received | processed | failed
);

-- Misma transaccion: inbox + manifiesto
BEGIN;
INSERT INTO shipping.inbox (event_id, event_type, status)
VALUES ('evt_7f3a', 'OrderPaid', 'received')
ON CONFLICT (event_id) DO NOTHING;
-- si no inserto fila: ya procesado o en curso; ack y salir
INSERT INTO shipping.shipments (order_id, status)
VALUES ('8891', 'scheduled')
ON CONFLICT (order_id) DO NOTHING;
UPDATE shipping.inbox
SET status = 'processed', processed_at = now()
WHERE event_id = 'evt_7f3a';
COMMIT;
-- ack al broker DESPUES del commit
```

La unicidad es por `eventId`. Dos `OrderPaid` distintos del mismo pedido no deberían existir; si el productor reemite con otro `eventId` y la misma `idempotencyKey` de negocio, el unique de `order_id` sigue siendo la red de seguridad. El inbox cubre el duplicado **del mismo hecho** y los efectos sin unique natural (enviar un PDF, incrementar un contador de comisión). El Capítulo 7 reutiliza esta tabla en el proyector de búsqueda: inbox + upsert por versión del dueño.

<!-- figura: Outbox e inbox entre checkout y consumidores -->
```mermaid
sequenceDiagram
  autonumber
  participant checkoutApi as checkout
  participant outboxTbl as outbox
  participant publisher as publicador
  participant broker as broker
  participant shipping as envios
  participant inboxShip as inbox envios
  checkoutApi->>outboxTbl: Pagado + OrderPaid misma tx
  publisher->>outboxTbl: leer pendientes
  publisher->>broker: OrderPaid eventId
  broker->>shipping: entregar al menos una vez
  shipping->>inboxShip: insert eventId unique
  alt primera vez
    shipping->>inboxShip: shipment + processed
    shipping-->>broker: ack
  else duplicado
    shipping-->>broker: ack sin segundo manifiesto
  end
```

Ack **después** del commit. Si el proceso muere entre commit y ack, la reentrega encuentra el `eventId` y no crea otro manifiesto. Ack antes del commit pierde el hecho si el proceso muere: el broker cree que envíos terminó y el manifiesto no existe.

**Reprocess frente a DLQ.** No todo fallo va al mismo sitio. Reprocess significa volver a aplicar un hecho **después** de un arreglo, con la misma idempotencia. Vaciar la DLQ al topic sin inbox fabrica manifiestos duplicados.

| Situación | Inbox | Destino | Acción |
|-----------|-------|---------|--------|
| Transportista 503 | Queda `received` o se revierte la tx | Reintento / pausa de offset | Reprocess automático con backoff |
| JSON sin `orderId` | No marcar `processed` | DLQ inmediata | Corregir productor; no reinyectar ciego |
| Dirección ilegible | `failed` con motivo | DLQ + alerta | Soporte corrige y reprocess desde inbox o DLQ |
| Duplicado ya `processed` | Conflicto de unique | Ack | Nada |
| Bug del consumidor ya desplegado | Hechos `processed` con efecto malo | Reprocess **controlado** tras el fix | Compensación o nueva clave de efecto; no borrar inbox a ciegas |

El recorte del Capítulo 4 hace el inbox más necesario. Mientras envíos y checkout compartían proceso, un unique en memoria podía disimular. Tras extraer un servicio, cada dueño tiene su base: el inbox vive en la base del **consumidor**. El proyector de “mis pedidos” y el índice (Capítulo 7) son consumidores más: mismo `eventId`, misma regla.

Retención del inbox: no borres filas al día siguiente. El log puede reentregar o un operador puede hacer replay semanas después. Una ventana habitual es “guardar `eventId` al menos tanto como la retención del topic, más el RPO del restore”. Compactar el inbox antes que el log reabre duplicados. El estado `failed` no es un ack silencioso: o reprocessas o dejas la fila visible para soporte. Un job que marca `processed` sin haber creado el manifiesto miente igual que un outbox marcado sin publicar.

```typescript
async function onOrderPaid(evt: OrderPaid, db: ShippingDb, broker: Broker) {
  await db.transaction(async (tx) => {
    const first = await tx.inbox.tryInsert(evt.eventId, "OrderPaid");
    if (!first) return; // duplicado: el efecto ya ocurrio o esta cerrado
    await tx.shipments.insertIfAbsent(evt.data.orderId, "scheduled");
    await tx.inbox.markProcessed(evt.eventId);
  });
  await broker.ack(evt); // solo si el commit termino
}
```

Si `insertIfAbsent` y el inbox no comparten transacción, vuelves a la doble escritura, ahora en el consumidor. El patrón es local: una base, un commit, luego ack.

### Saga: orquestación y coreografía

Una **saga** es una secuencia de transacciones locales con **compensaciones**, no un 2PC distribuido. Dos estilos:

| Criterio | Orquestación | Coreografía |
|:---------|:-------------|:------------|
| Coordinación | Un proceso `CheckoutSaga` (o checkout) envía comandos | Cada servicio reacciona a eventos |
| Visibilidad | Un lugar para ver el estado de la saga | Hay que correlacionar trazas |
| Acoplamiento | El orquestador conoce los pasos | Servicios acoplados a eventos ajenos si el contrato es pobre |
| Encaje | Checkout: cobro, stock, envío inicial | `OrderPaid` a envíos y comisiones en paralelo |

: Orquestación frente a coreografía {tbl-colwidths="[20,40,40]"}

```{=latex}
\clearpage
```

<!-- figura: Saga de cobro y reserva -->
```mermaid
sequenceDiagram
  autonumber
  participant Orq as CheckoutSaga
  participant Pay as pagos
  participant Inv as inventario
  participant Ship as envios
  Orq->>Pay: ChargePayment
  activate Orq
  activate Pay
  Pay-->>Orq: PaymentCaptured
  deactivate Pay
  Orq->>Inv: CommitReservation
  activate Inv
  Inv-->>Orq: StockCommitted
  deactivate Inv
  Orq->>Ship: ScheduleShipment
  activate Ship
  Note over Orq,Inv: si stock falla: RefundPayment
  deactivate Ship
  deactivate Orq
```

Coreografía pura para el **camino feliz post-pago** (correos, comisiones) reduce el orquestador-dios. Orquestación para el **camino que debe compensar** (cobro + stock) evita que cada servicio conozca la política de reembolso.

### Compensación no es undo mágico

Compensar un cobro es un **reembolso**, otro hecho de negocio, con su idempotencia y su tardanza bancaria. Compensar un envío ya despachado no es un `DELETE`; es una logística inversa. Si no puedes compensar, **no diseñes la saga como si pudieras**: reserva stock **antes** de cobrar, o cobra con captura diferida, según la pasarela. Eso es decisión de dominio, no de broker.

Anti-patrones: saga que cruza diez servicios para un CRUD; compensación que intenta “rollback” de un email ya leído; orquestador que además escribe las tablas de todos (vuelta al monolito, Capítulo 4, con extra de red).

## 6. Circuit Breaker en llamadas remotas (retoma el Capítulo 1)

El Capítulo 1 introdujo el **Circuit Breaker**: cerrado (tráfico normal), abierto (fallo rápido), semiabierto (prueba). En este capítulo el patrón deja de ser dibujo y se vuelve **obligatorio** en todo conector síncrono hacia fuera: pasarela de pago, inventario legacy, API de transportista.

Los eventos **no sustituyen** al breaker. El cobro sigue siendo síncrono respecto al comprador. Si la pasarela está en 500, reintentar en bucle desde checkout tumba el thread pool y, peor, duplica cargos si no hay idempotencia. El breaker **abre**, el usuario recibe un error controlado o una espera, y el on-call de pagos ve la métrica. Los consumidores asíncronos tienen otra palanca: **dejar de consumir** (pausa de offset) o mandar a DLQ; eso no es un breaker, es backpressure.

| Pieza | Qué envuelve el breaker | Qué no |
|:------|:------------------------|:-------|
| Checkout → pasarela | Timeout, umbral de fallos, fail-fast | El worker de correo |
| Checkout → legado | Códigos 5xx, latencia p95 | Caché `stock_snapshots` |
| Envíos → transportista | Timeouts; semiabierto de madrugada | Append al log interno |
| Consumidor `OrderPaid` | Opcional hacia su dependencia síncrona | Poll del log (retry/DLQ) |

: Dónde sí y dónde no el Circuit Breaker {tbl-colwidths="[28,40,32]"}

Parámetros que debes escribir en la ADR, no copiar de un tutorial: timeout menor que el del cliente HTTP del comprador; umbral de fallos en una ventana; tiempo en abierto; máximo de pruebas en semiabierto. Combina con **bulkhead**: un pool de conexiones para la pasarela distinto del de catálogo, para que un legado lento no se coma los hilos del listado.

```typescript
const paymentBreaker = new CircuitBreaker(gateway.charge, {
  timeoutMs: 2000,
  failureThreshold: 5,
  openStateMs: 15000,
  halfOpenMaxCalls: 1,
});

async function chargeWithPolicy(cmd: ChargeCommand) {
  try {
    return await paymentBreaker.execute(cmd);
  } catch (err) {
    if (isOpen(err)) throw new PaymentUnavailable();
    throw err;
  }
}
```

Fail-fast no es grosería: es no convertir un incidente de la pasarela en un incidente de **todo** el monolito (Capítulo 4, aislamiento de fallo). El Capítulo 6 hablará de timeouts y reintentos también en APIs de producto; aquí el foco es **dependencias de checkout**.

## 7. Fallos parciales, reintentos y DLQ

El modo de fallo por defecto en distribución no es “todo cae”. Es **una pieza no responde y las demás sí**. Checkout cobró; inventario no confirmó; el correo no salió. El diseño que asume “o todo OK o rollback mundial” miente. Opera el caso parcial.

### Timeouts y reintentos

Toda llamada remota tiene timeout. Sin él, tienes un deadlock de hilos. El reintento **sin jitter** sincroniza a todos los workers contra la pasarela recuperada y la vuelve a tumbar. Política mínima:

- Reintenta **errores transitorios** (timeout, 429, 503), no un 400 de esquema.
- **Backoff** exponencial con jitter.
- Tope de intentos; después, compensación o DLQ, no un bucle eterno.
- Reintentar un `POST` de cobro **solo** con idempotency key.

El consumidor de log: si `ScheduleShipment` falla por 503 del transportista, no hagas ack del `OrderPaid`. Reintenta. Si falla por “dirección ilegible”, **no** reintentes mil veces: es un mensaje venenoso.

### Dead letter queue (DLQ)

Una **DLQ** es el destino de mensajes que superaron reintentos o que no pasan validación. No es una papelera invisible. Es un **inbox de operaciones**: alerta, métrica, herramienta para reinyectar o para compensar a mano.

| Mensaje | Reintentar | DLQ | Acción humana |
|---------|------------|-----|----------------|
| 503 de transportista | Sí, con backoff | Tras N intentos | Ver si el proveedor está caído |
| JSON sin `orderId` | No | Inmediato | Corregir productor; no reinyectar ciego |
| Pedido ya reembolsado | No (idempotente: ack) | No | Nada |
| Dirección que el transportista rechaza | No | Sí | Soporte (el actor del C4) corrige y reinyecta |

Sin alerta, la DLQ es un agujero de consistencia: el comprador pagó y nadie se entera de que envíos no arrancó. Observabilidad (métricas de lag, de tamaño de DLQ, de breaker abierto) es parte del estilo, no un capítulo decorativo posterior.

### Degradación explícita

Define qué sigue vivo si falla cada dependiente: catálogo sin ranking personalizado; checkout sin correo (el hecho queda en outbox); checkout **sin** pasarela (no vendas a crédito silencioso). Eso son escenarios de calidad del Capítulo 1, medidos. Un dashboard que dice “degradado: mails” es arquitectura; un timeout de 30 s en la SPA no lo es.

## 8. Eventos y el espectro de despliegue

Los eventos no exigen microservicios. Un **monolito modular** gana mucho con outbox interno y un worker: desacopla SMTP y informes sin red entre módulos de negocio. Extraer pagos (Capítulo 4) convierte algunas llamadas in-process en comandos síncronos **más** eventos de integración. El error es fingir distribución **dentro** del mismo proceso (RPC interno) o, al revés, extraer servicios y seguir con doble escritura a una cola “a ojo”.

Guía corta:

- Módulos en un proceso: API interna + transacción local; outbox para lo que cruza tiempo (mails, búsqueda).
- Servicios extraídos: dueño de datos + eventos de integración o API (Capítulo 6) + breaker en lo síncrono + saga donde hay compensación.
- Legado de inventario: anti-corruption layer; no publiques los eventos **del legado** como si fueran tuyos; traduce a `StockCommitted` propio.
- Modernizar el maestro de stock o partir el lodazal histórico es Capítulo 14, no una cola nueva.

**ADR-018 sustituida.** El Capítulo 2 dejó el cobro síncrono y el stock “abierto”. Tras las secciones 1 y 5, el registro vigente es: reservar stock **antes** de capturar; `OrderPaid` (outbox) para correo, envío y comisión. La versión del Capítulo 2 no se borra: queda **sustituida**, con el motivo “el invariante no vender de más no admite aplazamiento opaco”. El laboratorio de abajo te pide reescribir esa ADR.

## 9. Errores frecuentes en el marketplace

Los patrones de este capítulo fallan en producción cuando el conector miente: doble escritura, evento que es la fila `orders`, reintento de cobro sin clave, DLQ que nadie mira. En el hilo B2C el comprador ya pulsó “Pagar”. El error no es “no usar Kafka”; es perder el hecho, duplicar el manifiesto o vender sin reserva. Esta sección aterriza outbox, inbox, idempotencia y ADR-018 en síntomas de checkout.

| Error | Síntoma | Causa | Corrección |
|-------|---------|-------|------------|
| Doble escritura pedido/evento | Pedido `Pagado` sin `OrderPaid`, o hecho sin pedido | `UPDATE orders` y `send` al broker en dos I/O | Outbox en la misma transacción; publicador idempotente |
| Agregado `Order` como evento | Un `ALTER` de checkout rompe envíos y comisiones | Se publicó el modelo interno, no el published language | `OrderPaid` v1 mínimo: `orderId`, `amount`, `sellerIds`, `eventId` |
| Consumidor sin inbox | Dos manifiestos del mismo pedido | Entrega al menos una vez; ack antes del commit | Inbox por `eventId` + unique `order_id`; ack **después** del commit |
| Recobrar tras timeout | El comprador paga dos veces | `gateway.charge` se reintenta sin `idempotencyKey` | Clave `order_{id}_charge`; consultar si el intento quedó `UNKNOWN` |
| Reserva en cola opaca | La UI dice “pagado” y almacén no tiene unidades | Asíncrono para esconder latencia del legado | ADR-018 sustituida: reservar **antes** de capturar; si el legado no responde, no se cobra |
| DLQ como papelera | El comprador pagó y envíos no arrancó; nadie alerta | Mensajes venenosos y 503 van al mismo saco invisible | JSON sin `orderId`: DLQ inmediata; 503: retry con backoff; alerta de tamaño de DLQ |

El diagrama muestra la corrección del primer error: el pedido y el outbox se confirman juntos; envíos solo crea el manifiesto si el inbox no había visto ese `eventId`.

<!-- figura: Error: pago sin outbox -->
```mermaid
sequenceDiagram
  autonumber
  participant checkoutApi as checkout
  participant ordersDb as PostgreSQL
  participant publisher as publicador
  participant broker as broker
  participant shipping as envios
  participant inboxShip as inbox envios
  checkoutApi->>ordersDb: Pagado + outbox OrderPaid
  publisher->>ordersDb: leer pendientes
  publisher->>broker: OrderPaid eventId
  broker->>shipping: entregar
  shipping->>inboxShip: insert eventId
  alt primera vez
    shipping->>inboxShip: shipment unique orderId
    shipping-->>broker: ack tras commit
  else duplicado
    shipping-->>broker: ack sin segundo manifiesto
  end
```

Si el publicador muere después de enviar y antes de marcar la fila, el broker reentrega. El inbox encuentra el `eventId` y no crea otro manifiesto. Ack antes del commit pierde el hecho: el broker cree que envíos terminó y el manifiesto no existe.

> **Detén y diseña.** Sigue un `placeOrder` del ejemplo A. Marca qué es síncrono (reserva, cobro, persistir pedido + outbox) y qué es `OrderPaid`. Pregunta: si el proceso muere entre el `UPDATE` y el publish, ¿qué ve el comprador y qué ve envíos? Si la respuesta es “depende”, todavía hay doble escritura. Escribe la clave de idempotencia del cobro y la PK del inbox de envíos.

### Reservar antes de capturar no es un detalle de cola

ADR-018 quedó sustituida porque el invariante “no vender de más” no admite aplazamiento opaco. El error frecuente es meter `ReserveStock` en la misma cola que el correo “para que el checkout vuele”. El comprador ve 200 y almacén no apartó unidades. La corrección es de dominio: reserva síncrona en el adaptador, con timeout; si el legado no responde, no se llama a la pasarela. El correo, la comisión y `ScheduleShipment` sí pueden esperar a `OrderPaid`. Mezclar los dos caminos en un `await` dentro de `placeOrder` acopla SMTP al cobro; meter la reserva en el worker acopla el stock a una UI mentirosa.

Si el cobro OK y luego `commitReservation` falla, la compensación es `RefundPayment`, no un `DELETE` del pedido. El estado `ReembolsoPendiente` es un hecho de negocio. Un email ya leído no se deshace.

### OrderPaid v1.1 no renombra amount

El versionado aditivo de la sección 2 se rompe el viernes con un rename. `amount` pasa a `grandTotal` y envíos v1 no encuentra el importe. La corrección: expand (publicar los dos campos) y contract cuando las métricas muestren que nadie lee `amount`. Añadir `promisedShipBy` opcional sí es compatible si el consumidor ignora unknown. Un `additionalProperties: false` en envíos convierte cada campo nuevo en DLQ el 11.11.

El sobre también importa. `eventId` identifica esta emisión; `idempotencyKey` (`order_8891_paid`) identifica el hecho de negocio. El inbox documenta cuál usa como PK. Lo estable es no crear dos manifiestos del mismo pedido pagado. Meter `internalMargin` o el bin de almacén en el payload filtra el modelo de checkout al mundo.

### Reintentar el cobro no es reintentar el correo

Un 503 de SMTP: el outbox reintenta; el comprador ya vio 200. Un timeout de la pasarela: no sabes si el cargo existió. Reintentar el `POST` solo con la misma `idempotencyKey`; si el intento quedó `UNKNOWN`, se consulta, no se crea otro. El Circuit Breaker del Capítulo 1 envuelve ese conector: timeout 2 s, fail-fast, el thread pool de checkout no se come el incidente de la pasarela. Reintentar sin jitter sincroniza a todos los workers contra la pasarela recuperada y la vuelve a tumbar.

La DLQ distingue veneno y transitorio. JSON sin `orderId`: no reinyectar ciego. 503 del transportista: retry con backoff; tras N intentos, DLQ y alerta. Vaciar la DLQ al topic sin inbox fabrica manifiestos duplicados. Tras el recorte de pagos (Capítulo 4), `payments.outbox` viaja con el servicio; el proyector de “mis pedidos” (Capítulo 7) consume el mismo hecho con su propio inbox.

## Resumen del capítulo

1. Síncrono y asíncrono se eligen por **respuesta al usuario**, **acoplamiento temporal** e invariantes; no por catálogo de tecnología.
2. **Comando, evento de dominio, evento de integración y notificación** no son sinónimos; el payload estable es un contrato (Capítulo 6), versionado de forma **aditiva**: campo opcional sí, rename sin dual-write no, consumidor que ignora unknown.
3. **Pub/sub** sirve al fan-out con poca retención; el **log** sirve al replay y a varios consumidores de la misma historia.
4. Event sourcing es persistencia opcional; se puede ser orientado a eventos con CRUD y outbox.
5. CAP y PACELC se traducen a políticas de checkout, caché de catálogo y “qué hacemos si el legado no responde”.
6. La entrega es **al menos una vez**: idempotencia por clave, unicidad en consumidores, orden por clave no global.
7. El **outbox** elimina la doble escritura del productor; el **inbox** (unicidad por `eventId`) cierra el duplicado en el consumidor. Reprocess y DLQ no son el mismo destino. La **saga** coordina transacciones locales con **compensaciones** de negocio, no con undo mágico.
8. El **Circuit Breaker** del Capítulo 1 envuelve llamadas síncronas a pasarela y legado; los consumidores usan retry, pausa y DLQ.
9. El fallo **parcial** es el caso normal: timeouts, backoff con jitter, DLQ con alerta, degradación explícita.
10. Los eventos complementan el espectro del Capítulo 4; no sustituyen dueños de datos ni un plan de modernización (Capítulo 14).

## Preguntas de repaso

1. El comprador debe ver “pagado” o “rechazado” antes de cerrar la pantalla. ¿Qué parte del flujo no meterías en una cola y por qué?
2. Diferencia un **comando** `ChargePayment` de un **evento** `PaymentCaptured`. ¿Quién debería ser el único consumidor del comando?
3. ¿Cuándo elegirías un log con offset frente a un pub/sub para `OrderPaid`?
4. En partición con el inventario legado, tu ADR dice “no vender”. ¿Qué vértice de CAP estás priorizando y qué ves en la UI?
5. ¿Por qué PACELC importa en el listado de catálogo aunque la red esté sana?
6. Un timeout tras `gateway.charge` no te deja claro si el cobro existió. ¿Qué diseño evita el doble cargo al reintentar?
7. Dibuja (en prosa o mermaid) el outbox de checkout al marcar `Pagado`. ¿Qué dos escrituras van en la misma transacción?
8. Compensar un envío ya despachado no es un rollback. ¿Qué implica eso para el orden cobro/stock/envío en la saga?
9. Nombra los tres estados del Circuit Breaker y un parámetro que documentarías para la pasarela.
10. Un mensaje en DLQ por JSON inválido y otro por 503 del transportista. ¿Cuál reinyectas y con qué precaución?
11. `OrderPaid` v1.1 añade `promisedShipBy`. ¿Qué debe hacer el consumidor de envíos v1 y qué cambio **no** sería compatible?
12. El publicador de outbox envió `evt_7f3a` y murió antes de marcar la fila. El broker reentrega. ¿Qué hace el inbox de envíos y cuándo haces ack?

## Laboratorio práctico: checkout del marketplace por eventos

**Objetivo:** diseñar el flujo de **confirmar pedido** del marketplace B2C (comprador, pasarela, inventario legacy, envío, correo) combinando síncrono, outbox, saga y DLQ, sobre los módulos o servicios que decidiste en el Capítulo 4.

### Pasos

1. **Separar el camino del comprador**  
   Lista qué debe ser síncrono en la petición HTTP (`placeOrder`) y qué puede ser evento posterior. Incluye cobro, reserva de stock, correo, comisión de vendedor y alta de envío.

2. **Contratos y versionado**  
   Redacta 2–3 eventos de integración (`OrderPaid`, `StockCommitted` o `ShipmentScheduled`) en YAML: campos mínimos, `eventId`, `idempotencyKey` o clave natural, versión. Nada de filas SQL internas. Añade un v1.1 **aditivo** (un campo opcional) y una frase: el consumidor v1 ignora unknown. Un rename exige expand/contract.

3. **Saga**  
   Elige orquestación o coreografía (o híbrido: orquestar cobro+stock, coreografiar correo y comisión). Escribe las **compensaciones** reales (reembolso, cancelación de reserva). Si una compensación no existe (paquete ya en camión), cambia el orden de los pasos.

4. **Outbox, inbox y consumidores**  
   Dibuja quién escribe el outbox, quién publica, quién consume. Marca idempotencia en cada consumidor (unique `orderId` en envíos, etc.). Incluye la tabla **inbox** de al menos un consumidor, unicidad por `eventId`, y cuándo el fallo va a reprocess y cuándo a DLQ. El mermaid puede ser outbox → broker → inbox.

5. **Fallos**  
   Tabla de cuatro filas: pasarela 503, legado lento, SMTP caído, JSON mal formado. Para cada una: breaker / retry / DLQ / mensaje al comprador. Incluye un Circuit Breaker hacia la pasarela con timeout explícito.

6. **Mini-ADR**  
   Una decisión: “reserva de stock antes de captura” o “captura y compensación si no hay stock”, con alternativa descartada y efecto en CAP/PACELC.

### Criterios de autoevaluación

- [ ] El comprador no espera el SMTP ni el transportista en la petición de pago.
- [ ] No hay doble escritura pedido/evento: hay outbox o una transacción equivalente descrita.
- [ ] Cada consumidor declara clave de idempotencia o unicidad.
- [ ] Hay inbox (o unique equivalente) con `eventId` y ack después del commit.
- [ ] El YAML de integración no es el agregado `Order` entero; v1.1 es aditivo.
- [ ] Las compensaciones son hechos de negocio, no “undo” de un email.
- [ ] La tabla de fallos distingue error transitorio, venenoso y degradación visible.
- [ ] El inventario legacy sigue siendo maestro; no has inventado un event store del legado.
- [ ] El recorte del Capítulo 4, si extrae un servicio, se lleva outbox e inbox con el dueño.

Entrega sugerida: `imagenes/lab05-checkout-eventos.md` con YAML v1 y v1.1, mermaid de saga o de outbox→inbox, y la ADR.

### Ejemplo A — Marketplace B2C (referencia)

**Síncrono en `placeOrder`:** validar carrito (módulo catálogo, in-process o API), **reservar** en el adaptador de inventario, **cobrar** en pasarela con breaker (timeout 2 s) e idempotency key `order_{id}_charge`, persistir `orders` + outbox `OrderPaid` en una transacción. Respuesta al comprador: pagado o error.

**Asíncrono:** consumidor de notificaciones (correo), consumidor de envíos (`ScheduleShipment`), consumidor de comisiones. Log o cola durable según cuántos consumidores deban hacer replay.

**Saga (orquestación corta):** si el cobro OK y luego `commitReservation` falla, comando `RefundPayment` (compensación) y estado `ReembolsoPendiente`. No se programa envío. Correo de “no pudimos completar” sale del outbox, no del request.

<!-- figura: Laboratorio A: saga del checkout -->
```mermaid
sequenceDiagram
  autonumber
  participant C as Comprador
  participant Ch as checkout
  participant Inv as inventoryAdapter
  participant Pay as pagos
  participant Ob as outbox
  participant Ship as envios
  C->>Ch: placeOrder
  activate Ch
  Ch->>Inv: reserve
  activate Inv
  Inv-->>Ch: OK
  deactivate Inv
  Ch->>Pay: charge con breaker
  activate Pay
  Pay-->>Ch: captured
  deactivate Pay
  Ch->>Ob: order Pagado + OrderPaid
  Ch-->>C: 200 pagado
  deactivate Ch
  Ob->>Ship: OrderPaid
  activate Ship
  Ship->>Ship: insert shipment unique orderId
  deactivate Ship
```

**Fallos:** pasarela 503 → breaker abre, 503 controlado al comprador, sin pedido pagado. SMTP caído → outbox reintenta, comprador ya vio 200. JSON sin `orderId` → DLQ inmediata y alerta. Legado lento → timeout del adaptador, no se cobra.

**Mini-ADR (ADR-018 sustituida):** se reserva stock **antes** de capturar (alternativa descartada: cobro síncrono y reserva asíncrona con compensación, que era la hipótesis provisional del Capítulo 2). Se prioriza consistencia de inventario frente a disponibilidad de checkout cuando el legado no responde. Estado: **aceptada**; la ADR-018 del Capítulo 2 queda en el registro como sustituida, no borrada.

**Versionado e inbox (extracto):** `OrderPaid` v1 lleva `orderId`, `amount`, `sellerIds`. v1.1 añade `promisedShipBy` opcional. Envíos v1 ignora el campo. Inbox `shipping.inbox` con PK `event_id`; unique `order_id` en `shipments`. Ack después del commit. 503 del transportista: reprocess con backoff, inbox en `received`. JSON sin `orderId`: DLQ inmediata. Tras el recorte de pagos (Capítulo 4), `payments.outbox` viaja con el servicio; el proyector de “mis pedidos” (Capítulo 7) consume el mismo hecho con su propio inbox. Replay del log tras un restore no duplica manifiestos porque el inbox sigue ahí.

### Ejemplo B — Ticketing y conciertos (reserva, pago, PDF)

El dominio cambia; los artefactos no. Una plataforma de entradas vende un **asiento** numerado, cobra y envía un **PDF** con el código de acceso. El invariante es “un asiento, un titular pagado”, no “no vender de más” de un SKU de catálogo.

**Síncrono en `confirmSeat`:** retener el asiento (`hold` con caducidad corta), cobrar en pasarela con breaker e `idempotencyKey` `ticket_{id}_charge`, persistir `tickets` en `Paid` + outbox `TicketPaid`. El comprador ve pagado o error. El PDF **no** se genera en esa petición: un SMTP o un renderer lento no deshace el cobro.

**Asíncrono:** consumidor de PDF (object storage + correo), consumidor de control de acceso (lista de códigos válidos), consumidor de liquidación al promotor. Log si los tres deben hacer replay.

```yaml
# TicketPaid v1
type: TicketPaid
version: 1
eventId: "evt_t_991"
occurredAt: "2026-12-01T19:00:02Z"
idempotencyKey: "ticket_441_paid"
data:
  ticketId: "441"
  eventIdShow: "show_88"
  seatId: "A-12"
  buyerId: "b-3"
  amount:
    cents: 7900
    currency: "EUR"
```

```yaml
# TicketPaid v1.1 — aditivo
type: TicketPaid
version: 1.1
eventId: "evt_t_991"
occurredAt: "2026-12-01T19:00:02Z"
idempotencyKey: "ticket_441_paid"
data:
  ticketId: "441"
  eventIdShow: "show_88"
  seatId: "A-12"
  buyerId: "b-3"
  amount:
    cents: 7900
    currency: "EUR"
  doorOpensAt: "2026-12-01T20:30:00Z"  # opcional; PDF v1 lo ignora
```

**Inbox del worker de PDF:** PK `event_id`. El efecto no tiene unique natural tan claro como un manifiesto: el mismo `TicketPaid` dos veces no puede generar dos PDF distintos ni dos correos. Unique `ticket_id` en `ticket_pdfs` más inbox. Si el renderer falla por 503, reprocess con backoff. Si el `seatId` no existe, DLQ y alerta: reintentar no crea el asiento.

**Saga corta:** si el cobro OK y el `hold` caducó, compensación `RefundPayment` y liberar el asiento. El PDF no se emite. Un PDF ya descargado no se “undelete”: se invalida el código y se emite otro hecho `TicketRevoked`.

**Mini-ADR:** *Contexto:* cresta de apertura; el PDF tarda 2–8 s. *Decisión:* hold + cobro síncronos; `TicketPaid` por outbox; PDF e acceso por inbox. *Alternativa descartada:* generar el PDF en `confirmSeat` (p95 del clic inaceptable). *Consecuencias:* el comprador ve “entrada en camino”; hay que operar lag del worker. *Estado:* aceptada.

Los fallos del ticketing se operan con la misma tabla que el checkout: transitorio, veneno, degradación visible. El asiento no se “reintenta” creando otro hold con otra clave.

| Fallo | Hold / cobro | Worker PDF | Mensaje al comprador |
|-------|--------------|------------|----------------------|
| Pasarela 503 | Breaker abre; no hay `TicketPaid` | Nada que consumir | Error controlado; puede reintentar con la misma `idempotencyKey` |
| Hold caducó tras cobro | Compensación `RefundPayment`; asiento libre | No emitir PDF | “No pudimos completar”; reembolso en curso |
| Renderer 503 | Ticket ya `Paid` | Inbox en `received`; retry con backoff | “Entrada en camino”; no se deshace el cobro |
| `seatId` inexistente | No debería ocurrir si el hold fue síncrono | DLQ inmediata y alerta | Soporte; reintentar no crea el asiento |
| `TicketPaid` duplicado | Sin segundo cargo | Inbox unique `event_id`; unique `ticket_id` | Un solo PDF y un solo correo |

```sql
-- Inbox del worker de PDF: misma disciplina que shipping.inbox
INSERT INTO tickets.inbox (event_id, event_type, status)
VALUES ('evt_t_991', 'TicketPaid', 'received')
ON CONFLICT (event_id) DO NOTHING;
INSERT INTO tickets.ticket_pdfs (ticket_id, storage_key)
VALUES ('441', 'pdf/441')
ON CONFLICT (ticket_id) DO NOTHING;
-- ack al broker DESPUES del commit
```

Ack antes del commit pierde el PDF si el proceso muere: el broker cree que el worker terminó y el comprador no tiene entrada. Un `TicketRevoked` posterior invalida el código; no se borra el PDF ya descargado. Esa compensación es de negocio, igual que un reembolso no es un undo de `payment_attempts`.

### Ejemplo C — Anti-ejemplo: el agregado Order como evento y doble escritura a ojo

**Qué no entregar:** un “evento” cuyo payload es la fila `orders` más `order_lines` más el JSON de checkout; `kafkaTemplate.send` justo después del `UPDATE` sin outbox; consumidores que hacen `INSERT` de manifiesto sin inbox ni unique; un rename de `amount` a `grandTotal` el mismo viernes; DLQ que se reinyecta entera “porque ya está Kafka”.

```yaml
# Anti-contrato: el agregado entero
type: Order
# sin version, sin eventId
id: "8891"
status: PAID
buyer: { id: "b-17", email: "...", addresses: [ ... ] }
lines: [ { listingId: "...", warehouseBin: "SAP-99", internalMargin: 0.18 } ]
paymentAttempts: [ ... ]
```

**Por qué falla:** cada ALTER de checkout rompe envíos, comisiones y el proyector (Capítulo 7). El margen interno y el bin de almacén se filtran. Si el proceso muere entre el `UPDATE` y el `send`, hay pedido pagado sin hecho, o hecho sin pedido. Dos entregas = dos manifiestos. El recorte del Capítulo 4, si llega, extrae un servicio que ya publicó su modelo interno al mundo.

**Cómo corregirlo:**

1. Payload mínimo `OrderPaid` v1 con `eventId` e `idempotencyKey`.
2. Outbox en la misma transacción que `Pagado`.
3. Inbox en cada consumidor; unique de negocio donde exista.
4. v1.1 solo con campos opcionales; rename con expand/contract.
5. DLQ con alerta; reprocess idempotente, no un dump al topic.
6. El agregado `Order` se queda en checkout; el lenguaje publicado es el evento.

Si el entregable cabe en “publicamos el pedido a Kafka”, el laboratorio no está hecho.

## Glosario

| Término | Definición breve |
|---------|------------------|
| **Ack** | Confirmación del consumidor al broker de que el mensaje se procesó (o se persistió para procesar). |
| **Backoff** | Espera creciente entre reintentos; con jitter evita tormentas. |
| **Bulkhead** | Aislar pools de recursos para que un dependiente lento no contamine otros. |
| **CAP** | En partición, dilema consistencia vs disponibilidad en un almacén de datos. |
| **Circuit Breaker** | Deja de llamar a un dependiente enfermo; fail-fast y prueba en semiabierto. |
| **Comando** | Mensaje con destinatario e intención de hacer un cambio. |
| **Compensación** | Transacción de negocio que revierte el efecto de un paso previo de la saga. |
| **Coreografía** | Saga donde cada servicio reacciona a eventos, sin director central. |
| **DLQ** | Cola de mensajes que agotaron reintentos o no son reintentables. |
| **Compatibilidad aditiva** | Evolución del evento que añade campos opcionales sin romper consumidores viejos. |
| **Evento de integración** | Hecho estable y versionado para otros contextos. |
| **Idempotencia** | N aplicaciones dejan el mismo estado que una. |
| **Inbox** | Tabla del consumidor que registra `eventId` procesados en la misma transacción que el efecto. |
| **Log de eventos** | Secuencia append-only con offset por consumidor y replay. |
| **Offset** | Posición de un consumidor en el log. |
| **Orquestación** | Saga con un coordinador que envía comandos y espera respuestas. |
| **Outbox** | Tabla transaccional de eventos a publicar; evita doble escritura. |
| **PACELC** | Extiende CAP: sin partición, dilema latencia vs consistencia. |
| **Pub/sub** | Fan-out de mensajes a suscriptores; retención típicamente corta. |
| **Reprocess** | Volver a aplicar un hecho tras un arreglo, con la misma idempotencia del inbox. |
| **Replay** | Volver a leer eventos desde un punto para reconstruir o recuperar. |
| **Unknown (campo)** | Propiedad nueva que el consumidor viejo ignora en lugar de fallar. |
| **Saga** | Secuencia de transacciones locales con compensaciones, sin 2PC. |
| **Staleness** | Desfase aceptado de una lectura (caché, proyección, réplica). |

## Lecturas recomendadas

- Martin Kleppmann — *Designing Data-Intensive Applications* (logs, replicación, consistencia en lenguaje de sistemas).
- Gregor Hohpe, Bobby Woolf — *Enterprise Integration Patterns* (mensajería, pub/sub, comandos, correlación).
- Chris Richardson — *Microservices Patterns* (outbox, saga, dual write; encaje con el recorte del Capítulo 4).
- Michael T. Nygard — *Release It!* (Circuit Breaker, timeouts, estabilidad en producción).
- Vaughn Vernon — *Implementing Domain-Driven Design* (eventos de dominio frente a integración; contextos).
- Pat Helland — “Life beyond Distributed Transactions” (por qué no hay 2PC de negocio y qué queda: sagas y hechos).

**Anterior:** [Capítulo 4](capitulo_04.md) — Monolito, monolito modular y microservicios

**Siguiente:** [Capítulo 6](capitulo_06.md) — APIs, integración y ecosistemas
