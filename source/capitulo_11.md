---
chapter: 11
part: evolucion
status: complete
---

# Cap. 11: Modernización de aplicaciones y gestión de deuda técnica

## Objetivos de aprendizaje

Al terminar este capítulo deberías poder:

- Distinguir **tipos de deuda técnica** y describir su interés (el coste de convivir con ella) sin convertir el diagnóstico en un juicio personal.
- Construir un **registro de deuda** con evidencia observable: hotspots, incidentes, tiempo de cambio y conocimiento humano.
- Evaluar un sistema legado con un inventario estructurado, reutilizando el **inventario legacy** del Capítulo 1 y las vistas C4.
- Elegir una estrategia de modernización (**strangler fig**, **branch by abstraction**, rehost, replatform, refactor) y justificarla con una mini-ADR.
- Diseñar un **roadmap por incrementos** y nombrar los riesgos concretos de un big-bang.
- Redactar un plan de modernización del inventario del marketplace B2C que negocio y operaciones puedan discutir.

## 1. Deuda técnica: un vocabulario útil, no un juicio

Ward Cunningham usó la metáfora de la **deuda técnica** para hablar de un atajo consciente: entregas más rápido hoy y aceptas pagar **interés** mañana, en forma de cambios más lentos, más defectos o más miedo a tocar el código. La metáfora funciona cuando hay un plan de pago, aunque sea parcial. Deja de funcionar cuando “deuda” se convierte en insulto (“este módulo es una basura”) o en culpable abstracto que nadie puede negociar.

En un marketplace B2C la deuda no vive solo en el código. Vive en el contrato con el **inventario legacy** del Capítulo 1, en la base compartida que el catálogo y el checkout escriben a la vez, en el runbook que solo conoce una persona, y en el test que nadie se atreve a borrar. El Capítulo 2 enseña a registrar **decisiones** y **trade-offs**; este capítulo enseña a registrar lo que esas decisiones —o su ausencia— dejaron pendiente.

### La deuda no es un defecto moral

Tres aclaraciones evitan conversaciones tóxicas:

1. **Una decisión correcta en su contexto puede ser deuda hoy.** Elegir un monolito modular en el MVP (Capítulo 3) no fue un error; extraer servicios sin dolor de acoplamiento sí lo sería. El contexto cambió: hay más equipos, más picos y un inventario que ya no aguanta el ritmo de publicaciones.
2. **No toda complejidad es deuda.** Un motor de precios con muchas reglas puede ser dominio difícil, no suciedad. La deuda aparece cuando esa complejidad **no está encapsulada** y cada promoción rompe el checkout.
3. **El interés se paga aunque nadie lo facture.** Cada hora extra en un hotfix, cada despliegue congelado en campaña, cada “mejor no tocamos stock” es interés. Si no lo nombramos, el presupuesto de producto lo paga igual, solo que de forma invisible.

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
| **De seguridad y cumplimiento** | Controles, secretos, auditoría | Credenciales del legado en un properties compartido | Hallazgos de auditoría, incidentes de acceso (Capítulo 9) |

El cuadrante divulgativo de Martin Fowler (prudente/imprudente × deliberada/accidental) sigue siendo útil como **lenguaje**, no como veredicto. Una deuda **prudente y deliberada** es un YAGNI bien aplicado (Capítulo 1): no construimos un bus de eventos en el día uno. Una deuda **accidental** aparece cuando el dominio se entendió mal: el inventario no era un detalle, era una **restricción**. Una deuda **imprudente** es copiar microservicios por moda sin el gobierno del Capítulo 2 ni la operación del Capítulo 10.

### Deuda, riesgo y restricción

No conviene mezclar tres conceptos:

- **Restricción**: el inventario legacy *es* el sistema maestro de existencias. No se vota. Se rodea o se sustituye con un plan.
- **Riesgo**: el conector SOAP puede dejar de responder en Black Friday. Se mitiga con timeouts, circuit breaker (Capítulo 1) y un SLO (Capítulo 10).
- **Deuda**: seguimos consultando stock en el hilo del checkout porque nunca introdujimos una lectura propia. Se paga con un incremento de modernización.

Cuando un equipo dice “hay mucha deuda”, pide la frase siguiente: **deuda de qué tipo, con qué interés, en qué incremento se paga y qué deja de hacerse a cambio**. Sin esa frase, “deuda” es solo frustración.

## 2. Cómo medir la deuda sin convertirla en un tribunal

Medir sirve para **priorizar y negociar**, no para rankear personas. En cuanto un tablero de “calidad” entra en la evaluación de desempeño, los números se maquillan y el registro deja de ser honesto. El Capítulo 2 trata el gobierno de decisiones; aquí el gobierno es el de **capacidad**: cuánto del tiempo del equipo se reserva a pagar interés antes de que el interés coma el roadmap.

