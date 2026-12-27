---
chapter: 10
part: datos_y_plataforma
status: complete
---

# Cap. 10: Rendimiento, capacidad y coste

## Objetivos de aprendizaje

Al terminar este capítulo deberías poder:

- Formular el **rendimiento** como atributo medible con escenarios del [Capítulo 1](capitulo_01.md), frente al mandato de “hacerlo rápido”.
- Distinguir cargas **normal, pico, degradado y enemigo**, y por qué catálogo y checkout no comparten curva.
- Partir **800 ms** de checkout en p50/p95/p99 entre pasarela, stock, sesión y holgura.
- Dimensionar réplicas, saturación y cola; decidir cuándo el GB-segundo ([Capítulo 9](capitulo_09.md)) pierde y cuándo un Deployment 24/7 sobra.
- Elegir **caché, réplica o precomputar** con la frescura del [Capítulo 7](capitulo_07.md) y su invalidación.
- Calcular **coste por pedido pagado y por búsqueda**, incluidas fugas de logs, *egress* e idle.
- Redactar un **plan 11.11** con *load test*, techos, degradación (catálogo sí, cobro no) y *freeze*.
- Nombrar qué **no optimizar**, y el puente al SLI de latencia ([Capítulo 13](capitulo_13.md)) y a tokens/sesión ([Capítulo 11](capitulo_11.md)).

Aquí se diseñan **presupuestos, dimensionado y factura**. El Capítulo 13 cubrirá SLO, *error budget* y tableros.

## 1. Rendimiento como atributo de calidad medible

El [Capítulo 1](capitulo_01.md) trató el rendimiento como atributo observable. Un escenario lo concreta: **fuente**, **estímulo**, **artefacto**, **respuesta** y **medida**. Sin medida, “el checkout tiene que ir rápido” es una preferencia.

El marketplace ya tiene números de trabajo. El Capítulo 13 usará **p95 < 800 ms** en `POST /checkout`. El Capítulo 1 ilustró catálogo en rebajas: 5 000 concurrentes, p95 de búsqueda < 400 ms, sin degradar el cobro. Son **acuerdos internos** que este capítulo convierte en milisegundos, réplicas y euros.

### Por qué “hacerlo rápido” no es un requisito

Un equipo que recibe “optimiza el rendimiento” suele microoptimizar un bucle fuera del camino crítico, añadir caché sin clave ni TTL, o subir réplicas hasta que baje la CPU. En los tres casos el p95 puede no moverse: el cuello era la pasarela, un *lock* de stock o una caché mal invalidada (Capítulo 7). El rendimiento se diseña **por camino**: ficha, búsqueda, carrito, pagar. Cada camino tiene forma de tráfico, percentil, techo de capacidad y coste unitario.

### Tres magnitudes que no se intercambian

| Magnitud | Pregunta | Ejemplo en el marketplace |
|----------|----------|---------------------------|
| **Latencia** | ¿Cuánto tarda *esta* petición? | p95 de `GET /search` = 280 ms |
| **Throughput** | ¿Cuántas peticiones por segundo sostiene el camino? | 2 400 búsquedas/s en hora pico |
| **Utilización** | ¿Qué fracción de la capacidad está ocupada? | CPU media del Deployment de catálogo al 55 % |

Bajar la latencia de una petición aislada no garantiza el *throughput* del pico. Saturar al 95 % suele **empeorar** la cola. El [Capítulo 8](capitulo_08.md) introdujo el HPA; aquí esa elasticidad se conecta con coste y con el 11.11.

La **ley de Little**: en régimen estable, las peticiones en vuelo igualan *throughput* por latencia media. A 80 pagos/s y 0,4 s hay unas 32 concurrentes. Si la pasarela duplica la latencia, se duplican conexiones y riesgo de agotar el *pool*. Un timeout de 8 s es capacidad ocupada.

### Escenarios de calidad de rendimiento (plantilla aplicada)

Tres escenarios bastan para abrir el diseño. El laboratorio pedirá más.

| Campo | Catálogo en hora normal | Checkout en 11.11 | Búsqueda bajo *scraper* |
|-------|-------------------------|-------------------|-------------------------|
| **Fuente** | Comprador anónimo | Comprador autenticado | Bot o agregador no autorizado |
| **Estímulo** | 800 búsquedas/s, mezcla 70 % listado / 30 % ficha | 120 `POST /checkout`/s durante 20 min | 4 000 `GET /search`/s desde 200 IP |
| **Artefacto** | API de catálogo + índice | Checkout + stock + pasarela | Misma API de búsqueda |
| **Respuesta** | Listado usable; checkout intacto | Cobro o rechazo de negocio explícito | Catálogo protegido; checkout intacto |
| **Medida** | p95 < 300 ms; error < 0,2 % | p95 < 800 ms; p99 < 1 500 ms | p95 de búsqueda humana < 400 ms; 429 al bot |

La medida incluye **percentil y error**. Un p95 hermoso con 4 % de 503 no cumple. El Capítulo 13 separará disponibilidad y latencia en SLI distintos.

### Rendimiento, frescura y coste: el triángulo de este tramo

El [Capítulo 7](capitulo_07.md) cubrió datos, caché y frescura. El [Capítulo 9](capitulo_09.md) cubrió *cold start*, GB-segundo y borde. Este capítulo toma esas decisiones como dadas y pregunta: cuántos milisegundos le quedan a cada salto si el p95 es 800 ms; cuántas réplicas hacen falta en el pico; cuánto cuesta un pedido pagado y una búsqueda. El compromiso se escribe: la ficha puede ir 60 s atrasada; el stock del último artículo, no. El catálogo puede degradar recomendaciones; el cobro, no.

El orden de trabajo es fijo: primero el escenario (qué debe cumplirse), luego el presupuesto (cómo se parten los milisegundos), luego la capacidad (qué hace falta para no romper el presupuesto en el pico) y al final el coste (si esa capacidad cabe en el margen del pedido). Invertir el orden produce clústeres grandes que igual incumplen el p95, o facturas bajas que se caen el 11.11.

## 2. Escenarios de carga: normal, pico, degradado, enemigo

El marketplace no vive en el promedio mensual: vive en **formas de tráfico**. Cuatro escenarios cubren réplicas, caché, cuotas y degradación.

### Carga normal

Régimen sin campaña. Órdenes de magnitud didácticas:

| Camino | Ritmo normal | Concurrencia aproximada | Notas |
|--------|--------------|-------------------------|-------|
| Home y fichas (CDN) | 1 200 req/s en el borde | Alta, barata | Casi todo *hit* |
| Búsqueda | 350 req/s al origen | Media | Índice en memoria |
| Ficha dinámica (precio, stock visible) | 500 req/s | Media | Caché de aplicación 5–15 s |
| Carrito | 80 req/s | Baja | Escritura ligera |
| Checkout | 12 pagos/s | Baja | Camino de dinero |
| Webhook de pasarela | 12 eventos/s | Baja | FaaS, [Capítulo 9](capitulo_09.md) |

En carga normal se cumplen percentiles **y** no se paga el pico. Doce réplicas de checkout un martes, o 50 instancias FaaS calientes de madrugada, son ociosidad cara.

### Carga pico

En un 11.11 el catálogo puede multiplicarse por 8–15 y el checkout por 6–10, con **formas distintas**. El catálogo recibe una meseta ancha de lectura anónima, con crestas cuando entra un *push*. El checkout recibe ráfagas de 15–25 min, a menudo 10–40 min **después** del pico de navegación.

| Camino | Pico 11.11 (didáctico) | Multiplicador vs normal | Forma |
|--------|------------------------|-------------------------|-------|
| Búsqueda | 3 200 req/s | ×9 | Meseta 6–10 h con crestas |
| Ficha dinámica | 4 500 req/s | ×9 | Meseta; CDN absorbe HTML |
| Carrito | 400 req/s | ×5 | Crestas al abrir *push* |
| Checkout | 110 pagos/s | ×9 | Ráfagas de 15–25 min |
| Webhook | 110 eventos/s | ×9 | Sigue al checkout con retraso de segundos |

En el pico **la métrica del HPA importa**. El catálogo escala por RPS o CPU. El checkout escala mal solo por CPU: la espera a la pasarela deja CPU baja y concurrencia alta. El worker escala por cola. Los mínimos se suben **antes** de que el HPA despierte: la cresta de las 00:00 no espera al autoescalado.

### Carga degradada

