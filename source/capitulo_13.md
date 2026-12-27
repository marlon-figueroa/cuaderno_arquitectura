---
chapter: 13
part: ia_calidad_seguridad
status: complete
---

# Cap. 13: Observabilidad, confiabilidad y calidad continua

## Objetivos de aprendizaje

Al terminar este capítulo deberías poder:

- Distinguir **logs**, **métricas** y **trazas**, y explicar por qué las tres se necesitan para diagnosticar el checkout de un marketplace B2C.
- Diseñar **correlación de peticiones** (`traceId`, `orderId`) a través de HTTP, Circuit Breaker y eventos (Capítulo 5).
- Formular **SLI**, **SLO** y **SLA**, calcular un **presupuesto de error** y decidir qué cambia cuando se agota.
- Relacionar señales de observabilidad con el **Circuit Breaker** (Capítulo 1) y con consumidores asíncronos (lag, reintentos, *dead letter*).
- Distinguir el **presupuesto de diseño** de p95 del Capítulo 10 del **SLO** de latencia de este capítulo, y saber cuál se usa para diseñar y cuál para operar.
- Redactar un **postmortem corto** ligado a un SLO: qué se rompió, SLI, presupuesto quemado, cinco porqués y acciones con dueño.
- Definir **gates** de calidad, **contract tests** y un experimento de **caos ligero** en staging, no como sabotaje de producción.
- Proponer un **tablero mínimo** con tres SLO del marketplace y alertas ligadas a síntomas de usuario, no a CPU suelta.

## 1. Observabilidad: logs, métricas y trazas

**Monitoreo** clásico pregunta “¿el disco está lleno?”. **Observabilidad** pregunta “¿por qué este pedido no se cobró y el comprador vio un error?”. Se logra instrumentando el sistema para que un estado interno desconocido se infiera desde **señales externas**: logs, métricas y trazas. En arquitectura, observabilidad es un atributo de calidad (Capítulo 1) tan diseñable como la latencia: si no hay correlación ni cardinalidad pensada, el día del incidente solo queda SSH y conjetura.

El marketplace B2C del Capítulo 1 —SPA, API, PostgreSQL, cola, worker, pasarela— falla de formas **parciales**: el catálogo responde, el cobro no; la API acepta el pedido, el correo no sale; el Circuit Breaker se abre y el usuario ve un mensaje genérico. Sin las tres señales, cada equipo mira su caja y declara “en mi lado está verde”.

![Figura 10.1 — Logs, metricas y trazas convergen en correlacion (traceId, pedido, usuario) y alimentan SLI, SLO y SLA.](imagenes/fig10_pilares_observabilidad.svg)

### Las tres señales

| Señal | Qué representa | Buen uso en el checkout | Mal uso típico |
|-------|----------------|-------------------------|----------------|
| **Log** | Evento discreto con contexto | “PaymentIntent creado”, “callback rechazado”, “reembolso por soporte” | `console.log` del carrito completo; PII; mensajes sin `orderId` |
| **Métrica** | Agregado numérico en el tiempo | Tasa de cobros OK, p95 de `/checkout`, profundidad de cola | Un millón de series por `userId`; CPU como único alerta |
| **Traza** | Grafo de spans de *una* petición o transacción | SPA → API → pasarela → publicación de evento | Un span de 4 segundos sin hijos; sin `traceparent` hacia el worker |

Las tres se complementan. La métrica dice *cuánto* duele (el SLO se cae). La traza dice *dónde* (el span de la pasarela). El log dice *qué* decidió el código (firma de webhook inválida, stock insuficiente). El Capítulo 12 exige evidencia de auditoría: esa evidencia *es* un log (o un evento) con identidad, no un pantallazo.

### Logs estructurados

Un log útil es un documento pequeño, estable y consultable: nivel, mensaje, `service`, `traceId`, `spanId`, `orderId`, `userId` seudonimizado si hace falta, código de error de negocio. Texto libre como única carga impide agregar. Campos sensibles (dirección, token, PAN —que no debería existir, Capítulo 12) no se registran; se enmascaran o se omiten.

```typescript
logger.info("checkout.payment_intent.created", {
  service: "checkout",
  traceId,
  orderId,
  amount: amount.cents,
  currency: amount.currency,
  paymentProvider: "acme_pay",
});
```

Niveles: `debug` no vive en producción por defecto; `info` narra transiciones de negocio; `warn` es degradación (Circuit Breaker semiabierto); `error` es fallo que el usuario o un SLO notará. Si todo es `error`, nada es alerta.

### Métricas: RED, USE y métricas de negocio

Dos vocabularios útiles:

- **RED** (Rate, Errors, Duration) para servicios request/response: peticiones por segundo, tasa de error, latencia (p50/p95/p99).
- **USE** (Utilization, Saturation, Errors) para recursos: CPU, conexiones a PostgreSQL, saturación de la cola.

El checkout necesita además **métricas de negocio**: `checkout_success_total`, `checkout_failure_total{reason}`, `payment_callback_rejected_total`. Son SLI en espera. Las etiquetas (`reason`, `provider`, `region`) deben ser de **baja cardinalidad**. `userId` o `orderId` como etiqueta de métrica revienta el backend de series temporales; esos identificadores van al log y a la traza.

### Trazas e instrumentación

Una **traza** agrupa **spans** (unidades de trabajo) con padre-hijo. El span de `POST /checkout` tiene hijos: recálculo de precios, `CreatePaymentIntent`, `INSERT` de pedido, `publish OrderPlaced`. El estándar de facto de propagación es **OpenTelemetry** y el encabezado `traceparent` (W3C). El código de negocio no implementa un tracer casero si puede usar el SDK del lenguaje.

Muestreo: en desarrollo, 100 %. En producción, muestreo **head** o **tail** según presupuesto. Los errores y los cobros fallidos merecen muestreo privilegiado: perder la traza del 1 % que falla es perder el caso de uso de observabilidad.

## 2. Correlación de peticiones y contexto distribuido

El comprador no vive en un solo proceso. La misma compra cruza navegador, gateway, Checkout, Circuit Breaker, pasarela, bus de eventos y worker de correo. **Correlación** es el acuerdo de que todas esas piezas llevan el mismo `traceId` (técnico) y, cuando ya existe, el mismo `orderId` (negocio).

<!-- figura: Correlación de peticiones en el checkout -->
```mermaid
flowchart LR
  spa[SPA]
  api[API Checkout]
  cb[Circuit Breaker]
  pay[Pasarela]
  bus[Bus de eventos]
  worker[Worker]
  spa -->|traceId| api
  api --> cb --> pay
  api -->|mismo traceId| bus --> worker
```

### Propagación síncrona y asíncrona

- **HTTP**: el gateway genera o reenvía `traceparent`. Cada cliente HTTP interno lo reinyecta. El Circuit Breaker **no** debe crear un `traceId` nuevo: envuelve el span, no borra el contexto.
- **Eventos (Capítulo 5)**: el envelope del mensaje incluye `traceId`, `spanId` padre y `orderId`. El consumidor crea un span hijo, no una traza huérfana. Así el correo que llegó tarde se une al cobro de hace doce minutos.
- **Callbacks de pasarela**: el webhook llega **sin** el `traceId` original. Diseño: persistir `providerRef` / `orderId` / `traceId` (o al menos `orderId`) al crear el PaymentIntent, para **reanudar** la correlación al recibir el callback. Si no, el cobro asíncrono es un agujero negro.

