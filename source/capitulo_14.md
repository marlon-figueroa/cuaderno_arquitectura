---
chapter: 14
part: evolucion
status: complete
---

# Cap. 14: Modernización de aplicaciones y gestión de deuda técnica

## Objetivos de aprendizaje

Al terminar este capítulo deberías poder:

- Distinguir **tipos de deuda técnica** y describir su interés (el coste de convivir con ella) sin convertir el diagnóstico en un juicio personal.
- Construir un **registro de deuda** con evidencia observable: hotspots, incidentes, tiempo de cambio y conocimiento humano.
- Evaluar un sistema legado con un inventario estructurado, reutilizando el **inventario legacy** del Capítulo 1 y las vistas C4.
- Elegir una estrategia de modernización (**strangler fig**, **branch by abstraction**, rehost, replatform, refactor) y justificarla con una mini-ADR.
- Diseñar un **roadmap por incrementos** y nombrar los riesgos concretos de un big-bang.
- Especificar un **incremento de dual-run**: sombra frente a live, umbral de divergencia, quién actúa, rollback y retiro del SOAP en lecturas.
- Redactar un plan de modernización del inventario del marketplace B2C que negocio y operaciones puedan discutir.

## 1. Deuda técnica: un vocabulario útil, no un juicio

Ward Cunningham usó la metáfora de la **deuda técnica** para un atajo consciente: entregas más rápido hoy y aceptas pagar **interés** mañana (cambios más lentos, más defectos, más miedo a tocar el código). Sirve si hay un plan de pago. Deja de servir cuando “deuda” es un insulto o un culpable abstracto.

En el marketplace B2C la deuda no vive solo en el código: vive en el **inventario legacy** del Capítulo 1, en la base que catálogo y checkout escriben a la vez, en el runbook de una sola persona y en el test que nadie borra. El Capítulo 2 registra **decisiones**; este capítulo registra lo que esas decisiones —o su ausencia— dejaron pendiente.

Tres aclaraciones evitan la conversación tóxica: (1) una decisión correcta puede ser deuda **hoy** —el monolito modular del MVP (Capítulo 4) no fue un error; extraer servicios sin dolor sí lo sería—; (2) no toda complejidad es deuda: un motor de precios denso puede ser dominio, no suciedad, hasta que no está encapsulado; (3) el interés se paga igual, facturado o no: hotfixes, freezes de campaña y “mejor no tocamos stock” ya salen del presupuesto de producto.

### Tipos de deuda (para clasificar, no para etiquetar personas)

Usar tipos ayuda a elegir **táctica**. Mezclarlos en un único backlog “arreglar calidad” diluye prioridad.

| Tipo | Qué se degrada | Síntoma típico en el marketplace | Interés que se paga |
|------|----------------|----------------------------------|---------------------|
| **Arquitectónica** | Límites, dueños de datos, topología | Catálogo y checkout despliegan juntos; stock vive en un sistema ajeno | Cambios cruzados, colas de merge, incidentes en cascada |
| **De código** | Legibilidad, cohesión, tests locales | `OrderService` calcula cupones, llama al legado y envía correos | Tiempo de comprensión, regresiones locales |
| **De pruebas** | Red de seguridad | Checkout sin contrato con inventario; tests que pegan a producción | Miedo a desplegar, parches a ciegas |
| **De datos** | Modelo, calidad, trazabilidad | SKU con tres identificadores; stock negativo “a veces” | Conciliaciones manuales, soporte saturado |
| **De infraestructura** | Plataforma, runtime, despliegue | JVM sin parches; servidor único del legado | Riesgo de EOL, ventanas de mantenimiento largas |
| **Operativa** | Runbooks, on-call, capacidad | Solo una persona reinicia el conector de stock | MTTR alto, bus factor = 1 |
| **De conocimiento** | Documentación viva, ADRs | Nadie sabe por qué el legado es maestro de existencias | Reescrituras por rumor, no por evidencia |
| **De seguridad y cumplimiento** | Controles, secretos, auditoría | Credenciales del legado en un properties compartido | Hallazgos de auditoría, incidentes de acceso (Capítulo 12) |

El cuadrante de Fowler (prudente/imprudente × deliberada/accidental) es **lenguaje**, no veredicto. Deuda **prudente y deliberada**: YAGNI del Capítulo 1 (sin bus de eventos el día uno). **Accidental**: se trató el inventario como detalle y era una **restricción**. **Imprudente**: microservicios por moda sin gobierno (Capítulo 2) ni operación (Capítulo 13).

No mezcles tres conceptos. **Restricción**: el inventario *es* el maestro de existencias; no se vota, se rodea. **Riesgo**: el SOAP puede caer en Black Friday; se mitiga con timeout, circuit breaker (Capítulo 1) y SLO (Capítulo 13). **Deuda**: el checkout sigue consultando stock en el hilo síncrono; se paga con un incremento. Si alguien dice “hay mucha deuda”, pide tipo, interés, incremento de pago y qué se deja de hacer a cambio.

## 2. Cómo medir la deuda sin convertirla en un tribunal

Medir sirve para **priorizar y negociar**, no para rankear personas. Si el tablero de “calidad” entra en el desempeño, los números se maquillan. El Capítulo 2 gobierna decisiones; aquí se gobierna **capacidad**: cuánto tiempo se reserva a pagar interés antes de que se coma el roadmap. Combina señales: una sola métrica miente.

| Señal | Qué pregunta responde | Cómo usarla sin culpa |
|-------|----------------------|------------------------|
| **Hotspots** | ¿Qué archivos o módulos cambian mucho y son complejos? | “Aquí el cambio es caro”; no “quién escribió esto”. |
| **Tiempo de cambio** | ¿Cuánto tarda un ajuste de stock en llegar a producción? | Comparar *lead time* entre módulos, no entre personas. |
| **Fallos de cambio** | ¿Los despliegues de inventario o checkout fallan más? | Ligarlo a tests y contratos, no a “el equipo X es descuidado”. |
| **Incidentes y MTTR** | ¿Dónde duele de verdad? | Correlacionar con dependencias (legado, pasarela), no con nombres. |
| **Cobertura útil** | ¿Hay tests que protegen el contrato, no líneas? | Preferir contract tests (Capítulo 6 y 10) a un porcentaje vanidoso. |
| **Acoplamiento** | ¿Quién no puede desplegar solo? | Vista de módulos C4 (Capítulo 1); dolor organizacional del Capítulo 4. |
| **Conocimiento** | ¿Cuántas personas pueden explicar el conector? | Bus factor como riesgo operativo, no como falta de heroicidad. |
| **Observabilidad** | ¿Vemos el legado o es una caja muda? | Si no hay traza ni SLO, primero instrumentar (Capítulo 13). |

Las métricas DORA son un **marco de conversación** con operaciones, no un ranking. Una caída temporal de frecuencia al introducir un proxy puede ser saludable; un *lead time* de semanas para un campo de stock no lo es.

