---
chapter: 15
part: evolucion
status: complete
---

# Cap. 15: Casos de uso, decisiones y guía práctica de adopción

## Objetivos de aprendizaje

Al terminar este capítulo deberías poder:

- Recorrer el cuaderno como un **mapa de decisiones**: de atributos de calidad y C4 (Capítulo 1) hasta modernización (Capítulo 14), sin tratar cada estilo como un destino obligatorio.
- Aplicar **casos trabajados** de un marketplace B2C —MVP, crecimiento, legado con IA y segundo país— reutilizando ADRs, integración, datos, nube, coste, seguridad y observabilidad ya vistas.
- Completar un **checklist de adopción** que cubre contexto, atributos, estilo, integración, cloud, seguridad y observabilidad.
- Presentar la misma decisión en dos relatos: uno para **negocio** (opciones, riesgo, coste de espera) y otro para **operaciones** (SLO, rollback, dual-run).
- Entregar un **paquete de arquitectura** mínimo (C4, ADRs, SLO, riesgos) sobre un caso propio y cerrar el cuaderno con hábitos de mantenimiento, no con un certificado.
- **Mantener el paquete vivo**: sustituir ADRs, revisar SLOs y deuda, y no tratar el cierre como un certificado.

## 1. Cómo usar este cierre: del mapa al caso

Los catorce capítulos anteriores no son una escalera hacia microservicios con agentes. Son un **vocabulario para elegir y para decir que no**. El Capítulo 1 pidió escenarios y C4; el 2, gobierno; el 3, DDD y límites de dominio; el 4, el espectro monolito / modular / servicios; el 5, eventos; el 6, APIs; el 7, datos y consistencia; el 8 y el 9, plataforma (cloud y serverless); el 10, coste y presupuesto de p95; el 11, IA con límites; el 12, seguridad; el 13, medida; el 14, deuda sin teatro. Este capítulo **ensambla** esas piezas.

El error habitual es copiar el diagrama de una conferencia. El movimiento correcto es el inverso: **partir del contexto** y luego abrir el catálogo. Los casos 1 a 3 son el **mismo** marketplace B2C en tres momentos: las ADR se **sustituyen**, no se acumulan como verdad eterna. El caso 4 abre un segundo país: el paquete se regenera, no se clona.

<!-- figura: Del mapa al caso: tres momentos del marketplace -->
```mermaid
flowchart LR
  mvp[Caso 1 MVP]
  crecimiento[Caso 2 crecimiento]
  legadoIa[Caso 3 legado e IA]
  segundoPais[Caso 4 segundo pais]
  paquete[Paquete C4 ADR SLO riesgos]
  mvp --> paquete
  crecimiento --> paquete
  legadoIa --> paquete
  segundoPais --> paquete
```

El artefacto no es un PowerPoint de principios: es un **paquete** de wiki (C4, tres ADR, SLO, riesgos y deuda). La figura lo resume; el laboratorio lo pide entero.

![Figura 15.1 — Los casos del marketplace alimentan el mismo paquete minimo: vistas C4, ADRs, SLOs y riesgos con rollback.](imagenes/fig12_paquete_arquitectura.svg)

### Qué se reutiliza de cada parte del cuaderno

| Parte | Capítulos | Pregunta que debes poder responder en un caso |
|-------|-----------|-----------------------------------------------|
| Fundamentos | 1–2 | ¿Qué atributos, restricciones y decisiones son caras de revertir? |
| Dominio e integración | 3–6 | ¿Qué límites de dominio? ¿Un despliegue o varios? ¿Síncrono, eventos, qué contrato? |
| Datos y plataforma | 7–10 | ¿Quién escribe y con qué frescura? ¿Dónde corre? ¿Qué p95 y qué factura? |
| IA, seguridad, calidad | 11–13 | ¿El modelo toca el hilo de compra? ¿Quién autentica? ¿Cómo se ve el fallo? |
| Evolución | 14–15 | ¿Qué se envuelve, qué se extrae, qué se presenta a negocio y a ops? |

Si una decisión no señala un escenario de calidad (Capítulo 1) y una consecuencia operativa (Capítulo 13), es una preferencia estética.

Quien ya hizo los laboratorios anteriores puede reutilizarlos: el C4 y la mini-ADR del Capítulo 1 son el caso 1; los límites del Capítulo 3 y el dolor de acoplamiento del 4 disparan el caso 2; el inventario evaluado en el 14 desbloquea el caso 3; la región, el IVA y la residencia de datos del caso 4 reabren los capítulos 7, 10 y 12. No hace falta un sistema nuevo: hace falta **actualizar el paquete** cuando cambia el momento.

## 2. Caso 1: MVP de marketplace como monolito modular

**Situación.** Cinco personas, un trimestre, marketplace B2C: catálogo de vendedores invitados, carrito, checkout con pasarela, cuentas. El inventario del operador (Capítulo 1) no se sustituye. Comisión y devoluciones aún se exploran.

**Fuerzas.** Time-to-market, un equipo, legado, nube pequeña, sin guardia 24/7. Mandan **cambiabilidad**, **seguridad básica de pagos** y un checkout predecible en el happy path — no “escala infinita”.

### Estilo y estructura (Capítulos 1, 3 y 4)

**Monolito modular**: API, SPA, PostgreSQL, worker de correos. Módulos `catalog`, `checkout`, `identity`, `stock` (puerto al legado). El Capítulo 4 dice cuándo extraer un servicio; aquí **no duele**: un pipeline, un pager, un modelo que aún se mueve. YAGNI (Capítulo 1): un *outbox* local basta, no un bus.

<!-- figura: C4 del marketplace en el cierre -->
```mermaid
flowchart LR
  comprador[Comprador]
  vendedor[Vendedor]
  spa[SPA Web]
  api[API modular]
  db[(PostgreSQL)]
  worker[Worker notificaciones]
  pasarela[Pasarela de pago]
  legado[(Inventario legado)]
  comprador --> spa --> api
  vendedor --> spa
  api --> db
  api --> worker
  api --> pasarela
  api --> legado
```

SOLID en los puertos de stock y pagos, no en una jungla de factorías. El C4 de contexto es el del laboratorio del Capítulo 1; los contenedores añaden el worker que el checkout no debe bloquear.

### Integración, plataforma, seguridad y medida

Pasarela síncrona con idempotencia (Capítulo 6). Stock en checkout y caché de listados con frescura de un minuto (mini-ADR del Capítulo 1). Si el cobro entra y el legado falla: soporte y un job de compensación, no una saga heroica (Capítulo 5).

Contenedores gestionados o dos máquinas bien respaldadas bastan (Capítulos 8 y 9). Kubernetes es exceso si nadie opera el plano de control. Serverless en el worker de correo, no en el checkout si el cold start rompe el p95 (Capítulo 10). Un pipeline que prueba y despliega el monolito es la plataforma; una malla no. Los datos del MVP caben en un PostgreSQL con dueños por módulo (Capítulo 7).

AuthN de compradores, secretos de pasarela fuera del repo, SPA sin acceso al legado (Capítulo 12). Logs, SLO grosero de checkout y runbook de “la pasarela no responde”, más el circuit breaker del Capítulo 1. El *error budget* sofisticado puede esperar (Capítulo 13).