### Correlación del webhook de pago

El callback es el tramo más fácil de perder. La pasarela no reenvía `traceparent`. El POST llega minutos después, a veces duplicado o fuera de orden respecto al timeout. Si el handler solo escribe `paid`, soporte ve un pedido cobrado sin traza. El Capítulo 12 exige verificar firma; este capítulo exige que el hecho vuelva a unirse al `orderId`.

Diseño mínimo del puente:

1. Al crear el PaymentIntent se persiste `orderId`, `providerRef`, `traceId` original (si existía), monto recalculado y estado `intent_created`. Esa fila es el **puente**. Sin ella el webhook no tiene a quién preguntar.
2. El webhook se autentica (firma o mTLS, Capítulo 12) *antes* de tocar el estado. Un callback rechazado incrementa `payment_callback_rejected_total` y no crea traza de negocio. El cuerpo completo no se registra: PAN, dirección y token de tarjeta no son campos de observabilidad.
3. El handler busca el puente por `providerRef`. Si no hay fila, el evento va a **cuarentena** (`payment_callback_orphan_total`). No se inventa un pedido ni se marca pagado “por si acaso”.
4. Se abre un span nuevo **ligado** al `traceId` guardado. Si el span padre del checkout ya cerró, OpenTelemetry permite un *link*, no un hijo fingido. El log `checkout.payment_callback.accepted` lleva `orderId`, `providerRef` y el `traceId` original.
5. Idempotencia: el segundo webhook con el mismo `providerRef` y el mismo estado no vuelve a marcar pagado ni a publicar `OrderPaid`. Se cuenta `payment_callback_duplicate_total`. En al-menos-una-vez (Capítulo 5), el duplicado es esperado; el doble cobro no lo es.
6. Si el checkout hizo timeout y dejó `payment_pending`, el webhook es quien cierra el SLI de **confirmar cobro**. El SLI de **aceptar pedido** ya se midió en el POST. Partir los dos SLI evita contar el timeout como éxito y el webhook como un segundo checkout.

<!-- figura: Correlación del webhook de pago -->
```mermaid
sequenceDiagram
  autonumber
  participant Api as Checkout
  participant Pay as Pasarela
  participant Store as Puente de pago
  participant Hook as Webhook
  participant Bus as Eventos
  Api->>Pay: CreateIntent orderId
  activate Pay
  Pay-->>Api: providerRef
  deactivate Pay
  Api->>Store: guardar orderId providerRef traceId
  Note over Pay,Hook: minutos despues, sin traceparent
  Pay->>Hook: callback firmado
  activate Hook
  Hook->>Store: buscar providerRef
  Store-->>Hook: orderId y traceId original
  Hook->>Hook: reanudar correlacion
  Hook->>Bus: OrderPaid con traceId
  deactivate Hook
```

Sin ese puente, el Capítulo 5 deja el cobro asíncrono desacoplado y este capítulo no puede unir el 5xx del POST con el callback que sí cobró. El tablero de un `orderId` muestra tres instantes: POST, timeout o respuesta síncrona, y callback. Si el callback no aparece, la correlación está rota aunque la CPU esté verde.

Caso frecuente: el comprador ve error, reintenta, y el primer intento sí se cobró. Con puente, el checkout consulta el estado por `orderId` antes de cobrar otra vez; la métrica `checkout_retry_after_timeout_total` cuenta esa historia. La cuarentena no es un buzón eterno: un job con SLO propio (99 % de huérfanos resueltos en menos de 15 min) concilia `providerRef` contra la pasarela. Cobro sin pedido es incidente de dinero; pedido sin cobro sigue `payment_pending`. El SLI de frescura del correo no cubre un cobro huérfano.

```typescript
type EventEnvelope<T> = {
  name: string;
  payload: T;
  orderId: string;
  traceId: string;
  parentSpanId: string;
  occurredAt: string;
};
```

Sin envelope, el Capítulo 5 deja consumidores desacoplados *y* inobservables. El desacoplamiento temporal no autoriza a perder el hilo.

### Identificadores que importan

| Identificador | Para quién | Dónde viaja |
|---------------|------------|-------------|
| `traceId` | Operación, SRE | Cabeceras, logs, spans, envelope |
| `spanId` | Relación padre-hijo | Trazas |
| `orderId` | Negocio, soporte, auditoría | API, BD, eventos, logs |
| `userId` / sujeto | Seguridad (Capítulo 12), soporte | Token, logs con cuidado de PII |
| `providerRef` | Conciliación con la pasarela | Tabla de pagos, callback |

Soporte no pide `traceId` al comprador. El correo de confirmación o la pantalla de error puede mostrar un **código de incidencia** derivado de `orderId` o de un `incidentId` corto. El tablero de operaciones busca por `orderId` y obtiene la traza.

### Cardinalidad, costes y privacidad

Observabilidad tiene trade-offs de **coste** y de **GDPR** (Capítulo 12). Retener traces crudos con direcciones de envío treinta días puede violar minimización. Diseño: campos explícitos, TTL por tipo de señal (métricas largas, traces cortas, logs de auditoría más largos si hay obligación), y muestreo. Un log de depuración que imprime el webhook completo de la pasarela es a la vez riesgo PCI/PII y ruido.

## 3. SLI, SLO, SLA y presupuesto de error

Sin objetivo numérico, “el checkout está inestable” es una opinión. Google SRE popularizó un vocabulario que la arquitectura puede usar sin copiar la organización de Google:

- **SLI** (*Service Level Indicator*): medida cuantitativa del servicio, desde el punto de vista del usuario o de un contrato interno. Ejemplo: proporción de `POST /checkout` que terminan en pedido pagado o en fallo de negocio *explícito* (stock), no en 5xx ni en timeout.
- **SLO** (*Service Level Objective*): objetivo interno sobre un SLI, en una ventana. Ejemplo: 99,5 % de éxitos de cobro en 30 días para el checkout autenticado.
- **SLA** (*Service Level Agreement*): compromiso **externo** (vendedores, pasarela, clientes enterprise) con consecuencias. El SLA es más conservador que el SLO: se promete menos de lo que se persigue internamente.

El **presupuesto de error** es `1 − SLO`. Si el SLO de disponibilidad del checkout es 99,5 % en 30 días, hay un 0,5 % de “fallo permitido” para deploys, experimentos y la realidad. No es un permiso para ser chapucero: es un **recurso finito** que gobierna si se sigue entregando features o se congela para confiabilidad.

### Tres SLI del marketplace (plantilla)

| Perspectiva | SLI | Cómo se mide | SLO inicial (ejemplo didáctico) |
|-------------|-----|--------------|----------------------------------|
| **Disponibilidad del cobro** | Éxito de checkout | `checkout_success / (success + infra_failure)` en 30 días | 99,5 % |
| **Latencia percibida** | p95 de `POST /checkout` hasta respuesta al SPA | Histograma del servidor (o RUM si hay acuerdo) | p95 < 800 ms |
| **Frescura asíncrona** | Correo o evento de confirmación | `now − order.paidAt` en el worker; o lag del consumidor | 99 % de confirmaciones en < 2 min |