### El registro de deuda

Cabe en la wiki junto a las mini-ADR. El dueño es del **problema**, no de la culpa.

| Campo | Ejemplo (inventario del marketplace) |
|-------|--------------------------------------|
| **Ítem** | Lectura de stock síncrona al legado en el checkout |
| **Tipo** | Arquitectónica + de datos |
| **Interés actual** | p95 del checkout arrastra al SOAP; 3 incidentes en 6 meses; soporte concilia a mano |
| **Evidencia** | Trazas (Capítulo 13), hotspots en `LegacyStockClient`, bus factor = 1 |
| **Principal estimado** | 6–10 sprints de un equipo: facade, lecturas propias, dual-run |
| **Pago propuesto** | Incremento 1: proxy y SLO; incremento 2: lecturas por SKU piloto |
| **Qué no haremos** | Reescribir el legado entero; extraer microservicios de checkout |
| **Estado** | Aceptada / en pago / diferida con fecha de revisión |

Registro relleno (tres ítems del marketplace; el laboratorio pide el tuyo con la misma forma):

| Ítem | Tipo | Interés actual | Evidencia | Pago propuesto | Estado |
|------|------|----------------|-----------|----------------|--------|
| Lectura SOAP de stock en el hilo de checkout | Arquitectónica | p95 arrastra al legado; 3 incidentes / 6 meses | Trazas; `LegacyStockClient` hotspot | Incremento 1: facade + SLO | En pago |
| Credenciales del conector en `application.properties` | Seguridad | Rotación manual; hallazgo de auditoría abierto | Repo; bus factor = 1 | Almacén de secretos (Cap. 12) | Aceptada hasta sprint 14 |
| Tests de checkout que pegan al ERP real | Pruebas | Freeze de campaña; PRs “mejor no tocar stock” | CI nightly rojo 40 % | Contract test + stub (Caps. 5 y 10) | Diferida; revisión post-11.11 |

El **principal** es el coste de pagar; el **interés**, lo que ya pagas cada semana. Si el interés es bajo y estable, diferir es válido (documéntalo). Si crece con equipos, campañas o SKU, deja de ser prudente.

Prácticas que evitan la culpa: hablar de **escenarios** del Capítulo 1 (“checkout p95 < 500 ms”), no de autores; separar deuda elegida (YAGNI) de heredada (SOAP del proveedor); reservar un **presupuesto** negociado (por ejemplo 15–20 % de capacidad) en lugar de esconderlo en “refactor”; no gamificar linters; revisar el registro en el mismo ritual que las ADR (Capítulo 2). Precisión: “este límite cuesta dos días por promoción y un incidente por trimestre” se puede priorizar. “Hay que reescribir todo” no.

## 3. Evaluación del legado: el inventario del marketplace

El Capítulo 1 ya puso el **inventario legacy** en el C4 de contexto: no es una tabla interna, es un **sistema externo** con contrato. Evaluar no es opinar si el ERP “debería existir”. Es responder con evidencia: qué valor produce, quién depende (Capítulos 1 y 5), con qué calidad (escenarios y SLO, Capítulos 1 y 10), qué riesgos concentra (Capítulo 12, operación, conocimiento) y qué incrementos caben sin apagar la tienda. Aplica la tabla a cada candidato: el marketplace suele tener más de un legado (inventario, facturación, ficheros de vendedores).

| Dimensión | Pregunta guía | Ejemplo inventario |
|-----------|---------------|-------------------|
| **Criticidad de negocio** | Si desaparece 1 h, ¿qué deja de venderse? | Sin stock fiable no hay checkout honesto |
| **Frecuencia de cambio** | ¿Cuántas veces al mes *necesitamos* cambiarlo? | Reglas de reserva casi nunca; mapeo de SKU sí |
| **Superficie de integración** | ¿Cuántos consumidores y con qué contrato? | API SOAP, fichero nocturno, pantalla de almacén |
| **Calidad de datos** | ¿Hay un dueño, un identificador, una verdad? | SKU interno no es SKU de vendedor ni EAN |
| **Observabilidad** | ¿Hay traza, lag, error rate? | A menudo solo un log en el servidor del conector |
| **Seguridad y cumplimiento** | ¿Credenciales, red, datos personales? | Cuenta de servicio compartida; red plana |
| **Conocimiento** | ¿Quién puede cambiarlo con seguridad? | Un operador y un analista del ERP |
| **Ajuste tecnológico** | ¿Runtime soportado, parches, vendor? | Versión sin soporte en 18 meses |
| **Acoplamiento organizacional** | ¿Un cambio de stock exige al equipo de checkout? | Sí: el cliente SOAP está incrustado en pedidos |

Una nota 1–5 por dimensión es un **mapa**, no un ranking. Se moderniza lo de **alto interés** (criticidad × dolor × incidentes) con incremento viable.

**C4 contexto:** el marketplace consulta y a veces reserva; el ERP sigue maestro; compradores y vendedores no hablan con el legado. **C4 contenedores:** el cliente suele estar embebido en la API; el primer movimiento casi nunca es “un microservicio de stock”, sino **un puerto** (Capítulo 1) y, si hace falta, un *facade* con timeout, reintentos y métricas (Capítulos 4 y 10).

<!-- figura: Inventario del legado de stock -->
```mermaid
flowchart LR
  comprador[Comprador]
  spa[SPA Web]
  api[API HTTP]
  facade[Stock facade]
  legado[(Inventario legado)]
  db[(PostgreSQL pedidos)]
  comprador --> spa --> api
  api --> db
  api --> facade --> legado
```

El diagrama **no** decide monolito frente a microservicios (eso es el Capítulo 4): solo hace visible un límite que el código ya violaba.

### Criterios para “tocar”, “envolver” o “dejar”

| Decisión | Cuándo encaja | Riesgo si te equivocas |
|----------|---------------|------------------------|
| **Dejar** | Bajo interés, pocos consumidores, conocimiento estable | Ignorar un EOL de runtime |
| **Envolver** (facade, ACL) | Contrato sucio, muchos consumidores, legado intocable a corto plazo | El wrapper se vuelve otro legado |
| **Extraer lecturas** | El dolor está en latencia o en picos de consulta | Doble verdad de stock si no hay reglas de frescura |
| **Sustituir escrituras** | El legado ya no puede ser maestro y hay dueño de datos nuevo | Big-bang de datos, pedidos huérfanos |
| **Retirar** | Nadie consulta, hay sucesor, hay fecha | Apagar un batch que nadie documentó |

El inventario casi nunca se deja (es crítico) ni se sustituye en un trimestre. Lo habitual: **envolver, extraer lecturas y, después, negociar escrituras**.

## 4. Estrategias: strangler fig, branch by abstraction y las R

Modernizar es un **portfolio de tácticas**, no un proyecto heroico. El *cuándo* un módulo debe ser servicio está en el Capítulo 4; aquí no se reabre.

