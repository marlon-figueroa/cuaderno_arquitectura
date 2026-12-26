---
chapter: 4
part: estilos_y_patrones
status: complete
---

# Cap. 4: Arquitecturas orientadas a eventos y sistemas distribuidos

## Objetivos de aprendizaje

Al terminar este capítulo deberías poder:

- Elegir **síncrono o asíncrono** con un escenario de calidad (latencia percibida, acoplamiento temporal, degradación), no por moda.
- Distinguir **comando, evento de dominio, evento de integración y notificación**, y elegir **pub/sub** frente a **log** según retención y replay.
- Explicar **consistencia eventual**, CAP y PACELC en lenguaje de producto (stock, cobro, pedido) sin teoremas de pizarra.
- Diseñar consumidores **idempotentes**, políticas de **orden** y claves de duplicado.
- Aplicar **outbox**, **saga** (orquestación o coreografía) y **compensación**, y retomar el **Circuit Breaker** del Capítulo 1 en llamadas remotas.
- Operar **fallos parciales**: timeouts, reintentos con backoff, mensajes venenosos y **DLQ**, sobre el checkout del marketplace B2C.

## 1. Síncrono y asíncrono no son morales

Una llamada **síncrona** espera una respuesta en el mismo hilo de la petición del usuario (o del worker). Una interacción **asíncrona** publica un hecho o un comando y sigue; el resultado llega después, por otro canal o por un estado que el cliente consulta. Ninguna es “más moderna”. El Capítulo 3 te dejó un monolito modular o un recorte de pagos: **el conector** entre esas piezas es lo que este capítulo diseña.

En el marketplace B2C del Capítulo 1 el comprador pulsa “Pagar”. Tres preguntas distintas:

| Pregunta | Síncrono encaja si… | Asíncrono encaja si… |
|----------|---------------------|----------------------|
| ¿El usuario necesita la respuesta ahora? | “¿Cobré o no?” | “¿Salió el correo de confirmación?” |
| ¿El otro sistema puede estar caído? | Debes fallar o degradar en la misma petición | Puedes diferir (envío, ranking, comisión) |
| ¿Acoplamiento temporal? | Checkout no puede continuar sin stock reservado | Catálogo no debe bloquearse porque el worker de mails esté lento |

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

El cobro es síncrono porque el escenario de calidad es “el comprador se va con un sí o un no en menos de N segundos”. El correo es asíncrono porque un SMTP caído no debe deshacer el cobro. Mezclar los dos en un solo `await sendEmail()` dentro de `placeOrder` es el acoplamiento que el Capítulo 3 ya señaló.

### Acoplamiento temporal y espacial

Hohpe y Woolf (EIP) distinguen **espacio** (¿conozco al otro extremo?) y **tiempo** (¿debe estar vivo ahora?). HTTP a un servicio de envíos acopla ambas. Un evento `OrderPaid` en un log desacopla tiempo (envíos puede ir atrasado) y, si el contrato es el esquema del evento, también espacio (catálogo no conoce la URL de envíos). El Capítulo 5 profundiza contratos de API; aquí importa que **el evento es un contrato**, no un log de depuración.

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

Los eventos de integración se versionan como una API (Capítulo 5). Si publicas el agregado entero de pedidos, has acoplado el esquema interno al mundo. Prefiere un payload **mínimo y estable**.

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

```mermaid
flowchart TD
  q{Varios consumidores deben reconstruir la misma historia?}
  q -->|No: un aviso, un mail| pub[Cola o pub/sub durable]
  q -->|Si: envios + comisiones + analitica de OrderPaid| log[Log con offset]
  pub --> yagni[Outbox a una cola basta en el monolito modular]
  log --> replay[Replay y grupos de consumidores]
```

### Event sourcing no es obligatorio

**Event sourcing** guarda el estado como secuencia de hechos del agregado. Es un patrón de **persistencia**, no un sinónimo de “arquitectura orientada a eventos”. Puedes emitir `OrderPaid` desde un modelo CRUD en PostgreSQL (outbox) sin event sourcing. Introducir sourcing en checkout el mismo trimestre del recorte de pagos (Capítulo 3) suele ser dos migraciones a la vez. Este cuaderno no lo exige.

## 3. Consistencia, CAP y PACELC en el mostrador

El comprador cree que hay una sola verdad: “pagué, el pedido existe, el stock bajó, el vendedor se enteró”. En un proceso con una transacción (monolito clásico, Capítulo 3) casi es cierto. En distribución, **cada dueño de datos** confirma lo suyo. El sistema es correcto si las **inconsistencias transitorias** están acotadas y son observables.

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