Estos números **no** son universales. Un marketplace de picos 11.11 puede pactar un SLO más laxo en catálogo y uno estricto en cobro. El catálogo puede degradar; el cobro no marca pagado si la pasarela no confirma (Capítulo 12).

### Presupuesto de diseño y SLO de latencia

El [Capítulo 10](capitulo_10.md) partió **p95 < 800 ms** de `POST /checkout` en tramos: BFF, sesión, stock, precio, pasarela, persistencia y holgura. Ese reparto es un **presupuesto de diseño**: dice cuántos milisegundos le quedan a cada salto *antes* de construir, y justifica réplicas, timeouts y techos de origen. El SLO de este capítulo es otra pieza: un **objetivo de cumplimiento** sobre el SLI medido en una ventana (30 días, o 6 h en campaña). El presupuesto de diseño puede cumplirse en el *load test* y el SLO quemarse en producción si la pasarela publica 400 ms y un día entrega 900.

No se copian los 800 ms al tablero como umbral de alerta de cada petición. El SLI de latencia pregunta qué proporción de checkouts autenticados termina bajo el p95 pactado, o si el p95 de la ventana supera 800 ms. Un checkout de 1 200 ms no es por sí solo un incidente; una hora con p95 de 1 200 ms sí consume presupuesto. El Capítulo 10 dimensionó capacidad para que el presupuesto de diseño sea alcanzable. Este capítulo decide qué pasa cuando deja de alcanzarse: alerta por síntoma, freeze o cobro asíncrono.

Si el span de pasarela se lleva 700 ms, el SLO de 800 ms ya no es un problema de pods. La ADR del Capítulo 10 (timeout, cupo o `payment_pending`) se reabre con el presupuesto de error de este capítulo. Medir el p95 sin el desglose de tramos convierte el SLO en un número huérfano: se sabe que duele, no qué tramo hay que negociar. El histograma del BFF y el span de pasarela son el puente entre los dos capítulos. El p95 de diseño es el techo que se prometió al construir; el SLO es la promesa que se vigila al operar.

### Presupuesto de error y política

<!-- figura: SLI, SLO y presupuesto de error -->
```mermaid
flowchart TB
  sli[SLI medido]
  slo[SLO objetivo]
  budget[Presupuesto de error]
  sli --> slo
  slo --> budget
  budget -->|queda presupuesto| ship[Seguir entregando]
  budget -->|agotado| freeze[Priorizar confiabilidad]
```

Política mínima, escrita como mini-ADR:

1. Cada día (o cada hora en campaña) se calcula el presupuesto restante de los SLO de checkout.
2. Si queda presupuesto, los deploys siguen el ritmo habitual (con canary, sección 5).
3. Si se consume (incidentes, mala release, pasarela caída), se **prioriza** confiabilidad: freeze de features no urgentes, postmortem, trabajo en Circuit Breaker, timeouts, capacidad, tests.
4. El presupuesto **no** se usa para silenciar alertas ni para negociar a la baja un SLA ya firmado con vendedores.

El SLO se revisa con producto: un 99,99 % en un servicio que depende de una pasarela con 99,9 % publicado es autoengaño. El SLO del checkout debe **componer** dependencias: si Payments está en el camino crítico síncrono, su disponibilidad limita la tuya. Por eso a veces el diseño pasa a cobro asíncrono (`payment_pending`) y el SLI se parte: “aceptar pedido” vs “confirmar cobro”.

### SLA frente a SLO

El SLA con un vendedor grande (“la comisión se liquida en 48 h”) es un contrato. El SLO interno de liquidación puede ser 24 h al 99 %. Operaciones alerta por el SLO, no cuando el abogado ya tiene un incumplimiento. El Capítulo 12 añade SLA implícitos legales (plazos de respuesta a derechos GDPR): también merecen SLI (tiempo hasta exportar el expediente), no solo un buzón de correo.

> **Detén y diseña.** Redacta el SLI de cobro en una fórmula (`éxitos / (éxitos + fallos de infra)`). ¿El “sin stock” entra en el denominador? Justifica en una línea.

## 4. Circuit Breaker, eventos y señales que deben existir

El Capítulo 1 presentó el Circuit Breaker; el 4, la arquitectura orientada a eventos. Este capítulo dice **qué hay que ver** cuando esos patrones actúan. Un patrón sin métricas es un rumor.

### Circuit Breaker observable

| Estado | Métrica / log / traza | Qué decide el operador |
|--------|----------------------|------------------------|
| Cerrado | Tasa de error hacia la pasarela, p95 | Baseline; alerta si sube sin abrir el breaker |
| Abierto | `circuit_open` = 1; fail-fast count; span marcado | ¿La pasarela está caída o el umbral es agresivo? |
| Semiabierto | Contador de pruebas, éxitos/fallos | ¿Se recupera o hay que volver a abrir? |

Cuando el breaker abre, el usuario recibe un error controlado o un “reintente en un momento”. El pedido **no** queda como pagado (fallar seguro, Capítulo 12). Se emite `PaymentFailed` o se deja `payment_pending` según el diseño. La traza muestra el span de fail-fast **sin** llamada a la pasarela (ahí se ve que el patrón funciona) o con timeout (ahí se ve que el umbral tardó).

```typescript
circuitBreaker.on("open", () => {
  metrics.gauge("payments.circuit_state", 1, { target: "acme_pay" });
  logger.warn("payments.circuit.open", { traceId, target: "acme_pay" });
});
```

Reintentos: métrica `payment_retry_total`. Sin tope ni backoff, el RED de la pasarela se convierte en un ataque accidental de denegación (categoría D de STRIDE). Observabilidad y seguridad se dan la mano: ver los reintentos es el control detectivo.

### Eventos, lag y dead letter

Consumidores asíncronos tienen SLI propios:

- **Lag**: diferencia entre el offset o timestamp más reciente del tópico y lo que el worker ha procesado. Lag alto con CPU baja es bloqueo o deadlock; lag alto con errores es bug o pasarela de correo caída.
- **Tasa de procesamiento** y **errores de handler**.
- **Dead letter queue (DLQ)**: mensajes que agotaron reintentos. Una DLQ que crece es un SLO de frescura roto *y* un riesgo de negocio (correo de envío no sale).
- **Idempotencia**: contador de duplicados detectados. En al-menos-una-vez (Capítulo 5), duplicar el correo es molesto; duplicar un cobro es incidente de seguridad financiera. El handler debe ser idempotente **y** medirse.

Correlación: el span del worker es hijo del `traceId` del checkout. El tablero de un `orderId` muestra el cobro síncrono y el correo asíncrono en la misma línea de tiempo. Eso es el puente real entre los capítulos 1, 5 y 13.

### Degradación visible

Catálogo en caché, cobro no. Búsqueda lenta, checkout intacto. Cada degradación debe ser una **bandera** (`checkout.degraded = payments_unavailable`) expuesta como métrica y, si afecta al usuario, como mensaje honesto. Esconder la degradación para “no alarmar” agota el presupuesto de error en silencio.

## 5. Calidad continua: gates, contract tests y el camino a producción

**Calidad continua** significa que cada cambio demuestra, de forma automática y repetible, que no empeora los contratos ni los SLO que importan. No es “más tests unitarios” en abstracto: es una cadena de evidencias alineada con el checkout.