### Strangler fig (higo estrangulador)

Fowler describe el **strangler fig** como una enredadera alrededor del árbol viejo: se intercepta tráfico, el legado sirve el resto, al final se retira. En el marketplace el árbol es el inventario y, a veces, trozos de catálogo.

![Figura 11.1 — El trafico del marketplace pasa por un proxy: las lecturas piloto van al modulo nuevo y el resto sigue al inventario legado hasta que el dual-run se retira.](imagenes/fig11_strangler_legado.svg)

Piezas mínimas:

1. **Punto de interceptación**: API facade, *gateway* (Capítulo 6) o módulo interno.
2. **Regla de enrutado**: por SKU, por vendedor, por flag, por porcentaje.
3. **Dual-run opcional**: comparar respuestas (shadow) antes de cortar.
4. **Criterio de retiro**: el tráfico residual es tan pequeño que el legado puede apagarse o quedar como maestro de un dominio distinto.

<!-- figura: Strangler fig sobre el stock legado -->
```mermaid
sequenceDiagram
  autonumber
  participant Api as API HTTP
  participant Proxy as Stock facade
  participant Flag as Feature flag
  participant Nuevo as Stock nuevo
  participant Legado as Inventario legado
  Api->>Proxy: getAvailability sku
  activate Proxy
  Proxy->>Flag: ruta para sku
  alt sku piloto
    Flag-->>Proxy: nuevo
    Proxy->>Nuevo: lectura
    activate Nuevo
    Nuevo-->>Proxy: StockLevel
    deactivate Nuevo
  else resto
    Flag-->>Proxy: legado
    Proxy->>Legado: SOAP getStock
    activate Legado
    Legado-->>Proxy: StockLevel
    deactivate Legado
  end
  Proxy-->>Api: StockLevel
  deactivate Proxy
```

El strangler **no** exige microservicios: el stock nuevo puede ser un módulo del monolito con su tabla de lecturas. Extraer un contenedor es un paso posterior, justificado por equipos o fallos (Capítulo 4).

### Branch by abstraction

**Branch by abstraction** (Paul Hammant, *trunk-based development*) introduce una interfaz, migra llamadas, intercambia la implementación y borra la vieja. Es el primo interno del strangler: no hace falta un proxy de red.

```typescript
interface StockPort {
  getAvailability(sku: string): Promise<StockLevel>;
  reserve(sku: string, qty: number): Promise<Reservation>;
}

class LegacyStockAdapter implements StockPort {
  constructor(private soap: LegacySoapClient) {}
  getAvailability(sku: string) {
    return this.soap.getStock(sku).then(toStockLevel);
  }
}

class CatalogStockAdapter implements StockPort {
  constructor(private repo: StockReadModel) {}
  getAvailability(sku: string) {
    return this.repo.find(sku);
  }
}
```

Checkout depende de `StockPort`, no de SOAP (inversión de dependencias, Capítulo 1). El flag elige el adaptador. Cuando el nuevo cubre el piloto y los SLO se cumplen, el viejo se **borra**: si no, hay un segundo legado.

### Rehost, replatform, refactor

Las “R” de migración a nube son toscas pero evitan mezclar ambiciones:

| Estrategia | Qué cambia | Encaja cuando | No encaja cuando |
|------------|------------|---------------|------------------|
| **Rehost** (*lift and shift*) | Dónde corre (VM, otra cuenta) | EOL del data center, poco tiempo | El dolor es el modelo de datos o el contrato SOAP |
| **Replatform** | Plataforma (contenedor, base gestionada) sin reescribir el dominio | Quieres parches, backups y métricas de plataforma (Capítulo 8) | Crees que “pasarlo a Kubernetes” arreglará el stock negativo |
| **Refactor / rearchitect** | Límites, puertos, lecturas, eventos | El interés es acoplamiento y calidad | Quieres un resultado visible la semana que viene sin dual-run |
| **Replace** | Producto nuevo (SaaS, ERP nuevo, módulo greenfield) | El legado no tiene dueño ni evolución | Subestimas la migración de datos y de procesos de almacén |
| **Retain / retire** | Nada, o apagado | Bajo interés, o sucesor ya en producción | Retain eterno sin fecha de revisión |

Rehost y replatform **no** pagan deuda de modelo: pagan infraestructura y, a veces, parches. Sirven como **incremento 0**: poner el conector donde se vea y se parche *antes* de extraer lecturas. El Capítulo 8 (contenedores) y el 7 (funciones) no sustituyen un modelo de existencias.

Al extraer lecturas aparecen preguntas de los Capítulos 4 y 5 (evento `StockAdjusted`, versión de contrato, idempotencia). Respóndelas en ADR, no con una malla de veinte servicios. El strangler sano suele desacoplar **lecturas** de catálogo, dejar **reservas** en el maestro (o sagas cortas si negocio acepta consistencia eventual) y sacar notificaciones del hilo síncrono, como en el C4 del Capítulo 1.

## 5. Roadmap por incrementos y los riesgos del big-bang

Un **big-bang** promete un corte limpio y concentra el riesgo en un instante en el que la tienda no puede vender. Un **roadmap por incrementos** lo reparte en rebanadas reversibles. Seduce el relato (“el 1 de marzo muere el legado”) y falla por datos (SKU duplicados, reservas a medias), conocimiento que no cabe en un runbook nocturno, dual-run improvisado *después* del corte, freeze de features y ausencia de SLO intermedios (Capítulo 13). Puede valer para un batch interno o un rehost espejo; para el inventario del checkout, casi nunca.

Orden típico (ajústalo a la evidencia):

1. **Instrumentar y encapsular.** Puerto `StockPort`, métricas, trazas, timeout y circuit breaker. Aún no hay verdad nueva; hay visibilidad. Sin esto, el strangler vuela a ciegas.
2. **Lecturas piloto.** Un conjunto de SKU (un vendedor, una categoría) se sirve de un read model propio, alimentado por replicación, eventos o *polling* controlado. Flag de enrutado.
3. **Comparación en sombra.** El proxy llama a ambos, registra divergencias, no cambia la respuesta al comprador hasta que el error de divergencia está bajo un umbral.
4. **Corte de lecturas.** El piloto sale a producción con SLO de frescura (por ejemplo, desfase máximo 60 s, como la mini-ADR de caché del Capítulo 1).
5. **Reservas.** Solo cuando las lecturas son aburridas. Aquí aparecen sagas o compensación (Capítulo 5) si el maestro sigue siendo el legado.
6. **Retiro.** Borrar adaptador SOAP de los caminos muertos. Apagar cuentas. Actualizar C4 y ADR a estado *sustituida*.

<!-- figura: Roadmap por incrementos frente al big-bang -->
```mermaid
flowchart LR
  instr[Instrumentar y encapsular]
  piloto[Lecturas piloto]
  sombra[Comparacion en sombra]
  corte[Corte de lecturas]
  reserva[Reservas]
  retiro[Retiro del conector]
  instr --> piloto --> sombra --> corte --> reserva --> retiro
```