No compares `updated_at` de dos bases para resolver conflictos de stock. Usa versiones de agregado, timestamps del log, o “el dueño gana” (el legado de inventario es maestro; tu `stock_snapshots` es caché). El Capítulo 3 ya prohibió dos escritores; este capítulo prohíbe **arbitraje por reloj local**.

## 5. Outbox, saga y compensación

Tres patrones que aparecen juntos en el checkout. No son adornos: son la respuesta a “ya no hay una transacción que cubra pedido + cobro + stock + correo”.

### El problema de la doble escritura

Checkout escribe `orders` y publica `OrderPaid` en el broker en dos I/O. Si el proceso muere en medio: pedido sin evento, o evento sin pedido. Los consumidores no pueden fiarse. El **outbox** mete el evento en **la misma transacción** que el estado:

1. Transacción local: `UPDATE orders` + `INSERT outbox`.
2. Un publicador lee el outbox, publica, marca enviado.
3. El publicador es idempotente (la misma fila no se publica como dos hechos distintos; el consumidor sigue siendo idempotente).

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

En un monolito modular el outbox puede ser una tabla por módulo (`payments.outbox`, `checkout.outbox`). Al extraer el servicio de pagos (Capítulo 3), el patrón **viaja con el servicio**; no lo inventes en el broker.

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

Anti-patrones: saga que cruza diez servicios para un CRUD; compensación que intenta “rollback” de un email ya leído; orquestador que además escribe las tablas de todos (vuelta al monolito, Capítulo 3, con extra de red).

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

Fail-fast no es grosería: es no convertir un incidente de la pasarela en un incidente de **todo** el monolito (Capítulo 3, aislamiento de fallo). El Capítulo 5 hablará de timeouts y reintentos también en APIs de producto; aquí el foco es **dependencias de checkout**.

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

Los eventos no exigen microservicios. Un **monolito modular** gana mucho con outbox interno y un worker: desacopla SMTP y informes sin red entre módulos de negocio. Extraer pagos (Capítulo 3) convierte algunas llamadas in-process en comandos síncronos **más** eventos de integración. El error es fingir distribución **dentro** del mismo proceso (RPC interno) o, al revés, extraer servicios y seguir con doble escritura a una cola “a ojo”.

Guía corta:

- Módulos en un proceso: API interna + transacción local; outbox para lo que cruza tiempo (mails, búsqueda).
- Servicios extraídos: dueño de datos + eventos de integración o API (Capítulo 5) + breaker en lo síncrono + saga donde hay compensación.
- Legado de inventario: anti-corruption layer; no publiques los eventos **del legado** como si fueran tuyos; traduce a `StockCommitted` propio.
- Modernizar el maestro de stock o partir el lodazal histórico es Capítulo 11, no una cola nueva.

**ADR-018 sustituida.** El Capítulo 2 dejó el cobro síncrono y el stock “abierto”. Tras las secciones 1 y 5, el registro vigente es: reservar stock **antes** de capturar; `OrderPaid` (outbox) para correo, envío y comisión. La versión del Capítulo 2 no se borra: queda **sustituida**, con el motivo “el invariante no vender de más no admite aplazamiento opaco”. El laboratorio de abajo te pide reescribir esa ADR.

## Resumen del capítulo

1. Síncrono y asíncrono se eligen por **respuesta al usuario**, **acoplamiento temporal** e invariantes; no por catálogo de tecnología.
2. **Comando, evento de dominio, evento de integración y notificación** no son sinónimos; el payload estable es un contrato (Capítulo 5).
3. **Pub/sub** sirve al fan-out con poca retención; el **log** sirve al replay y a varios consumidores de la misma historia.
4. Event sourcing es persistencia opcional; se puede ser orientado a eventos con CRUD y outbox.
5. CAP y PACELC se traducen a políticas de checkout, caché de catálogo y “qué hacemos si el legado no responde”.
6. La entrega es **al menos una vez**: idempotencia por clave, unicidad en consumidores, orden por clave no global.
7. El **outbox** elimina la doble escritura; la **saga** coordina transacciones locales con **compensaciones** de negocio, no con undo mágico.
8. El **Circuit Breaker** del Capítulo 1 envuelve llamadas síncronas a pasarela y legado; los consumidores usan retry, pausa y DLQ.
9. El fallo **parcial** es el caso normal: timeouts, backoff con jitter, DLQ con alerta, degradación explícita.
10. Los eventos complementan el espectro del Capítulo 3; no sustituyen dueños de datos ni un plan de modernización (Capítulo 11).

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

## Laboratorio práctico: checkout del marketplace por eventos

**Objetivo:** diseñar el flujo de **confirmar pedido** del marketplace B2C (comprador, pasarela, inventario legacy, envío, correo) combinando síncrono, outbox, saga y DLQ, sobre los módulos o servicios que decidiste en el Capítulo 3.

### Pasos