<!-- figura: Gates de calidad hacia producción -->
```mermaid
flowchart LR
  commit[Commit]
  unit[Tests unitarios]
  contract[Contract tests]
  sast[SAST]
  canary[Canary]
  sloCheck[Chequeo SLO]
  prod[Produccion]
  commit --> unit --> contract --> sast --> canary --> sloCheck --> prod
```

### Gates de CI y CD

Un **gate** es una condición que detiene el avance. Ejemplos alineados con los capítulos 9 y 10:

- Tests unitarios y de recálculo de precios (integridad T de STRIDE).
- **Contract tests** entre Checkout y Payments, y entre Checkout y el esquema de `OrderPlaced`.
- SAST/SCA y detección de secretos (Capítulo 12).
- Umbral de cobertura en el módulo de cobro, no en el 100 % cosmética del monolito.
- En CD: canary del 5 % del tráfico de checkout; comparación de SLI (error ratio, p95) contra el baseline; **promoción o rollback** automático si el canary consume presupuesto demasiado rápido.

El gate de “chequeo SLO” en producción no espera 30 días: usa una ventana corta (1 h, 6 h) como **proxy** y el presupuesto acumulado. Un canary que duplica errores en quince minutos se detiene aunque el SLO de 30 días aún “se vea bien”.

### Contract tests

En un marketplace, Checkout no posee la pasarela ni el consumidor de envíos. Un **contrato** (Pact, esquemas AsyncAPI/JSON Schema, OpenAPI) fija:

- Requests: `CreateIntent` con `orderId`, `amount`, `currency`, `Idempotency-Key`.
- Respuestas: estados que el Circuit Breaker y el dominio saben mapear (`ok`, `retryable`, `business_decline`).
- Eventos: campos obligatorios `orderId`, `traceId`, `name`; **sin** PII sobrante (Capítulo 12).

El productor publica el contrato; el consumidor verifica que aún puede leerlo. Eso es calidad de **integración** sin un entorno gigante en cada PR. Complementa, no sustituye, un test de staging contra la pasarela **sandbox**.

```json
{
  "$id": "https://marketplace.example/events/OrderPaid/v1",
  "type": "object",
  "required": ["orderId", "traceId", "name", "occurredAt"],
  "properties": {
    "orderId": { "type": "string", "minLength": 1 },
    "traceId": { "type": "string", "minLength": 1 },
    "name": { "const": "OrderPaid" },
    "email": { "description": "prohibido: PII en el bus" }
  },
  "additionalProperties": true
}
```

El CI del consumidor falla si falta `traceId` o si aparece `email`. Eso es el contrato del [Capítulo 6](capitulo_06.md) aplicado a eventos.

> **Detén y diseña.** Nombra un campo que **rompería** el contrato de `OrderPaid` si lo quitas mañana (`traceId`, `orderId`, `name`) y quién es el consumidor que fallaría.

### Canary, feature flags y observabilidad

Un flag `new_tax_engine` sin métrica `checkout_success{flag}` es un experimento ciego. El diseño incluye dimensión de flag en el SLI (baja cardinalidad: `on`/`off`). El rollback es una decisión de presupuesto de error, no de opinión en el chat.

## 6. Caos ligero y validación de hipótesis

**Ingeniería del caos** no es apagar producción un viernes para “ver qué pasa”. Es un experimento con **hipótesis**, alcance, aborto y aprendizaje, habitualmente en staging o en un porcentaje mínimo muy controlado. El objetivo es comprobar que los patrones de los capítulos 1 y 4 *existen de verdad*: timeouts, breaker, reintentos acotados, degradación, alertas.

Hipótesis de ejemplo (checkout):

- “Si la pasarela sandbox añade 3 s de latencia, el Circuit Breaker abre antes de saturar el pool de conexiones y el SLI de checkout registra fallos de infraestructura, no pedidos marcados como pagados.”
- “Si el worker de correo se pausa 10 min, el lag aumenta, el SLO de frescura se quema, y al reanudar no hay duplicados de envío gracias a la idempotencia.”

Reglas de diseño del experimento:

- Entorno: staging con datos sintéticos, o game day anunciado. No se inyecta fallo en cobros reales de compradores.
- Aborto: métrica de guarda (`checkout_success` en staging, o tráfico canary); tiempo máximo.
- Observabilidad lista *antes*: tablero de la sección 7 abierto, traces muestreadas al 100 % durante el ejercicio.
- Resultado: el breaker no existía, el umbral era inútil, o la alerta no disparó. Eso entra en el backlog (y en el modelo STRIDE categoría D).

Ficha de experimento (rellénala en el laboratorio, paso 6):

| Campo | Ejemplo (pasarela lenta en staging) |
|-------|-------------------------------------|
| **Hipótesis** | Con +3 s de latencia sandbox, el breaker abre y no se marca `Pagado` |
| **Inyección** | Delay en el *stub* de Payments; no en la pasarela real |
| **Alcance** | Staging, 10 min, tráfico sintético |
| **Métricas guarda** | `checkout_success`, pods de checkout, errores 5xx |
| **Criterio de aborto** | `checkout_success` < 80 % o más de 10 min |
| **Resultado esperado** | Fail-fast; traza sin `order.paid`; alerta de breaker |
| **Aprendizaje** | Umbral, timeout o alerta que faltaba (backlog) |

Caos ligero **no** incluye técnicas de ataque, saturación de terceros reales ni evasión de controles. La pasarela de producción no es un objeto de laboratorio.

## 7. Tablero mínimo y alertas del marketplace

Un tablero que no cabe en una pantalla no se usa en un incidente. El mínimo viable del checkout:

1. **SLI de cobro**: éxito vs fallo de infraestructura, presupuesto de error restante (30 días y 6 h).
2. **Latencia**: p50/p95/p99 de `POST /checkout` y del span de pasarela.
3. **Dependencia**: estado del Circuit Breaker, tasa de error hacia Payments, timeouts.
4. **Asíncrono**: lag del consumidor de `OrderPlaced`, tamaño de DLQ, tiempo hasta confirmación.
5. **Calidad de release**: versión canary vs estable, tasa de error por versión.
6. **Seguridad operativa** (enlace con Capítulo 12): callbacks de pago rechazados, picos de 401/403, no un IDS improvisado.

Alertas por **síntoma** (el usuario no cobra, el correo no sale, el breaker está abierto más de N minutos), no por causa primaria incierta (CPU 70 %). Cada alerta tiene runbook de una página: qué SLO toca, qué traza buscar, cuándo escalar a la pasarela, cuándo rollback.

Consulta mínima del panel 1 (PromQL conceptual; el nombre de la métrica es tuyo):

```promql
# SLI de cobro: ratio de éxitos en 5 m (baja cardinalidad)
sum(rate(checkout_requests_total{result="ok"}[5m]))
/
sum(rate(checkout_requests_total[5m]))
```

Sustituye el nombre por el de tu instrumento. Lo que importa es el **ratio**, no un umbral de CPU. Un Log Insights equivalente: cuenta de `event=checkout_failed` correlacionada por `traceId`, no un grep de “error” en texto libre.

Soporte y producto pueden tener un tablero distinto: conversiones, funnels, tickets. No mezclar 40 gráficos. La arquitectura define las **señales de servicio**; negocio define las de funnel. El `orderId` las une.

## 8. Postmortem corto ligado a SLO