Cada caja necesita **criterio de salida**. “Hacer el facade” no vale. “p95 de getAvailability < 200 ms en SKU piloto y divergencia < 0,5 % durante 14 días” sí.

### Incremento de dual-run: sombra, umbral, rollback y retiro

El dual-run no es “llamar a los dos y ya”. Es un **incremento con números**, dueños y fecha de retiro. En el marketplace el piloto es el **5 % de SKU** (un vendedor o una categoría con mapeo limpio). La sombra dura **14 días**. El legado sigue siendo la respuesta oficial al comprador hasta que el umbral se cumpla. Las reservas **no** entran en este incremento: siguen en el ERP.

Dos modos conviven y no se mezclan en el mismo flag:

- **Sombra (*shadow*)**: el facade responde con el legado. En paralelo llama al read model nuevo, compara y registra. El comprador no ve el camino nuevo.
- **Live piloto**: el facade responde con el read model para el 5 % de SKU. El legado se sigue consultando en sombra un tiempo, por si hay que volver.

<!-- figura: Dual-run: sombra, umbral, rollback y retiro -->
```mermaid
sequenceDiagram
  autonumber
  participant Api as API HTTP
  participant Facade as Stock facade
  participant Flag as Feature flag
  participant Nuevo as Stock nuevo
  participant Legado as Inventario legado
  participant Cmp as Comparador
  Api->>Facade: getAvailability sku
  activate Facade
  Facade->>Flag: modo del sku
  alt sombra 5 por ciento
    Flag-->>Facade: legado oficial
    Facade->>Legado: SOAP getStock
    activate Legado
    Legado-->>Facade: StockLevel legado
    deactivate Legado
    Facade->>Nuevo: lectura sombra
    activate Nuevo
    Nuevo-->>Facade: StockLevel nuevo
    deactivate Nuevo
    Facade->>Cmp: comparar ambos
    Cmp-->>Facade: divergencia o acuerdo
    Facade-->>Api: StockLevel legado
  else live piloto
    Flag-->>Facade: nuevo oficial
    Facade->>Nuevo: lectura
    activate Nuevo
    Nuevo-->>Facade: StockLevel nuevo
    deactivate Nuevo
    Facade->>Legado: SOAP sombra
    activate Legado
    Legado-->>Facade: StockLevel legado
    deactivate Legado
    Facade->>Cmp: comparar ambos
    Facade-->>Api: StockLevel nuevo
  end
  deactivate Facade
```

**Umbral de divergencia.** Una divergencia no es “los JSON no son idénticos”. Se define el contrato de comparación: mismo SKU, misma cantidad disponible redondeada a unidad, mismo indicador de “agotado / disponible”, frescura del read model <= 60 s. Diferencias de timestamp o de código interno del ERP no cuentan. Umbral didáctico: **divergencia < 0,5 %** de las lecturas piloto, medida en ventanas de 24 h, durante **14 días** seguidos. Un pico de 2 % un martes reinicia el contador de 14 días: no se “promedia” con días buenos para fingir el corte.

También hay umbral de **servicio**, no solo de igualdad: p95 de `getAvailability` en el piloto < 200 ms; error de infra del facade < 0,2 %; el SLO de checkout (Capítulo 13) no se quema por el experimento. Si el read model es igual al legado pero tarda 800 ms, el dual-run no sale a live.

**Quién actúa.**

| Señal | Quién mira | Qué hace |
|-------|------------|----------|
| Divergencia < 0,5 % y p95 en umbral | Dueño del facade (equipo de stock / checkout) | Sigue la sombra; publica el ratio diario |
| Divergencia 0,5–2 % | Dueño del facade + analista de SKU | Clasifica: mapeo, frescura, bug del read model. No pasa a live |
| Divergencia > 2 % o error de infra | Guardia (Capítulo 13) | Flag a sombra o a legado; pager; no se “espera al lunes” |
| SLO de checkout quemado | Dueño del SLO de checkout | Rollback del piloto aunque la divergencia sea baja |
| Pedido de negocio de “cortar ya” | Producto + arquitectura | Se niega si no hay 14 días bajo umbral; se registra en la ADR |

El comparador no pagina a las 3:00 por cada SKU distinto: agrega. El pager salta por **tasa**, no por un SKU suelto. Un SKU con divergencia persistente se saca del piloto (vuelve a legado) y se anota en el registro de deuda de datos.

**Rollback.** El flag `stock_new_read_path` vuelve a `legado` en un minuto. No hay DNS mágico ni redeploy. El read model puede seguir alimentándose: apagar la ingesta no es el rollback; dejar de **servir** sí lo es. Criterios de rollback automático o de guardia: divergencia > 2 % en 1 h; p95 del piloto > 400 ms; error de checkout atribuible al facade; cuenta SOAP saturada porque la sombra duplicó el QPS. El Capítulo 10 ya avisó: la sombra **duplica** lecturas. El techo del ERP se mide *antes* de encender el 5 %. Si el SOAP aguanta 80 lecturas/s y el checkout pide 50, la sombra al 5 % cabe; la sombra al 100 % no.

**Paso de sombra a live.** Tras 14 días bajo umbral, el 5 % pasa a live. El legado queda en sombra otros 7 días sobre ese 5 %, por si el live revela un sesgo que la sombra no vio (caché, concurrencia, SKU de campaña). Si esos 7 días cumplen, el live se declara aburrido.

**Retiro del SOAP en lecturas.** El retiro no es apagar el ERP. Es dejar de llamar SOAP en el camino de **lectura** del piloto, y después del resto de SKU cuando el mismo umbral se cumpla por oleadas (5 %, 20 %, 100 %). Checklist de retiro de lecturas:

1. Cero tráfico de `getAvailability` al SOAP en los SKU cortados, verificado 14 días.
2. Flag de esos SKU eliminado, no dejado en `on` eterno.
3. Cuenta SOAP de lectura retirada o reducida a las oleadas pendientes; las reservas siguen con cuenta de escritura distinta (Capítulo 12).
4. C4 y ADR actualizados: el SOAP ya no es dependencia de listado ni de ficha para esos SKU.
5. Runbook de divergencia archivado; el SLO de frescura del read model sustituye al de “el SOAP responde”.

Hasta el retiro, el SOAP sigue parcheado (Capítulo 12). “Ya casi no lo usamos” no es un estado de seguridad.

**Números que el incremento escribe en la ADR.** Piloto: 5 % de SKU. Sombra: 14 días. Divergencia: < 0,5 %. p95 de lectura: < 200 ms. Frescura: <= 60 s. Rollback: flag a legado. Reservas: fuera de alcance. Retiro: SOAP fuera de las lecturas cortadas, no fuera del almacén. Si tu catálogo no admite 5 %, elige un vendedor; no elijas “todo el catálogo en sombra un fin de semana”.