Degradado significa que **una dependencia o un recurso** ya no da el régimen de diseño, y el sistema elige qué camino protege. Si la pasarela pasa de 400 ms a 1,2 s de p95, el presupuesto de 800 ms ya está roto con cobro síncrono: la respuesta es cola de “pago pendiente”, timeout con mensaje honesto o *circuit breaker* ([Capítulo 1](capitulo_01.md)), no más réplicas de checkout. Si el índice pierde un nodo, el catálogo sirve listados precomputados. Si el origen de stock está al 90 % de conexiones, la ficha recorta “quedan 3 unidades” y la reserva del pago sigue yendo al líder. El modo degradado se escribe **antes**: qué se apaga, qué se sirve *stale*, qué se encola, qué recibe 429. El Capítulo 13 medirá el SLO; aquí se diseña la capacidad de ceder.

### Carga enemiga

El cuarto escenario es un **scraper**, un agregador de precios, *credential stuffing* o un bot de inventario. Consume CPU de búsqueda, *misses* de CDN, conexiones, *egress* y logs. A 4 000 búsquedas/s es un ataque de capacidad. Si el HPA escala a 40 réplicas para servir al bot, el 11.11 paga en factura y en origen saturado.

Controles: cuota por IP, API key y sesión en el *gateway* ([Capítulo 6](capitulo_06.md)); WAF en el borde ([Capítulo 9](capitulo_09.md)); caché de listados sin `userId`; **máximo** de HPA; checkout en otro Deployment y otro *pool* que la búsqueda pública.

<!-- figura: Carga enemiga y caminos de catálogo -->
```mermaid
flowchart TB
  trafico[Trafico entrante]
  borde[Borde WAF y CDN]
  catalogo[Camino catalogo]
  checkout[Camino checkout]
  origen[(Indice y stock)]
  trafico --> borde
  borde -->|lectura cacheable| catalogo
  borde -->|pago autenticado| checkout
  catalogo --> origen
  checkout --> origen
```

El borde clasifica. El catálogo absorbe lectura y puede degradar. El checkout llega al origen con cupo reservado. Un *scraper* que atraviesa el WAF debe morir en cuota o en caché, no en el *pool* de PostgreSQL del cobro.

### Forma de tráfico: catálogo frente a checkout

La forma justifica Deployments, HPA y SLO distintos. El Capítulo 8 lo anticipó; aquí se concreta.

| Rasgo | Catálogo / búsqueda | Checkout |
|-------|---------------------|----------|
| Tipo de trabajo | Lectura, CPU e índice | Escritura, I/O, dependencia externa |
| Variabilidad | Mesetas largas | Ráfagas y colas de decisión |
| Tolerancia a *stale* | Segundos o un minuto en listados | Casi nula en stock y cobro |
| Fallo aceptable | Listado más pobre, 429 al anónimo | Rechazo explícito; nunca “pagado” en falso |
| Palanca de pico | CDN, caché, réplicas de lectura, HPA | Mínimo caliente, cupo de pasarela, cola, PDB |
| Coste dominante | *Egress*, índice, réplicas de lectura | Pasarela, base transaccional, réplicas calientes |

Un *load test* de solo búsqueda o solo checkout no prueba el 11.11. La sección 7 exige **mezcla**.

> **Detén y diseña.** Escribe el escenario enemigo de tu marketplace en una tabla de cinco campos. ¿Cuál es el **máximo** de réplicas de búsqueda que el HPA puede alcanzar antes de que el origen de stock note el *scraper*? Un número y una frase.

## 3. Presupuestos de latencia p50 / p95 / p99

La media miente. Si 99 peticiones tardan 80 ms y una tarda 8 000 ms, la media ronda 160 ms y quien espera en la cola larga abandona el pago. Los presupuestos se escriben en **percentiles**: **p50** (experiencia típica), **p95** (percentil de trabajo de este cuaderno) y **p99** (cola: *cold start*, *GC*, *lock*, reintento). Un p95 sano con p99 de 6 s sigue perdiendo pedidos.

El SLO didáctico del Capítulo 13 es **p95 < 800 ms** en `POST /checkout`. Este capítulo **parte** esos 800 ms entre saltos. El Capítulo 13 medirá el cumplimiento y el *error budget*.

### Cómo se parte un presupuesto

Reglas de trabajo:

1. **Mide de punta a punta** desde el SPA (o desde el *gateway*) hasta la respuesta. El percentil del pod de checkout solo no incluye red, BFF ni pasarela.
2. **Asigna a cada salto un techo**, no un deseo. La suma de techos más una holgura debe caber en 800 ms.
3. **Separa lo que controlas** (sesión, stock, persistencia) de lo que **contratas** (pasarela). Si el proveedor publica p95 de 400 ms, esos 400 ms salen del presupuesto antes de diseñar el resto.
4. **Los saltos en serie se suman**. Los saltos en paralelo se quedan con el máximo. Precio y stock pueden ir en paralelo; cobro y persistencia del “pagado”, no.
5. **El p99 se presupuesta aparte**. Un p95 de 800 ms con holgura cero produce un p99 de varios segundos en cuanto hay cola.

![Figura 15.1 — Presupuesto p95 de 800 ms del checkout: borde, sesion, stock, precio, pasarela, persistencia y holgura.](imagenes/fig15_presupuesto_latencia.svg)

### Desglose didáctico de 800 ms de checkout

Números de trabajo: ajústalos a tu traza real.

| Tramo | p50 objetivo | p95 techo | p99 techo | ¿Quién lo controla? |
|-------|--------------|-----------|-----------|---------------------|
| BFF, TLS, *gateway* | 25 ms | 80 ms | 140 ms | Equipo + borde |
| Sesión y carrito | 12 ms | 40 ms | 80 ms | Almacén de sesión |
| Reserva de stock | 40 ms | 120 ms | 220 ms | Inventario / ACL |
| Precio, cupón, impuestos | 15 ms | 50 ms | 90 ms | Motor de precios |
| Pasarela de pago | 180 ms | 400 ms | 700 ms | Proveedor (contrato) |
| Persistir pedido y *outbox* | 20 ms | 70 ms | 130 ms | PostgreSQL |
| Holgura (cola, GC, red interna) | — | 40 ms | 140 ms | Diseño |
| **Suma p95** | | **800 ms** | | |

La pasarela se lleva **la mitad** del p95. Esa es la lección. Un equipo que “optimiza el checkout” reescribiendo el serializador JSON mientras la pasarela aporta 400 ms está trabajando en el tramo equivocado. El tramo interno (BFF + sesión + stock + precio + persistencia + holgura) dispone de **400 ms** en p95. Si stock se va a 200 ms por un *lock*, el presupuesto interno se rompe aunque la pasarela cumpla.

El p99 **no** es la suma de los p99 de cada tramo: esa suma es un techo pesimista. Aun así, presupuestar p99 por tramo evita que un solo salto (Redis de sesión saturado, ACL SOAP de 2 s) se coma la cola. Objetivo didáctico: **p99 de checkout < 1 500 ms** en carga normal, y un p99 más laxo **escrito** en 11.11 si producto lo acepta. Un p99 no medido no se acepta.

### Presupuesto de catálogo y de búsqueda

El catálogo no hereda los 800 ms. El Capítulo 1 usó p95 de búsqueda < 400 ms en rebajas. Desglose didáctico de `GET /search`:

| Tramo | p95 techo | Notas |
|-------|-----------|-------|
| CDN / *gateway* | 40 ms | *Hit* de listado popular puede cerrar aquí |
| BFF | 30 ms | Agregación ligera |
| Índice de búsqueda | 180 ms | Consulta + *facets* |
| Enriquecer precio visible | 80 ms | Caché de aplicación; *miss* acotado |
| Holgura | 70 ms | Cola y red |
| **Total** | **400 ms** | |

Si el enriquecimiento de precio llama al motor en cada *hit* sin caché, 80 ms se convierten en 250 ms y el p95 de búsqueda se va a 570 ms. El Capítulo 7 ya eligió frescura: aquí se ve el **coste en milisegundos** de esa elección.

### Serie, paralelo y amplificación de cola

<!-- figura: Checkout en serie, paralelo y cola -->
```mermaid
flowchart LR
  spa[SPA checkout]
  bff[BFF]
  sesion[Sesion]
  stock[Stock]
  precio[Precio]
  pasarela[Pasarela]
  pedido[(Pedido)]
  spa --> bff --> sesion
  sesion --> stock
  sesion --> precio
  stock --> pasarela
  precio --> pasarela
  pasarela --> pedido
```