### Decisiones que se registran (Capítulo 2) y deuda que se acepta (Capítulo 14)

| ADR | Decisión | Alternativa descartada | Deuda aceptada |
|-----|----------|------------------------|----------------|
| ADR-01 | Monolito modular, un despliegue | Microservicios por módulo | Acoplamiento de release; se revisa si hay segundo equipo |
| ADR-02 | PostgreSQL único con esquemas por módulo | Base por contexto desde el día uno | Riesgo de atajos JOIN entre módulos |
| ADR-03 | Stock vía `StockPort` al legado | Reescribir inventario | Interés de latencia y de conocimiento del SOAP |

Éxito = **lanzar** con ADR. Fracaso = módulos “listos para extraer” sin escenario de calidad del checkout.

## 3. Caso 2: marketplace en crecimiento (extracción selectiva)

**Situación.** Dieciocho meses después hay tres equipos (catálogo, pedidos, crecimiento). Una promoción de portada tarda semanas porque comparte pipeline y base con el checkout. El inventario sigue. Aparecen filtros pesados y vendedores más autónomos.

**Fuerzas.** Dolor de **acoplamiento de equipos y de despliegue** (Capítulo 4), picos de lectura e integración que ya no cabe en un CSV. No es el lema “ya tocan microservicios”: catálogo no puede publicar sin el freeze de pagos.

Se extrae lo que cambia por **otra razón** y tiene contrato estable: lecturas de catálogo (índice, caché, evento `ProductPublished`, Capítulo 5); un **gateway** o BFF (Capítulo 6) para vendedores; el worker si aún comparte CPU con el cobro. No se extrae checkout “por simetría” ni se parten cinco bases el mismo trimestre (Capítulos 4, 7 y 14). El strangler cubre **listado y búsqueda**, no la reserva.

<!-- figura: Extracción selectiva en crecimiento -->
```mermaid
sequenceDiagram
  autonumber
  participant Spa as SPA
  participant Gw as API gateway
  participant Cat as Catalogo lecturas
  participant Mono as Monolito pedidos
  participant Bus as Bus de eventos
  rect rgb(214, 228, 240)
    Note over Spa,Cat: lecturas extraidas
    Spa->>Gw: GET listado
    activate Gw
    Gw->>Cat: busqueda
    activate Cat
    Cat-->>Gw: resultados
    deactivate Cat
    Gw-->>Spa: listado
    deactivate Gw
  end
  rect rgb(232, 238, 244)
    Note over Spa,Bus: checkout en el monolito
    Spa->>Gw: POST checkout
    activate Gw
    Gw->>Mono: crear pedido
    activate Mono
    Mono->>Bus: OrderPlaced
    Bus-->>Cat: invalidar cache
    Mono-->>Gw: 201
    deactivate Mono
    Gw-->>Spa: pedido creado
    deactivate Gw
  end
```

Eventos *at-least once* e idempotencia en catálogo. Consistencia eventual en el listado (caché del Capítulo 1). Checkout sigue síncrono; una saga pedido-stock-pago solo si negocio acepta estados visibles.

Catálogo escala distinto (Capítulo 8); CDN (Capítulo 9) para assets y listados cacheables. Identidad de servicio (Capítulo 12): el gateway no convierte el token de comprador en admin del índice. SLO **separados** (Capítulo 13): el listado puede degradarse sin tumbar el cobro.

El registro del Capítulo 14 gana dual-run, flags y JOIN prohibidos. Cada extracción lleva ADR con retiro del camino viejo. Un `ProductPublished` sin esquema (Capítulo 6) es deuda de integración, no un detalle de Kafka.

Producto: “catálogo publica en el día y checkout no hereda sus incidentes”. Operaciones: “dos SLO, DLQ, rollback al monolito”.

## 4. Caso 3: legado más IA (inventario, búsqueda y soporte)

**Situación.** El strangler de lecturas del Capítulo 14 está en marcha. Soporte se ahoga en políticas, stock y correo de vendedores. Producto pide asistente y búsqueda “inteligente”. Alguien quiere un LLM en el checkout.

**Fuerzas.** El inventario es **restricción**. Hay PII en soporte. La calidad del modelo incluye alucinación, no solo latencia. El Capítulo 11 trata la IA como contenedor con contratos, no como magia.

### Dónde sí (y dónde no)

| Flujo | IA | Motivo |
|-------|----|--------|
| Búsqueda semántica de catálogo | Sí, fuera del cobro | Mejora descubrimiento; se puede degradar a índice clásico |
| Asistente de soporte con RAG sobre políticas e historial permitido | Sí, con citas y humano en el bucle | Reduce cola; no ejecuta devoluciones solo |
| Recomendación asíncrona | Opcional | Worker; no bloquea p95 |
| Checkout, precio, reserva de stock | No | Atributos de corrección y de auditoría; el legado no es un prompt |

El inventario es **fuente de hechos**. El read model del Capítulo 14 alimenta disponibilidad; el LLM no declara stock. Si el asistente dice “hay 3 unidades”, lee `StockPort`, no un párrafo generado.

Contenedores nuevos (Capítulos 8, 9 y 11): **retrieval** (políticas, FAQ, tickets clasificados), **orquestador** con herramientas `getOrder`, `getStock`, `searchPolicy`, y trazas de conversación. El orquestador llama APIs; no abre SQL al monolito. El agente usa el rol de soporte, no un superusuario. Escrituras, denylist hasta que haya aprobación. Observabilidad (Capítulo 13): documento citado, escalado a humano, SLO de “respuesta con cita”. Seguridad (Capítulo 12): clasificar antes de indexar; enmascarar PII; contrato si hay modelo externo. Regla de adopción: **herramientas estrechas, hechos por API, humano para efectos de negocio**.

El caso **depende** del Capítulo 14: sin facade, el asistente inventa stock o se acopla al SOAP. Sin SLO, no se distingue fallo de modelo y fallo de legado.

- *Contexto*: cola de soporte, legado opaco, presión por “poner IA”.
- *Decisión*: RAG de políticas y herramientas de lectura; búsqueda semántica; nada de LLM en checkout.
- *Alternativas*: chatbot genérico; agente con permiso de reembolso.
- *Consecuencias*: corpus sucio (deuda de datos); error budget de calidad de respuesta; el inventario sigue maestro.

Deuda nueva: corpus sin dueño, prompts en un wiki, tokens sin presupuesto, pausar el strangler “porque ahora hay IA”. El Capítulo 2 debe impedir que el hype cancele el retiro del SOAP.

<!-- figura: IA de soporte al lado del cobro -->
```mermaid
flowchart LR
  comprador[Comprador]
  spa[SPA]
  orch[Orquestador soporte]
  ret[Retriever politicas]
  stock[StockPort / facade]
  pedidos[API pedidos]
  cms[(CMS politicas)]
  hitl[HITL]
  comprador --> spa --> orch
  orch --> ret --> cms
  orch --> stock
  orch --> pedidos
  orch --> hitl
```

**ADR-04 (IA de soporte, extracto).** *Contexto*: cola de “¿dónde está mi pedido?” y presión por un LLM en checkout. *Decisión*: RAG de políticas + herramientas de **lectura** (`getOrder`, `StockPort`); búsqueda semántica de catálogo fuera del cobro; nada de LLM en precio ni reserva. *Alternativas*: chatbot genérico del proveedor; agente con `executeRefund`. *Consecuencias*: el facade del Capítulo 14 es prerrequisito; SLO de “respuesta con cita”; corpus con dueño. *Estado*: aceptada. Sustituye a cualquier “demo de checkout inteligente”.