Negocio oye: “durante dos semanas el comprador sigue viendo el stock del ERP; comparamos en silencio; si no cuadra, no cortamos”. Operaciones oye: “sombra al 5 %, umbral 0,5 %, flag off, SOAP de solo lectura, mismo `traceId`”. El Capítulo 15 empaqueta esos dos relatos. Aquí el incremento no está hecho hasta que el retiro de lecturas tiene fecha.

La traza del dual-run lleva `sku`, `traceId`, modo (`sombra` o `live`) y el veredicto del comparador. Sin ese campo, un incidente de stock no distingue “el ERP mintió” de “el read model iba 4 min atrasado”. Si el piloto quema el SLO de checkout, el postmortem del Capítulo 13 cita el umbral y el flag, no “el legado es lento”. El comparador escribe un log estructurado por lectura piloto: acuerdo, divergencia de cantidad, divergencia de agotado, o timeout de uno de los dos lados. Un timeout del read model en sombra no cambia la respuesta al comprador; sí cuenta como fallo del camino nuevo y puede impedir el paso a live. Un timeout del SOAP en sombra, con el legado aún oficial, sí afecta al SLI: la sombra no autoriza a ignorar al maestro mientras el maestro sigue sirviendo.

### Riesgos del enfoque incremental (también existen)

| Riesgo | Cómo se ve | Mitigación |
|--------|------------|------------|
| **Strangler eterno** | El proxy vive tres años y el legado también | Fecha de retiro en el registro; presupuesto para borrar |
| **Dos verdades** | Stock distinto en web y en almacén | Regla de frescura explícita; dueño de datos; no extraer escrituras demasiado pronto |
| **Flags para siempre** | Nadie elimina `stock_new_read_path` | El retiro del flag es parte del incremento, no un “luego” |
| **Congelar el legado** | “No lo tocamos porque vamos a sustituirlo” | El legado sigue en producción: parches de seguridad (Capítulo 12) no esperan |
| **Sobre-extracción** | Cada incremento inventa un servicio | Volver al Capítulo 4: extraer cuando duele el equipo o el fallo, no por simetría |

A negocio se presenta como **opciones con fecha de revisión**, no como Gantt de reescritura. El Capítulo 15 empaqueta esa conversación; aquí cada incremento debe narrar un valor: menos timeouts, menos conciliaciones, menos miedo a publicar un SKU.

## 6. Gobierno de la modernización: decisiones, operación y calidad continua

Sin gobierno aparece un segundo sistema y ninguna retirada. No hace falta un comité: bastan artefactos que ya conoces.

Cada estrategia del apartado 4 merece ADR (Capítulos 1 y 2) con alternativas reales: replatform del conector, strangler de lecturas o reemplazo de ERP. Incluye **deuda aceptada** (frescura de 60 s, dual-run de un trimestre). El ítem “en pago” apunta a una ADR *aceptada*; al retirar el legado, la ADR pasa a *sustituida*. Sin ese cruce no se audita.

Un strangler duplica caminos. Operaciones (Capítulo 13) necesita SLI distintos para legado, facade y módulo nuevo; SLO de checkout que no se esconda en el promedio; **error budget** del piloto (si se quema, el flag vuelve: el mecanismo funciona); runbook de divergencias y pager; trazas con el mismo `traceId` (o un log correlacionable si el SOAP no habla OpenTelemetry). Instrumentar no es un lujo: es la condición del incremento 1.

En el dual-run la superficie crece (Capítulo 12): no dejes escritura SOAP “por si acaso”, no copies extractos sin clasificar, no abras el facade a la SPA, no dejes de rotar secretos porque “se va a apagar”. Identidad, mínimo privilegio y fecha de cierre del camino viejo.

Replatform a un contenedor con probes (Capítulo 8) puede desbloquear el resto. Serverless (Capítulo 9) encaja en sombra o sync, no en el hilo del checkout si el cold start rompe el p95. Gobierno también es **no**: no extraer checkout “porque ya hay facade”, no abrir un frente de micro frontends en paralelo. Frase para producto: “si no pagamos lecturas de stock, el p95 del Capítulo 1 sigue inalcanzable y el error budget del 10 se quema en el 11.11”. El Capítulo 15 la empaqueta.

## 7. Comunicar el plan (puente al Capítulo 15)

El registro y el roadmap no son un Gantt interno. Antes de pedir capacidad, el mismo incremento se cuenta **dos veces** (el Capítulo 15 llama a esto relato dual):

- **Negocio:** qué deja de doler (timeouts de stock, freeze de campaña), qué se recorta si no se paga, fecha de revisión. Nada de “replatform”.
- **Operaciones:** SLI del camino viejo y del nuevo, flag de rollback, dual-run, quién pagina si divergen.

Una diapositiva que mezcla “agilidad” con “PodDisruptionBudget” no convence a nadie. El laboratorio de este capítulo entrega el plan; el del 12 lo empaqueta con C4, ADRs y SLO. Si no puedes narrar el incremento 1 en diez líneas por audiencia, el roadmap aún es una lista de tickets.

## 8. Errores frecuentes en el marketplace

La modernización del inventario se atasca menos por falta de Kubernetes que por un corte mal nombrado: reescribir el ERP en seis meses, extraer checkout “porque ya hay facade”, o dejar el strangler eterno con el flag en `on`. Esta sección recoge seis errores del hilo B2C. Cada fila nombra el síntoma, la causa y la corrección. El anti-ejemplo C (Gantt de big-bang) es el retrato del primero.

| Error | Síntoma | Causa de diseño | Corrección |
|-------|---------|-----------------|------------|
| Big-bang del ERP | El día D la tienda no vende; el rollback es el backup de la víspera | Se concentró datos, conocimiento y corte en un instante | Incrementos reversibles; facade, piloto, sombra, retiro |
| Replatform como modernización | El SOAP sigue en el hilo del checkout; ahora corre en un pod | Se pagó plataforma, no el modelo ni el contrato | Incremento 0 de visibilidad; lecturas propias después |
| Sombra al 100 % el primer día | El ERP se satura; el checkout p95 se dispara | No se midió el techo del legado; la sombra duplica QPS | Piloto 5 %; techo SOAP medido antes (Capítulo 10) |
| Dual-run sin umbral | “Los JSON no son idénticos”; nadie sabe si cortar | Comparación sin contrato de negocio | Divergencia de cantidad y agotado; < 0,5 % durante 14 días |
| Flag eterno y strangler sin fecha | Tres años de proxy; el legado sigue maestro y opaco | El retiro no formaba parte del incremento | Checklist de retiro: cero tráfico SOAP en lecturas cortadas, flag borrado |
| Extraer checkout “por simetría” | Más servicios, mismo acoplamiento al stock | Se reabrió el Capítulo 4 sin dolor de equipo | Un equipo; el dolor es la dependencia; no microservicio de cobro |