Sesión primero. Stock y precio en paralelo: el tramo dura lo que el más lento. Pasarela después, en serie: no se cobra un carrito sin reserva. Persistencia al final, con *outbox* ([Capítulo 5](capitulo_05.md)) para no acoplar el correo al clic.

La **amplificación de cola** aparece cuando un tramo se satura. Si el *pool* de conexiones a PostgreSQL está al 90 %, cada petición espera. Esa espera no está en el código: está en la utilización. Por eso la sección 4 trata saturación como parte del presupuesto de latencia, no como un tema de “infra”.

### Timeouts y medición

Cada salto lleva un **timeout menor que el techo del tramo**, coherente con el p99: sesión 80 ms, stock 250 ms, pasarela 1 200 ms (con “pago en verificación” si hay asincronía), BFF hacia el SPA 1 800 ms. Un timeout de pasarela de 15 s retiene hilos y conexiones: a 110 pagos/s son 1 650 pagos en vuelo, inviables en 4 réplicas.

El histograma de `POST /checkout` se mide en el BFF, con spans por tramo y percentiles en ventanas de 5 min en campaña. El RUM del SPA captura red móvil. Sin desglose, un p95 de 920 ms es una alarma; con desglose, es una decisión: negociar con la pasarela, acortar el *lock* de stock o admitir un SLO más laxo **por escrito**. El Capítulo 13 unificará el SLI.

## 4. Dimensionado y elasticidad: réplicas, saturación, cola

Capacidad es el trabajo que un camino sostiene **sin romper el presupuesto de latencia**. Un pod más, con el origen saturado, añade cola y factura.

### Saturación: el enemigo silencioso del p99

Un recurso (CPU, *pool* de conexiones, IOPS, cuota de pasarela, concurrencia FaaS) se satura cuando la utilización se acerca al 100 %. La latencia de cola crece de forma no lineal. Como regla de diseño, no como ley física:

| Utilización sostenida | Efecto típico en latencia | Uso en el marketplace |
|-----------------------|---------------------------|------------------------|
| 40–55 % | Cola corta; holgura para crestas | Checkout en hora normal |
| 60–70 % | Aún operable si el pico es predecible | Catálogo en meseta |
| 80–85 % | p99 se dispara; HPA llega tarde | Zona de riesgo en 11.11 |
| > 90 % | Timeouts, 503, reintentos que empeoran | Incidente de capacidad |

El mínimo de réplicas se calcula para **dejar holgura**, no para CPU al 90 %. Un checkout al 50 % en el pico sobrevive a una réplica caída y a un *rolling update*. Al 88 % se cae si el *drain* coincide con la cresta.

### De RPS a réplicas: una cuenta de orden de magnitud

Supón que un pod de checkout, en *load test* con la mezcla real, sostiene **25 pagos/s** con p95 < 800 ms y CPU al 60 %. El pico didáctico es 110 pagos/s.

- Réplicas mínimas en pico: `ceil(110 / 25) = 5`, más holgura de fallo: **6 o 7**.
- Si el *load test* se hizo sin pasarela real (mock de 20 ms), el pod “sostenía” 80 pagos/s. Esa cifra es ficción: el cuello era el mock. El dimensionado usa la **dependencia lenta**.

Para búsqueda, un pod sostiene 400 req/s con p95 < 400 ms. Pico 3 200 req/s: 8 pods, más holgura: **10**. El CDN reduce el RPS al origen; el dimensionado usa el RPS **después** del *hit ratio*. Si el 70 % de listados populares pega en CDN, el origen ve 960 req/s, no 3 200. Esa cuenta pertenece al diseño de caché (sección 5) y al de capacidad.

### HPA, mínimos y máximos: el Capítulo 8 encuentra la factura

El HPA declara réplicas según una métrica. En este capítulo se añaden tres números que el YAML a menudo olvida:

| Deployment | Mínimo normal | Mínimo 11.11 (precalentado) | Máximo | Métrica |
|------------|---------------|-----------------------------|--------|---------|
| `catalog-api` | 3 | 8 | 16 | RPS y CPU |
| `search-api` | 3 | 10 | 18 | RPS |
| `checkout-api` | 4 | 7 | 12 | Concurrencia y RPS, no solo CPU |
| `shipping-worker` | 2 | 4 | 10 | Profundidad de cola |

El mínimo precalentado se sube horas antes: el HPA tarda en ver la métrica y en pasar *readiness*. El máximo protege origen y factura frente a *scraper* y reintentos. El PDB del Capítulo 8 evita que un *drain* deje el checkout bajo el mínimo de dinero.

Orden de magnitud (~70 EUR/mes por réplica de servicio): checkout a 4 réplicas 24/7 ~280 EUR/mes; 7 réplicas solo 48 h de campaña es barato frente a perder el pico; 12 réplicas 24/7 ~840 EUR/mes y el origen puede seguir siendo el cuello. HPA sin máximo ni precalentado deja ociosidad el resto del año o llega tarde el 11.11.

### Cola: cuando el trabajo puede esperar

Miniaturas, correo, indexación y a veces la confirmación de pago viven en cola ([Capítulo 5](capitulo_05.md)). Si llegan 200 mensajes/s y cada worker procesa 40/s, hacen falta 5 workers, más holgura: 6–7. Una cola de 50 000 mensajes rompe la frescura de confirmación (< 2 min, Capítulo 13) aunque el checkout síncrono esté verde. El HPA del worker mira **lag**, no CPU. La cola también amortigua el pico: aceptar el pedido y encolar el cobro (`payment_pending`) cambia el SLI y el presupuesto del clic. Es decisión de arquitectura.

### Cuándo el GB-segundo de FaaS pierde

El [Capítulo 9](capitulo_09.md) dio la regla: FaaS gana en carga irregular y valles profundos; pierde en régimen alto y estable. Aquí se conecta con capacidad y con el pico.

Ejemplo webhook de pago, 512 MB, 200 ms, tarifa didáctica de hiperescalador:

| Régimen | Invocaciones/mes | GB-segundo | Lectura de coste |
|---------|------------------|------------|------------------|
| Normal | 2 millones | ~200 000 | Barato frente a un Deployment 24/7 |
| 11.11 (un día a 110/s, resto normal) | ~11 millones | ~1,1 millones | Sigue razonable si hay techo de concurrencia |
| Misma función con espera síncrona de 8 s | 2 millones | ~8 millones | El GB-segundo se dispara; la concurrencia se agota |

El GB-segundo **pierde** cuando el camino es síncrono y el p99 incluye *cold start*; cuando la duración se infla por SOAP o *polling*; cuando 3 000 búsquedas/s durante 12 h son una meseta (dos o tres réplicas reservadas ganan en euros y en p95); cuando reintentos y *gateway* duplican invocaciones; o cuando hace falta *provisioned concurrency* todo el mes. **Gana** en webhook, miniatura, correo y validación de CSV: valles reales, trabajo corto, *cold start* tolerable.

### Cuándo el Deployment 24/7 sobra

Un worker de miniaturas con 2 réplicas y CPU al 3 %, un *staging* con el mínimo de producción, o un `checkout-api` con 12 réplicas en febrero, sobran. Señales: CPU media < 15 % durante semanas sin exigir holgura extrema de p99; trabajo por evento que cabe en FaaS o en un *Job*; mínimo de HPA copiado del pico y no bajado el 12.11. La elasticidad de verdad **baja**: el plan incluye devolver mínimos, apagar generadores de carga y revisar logs del pico.

### Orígenes: la capacidad que el HPA no crea

Escalar pods no escala `max_connections` de PostgreSQL, ni IOPS, ni la cuota de la pasarela, ni el *throughput* del índice. Un plan de capacidad lista **techos de origen**:

| Origen | Techo didáctico | Síntoma si se ignora |
|--------|-----------------|----------------------|
| PostgreSQL conexiones | 400 (con proxy) | Timeouts de persistencia; p99 de checkout |
| Pasarela | 150 cobros/s contratados | 429 o latencia de 2 s |
| Índice de búsqueda | 4 000 qps | p95 de catálogo; *scraper* |
| Redis de sesión | 20 000 ops/s | Sesión de 40 ms pasa a 200 ms |
| FaaS concurrencia | 200 | Webhooks en 429; pedidos pagados sin asentar |

El checkout reserva cupo. El catálogo cede. El *scraper* no entra en el cupo de la pasarela.

## 5. Caché vs réplica vs precomputar

