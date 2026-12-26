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

Ward Cunningham usó la metáfora de la **deuda técnica** para un atajo consciente: entregas más rápido hoy y aceptas pagar **interés** mañana (cambios más lentos, más defectos, más miedo a tocar el código). Sirve si hay un plan de pago. Deja de servir cuando “deuda” es un insulto o un culpable abstracto.

En el marketplace B2C la deuda no vive solo en el código: vive en el **inventario legacy** del Capítulo 1, en la base que catálogo y checkout escriben a la vez, en el runbook de una sola persona y en el test que nadie borra. El Capítulo 2 registra **decisiones**; este capítulo registra lo que esas decisiones —o su ausencia— dejaron pendiente.

Tres aclaraciones evitan la conversación tóxica: (1) una decisión correcta puede ser deuda **hoy** —el monolito modular del MVP (Capítulo 3) no fue un error; extraer servicios sin dolor sí lo sería—; (2) no toda complejidad es deuda: un motor de precios denso puede ser dominio, no suciedad, hasta que no está encapsulado; (3) el interés se paga igual, facturado o no: hotfixes, freezes de campaña y “mejor no tocamos stock” ya salen del presupuesto de producto.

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

El cuadrante de Fowler (prudente/imprudente × deliberada/accidental) es **lenguaje**, no veredicto. Deuda **prudente y deliberada**: YAGNI del Capítulo 1 (sin bus de eventos el día uno). **Accidental**: se trató el inventario como detalle y era una **restricción**. **Imprudente**: microservicios por moda sin gobierno (Capítulo 2) ni operación (Capítulo 10).

No mezcles tres conceptos. **Restricción**: el inventario *es* el maestro de existencias; no se vota, se rodea. **Riesgo**: el SOAP puede caer en Black Friday; se mitiga con timeout, circuit breaker (Capítulo 1) y SLO (Capítulo 10). **Deuda**: el checkout sigue consultando stock en el hilo síncrono; se paga con un incremento. Si alguien dice “hay mucha deuda”, pide tipo, interés, incremento de pago y qué se deja de hacer a cambio.

## 2. Cómo medir la deuda sin convertirla en un tribunal

Medir sirve para **priorizar y negociar**, no para rankear personas. Si el tablero de “calidad” entra en el desempeño, los números se maquillan. El Capítulo 2 gobierna decisiones; aquí se gobierna **capacidad**: cuánto tiempo se reserva a pagar interés antes de que se coma el roadmap. Combina señales: una sola métrica miente.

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

Las métricas DORA son un **marco de conversación** con operaciones, no un ranking. Una caída temporal de frecuencia al introducir un proxy puede ser saludable; un *lead time* de semanas para un campo de stock no lo es.

### El registro de deuda

Cabe en la wiki junto a las mini-ADR. El dueño es del **problema**, no de la culpa.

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

Registro relleno (tres ítems del marketplace; el laboratorio pide el tuyo con la misma forma):

| Ítem | Tipo | Interés actual | Evidencia | Pago propuesto | Estado |
|------|------|----------------|-----------|----------------|--------|
| Lectura SOAP de stock en el hilo de checkout | Arquitectónica | p95 arrastra al legado; 3 incidentes / 6 meses | Trazas; `LegacyStockClient` hotspot | Incremento 1: facade + SLO | En pago |
| Credenciales del conector en `application.properties` | Seguridad | Rotación manual; hallazgo de auditoría abierto | Repo; bus factor = 1 | Almacén de secretos (Cap. 9) | Aceptada hasta sprint 14 |
| Tests de checkout que pegan al ERP real | Pruebas | Freeze de campaña; PRs “mejor no tocar stock” | CI nightly rojo 40 % | Contract test + stub (Caps. 5 y 10) | Diferida; revisión post-11.11 |

El **principal** es el coste de pagar; el **interés**, lo que ya pagas cada semana. Si el interés es bajo y estable, diferir es válido (documéntalo). Si crece con equipos, campañas o SKU, deja de ser prudente.

Prácticas que evitan la culpa: hablar de **escenarios** del Capítulo 1 (“checkout p95 < 500 ms”), no de autores; separar deuda elegida (YAGNI) de heredada (SOAP del proveedor); reservar un **presupuesto** negociado (por ejemplo 15–20 % de capacidad) en lugar de esconderlo en “refactor”; no gamificar linters; revisar el registro en el mismo ritual que las ADR (Capítulo 2). Precisión: “este límite cuesta dos días por promoción y un incidente por trimestre” se puede priorizar. “Hay que reescribir todo” no.