<!-- figura: Error: flag eterno sin criterio de retiro -->
```mermaid
flowchart LR
  instr[Instrumentar facade]
  piloto[Piloto cinco por ciento]
  sombra[Sombra catorce dias]
  live[Live del piloto]
  retiro[Retiro SOAP en lecturas]
  instr --> piloto --> sombra --> live --> retiro
```

El diagrama es el antídoto del big-bang: cada caja tiene criterio de salida. “Hacer el facade” no vale. “p95 de getAvailability < 200 ms en SKU piloto y divergencia < 0,5 % durante 14 días” sí. Las reservas siguen en el ERP hasta que las lecturas sean aburridas.

> **Detén y diseña.** Elige **un** error de la tabla. Escribe el interés que ya pagas (incidente, freeze, p95), el incremento que lo paga y qué **no** harás a cambio (reescritura, microservicio de checkout, sombra al 100 %).

### Confundir “pasar a contenedor” con pagar la deuda

El inventario SOAP en una VM sin parches es deuda de infraestructura. Meter el mismo conector en un Deployment con probes (Capítulo 8) puede ser un incremento 0 útil: se ve, se parchea, se reinicia. El síntoma de error aparece cuando el plan se detiene ahí y el informe dice “inventario modernizado”. El checkout sigue consultando stock en el hilo síncrono. El p95 sigue arrastrando al legado. El bus factor sigue en 1.

La corrección separa las R. Rehost y replatform pagan runtime. No pagan SKU con tres identificadores, ni la lectura síncrona, ni el usuario SOAP compartido. El registro de deuda de la sección 2 obliga a nombrar tipo e interés. Si el ítem es “lectura SOAP en checkout”, el pago es facade + piloto, no un manifiesto YAML. El Capítulo 12 sigue exigiendo rotar el secreto del conector mientras el legado viva: “ya casi no lo usamos” no es un estado de seguridad.

### Encender la sombra sin medir el techo

La sombra duplica lecturas. Si el SOAP aguanta 80 lecturas/s y el checkout pide 50, el 5 % cabe y el 100 % no. El síntoma es un martes de campaña: timeouts de stock, Circuit Breaker abierto, pedidos que no se pueden prometer. El equipo culpa al ERP. El diseño no midió capacidad antes de comparar.

La corrección está en el incremento de dual-run. Techo medido. Piloto de un vendedor o de una categoría con mapeo limpio. Sombra 14 días. El legado sigue siendo la respuesta oficial. Rollback: flag a legado en un minuto, sin redeploy. Si la divergencia supera el 2 % o el SLO de checkout se quema, la guardia actúa; no se espera al lunes. Un SKU con divergencia persistente sale del piloto y entra en el registro de deuda de datos.

### Dejar el proxy vivo y el flag en `on`

El strangler eterno es el riesgo incremental más común. El facade funciona, el piloto se olvidó, el flag `stock_new_read_path` nadie lo borra, y el C4 sigue mostrando un solo camino. Operaciones pagina por divergencias que ya nadie mira. Negocio oye “estamos modernizando” y el SOAP sigue en cada ficha.

La corrección es fecha de retiro en el registro y checklist de la sección 5: cero tráfico de `getAvailability` al SOAP en los SKU cortados, verificado 14 días; flag eliminado; cuenta de lectura reducida; ADR a estado *sustituida*; SLO de frescura del read model en lugar de “el SOAP responde”. Hasta entonces el legado se parchea. El Capítulo 15 empaqueta el relato dual: negocio oye menos timeouts; operaciones oye flag off y mismo `traceId`. Un laboratorio que termina en “seguir en paralelo” no ha modernizado: ha duplicado superficie.

Los otros errores de la tabla —big-bang, dual-run sin umbral, extraer checkout por simetría— se cierran con la misma disciplina: incremento reversible, número de divergencia, y Capítulo 4 para no inventar un servicio por cada caja nueva. El plan no está listo si el último hito es “go-live” y el rollback es restaurar el backup de la víspera.

## Resumen del capítulo

1. La deuda es **interés que ya pagas**; la metáfora sirve con tipos, evidencia y plan de pago, no como insulto.
2. Hay deuda arquitectónica, de código, de pruebas, de datos, de infraestructura, operativa, de conocimiento y de seguridad; un solo backlog impide priorizar.
3. Medir combina hotspots, *lead time*, incidentes, acoplamiento, bus factor y observabilidad; el registro nombra interés y principal **sin rankear personas**.
4. Evaluar el legado reutiliza el C4 del Capítulo 1: criticidad, integraciones, datos, conocimiento y un criterio de tocar, envolver o dejar.
5. **Strangler fig** intercepta tráfico; **branch by abstraction**, llamadas internas; rehost/replatform pagan plataforma, no modelo.
6. Extraer servicios es consecuencia del Capítulo 4, no el objetivo de este capítulo.
7. El roadmap va por incrementos con criterio de salida; el big-bang concentra datos, operación y negocio en un corte difícil de revertir.
8. El dual-run separa sombra y live: 5 % de SKU, 14 días, divergencia < 0,5 %, rollback por flag y retiro del SOAP solo en lecturas cortadas.
9. Gobierno = ADR + registro + SLO/runbook + seguridad + capacidad. Sin retiro del camino viejo, solo hay más superficie.
10. El plan se comunica en relato dual (negocio y operaciones); el Capítulo 15 empaqueta C4, ADR y SLO.

## Preguntas de repaso

1. ¿En qué se diferencia el *interés* de una deuda del *principal*? Pon un ejemplo con el inventario del marketplace.
2. Clasifica en tipos (tabla de la sección 1) estos tres ítems: credenciales SOAP en un fichero, un `OrderService` de 3 000 líneas, y la ausencia de trazas hacia el legado.
3. ¿Por qué un porcentaje de cobertura de tests puede ser una métrica tóxica para gestionar deuda?
4. En la evaluación del legado, ¿qué dimensión te haría **envolver** en lugar de **sustituir** de inmediato?
5. Dibuja de memoria el flujo strangler de lecturas de stock e indica dónde vive la regla de enrutado.
6. ¿Cuándo preferirías *branch by abstraction* frente a un facade de red? Relaciónalo con el tamaño del equipo y con el Capítulo 4.
7. Un colega propone “pasamos el ERP a Kubernetes y ya está modernizado”. ¿Qué R está usando y qué deuda **no** paga?
8. Nombra dos riesgos del big-bang y dos del strangler eterno. ¿Qué artefacto mitiga cada uno?
9. ¿Qué SLI añadirías en el dual-run que no existía cuando solo había SOAP?
10. Redacta en cinco líneas una mini-ADR que acepte consistencia eventual de stock en el listado y descarte reescribir el legado en un trimestre.
11. En el incremento de dual-run, ¿qué responde el facade al comprador durante la sombra y qué umbral reinicia los 14 días?
12. El SOAP aguanta 80 lecturas/s y el checkout pide 50. ¿Por qué la sombra al 100 % es un riesgo de capacidad y quién actúa si la divergencia supera el 2 %?