Tres palancas bajan latencia y carga de origen. Las tres **mueven frescura** ([Capítulo 7](capitulo_07.md)). Se elige por camino y se escribe la invalidación.

### Caché

Una caché (CDN, Redis, memoria) guarda un resultado caro cerca del consumidor. Baja latencia y carga de origen. Introduce **staleness** e invalidación.

| Dato | ¿Caché? | TTL didáctico | Invalidación |
|------|---------|---------------|--------------|
| HTML de ficha, imágenes | Sí, CDN | 60–300 s | *Purge* al publicar SKU |
| Listado popular de búsqueda | Sí, CDN o Redis | 15–60 s | TTL corto; *stale-while-revalidate* |
| Precio visible en ficha | Sí, aplicación | 5–15 s | Evento `PriceChanged` |
| Stock “quedan N” en ficha | Caché muy corta o no | 2–5 s | Evento de reserva; aceptar desfase |
| Sesión de checkout | Almacén de sesión, no CDN | Vida de sesión | Escritura directa |
| Resultado de `POST /checkout` | **No** | — | Cada pago es único |
| Carrito por `userId` | Almacén propio | Sesión | No es CDN |

Incluir `userId` en la clave de un listado convierte el CDN en un *proxy* caro ([Capítulo 9](capitulo_09.md)). Variar por país, moneda o un experimento de 2–3 valores es aceptable.

**Invalidación:** TTL (desfase máximo = TTL), evento (`PriceChanged`, `SkuPublished`) o versión en la clave (`ficha:sku:v42`). Invalidar todo el catálogo en cada SKU tira el *hit ratio* el 11.11. Se invalida **por clave**.

### Réplica de lectura

Una réplica (PostgreSQL *replica*, índice secundario, proyección) sirve consultas sin cargar al líder. Introduce **lag**: la ficha puede ver un precio de hace 200 ms o de 5 s. Encaja en historial de pedidos, backoffice y listados que no reservan stock. “¿Puedo pagar el último artículo?” va al líder o a un servicio de reserva ([Capítulo 7](capitulo_07.md)). Coste: otra instancia. Frente a la caché, sirve consultas **ad hoc**; frente a precomputar, no exige un *pipeline* de vistas.

### Precomputar

Precomputar materializa ranking de home, relacionados, facetas o tipo de cambio. El clic lee una vista barata; el trabajo caro ocurre en *batch* o por evento. Encaja cuando la frescura se mide en minutos y la lectura es masiva: el 11.11, la home precomputada en CDN puede ser la diferencia entre 8 y 20 réplicas de catálogo. El precio final del checkout se recalcula con reglas vigentes y cupón.

<!-- figura: Precomputar, caché o réplica -->
```mermaid
flowchart TB
  pregunta[Que frescura exige el camino]
  cache[Cache con TTL o evento]
  replica[Replica de lectura]
  precomp[Vista precomputada]
  lider[Lectura al lider]
  pregunta -->|segundos y clave estable| cache
  pregunta -->|consultas ad hoc| replica
  pregunta -->|lectura masiva predecible| precomp
  pregunta -->|invariante de dinero o stock| lider
```

### Trade-off con staleness (Capítulo 7)

| Palanca | Latencia | Carga de origen | Frescura | Coste típico |
|---------|----------|-----------------|----------|--------------|
| Caché CDN | Muy baja | Muy baja en *hit* | TTL | *Egress* + *requests* CDN |
| Caché Redis | Baja | Baja en *hit* | TTL o evento | Nodo Redis + invalidación |
| Réplica SQL | Media | Media | Lag de réplica | Instancia extra |
| Precomputar | Muy baja | Muy baja en lectura | Minutos | *Job* + almacenamiento |
| Leer el líder | Variable | Alta | Fuerte | Capacidad transaccional |

Si el precio de ficha puede ir 15 s atrasado, la caché de 15 s es válida. Si el stock del checkout no puede ir 15 s atrasado, esa caché está prohibida en el pago.

### Invalidación y el 11.11

En campaña *pricing* publica cada 30 s: un TTL de 5 min muestra precios viejos. Opciones: bajar TTL, invalidar por evento o precomputar cada minuto. La ADR mide *hit ratio* **y** quejas de precio.

> **Detén y diseña.** Nombra **un** dato del checkout que no entra en caché de CDN ni de Redis compartido, y **un** dato de ficha que sí puede ir 15 s atrasado. Una línea cada uno.

## 6. Coste por camino crítico y FinOps ligero

FinOps ligero es **hacer visible el coste de un camino** y usarlo en la ADR. El Capítulo 8 avisó que la factura no es solo el nodo; el 9 contó GB-segundo. Aquí: coste por pedido pagado y por búsqueda.

### Por qué el total mensual no basta

Una factura de 18 000 EUR/mes no dice si el checkout es sostenible. Con 400 000 pedidos pagados, la infra es 0,045 EUR por pedido, más pasarela. Si el margen bruto medio es 4,50 EUR, ese unitario es tolerable. Si un *scraper* y un índice mal cacheado suben la factura a 42 000 EUR, el coste por pedido se acerca a 0,11 EUR y el pico puede no caber. El número unitario entra en la conversación con producto.

### Caminos que se costean

| Camino | Unidad | Qué entra en el numerador | Orden de magnitud didáctico |
|--------|--------|---------------------------|-----------------------------|
| Búsqueda | 1 000 búsquedas | Cómputo de índice, Redis, *egress* de JSON, logs de consulta | 0,04–0,12 EUR / 1 000 |
| Ficha | 1 000 fichas | CDN, origen en *miss*, imágenes | 0,02–0,08 EUR / 1 000 |
| Checkout | 1 pedido pagado | Cómputo, base, pasarela (aparte), logs de auditoría | 0,03–0,09 EUR infra + tarifa de pasarela |
| Miniatura | 1 SKU publicado | FaaS + *object storage* | 0,001–0,004 EUR |
| Soporte IA (puente Cap. 11) | 1 sesión | Tokens + *retrieval* | 0,02–0,40 EUR según modelo |

La pasarela se cuenta **aparte** de la infraestructura: es coste de cobro, no de clúster. Mezclarlos oculta si el problema es el *take rate* o el Deployment ocioso.

### Anatomía de una factura de marketplace (mes normal)

Orden de magnitud para razonar:

| Línea | EUR/mes | Comentario |
|-------|---------|------------|
| Cómputo catálogo + búsqueda | 1 800 | 6–8 réplicas medias |
| Cómputo checkout + BFF | 1 200 | 4 réplicas calientes |
| Workers y FaaS | 350 | Valles reales |
| PostgreSQL + réplica | 1 600 | Multi-AZ |
| Redis sesión y caché | 280 | |
| CDN y *egress* | 2 400 | Imágenes; el villano silencioso |
| Logs, métricas, trazas | 1 100 | Retención y cardinalidad |
| Cola y correo | 220 | |
| **Total infra didáctico** | **~8 950** | Sin pasarela |

Si hay 250 000 pedidos pagados, la infra es ~0,036 EUR/pedido. Si el *egress* de imágenes se dispara porque el CDN no cachea variantes, la línea de 2 400 EUR puede irse a 7 000 EUR y el unitario casi se duplica **sin que el p95 se mueva**. Por eso FinOps ligero mira caminos, no solo CPU.

### Logs, *egress* e idle: tres fugas habituales

**Logs.** Un `info` por cada ítem de un listado de 40 SKU, a 3 200 búsquedas/s, dispara la ingesta. En campaña, observabilidad puede superar al cómputo. Táctica: muestreo de trazas, logs de negocio en checkout, *debug* apagado en catálogo, retención corta en pico, sin `userId` como etiqueta de métrica ([Capítulo 13](capitulo_13.md)).

***Egress*.** Una imagen de 1,8 MB servida desde el origen en cada ficha, sin CDN, paga red y origen. El borde del Capítulo 9 es también una decisión de coste; el *egress* se presupuesta en el camino de ficha.

**Idle.** Mínimos copiados del pico, *staging* al 100 % de prod, *provisioned concurrency* todo el mes, tres réplicas de índice en febrero. El idle no compra p95. Se revisa el 12.11 y cada mes.

### Coste del pico frente a coste del valle

El 11.11 puede costar en 48 h lo que una semana normal. Eso es aceptable si está **presupuestado**. Un techo didáctico: la infra de campaña (precalentado + HPA + logs + CDN) no supera 2,5× el coste de 48 h normales, salvo acuerdo. Si el *load test* muestra que hace falta 4×, la ADR elige: pagar, degradar catálogo, o recortar alcance de campaña.

