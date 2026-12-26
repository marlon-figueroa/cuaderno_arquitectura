---
chapter: 12
part: evolucion
status: complete
---

# Cap. 12: Casos de uso, decisiones y guía práctica de adopción

## Objetivos de aprendizaje

Al terminar este capítulo deberías poder:

- Recorrer el cuaderno como un **mapa de decisiones**: de atributos de calidad y C4 (Capítulo 1) hasta modernización (Capítulo 11), sin tratar cada estilo como un destino obligatorio.
- Aplicar tres **casos trabajados** de un marketplace B2C —MVP, crecimiento y legado con IA— reutilizando ADRs, integración, nube, seguridad y observabilidad ya vistas.
- Completar un **checklist de adopción** que cubre contexto, atributos, estilo, integración, cloud, seguridad y observabilidad.
- Presentar la misma decisión en dos relatos: uno para **negocio** (opciones, riesgo, coste de espera) y otro para **operaciones** (SLO, rollback, dual-run).
- Entregar un **paquete de arquitectura** mínimo (C4, ADRs, SLO, riesgos) sobre un caso propio y cerrar el cuaderno con hábitos de mantenimiento, no con un certificado.
- **Mantener el paquete vivo**: sustituir ADRs, revisar SLOs y deuda, y no tratar el cierre como un certificado.

## 1. Cómo usar este cierre: del mapa al caso

Los once capítulos anteriores no son una escalera hacia microservicios con agentes. Son un **vocabulario para elegir y para decir que no**. El Capítulo 1 pidió escenarios y C4; el 2, gobierno; el 3, honestidad monolito/servicios; el 4, eventos; el 5, APIs; el 6 y el 7, plataforma; el 8, IA con límites; el 9, seguridad; el 10, medida; el 11, deuda sin teatro. Este capítulo **ensambla** esas piezas.

El error habitual es copiar el diagrama de una conferencia. El movimiento correcto es el inverso: **partir del contexto** y luego abrir el catálogo. Los tres casos son el **mismo** marketplace B2C en tres momentos: las ADR se **sustituyen**, no se acumulan como verdad eterna.

```mermaid
flowchart LR
  mvp[Caso 1 MVP]
  crecimiento[Caso 2 crecimiento]
  legadoIa[Caso 3 legado e IA]
  paquete[Paquete C4 ADR SLO riesgos]
  mvp --> paquete
  crecimiento --> paquete
  legadoIa --> paquete
```

El artefacto no es un PowerPoint de principios: es un **paquete** de wiki (C4, tres ADR, SLO, riesgos y deuda). La figura lo resume; el laboratorio lo pide entero.

![Figura 12.1 — Tres casos del marketplace alimentan el mismo paquete minimo: vistas C4, ADRs, SLOs y riesgos con rollback.](imagenes/fig12_paquete_arquitectura.svg)

### Qué se reutiliza de cada parte del cuaderno

| Parte | Capítulos | Pregunta que debes poder responder en un caso |
|-------|-----------|-----------------------------------------------|
| Fundamentos | 1–2 | ¿Qué atributos, restricciones y decisiones son caras de revertir? |
| Estilos e integración | 3–5 | ¿Un despliegue o varios? ¿Síncrono, eventos, qué contrato? |
| Nube y plataforma | 6–7 | ¿Dónde corre, quién opera, qué es exceso de orquestación? |
| IA, seguridad, calidad | 8–10 | ¿El modelo toca el hilo de compra? ¿Quién autentica? ¿Cómo se ve el fallo? |
| Evolución | 11–12 | ¿Qué se envuelve, qué se extrae, qué se presenta a negocio y a ops? |

Si una decisión no señala un escenario de calidad (Capítulo 1) y una consecuencia operativa (Capítulo 10), es una preferencia estética.

Quien ya hizo los laboratorios anteriores puede reutilizarlos: el C4 y la mini-ADR del Capítulo 1 son el caso 1; el dolor de acoplamiento del 3 dispara el caso 2; el inventario evaluado en el 11 desbloquea el caso 3. No hace falta un sistema nuevo: hace falta **actualizar el paquete** cuando cambia el momento.

## 2. Caso 1: MVP de marketplace como monolito modular

**Situación.** Cinco personas, un trimestre, marketplace B2C: catálogo de vendedores invitados, carrito, checkout con pasarela, cuentas. El inventario del operador (Capítulo 1) no se sustituye. Comisión y devoluciones aún se exploran.