## Laboratorio práctico: plan de modernización del inventario legacy

**Objetivo**: convertir el inventario del marketplace B2C (C4 del Capítulo 1) en un plan priorizable: evaluación, estrategia, incrementos, riesgos y deuda.

### Pasos

1. **Vistas** — C4 contexto y contenedores con inventario, API, checkout y un worker. Lista consumidores del contrato de stock.
2. **Evaluación** — Tabla de la sección 3, nota 1–5 y una frase de evidencia por dimensión (no un adjetivo).
3. **Tres ítems de deuda** — Tipos distintos; interés, evidencia, principal, pago, qué no harás. Sin nombres de personas.
4. **Mini-ADR** — Strangler de lecturas, branch by abstraction, replatform, o una combinación. Alternativas y deuda aceptada. Cita el Capítulo 4 si descartas un microservicio ahora.
5. **Cuatro incrementos** — Valor, criterio de salida, SLI/SLO, riesgo y rollback (flag, legado o freeze).
6. **Runbook de dual-run** — Media página: divergencia, quién actúa, traza (Capítulo 13), secreto o cuenta (Capítulo 12).

### Criterios de autoevaluación

- [ ] El diagrama de contexto sigue mostrando el inventario como sistema externo, no como tabla interna.
- [ ] Cada dimensión de evaluación tiene evidencia (incidente, métrica, entrevista), no solo una nota numérica.
- [ ] Los tres ítems de deuda son de tipos distintos y ninguno culpa a un autor.
- [ ] La mini-ADR descarta al menos una alternativa (big-bang, solo rehost, o microservicios de checkout).
- [ ] Cada incremento tiene criterio de salida cuantitativo o binario verificable.
- [ ] El último incremento incluye **retiro** (borrar adaptador, flag o cuenta), no solo “seguir en paralelo”.
- [ ] El runbook nombra un SLO o un umbral de divergencia y un rollback explícito.

Entrega sugerida: `imagenes/lab11-modernizacion.md` con tablas, una ADR y diagramas Mermaid (facade y secuencia de enrutado).

### Ejemplo A — Marketplace B2C (referencia breve)

**Contexto**: marketplace B2C; comprador, vendedor, soporte, pasarela; ERP SOAP maestro de existencias.

**Evaluación (extracto)**: criticidad 5; observabilidad 2; conocimiento 2; acoplamiento 5 (SOAP dentro de pedidos). Envolver y extraer lecturas; no sustituir el ERP este año.

**Deuda**: (1) lectura síncrona en checkout — facade + piloto; (2) mapeo SKU en una hoja — diccionario en el facade; (3) usuario SOAP compartido — cuenta de solo lectura.

**Mini-ADR**: strangler de lecturas con `StockPort` y flag por vendedor; frescura 60 s. Se descarta big-bang de ERP y microservicio de checkout (Capítulo 4: un equipo; el dolor es la dependencia). Replatform del conector = incremento 0.

**Incrementos**: (0) contenedor y métricas; (1) facade y SLO; (2) piloto 5 % SKU y sombra; (3) corte de lecturas y retiro del SOAP en ese camino. Reservas siguen en el ERP. **Rollback**: flag off; error budget de checkout como freno.

Sustituye notas y SKU por tu instancia real o un laboratorio equivalente.

El incremento 2 de este ejemplo es el de la sección 5: sombra 14 días, divergencia < 0,5 %, live del 5 %, retiro del SOAP solo en lecturas de esos SKU.

### Ejemplo B — Core bancario y ERP de créditos

El dominio cambia; el método no. Un banco minorista origina **créditos al consumo**. El core de cuentas es maestro de saldos; un **ERP de créditos** legado origina expedientes, tablas de amortización y el estado “desembolsado”. El canal digital consulta “¿puedo pedir 8 000 EUR?” y “¿en qué estado está mi solicitud?”. Esas lecturas pegan al ERP en el hilo de la app. El dolor es el mismo que el SOAP de stock: p95, bus factor y freeze cuando el ERP bostecea.

**Evaluación (extracto).** Criticidad 5: sin estado fiable no hay oferta honesta. Observabilidad 2: el conector deja un log en su VM. Conocimiento 2: un analista de riesgos y un operador. Acoplamiento 5: el cliente del ERP vive dentro de originación. Decisión: envolver y extraer **lecturas** de estado y de oferta; no sustituir el ERP de créditos este año. Los desembolsos siguen en el core y en el ERP.

**Deuda (tres tipos).** (1) Arquitectónica: consulta síncrona al ERP en la app — facade + piloto. (2) De datos: el expediente tiene tres identificadores (solicitud digital, número de ERP, contrato del core) — diccionario en el ACL. (3) De seguridad: usuario técnico compartido del ERP — cuenta de solo lectura y rotación (Capítulo 12).

**Mini-ADR.** Strangler de lecturas de estado y de oferta precalculada; frescura 60 s en “estado de solicitud”; la simulación de cuota puede ir 5 min atrasada si se declara. Se descarta reescribir el ERP en dos trimestres y extraer un microservicio de originación (Capítulo 4: el dolor es la dependencia, no el despliegue). Replatform del conector = incremento 0.

**Incremento de dual-run.** Piloto: **5 %** de solicitudes, las de un producto (préstamo nómina) con mapeo de identificadores ya limpio. Sombra **14 días**: la app sigue viendo el ERP; el read model de estado se compara. Contrato de comparación: mismo estado de negocio (`en_estudio`, `aprobada`, `rechazada`, `desembolsada`), mismo importe aprobado redondeado a céntimo, frescura <= 60 s. Umbral: divergencia **< 0,5 %**. Un “aprobada” en el ERP y “en_estudio” en el read model cuenta; un timestamp distinto no. Live del 5 % solo tras 14 días bajo umbral. Rollback: flag a ERP. Quién actúa: originación si 0,5–2 %; guardia si > 2 % o si el SLO de la app se quema (Capítulo 13).

**Retiro.** El SOAP o el API propietario del ERP sale de las **lecturas** del producto piloto. El desembolso y el alta de expediente siguen en el legado. No se apaga el ERP. C4: el ERP sigue como sistema externo; el canal ya no lo consulta en ese producto.

**Riesgo propio de banca.** Una divergencia de estado no es solo UX: puede mostrar “aprobada” y disparar un desembolso. Por eso el live del piloto **no** autoriza escrituras. El dual-run de lecturas no se usa como oráculo de pago. El core sigue siendo maestro de saldo (Capítulo 7).

Los artefactos son los del ejemplo A: C4, evaluación, tres deudas, ADR, incrementos, runbook de sombra. Cambia el invariante (no desembolsar de más frente a no vender de más). El techo del ERP de créditos se mide antes de la sombra: si el conector aguanta 40 consultas/s y la app pide 25, el 5 % cabe; el 100 % no. Un postmortem de divergencia de estado se ancla al SLI de “oferta coherente”, no a la CPU del canal.