## 5. Caso 4: segundo país (latencia, IVA y datos)

**Situación.** El marketplace opera en un país. Dirección pide abrir un segundo en un trimestre: catálogo local, checkout en moneda local, vendedores locales. El inventario del primer país no es el del segundo. Hay pasarela distinta o la misma con entidad legal distinta. Producto quiere “la misma SPA con un flag de idioma”.

**Fuerzas.** Tres atributos mandan a la vez. **Latencia:** el p95 de checkout de 800 ms (Capítulos 10 y 13) no se sostiene si el segundo país habla con la región del primero. **IVA y precio:** el total no es un campo; es una regla de dominio (Capítulo 3) con dueño. **Datos:** residencia, retención y transferencias (Capítulo 12) pueden impedir que el pedido del segundo país viva en la base del primero. El coste (Capítulo 10) deja de ser “un clúster”: hay CDN, réplicas y a veces una segunda región.

No se clona el monolito “y ya”. Tampoco se parte en microservicios por país el día uno (Capítulo 4). El recorte habitual: **catálogo y checkout locales** (o un despliegue por región con el mismo artefacto), identidad que no mezcle sesiones, y un plano de control mínimo (catálogo maestro de vendedores globales si existen). El ERP de cada país, si lo hay, sigue siendo sistema externo (Capítulo 14).

<!-- figura: Segundo país: borde, IVA y datos -->
```mermaid
flowchart LR
  comprador[Comprador pais B]
  spa[SPA]
  borde[CDN y borde]
  apiB[API region B]
  dbB[(Datos region B)]
  payB[Pasarela pais B]
  iva[Motor IVA]
  comprador --> spa --> borde --> apiB
  apiB --> dbB
  apiB --> payB
  apiB --> iva
```

**Latencia.** El presupuesto de diseño del Capítulo 10 se reescribe por región: RTT del comprador al borde, API local, pasarela local. Un checkout que cruza el océano para leer stock ya nace fuera de SLO. El SLO del Capítulo 13 se pacta **por país**: un 99,5 % global puede esconder un segundo país al 97 %.

**IVA.** El motor de impuestos es un puerto, no un `if (country)` en el checkout. Precio mostrado, precio cobrado y factura usan el mismo cálculo. Un cambio de tipo no se despliega como hotfix de SPA. Contract test (Capítulo 6) entre checkout y el motor: país, categoría, importe neto, impuesto, total.

**Datos.** Dueño de escritura por región (Capítulo 7). El pedido del país B no se replica al primario del país A “para el informe”. Analítica, si existe, sale por un pipeline clasificado, no por un JOIN transfronterizo. Restore y RPO se ensayan en la región B. PII de envío no viaja en eventos globales.

| ADR | Decisión | Alternativa descartada | Deuda aceptada |
|-----|----------|------------------------|----------------|
| ADR-05 | Despliegue por región; mismo artefacto; datos locales | Un solo primario en el país A | Operar dos restores; catálogo global eventual |
| ADR-06 | `TaxPort` con motor por país | IVA en la SPA | Un motor más que versionar |
| ADR-07 | SLO y error budget por país | Un SLO mundial | Más tableros; el caso 2 ya separaba listado y cobro |

*Negocio:* “El segundo país cobra en local, con IVA local, sin heredar la latencia del primero. No prometemos el mismo día de lanzamiento si la residencia de datos no está cerrada.” *Operaciones:* “Región B, pasarela B, SLO B, rollback al modo ‘país cerrado’, sin réplica síncrona transoceánica del checkout.”

El caso 4 no sustituye al 2: si el primer país aún no extrae lecturas, abrir el segundo multiplica el acoplamiento. El paquete se llena otra vez: C4 con dos regiones, ADR-05 a 07, SLO por país, riesgos de IVA y de transferencia de datos.

**Identidad y sesión.** Un comprador del país B no hereda la cookie del país A. El token lleva `country` y `currency`; el checkout rechaza un carrito armado en otra moneda. Soporte del país B no lee pedidos del país A salvo un rol explícito y auditado (Capítulo 12). El catálogo de un vendedor global puede publicarse en ambos países; el precio y el IVA no se copian: se recalculan.

**Catálogo y stock.** Si el vendedor opera en un solo país, el inventario es local. Si opera en ambos, el Capítulo 7 pide dueño por almacén: no hay un `stock` mundial que el checkout de B decremente en la base de A. La frescura del listado puede ser eventual; la reserva del último artículo, no. El strangler del Capítulo 14, si el ERP es local, se ejecuta por país: el 5 % de SKU del país B no espera a que el país A retire su SOAP.

**Coste y plataforma.** El Capítulo 10 obliga a un techo por pedido **en moneda local**. CDN y borde (Capítulo 9) acercan la SPA; no acercan un checkout que sigue yendo al primario lejano. Serverless en el worker de correo del país B es razonable; FaaS en el clic de pagar, no, si el cold start come el p95. Dos regiones duplican idle: el paquete nombra qué se apaga fuera de campaña en cada país.

**Checklist propio del caso 4.** Región y residencia escritas. Pasarela y entidad legal. `TaxPort` con contract test. SLO y error budget por país. Restore ensayado en B. Rollback: “país B cerrado”, no “apagar el marketplace entero”. Relato dual: negocio oye IVA, plazo y recorte de catálogo global; operaciones oye RTT, restore y pager por región.

**Riesgos típicos.** Precio con IVA del país A cobrado en B. Pedido de B en la base de A “hasta que montemos la región”. SLO mundial que esconde el 97 % de B. Informe que hace JOIN transfronterizo. Flag de idioma como única diferencia. Pasarela de A cobrando en la cuenta de B. Cada uno es un ítem de ADR o de checklist, no un comentario en el chat.

El caso 4 es breve a propósito: no reescribe los casos 1 a 3. Obliga a regenerar el paquete cuando cambia la restricción. Un C4 con una sola región, después de abrir B, miente igual que un C4 sin legado. El laboratorio puede elegir este momento: el paquete entonces incluye dos C4 de contexto o un contexto con dos países, ADR-05 a 07 y SLO separados. Sin esos artefactos, “internacionalizar” es un flag de idioma.

## 6. Checklist de adopción

Filtro **antes** de comprar tecnología. No es una auditoría ISO. Marca “hecho” solo con artefacto (diagrama, ADR, SLO), no con consenso oral.

### Contexto y atributos (Capítulos 1 y 2)

- [ ] Hay C4 de contexto con actores reales (comprador, vendedor, soporte, pasarela, legado).
- [ ] Hay C4 de contenedores con responsabilidades de una frase.
- [ ] Hay al menos tres **escenarios de calidad** con medida (no “debe ser escalable”).
- [ ] Las **restricciones** están escritas (región, ERP maestro, presupuesto, equipo).
- [ ] Las decisiones caras tienen ADR o mini-ADR con alternativa descartada.

### Dominio, estilo y módulos (Capítulos 3, 4, 5 y 14)