**Fuerzas.** Time-to-market, un equipo, legado, nube pequeña, sin guardia 24/7. Mandan **cambiabilidad**, **seguridad básica de pagos** y un checkout predecible en el happy path — no “escala infinita”.

### Estilo y estructura (Capítulos 1 y 3)

**Monolito modular**: API, SPA, PostgreSQL, worker de correos. Módulos `catalog`, `checkout`, `identity`, `stock` (puerto al legado). El Capítulo 3 dice cuándo extraer un servicio; aquí **no duele**: un pipeline, un pager, un modelo que aún se mueve. YAGNI (Capítulo 1): un *outbox* local basta, no un bus.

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

Pasarela síncrona con idempotencia (Capítulo 5). Stock en checkout y caché de listados con frescura de un minuto (mini-ADR del Capítulo 1). Si el cobro entra y el legado falla: soporte y un job de compensación, no una saga heroica (Capítulo 4).

Contenedores gestionados o dos máquinas bien respaldadas bastan (Capítulos 6 y 7). Kubernetes es exceso si nadie opera el plano de control. Serverless en el worker de correo, no en el checkout si el cold start rompe el p95. Un pipeline que prueba y despliega el monolito es la plataforma; una malla no.

AuthN de compradores, secretos de pasarela fuera del repo, SPA sin acceso al legado (Capítulo 9). Logs, SLO grosero de checkout y runbook de “la pasarela no responde”, más el circuit breaker del Capítulo 1. El *error budget* sofisticado puede esperar (Capítulo 10).

### Decisiones que se registran (Capítulo 2) y deuda que se acepta (Capítulo 11)

| ADR | Decisión | Alternativa descartada | Deuda aceptada |
|-----|----------|------------------------|----------------|
| ADR-01 | Monolito modular, un despliegue | Microservicios por módulo | Acoplamiento de release; se revisa si hay segundo equipo |
| ADR-02 | PostgreSQL único con esquemas por módulo | Base por contexto desde el día uno | Riesgo de atajos JOIN entre módulos |
| ADR-03 | Stock vía `StockPort` al legado | Reescribir inventario | Interés de latencia y de conocimiento del SOAP |

Éxito = **lanzar** con ADR. Fracaso = módulos “listos para extraer” sin escenario de calidad del checkout.

## 3. Caso 2: marketplace en crecimiento (extracción selectiva)

**Situación.** Dieciocho meses después hay tres equipos (catálogo, pedidos, crecimiento). Una promoción de portada tarda semanas porque comparte pipeline y base con el checkout. El inventario sigue. Aparecen filtros pesados y vendedores más autónomos.

**Fuerzas.** Dolor de **acoplamiento de equipos y de despliegue** (Capítulo 3), picos de lectura e integración que ya no cabe en un CSV. No es el lema “ya tocan microservicios”: catálogo no puede publicar sin el freeze de pagos.

Se extrae lo que cambia por **otra razón** y tiene contrato estable: lecturas de catálogo (índice, caché, evento `ProductPublished`, Capítulo 4); un **gateway** o BFF (Capítulo 5) para vendedores; el worker si aún comparte CPU con el cobro. No se extrae checkout “por simetría” ni se parten cinco bases el mismo trimestre (Capítulos 3 y 11). El strangler cubre **listado y búsqueda**, no la reserva.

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

Catálogo escala distinto (Capítulo 6); CDN (Capítulo 7) para assets y listados cacheables. Identidad de servicio (Capítulo 9): el gateway no convierte el token de comprador en admin del índice. SLO **separados** (Capítulo 10): el listado puede degradarse sin tumbar el cobro.

El registro del Capítulo 11 gana dual-run, flags y JOIN prohibidos. Cada extracción lleva ADR con retiro del camino viejo. Un `ProductPublished` sin esquema (Capítulo 5) es deuda de integración, no un detalle de Kafka.

Producto: “catálogo publica en el día y checkout no hereda sus incidentes”. Operaciones: “dos SLO, DLQ, rollback al monolito”.

## 4. Caso 3: legado más IA (inventario, búsqueda y soporte)

**Situación.** El strangler de lecturas del Capítulo 11 está en marcha. Soporte se ahoga en políticas, stock y correo de vendedores. Producto pide asistente y búsqueda “inteligente”. Alguien quiere un LLM en el checkout.