## 3. Evaluación del legado: el inventario del marketplace

El Capítulo 1 ya puso el **inventario legacy** en el C4 de contexto: no es una tabla interna, es un **sistema externo** con contrato. Evaluar no es opinar si el ERP “debería existir”. Es responder con evidencia: qué valor produce, quién depende (Capítulos 1 y 5), con qué calidad (escenarios y SLO, Capítulos 1 y 10), qué riesgos concentra (Capítulo 9, operación, conocimiento) y qué incrementos caben sin apagar la tienda. Aplica la tabla a cada candidato: el marketplace suele tener más de un legado (inventario, facturación, ficheros de vendedores).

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

El diagrama **no** decide monolito frente a microservicios (eso es el Capítulo 3): solo hace visible un límite que el código ya violaba.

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

Modernizar es un **portfolio de tácticas**, no un proyecto heroico. El *cuándo* un módulo debe ser servicio está en el Capítulo 3; aquí no se reabre.

### Strangler fig (higo estrangulador)

Fowler describe el **strangler fig** como una enredadera alrededor del árbol viejo: se intercepta tráfico, el legado sirve el resto, al final se retira. En el marketplace el árbol es el inventario y, a veces, trozos de catálogo.

![Figura 11.1 — El trafico del marketplace pasa por un proxy: las lecturas piloto van al modulo nuevo y el resto sigue al inventario legado hasta que el dual-run se retira.](imagenes/fig11_strangler_legado.svg)

Piezas mínimas:

1. **Punto de interceptación**: API facade, *gateway* (Capítulo 5) o módulo interno.
2. **Regla de enrutado**: por SKU, por vendedor, por flag, por porcentaje.
3. **Dual-run opcional**: comparar respuestas (shadow) antes de cortar.
4. **Criterio de retiro**: el tráfico residual es tan pequeño que el legado puede apagarse o quedar como maestro de un dominio distinto.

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

El strangler **no** exige microservicios: el stock nuevo puede ser un módulo del monolito con su tabla de lecturas. Extraer un contenedor es un paso posterior, justificado por equipos o fallos (Capítulo 3).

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
| **Replatform** | Plataforma (contenedor, base gestionada) sin reescribir el dominio | Quieres parches, backups y métricas de plataforma (Capítulo 6) | Crees que “pasarlo a Kubernetes” arreglará el stock negativo |
| **Refactor / rearchitect** | Límites, puertos, lecturas, eventos | El interés es acoplamiento y calidad | Quieres un resultado visible la semana que viene sin dual-run |
| **Replace** | Producto nuevo (SaaS, ERP nuevo, módulo greenfield) | El legado no tiene dueño ni evolución | Subestimas la migración de datos y de procesos de almacén |
| **Retain / retire** | Nada, o apagado | Bajo interés, o sucesor ya en producción | Retain eterno sin fecha de revisión |

Rehost y replatform **no** pagan deuda de modelo: pagan infraestructura y, a veces, parches. Sirven como **incremento 0**: poner el conector donde se vea y se parche *antes* de extraer lecturas. El Capítulo 6 (contenedores) y el 7 (funciones) no sustituyen un modelo de existencias.

Al extraer lecturas aparecen preguntas de los Capítulos 4 y 5 (evento `StockAdjusted`, versión de contrato, idempotencia). Respóndelas en ADR, no con una malla de veinte servicios. El strangler sano suele desacoplar **lecturas** de catálogo, dejar **reservas** en el maestro (o sagas cortas si negocio acepta consistencia eventual) y sacar notificaciones del hilo síncrono, como en el C4 del Capítulo 1.

## 5. Roadmap por incrementos y los riesgos del big-bang

Un **big-bang** promete un corte limpio y concentra el riesgo en un instante en el que la tienda no puede vender. Un **roadmap por incrementos** lo reparte en rebanadas reversibles. Seduce el relato (“el 1 de marzo muere el legado”) y falla por datos (SKU duplicados, reservas a medias), conocimiento que no cabe en un runbook nocturno, dual-run improvisado *después* del corte, freeze de features y ausencia de SLO intermedios (Capítulo 10). Puede valer para un batch interno o un rehost espejo; para el inventario del checkout, casi nunca.

Orden típico (ajústalo a la evidencia):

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

Cada caja necesita **criterio de salida**. “Hacer el facade” no vale. “p95 de getAvailability < 200 ms en SKU piloto y divergencia < 0,5 % durante 14 días” sí.

### Riesgos del enfoque incremental (también existen)