- [ ] Los límites de dominio (Capítulo 3) están nombrados antes de discutir el despliegue.
- [ ] El estilo (monolito modular, servicios selectivos, eventos) se justifica por dolor y por equipos, no por moda.
- [ ] Si hay eventos, hay dueño de esquema, idempotencia y una historia de consistencia eventual que negocio entiende.
- [ ] Si hay legado, hay estrategia (envolver, extraer lecturas, retener) y un incremento de retiro.
- [ ] No se ha copiado un despiece de microservicios “por si acaso”.

### Integración (Capítulo 6)

- [ ] Contratos públicos versionados; la SPA no habla con sistemas internos.
- [ ] Idempotencia en cobros, reservas y consumidores de eventos.
- [ ] Política de errores: timeouts, circuit breaker, qué ve el usuario.

### Datos y plataforma (Capítulos 7, 8, 9 y 10)

- [ ] Cada almacén tiene dueño de escritura; caché e índice no son sistema de registro.
- [ ] Se opera lo que se despliega: probes, backups, límites de coste.
- [ ] Kubernetes, serverless o edge aparecen donde aportan un atributo, no como identidad del equipo.
- [ ] El p95 de checkout está partido por tramos; hay techo de coste por pedido.
- [ ] Secretos, redes y ambientes (dev/stage/prod) no son un solo cluster “para ir rápido”.
- [ ] Si hay segundo país, hay región, IVA y residencia de datos escritos, no un flag de idioma.

### Seguridad (Capítulo 12)

- [ ] Identidad de usuario y de servicio; mínimo privilegio hacia el legado y hacia la pasarela.
- [ ] Datos clasificados si hay IA, analítica o soporte.
- [ ] Dependencias y parches del camino viejo no se congelan “porque se va a apagar”.

### Observabilidad y calidad continua (Capítulo 13)

- [ ] SLI/SLO de los flujos que el negocio nombra (checkout, búsqueda, stock).
- [ ] Trazas entre gateway, monolito, workers y facade.
- [ ] Error budget o al menos un criterio de rollback ligado a incidente.
- [ ] Contract tests en los puntos que el strangler o el BFF van a mover.

### Cómo usarlo en la práctica

Sin contexto y atributos, no pases a estilo. Sin SLO, no extraigas: no sabrás si mejoró. Sin seguridad en el dual-run, el incremento está incompleto. El checklist es un **orden**, no un póster.

## 7. Cómo presentar una decisión a negocio y a operaciones

La misma ADR tiene dos audiencias. Mezclarlas en una diapositiva de “arquitectura moderna” aburre a producto y asusta a ops. El Capítulo 2 pide trade-offs; aquí se **empaquetan**.

**Negocio (diez minutos):** (1) contexto en una frase — “el checkout hereda cada caída del SOAP”; (2) atributo y medida del Capítulo 1; (3) tres opciones, no una recomendación disfrazada (no hacer nada / strangler / reemplazar ERP); (4) coste de espera frente a coste de hacer (interés del Capítulo 14); (5) qué no harán (microservicios de checkout, LLM en el carrito, big-bang); (6) pedido concreto de capacidad, fecha de revisión y éxito narrable. Traduce acrónimos una vez. Pide un **incremento con salida visible**, no “un trimestre de refactor”.

**Operaciones (diez minutos):** (1) C4 de contenedores — qué nace, qué puerto, qué muere; (2) SLI/SLO y error budget (Capítulo 13); (3) rollback (flag, DNS, gateway; si no hay, es big-bang); (4) dual-run (divergencias, duración, coste); (5) secretos e identidades (Capítulo 12); (6) runbook y bus factor a las 3:00.

<!-- figura: Presentar la decisión a negocio y a operaciones -->
```mermaid
sequenceDiagram
  autonumber
  participant Prod as Producto
  participant Arq as Arquitectura
  participant Ops as Operaciones
  Prod->>Arq: objetivo y fecha de campana
  activate Arq
  Arq->>Prod: tres opciones y coste de espera
  Prod-->>Arq: se elige strangler de lecturas
  Arq->>Ops: C4 SLO rollback dual-run
  activate Ops
  Ops-->>Arq: condiciones de error budget
  deactivate Ops
  Arq->>Prod: incremento con criterio de salida
  deactivate Arq
```

La ADR se firma cuando **ambas** audiencias han oído su relato. Si solo negocio dice sí, ops lo descubre en el incidente. Si solo ops dice sí, producto cancela el presupuesto.

*Negocio:* “Listado desde un modelo propio para un 5 % de SKU. El catálogo aguanta aunque el ERP bostece. Hasta 60 s de retraso. No tocamos el cobro. Un tercio de un equipo un trimestre. Si no, la campaña sigue atada al SOAP.”

*Operaciones:* “Facade por flag. SLO de listado separado. Divergencia < 0,5 % en sombra dos semanas. Flag off. Cuenta SOAP de solo lectura. Mismo `traceId`. El ERP no se apaga.”

Es la ADR-03 del caso 1 evolucionada. El cuaderno cabe en esos párrafos si existen los capítulos 1, 2, 13 y 14.

## 8. Cierre del cuaderno: hábitos, no un final

Este cuadernillo termina aquí a propósito: sin un “siguiente capítulo” de moda. La arquitectura que importa **sigue siendo discutible** cuando cambien dueño, tráfico o regulación.

Hábitos: escenarios y restricciones antes que herramientas (Capítulo 1); alternativa descartada (Capítulo 2); límites de dominio antes que el recorte de despliegue (Capítulos 3 y 4); nombrar la consistencia que negocio acepta (Capítulos 5 y 7); operar lo que se dibuja (Capítulos 8, 9 y 13); tratar el p95 y la factura como diseño (Capítulo 10); IA al lado de los hechos, no encima del dinero (Capítulo 11); no congelar parches por una reescritura futura (Capítulos 12 y 14); pagar deuda con incrementos que se **retiran** (Capítulo 14); contar la decisión a quien paga el interés y a quien carga el pager.

El paquete del laboratorio no se guarda como diploma: se regenera cuando cambia el contexto. Un C4 muerto miente más que no tener diagrama. Una ADR que ya no se cumple pasa a *sustituida*. Un SLO que nadie mira es un adorno.

No has “adoptado una arquitectura”. Has adoptado un **modo de decidir** —sobre el marketplace o sobre el caso del laboratorio— con evidencia, recortes y respeto por el legado. El resto es producción, incidentes y borrar el camino viejo cuando el nuevo sea aburrido.

## 9. Errores frecuentes al cerrar el paquete

El cierre de este cuaderno de **15 capítulos** falla de formas reconocibles: un póster de principios, un C4 que ya no coincide con producción, una ADR que nadie sustituye, o un relato único que mezcla conversión y pager. El mapa no cambia: fundamentos (1–2), dominio e integración (3–6), datos y plataforma (7–10), IA, seguridad y calidad (11–13), evolución (14–15). Esta sección recoge seis errores al empaquetar un caso de adopción. Cada fila nombra el síntoma, la causa y la corrección. El anti-ejemplo C (PowerPoint de principios) es el retrato conjunto.