**Fuerzas.** El inventario es **restricción**. Hay PII en soporte. La calidad del modelo incluye alucinación, no solo latencia. El Capítulo 8 trata la IA como contenedor con contratos, no como magia.

### Dónde sí (y dónde no)

| Flujo | IA | Motivo |
|-------|----|--------|
| Búsqueda semántica de catálogo | Sí, fuera del cobro | Mejora descubrimiento; se puede degradar a índice clásico |
| Asistente de soporte con RAG sobre políticas e historial permitido | Sí, con citas y humano en el bucle | Reduce cola; no ejecuta devoluciones solo |
| Recomendación asíncrona | Opcional | Worker; no bloquea p95 |
| Checkout, precio, reserva de stock | No | Atributos de corrección y de auditoría; el legado no es un prompt |

El inventario es **fuente de hechos**. El read model del Capítulo 11 alimenta disponibilidad; el LLM no declara stock. Si el asistente dice “hay 3 unidades”, lee `StockPort`, no un párrafo generado.

Contenedores nuevos (Capítulos 5 y 8): **retrieval** (políticas, FAQ, tickets clasificados), **orquestador** con herramientas `getOrder`, `getStock`, `searchPolicy`, y trazas de conversación. El orquestador llama APIs; no abre SQL al monolito. El agente usa el rol de soporte, no un superusuario. Escrituras, denylist hasta que haya aprobación. Observabilidad (Capítulo 10): documento citado, escalado a humano, SLO de “respuesta con cita”. Seguridad (Capítulo 9): clasificar antes de indexar; enmascarar PII; contrato si hay modelo externo. Regla de adopción: **herramientas estrechas, hechos por API, humano para efectos de negocio**.

El caso **depende** del Capítulo 11: sin facade, el asistente inventa stock o se acopla al SOAP. Sin SLO, no se distingue fallo de modelo y fallo de legado.

- *Contexto*: cola de soporte, legado opaco, presión por “poner IA”.
- *Decisión*: RAG de políticas y herramientas de lectura; búsqueda semántica; nada de LLM en checkout.
- *Alternativas*: chatbot genérico; agente con permiso de reembolso.
- *Consecuencias*: corpus sucio (deuda de datos); error budget de calidad de respuesta; el inventario sigue maestro.

Deuda nueva: corpus sin dueño, prompts en un wiki, tokens sin presupuesto, pausar el strangler “porque ahora hay IA”. El Capítulo 2 debe impedir que el hype cancele el retiro del SOAP.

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

**ADR-04 (IA de soporte, extracto).** *Contexto*: cola de “¿dónde está mi pedido?” y presión por un LLM en checkout. *Decisión*: RAG de políticas + herramientas de **lectura** (`getOrder`, `StockPort`); búsqueda semántica de catálogo fuera del cobro; nada de LLM en precio ni reserva. *Alternativas*: chatbot genérico del proveedor; agente con `executeRefund`. *Consecuencias*: el facade del Capítulo 11 es prerrequisito; SLO de “respuesta con cita”; corpus con dueño. *Estado*: aceptada. Sustituye a cualquier “demo de checkout inteligente”.

## 5. Checklist de adopción

Filtro **antes** de comprar tecnología. No es una auditoría ISO. Marca “hecho” solo con artefacto (diagrama, ADR, SLO), no con consenso oral.

### Contexto y atributos (Capítulos 1 y 2)

- [ ] Hay C4 de contexto con actores reales (comprador, vendedor, soporte, pasarela, legado).
- [ ] Hay C4 de contenedores con responsabilidades de una frase.
- [ ] Hay al menos tres **escenarios de calidad** con medida (no “debe ser escalable”).
- [ ] Las **restricciones** están escritas (región, ERP maestro, presupuesto, equipo).
- [ ] Las decisiones caras tienen ADR o mini-ADR con alternativa descartada.

### Estilo y módulos (Capítulos 3, 4 y 11)

- [ ] El estilo (monolito modular, servicios selectivos, eventos) se justifica por dolor y por equipos, no por moda.
- [ ] Si hay eventos, hay dueño de esquema, idempotencia y una historia de consistencia eventual que negocio entiende.
- [ ] Si hay legado, hay estrategia (envolver, extraer lecturas, retener) y un incremento de retiro.
- [ ] No se ha copiado un despiece de microservicios “por si acaso”.

### Integración (Capítulo 5)