| Riesgo | Cómo se ve | Mitigación |
|--------|------------|------------|
| **Strangler eterno** | El proxy vive tres años y el legado también | Fecha de retiro en el registro; presupuesto para borrar |
| **Dos verdades** | Stock distinto en web y en almacén | Regla de frescura explícita; dueño de datos; no extraer escrituras demasiado pronto |
| **Flags para siempre** | Nadie elimina `stock_new_read_path` | El retiro del flag es parte del incremento, no un “luego” |
| **Congelar el legado** | “No lo tocamos porque vamos a sustituirlo” | El legado sigue en producción: parches de seguridad (Capítulo 9) no esperan |
| **Sobre-extracción** | Cada incremento inventa un servicio | Volver al Capítulo 3: extraer cuando duele el equipo o el fallo, no por simetría |

A negocio se presenta como **opciones con fecha de revisión**, no como Gantt de reescritura. El Capítulo 12 empaqueta esa conversación; aquí cada incremento debe narrar un valor: menos timeouts, menos conciliaciones, menos miedo a publicar un SKU.

## 6. Gobierno de la modernización: decisiones, operación y calidad continua

Sin gobierno aparece un segundo sistema y ninguna retirada. No hace falta un comité: bastan artefactos que ya conoces.

Cada estrategia del apartado 4 merece ADR (Capítulos 1 y 2) con alternativas reales: replatform del conector, strangler de lecturas o reemplazo de ERP. Incluye **deuda aceptada** (frescura de 60 s, dual-run de un trimestre). El ítem “en pago” apunta a una ADR *aceptada*; al retirar el legado, la ADR pasa a *sustituida*. Sin ese cruce no se audita.

Un strangler duplica caminos. Operaciones (Capítulo 10) necesita SLI distintos para legado, facade y módulo nuevo; SLO de checkout que no se esconda en el promedio; **error budget** del piloto (si se quema, el flag vuelve: el mecanismo funciona); runbook de divergencias y pager; trazas con el mismo `traceId` (o un log correlacionable si el SOAP no habla OpenTelemetry). Instrumentar no es un lujo: es la condición del incremento 1.

En el dual-run la superficie crece (Capítulo 9): no dejes escritura SOAP “por si acaso”, no copies extractos sin clasificar, no abras el facade a la SPA, no dejes de rotar secretos porque “se va a apagar”. Identidad, mínimo privilegio y fecha de cierre del camino viejo.

Replatform a un contenedor con probes (Capítulo 6) puede desbloquear el resto. Serverless (Capítulo 7) encaja en sombra o sync, no en el hilo del checkout si el cold start rompe el p95. Gobierno también es **no**: no extraer checkout “porque ya hay facade”, no abrir un frente de micro frontends en paralelo. Frase para producto: “si no pagamos lecturas de stock, el p95 del Capítulo 1 sigue inalcanzable y el error budget del 10 se quema en el 11.11”. El Capítulo 12 la empaqueta.

## 7. Comunicar el plan (puente al Capítulo 12)

El registro y el roadmap no son un Gantt interno. Antes de pedir capacidad, el mismo incremento se cuenta **dos veces** (el Capítulo 12 llama a esto relato dual):

- **Negocio:** qué deja de doler (timeouts de stock, freeze de campaña), qué se recorta si no se paga, fecha de revisión. Nada de “replatform”.
- **Operaciones:** SLI del camino viejo y del nuevo, flag de rollback, dual-run, quién pagina si divergen.

Una diapositiva que mezcla “agilidad” con “PodDisruptionBudget” no convence a nadie. El laboratorio de este capítulo entrega el plan; el del 12 lo empaqueta con C4, ADRs y SLO. Si no puedes narrar el incremento 1 en diez líneas por audiencia, el roadmap aún es una lista de tickets.

## Resumen del capítulo

1. La deuda es **interés que ya pagas**; la metáfora sirve con tipos, evidencia y plan de pago, no como insulto.
2. Hay deuda arquitectónica, de código, de pruebas, de datos, de infraestructura, operativa, de conocimiento y de seguridad; un solo backlog impide priorizar.
3. Medir combina hotspots, *lead time*, incidentes, acoplamiento, bus factor y observabilidad; el registro nombra interés y principal **sin rankear personas**.
4. Evaluar el legado reutiliza el C4 del Capítulo 1: criticidad, integraciones, datos, conocimiento y un criterio de tocar, envolver o dejar.
5. **Strangler fig** intercepta tráfico; **branch by abstraction**, llamadas internas; rehost/replatform pagan plataforma, no modelo.
6. Extraer servicios es consecuencia del Capítulo 3, no el objetivo de este capítulo.
7. El roadmap va por incrementos con criterio de salida; el big-bang concentra datos, operación y negocio en un corte difícil de revertir.
8. Gobierno = ADR + registro + SLO/runbook + seguridad + capacidad. Sin retiro del camino viejo, solo hay más superficie.
9. El plan se comunica en relato dual (negocio y operaciones); el Capítulo 12 empaqueta C4, ADR y SLO.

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