### Evidencia que se puede mirar juntos

Combina señales. Una sola métrica miente.

| Señal | Qué pregunta responde | Cómo usarla sin culpa |
|-------|----------------------|------------------------|
| **Hotspots** | ¿Qué archivos o módulos cambian mucho y son complejos? | “Aquí el cambio es caro”; no “quién escribió esto”. |
| **Tiempo de cambio** | ¿Cuánto tarda un ajuste de stock en llegar a producción? | Comparar *lead time* entre módulos, no entre personas. |
| **Fallos de cambio** | ¿Los despliegues de inventario o checkout fallan más? | Ligarlo a tests y contratos, no a “el equipo X es descuidado”. |
| **Incidentes y MTTR** | ¿Dónde duele de verdad? | Correlacionar con dependencias (legado, pasarela), no con nombres. |
| **Cobertura útil** | ¿Hay tests que protegen el contrato, no líneas? | Preferir contract tests (Capítulo 5 y 10) a un porcentaje vanidoso. |
| **Acoplamiento** | ¿Quién no puede desplegar solo? | Vista de módulos C4 (Capítulo 1); dolor organizacional del Capítulo 3. |
| **Conocimiento** | ¿Cuántas personas pueden explicar el conector? | Bus factor como riesgo operativo, no como falta de heroicidad. |
| **Observabilidad** | ¿Vemos el legado o es una caja muda? | Si no hay traza ni SLO, primero instrumentar (Capítulo 10). |

Las métricas DORA (frecuencia de despliegue, *lead time*, tasa de fallos de cambio, tiempo de restauración) son un **marco de conversación** con operaciones, no un ranking interno. En modernización, una caída temporal de frecuencia puede ser saludable: estás introduciendo un proxy y tests de contrato. Lo que no es saludable es un *lead time* de semanas para un cambio de un campo de stock.

### El registro de deuda (artefacto, no altar)

Un registro ligero cabe en la wiki junto a las mini-ADR. Cada ítem tiene dueño de **negocio del problema**, no dueño de la culpa.

| Campo | Ejemplo (inventario del marketplace) |
|-------|--------------------------------------|
| **Ítem** | Lectura de stock síncrona al legado en el checkout |
| **Tipo** | Arquitectónica + de datos |
| **Interés actual** | p95 del checkout arrastra al SOAP; 3 incidentes en 6 meses; soporte concilia a mano |
| **Evidencia** | Trazas (Capítulo 10), hotspots en `LegacyStockClient`, bus factor = 1 |
| **Principal estimado** | 6–10 sprints de un equipo: facade, lecturas propias, dual-run |
| **Pago propuesto** | Incremento 1: proxy y SLO; incremento 2: lecturas por SKU piloto |
| **Qué no haremos** | Reescribir el legado entero; extraer microservicios de checkout |
| **Estado** | Aceptada / en pago / diferida con fecha de revisión |

El **principal** es el coste de pagar; el **interés** es lo que ya pagas cada semana. Si el interés es bajo y estable, diferir es una decisión válida: documéntala. Si el interés crece (más equipos, más campañas, más SKU), diferir deja de ser prudente.

### Prácticas que evitan la cultura de la culpa

- **Hablar de sistemas y de escenarios**, no de autores. El escenario de calidad del Capítulo 1 (“checkout p95 < 500 ms”) es más útil que “el código del legado es horrible”.
- **Separar deuda elegida de deuda heredada.** El conector SOAP puede ser una restricción de un proveedor; el *god object* del checkout suele ser acumulación interna.
- **Presupuesto explícito.** Un porcentaje de capacidad (por ejemplo 15–20 % del tiempo del equipo) para interés de deuda evita el ciclo “solo features hasta el incidente”. El número se negocia con producto; no se esconde en “refactor técnico”.
- **No gamificar linters.** Un recuento de *code smells* sin ligarlo a interés de negocio produce limpiezas cosméticas y deja intacto el inventario.
- **Revisar el registro en el mismo ritual que las ADR.** Si las decisiones viven en un sitio y la deuda en otro, nadie conecta consecuencias (Capítulo 2).

Medir sin culpa no significa ser suave: significa ser **preciso**. “Este límite nos cuesta dos días por promoción y un incidente por trimestre” es una frase que un director de producto puede priorizar. “Hay que reescribir todo porque está mal” no lo es.

## 3. Evaluación del legado: el inventario del marketplace