| Error | Síntoma | Causa de diseño | Corrección |
|-------|---------|-----------------|------------|
| Paquete = diapositivas de eslóganes | “Cloud-native, API first, IA responsable”; cero C4, ADR o SLO | Se confundió vocabulario con artefacto | C4, tres ADR, SLO, riesgos y checklist con hecho/faltante |
| C4 muerto tras el caso 2 o el 4 | El dibujo muestra un monolito; producción ya extrajo lecturas o abrió país B | El diagrama se guardó como diploma | Regenerar contexto y contenedores cuando cambia el momento |
| ADR acumuladas como verdad eterna | El caso 2 extrae catálogo y ADR-01 sigue diciendo “un solo despliegue” sin nota | No hay estado *sustituida* | La ADR nueva sustituye; la vieja queda como historia |
| Checklist todo en verde | “El equipo está de acuerdo”; no hay diagrama detrás | Se marcó consenso oral | Cada casilla exige artefacto; faltante aceptable si está escrito |
| Relato único a negocio y a ops | Producto oye PodDisruptionBudget; ops oye conversión | Se mezclaron las dos audiencias de la sección 7 | Relato dual: opciones y coste de espera; SLO, rollback, dual-run |
| LLM o segundo país como flag | “Checkout inteligente” o “misma SPA con idioma” | Se saltó el mapa: 11–13 y 7–10 / 12 | Caso 3: hechos por `StockPort`; caso 4: región, IVA, residencia, SLO por país |

<!-- figura: Paquete mínimo: C4, ADR y SLO -->
```mermaid
flowchart TD
  momento[Momento del caso]
  ccuatro[C4 contexto y contenedores]
  adrs[Tres ADR con alternativa]
  slos[SLO y rollback]
  relato[Relato dual]
  checklist[Checklist hecho o faltante]
  momento --> ccuatro --> adrs --> slos --> relato --> checklist
```

El diagrama es el orden del paquete, no un estilo. Sin momento (MVP, crecimiento, legado+IA, segundo país) el C4 no sabe qué restricción dibujar. Sin SLO, extraer o abrir país B no se puede operar. El checklist cierra: marca hecho solo con artefacto.

> **Detén y diseña.** Elige **un** error de la tabla sobre tu caso (o sobre el marketplace en el caso 2 o 4). Escribe qué artefacto faltaría el lunes de campaña y qué frase oiría negocio frente a la que oiría operaciones.

### Guardar el paquete como diploma

El laboratorio final pide un directorio o una wiki. El error es tratar esa entrega como certificado: se imprime, se archiva, y seis meses después el C4 miente. El caso 1 era monolito modular. El caso 2 extrajo lecturas de catálogo. Si el contexto sigue mostrando un solo contenedor de API y el listado ya vive en otro servicio, operaciones pagina un mapa falso. El caso 4 es más duro: un C4 con una sola región, después de abrir el país B, oculta residencia, pasarela local y SLO por país.

La corrección es hábito, no herramienta nueva. Cuando cambia dueño, tráfico o regulación, se regenera el paquete. Una ADR que ya no se cumple pasa a *sustituida*. Un SLO que nadie mira es un adorno. El mapa de 15 capítulos sirve para saber **qué reabrir**: un segundo país reabre datos (7), coste (10) y cumplimiento (12); un asistente de soporte reabre IA (11), identidad (12) y el strangler (14). No hace falta un capítulo 16.

### Checklist en verde y relato único

Marcar el checklist de la sección 6 todo en verde “porque hay acuerdo” vacía el filtro. Sin C4 no hay contexto (Capítulo 1). Sin ADR no hay alternativa descartada (Capítulo 2). Sin SLO no hay medida (Capítulo 13) ni presupuesto de p95 (Capítulo 10). Un faltante escrito —“PII de talleres en logs: pendiente”— es más honesto que un verde de cortesía. El ejemplo A de recambios ya lo muestra: dual-run de stock hecho; PII en logs faltante.

El relato único es el otro cierre falso. Negocio necesita opciones, coste de espera y recortes (“no tocamos el cobro; un tercio de equipo un trimestre”). Operaciones necesita C4, SLO, flag de rollback, dual-run y secretos. La ADR se firma cuando **ambas** audiencias han oído su párrafo. Si solo negocio dice sí, ops lo descubre en el incidente. Si solo ops dice sí, producto cancela el presupuesto. El Capítulo 14 ya pidió diez líneas por audiencia; este capítulo exige que esas líneas existan en el paquete, no en el chat.

### Saltar el mapa: IA en el cobro o país B como idioma

Dos atajos reaparecen al adoptar. El primero: meter un LLM en checkout porque el caso 3 “ya habla de IA”. El mapa 11–13 lo impide: el modelo es un contenedor con contratos; el hecho de stock vive en `StockPort`; el cobro no espera al generador. El segundo: abrir el segundo país con un flag de idioma. El mapa 7–10 y 12 lo impide: dueño de escritura por región, `TaxPort`, residencia, restore ensayado en B, SLO que no promedie un 99,5 % mundial con un 97 % local.

La corrección es regenerar el paquete, no clonar el del país A. ADR-05 a 07 del caso 4 existen para eso. El rollback es “país B cerrado”, no “apagar el marketplace entero”. Si el primer país aún no extrae lecturas, abrir el segundo multiplica el acoplamiento: el caso 4 no sustituye al 2. Un PowerPoint que promete “internacionalizar y agentes” sin C4 de dos regiones ni SLO por país no es un paquete de este cuaderno.

Estos seis errores cierran el laboratorio igual que el checklist: artefacto, estado de ADR, relato dual y mapa de 15 capítulos. El paquete no certifica una arquitectura. Deja una conversación que se puede reabrir cuando el contexto cambie.

## Resumen del capítulo

1. El cuaderno se usa como mapa de preguntas, no como receta que termina en un estilo de moda.
2. El **caso 1 (MVP)** prioriza monolito modular, puertos hacia legado y pasarela, observabilidad básica y deuda explícita de stock.
3. El **caso 2 (crecimiento)** extrae lecturas y contratos de vendedores, introduce eventos e identidad entre contenedores, y protege el SLO de checkout.
4. El **caso 3 (legado + IA)** coloca RAG y búsqueda semántica fuera del cobro, usa el `StockPort` como hecho, y no deja que el hype cancele el strangler.
5. El **caso 4 (segundo país)** reabre latencia, IVA y residencia de datos; el SLO y el restore se pactan por región, no con un flag de idioma.
6. El **checklist** ordena contexto, atributos, dominio, estilo, integración, datos, plataforma, seguridad y observabilidad; cada marca exige artefacto.
7. Negocio oye opciones, coste de espera y recortes; operaciones oye SLO, rollback, dual-run y secretos. La ADR vale cuando ambos relatos existen.
8. El cierre del cuaderno es un hábito de mantenimiento: vistas vivas, decisiones sustituibles, incrementos con retiro.
9. El laboratorio final pide el paquete completo sobre un caso propio, reutilizando los ejemplos como plantilla, no como copiar-y-pegar.

## Preguntas de repaso