Tabla de campaña (48 h):

| Línea | 48 h normales | 48 h 11.11 | Notas |
|-------|---------------|------------|-------|
| Cómputo | 200 EUR | 620 EUR | Precalentado + HPA |
| CDN / *egress* | 160 EUR | 780 EUR | Más fichas e imágenes |
| Logs y trazas | 70 EUR | 310 EUR | Más tráfico; muestreo obligatorio |
| Base y Redis | 120 EUR | 180 EUR | IOPS y réplica |
| **Total** | **550 EUR** | **1 890 EUR** | ~3,4×; revisar techo 2,5× o aceptar por escrito |

Si el total 11.11 se va a 4 000 EUR porque el HPA de búsqueda no tenía máximo y el *scraper* escaló a 40 pods, el plan de capacidad falló en la sección 2, no en “FinOps”.

### Etiquetas y dueño

Cada recurso lleva etiquetas mínimas: `path=checkout|catalog|search|async`, `env=prod|staging`, `campaign=none|1111`. Sin eso, el coste por pedido es una estimación de pasillo. El dueño del camino (equipo de checkout, equipo de catálogo) ve su unitario. La IDP del Capítulo 9 puede exigir la etiqueta en el *golden path*.

### Relación con el presupuesto de latencia

Bajar 50 ms puede costar 2 000 EUR/mes o un índice. La ADR escribe **euros y milisegundos**. Pasar de 800 a 760 ms no justifica duplicar el clúster; un p95 de 1 400 ms en checkout sí justifica capacidad o cobro asíncrono.

## 7. Plan de capacidad 11.11: load test, techos, degradación, freeze

El 11.11 es el examen. El plan de capacidad es un documento corto con dueños y números. El laboratorio lo pide entregable.

### Calendario

| Cuándo | Qué |
|--------|-----|
| T−21 días | Escenarios de carga firmados (normal, pico, degradado, enemigo) |
| T−14 días | *Load test* de mezcla en *staging* dimensionado; lista de techos de origen |
| T−10 días | *Load test* de pico; p95/p99 por camino; cuellos |
| T−7 días | *Game day* de degradación: pasarela lenta, réplica de búsqueda caída |
| T−3 días | *Freeze* de features en checkout y stock; solo *fixes* |
| T−1 día | Precalentar mínimos de HPA; revisar cuotas de pasarela y FaaS |
| T0 | Sala de capacidad (no solo de incidentes): RPS, saturación, p95, cola |
| T+1 día | Bajar mínimos; informe de coste 48 h; *post* de capacidad |

La sala de capacidad mira **si el sistema cabe**. El *war room* de incidentes es del Capítulo 13.

### Load test: qué se dispara

Un *load test* útil usa **mezcla** de catálogo, búsqueda, carrito y checkout (sección 2); dependencias reales o *stubs* con latencia de producción (un mock de pasarela a 20 ms invalida el p95); **30–45 min** de meseta más una cresta de 10 min; un ensayo aparte de *scraper* a 2× con máximo de HPA; y parada si el p95 de checkout supera 800 ms, el error de infra 0,5 % o la saturación de origen 85 %.

Números de un ensayo didáctico aprobado:

| Camino | RPS objetivo | p95 medido | p99 medido | Resultado |
|--------|--------------|------------|------------|-----------|
| Búsqueda | 3 200 | 340 ms | 610 ms | Pasa (< 400 / < 800) |
| Ficha | 4 500 | 90 ms | 180 ms | Pasa (CDN) |
| Checkout | 110 | 760 ms | 1 380 ms | Pasa (< 800 / < 1 500) |
| Webhook | 110 | 240 ms | 480 ms | Pasa |

Si checkout da p95 940 ms y el span de pasarela es 620 ms, el *load test* no pide “más pods”: pide cupo, timeout o diseño asíncrono.

### Techos

Techos duros: máximo de réplicas, cuota de pasarela y de FaaS, `max_connections` e IOPS, RPS de origen tras CDN, GB/día de logs y coste de 48 h. Cada techo tiene **acción escrita** (429, degradar, encolar o parar el ensayo).

### Degradación: catálogo sí, cobro no

La degradación es una **escalera** que recorta catálogo y protege el cobro.

<!-- figura: Escalera de degradación: catálogo sí, cobro no -->
```mermaid
flowchart TB
  sano[Regimen sano]
  nivelUno[Degradar recomendaciones y facets]
  nivelDos[Listados stale y busqueda mas pobre]
  nivelTres[Cola virtual en catalogo]
  cobro[Checkout protegido]
  sano --> nivelUno --> nivelDos --> nivelTres
  sano --> cobro
  nivelUno --> cobro
  nivelDos --> cobro
  nivelTres --> cobro
```

Escalera didáctica:

1. **Nivel 0.** Todo encendido. Percentiles en presupuesto.
2. **Nivel 1.** Se apagan recomendaciones personalizadas y *facets* caros. La búsqueda léxica sigue. El checkout no cambia.
3. **Nivel 2.** Listados *stale* (TTL más largo). Ficha sin stock numérico (“disponible / no disponible”). El checkout sigue reservando en el líder.
4. **Nivel 3.** Cola virtual o 429 en catálogo anónimo. Compradores con carrito autenticado pasan. El cobro sigue.
5. **Nunca.** Marcar pagado sin confirmación. Cachear el resultado del checkout. Compartir el *pool* de checkout con el *scraper*.

Producto firma la escalera **antes** del 11.11. El día del pico no se inventa el nivel 2 en un chat.

### Freeze y ensayo

T−3 días: sin features en checkout, stock, precios ni pasarela; solo *fixes* con *canary*. El *freeze* se justifica por riesgo de no caber en el pico. Un *game day* de 90 min inyecta 800 ms extra en la pasarela, tira una réplica de búsqueda y lanza el *scraper* de ensayo: el checkout debe seguir en presupuesto (p95 se mueve < 50 ms). Sin ese ensayo, el plan es una hipótesis.

## 8. Qué no optimizar (YAGNI de rendimiento)

YAGNI de rendimiento: **no optimizar lo que no está en un escenario, no está en el camino crítico, o no mueve el percentil ni el coste unitario**.

### Lista de no-objetivos habituales

| Tentación | Por qué suele ser YAGNI | Qué hacer en su lugar |
|-----------|-------------------------|------------------------|
| Reescribir un servicio en otro lenguaje “porque es más rápido” | El p95 está en la pasarela o en el *N+1* | Medir spans; atacar el tramo dueño |
| Caché de checkout por `userId` | Rompe frescura y puede servir un pago ajeno | No cachear mutaciones de dinero |
| Subir a 50 réplicas “y ya” | El origen o la pasarela siguen iguales; la factura no | *Load test*, techos, HPA con máximo |
| *Service mesh* para “bajar latencia” | Añade hops; el Capítulo 8 lo trató como complejidad | Medir; mesh si hay otro motivo |
| p99 de 50 ms en el worker de miniaturas | Nadie espera ese percentil | SLO de frescura en minutos |
| Compactar JSON a mano | Ahorro de microsegundos; coste de mantenimiento | Compresión HTTP en el borde |
| Tres capas de caché el día uno | Invalidación imposible | Una caché con TTL escrito |
| Optimizar el *batch* nocturno al milisegundo | Fuera del clic | Coste del *job*, no p95 |

Hay trabajo de rendimiento si un escenario **falla** en medición, el *load test* **no cabe** en techos de origen o de coste, el unitario **rompe** el margen, o un cambio de producto **invalida** el presupuesto. Si nada de eso ocurre, el laboratorio de este capítulo rinde más que un *profiler* del worker de PDF.

### Puente a observabilidad (Capítulo 13)

El Capítulo 13 convertirá el p95 de checkout en **SLI de latencia**, los 800 ms en **SLO** y el incumplimiento en ***error budget***. Este capítulo deja histogramas por camino, spans por tramo, percentiles de campaña, saturación, cola, coste y RPS. Un p95 verde con factura 4× es un fallo de plan. El tablero de incidentes no se diseña aquí.

### Puente a IA (Capítulo 11)