El Capítulo 1 introdujo un C4 de contexto con un actor técnico inevitable: **inventario legacy**. El laboratorio de aquel capítulo pedía no mostrar bases de datos internas en el contexto; el inventario *sí* aparece porque es un **sistema externo** con el que el marketplace ya tiene un contrato. Modernizar empieza por respetar esa frontera y describirla con honestidad.

### Qué significa “evaluar” (y qué no)

Evaluar no es opinar si el COBOL, el ERP o el SOAP “deberían existir”. Evaluar es responder, con evidencia:

- ¿Qué **valor** produce hoy (restricción, no capricho)?
- ¿Quién **depende** de él (vista de contenedores y de integración, Capítulos 1 y 5)?
- ¿Con qué **calidad** lo hace (escenarios del Capítulo 1, SLI/SLO del Capítulo 10)?
- ¿Qué **riesgos** concentra (seguridad del Capítulo 9, operación, conocimiento)?
- ¿Qué **incrementos** son factibles sin apagar la tienda?

### Dimensiones de un inventario de legado

Aplica la misma tabla a cada sistema o módulo candidato. El marketplace típico no tiene un solo legado: tiene inventario, a veces facturación, a veces un bus de ficheros de catálogo de vendedores.

| Dimensión | Pregunta guía | Ejemplo inventario |
|-----------|---------------|-------------------|
| **Criticidad de negocio** | Si desaparece 1 h, ¿qué deja de venderse? | Sin stock fiable no hay checkout honesto |
| **Frecuencia de cambio** | ¿Cuántas veces al mes *necesitamos* cambiarlo? | Reglas de reserva casi nunca; mapeo de SKU sí |
| **Superficie de integración** | ¿Cuántos consumidores y con qué contrato? | API SOAP, fichero nocturno, pantalla de almacén |
| **Calidad de datos** | ¿Hay un dueño, un identificador, una verdad? | SKU interno ≠ SKU de vendedor ≠ EAN |
| **Observabilidad** | ¿Hay traza, lag, error rate? | A menudo solo un log en el servidor del conector |
| **Seguridad y cumplimiento** | ¿Credenciales, red, datos personales? | Cuenta de servicio compartida; red plana |
| **Conocimiento** | ¿Quién puede cambiarlo con seguridad? | Un operador y un analista del ERP |
| **Ajuste tecnológico** | ¿Runtime soportado, parches, vendor? | Versión sin soporte en 18 meses |
| **Acoplamiento organizacional** | ¿Un cambio de stock exige al equipo de checkout? | Sí: el cliente SOAP está incrustado en pedidos |

Una puntuación 1–5 por dimensión sirve como **mapa**, no como ranking de vergüenza. Los candidatos a modernizar no son “los más feos”: son aquellos con **alto interés** (criticidad × dolor de cambio × incidentes) y un **incremento viable**.

### Lectura C4 del inventario

**Contexto (nivel 1):** el marketplace consulta stock y, en algunos flujos, reserva existencias. El almacén o el ERP sigue siendo el maestro. Compradores y vendedores no hablan con el legado; hablan con la tienda.

**Contenedores (nivel 2):** hoy suele haber un cliente embebido en la API HTTP. Eso es una decisión de asignación, no una ley. El primer movimiento de modernización casi nunca es “un microservicio de stock”: es **sacar el cliente detrás de un puerto** (inversión de dependencias, Capítulo 1) y, si hace falta, un contenedor *facade* que concentre timeouts, reintentos y métricas (Capítulos 4 y 10).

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

Este diagrama aún **no** decide monolito frente a microservicios. El Capítulo 3 cubre esa elección de estilo: aquí solo se hace visible un límite que ya existía y se estaba violando en el código.

### Criterios para “tocar”, “envolver” o “dejar”

| Decisión | Cuándo encaja | Riesgo si te equivocas |
|----------|---------------|------------------------|
| **Dejar** | Bajo interés, pocos consumidores, conocimiento estable | Ignorar un EOL de runtime |
| **Envolver** (facade, ACL) | Contrato sucio, muchos consumidores, legado intocable a corto plazo | El wrapper se vuelve otro legado |
| **Extraer lecturas** | El dolor está en latencia o en picos de consulta | Doble verdad de stock si no hay reglas de frescura |
| **Sustituir escrituras** | El legado ya no puede ser maestro y hay dueño de datos nuevo | Big-bang de datos, pedidos huérfanos |
| **Retirar** | Nadie consulta, hay sucesor, hay fecha | Apagar un batch que nadie documentó |

El inventario del marketplace casi nunca se “deja” del todo: es demasiado crítico. Tampoco se sustituye en un trimestre si es el maestro de almacén. La evaluación honesta suele concluir: **envolver, extraer lecturas, y solo después negociar escrituras**.