1. ¿Por qué los casos 1 a 3 son el mismo marketplace en el tiempo y no tres empresas distintas? ¿Qué implica eso para las ADR? ¿Qué añade el caso 4?
2. En el caso 1, ¿qué principio del Capítulo 1 justifica no introducir un bus de eventos el día uno?
3. Nombra dos señales del caso 2 que justifican extraer catálogo y una que **no** justificaría extraer checkout. Apóyate en el Capítulo 4.
4. ¿Qué consistencia acepta el listado en el caso 2 y en qué capítulo apareció por primera vez esa idea?
5. En el caso 3, ¿por qué el LLM no debe declarar existencias aunque “suene” convincente?
6. Recorre el checklist: si no hay SLO, ¿qué decisión de estilo deberías posponer y por qué (Capítulo 13)?
7. Escribe el párrafo de negocio y el de operaciones para una decisión de introducir un API gateway (Capítulo 6).
8. ¿Qué ítem del Capítulo 14 se vuelve más urgente cuando aparece un asistente de soporte que cita stock?
9. Una dirección pide “arquitectura cloud-native y agentes” en el MVP. ¿Cómo usas los casos 1 y 3 para recortar el pedido sin decir solo “no”?
10. ¿Qué significa que una ADR pase a estado *sustituida* en el cierre de este cuaderno? Pon un ejemplo que cruce los casos 1 y 2.
11. En el caso 4, ¿por qué un SLO mundial de checkout puede ocultar el fracaso del segundo país? Relaciónalo con los Capítulos 10 y 13.
12. Un PowerPoint de “principios cloud-native” sin C4, ADR ni SLO: ¿qué ítems del checklist de la sección 6 quedan en rojo y por qué no es un paquete?

## Laboratorio práctico: paquete de arquitectura para un caso propio

**Objetivo**: el paquete mínimo de una conversación real: vistas, decisiones, medida, riesgos y relato dual. Trabajo, proyecto académico o variante de los casos (cambia el dominio).

### Pasos

1. **Momento** — MVP, crecimiento, legado+IA, segundo país o híbrido. Cinco líneas: equipo, restricción, atributo que manda, legado, fecha de presión.
2. **C4** — Niveles 1 y 2. El contexto no muestra bases internas. Si hay IA, el modelo es un contenedor (`consulta`, `no ejecuta cobro`).
3. **Tres escenarios** — Plantilla del Capítulo 1. Al menos uno de latencia o disponibilidad y uno de seguridad o datos.
4. **Tres ADR** — Estilo; integración; plataforma, seguridad o IA. Alternativa y deuda. Si hay legado, una es la estrategia del Capítulo 14.
5. **SLO** — 2–4 SLI/SLO, rollback si cambia el tráfico, runbook de media página.
6. **Riesgos** — Cinco ítems (técnico, operativo, conocimiento). Uno de dual-run o PII si hay IA. Cruza dos con el checklist de la sección 6.
7. **Relato dual** — Un párrafo a negocio y uno a operaciones sobre **la misma** decisión (sección 7).

### Criterios de autoevaluación

- [ ] El caso propio no es un inventario genérico de tecnologías; se entiende qué producto es.
- [ ] C4 contexto y contenedores no se contradicen (el legado aparece fuera o como sistema, no como tabla escondida).
- [ ] Cada ADR descarta algo concreto que el equipo podría haber querido (microservicios, LLM en el hilo de compra, big-bang, Kubernetes “porque sí”).
- [ ] Los SLO se pueden explicar a operaciones sin el resto del documento.
- [ ] El rollback existe para el incremento que mueve tráfico.
- [ ] El párrafo de negocio no menciona herramientas de moda; el de operaciones no promete un beneficio de conversión.
- [ ] El checklist de la sección 6 está anexado con hecho/faltante, no todo en verde por cortesía.

Entrega sugerida: un directorio `imagenes/lab12-paquete/` con `c4.md`, `adr.md`, `slo.md`, `riesgos.md` y `relato.md`, o una sola entrada de wiki con esas secciones. Diagramas Mermaid como en este capítulo.

### Ejemplo A — Marketplace de recambios (referencia breve)

**Caso propio elegido**: crecimiento de un marketplace de recambios (variante del caso 2), un equipo de catálogo nuevo, ERP de almacén intocable.

**C4**: compradores, talleres (vendedores), ERP, pasarela; contenedores SPA, gateway, API de pedidos (monolito), servicio de lecturas de catálogo, worker, PostgreSQL, índice de búsqueda.

**Escenarios**: p95 de búsqueda < 400 ms en promoción; checkout error rate < 0,2 %; alta de un SKU de vendedor en menos de 24 h.

**ADR-01**: extraer lecturas de catálogo, no pedidos. **ADR-02**: eventos `ProductPublished` con consumidor idempotente. **ADR-03**: strangler de disponibilidad leída del ERP (Capítulo 14), frescura 60 s. Descartado: agente de IA en el configurador de recambios hasta tener `StockPort` estable (caso 3).

**SLO**: búsqueda y checkout separados; rollback del gateway al monolito; sombra de stock dos semanas.

**Riesgos**: esquema de evento sin dueño; JOIN residual; bus factor del ERP; flag eterno; PII de talleres en logs.

**Relato negocio**: “Catálogo publica sin freeze de cobros; el listado aguanta el pico.” **Relato ops**: “Dos SLO, DLQ, flag off, cuenta de lectura al ERP.”

Sustituye recambios por tu dominio; no dejes el ERP como “sistema X” sin decir qué restringe.

El checklist de este ejemplo, en extracto: C4 hecho; tres escenarios hechos; ADR-01 a 03 hechas; SLO hechos; dual-run de stock hecho; PII de talleres en logs **faltante**. El paquete no se marca todo en verde.

### Ejemplo B — Salud y telemedicina (paquete completo)

**Momento.** Crecimiento de una red de clínicas: agenda presencial más **teleconsulta**. Dos equipos (agenda y clínico). Un HIS legado guarda la historia. Hay presión por abrir vídeo en seis semanas. Atributo que manda: **disponibilidad de la cita y confidencialidad** de la historia, no “poner IA en el diagnóstico”.

**C4 contexto.** Paciente, médico, recepción, HIS legado, pasarela de copago, proveedor de vídeo. El HIS es sistema externo. **Contenedores.** Portal del paciente, API de agenda, servicio de teleconsulta (sala y token de vídeo), adaptador HIS, PostgreSQL de citas, worker de recordatorios, almacén de consentimientos. El vídeo es un tercero; no se graba por defecto.

**Tres escenarios.** (1) Un paciente entra a la sala 2 min antes; p95 de “obtener token de vídeo” < 400 ms; si el proveedor de vídeo falla, la cita no se marca realizada. (2) Alta de cita: error de infra < 0,3 % en 30 días; un hueco no admite dos citas confirmadas (invariante del Capítulo 3). (3) Un médico ve solo las historias de sus pacientes del día; un acceso de otro servicio queda en auditoría (Capítulo 12). Residencia: la historia no sale de la región pactada.

**ADR-01.** Agenda y teleconsulta como módulos con despliegue separado solo si el equipo de vídeo ya duele; si no, monolito modular (Capítulo 4). Alternativa descartada: microservicio por cada pantalla del portal. **ADR-02.** El HIS se envuelve con ACL; las lecturas de hueco pueden ir a un read model con frescura 30 s; la confirmación de cita escribe en el maestro. Dual-run de lecturas 14 días, divergencia < 0,5 % (Capítulo 14). Alternativa descartada: reescribir el HIS en un trimestre. **ADR-03.** Teleconsulta sin LLM en el diagnóstico; un asistente de “preparar la cita” puede leer consentimientos y hora, no la historia completa (Capítulo 11). Alternativa descartada: grabar y transcribir por defecto.