El Capítulo 11 pondrá modelos en búsqueda y soporte, con presupuesto de **tokens por sesión**, latencia de *retrieval* + inferencia y coste por ticket. El LLM no entra en el hilo de checkout. Un p95 de soporte de 1,2 s se parte como los 800 ms de pago. Un bot a 0,40 EUR/ticket que ahorra 0,15 EUR de agente es un agujero de unit economics. En 11.11 el chat puede degradar a FAQ antes que el cobro. La cuota del modelo es un techo de origen más.

### Cierre del hilo

Al terminar este capítulo el marketplace tiene caminos con forma de tráfico, presupuestos de milisegundos, réplicas con mínimo y máximo, caché con frescura, coste por pedido y por búsqueda, y un plan 11.11. El Capítulo 11 añadirá agentes y tokens. El Capítulo 13 convertirá las medidas en SLO. La capacidad y la factura quedan diseñadas aquí.

## 9. Errores frecuentes en el marketplace

La capacidad se pierde en atajos que “mejoran” un número y rompen el escenario: cachear el cobro, subir réplicas sin mirar la pasarela, o ensayar con un mock de 20 ms. El síntoma el 11.11 es un p95 de checkout fuera de presupuesto, una factura 4× o un catálogo que tumba el origen. Esta sección traduce esos fallos a causa y corrección, con medidas del marketplace B2C.

| Error | Síntoma | Causa | Corrección |
|-------|---------|-------|------------|
| Cachear `POST /checkout` | Un comprador ve el pago de otro o un cobro viejo | Redis o CDN delante de una mutación de dinero | No cachear checkout; `Idempotency-Key` y lectura al registro |
| HPA sin máximo | El *scraper* escala búsqueda a 40 pods; la factura se dispara | Elasticidad sin techo ni 429 | Máximo de réplicas, cuota y ensayo enemigo |
| *Load test* con pasarela a 20 ms | El ensayo “pasa” y producción da p95 1 100 ms | El *stub* no reproduce el tramo dueño (400 ms contractuales) | Dependencia real o *stub* con latencia de producción |
| Degradar el cobro | En pico se marca pagado sin reserva o se salta el stock | La escalera recorta invariantes para “ir más rápido” | Degradar catálogo; checkout conserva reserva y confirmación |
| Dimensionar con el martes medio | El 11.11 no cabe; el HPA llega tarde | Un solo escenario normal; sin precalentado | Cuatro cargas; mínimos de campaña subidos en T−1 |
| Logs *debug* por SKU | Observabilidad supera al cómputo; p95 sube por I/O | Cada ítem del listado escribe una línea | Muestreo, retención corta en pico, sin `userId` como etiqueta |

<!-- figura: Error: scraper que dispara el HPA de búsqueda -->
```mermaid
flowchart TB
  scraper[Scraper catalogo]
  searchHpa[HPA busqueda]
  origen[Origen indice]
  checkoutSvc[Checkout]
  pasarela[Pasarela]
  cdn[CDN ficha]
  scraper --> searchHpa --> origen
  checkoutSvc --> pasarela
  cdn --> origen
  searchHpa -.->|sin maximo| origen
  checkoutSvc -.->|cache de cobro| cdn
```

Las flechas punteadas son los atajos ilegales: un HPA sin techo empuja el origen, y cachear el cobro en el borde sirve mutaciones como si fueran fichas. El camino sólido separa CDN de lectura, checkout caliente y pasarela con timeout escrito.

> **Detén y diseña.** Toma el p95 de checkout (800 ms) y el de búsqueda (400 ms). Escribe un techo de origen que el HPA no puede saltarse y un dato que no entra en caché. Si tu plan responde al *scraper* solo con “más pods”, o si el *load test* usa una pasarela instantánea, corrige el presupuesto antes del laboratorio.

### El ensayo que miente porque la pasarela es un mock feliz

*Staging* ejecuta 110 pagos/s durante 40 min. El *stub* de la pasarela responde en 20 ms. Checkout mide p95 310 ms y el informe declara capacidad. El 11.11 la pasarela real publica p95 400 ms y, en degradado, 800 ms. El span de pago se come el presupuesto; el p95 de producción llega a 1 100 ms. Subir de 7 a 50 réplicas deja el percentil casi igual: el tramo dueño no era CPU de checkout.

El *load test* útil copia la mezcla (búsqueda, ficha, carrito, pago) y la latencia de cada dependiente. Si no hay pasarela de ensayo, el *stub* inyecta 400 ms de p95 y una cola. Si checkout supera 800 ms, el ensayo no se aprueba sin ADR. Cuando el span de pasarela ya es 620 ms, el diseño cambia (timeout, cobro asíncrono, cupo) antes de comprar nodos.

Little sigue aplicando. Una pasarela lenta ocupa concurrencia. El HPA por CPU no ve esa cola si los hilos esperan I/O. La métrica de checkout mira concurrencia y RPS. Si el presupuesto interno de checkout es 400 ms y la pasarela se lleva 400 ms, no queda holgura para un mock optimista.

### Caché de cobro y ficha servida como si fuera pago

Producto pide “acelerar el checkout” y alguien propone Redis con clave `checkout:{userId}` y TTL 30 s. El primer POST guarda la respuesta. Un reintento, un doble clic o un cambio de carrito puede devolver un `orderId` viejo. En el peor caso, una clave mal construida sirve el pago de otra sesión. El CDN, útil en `GET /ficha/{sku}`, no entiende `Idempotency-Key` ni el estado de la reserva.

La ficha sí admite TTL. El precio promocional puede ir 15 s atrasado si el cobro relee el registro. El stock numérico puede degradarse a “disponible / no disponible” en nivel 2 de la escalera. El resultado de pagar no entra en esa lista. El [Capítulo 7](capitulo_07.md) ya separó proyección y registro; aquí la misma regla se mide en milisegundos y en incidentes de dinero.

Invalidar por clave importa en catálogo. Un cambio de precio borra `listing:{id}` y deja que el siguiente GET reconstruya. Un *flush* global de Redis en pico tira el *hit ratio* y empuja el origen justo cuando el 11.11 necesita la caché. El plan de capacidad escribe TTL, invalidación y qué lecturas van al primario.

### El scraper que factura el clúster

A las 11:11 un agregador lanza 4 000 búsquedas/s. El HPA de búsqueda no tiene máximo. El clúster escala de 10 a 40 pods. El índice y PostgreSQL de lectura llegan a 85 % de saturación. El p95 de búsqueda sube; checkout, si comparte pool o nodo, se mueve más de 50 ms. La factura de 48 h pasa de 1 890 EUR a más de 4 000 EUR. El *war room* habla de “ataque”; el plan de capacidad no había ensayado la carga enemiga.

Tres controles cierran el hueco. Cuota y 429 en el gateway para anónimo agresivo. HPA con máximo alineado al techo del índice. Ensayo aparte a 2× de *scraper* con ese máximo. El checkout no comparte el pool del *scraper*. La escalera de degradación puede pasar listados a *stale* y apagar *facets* antes de tocar el cobro. Producto firma esa escalera en T−7, no en el chat del pico.

El precalentado cubre el otro extremo: el HPA reacciona tarde a una cresta anunciada. T−1 sube mínimos de checkout y búsqueda. T+1 los baja. Copiar el mínimo del pico todo febrero es idle: paga réplicas que no compran p95. El coste unitario por pedido pagado hace visible esa fuga, junto con *egress* de imágenes sin CDN y logs *debug* de cada SKU.

## Resumen del capítulo

1. El rendimiento es un **atributo de calidad medible**. Un escenario del Capítulo 1 (fuente, estímulo, artefacto, respuesta, medida) sustituye el mandato de “hacerlo rápido”.
2. Latencia, *throughput* y utilización no se intercambian. La ley de Little recuerda que una dependencia lenta ocupa concurrencia y capacidad.
3. Hay cuatro cargas: **normal, pico, degradado y enemigo**. El *scraper* es un problema de capacidad y de factura; el HPA necesita máximo.
4. Catálogo y checkout tienen **formas de tráfico distintas**: meseta de lectura frente a ráfagas de dinero. El *load test* usa mezcla, no un solo GET.
5. Los presupuestos se escriben en **p50 / p95 / p99**. Los 800 ms de checkout se parten por tramos; la pasarela puede llevarse la mitad; los saltos en serie se suman.
6. El dimensionado deja **holgura de saturación**. El HPA del Capítulo 8 se completa con mínimo precalentado, máximo y métrica adecuada (concurrencia en checkout, lag en workers).
7. El **GB-segundo** pierde en mesetas síncronas y gana en valles; el **Deployment 24/7** sobra cuando el mínimo se copió del pico o el trabajo es esporádico.
8. **Caché, réplica y precomputar** bajan latencia y carga a cambio de frescura (Capítulo 7). La invalidación es por clave. El checkout no se cachea.
9. El **coste por camino** (pedido pagado, mil búsquedas) hace visible *egress*, logs e idle. El pico 11.11 se presupuesta en euros, no solo en pods.
10. El plan 11.11 incluye *load test*, techos, escalera de degradación (catálogo sí, cobro no) y *freeze*. No se optimiza lo que no falla un escenario. El Capítulo 13 medirá SLI de latencia; el 11, tokens y coste por sesión.

