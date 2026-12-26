---
chapter: 10
part: ia_calidad_seguridad
status: complete
---

# Cap. 10: Observabilidad, confiabilidad y calidad continua

## Objetivos de aprendizaje

Al terminar este capítulo deberías poder:

- Distinguir **logs**, **métricas** y **trazas**, y explicar por qué las tres se necesitan para diagnosticar el checkout de un marketplace B2C.
- Diseñar **correlación de peticiones** (`traceId`, `orderId`) a través de HTTP, Circuit Breaker y eventos (Capítulo 4).
- Formular **SLI**, **SLO** y **SLA**, calcular un **presupuesto de error** y decidir qué cambia cuando se agota.
- Relacionar señales de observabilidad con el **Circuit Breaker** (Capítulo 1) y con consumidores asíncronos (lag, reintentos, *dead letter*).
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

Las tres se complementan. La métrica dice *cuánto* duele (el SLO se cae). La traza dice *dónde* (el span de la pasarela). El log dice *qué* decidió el código (firma de webhook inválida, stock insuficiente). El Capítulo 9 exige evidencia de auditoría: esa evidencia *es* un log (o un evento) con identidad, no un pantallazo.

### Logs estructurados

Un log útil es un documento pequeño, estable y consultable: nivel, mensaje, `service`, `traceId`, `spanId`, `orderId`, `userId` seudonimizado si hace falta, código de error de negocio. Texto libre como única carga impide agregar. Campos sensibles (dirección, token, PAN —que no debería existir, Capítulo 9) no se registran; se enmascaran o se omiten.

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
- **Eventos (Capítulo 4)**: el envelope del mensaje incluye `traceId`, `spanId` padre y `orderId`. El consumidor crea un span hijo, no una traza huérfana. Así el correo que llegó tarde se une al cobro de hace doce minutos.
- **Callbacks de pasarela**: el webhook llega **sin** el `traceId` original. Diseño: persistir `providerRef` / `orderId` / `traceId` (o al menos `orderId`) al crear el PaymentIntent, para **reanudar** la correlación al recibir el callback. Si no, el cobro asíncrono es un agujero negro.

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

Sin envelope, el Capítulo 4 deja consumidores desacoplados *y* inobservables. El desacoplamiento temporal no autoriza a perder el hilo.

### Identificadores que importan

| Identificador | Para quién | Dónde viaja |
|---------------|------------|-------------|
| `traceId` | Operación, SRE | Cabeceras, logs, spans, envelope |
| `spanId` | Relación padre-hijo | Trazas |
| `orderId` | Negocio, soporte, auditoría | API, BD, eventos, logs |
| `userId` / sujeto | Seguridad (Capítulo 9), soporte | Token, logs con cuidado de PII |
| `providerRef` | Conciliación con la pasarela | Tabla de pagos, callback |

Soporte no pide `traceId` al comprador. El correo de confirmación o la pantalla de error puede mostrar un **código de incidencia** derivado de `orderId` o de un `incidentId` corto. El tablero de operaciones busca por `orderId` y obtiene la traza.

### Cardinalidad, costes y privacidad

Observabilidad tiene trade-offs de **coste** y de **GDPR** (Capítulo 9). Retener traces crudos con direcciones de envío treinta días puede violar minimización. Diseño: campos explícitos, TTL por tipo de señal (métricas largas, traces cortas, logs de auditoría más largos si hay obligación), y muestreo. Un log de depuración que imprime el webhook completo de la pasarela es a la vez riesgo PCI/PII y ruido.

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

Estos números **no** son universales. Un marketplace de picos 11.11 puede pactar un SLO más laxo en catálogo y uno estricto en cobro. El catálogo puede degradar; el cobro no marca pagado si la pasarela no confirma (Capítulo 9).

### Presupuesto de error y política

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

El SLA con un vendedor grande (“la comisión se liquida en 48 h”) es un contrato. El SLO interno de liquidación puede ser 24 h al 99 %. Operaciones alerta por el SLO, no cuando el abogado ya tiene un incumplimiento. El Capítulo 9 añade SLA implícitos legales (plazos de respuesta a derechos GDPR): también merecen SLI (tiempo hasta exportar el expediente), no solo un buzón de correo.

> **Detén y diseña.** Redacta el SLI de cobro en una fórmula (`éxitos / (éxitos + fallos de infra)`). ¿El “sin stock” entra en el denominador? Justifica en una línea.

## 4. Circuit Breaker, eventos y señales que deben existir

El Capítulo 1 presentó el Circuit Breaker; el 4, la arquitectura orientada a eventos. Este capítulo dice **qué hay que ver** cuando esos patrones actúan. Un patrón sin métricas es un rumor.

### Circuit Breaker observable

| Estado | Métrica / log / traza | Qué decide el operador |
|--------|----------------------|------------------------|
| Cerrado | Tasa de error hacia la pasarela, p95 | Baseline; alerta si sube sin abrir el breaker |
| Abierto | `circuit_open` = 1; fail-fast count; span marcado | ¿La pasarela está caída o el umbral es agresivo? |
| Semiabierto | Contador de pruebas, éxitos/fallos | ¿Se recupera o hay que volver a abrir? |

Cuando el breaker abre, el usuario recibe un error controlado o un “reintente en un momento”. El pedido **no** queda como pagado (fallar seguro, Capítulo 9). Se emite `PaymentFailed` o se deja `payment_pending` según el diseño. La traza muestra el span de fail-fast **sin** llamada a la pasarela (ahí se ve que el patrón funciona) o con timeout (ahí se ve que el umbral tardó).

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
- **Idempotencia**: contador de duplicados detectados. En al-menos-una-vez (Capítulo 4), duplicar el correo es molesto; duplicar un cobro es incidente de seguridad financiera. El handler debe ser idempotente **y** medirse.