## 4. Estrategias: strangler fig, branch by abstraction y las R

Modernizar es un **portfolio de tácticas**, no un único proyecto heroico. Tres familias cubren la mayoría de los casos del marketplace. El detalle de *cuándo* un módulo debe ser un servicio independiente pertenece al Capítulo 3; aquí usamos esas conclusiones, no las reabrimos.

### Strangler fig (higo estrangulador)

Martin Fowler describe el **strangler fig** como una enredadera que crece alrededor del árbol viejo: el tráfico nuevo pasa por un interceptador; el legado sigue sirviendo lo que aún no se ha sustituido; al final el árbol viejo se retira. En el marketplace, el “árbol” es el inventario y a veces trozos de catálogo.

![Figura 11 — El trafico del marketplace pasa por un proxy: las lecturas piloto van al modulo nuevo y el resto sigue al inventario legado hasta que el dual-run se retira.](imagenes/fig11_strangler_legado.svg)

Piezas mínimas:

1. **Punto de interceptación**: API facade, *gateway* (Capítulo 5) o módulo interno.
2. **Regla de enrutado**: por SKU, por vendedor, por flag, por porcentaje.
3. **Dual-run opcional**: comparar respuestas (shadow) antes de cortar.
4. **Criterio de retiro**: el tráfico residual es tan pequeño que el legado puede apagarse o quedar como maestro de un dominio distinto.

```mermaid
sequenceDiagram
  participant Api as API HTTP
  participant Proxy as Stock facade
  participant Flag as Feature flag
  participant Nuevo as Stock nuevo
  participant Legado as Inventario legado
  Api->>Proxy: getAvailability sku
  Proxy->>Flag: ruta para sku
  alt sku piloto
    Flag-->>Proxy: nuevo
    Proxy->>Nuevo: lectura
    Nuevo-->>Proxy: StockLevel
  else resto
    Flag-->>Proxy: legado
    Proxy->>Legado: SOAP getStock
    Legado-->>Proxy: StockLevel
  end
  Proxy-->>Api: StockLevel
```

El strangler **no** exige microservicios. El “stock nuevo” puede ser un módulo del monolito modular con su propia tabla de lecturas. Extraer un contenedor aparte es un paso posterior, justificado por equipos, escala o fallos independientes (Capítulo 3).

### Branch by abstraction

**Branch by abstraction** (Paul Hammant y la tradición de *trunk-based development*) introduce una interfaz en el proceso, migra llamadas a esa interfaz, intercambia la implementación y borra la rama vieja. Es el primo interno del strangler: no hace falta un proxy de red.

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

El dominio de checkout depende de `StockPort`, no de SOAP ni de PostgreSQL (inversión de dependencias, Capítulo 1). El flag o la configuración elige el adaptador. Cuando el adaptador nuevo cubre el 100 % de SKU piloto y los SLO se cumplen, el adaptador viejo se borra. Ese borrado **es** el pago de deuda: si no se borra, has creado un segundo legado.

### Rehost, replatform, refactor (y cuándo no reescribir)

El lenguaje de las “R” de migración a nube (popularizado en programas de modernización) es tosco pero útil para **no mezclar ambiciones**:

| Estrategia | Qué cambia | Encaja cuando | No encaja cuando |
|------------|------------|---------------|------------------|
| **Rehost** (*lift and shift*) | Dónde corre (VM, otra cuenta) | EOL del data center, poco tiempo | El dolor es el modelo de datos o el contrato SOAP |
| **Replatform** | Plataforma (contenedor, base gestionada) sin reescribir el dominio | Quieres parches, backups y métricas de plataforma (Capítulo 6) | Crees que “pasarlo a Kubernetes” arreglará el stock negativo |
| **Refactor / rearchitect** | Límites, puertos, lecturas, eventos | El interés es acoplamiento y calidad | Quieres un resultado visible la semana que viene sin dual-run |
| **Replace** | Producto nuevo (SaaS, ERP nuevo, módulo greenfield) | El legado no tiene dueño ni evolución | Subestimas la migración de datos y de procesos de almacén |
| **Retain / retire** | Nada, o apagado | Bajo interés, o sucesor ya en producción | Retain eterno sin fecha de revisión |

Rehost y replatform **no** pagan deuda arquitectónica. Pagan deuda de infraestructura y a veces de seguridad (parches, secretos, red). Son válidos como **incremento 0** del inventario: mover el conector a un sitio observable y parchable *antes* de extraer lecturas. El Capítulo 6 cubre contenedores y orquestación; el Capítulo 7, funciones y plataformas. Ninguno sustituye un modelo de existencias coherente.