## Preguntas de repaso

1. Redacta un escenario de calidad de rendimiento para el checkout en 11.11 con los cinco campos del Capítulo 1. ¿Por qué “que sea rápido” no sirve como medida?
2. ¿En qué se diferencia la forma de tráfico del catálogo de la del checkout, y qué implica para la métrica del HPA?
3. Un *scraper* dispara el HPA de búsqueda hasta el máximo del clúster. ¿Qué tres controles de arquitectura faltaban, además de “más pods”?
4. Parte 800 ms de p95 de checkout: asigna techos a pasarela, stock y sesión. ¿Qué tramo no controla el equipo y cómo cambia el diseño si ese tramo publica 700 ms?
5. ¿Por qué un p95 sano con un p99 de 6 s sigue siendo un problema de capacidad y de producto?
6. Un pod de checkout sostiene 25 pagos/s en *load test* con pasarela real. El pico es 110 pagos/s. ¿Cuántas réplicas mínimas propones y por qué no basta `ceil(110/25)`?
7. ¿Cuándo pierde el GB-segundo de FaaS frente a un Deployment, usando búsqueda y webhook como contrapunto? ¿Cuándo sobra un Deployment 24/7?
8. Compara caché, réplica de lectura y precomputar para la home del 11.11. ¿Qué dato del checkout no entra en ninguna de las tres?
9. Calcula en orden de magnitud el coste de infra por pedido si la factura es 9 000 EUR/mes y hay 250 000 pedidos pagados. Nombra dos fugas (logs, *egress*, idle) que pueden duplicar ese unitario.
10. Describe la escalera de degradación del 11.11. ¿Qué se apaga primero y qué no se apaga nunca? ¿Qué puente hay con el SLI de latencia del Capítulo 13 y con los tokens del Capítulo 11?

## Laboratorio práctico: presupuesto de p95 y techo de coste

**Objetivo**: diseñar el presupuesto de p95 y el techo de coste de **checkout** y **catálogo**. El entregable es un plan de capacidad. Dominio: compradores, vendedores, pasarela, stock.

### Pasos