**Objetivo**: convertir el inventario del marketplace B2C (C4 del Capítulo 1) en un plan priorizable: evaluación, estrategia, incrementos, riesgos y deuda.

### Pasos

1. **Vistas** — C4 contexto y contenedores con inventario, API, checkout y un worker. Lista consumidores del contrato de stock.
2. **Evaluación** — Tabla de la sección 3, nota 1–5 y una frase de evidencia por dimensión (no un adjetivo).
3. **Tres ítems de deuda** — Tipos distintos; interés, evidencia, principal, pago, qué no harás. Sin nombres de personas.
4. **Mini-ADR** — Strangler de lecturas, branch by abstraction, replatform, o una combinación. Alternativas y deuda aceptada. Cita el Capítulo 3 si descartas un microservicio ahora.
5. **Cuatro incrementos** — Valor, criterio de salida, SLI/SLO, riesgo y rollback (flag, legado o freeze).
6. **Runbook de dual-run** — Media página: divergencia, quién actúa, traza (Capítulo 10), secreto o cuenta (Capítulo 9).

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

**Contexto**: marketplace B2C; comprador, vendedor, soporte, pasarela; ERP SOAP maestro de existencias.

**Evaluación (extracto)**: criticidad 5; observabilidad 2; conocimiento 2; acoplamiento 5 (SOAP dentro de pedidos). Envolver y extraer lecturas; no sustituir el ERP este año.

**Deuda**: (1) lectura síncrona en checkout — facade + piloto; (2) mapeo SKU en una hoja — diccionario en el facade; (3) usuario SOAP compartido — cuenta de solo lectura.

**Mini-ADR**: strangler de lecturas con `StockPort` y flag por vendedor; frescura 60 s. Se descarta big-bang de ERP y microservicio de checkout (Capítulo 3: un equipo; el dolor es la dependencia). Replatform del conector = incremento 0.

**Incrementos**: (0) contenedor y métricas; (1) facade y SLO; (2) piloto 5 % SKU y sombra; (3) corte de lecturas y retiro del SOAP en ese camino. Reservas siguen en el ERP. **Rollback**: flag off; error budget de checkout como freno.

Sustituye notas y SKU por tu instancia real o un laboratorio equivalente.

## Glosario

| Término | Definición breve |
|---------|------------------|
| **Anti-corruption layer (ACL)** | Adaptador que traduce el modelo del legado al de tu dominio. |
| **Big-bang** | Corte único de sustitución, con migración concentrada. |
| **Branch by abstraction** | Sustituir una implementación detrás de una interfaz en la rama principal. |
| **Bus factor** | Personas que tendrían que faltar para perder el conocimiento crítico. |
| **Deuda técnica** | Atajo o acumulación que genera interés: cambio más lento, más riesgo, más coste. |
| **Dual-run** | Convivencia de camino viejo y nuevo, a veces comparando resultados. |
| **Facade / proxy** | Punto que enruta tráfico hacia legado o sucesor. |
| **Hotspot** | Módulo de cambio frecuente y alta complejidad. |
| **Interés (deuda)** | Coste continuo de no pagar el principal. |
| **Inventario legacy** | Maestro de existencias heredado; restricción típica de este cuaderno. |
| **Principal (deuda)** | Esfuerzo estimado para retirar o reducir un ítem. |
| **Read model** | Vista de consulta, a menudo por eventos o replicación. |
| **Rehost** | Mover de infraestructura sin cambiar el diseño. |
| **Replatform** | Cambiar plataforma (contenedores, base gestionada) con poco cambio de dominio. |
| **Registro de deuda** | Lista viva con tipo, interés, evidencia y plan de pago. |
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
- Capítulo 3 de este cuaderno — cuándo un límite de módulo debe convertirse en servicio; este capítulo no lo sustituye.

**Anterior:** [Capítulo 10](capitulo_10.md) — Observabilidad, confiabilidad y calidad continua

**Siguiente:** [Capítulo 12](capitulo_12.md) — Casos de uso, decisiones y guía práctica de adopción