Correlación: el span del worker es hijo del `traceId` del checkout. El tablero de un `orderId` muestra el cobro síncrono y el correo asíncrono en la misma línea de tiempo. Eso es el puente real entre los capítulos 1, 4 y 10.

### Degradación visible

Catálogo en caché, cobro no. Búsqueda lenta, checkout intacto. Cada degradación debe ser una **bandera** (`checkout.degraded = payments_unavailable`) expuesta como métrica y, si afecta al usuario, como mensaje honesto. Esconder la degradación para “no alarmar” agota el presupuesto de error en silencio.

## 5. Calidad continua: gates, contract tests y el camino a producción

**Calidad continua** significa que cada cambio demuestra, de forma automática y repetible, que no empeora los contratos ni los SLO que importan. No es “más tests unitarios” en abstracto: es una cadena de evidencias alineada con el checkout.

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
- SAST/SCA y detección de secretos (Capítulo 9).
- Umbral de cobertura en el módulo de cobro, no en el 100 % cosmética del monolito.
- En CD: canary del 5 % del tráfico de checkout; comparación de SLI (error ratio, p95) contra el baseline; **promoción o rollback** automático si el canary consume presupuesto demasiado rápido.

El gate de “chequeo SLO” en producción no espera 30 días: usa una ventana corta (1 h, 6 h) como **proxy** y el presupuesto acumulado. Un canary que duplica errores en quince minutos se detiene aunque el SLO de 30 días aún “se vea bien”.

### Contract tests

En un marketplace, Checkout no posee la pasarela ni el consumidor de envíos. Un **contrato** (Pact, esquemas AsyncAPI/JSON Schema, OpenAPI) fija:

- Requests: `CreateIntent` con `orderId`, `amount`, `currency`, `Idempotency-Key`.
- Respuestas: estados que el Circuit Breaker y el dominio saben mapear (`ok`, `retryable`, `business_decline`).
- Eventos: campos obligatorios `orderId`, `traceId`, `name`; **sin** PII sobrante (Capítulo 9).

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

El CI del consumidor falla si falta `traceId` o si aparece `email`. Eso es el contrato del [Capítulo 5](capitulo_05.md) aplicado a eventos.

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
6. **Seguridad operativa** (enlace con Capítulo 9): callbacks de pago rechazados, picos de 401/403, no un IDS improvisado.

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

## Resumen del capítulo

1. Observabilidad permite inferir el estado interno con logs, métricas y trazas; monitoreo de recursos no basta para un checkout distribuido.
2. Logs estructurados llevan `traceId` y `orderId` y omiten PII y secretos; las métricas de negocio son SLI, con etiquetas de baja cardinalidad.
3. Las trazas (OpenTelemetry, `traceparent`) muestran el viaje; el Circuit Breaker no debe romper el contexto.
4. La correlación atraviesa HTTP, breaker, bus de eventos y webhooks reanudados por `orderId` / `providerRef`.
5. SLI mide, SLO objetiva, SLA compromete; el presupuesto de error gobierna si se entrega o se estabiliza.
6. El SLO del checkout debe componer la pasarela; a veces conviene partir “aceptar pedido” y “confirmar cobro”.
7. Breaker, reintentos, lag y DLQ son patrones ciegos sin métricas; fail-fast y no marcar pagado se verifican en la traza.
8. Gates, contract tests y canary con comparación de SLI sostienen calidad continua; SAST/SCA del Capítulo 9 entran en la misma tubería.
9. El caos ligero valida hipótesis en staging o game day, con aborto y sin tocar cobros reales.
10. Un tablero mínimo de seis paneles y alertas por síntoma de usuario es más útil que una pared de CPU.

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

## Laboratorio práctico: tres SLO y tablero mínimo para el marketplace

**Objetivo**: definir tres SLO del marketplace B2C, el presupuesto de error y un tablero mínimo con correlacion de `orderId` / `traceId`. Usa el sistema del laboratorio del Capítulo 1 o el checkout del Capítulo 9.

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

### Ejemplo trabajado (referencia breve)

**SLO 1 — cobro**: 99,5 % de `POST /checkout` autenticados en 30 días terminan en `paid` o en rechazo de negocio (`out_of_stock`, `card_declined` de la pasarela). No cuentan 5xx, timeouts ni fail-fast del breaker. Presupuesto: 0,5 %.

**SLO 2 — latencia**: p95 de `POST /checkout` < 800 ms (sin contar 3-D Secure redirigido, que es otro SLI).

**SLO 3 — frescura**: 99 % de pedidos `paid` emiten correo de confirmación en < 2 min; lag del consumidor < 30 s en p95.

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
| **Presupuesto de error** | Fracción de fallo que el SLO permite; recurso para deploys e incidentes. |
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
- Sam Newman — *Building Microservices* (capítulos de monitoreo y pruebas de contrato, complemento al Capítulo 3).
- Principios de [OpenTelemetry](https://opentelemetry.io/docs/concepts/) y guía de [SRE workbook](https://sre.google/workbook/table-of-contents/) para implementar SLO (Google, workbook público).

**Anterior:** [Capítulo 9](capitulo_09.md) — DevSecOps, seguridad por diseño y cumplimiento

**Siguiente:** [Capítulo 11](capitulo_11.md) — Modernización de aplicaciones y gestión de deuda técnica