1. **Escenarios de carga.** Cuatro escenarios (normal, pico, degradado, enemigo) para catálogo y checkout, con fuente, estímulo, artefacto, respuesta y medida. Forma: meseta frente a ráfaga.
2. **Presupuesto de latencia desglosado.** Parte el p95 de `POST /checkout` (800 ms salvo justificación) en borde/BFF, sesión, stock, precio, pasarela, persistencia y holgura. Igual con `GET /search` (400 ms). Marca paralelismo y dibuja el Mermaid del checkout.
3. **Dimensionado.** Con RPS de pico y *throughput* por réplica, calcula mínimos normales, precalentados 11.11 y máximos de HPA. Nombra dos techos de origen y la métrica de cada HPA.
4. **Métrica de coste.** EUR/mes de cómputo, datos, CDN/*egress* y logs. Coste por pedido pagado y por 1 000 búsquedas. Techo de 48 h. Una línea de idle a recortar el 12.11.
5. **Plan de pico.** Calendario T−21 a T+1, parada del *load test*, escalera de degradación (catálogo sí, cobro no), *freeze* y ensayo del *scraper*.
6. **Mini-ADR.** Una decisión (presupuesto de checkout, caché de ficha o runtime del webhook). Cinco campos del [Capítulo 1](capitulo_01.md), alternativa descartada, un número de latencia y uno de coste.

### Criterios de autoevaluación

- [ ] Los cuatro escenarios tienen medida en percentil y error, no solo “pico alto”.
- [ ] El presupuesto de checkout suma <= 800 ms en p95 e incluye la pasarela como tramo.
- [ ] Catálogo y checkout tienen HPA con mínimo, máximo y métrica distinta.
- [ ] Hay un techo de origen que el HPA no puede saltarse.
- [ ] El coste unitario (pedido y búsqueda) está calculado, aunque sea orden de magnitud.
- [ ] La escalera de degradación protege el cobro y nombra qué se apaga en catálogo.
- [ ] La mini-ADR descarta una alternativa concreta (por ejemplo, cachear checkout o subir a 50 réplicas).
- [ ] Ningún entregable cachea `POST /checkout` por `userId`.

Entrega sugerida: tablas de escenarios, presupuesto y HPA; un Mermaid del checkout; la mini-ADR; el techo de coste 48 h.

### Ejemplo A — Marketplace 11.11

**Contexto.** Marketplace B2C, pico 11.11. Carga normal: 350 búsquedas/s, 12 pagos/s. Pico: 3 200 búsquedas/s, 110 pagos/s. Pasarela p95 contractual: 400 ms. SLO didáctico de checkout: p95 < 800 ms.

**Escenarios (extracto).**

| Carga | Catálogo | Checkout |
|-------|----------|----------|
| Normal | 350 req/s; p95 < 300 ms | 12 pagos/s; p95 < 800 ms |
| Pico | 3 200 req/s; p95 < 400 ms | 110 pagos/s; p95 < 800 ms; p99 < 1 500 ms |
| Degradado | Índice N−1; listados *stale*; p95 < 500 ms | Pasarela +400 ms; timeout escrito; cobro no se marca en falso |
| Enemigo | 4 000 req/s de *scraper*; 429; HPA máx. 18 | Checkout p95 se mueve < 50 ms |

**Presupuesto checkout p95.** BFF 80 + sesión 40 + stock 120 + precio 50 + pasarela 400 + persistencia 70 + holgura 40 = 800 ms. Stock y precio en paralelo: el tramo paralelo aporta el máximo, no la suma. p99 de trabajo: 1 500 ms.

**Presupuesto búsqueda p95.** *Gateway* 40 + BFF 30 + índice 180 + precio visible 80 + holgura 70 = 400 ms. Precio visible con caché de 10 s.

**Dimensionado.** Checkout: 25 pagos/s por pod → mínimo normal 4, precalentado 7, máximo 12; HPA por concurrencia y RPS. Búsqueda: 400 req/s por pod, 70 % *hit* CDN en listados populares → origen ~960 req/s en pico de listado, pero la búsqueda no cacheable sigue alta: mínimo 3, precalentado 10, máximo 18; HPA por RPS. Techos: pasarela 150 cobros/s; PostgreSQL 400 conexiones con proxy.

**Coste.** Infra mes normal ~8 950 EUR; 250 000 pedidos → ~0,036 EUR/pedido. Búsqueda ~0,08 EUR / 1 000. Techo 48 h 11.11: 2 200 EUR (se acepta ~3,4× frente a 550 EUR normales, por escrito, porque el 2,5× no cubre CDN). Idle a recortar el 12.11: bajar checkout de 7 a 4 y búsqueda de 10 a 3.

**Plan.** *Load test* T−10 con mezcla y pasarela *stub* a 400 ms p95. *Freeze* T−3 en checkout y stock. Escalera: recomendaciones → *facets* → stock numérico en ficha → 429 anónimo. Cobro intacto. El Mermaid del camino es el de la sección 3.

**Mini-ADR.** *Contexto*: p95 de checkout 800 ms; pasarela 400 ms; 11.11 a 110 pagos/s. *Decisión*: checkout en Deployment caliente, mínimo 7 en campaña, máximo 12, sin FaaS síncrono; presupuesto interno 400 ms. *Alternativa descartada*: FaaS en el clic de pagar (cold start y GB-segundo en meseta). *Consecuencias*: p99 predecible; coste de 4 réplicas el resto del año; cupo de pasarela 150/s. *Estado*: aceptada.

### Ejemplo B — Plataforma de entradas y conciertos

**Contexto.** Venta a la hora anunciada. El pico es una **cresta de 3–8 minutos**: 80 000 concurrentes, 2 500 intentos de reserva/s el primer minuto, luego cola. El catálogo es la ficha del evento, cacheable. El cobro es reserva + pago.

**Escenarios.** Normal: 20 reservas/s. Pico: 2 500 intentos/s durante 180 s, luego 200/s en cola virtual. Degradado: pasarela lenta; la reserva no se marca pagada. Enemigo: bots de reventa a 10 000 req/s sobre el botón de compra.

**Presupuesto.** “Entrar a la cola” p95 < 200 ms (solo encolar). El pago, al turno, hereda ~800 ms. Un POST síncrono a 2 500/s el segundo 0 no cabe en pasarela ni en stock de asientos.

**Dimensionado.** Workers de reserva a 150 confirmaciones/s (techo de aforo y pasarela), no a 2 500. API de cola precalentada 30 min antes, con máximo estricto. Ficha en CDN. Bots: cola, *captcha* de riesgo y cuota por cuenta.

**Coste.** Unitario por **entrada pagada**, no por intento. Logs *debug* de cada intento arruinan la factura de 8 minutos. La cresta puede costar 8× una hora normal; se presupuesta (~1 200–2 000 EUR de infra de apertura, orden de magnitud).

**Plan.** *Load test* de 3 min a 2 500/s en la cola y 150/s en pago. La ficha sigue; la cola informa posición; el cobro no se salta. *Freeze* 72 h antes.

**Mini-ADR.** *Contexto*: cresta, reventa, pasarela a 150 cobros/s. *Decisión*: cola virtual; pago al turno; ficha en CDN. *Alternativa descartada*: 50 réplicas de checkout síncrono al segundo 0. *Consecuencias*: espera visible; invariante de aforo; p95 de cola < 200 ms. *Estado*: aceptada.

**Presupuesto y techos de la apertura (extracto):**

| Tramo | p95 techo | Notas |
|-------|-----------|-------|
| GET ficha del evento | 80 ms | CDN; *cache key* sin `userId` |
| POST entrar a la cola | 200 ms | Solo encolar; no reserva asiento |
| Espera en cola virtual | visible | Posición y ETA; no es p95 de pago |
| Reserva + pago al turno | 800 ms | Pasarela 400 ms; aforo en el líder |
| Webhook de cobro | 400 ms | Idempotente; no marca pagado dos veces |

```yaml
# capacidad-apertura-concierto.yaml
rps:
  colaIntentoPico: 2500
  pagoAlTurno: 150
  botsReventa: 10000
hpa:
  apiCola: { minPreca: 12, max: 20, metric: rps }
  workersPago: { min: 6, max: 10, metric: concurrency }
techos:
  pasarelaCobrosPorSegundo: 150
  aforoAsientos: 18000
  logsGbEnCresta: 8
degradacion:
  - apagar recomendaciones de otros eventos
  - ficha stale 30 s
  - captcha de riesgo y 429 a bots
  - nunca saltar aforo ni marcar pagado sin pasarela
paradaLoadTest:
  p95ColaMs: 200
  p95PagoMs: 800
  errorInfra: 0.005
```

El *load test* dispara 3 min a 2 500 intentos/s en la cola y 150/s en pago, con *stub* de pasarela a 400 ms. Un mock a 20 ms invalidaría el p95 de cobro. Los bots a 10 000 req/s reciben 429 o *captcha* sin mover el p95 de cola más de 20 ms. El unitario es por entrada pagada. El laboratorio queda incompleto si dimensiona checkout síncrono a 2 500/s el segundo 0.

### Ejemplo C — Anti-ejemplo: lo que no se entrega

Entregables **inválidos**. Si el laboratorio se parece a esto, no está terminado.

**Anti-entrega 1: cachear el checkout por `userId`.** Guardar en Redis `POST /checkout` con clave `checkout:{userId}` puede devolver un pago viejo o ajeno. El checkout es una mutación con `Idempotency-Key` ([Capítulo 6](capitulo_06.md)). **Qué no entregar:** CDN delante del pago, TTL de 30 s sobre el cobro, o clave por usuario sin dueño de invalidación.

**Anti-entrega 2: “subir réplicas a 50 y ya”.** El *load test* da p95 1 100 ms y el span de pasarela 700 ms. Subir de 7 a 50 réplicas deja el p95 en 1 050 ms, sube PostgreSQL de 180 a 390 conexiones y triplica la factura. **Qué no entregar:** `maxReplicas: 50` sin techo de origen, spans ni techo de coste.

**Anti-entrega 3: presupuesto sin números, un solo escenario o cobro degradado.** “El checkout debe ser ágil” sin p95, tramos, RPS ni euros no es un plan. Dimensionar con el promedio de un martes ignora el 11.11 y el *scraper*. Saltar la reserva de stock o marcar pagado al crear el *PaymentIntent* apaga invariantes de dinero. **Qué no entregar:** prosa sin tabla, HPA sin máximo, o una escalera que “aligera” el cobro.

**Qué sí entregar, en una frase.** Escenarios con medida, presupuesto de 800 ms desglosado, HPA con mínimo y máximo, coste por pedido, plan 11.11 con catálogo degradable y cobro protegido, y una ADR que descarte caché de checkout o réplicas infinitas.

Sustituye los números didácticos por los de tu *load test* o por un pico hipotético documentado como en el Capítulo 1.

## Glosario

| Término | Definición breve |
|---------|------------------|
| **Carga degradada** | Una dependencia no da el diseño; el sistema aplica un modo escrito. |
| **Carga enemiga** | Tráfico abusivo (*scraper*, bots) que consume capacidad y factura. |
| **Carga pico** | Cresta o meseta de campaña que dimensiona máximos y precalentado. |
| **Cola virtual** | Amortiguador que admite intentos y libera trabajo al ritmo del origen. |
| **Coste unitario** | Euros por pedido pagado, mil búsquedas o sesión de soporte. |
| **Degradación** | Escalera de recortes que protege el camino crítico. |
| **Dimensionado** | Réplicas, concurrencia y techos para sostener un escenario sin romper el presupuesto. |
| **Egress** | Tráfico de salida de red; línea cara de fichas e imágenes. |
| **FinOps ligero** | Coste por camino usado en la ADR. |
| **Freeze** | Ventana sin features nuevas en caminos críticos antes de un pico. |
| **GB-segundo** | Coste FaaS: memoria por duración; pierde en mesetas síncronas. |
| **Holgura** | Margen de milisegundos o de utilización para cola, GC, fallos y crestas. |
| **HPA** | Autoescalado horizontal con mínimo, máximo y métrica por camino. |
| **Idle** | Capacidad pagada que no compra percentil ni *throughput* útil. |
| **Invalidación** | Caducar o reescribir una clave de caché por TTL, evento o versión. |
| **Ley de Little** | Relación estable entre concurrencia, *throughput* y latencia media. |
| **Load test** | Ensayo de carga con mezcla, duración y dependencias realistas. |
| **p50 / p95 / p99** | Percentiles de latencia: mediana, cola del 5 %, cola del 1 %. |
| **Precalentado** | Subida manual de mínimos antes del pico, porque el HPA llega tarde. |
| **Precomputar** | Materializar una vista de lectura cara para servirla barata y menos fresca. |
| **Presupuesto de latencia** | Reparto de un techo de milisegundos entre los tramos de un camino. |
| **Saturación** | Utilización alta de un recurso; dispara la latencia de cola y el p99. |
| **Techo de origen** | Límite de base, pasarela, índice o cuota que el HPA no supera. |
| **YAGNI de rendimiento** | No optimizar lo que no falla un escenario ni mueve el coste unitario. |

## Lecturas recomendadas

- Martin Kleppmann — *Designing Data-Intensive Applications* (a alto nivel: latencia de cola, réplicas, caché y el coste de la frescura; no hace falta el detalle de cada motor).
- Google — *Site Reliability Engineering*, capítulos sobre latencia y sobre cómo los percentiles y la cola dominan la experiencia (el SLO y el *error budget* se trabajan en el Capítulo 13).
- AWS — pilares *Performance Efficiency* y *Cost Optimization* del Well-Architected Framework (adaptar al proveedor que uses: medir, dimensionar, eliminar idle).
- Brendan Gregg — *Systems Performance* (utilización, saturación y por qué la media oculta la cola; lectura de consulta).
- Documentación de tu HPA, de tu CDN y de tu pasarela: cuotas y percentiles publicados son techos de arquitectura.

**Anterior:** [Capítulo 9](capitulo_09.md) — Serverless, edge y plataformas para desarrolladores

**Siguiente:** [Capítulo 11](capitulo_11.md) — Arquitecturas para IA, agentes y automatización