### Eventos y APIs como herramientas, no como destino

Cuando extraes lecturas o reservas, aparecen preguntas del Capítulo 4 (¿el stock se publica como evento `StockAdjusted`?) y del Capítulo 5 (¿versión del contrato, idempotencia, *gateway*?). Respóndelas en ADR. No las uses para justificar una malla de veinte servicios. El strangler más sano del marketplace suele ser:

- lecturas de catálogo y disponibilidad **desacopladas** del checkout;
- escrituras de reserva **aún** en el maestro, o sagas cortas si el negocio acepta consistencia eventual;
- notificaciones (correo, push) ya fuera del hilo síncrono, como en el C4 del Capítulo 1.

## 5. Roadmap por incrementos y los riesgos del big-bang

Un **big-bang** promete un corte limpio: un fin de semana, un ETL heroico, un go-live. En inventarios y pedidos, el big-bang concentra todos los riesgos en un instante en el que el negocio no puede vender. Un **roadmap por incrementos** concentra el riesgo en rebanadas que se pueden revertir.

### Por qué el big-bang seduce (y por qué falla)

Seduce porque simplifica el relato: “el 1 de marzo el legado muere”. Falla porque:

- El modelo de datos no cabe en un mapeo de un shot: SKU duplicados, reservas a medias, devoluciones abiertas.
- El conocimiento operativo no se transfiere en un runbook de 40 páginas leído la noche anterior.
- El dual-run, si se improvisa al final, dura eterno *después* del corte, que es el peor momento.
- El equipo congela features durante meses y el interés de producto explota: se vuelve a la rama vieja “solo por esta campaña”.
- No hay SLO intermedios: o todo vale o nada vale (Capítulo 10).

Big-bang no es siempre ilegal. Puede ser razonable para un batch interno sin clientes, o para un rehost de una VM que ya es espejo. Para el inventario que sostiene el checkout, casi nunca lo es.

### Rebanadas que sí se pueden poner en un roadmap

Orden típico para el inventario del marketplace (ajústalo a tu evidencia):

1. **Instrumentar y encapsular.** Puerto `StockPort`, métricas, trazas, timeout y circuit breaker. Aún no hay verdad nueva; hay visibilidad. Sin esto, el strangler vuela a ciegas.
2. **Lecturas piloto.** Un conjunto de SKU (un vendedor, una categoría) se sirve de un read model propio, alimentado por replicación, eventos o *polling* controlado. Flag de enrutado.
3. **Comparación en sombra.** El proxy llama a ambos, registra divergencias, no cambia la respuesta al comprador hasta que el error de divergencia está bajo un umbral.
4. **Corte de lecturas.** El piloto sale a producción con SLO de frescura (por ejemplo, desfase máximo 60 s, como la mini-ADR de caché del Capítulo 1).
5. **Reservas.** Solo cuando las lecturas son aburridas. Aquí aparecen sagas o compensación (Capítulo 4) si el maestro sigue siendo el legado.
6. **Retiro.** Borrar adaptador SOAP de los caminos muertos. Apagar cuentas. Actualizar C4 y ADR a estado *sustituida*.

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

Cada caja es un incremento con **criterio de salida** medible. “Hacer el facade” no es criterio de salida. “p95 de getAvailability < 200 ms en SKU piloto y divergencia < 0,5 % durante 14 días” sí lo es.

### Riesgos del enfoque incremental (también existen)

| Riesgo | Cómo se ve | Mitigación |
|--------|------------|------------|
| **Strangler eterno** | El proxy vive tres años y el legado también | Fecha de retiro en el registro; presupuesto para borrar |
| **Dos verdades** | Stock distinto en web y en almacén | Regla de frescura explícita; dueño de datos; no extraer escrituras demasiado pronto |
| **Flags para siempre** | Nadie elimina `stock_new_read_path` | El retiro del flag es parte del incremento, no un “luego” |
| **Congelar el legado** | “No lo tocamos porque vamos a sustituirlo” | El legado sigue en producción: parches de seguridad (Capítulo 9) no esperan |
| **Sobre-extracción** | Cada incremento inventa un servicio | Volver al Capítulo 3: extraer cuando duele el equipo o el fallo, no por simetría |

El roadmap se presenta a negocio como **opciones con fechas de revisión**, no como un Gantt de reescritura. El Capítulo 12 enseña a empaquetar esa conversación; aquí basta con que cada incremento tenga un valor narrable: menos timeouts en checkout, menos conciliaciones, menos miedo a publicar un SKU.

## 6. Gobierno de la modernización: decisiones, operación y calidad continua