Un incidente sin postmortem se repite. Un postmortem sin SLO se convierte en crónica de CPU. El de este cuaderno es **corto**: una página, 48 h, anclado al SLI que el usuario notó. No busca culpables: busca qué presupuesto se quemó, qué control no actuó y qué acción cambia el sistema.

### Plantilla

| Campo | Qué se escribe | Qué no se escribe |
|-------|----------------|-------------------|
| **Qué se rompió** | Síntoma de usuario y ventana (hora de inicio y de fin, zona) | “Hubo inestabilidad” |
| **SLI afectado** | Fórmula, valor durante el incidente, valor de la ventana | Un pantallazo de Grafana sin número |
| **Presupuesto quemado** | Puntos del presupuesto de 30 días (o de 6 h en campaña) | “Se consumió bastante” |
| **Cinco porqués** | Cadena causal hasta un control, un umbral o un contrato | “Error humano” como último porqué |
| **Acciones** | Dueño, fecha, criterio de hecho (métrica, test, ADR) | “Mejorar el monitoreo” |

Cada porqué debe comprobarse con una traza, un log o una métrica del tablero mínimo. Si el tercero es “el breaker no abrió”, el cuarto pregunta por umbral o timeout; el quinto llega a una decisión de diseño. Las acciones se clasifican en **contención**, **corrección** y **detección**. Sin dueño no entra. “Más paneles” no entra si el tablero mínimo ya existía.

### Ejemplo: pasarela lenta, breaker que no abrió

**Qué se rompió.** Durante 12 minutos, `POST /checkout` devolvió 5xx o timeout. El comprador no pudo pagar. El catálogo siguió verde. Ventana: martes 10:14–10:26, hora local. Unos 1 800 intentos de checkout; 1 410 fallos de infraestructura.

**SLI afectado.** Disponibilidad del cobro: `checkout_success / (success + infra_failure)`. En esos 12 minutos el SLI cayó al 21 %. El SLI de latencia también se rompió: p95 de 4,8 s, muy por encima del SLO de 800 ms. El SLI de frescura de correo no se movió: casi no hubo pedidos `paid`.

**Presupuesto quemado.** El SLO de cobro es 99,5 % en 30 días: presupuesto 0,5 %. Esos 12 minutos, con el volumen de un martes, restaron **0,2 puntos** del presupuesto de 30 días. Quedaba 0,35 %; quedó 0,15 %. Política: freeze de features no urgentes en checkout hasta recuperar margen, y postmortem el mismo día. El presupuesto de latencia de 30 días también se tocó, pero el síntoma que negocio nombró fue el 5xx, no el p95.

**Cinco porqués.**

1. ¿Por qué el comprador vio 5xx? Porque `POST /checkout` esperó a la pasarela y agotó el timeout del BFF.
2. ¿Por qué esperó tanto? Porque el span de pasarela pasó de 380 ms p95 a 3,6 s durante 12 minutos.
3. ¿Por qué el Circuit Breaker no abrió? Porque el umbral contaba solo errores HTTP 5xx de la pasarela, y la pasarela devolvía 200 lentos, no errores.
4. ¿Por qué el umbral ignoraba la latencia? Porque se copió el breaker de un cliente interno que fallaba con 503, no con lentitud. El timeout del cliente HTTP era 8 s; el del BFF, 2 s. El breaker nunca veía el fallo: el BFF cortaba antes.
5. ¿Por qué nadie lo vio en staging? Porque el caos ligero de la sección 6 inyectaba error, no latencia. La hipótesis “si la pasarela tarda 3 s, el breaker abre” nunca se ensayó. El presupuesto de diseño del Capítulo 10 asignaba 400 ms a la pasarela; el timeout de 8 s contradecía ese presupuesto.

**Acciones.**

| Tipo | Acción | Dueño | Hecho cuando |
|------|--------|-------|--------------|
| Contención | Timeout de Payments a 1,2 s; mensaje honesto al SPA | Checkout | Ya en producción a las 10:31 |
| Corrección | Breaker abre por tasa de timeout *y* por p95 de pasarela > 800 ms | Payments | Test de caos con +3 s en sandbox, breaker abre |
| Corrección | Alinear timeout del cliente HTTP con el presupuesto de 400 ms del Capítulo 10 | Checkout | ADR actualizada; timeout 1,5 s |
| Detección | Alerta: breaker cerrado *y* p95 de pasarela > 800 ms durante 2 min | SRE | Alerta en el tablero mínimo, runbook de una página |
| Aprendizaje | Añadir latencia, no solo error, a la ficha de caos ligero | Equipo | Ficha de la sección 6 actualizada |

El postmortem no pide “subir réplicas”: el tramo dueño era la pasarela. Tampoco pide 40 paneles: pide que el panel 3 (breaker y p95 hacia Payments) hubiera alertado. El freeze se levanta cuando el canary no quema presupuesto en 6 h y el ensayo de latencia en staging abre el breaker. Un webhook huérfano usa la misma plantilla; si el quinto porqué es “no persistimos el puente”, la acción es de correlación. Si cambia el timeout, la mini-ADR del Capítulo 2 se enmienda. El Capítulo 14 tratará esa deuda: un breaker copiado sin SLO es interés operativo.

## 9. Errores frecuentes en el marketplace

Un checkout distribuido se diagnostica mal cuando las señales existen y no se pueden unir, o cuando el tablero mira la CPU y el comprador mira un 5xx. Esta sección recoge seis errores del hilo B2C. Cada fila nombra el síntoma de usuario u operación, la causa de diseño y la corrección que el laboratorio puede exigir. El anti-ejemplo C (40 paneles y CPU de pod) es el retrato conjunto de varios de ellos.

| Error | Síntoma | Causa de diseño | Corrección |
|-------|---------|-----------------|------------|
| Traza huérfana en el worker | “Pagué y no llegó el correo”; nadie une cobro y envío | El envelope de `OrderPlaced` no lleva `traceId` | Envelope con `traceId`, `orderId` y span hijo en el consumidor |
| Webhook sin puente | Pedido cobrado sin traza; o cobro sin pedido | No se persistió `providerRef` / `orderId` / `traceId` al crear el intent | Fila puente; cuarentena si `providerRef` no existe |
| SLI que mezcla “sin stock” con 5xx | El presupuesto se quema en rechazos de negocio | El denominador no distingue infra de dominio | `éxitos / (éxitos + fallos de infra)`; el `out_of_stock` fuera |
| Alerta por CPU de pod | Guardia a las 3:00 por un martes sano; 5xx con CPU al 40 % | Se alertó la causa incierta, no el síntoma | Alertas de cobro, breaker, DLQ y frescura; runbook de una página |
| `userId` como etiqueta de métrica | El backend de series revienta; PII en el TSDB | Se confundió log con métrica | Baja cardinalidad en métricas; `orderId` en log y traza |
| Canary sin SLI por versión | Se promueve un release que duplica errores | El flag no dimensiona el ratio de checkout | Comparar SLI canary vs estable; rollback por presupuesto, no por opinión |

<!-- figura: Error: trazas rotas en el puente de pago -->
```mermaid
sequenceDiagram
  autonumber
  participant checkoutApi as Checkout
  participant puentePago as Puente de pago
  participant webhookPago as Webhook
  participant busEventos as Eventos
  checkoutApi->>puentePago: guardar orderId providerRef traceId
  webhookPago->>puentePago: buscar providerRef
  puentePago-->>webhookPago: orderId y traceId original
  webhookPago->>busEventos: OrderPaid con traceId
```