- [ ] Contratos públicos versionados; la SPA no habla con sistemas internos.
- [ ] Idempotencia en cobros, reservas y consumidores de eventos.
- [ ] Política de errores: timeouts, circuit breaker, qué ve el usuario.

### Cloud y plataforma (Capítulos 6 y 7)

- [ ] Se opera lo que se despliega: probes, backups, límites de coste.
- [ ] Kubernetes, serverless o edge aparecen donde aportan un atributo, no como identidad del equipo.
- [ ] Secretos, redes y ambientes (dev/stage/prod) no son un solo cluster “para ir rápido”.

### Seguridad (Capítulo 9)

- [ ] Identidad de usuario y de servicio; mínimo privilegio hacia el legado y hacia la pasarela.
- [ ] Datos clasificados si hay IA, analítica o soporte.
- [ ] Dependencias y parches del camino viejo no se congelan “porque se va a apagar”.

### Observabilidad y calidad continua (Capítulo 10)

- [ ] SLI/SLO de los flujos que el negocio nombra (checkout, búsqueda, stock).
- [ ] Trazas entre gateway, monolito, workers y facade.
- [ ] Error budget o al menos un criterio de rollback ligado a incidente.
- [ ] Contract tests en los puntos que el strangler o el BFF van a mover.

### Cómo usarlo en la práctica

Sin contexto y atributos, no pases a estilo. Sin SLO, no extraigas: no sabrás si mejoró. Sin seguridad en el dual-run, el incremento está incompleto. El checklist es un **orden**, no un póster.

## 6. Cómo presentar una decisión a negocio y a operaciones

La misma ADR tiene dos audiencias. Mezclarlas en una diapositiva de “arquitectura moderna” aburre a producto y asusta a ops. El Capítulo 2 pide trade-offs; aquí se **empaquetan**.

**Negocio (diez minutos):** (1) contexto en una frase — “el checkout hereda cada caída del SOAP”; (2) atributo y medida del Capítulo 1; (3) tres opciones, no una recomendación disfrazada (no hacer nada / strangler / reemplazar ERP); (4) coste de espera frente a coste de hacer (interés del Capítulo 11); (5) qué no harán (microservicios de checkout, LLM en el carrito, big-bang); (6) pedido concreto de capacidad, fecha de revisión y éxito narrable. Traduce acrónimos una vez. Pide un **incremento con salida visible**, no “un trimestre de refactor”.

**Operaciones (diez minutos):** (1) C4 de contenedores — qué nace, qué puerto, qué muere; (2) SLI/SLO y error budget (Capítulo 10); (3) rollback (flag, DNS, gateway; si no hay, es big-bang); (4) dual-run (divergencias, duración, coste); (5) secretos e identidades (Capítulo 9); (6) runbook y bus factor a las 3:00.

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

Es la ADR-03 del caso 1 evolucionada. El cuaderno cabe en esos párrafos si existen los capítulos 1, 2, 10 y 11.

## 7. Cierre del cuaderno: hábitos, no un final

Este cuadernillo termina aquí a propósito: sin un “siguiente capítulo” de moda. La arquitectura que importa **sigue siendo discutible** cuando cambien dueño, tráfico o regulación.

Hábitos: escenarios y restricciones antes que herramientas (Capítulo 1); alternativa descartada (Capítulo 2); retrasar la distribución hasta que duela (Capítulo 3); nombrar la consistencia que negocio acepta (Capítulos 4 y 5); operar lo que se dibuja (Capítulos 6, 7 y 10); IA al lado de los hechos, no encima del dinero (Capítulo 8); no congelar parches por una reescritura futura (Capítulos 9 y 11); pagar deuda con incrementos que se **retiran** (Capítulo 11); contar la decisión a quien paga el interés y a quien carga el pager.

El paquete del laboratorio no se guarda como diploma: se regenera cuando cambia el contexto. Un C4 muerto miente más que no tener diagrama. Una ADR que ya no se cumple pasa a *sustituida*. Un SLO que nadie mira es un adorno.

No has “adoptado una arquitectura”. Has adoptado un **modo de decidir** —sobre el marketplace o sobre el caso del laboratorio— con evidencia, recortes y respeto por el legado. El resto es producción, incidentes y borrar el camino viejo cuando el nuevo sea aburrido.

## Resumen del capítulo