Modernizar sin gobierno produce un segundo sistema y ninguna retirada. El gobierno no es un comité semanal de arquitectura: es un conjunto pequeño de artefactos que ya conoces.

### Decisiones (Capítulo 2) ligadas a deuda

Cada estrategia del apartado 4 merece una ADR (o mini-ADR del Capítulo 1) con alternativas reales: “replatform del conector” frente a “strangler de lecturas” frente a “reemplazo del ERP”. Las consecuencias deben incluir **deuda aceptada**: por ejemplo, consistencia eventual de 60 s en el listado, o un dual-run de un trimestre.

El registro de deuda y el registro de ADR se cruzan: un ítem de deuda “en pago” apunta a una ADR *aceptada*; cuando se retira el legado, la ADR pasa a *sustituida* y el ítem a *cerrado*. Si no hay ese cruce, la modernización no se puede auditar.

### Operación y observabilidad (Capítulo 10)

Un strangler duplica caminos. Operaciones necesita:

- **SLI distintos** para legado, facade y módulo nuevo (latencia, error, frescura).
- **SLO del checkout** que no se esconda detrás del promedio: el comprador no distingue si el SOAP o el read model falló.
- **Error budget** para el piloto: si el camino nuevo quema el presupuesto, el flag vuelve atrás. Eso no es un fracaso del equipo; es el mecanismo funcionando.
- **Runbook de dual-run**: cómo leer divergencias, cómo forzar ruta al legado, quién tiene el pager.
- **Trazas** con el mismo `traceId` a través del proxy. Si el legado no habla OpenTelemetry, al menos un log correlacionable en el adaptador.

Sin esto, el incremento 1 del roadmap está incompleto. Instrumentar no es un lujo de calidad continua: es la condición para modernizar sin magia.

### Seguridad y cumplimiento (Capítulo 9) durante el dual-run

El camino viejo y el nuevo conviven. Errores típicos:

- Dejar la cuenta SOAP con privilegios de escritura “por si acaso” cuando el módulo nuevo ya reserva.
- Copiar un extracto de inventario a un bucket sin clasificar datos (a veces hay proveedores o direcciones de almacén).
- Abrir el facade a la red de la SPA en lugar de dejarlo detrás de la API.
- Olvidar rotar secretos del legado porque “se va a apagar” (y no se apaga).

La modernización es una ventana de **superficie extra**. DevSecOps aquí significa controles en el proxy (identidad, mínimo privilegio, auditoría de reservas) y una fecha para cerrar el camino viejo.

### Nube y plataforma (Capítulos 6 y 7)

Replatform del conector a un contenedor con probes y logs centralizados puede ser el incremento que desbloquea el resto. Serverless encaja en workers de sincronización o en comparación en sombra (carga esporádica), no en el hilo síncrono del checkout si el cold start rompe el p95. Esas son tácticas de plataforma al servicio del roadmap, no un cambio de religión.

### Capacidad y negociación

Gobierno también es decir **no**. No a extraer el checkout “porque el inventario ya tiene facade”. No a un proyecto de micro frontends en paralelo al strangler. El presupuesto de deuda (apartado 2) compite con campañas. La frase útil para producto es: “si no pagamos lecturas de stock este trimestre, el escenario de p95 del Capítulo 1 sigue siendo inalcanzable y el error budget del Capítulo 10 se quemará en el primer 11.11”. Esa frase une atributos de calidad, operación y modernización. El Capítulo 12 la convierte en un paquete presentable.

## Resumen del capítulo

1. La deuda técnica es **interés que ya pagas**; la metáfora sirve si hay tipos, evidencia y un plan de pago, no si es un insulto.
2. Hay deuda arquitectónica, de código, de pruebas, de datos, de infraestructura, operativa, de conocimiento y de seguridad; mezclarlas en un único backlog impide priorizar.
3. Medir combina hotspots, *lead time*, incidentes, acoplamiento, bus factor y observabilidad; el registro nombra interés, principal y fecha de revisión **sin rankear personas**.
4. Evaluar el legado reutiliza el inventario del Capítulo 1 y las vistas C4: criticidad, integraciones, datos, conocimiento y un criterio de tocar, envolver o dejar.
5. **Strangler fig** intercepta tráfico; **branch by abstraction** intercepta llamadas internas; rehost/replatform pagan deuda de plataforma, no de modelo.
6. Extraer servicios es una consecuencia del Capítulo 3, no el objetivo de este capítulo.
7. El roadmap va por incrementos con criterio de salida medible; el big-bang concentra migración de datos, operación y negocio en un corte difícil de revertir.
8. Gobierno = ADR + registro de deuda + SLO/runbook + controles de seguridad + capacidad negociada. Sin retiro del camino viejo, la modernización es solo más superficie.