El diagrama es el mínimo para no perder el cobro asíncrono. Sin la fila puente, el Capítulo 5 deja el callback desacoplado y este capítulo no puede unir el timeout del POST con el `paid` que sí ocurrió.

> **Detén y diseña.** Elige **un** error de la tabla. Escribe el SLI que se rompería, el identificador (`traceId`, `orderId` o `providerRef`) que soporte usaría, y la alerta de síntoma que pondrías en lugar de `cpu_pod > 70 %`.

### Perder el hilo entre el POST y el correo

El comprador no vive en un solo proceso. El síntoma clásico es “pagué y no me llegó el correo”. Si el worker abre una traza nueva, operaciones ve dos historias: un checkout verde y un correo tarde. La métrica de lag puede estar alta y nadie sabe qué `orderId` duele.

La corrección es el envelope de la sección 2: `traceId`, `spanId` padre y `orderId` viajan con `OrderPlaced`. El consumidor crea un span hijo. El Circuit Breaker no genera un `traceId` nuevo. El tablero de un `orderId` muestra cobro síncrono y confirmación asíncrona en la misma línea de tiempo. Soporte no pide `traceId` al comprador: pide el código de incidencia derivado del pedido. Si el laboratorio dibuja la cola y no dibuja el identificador, el desacoplamiento temporal ya autorizó a perder el hilo.

### Un SLI que castiga el “sin stock”

“El checkout está al 97 %” no dice nada si el 3 % mezcla timeout de pasarela, fail-fast del breaker y `out_of_stock`. El rechazo de negocio es un éxito del dominio: el sistema dijo la verdad. Contarlo como fallo de infraestructura congela deploys por un catálogo honesto, o peor, empuja a esconder el sin-stock para “salvar el SLO”.

La corrección es la fórmula de la sección 3. Numerador: pedidos `paid` o rechazo de negocio explícito (`out_of_stock`, `card_declined`). Denominador: esos más fallos de infra (5xx, timeout, breaker abierto). El p95 del Capítulo 10 es presupuesto de diseño; el SLO de latencia vigila la ventana, no cada petición de 1 200 ms. Un marketplace de picos 11.11 puede pactar catálogo más laxo y cobro estricto. El catálogo degrada; el cobro no marca pagado si la pasarela no confirma (Capítulo 12).

### Tablero de síntoma, no de causa

Cuarenta gráficos de CPU, memoria, GC y réplicas no caben en una pantalla de incidente. La alerta `cpu_pod > 70 %` despierta a alguien cuando el martes está sano y calla cuando el checkout está en 5xx con CPU al 40 %. El postmortem de la sección 8 lo ilustra: el breaker no abrió porque el umbral miraba 5xx y la pasarela devolvía 200 lentos.

La corrección es el tablero mínimo: ratio de cobro y presupuesto, p95 de checkout frente al span de pasarela, estado del breaker, lag y DLQ, errores por versión canary, callbacks rechazados. Cada alerta tiene runbook: qué SLO toca, qué traza buscar, cuándo escalar a la pasarela, cuándo rollback. El caos ligero inyecta latencia, no solo error, porque el incidente real fue lentitud. Un postmortem que termina en “reiniciamos el pod” no nombra presupuesto quemado ni quinto porqué: no cierra el error, lo archiva.

Estos seis errores se refuerzan. Sin correlación no hay postmortem comprobable. Sin SLI honesto no hay presupuesto. Sin alerta de síntoma el presupuesto se quema en silencio. El laboratorio no está terminado si entrega un dashboard de infraestructura y un SLO sin denominador.

## Resumen del capítulo

1. Observabilidad permite inferir el estado interno con logs, métricas y trazas; monitoreo de recursos no basta para un checkout distribuido.
2. Logs estructurados llevan `traceId` y `orderId` y omiten PII y secretos; las métricas de negocio son SLI, con etiquetas de baja cardinalidad.
3. Las trazas (OpenTelemetry, `traceparent`) muestran el viaje; el Circuit Breaker no debe romper el contexto.
4. La correlación atraviesa HTTP, breaker, bus de eventos y webhooks reanudados por `orderId` / `providerRef`.
5. SLI mide, SLO objetiva, SLA compromete; el presupuesto de error gobierna si se entrega o se estabiliza.
6. El SLO del checkout debe componer la pasarela; a veces conviene partir “aceptar pedido” y “confirmar cobro”.
7. Breaker, reintentos, lag y DLQ son patrones ciegos sin métricas; fail-fast y no marcar pagado se verifican en la traza.
8. Gates, contract tests y canary con comparación de SLI sostienen calidad continua; SAST/SCA del Capítulo 12 entran en la misma tubería.
9. El caos ligero valida hipótesis en staging o game day, con aborto y sin tocar cobros reales.
10. Un tablero mínimo de seis paneles y alertas por síntoma de usuario es más útil que una pared de CPU.
11. El p95 del Capítulo 10 es presupuesto de diseño; el SLO de latencia de este capítulo es cumplimiento en una ventana. Un checkout lento no es incidente; una hora fuera de SLO sí quema presupuesto.
12. El webhook reanuda la correlación por `providerRef` y `orderId`; sin puente, el cobro asíncrono es un agujero negro.
13. El postmortem corto se ancla al SLI, al presupuesto quemado y a cinco porqués comprobables; las acciones tienen dueño y criterio de hecho.

## Preguntas de repaso

1. Un comprador dice “pagué y no me llegó el correo”. ¿Qué señal miras primero y con qué identificador?
2. ¿Por qué `userId` no debe ser etiqueta de una métrica RED y sí un campo de log?
3. Define un SLI de disponibilidad para el checkout que no cuente como fallo un “sin stock”.
4. El SLO es 99,5 % en 30 días. ¿Qué es el presupuesto de error y qué política aplicarías al agotarlo?
5. ¿Cómo se propaga el `traceId` a un worker que consume `OrderPlaced` varios minutos después?
6. El Circuit Breaker está abierto. ¿Qué no debe ocurrir en el estado del pedido y qué métricas lo confirman?
7. ¿Qué cubre un contract test entre Checkout y Payments que un test unitario del facade no cubre?
8. Relaciona un canary que empeora el p95 con el presupuesto de error y el gate de CD.
9. Formula una hipótesis de caos ligero sobre el pool de conexiones a PostgreSQL y el criterio de aborto.
10. Nombra tres paneles del tablero mínimo y una alerta que *no* pondrías (y por qué).
11. El Capítulo 10 asigna 400 ms de p95 a la pasarela. El SLO de checkout es p95 < 800 ms. ¿En qué se diferencian el presupuesto de diseño y el SLO, y qué haces si el span de pasarela mide 700 ms?
12. Un webhook llega sin `traceparent`. ¿Qué fila debes haber persistido al crear el PaymentIntent y qué ocurre si `providerRef` no existe?
13. En el incidente de 12 minutos, el breaker no abrió y el presupuesto de 30 días bajó 0,2 puntos. ¿Cuál es el quinto porqué útil y qué acción *no* pondrías?

## Laboratorio práctico: tres SLO y tablero mínimo para el marketplace

**Objetivo**: definir tres SLO del marketplace B2C, el presupuesto de error y un tablero mínimo con correlacion de `orderId` / `traceId`. Usa el sistema del laboratorio del Capítulo 1 o el checkout del Capítulo 12.