**SLO.** Disponibilidad de “entrar a la sala”; p95 del token; frescura del recordatorio SMS < 2 min; tasa de acceso indebido = 0 como SLI de seguridad operativa (alerta, no un 99 %). Rollback: flag que cierra teleconsulta y deja agenda presencial. Error budget por clínica piloto, no un promedio de toda la red.

**Riesgos.** Token de vídeo reutilizable; HIS sin traza; consentimiento de teleconsulta ausente; PII en logs del proveedor; bus factor del adaptador; flag eterno de “vídeo beta”. Dual-run: un hueco libre en el portal y ocupado en el HIS es divergencia de negocio.

**Relato negocio.** “Abrimos vídeo en una clínica piloto. Si el HIS no cuadra, no cortamos. No hay diagnóstico automático. El paciente de esa clínica entra a la sala; el resto sigue presencial.” **Relato ops.** “SLO de sala y de agenda separados. Flag off. ACL de solo lectura hacia el HIS en el piloto. Sombra 14 días. Auditoría de acceso. El HIS no se apaga.”

**Checklist (extracto lleno).** C4 contexto y contenedores: hecho. Tres escenarios con medida: hecho. Restricción HIS y región: hecho. ADR con alternativa: hecho. Contratos de token e idempotencia de cita: hecho. Dueño de `appointments`: hecho. SLO y rollback: hecho. Clasificación de historia clínica: hecho. Trazas portal → agenda → vídeo: hecho. Coste del minuto de vídeo: anotado como techo (Capítulo 10). Ítem faltante aceptable: IA de soporte, fuera de alcance de este incremento.

El paquete cabe en las mismas secciones que el ejemplo A. Cambia el invariante (hueco único y secreto clínico frente a no vender de más).

**Relato dual ya escrito (misma ADR-02).** *Negocio:* “Abrimos vídeo en una clínica piloto. Si el HIS no cuadra en catorce días, no cortamos. No hay diagnóstico automático. El resto de la red sigue presencial.” *Operaciones:* “Sombra 14 días, divergencia < 0,5 %. Flag off cierra teleconsulta y deja agenda. ACL de solo lectura. El HIS no se apaga. SLO de sala y de agenda separados.”

**Checklist del paquete (hecho / faltante).**

| Ítem | Estado | Artefacto |
|------|--------|-----------|
| C4 contexto con HIS fuera | Hecho | Vista de la entrega |
| ADR-01 a 03 con alternativa | Hecho | Reescritura del HIS; LLM de diagnóstico |
| Dual-run 14 días y rollback | Hecho | Flag que cierra teleconsulta |
| Residencia de historia | Hecho | Restricción escrita |
| Restore ensayado del almacén de citas | Faltante | No marcar verde |
| IA de soporte | Faltante aceptable | Fuera de este incremento |

Si la red abre una segunda región, el paquete regenera C4, residencia y SLO: no basta un flag de idioma. Un asistente de “preparar la cita” reabre el mapa 11–13 y no lee la historia completa. El checklist se vuelve a anexar; no se hereda el verde anterior.

### Ejemplo C — Anti-ejemplo: PowerPoint de principios

**Entrega recibida.** Doce diapositivas: “cloud-native”, “API first”, “seguridad by design”, “observabilidad”, “IA responsable”, “deuda bajo control”. Un dibujo de hexágonos sin actores. Ningún C4. Ninguna ADR. Ningún SLO. El checklist está todo en verde “porque el equipo está de acuerdo”. El relato a negocio es la misma diapositiva que el de operaciones. El laboratorio pide un paquete; esta entrega pide un póster.

**Por qué no pasa.** Sin C4 no hay contexto (Capítulo 1). Sin ADR no hay alternativa descartada (Capítulo 2). Sin SLO no hay medida (Capítulo 13) ni presupuesto de p95 (Capítulo 10). Los principios no dicen si el segundo país clona la base, si el HIS se reescribe o si el checkout se extrae. Un PowerPoint no se opera a las 3:00. El cierre de este cuaderno es un modo de decidir con artefactos, no un certificado de vocabulario.

**Qué no entregar:**

- Un PowerPoint de principios sin C4 de contexto ni de contenedores.
- Un checklist todo en verde sin diagrama, ADR ni SLO detrás.
- “Usaremos microservicios, Kubernetes e IA” como decisión de estilo.
- Un SLO “alta disponibilidad” sin fórmula, ventana ni país o clínica.
- Relato único que mezcla conversión y PodDisruptionBudget.
- Dual-run o segundo país resueltos con un flag de idioma o de “beta”.
- Copiar el ejemplo A cambiando “recambios” por el nombre del producto y dejando el ERP como “sistema X”.

**Qué entregarías en su lugar.** El ejemplo A o el B: momento en cinco líneas, C4, tres escenarios, tres ADR con alternativa, SLO con rollback, riesgos, relato dual y checklist con hecho/faltante. El caso 4, si aplica, añade región, IVA y residencia. Esa entrega se puede discutir; el póster no.

## Mapa de laboratorios del cuaderno

Los quince laboratorios se pueden hacer en orden o saltar al que duele hoy. Cada uno pide los mismos tres ejemplos: **A** marketplace B2C (hilo del cuaderno), **B** otro dominio, **C** anti-ejemplo (qué no entregar). Si hiciste el C4 del Capítulo 1 sobre el marketplace, reutilízalo; no inventes un producto nuevo en cada capítulo.

| Cap. | Laboratorio | Ejemplo A | Ejemplo B | Ejemplo C (no entregar) |
|------|-------------|-----------|-----------|-------------------------|
| 1 | C4 y mini-ADR | Marketplace B2C | Clínica de citas | PostgreSQL y Redis como actores de contexto |
| 2 | Registro de ADRs | Caché, OIDC, cobro | Banca (identidad, ledger, canal) | ADR de “best practice microservicios” |
| 3 | Mapa de contextos | Agregado Order y puertos | Clínica (agenda, factura) | Contexto `Core` que envía correo y calcula IVA |
| 4 | Mapa de módulos | Extraer pagos | Billetera (ledger, KYC) | Servicio de repositorios SQL |
| 5 | Checkout por eventos | Reserva antes de captura | Ticketing (asiento + PDF) | Agregado entero + doble escritura |
| 6 | Mapa de APIs | Gateway, ACL, webhook | Telemedicina (HIS, BFF) | Gateway que calcula precios |
| 7 | Mapa de datos | Dueños, TTL, restore | Banca (cuentas, scoring) | Una sola BD y dump nocturno |
| 8 | Vista de despliegue | Digest, probes, PDB | SaaS B2B (control/data plane) | `:latest` y liveness al ERP |
| 9 | Runtimes | Checkout en contenedor | Media (CDN + transcode) | Checkout en FaaS con VPC y ORM |
| 10 | Presupuesto p95 y coste | Pico 11.11 | Salida a la venta de entradas | Cachear checkout por `userId` |
| 11 | Capacidad de IA | Soporte con HITL | Seguros (pólizas, siniestros) | LLM que lista SKUs o reembolsa |
| 12 | STRIDE del checkout | Tokenización, no PAN | Pasarela interna bancaria | PAN cifrado en Postgres |
| 13 | Tres SLO y tablero | Cobro, p95, frescura | Telecom/recargas | 40 paneles y alerta de CPU |
| 14 | Plan de modernización | Strangler de lecturas | Core bancario / créditos | Big-bang en seis meses |
| 15 | Paquete de arquitectura | Recambios (crecimiento) | Telemedicina | PowerPoint de principios |