1. El cuaderno se usa como mapa de preguntas, no como receta que termina en un estilo de moda.
2. El **caso 1 (MVP)** prioriza monolito modular, puertos hacia legado y pasarela, observabilidad básica y deuda explícita de stock.
3. El **caso 2 (crecimiento)** extrae lecturas y contratos de vendedores, introduce eventos e identidad entre contenedores, y protege el SLO de checkout.
4. El **caso 3 (legado + IA)** coloca RAG y búsqueda semántica fuera del cobro, usa el `StockPort` como hecho, y no deja que el hype cancele el strangler.
5. El **checklist** ordena contexto, atributos, estilo, integración, cloud, seguridad y observabilidad; cada marca exige artefacto.
6. Negocio oye opciones, coste de espera y recortes; operaciones oye SLO, rollback, dual-run y secretos. La ADR vale cuando ambos relatos existen.
7. El cierre del cuaderno es un hábito de mantenimiento: vistas vivas, decisiones sustituibles, incrementos con retiro.
8. El laboratorio final pide el paquete completo sobre un caso propio, reutilizando los tres ejemplos como plantilla, no como copiar-y-pegar.

## Preguntas de repaso

1. ¿Por qué los tres casos son el mismo marketplace en el tiempo y no tres empresas distintas? ¿Qué implica eso para las ADR?
2. En el caso 1, ¿qué principio del Capítulo 1 justifica no introducir un bus de eventos el día uno?
3. Nombra dos señales del caso 2 que justifican extraer catálogo y una que **no** justificaría extraer checkout. Apóyate en el Capítulo 3.
4. ¿Qué consistencia acepta el listado en el caso 2 y en qué capítulo apareció por primera vez esa idea?
5. En el caso 3, ¿por qué el LLM no debe declarar existencias aunque “suene” convincente?
6. Recorre el checklist: si no hay SLO, ¿qué decisión de estilo deberías posponer y por qué (Capítulo 10)?
7. Escribe el párrafo de negocio y el de operaciones para una decisión de introducir un API gateway (Capítulo 5).
8. ¿Qué ítem del Capítulo 11 se vuelve más urgente cuando aparece un asistente de soporte que cita stock?
9. Una dirección pide “arquitectura cloud-native y agentes” en el MVP. ¿Cómo usas los casos 1 y 3 para recortar el pedido sin decir solo “no”?
10. ¿Qué significa que una ADR pase a estado *sustituida* en el cierre de este cuaderno? Pon un ejemplo que cruce los casos 1 y 2.

## Laboratorio práctico: paquete de arquitectura para un caso propio

**Objetivo**: el paquete mínimo de una conversación real: vistas, decisiones, medida, riesgos y relato dual. Trabajo, proyecto académico o variante de los tres casos (cambia el dominio).

### Pasos

1. **Momento** — MVP, crecimiento, legado+IA o híbrido. Cinco líneas: equipo, restricción, atributo que manda, legado, fecha de presión.
2. **C4** — Niveles 1 y 2. El contexto no muestra bases internas. Si hay IA, el modelo es un contenedor (`consulta`, `no ejecuta cobro`).
3. **Tres escenarios** — Plantilla del Capítulo 1. Al menos uno de latencia o disponibilidad y uno de seguridad o datos.
4. **Tres ADR** — Estilo; integración; plataforma, seguridad o IA. Alternativa y deuda. Si hay legado, una es la estrategia del Capítulo 11.
5. **SLO** — 2–4 SLI/SLO, rollback si cambia el tráfico, runbook de media página.
6. **Riesgos** — Cinco ítems (técnico, operativo, conocimiento). Uno de dual-run o PII si hay IA. Cruza dos con el checklist de la sección 5.
7. **Relato dual** — Un párrafo a negocio y uno a operaciones sobre **la misma** decisión (sección 6).

### Criterios de autoevaluación

- [ ] El caso propio no es un inventario genérico de tecnologías; se entiende qué producto es.
- [ ] C4 contexto y contenedores no se contradicen (el legado aparece fuera o como sistema, no como tabla escondida).
- [ ] Cada ADR descarta algo concreto que el equipo podría haber querido (microservicios, LLM en el hilo de compra, big-bang, Kubernetes “porque sí”).
- [ ] Los SLO se pueden explicar a operaciones sin el resto del documento.
- [ ] El rollback existe para el incremento que mueve tráfico.
- [ ] El párrafo de negocio no menciona herramientas de moda; el de operaciones no promete un beneficio de conversión.
- [ ] El checklist de la sección 5 está anexado con hecho/faltante, no todo en verde por cortesía.