1. **Separar el camino del comprador**  
   Lista qué debe ser síncrono en la petición HTTP (`placeOrder`) y qué puede ser evento posterior. Incluye cobro, reserva de stock, correo, comisión de vendedor y alta de envío.

2. **Contratos**  
   Redacta 2–3 eventos de integración (`OrderPaid`, `StockCommitted` o `ShipmentScheduled`) en YAML: campos mínimos, `idempotencyKey` o clave natural, versión. Nada de filas SQL internas.

3. **Saga**  
   Elige orquestación o coreografía (o híbrido: orquestar cobro+stock, coreografiar correo y comisión). Escribe las **compensaciones** reales (reembolso, cancelación de reserva). Si una compensación no existe (paquete ya en camión), cambia el orden de los pasos.

4. **Outbox y consumidores**  
   Dibuja quién escribe el outbox, quién publica, quién consume. Marca idempotencia en cada consumidor (unique `orderId` en envíos, etc.).

5. **Fallos**  
   Tabla de cuatro filas: pasarela 503, legado lento, SMTP caído, JSON mal formado. Para cada una: breaker / retry / DLQ / mensaje al comprador. Incluye un Circuit Breaker hacia la pasarela con timeout explícito.

6. **Mini-ADR**  
   Una decisión: “reserva de stock antes de captura” o “captura y compensación si no hay stock”, con alternativa descartada y efecto en CAP/PACELC.

### Criterios de autoevaluación

- [ ] El comprador no espera el SMTP ni el transportista en la petición de pago.
- [ ] No hay doble escritura pedido/evento: hay outbox o una transacción equivalente descrita.
- [ ] Cada consumidor declara clave de idempotencia o unicidad.
- [ ] Las compensaciones son hechos de negocio, no “undo” de un email.
- [ ] La tabla de fallos distingue error transitorio, venenoso y degradación visible.
- [ ] El inventario legacy sigue siendo maestro; no has inventado un event store del legado.

Entrega sugerida: `imagenes/lab04-checkout-eventos.md` con YAML, mermaid de saga y la ADR.

### Ejemplo trabajado (referencia)

**Síncrono en `placeOrder`:** validar carrito (módulo catálogo, in-process o API), **reservar** en el adaptador de inventario, **cobrar** en pasarela con breaker (timeout 2 s) e idempotency key `order_{id}_charge`, persistir `orders` + outbox `OrderPaid` en una transacción. Respuesta al comprador: pagado o error.

**Asíncrono:** consumidor de notificaciones (correo), consumidor de envíos (`ScheduleShipment`), consumidor de comisiones. Log o cola durable según cuántos consumidores deban hacer replay.

**Saga (orquestación corta):** si el cobro OK y luego `commitReservation` falla, comando `RefundPayment` (compensación) y estado `ReembolsoPendiente`. No se programa envío. Correo de “no pudimos completar” sale del outbox, no del request.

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
| **Evento de integración** | Hecho estable y versionado para otros contextos. |
| **Idempotencia** | N aplicaciones dejan el mismo estado que una. |
| **Log de eventos** | Secuencia append-only con offset por consumidor y replay. |
| **Offset** | Posición de un consumidor en el log. |
| **Orquestación** | Saga con un coordinador que envía comandos y espera respuestas. |
| **Outbox** | Tabla transaccional de eventos a publicar; evita doble escritura. |
| **PACELC** | Extiende CAP: sin partición, dilema latencia vs consistencia. |
| **Pub/sub** | Fan-out de mensajes a suscriptores; retención típicamente corta. |
| **Replay** | Volver a leer eventos desde un punto para reconstruir o recuperar. |
| **Saga** | Secuencia de transacciones locales con compensaciones, sin 2PC. |
| **Staleness** | Desfase aceptado de una lectura (caché, proyección, réplica). |

## Lecturas recomendadas

- Martin Kleppmann — *Designing Data-Intensive Applications* (logs, replicación, consistencia en lenguaje de sistemas).
- Gregor Hohpe, Bobby Woolf — *Enterprise Integration Patterns* (mensajería, pub/sub, comandos, correlación).
- Chris Richardson — *Microservices Patterns* (outbox, saga, dual write; encaje con el recorte del Capítulo 3).
- Michael T. Nygard — *Release It!* (Circuit Breaker, timeouts, estabilidad en producción).
- Vaughn Vernon — *Implementing Domain-Driven Design* (eventos de dominio frente a integración; contextos).
- Pat Helland — “Life beyond Distributed Transactions” (por qué no hay 2PC de negocio y qué queda: sagas y hechos).

**Anterior:** [Capítulo 3](capitulo_03.md) — Monolito, monolito modular y microservicios

**Siguiente:** [Capítulo 5](capitulo_05.md) — APIs, integración y ecosistemas