## Preguntas de repaso

1. ¿En qué se diferencia el *interés* de una deuda del *principal*? Pon un ejemplo con el inventario del marketplace.
2. Clasifica en tipos (tabla de la sección 1) estos tres ítems: credenciales SOAP en un fichero, un `OrderService` de 3 000 líneas, y la ausencia de trazas hacia el legado.
3. ¿Por qué un porcentaje de cobertura de tests puede ser una métrica tóxica para gestionar deuda?
4. En la evaluación del legado, ¿qué dimensión te haría **envolver** en lugar de **sustituir** de inmediato?
5. Dibuja de memoria el flujo strangler de lecturas de stock e indica dónde vive la regla de enrutado.
6. ¿Cuándo preferirías *branch by abstraction* frente a un facade de red? Relaciónalo con el tamaño del equipo y con el Capítulo 3.
7. Un colega propone “pasamos el ERP a Kubernetes y ya está modernizado”. ¿Qué R está usando y qué deuda **no** paga?
8. Nombra dos riesgos del big-bang y dos del strangler eterno. ¿Qué artefacto mitiga cada uno?
9. ¿Qué SLI añadirías en el dual-run que no existía cuando solo había SOAP?
10. Redacta en cinco líneas una mini-ADR que acepte consistencia eventual de stock en el listado y descarte reescribir el legado en un trimestre.

## Laboratorio práctico: plan de modernización del inventario legacy

**Objetivo**: convertir el inventario del marketplace B2C (el mismo actor del C4 del Capítulo 1) en un plan que negocio y operaciones puedan priorizar: evaluación, estrategia, incrementos, riesgos y deuda explícita.

### Pasos

1. **Inventario y vistas**  
   Recupera o redibuja C4 nivel 1 (contexto) y nivel 2 (contenedores) incluyendo el inventario legacy, la API, el checkout y al menos un worker. Lista consumidores reales del contrato de stock (checkout, listado, soporte, batch nocturno).

2. **Evaluación por dimensiones**  
   Completa la tabla de la sección 3 (criticidad, frecuencia de cambio, integraciones, datos, observabilidad, seguridad, conocimiento, acoplamiento). Puntúa 1–5 y escribe una frase de evidencia por dimensión (no un adjetivo).

3. **Registro de deuda (tres ítems)**  
   Elige tres ítems de tipos distintos. Para cada uno: interés actual, evidencia, principal estimado, pago propuesto, qué no harás. Evita nombres de personas.

4. **Estrategia y mini-ADR**  
   Elige strangler de lecturas, branch by abstraction, replatform del conector, o una combinación ordenada. Documenta contexto, decisión, alternativas y consecuencias (incluida deuda aceptada). Cita el Capítulo 3 si descartas extraer un microservicio ahora.

5. **Roadmap de cuatro incrementos**  
   Para cada incremento: valor para el comprador o para operaciones, criterio de salida medible, SLO o SLI nuevo, riesgo principal y rollback (flag, tráfico al legado, o freeze).

6. **Paquete operativo mínimo**  
   Escribe el runbook de dual-run en media página: cómo se ve una divergencia, quién actúa, cómo se correlaciona la traza (Capítulo 10), qué secreto o cuenta hay que no olvidar (Capítulo 9).

### Criterios de autoevaluación

- [ ] El diagrama de contexto sigue mostrando el inventario como sistema externo, no como tabla interna.
- [ ] Cada dimensión de evaluación tiene evidencia (incidente, métrica, entrevista), no solo una nota numérica.
- [ ] Los tres ítems de deuda son de tipos distintos y ninguno culpa a un autor.
- [ ] La mini-ADR descarta al menos una alternativa (big-bang, solo rehost, o microservicios de checkout).
- [ ] Cada incremento tiene criterio de salida cuantitativo o binario verificable.
- [ ] El último incremento incluye **retiro** (borrar adaptador, flag o cuenta), no solo “seguir en paralelo”.
- [ ] El runbook nombra un SLO o un umbral de divergencia y un rollback explícito.

Entrega sugerida: `imagenes/lab11-modernizacion.md` con tablas, una ADR y diagramas Mermaid (facade y secuencia de enrutado).

### Ejemplo trabajado (referencia breve)

**Contexto C4**: marketplace B2C; comprador, vendedor, soporte, pasarela de pago e inventario legacy (ERP SOAP) como maestro de existencias.