**Diccionario de identificadores en el ACL.** El expediente tiene tres claves: solicitud digital, número de ERP y contrato del core. El dual-run no compara “el mismo caso” si el read model indexa una y el ERP responde por otra. El ACL traduce en la lectura y persiste el mapa. Una divergencia con identificadores cruzados es deuda de datos: el caso sale del piloto hasta limpiar el mapa.

| Comparación | Cuenta como divergencia |
|-------------|-------------------------|
| `aprobada` en ERP y `en_estudio` en el read model | Sí: estado de negocio distinto |
| Importe aprobado 8000,00 vs 8000,01 | Sí: céntimo de negocio |
| Timestamp o código interno distinto | No |
| Frescura del read model > 60 s | Sí: fuera de contrato |

Originación clasifica divergencia 0,5–2 %. Guardia pasa el flag a ERP si supera el 2 % o si el SLO de la app se quema. El live del piloto no autoriza desembolso: el core sigue maestro de saldo. Rollback: flag a ERP. El legado sale solo de las lecturas del producto piloto. Sombra al 100 % el primer día, o usar el read model como oráculo de pago, no forman parte de este incremento.

### Ejemplo C — Anti-ejemplo: reescritura big-bang en 6 meses

**Entrega recibida.** Un plan de “modernización del inventario” (o del ERP de créditos) con un Gantt de 6 meses: mes 1–2 análisis, mes 3–5 reescritura, mes 6 corte. No hay facade. No hay `StockPort` ni ACL. No hay piloto de SKU. No hay sombra. El día D se apaga el legado y se enciende el sistema nuevo. El rollback es “restaurar el backup de la víspera”. El laboratorio pide dual-run; esta entrega pide un interruptor.

**Por qué no pasa.** El big-bang concentra datos (SKU o expedientes duplicados, reservas o solicitudes a medias), conocimiento que no cabe en un runbook nocturno y ausencia de SLO intermedios (Capítulo 13). Seis meses de reescritura sin tráfico real no demuestran que el read model coincida con el maestro. El backup de la víspera no devuelve los pedidos o desembolsos del día D. El freeze de features durante medio año es interés de deuda, no un plan. El Capítulo 4 no autoriza este corte: extraer o sustituir se justifica por dolor medido, no por calendario.

**Qué no entregar:**

- Un Gantt de reescritura de 6 meses con un único hito “go-live” y sin incremento reversible.
- Un corte sin facade, sin flag y sin camino de vuelta al legado en minutos.
- Dual-run “después del corte”, cuando el comprador o el cliente ya ve el sistema nuevo.
- Sombra al 100 % del catálogo o de las solicitudes el primer día, sin medir el techo del legado.
- Retiro que apaga el ERP entero cuando solo se habían extraído lecturas.
- Una ADR que diga “microservicios y cloud-native” sin umbral de divergencia, sin 5 % y sin 14 días.
- Reservas o desembolsos movidos en el mismo incremento que las lecturas, sin saga ni dueño de datos.

**Qué entregarías en su lugar.** El ejemplo A o el B: C4 con el legado fuera, tres deudas con evidencia, ADR que descarte el big-bang, incrementos con criterio de salida, sombra 14 días al 5 %, divergencia < 0,5 %, rollback por flag, SOAP o ERP fuera solo de las lecturas cortadas. Esa entrega puede fallar un martes y volver al legado; el Gantt de 6 meses no.

## Glosario

| Término | Definición breve |
|---------|------------------|
| **Anti-corruption layer (ACL)** | Adaptador que traduce el modelo del legado al de tu dominio. |
| **Big-bang** | Corte único de sustitución, con migración concentrada. |
| **Branch by abstraction** | Sustituir una implementación detrás de una interfaz en la rama principal. |
| **Bus factor** | Personas que tendrían que faltar para perder el conocimiento crítico. |
| **Deuda técnica** | Atajo o acumulación que genera interés: cambio más lento, más riesgo, más coste. |
| **Divergencia** | Desacuerdo de negocio entre legado y read model en una lectura comparable. |
| **Dual-run** | Convivencia de camino viejo y nuevo, a veces comparando resultados. |
| **Live piloto** | El camino nuevo responde al usuario; el legado puede seguir en sombra. |
| **Facade / proxy** | Punto que enruta tráfico hacia legado o sucesor. |
| **Hotspot** | Módulo de cambio frecuente y alta complejidad. |
| **Interés (deuda)** | Coste continuo de no pagar el principal. |
| **Inventario legacy** | Maestro de existencias heredado; restricción típica de este cuaderno. |
| **Principal (deuda)** | Esfuerzo estimado para retirar o reducir un ítem. |
| **Read model** | Vista de consulta, a menudo por eventos o replicación. |
| **Rehost** | Mover de infraestructura sin cambiar el diseño. |
| **Replatform** | Cambiar plataforma (contenedores, base gestionada) con poco cambio de dominio. |
| **Registro de deuda** | Lista viva con tipo, interés, evidencia y plan de pago. |
| **Sombra (shadow)** | El legado sigue siendo la respuesta oficial; el camino nuevo se compara sin servir al usuario. |
| **Shadow traffic** | Copia de peticiones al sistema nuevo sin usarlo como respuesta oficial. |
| **Strangler fig** | Modernización que crece alrededor del legado hasta retirar el viejo. |
| **SKU piloto** | Subconjunto de catálogo para validar un camino nuevo de stock. |

## Lecturas recomendadas

- Ward Cunningham — la metáfora original de *technical debt* (experiencia de diseño y comunicación con negocio).
- Martin Fowler — [Strangler Fig Application](https://martinfowler.com/bliki/StranglerFigApplication.html) y notas sobre deuda técnica.
- Paul Hammant — *Branch by Abstraction* (sustitución interna sin ramas eternas).
- Michael Feathers — *Working Effectively with Legacy Code* (puntos de palanca, tests de caracterización).
- Len Bass, Paul Clements, Rick Kazman — *Software Architecture in Practice* (escenarios de modificabilidad y tácticas).
- Nicole Forsgren, Jez Humble, Gene Kim — *Accelerate* (métricas de entrega para conversar con operaciones, no para culpar).
- Capítulo 4 de este cuaderno — cuándo un límite de módulo debe convertirse en servicio; este capítulo no lo sustituye.
- Capítulo 13 de este cuaderno — SLO, rollback y postmortem; el dual-run se opera con esas señales.
- Capítulo 10 de este cuaderno — la sombra duplica lecturas; el techo del legado se mide antes de encender el piloto.

**Anterior:** [Capítulo 13](capitulo_13.md) — Observabilidad, confiabilidad y calidad continua

**Siguiente:** [Capítulo 15](capitulo_15.md) — Casos de uso, decisiones y guía práctica de adopción