### Pasos

1. **Elegir tres SLI**  
   Uno de cobro síncrono, uno de latencia, uno asíncrono (correo, stock, liquidación al vendedor o lag). Escribe fórmula, fuente (métrica, log, traza) y qué *no* entra en el denominador.

2. **Convertir a SLO y presupuesto**  
   Ventana (p. ej. 30 días), objetivo numérico, presupuesto `1 − SLO`. Redacta cuatro líneas de política: qué pasa si queda presupuesto, qué pasa si se agota, quién decide el freeze, cómo se revisa tras una campaña.

3. **Mapear dependencias y Circuit Breaker**  
   Lista llamadas síncronas (pasarela, catálogo, sesión) y consumidores de eventos. Para cada una: timeout, breaker sí/no, métrica de estado, efecto en el SLI si falla.

4. **Contrato y correlación**  
   Dibuja el viaje de `traceId` y `orderId` (HTTP, envelope, webhook). Indica dónde se reanuda el callback de pago. Añade un contract test que harías (OpenAPI, esquema de evento o Pact).

5. **Tablero mínimo**  
   Seis paneles o menos (sección 7). Para cada uno: consulta conceptual (no hace falta PromQL perfecto), umbral de alerta, síntoma de usuario.

6. **Caos ligero en staging**  
   Rellena la **ficha** de la sección 6: hipótesis, inyección, alcance, métricas guarda, criterio de aborto, resultado esperado. Staging o sandbox; no cobros reales.

### Criterios de autoevaluación

- [ ] Los tres SLO tienen fórmula, ventana y presupuesto; el SLA, si existe, es más laxo que el SLO.
- [ ] Al menos un SLI asíncrono (lag, confirmación, DLQ), no solo HTTP.
- [ ] El Circuit Breaker aparece como señal y como efecto en el estado del pedido (fail-safe).
- [ ] `traceId` cruza un evento; el webhook de pago se correlaciona por `orderId` o `providerRef`.
- [ ] El tablero cabe en una pantalla mental (6 paneles o menos) y las alertas son de síntoma.
- [ ] El experimento de caos es en staging/sandbox, con hipótesis y aborto; no hay instrucciones de ataque.

Entrega sugerida: `imagenes/lab10-slo-tablero.md` con tabla de SLO, política de presupuesto y diagrama Mermaid del viaje de correlación.

### Ejemplo A — Marketplace B2C (referencia breve)

**SLO 1 — cobro**: 99,5 % de `POST /checkout` autenticados en 30 días terminan en `paid` o en rechazo de negocio (`out_of_stock`, `card_declined` de la pasarela). No cuentan 5xx, timeouts ni fail-fast del breaker. Presupuesto: 0,5 %.

**SLO 2 — latencia**: p95 de `POST /checkout` < 800 ms (sin contar 3-D Secure redirigido, que es otro SLI).

**SLO 3 — frescura**: 99 % de pedidos `paid` emiten correo de confirmación en < 2 min; lag del consumidor < 30 s en p95.

<!-- figura: Laboratorio A: correlación del checkout -->
```mermaid
sequenceDiagram
  autonumber
  participant Spa as SPA
  participant Api as Checkout
  participant Cb as Circuit Breaker
  participant Pay as Pasarela
  participant Bus as Eventos
  participant Wrk as Worker
  rect rgb(214, 228, 240)
    Note over Spa,Pay: cobro sincrono traceId T
    Spa->>Api: POST /checkout
    activate Api
    Api->>Cb: CreateIntent
    activate Cb
    Cb->>Pay: cobro
    activate Pay
    Pay-->>Cb: OK
    deactivate Pay
    deactivate Cb
  end
  rect rgb(232, 238, 244)
    Note over Api,Wrk: mismo traceId T
    Api->>Bus: OrderPlaced
    deactivate Api
    Bus->>Wrk: confirmar correo
    activate Wrk
    deactivate Wrk
  end
```

**Tablero**: (1) ratio SLO1 y presupuesto, (2) p95 checkout vs span pasarela, (3) `circuit_state`, (4) lag y DLQ, (5) errores por versión canary, (6) callbacks rechazados. **Alerta**: breaker abierto > 5 min o DLQ > 0 durante 10 min. **Caos**: latencia +3 s en sandbox; se espera fail-fast, cero `paid` espurios, traza con span de breaker.

Sustituye cifras por las de tu producto; documenta por qué 99,5 % y no 99,99 % (dependencia de pasarela).

El p95 del Capítulo 10 no se copia como alerta por petición: el SLO 2 vigila la ventana. El webhook reanuda por `providerRef` (sección 2).

### Ejemplo B — Telecom y recargas

El dominio cambia; los artefactos no. Una operadora vende **recargas** de saldo y paquetes de datos. Actores: abonado, app, API de recargas, pasarela o agregador de pago, core de saldo (a menudo un legado), SMS de confirmación. El “checkout” aquí es `POST /topup`. El invariante de dinero es el mismo: no se acredita saldo si el cobro no está confirmado.

**SLO 1 — acreditación.** 99,7 % de recargas autenticadas en 30 días terminan en saldo acreditado o en rechazo de negocio (`msisdn_invalid`, `amount_not_allowed`, `card_declined`). No cuentan 5xx, timeouts ni fail-fast hacia el agregador. Presupuesto: 0,3 %. Más estricto que el marketplace porque una recarga fallida deja al abonado sin servicio, no solo sin un pedido.

**SLO 2 — latencia.** p95 de `POST /topup` < 1 200 ms. El presupuesto de diseño (Capítulo 10) parte esos milisegundos: app/BFF, validación de MSISDN, agregador, crédito al core de saldo, holgura. El core legado puede llevarse 400 ms; si publica 900, el SLO de 1 200 ms se reabre. El SLO no alerta por cada recarga de 1 400 ms: alerta si el p95 de 5 min supera 1 200 ms o si la proporción bajo umbral cae.

**SLO 3 — frescura.** 99 % de recargas acreditadas emiten SMS o push en < 60 s. El core de saldo a veces confirma por fichero o por callback, no en el mismo hilo. El SLI asíncrono es obligatorio: una recarga cobrada y no acreditada es peor que un correo de marketplace tarde.

**Correlación.** `traceId` en la app y la API. `topupId` es el identificador de negocio (el `orderId` de este dominio). `providerRef` del agregador se persiste al crear el intento. El callback de pago y, si existe, el callback de acreditación del core reanudan por `providerRef` o por `topupId`. El MSISDN no es etiqueta de métrica: es PII; va al log seudonimizado.

**Tablero mínimo.** (1) ratio de acreditación y presupuesto, (2) p95 de `/topup` frente a span del agregador y span del core, (3) estado del breaker hacia el agregador y hacia el core, (4) lag de SMS y DLQ, (5) callbacks rechazados o huérfanos, (6) canary de la versión de recargas. Seis paneles. El saldo del abonado no se pinta como serie por MSISDN.

**Alerta.** Breaker del core abierto > 3 min; huérfanos de callback > 0 durante 10 min; SMS no enviado en p95 > 60 s. No se alerta por CPU del pod de recargas.

**Caos.** En sandbox, el stub del core añade 3 s. Se espera timeout, breaker, cero acreditaciones espurias y traza con fail-fast. No se inyecta fallo en recargas reales.