**Evaluación (extracto)**: criticidad 5 (sin stock no hay venta honesta); observabilidad 2 (solo logs del conector); conocimiento 2 (un analista ERP); acoplamiento 5 (cliente SOAP dentro de pedidos). Conclusión: envolver y extraer lecturas; no sustituir el ERP este año.

**Deuda 1 (arquitectónica)**: lectura síncrona en checkout; interés: p95 y tres caídas SOAP; pago: facade + piloto de SKU. **Deuda 2 (conocimiento)**: mapeo SKU en una hoja; pago: diccionario versionado en el facade. **Deuda 3 (seguridad)**: usuario SOAP compartido; pago: cuenta de solo lectura para el camino nuevo.

**Mini-ADR**: se decide strangler de lecturas con `StockPort` y flag por vendedor; se acepta frescura de 60 s en listados. Se descarta big-bang de ERP (riesgo de almacén) y se descarta extraer microservicio de checkout (Capítulo 3: un solo equipo, el dolor está en la dependencia, no en el despliegue de pedidos). Replatform del conector a contenedor queda como incremento 0 de observabilidad.

**Incrementos**: (0) contenedor + métricas + timeout; (1) facade y SLO; (2) lecturas piloto 5 % SKU y sombra; (3) corte de lecturas del piloto; retiro del cliente SOAP en ese camino. Reservas siguen en el ERP.

**Rollback**: flag off = 100 % legado; error budget del checkout como freno automático.

Usa este esquema y sustituye puntuaciones y SKU por los de tu instancia real o por un laboratorio universitario equivalente.

## Glosario

| Término | Definición breve |
|---------|------------------|
| **Anti-corruption layer (ACL)** | Adaptador que traduce el modelo del legado al de tu dominio para no contagiar términos y reglas. |
| **Big-bang** | Corte único de sustitución del sistema viejo por el nuevo, con migración concentrada. |
| **Branch by abstraction** | Técnica de sustituir una implementación detrás de una interfaz, con el código integrado en la rama principal. |
| **Bus factor** | Número de personas que tendrían que “desaparecer” para que el conocimiento crítico se pierda. |
| **Deuda técnica** | Atajo o acumulación que genera interés en forma de cambio más lento, más riesgo o más coste operativo. |
| **Dual-run** | Periodo en el que camino viejo y nuevo conviven, a veces comparando resultados. |
| **Facade / proxy de modernización** | Punto de interceptación que enruta tráfico hacia legado o sucesor. |
| **Hotspot** | Módulo que combina cambio frecuente y alta complejidad; candidato a pagar interés. |
| **Interés (deuda)** | Coste continuo de no pagar el principal: incidentes, lentitud, miedo. |
| **Inventario legacy** | Sistema maestro de existencias heredado; restricción típica del marketplace de este cuaderno. |
| **Principal (deuda)** | Esfuerzo estimado para retirar o reducir un ítem de deuda. |
| **Read model** | Vista optimizada para consultas, a menudo alimentada por eventos o replicación. |
| **Rehost** | Mover el sistema a otra infraestructura sin cambiar el diseño. |
| **Replatform** | Cambiar la plataforma (contenedores, base gestionada) con cambios mínimos de dominio. |
| **Registro de deuda** | Lista viva de ítems con tipo, interés, evidencia y plan de pago. |
| **Shadow traffic** | Enviar una copia de las peticiones al sistema nuevo sin usarlo aún como respuesta oficial. |
| **Strangler fig** | Modernización incremental que crece alrededor del legado hasta sustituir tráfico y retirar el viejo. |
| **SKU piloto** | Subconjunto de catálogo usado para validar un camino nuevo de stock. |

## Lecturas recomendadas

- Ward Cunningham — la metáfora original de *technical debt* (experiencia de diseño y comunicación con negocio).
- Martin Fowler — [Strangler Fig Application](https://martinfowler.com/bliki/StranglerFigApplication.html) y notas sobre deuda técnica.
- Paul Hammant — *Branch by Abstraction* (sustitución interna sin ramas eternas).
- Michael Feathers — *Working Effectively with Legacy Code* (puntos de palanca, tests de caracterización).
- Len Bass, Paul Clements, Rick Kazman — *Software Architecture in Practice* (escenarios de modificabilidad y tácticas).
- Nicole Forsgren, Jez Humble, Gene Kim — *Accelerate* (métricas de entrega para conversar con operaciones, no para culpar).
- Capítulo 3 de este cuaderno — cuándo un límite de módulo debe convertirse en servicio; este capítulo no lo sustituye.

**Anterior:** [Capítulo 10](capitulo_10.md) — Observabilidad, confiabilidad y calidad continua

**Siguiente:** [Capítulo 12](capitulo_12.md) — Casos de uso, decisiones y guía práctica de adopción