Entrega sugerida: un directorio `imagenes/lab12-paquete/` con `c4.md`, `adr.md`, `slo.md`, `riesgos.md` y `relato.md`, o una sola entrada de wiki con esas secciones. Diagramas Mermaid como en este capítulo.

### Ejemplo trabajado (referencia breve)

**Caso propio elegido**: crecimiento de un marketplace de recambios (variante del caso 2), un equipo de catálogo nuevo, ERP de almacén intocable.

**C4**: compradores, talleres (vendedores), ERP, pasarela; contenedores SPA, gateway, API de pedidos (monolito), servicio de lecturas de catálogo, worker, PostgreSQL, índice de búsqueda.

**Escenarios**: p95 de búsqueda < 400 ms en promoción; checkout error rate < 0,2 %; alta de un SKU de vendedor en menos de 24 h.

**ADR-01**: extraer lecturas de catálogo, no pedidos. **ADR-02**: eventos `ProductPublished` con consumidor idempotente. **ADR-03**: strangler de disponibilidad leída del ERP (Capítulo 11), frescura 60 s. Descartado: agente de IA en el configurador de recambios hasta tener `StockPort` estable (caso 3).

**SLO**: búsqueda y checkout separados; rollback del gateway al monolito; sombra de stock dos semanas.

**Riesgos**: esquema de evento sin dueño; JOIN residual; bus factor del ERP; flag eterno; PII de talleres en logs.

**Relato negocio**: “Catálogo publica sin freeze de cobros; el listado aguanta el pico.” **Relato ops**: “Dos SLO, DLQ, flag off, cuenta de lectura al ERP.”

Sustituye recambios por tu dominio; no dejes el ERP como “sistema X” sin decir qué restringe.

## Glosario

| Término | Definición breve |
|---------|------------------|
| **Adopción** | Paso de un estilo o táctica a un contexto real, con artefactos y capacidad, no como eslogan. |
| **BFF** | *Backend for frontend*: API adaptada a un canal (SPA, móvil) para no exponer internos. |
| **Checklist de adopción** | Filtro ordenado de contexto, estilo, integración, plataforma, seguridad y medida. |
| **Error budget** | Margen de error acordado que, al consumirse, frena riesgo nuevo (features o banderas). |
| **Paquete de arquitectura** | Conjunto mínimo C4 + ADR + SLO + riesgos (+ deuda) para decidir y operar. |
| **RAG** | Generación aumentada con recuperación: el modelo cita documentos e APIs, no inventa el corpus. |
| **Relato dual** | La misma decisión contada a negocio (valor, espera, recorte) y a operaciones (SLO, rollback). |
| **SKU** | Identificador de artículo; unidad típica para pilotos de strangler. |
| **Strangler de lecturas** | Aplicación del higo estrangulador al tráfico de consulta, sin mover aún las escrituras. |
| **Sustituida (ADR)** | Estado de una decisión que ya no rige; el caso 2 sustituye parte del caso 1. |
| **Time-to-market** | Tiempo hasta una entrega con valor; atributo que suele mandar en el MVP. |
| **Tool (agente)** | Capacidad acotada que un orquestador de IA puede invocar (leer pedido, no reembolsar). |
| **Outbox** | Tabla transaccional de eventos a publicar; evita doble escritura pedido/broker (Capítulo 4). |
| **Consistencia eventual** | Los réplicas o consumidores convergen; la UI debe decir qué aún no es definitivo. |

## Lecturas recomendadas

- Este cuaderno, Capítulos 1–11: el cierre no sustituye los argumentos; los apunta.
- Michael Keeling — *Design It!* (facilitar decisiones con stakeholders de negocio y técnicos).
- Mark Richards, Neal Ford — *Fundamentals of Software Architecture* (trade-offs y características de arquitectura).
- Will Larson — *Staff Engineer* y ensayos sobre escribir documentos que se pueden discutir.
- Google SRE — capítulos de SLO y error budget (lenguaje para el relato de operaciones).
- Documentación del modelo [C4](https://c4model.com/) — mantener vistas vivas, no decorativas.
- Martin Fowler — *Strangler Fig* y evolución de arquitectura, en diálogo con el Capítulo 11.

**Anterior:** [Capítulo 11](capitulo_11.md) — Modernización de aplicaciones y gestión de deuda técnica