**Postmortem de ejemplo.** 9 min de recargas en 5xx un viernes de quincena. SLI de acreditación al 34 %. Presupuesto de 30 días: −0,15 puntos. Porqués: el core encoló créditos; timeout de 10 s; breaker solo por 5xx; el core devolvía 200 lentos; el caos de staging solo inyectaba error. Acciones: timeout 1,5 s, breaker por latencia, alerta de p95 del core, ficha de caos con delay.

Los números cambian; la forma no: tres SLO, puente, tablero de síntoma, caos en sandbox, postmortem anclado al presupuesto.

**Puente de la recarga y dos callbacks.** Una recarga puede tener dos avisos asíncronos: el del agregador de pago y, si el core es legado, el de acreditación. Al crear el intento se persiste `topupId`, `providerRef` y `traceId`. El callback reanuda por `providerRef`. Si el core confirma por fichero, la fila guarda también `coreRef`. Un aviso sin puente va a cuarentena: no se acredita porque el MSISDN coincida. El segundo aviso con el mismo `providerRef` no vuelve a sumar saldo.

| Instante | SLI que cierra | Qué no contar como éxito |
|----------|----------------|--------------------------|
| Callback del agregador | Cobro confirmado | Callback sin firma o huérfano |
| Crédito en el core | Acreditación (SLO 1) | Cobro OK y saldo no movido |
| SMS o push | Frescura (SLO 3) | Recarga acreditada sin aviso en 60 s |

El MSISDN no es etiqueta de métrica: va al log seudonimizado. Un callback completo en claro es un incidente de minimización (Capítulo 12). En sandbox, delay de 3 s en el stub del core: timeout, breaker, cero acreditaciones espurias. Si el canary quema el 0,3 % en 6 h, se revierte la versión.

### Ejemplo C — Anti-ejemplo: 40 paneles y CPU de pod

**Entrega recibida.** Un tablero con 40 gráficos: CPU, memoria, disco, red, GC, réplicas y un “disponibilidad 99,9 %” sin fórmula. La alerta principal es `cpu_pod > 70 %` durante 5 min. No hay SLI de usuario. El webhook se depura con `grep error`. El postmortem dice “pico de tráfico, se reinició el pod”.

**Por qué no pasa.** La CPU al 70 % puede ser un martes sano; un checkout al 5xx con CPU al 40 % es el incidente de la sección 8. Sin SLI no hay presupuesto de error. Sin `topupId` / `orderId`, soporte no une cobro y SMS. Cuarenta paneles no caben en una pantalla de incidente.

**Qué no entregar:**

- Un dashboard de 40 paneles de infraestructura como “observabilidad del checkout” o de recargas.
- Una alerta por CPU de pod, memoria o disco como única página de guardia.
- Un SLO sin fórmula, sin ventana y sin denominador (el “sin stock” o el `card_declined` no pueden mezclarse con el 5xx).
- Logs del webhook completo, con PAN o MSISDN en claro, como “correlación”.
- Un postmortem que termina en “error humano” o “reiniciamos” sin presupuesto quemado ni cinco porqués.
- Caos en producción sobre cobros o recargas reales, o un experimento sin criterio de aborto.

**Qué entregarías en su lugar.** El ejemplo A o el B: tres SLI con fórmula, puente del callback, seis paneles, alerta por síntoma, caos en staging y postmortem ligado al SLO. El p95 del Capítulo 10 es presupuesto de diseño, no umbral de cada petición.

## Glosario

| Término | Definición breve |
|---------|------------------|
| **Alerta por síntoma** | Aviso ligado a lo que el usuario percibe (cobro fallido, lag), no a una causa interna aislada. |
| **Canary** | Despliegue de una fracción de tráfico para comparar SLI antes de promover. |
| **Cardinalidad** | Número de series o valores distintos; alta cardinalidad en métricas es coste y ruido. |
| **Contract test** | Prueba de que productor y consumidor siguen un contrato (API o evento) acordado. |
| **Correlación** | Unión de señales de un mismo viaje mediante `traceId` y, a menudo, `orderId`. |
| **Dead letter (DLQ)** | Destino de mensajes que agotaron reintentos; indicador de fallo asíncrono. |
| **Gate** | Condición automática que detiene CI/CD si falta evidencia de calidad o seguridad. |
| **Lag** | Atraso del consumidor respecto al productor en un log o cola de eventos. |
| **Log estructurado** | Evento en campos (JSON u otro) consultables, no solo texto libre. |
| **Métrica** | Serie temporal agregada (contador, histograma, gauge) de un SLI o recurso. |
| **Observabilidad** | Capacidad de inferir el estado interno a partir de logs, métricas y trazas. |
| **OpenTelemetry** | Estándar y SDK para instrumentar trazas, métricas y (cada vez más) logs. |
| **Postmortem corto** | Informe de una página ligado a un SLO: síntoma, SLI, presupuesto quemado, cinco porqués y acciones con dueño. |
| **Presupuesto de diseño** | Reparto de milisegundos (p. ej. p95 de 800 ms) entre tramos, definido en el Capítulo 10 antes de operar. |
| **Presupuesto de error** | Fracción de fallo que el SLO permite; recurso para deploys e incidentes. |
| **Puente de correlación** | Fila que guarda `orderId` / `providerRef` / `traceId` para reanudar un webhook que llega sin `traceparent`. |
| **RED** | Rate, Errors, Duration: modelo de métricas para servicios request/response. |
| **SLA** | Acuerdo externo de nivel de servicio, con consecuencias contractuales. |
| **SLI** | Indicador cuantitativo de un aspecto del servicio. |
| **SLO** | Objetivo interno sobre un SLI en una ventana de tiempo. |
| **Span** | Unidad de trabajo dentro de una traza, con tiempos e hijos. |
| **Traza** | Grafo de spans de una petición o transacción distribuida. |
| **USE** | Utilization, Saturation, Errors: modelo para recursos (CPU, colas, pools). |

## Lecturas recomendadas

- Betsy Beyer et al. — *Site Reliability Engineering* (Google): SLI/SLO/SLA y presupuesto de error.
- Charity Majors, Liz Fong-Jones, George Miranda — *Observability Engineering* (o material de Charity Majors sobre observabilidad frente a monitoreo clásico).
- OpenTelemetry — [documentación de trazas y contexto W3C `traceparent`](https://opentelemetry.io/) (instrumentación y propagación).
- Cindy Sridharan — *Distributed Systems Observability* (logs, métricas, trazas en sistemas repartidos).
- Sam Newman — *Building Microservices* (capítulos de monitoreo y pruebas de contrato, complemento al Capítulo 4).
- Principios de [OpenTelemetry](https://opentelemetry.io/docs/concepts/) y guía de [SRE workbook](https://sre.google/workbook/table-of-contents/) para implementar SLO (Google, workbook público).
- Capítulo 10 de este cuaderno: el p95 como presupuesto de diseño; este capítulo lo convierte en SLI y SLO de latencia.
- Google SRE — capítulo de postmortem (cultura sin culpa; aquí se ancla además al presupuesto de error).

**Anterior:** [Capítulo 12](capitulo_12.md) — DevSecOps, seguridad por diseño y cumplimiento

**Siguiente:** [Capítulo 14](capitulo_14.md) — Modernización de aplicaciones y gestión de deuda técnica