Un paquete de cierre (este laboratorio) que no apunta a al menos tres filas de esa tabla con “hecho” es un resumen, no una adopción. Si cambias de dominio en el ejemplo B, no mezcles vocabulario del marketplace en las ADR: el lenguaje ubicuo del Capítulo 3 sigue mandando.

El hilo A se lee como una sola historia: C4 → ADRs → contextos → módulos → eventos → APIs → datos → despliegue → runtimes → presupuesto → IA con límites → STRIDE → SLO → strangler → paquete. El hilo B demuestra que el método no es un catálogo de e-commerce. El hilo C evita copiar el anti-ejemplo “porque salía en el libro”.

### Cómo recorrerlo en un trimestre

No hace falta leer los quince capítulos en un fin de semana. Un ritmo útil para un equipo o un curso es **una semana, un laboratorio**, con el paquete del Capítulo 15 como entrega final. Las semanas 1–2 sientan vocabulario; 3–7 diseña el interior; 8–10 pone números; 11–14 cierra calidad y evolución.

| Semana | Capítulos | Entrega de esa semana |
|--------|-----------|------------------------|
| 1 | 1 | C4 contexto/contenedores y tres escenarios de calidad |
| 2 | 2–3 | Tres ADR y mapa de contextos (sin extraer servicios) |
| 3 | 4 | Mapa de módulos y recorte sí/no |
| 4 | 5–6 | Flujo de `placeOrder` y mapa de contratos |
| 5 | 7 | Dueños de escritura, TTL y un ensayo de restore |
| 6 | 8–9 | Vista de despliegue y clasificación de runtimes |
| 7 | 10 | Presupuesto de p95 y techo de coste del pico |
| 8 | 11 | Una capacidad de IA con HITL o un “no” documentado |
| 9 | 12–13 | STRIDE del checkout y tres SLO con tablero |
| 10 | 14–15 | Plan de dual-run y paquete (C4, ADR, SLO, riesgos, relato dual) |

Si el tiempo aprieta, no recortes el laboratorio 1 ni el 15: sin contexto y sin paquete el resto es un índice. Recorta primero las semanas 8 y 6 si el producto no tiene IA ni clúster.

Por rol, el recorte cambia: **producto** se queda con 1, 2, 10, 15 (escenarios, ADR, coste, relato); **desarrollo** con 3–7 (límites, eventos, APIs, datos); **operaciones** con 8–10 y 13 (despliegue, presupuesto, SLO); **seguridad** con 12 y el STRIDE del 15. Nadie necesita memorizar Kubernetes para decidir un recorte de pagos.

Señal de que el paquete está vivo: cada trimestre se sustituye al menos una ADR, se revisa un SLO con dato real y se retira un flag o un adaptador que ya no hace falta. Si el wiki solo crece y nunca borra, el cuaderno se usó como plantilla y no como hábito. Vuelve al Capítulo 2 (estados de ADR) y al 14 (retiro del dual-run): el cierre no es un PDF, es el próximo incremento que puedes revertir.

```{=latex}
\newpage
```

## Glosario

| Término | Definición breve |
|---------|------------------|
| **Adopción** | Paso de un estilo o táctica a un contexto real, con artefactos y capacidad, no como eslogan. |
| **BFF** | *Backend for frontend*: API adaptada a un canal (SPA, móvil) para no exponer internos. |
| **Checklist de adopción** | Filtro ordenado de contexto, estilo, integración, plataforma, seguridad y medida. |
| **Residencia de datos** | Obligación de que ciertos datos permanezcan en una región o jurisdicción. |
| **Error budget** | Margen de error acordado que, al consumirse, frena riesgo nuevo (features o banderas). |
| **Paquete de arquitectura** | Conjunto mínimo C4 + ADR + SLO + riesgos (+ deuda) para decidir y operar. |
| **RAG** | Generación aumentada con recuperación: el modelo cita documentos e APIs, no inventa el corpus. |
| **Relato dual** | La misma decisión contada a negocio (valor, espera, recorte) y a operaciones (SLO, rollback). |
| **SKU** | Identificador de artículo; unidad típica para pilotos de strangler. |
| **Strangler de lecturas** | Aplicación del higo estrangulador al tráfico de consulta, sin mover aún las escrituras. |
| **Sustituida (ADR)** | Estado de una decisión que ya no rige; el caso 2 sustituye parte del caso 1. |
| **Time-to-market** | Tiempo hasta una entrega con valor; atributo que suele mandar en el MVP. |
| **Tool (agente)** | Capacidad acotada que un orquestador de IA puede invocar (leer pedido, no reembolsar). |
| **Outbox** | Tabla transaccional de eventos a publicar; evita doble escritura pedido/broker (Capítulo 5). |
| **Consistencia eventual** | Los réplicas o consumidores convergen; la UI debe decir qué aún no es definitivo. |
| **Bounded context** | Límite de lenguaje y modelo; lo que el Capítulo 3 dibuja antes de extraer un servicio. |
| **Agregado** | Cluster de entidades con invariantes; un solo escritor por transacción de negocio. |
| **Puerto / adaptador** | El dominio habla un puerto; SQL, HTTP y la pasarela son adaptadores (hexagonal). |
| **Dueño de escritura** | Un solo módulo o servicio puede escribir un almacén; los demás leen o proyectan (Capítulo 7). |
| **Proyección** | Modelo de lectura derivado de hechos; no es el sistema de registro. |
| **Presupuesto de latencia** | Reparto del p95 entre dependencias del camino crítico (Capítulo 10). |
| **FinOps ligero** | Coste por pedido pagado o por búsqueda, con techo en el pico; no un departamento aparte. |
| **Dual-run** | Sombra o tráfico partido entre legado y nuevo hasta un umbral de divergencia (Capítulo 14). |
| **HITL** | Humano en el bucle: el modelo propone, una persona autoriza escrituras de dinero o PII. |
| **Fitness function** | Señal automática de que una decisión sigue vigente (hit ratio, JWT, p95). |
| **Golden path** | Plantilla de IDP con defaults de timeout, SLO y telemetría; el checkout no usa cualquier runtime. |

```{=latex}
\newpage
```

## Lecturas recomendadas

- Este cuaderno, Capítulos 1–14: el cierre no sustituye los argumentos; los apunta.
- Michael Keeling — *Design It!* (facilitar decisiones con stakeholders de negocio y técnicos).
- Mark Richards, Neal Ford — *Fundamentals of Software Architecture* (trade-offs y características de arquitectura).
- Will Larson — *Staff Engineer* y ensayos sobre escribir documentos que se pueden discutir.
- Google SRE — capítulos de SLO y error budget (lenguaje para el relato de operaciones).
- Documentación del modelo [C4](https://c4model.com/) — mantener vistas vivas, no decorativas.
- Martin Fowler — *Strangler Fig* y evolución de arquitectura, en diálogo con el Capítulo 14.

**Anterior:** [Capítulo 14](capitulo_14.md) — Modernización de aplicaciones y gestión de deuda técnica
