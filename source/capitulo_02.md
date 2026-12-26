---
chapter: 2
part: fundamentos
status: complete
---

# Cap. 2: Decisiones arquitectónicas, contexto, trade-offs y gobierno

## Objetivos de aprendizaje

Al terminar este capítulo deberías poder:

- Distinguir una **decisión arquitectónica** de una elección de implementación y estimar por qué es cara de revertir.
- Describir el **contexto** de una decisión: stakeholders, fuerzas, restricciones y horizonte temporal.
- Analizar **trade-offs** con un árbol de utilidad ligero y escenarios de calidad (puente con el Capítulo 1).
- Redactar un **ADR** completo (no solo la mini-ADR de cinco líneas) con alternativas y consecuencias.
- Proponer un **gobierno** mínimo: quién decide, cuándo se revisa y cómo una fitness function detecta deriva.
- Registrar dos o tres ADRs coherentes para el marketplace B2C del cuaderno.

## 1. Qué es una decisión arquitectónica

El Capítulo 1 definió la arquitectura como estructuras y **decisiones difíciles de revertir**. Este capítulo se centra en esas decisiones: cómo se formulan, cómo se comparan y cómo se gobiernan sin convertir el equipo en un comité.

Una **decisión arquitectónica** elige una estructura, un contrato o una tecnología que condiciona el trabajo de varios equipos, el despliegue, los datos o la operación durante meses o años. No es “qué nombre le pongo a una clase” ni “qué librería de fechas usamos esta semana”. Es, por ejemplo:

- Dónde vive la verdad de stock: inventario legacy o un catálogo propio.
- Si el checkout cobra de forma síncrona o publica un evento y confirma después.
- Si autenticamos con un IdP central o con sesiones locales en la API.

### Coste de reversión

Revertir una decisión arquitectónica suele exigir:

- Migrar datos o convivir con dos modelos.
- Cambiar contratos que otros equipos ya consumen.
- Reentrenar operación, pipelines y runbooks.
- Explicar a negocio por qué el plazo se mueve.

Por eso documentar **por qué** se eligió algo importa tanto como documentar **qué** se eligió. El código muestra el estado actual; el ADR muestra las fuerzas que lo hicieron racional en un momento dado.

### Decisión vs. táctica vs. estilo

| Concepto | Pregunta que responde | Ejemplo en el marketplace |
|---------|------------------------|---------------------------|
| **Estilo** | ¿Qué familia de estructuras usamos? | Monolito modular (Capítulo 3) |
| **Decisión** | ¿Qué opción concreta adoptamos aquí? | Redis delante de PostgreSQL para listados |
| **Táctica** | ¿Qué mecanismo mejora un atributo? | Caché, réplica, circuit breaker |

El estilo acota el espacio. La decisión elige dentro de ese espacio. La táctica implementa un atributo. Confundirlos produce debates del tipo “¿microservicios o Redis?” que no comparan alternativas del mismo nivel.

```mermaid
flowchart LR
  contexto[Contexto y fuerzas]
  espacio[Espacio de opciones]
  decision[Decision ADR]
  tactica[Tacticas en codigo]
  contexto --> espacio --> decision --> tactica
```

## 2. Contexto: stakeholders, fuerzas y horizonte

Ninguna decisión es “correcta” fuera de contexto. El mismo Redis que salvó el 11.11 puede ser deuda si el catálogo cabe en una réplica de lectura y el equipo no opera caché.

### Stakeholders

Identifica quién gana y quién paga el coste:

| Stakeholder | Qué le importa | Cómo distorsiona si se ignora |
|-------------|----------------|-------------------------------|
| Producto | Time-to-market, conversión | Arquitectura “perfecta” que llega tarde |
| Desarrollo | Cambios locales, claridad de módulos | Acoplamiento invisible entre PRs |
| Operaciones | Alertas, despliegue, capacidad | Sistemas imposibles de diagnosticar |
| Seguridad | Identidad, datos, cumplimiento | Atajos que bloquean una auditoría |
| Finanzas | Coste de infra y de demora | Cloud ilimitado o hardware eterno |
| Legal / privacidad | Residencia de datos, retención | Un proveedor global “porque es fácil” |

En el marketplace B2C del Capítulo 1 aparecen además **vendedores** (quieren publicar catálogo sin latencia) y la **pasarela de pago** (contrato y PCI). No son usuarios de tu IDE, pero condicionan el diseño.

### Fuerzas

Las **fuerzas** son presiones simultáneas, a menudo contradictorias:

- Pico de 5 000 usuarios concurrentes en catálogo (rendimiento).
- Equipo de seis personas (operación simple).
- Inventario legacy que no aguanta más de N consultas/s (restricción).
- Campaña 11.11 en seis semanas (horizonte).

Una buena ADR nombra tres o cuatro fuerzas, no una sola. Si solo escribes “queremos ser modernos”, no hay contexto que defender dentro de un año.

### Restricciones frente a preferencias

El Capítulo 1 distinguió requisito, atributo de calidad y **restricción**. En gobierno:

- Una restricción **recorta** opciones (datos de pago no salen de la región; SAP es maestro de clientes).
- Una preferencia **se debate** (TypeScript vs. Go; un proveedor cloud vs. otro).

Tratar preferencias como restricciones es un error de gobierno: cierra el espacio sin evidencia. Tratar restricciones como preferencias es un riesgo legal u operativo.

### Horizonte temporal

Toda decisión tiene fecha de caducidad implícita. Pregunta:

- ¿Esto debe aguantar el próximo pico o los próximos tres años?
- ¿Podemos **revisarla** cuando el equipo crezca o el dominio se aclare?
- ¿Qué señal nos dirá que ya no vale?

```mermaid
flowchart TB
  fuerzas[Fuerzas del negocio]
  rest[Restricciones]
  stake[Stakeholders]
  horizonte[Horizonte]
  adr[ADR]
  fuerzas --> adr
  rest --> adr
  stake --> adr
  horizonte --> adr
```

## 3. Trade-offs y análisis ligero (ATAM)

No se puede maximizar latencia, coste, autonomía de equipos y simplicidad a la vez. El trabajo del arquitecto es **hacer visible** la compensación, no negarla.

### Árbol de utilidad

Un árbol de utilidad (idea tomada de ATAM, Bass et al.) ordena atributos y escenarios:

1. Elige 3–5 atributos relevantes **aquí** (no la lista completa ISO 25010).
2. Bajo cada atributo, escribe un escenario con medida (plantilla del Capítulo 1).
3. Puntúa importancia para negocio (H/M/L) y dificultad técnica (H/M/L).
4. Las celdas H/H son donde una decisión arquitectónica suele pagar.

Ejemplo para el marketplace en temporada alta:

| Atributo | Escenario | Importancia | Dificultad |
|----------|-----------|-------------|------------|
| Rendimiento catálogo | p95 menor que 400 ms con 5 000 concurrentes | Alta | Alta |
| Integridad de cobro | Ningún cobro duplicado; conciliación diaria | Alta | Media |
| Time-to-market | Nueva regla de envío en menos de una semana | Media | Baja |
| Coste infra | Factura cloud menor que X en mes valle | Media | Media |

El catálogo lento y el cobro correcto no se resuelven con el mismo patrón. Mezclarlos en una sola “arquitectura de microservicios” es un salto de nivel.

### Comparar opciones en la misma tabla

Para cada decisión, lista **opciones reales** que el equipo podría implementar en el horizonte dado. Descarta fantasías (“reescribir el legacy en un mes”).

| Opción | Rendimiento | Operación | Coste | Riesgo de stale data |
|--------|-------------|-----------|-------|----------------------|
| A. Solo PostgreSQL + índice | Bajo en pico | Baja | Bajo | Nulo |
| B. Réplica de lectura | Medio | Media | Medio | Bajo |
| C. Redis de listados + invalidación | Alto | Media–alta | Medio | Hasta 60 s |
| D. Microservicio de catálogo | Alto a largo plazo | Alta | Alto | Depende del diseño |

En el mini-ADR del Capítulo 1 se eligió C. Este capítulo exige **mostrar** esa tabla, no solo el ganador.

### ATAM ligero (sin ceremonia)

ATAM completo es un workshop de días. Un ATAM ligero de 90 minutos basta para decisiones de equipo:

1. Recuerda el contexto y el árbol de utilidad (15 min).
2. Cada opción se presenta con un diagrama C4 de contenedores o de flujo (10 min por opción, máximo tres opciones).
3. Se recorren los escenarios H/H: ¿esta opción los cumple? ¿qué se degrada?
4. Se registra el ADR con deudas aceptadas.

```mermaid
flowchart LR
  arbol[Arbol de utilidad]
  opciones[Tres opciones]
  escenarios[Escenarios H/H]
  adr[ADR y deudas]
  arbol --> opciones --> escenarios --> adr
```

No hace falta un comité externo. Hace falta que alguien **escriba** lo que se decidió y lo que se pospuso.

## 4. Del mini-ADR al ADR completo

La plantilla de cinco líneas del Capítulo 1 sigue siendo válida para decisiones locales. Cuando la decisión cruza equipos, datos o cumplimiento, el registro se amplía.

### Campos de un ADR

| Campo | Qué incluye | Anti-patrón |
|-------|-------------|-------------|
| **Identificador y título** | ADR-012 Caché de catálogo | “Mejoras de performance” |
| **Estado** | propuesta / aceptada / deprecada / sustituida por ADR-0xx | Dejar “propuesta” un año |
| **Contexto** | Fuerzas, stakeholders, restricciones, horizonte | Copiar el backlog entero |
| **Decisión** | Qué se hace, en una o dos frases | Lista de tecnologías sin verbo |
| **Alternativas** | Al menos dos, con por qué se descartan | “No había otra” |
| **Consecuencias** | Ganancias, costes, deuda, trabajo pendiente | Solo beneficios |
| **Escenarios cubiertos** | Medidas que esta decisión pretende sostener | “Será más rápido” |
| **Revisión** | Fecha o señal para reabrir | Nunca |

### Ejemplo: ADR-012 Caché de catálogo (marketplace)

**Estado:** aceptada (revisar tras el 11.11).

**Contexto:** en rebajas, 5 000 usuarios concurrentes en búsqueda y listados; PostgreSQL primario satura I/O; el inventario legacy ya limita stock en tiempo real. Producto prioriza conversión del catálogo; operaciones puede sostener Redis; seguridad exige que precios no se filtren a un CDN público sin control de sesión.

**Decisión:** caché de lectura en Redis para listados y búsquedas populares, con TTL de 60 s e invalidación al publicar un cambio de precio. El checkout **no** lee esta caché para el precio final: consulta PostgreSQL (y stock al legacy con timeout).

**Alternativas:**

- Réplica de lectura sola: en picos históricos no bastó.
- CDN de HTML completo: complica precios personalizados y sesión.
- Extraer un microservicio de catálogo ahora: el equipo no opera orquestación (Capítulo 3) y el dominio aún se explora.

**Consecuencias:** p95 de listados baja; se acepta staleness de hasta 60 s en tarjetas de producto; hay que diseñar invalidación y observabilidad de hit ratio (Capítulo 10); aparece un nuevo modo de fallo (Redis caído: degradar a PostgreSQL).

### Mini-ADR vs. ADR

| | Mini-ADR (Cap. 1) | ADR (este capítulo) |
|--|-------------------|---------------------|
| Uso | Decisión de un equipo, un sprint | Decisión que sobrevive a las personas |
| Longitud | Cinco líneas | Una o dos páginas |
| Alternativas | Una frase | Tabla o viñetas con trade-off |
| Gobierno | Informal | Estado, revisión, enlace a C4 |

Ambos conviven. No todo merece un ADR largo: YAGNI también aplica a documentación.

```typescript
// La decision "el checkout no lee Redis para el precio"
// se refleja en el codigo como un puerto distinto
interface CatalogReadCache {
  listPopular(query: ListQuery): Promise<ProductCard[]>;
}

interface CheckoutPricing {
  quote(cart: Cart): Promise<Money>; // PostgreSQL, no cache
}
```

## 5. Gobierno: quién decide y cómo se revisa

Gobierno no es “el arquitecto firma todo”. Es el conjunto de **acuerdos** que evitan dos extremos: anarquía (cada PR inventa un estilo) y cuello de botella (nada se mueve sin una reunión).

### Quién decide

Un modelo práctico para un producto como el marketplace:

| Tipo de decisión | Quién propone | Quién acepta | Quién se informa |
|------------------|---------------|--------------|------------------|
| Local a un módulo | El equipo dueño | El equipo dueño | Slack / ADR corto |
| Cruza dos módulos | Equipos implicados | Facilitación arquitectura | Changelog de ADRs |
| Datos maestros, identidad, pagos | Equipo + seguridad | Arquitectura + compliance | Dirección técnica |
| Estilo de despliegue (Caps. 3, 6) | Arquitectura + ops | Dirección técnica | Toda ingeniería |

La **Ley de Conway** (Capítulo 3) avisa: si solo un comité decide, el sistema se parecerá al organigrama del comité, no a los bounded contexts.

### Fitness functions

Una **fitness function** (término popularizado por Ford, Richards et al.) es una prueba automática o semiautomática de que una propiedad arquitectónica sigue en pie:

- El checkout no importa `CatalogReadCache`.
- Ningún servicio llama al inventario legacy sin timeout.
- El grafo de módulos no introduce ciclos entre `catalog` y `billing`.

No sustituyen al ADR: detectan **deriva**. El ADR dice “aceptamos staleness de 60 s”; la fitness function falla si alguien sube el TTL a un día “porque había un bug”.

```yaml
# Idea de gate (CI): no es un producto concreto
fitness:
  - name: checkout_sin_cache_de_listados
    check: grep -L CatalogReadCache src/checkout
  - name: timeout_legacy_stock
    check: inventory_client.timeout_ms <= 200
```

El Capítulo 10 conectará estas funciones con SLOs y calidad continua. Aquí basta con saber que el gobierno **sin** señales automáticas se convierte en auditorías tardías.

### Deuda aceptada vs. deuda accidental

Toda ADR de verdad acepta algo. Esa es **deuda deliberada**: se nombra, se fecha y se asigna un disparador (“tras 11.11 medimos hit ratio; si es menor que 70 %, revisamos”).

La **deuda accidental** aparece cuando nadie escribió el trade-off: un atajo en un viernes que se volvió plataforma. El gobierno no la elimina; la hace visible en el mismo registro.

![Figura 2.1 — Ciclo de una decision: contexto, opciones, ADR y revision; el contexto nuevo reabre el ciclo.](imagenes/fig02_ciclo_adr.svg)

## 6. Registro, visibilidad y anti-patrones

### Dónde viven los ADRs

Opciones habituales (elige una y sé constante):

- Carpeta `docs/adr/` en el repositorio del sistema (cerca del código).
- Wiki con enlace desde el README.
- Este cuaderno, en laboratorios y apéndices, para formación.

Lo que falla: ADRs en un Drive que nadie busca y PRs que contradicen el texto.

### Estados y ciclo de vida

```mermaid
stateDiagram-v2
  direction LR
  [*] --> Propuesta
  Propuesta --> Aceptada: consenso o autoridad
  Propuesta --> Rechazada: no se implementa
  Aceptada --> Deprecada: ya no se recomienda
  Aceptada --> Sustituida: nuevo ADR
  Deprecada --> Sustituida: reemplazo formal
```

Un ADR **sustituido** no se borra: explica la historia. Borrar el contexto es repetir el error original.

### Anti-patrones de decisión

- **Arquitectura por PowerPoint:** diagramas sin consecuencias ni dueños.
- **Decisiones zombi:** aceptadas y nunca implementadas.
- **Reversa silenciosa:** el código hace lo contrario y nadie actualiza el estado.
- **Comité para nombrar variables:** gobierno aplicado al nivel equivocado.
- **“Best practice” sin medida:** se copia un patrón de conferencia sin escenario de calidad.

### Relación con capítulos posteriores

Las ADRs de este capítulo alimentan elecciones de **estilo** (Capítulo 3), **eventos** (Capítulo 4), **APIs** (Capítulo 5) y **plataforma** (Capítulos 6–7). El gobierno de seguridad y observabilidad (Capítulos 9–10) añade restricciones y fitness functions. El Capítulo 12 pedirá un paquete: C4 + ADRs + SLOs.

## 7. Tres decisiones del marketplace (hilo conductor)

Para no dejar el método en abstracto, el cuaderno usará estas tres decisiones como referencia. Puedes reabrirlas en capítulos siguientes.

### ADR-010 Autenticación

- **Contexto:** compradores y vendedores; soporte necesita impersonación auditada; no hay equipo de identidad.
- **Decisión:** IdP externo (OIDC) + API valida JWT; sesiones de soporte con paso extra.
- **Alternativa descartada:** usuarios y passwords solo en PostgreSQL (cumple peor rotación y MFA).
- **Consecuencia:** dependencia del IdP; circuit breaker y caché de JWKS (Capítulos 4 y 9).

### ADR-012 Caché de catálogo

Ya desarrollada en la sección 4. Sigue siendo el ejemplo de rendimiento vs. frescura.

### ADR-018 Checkout síncrono con eventos de notificación

**Estado: provisional.** El Capítulo 4 la **sustituye** cuando fija el invariante de stock. Aquí solo acota UX de cobro frente a notificaciones.

- **Contexto:** el cobro debe ser inmediato para el comprador; el correo y el aviso al vendedor pueden esperar; el inventario legacy es frágil.
- **Decisión (Cap. 2):** cobro síncrono con la pasarela (timeout estricto); `OrderPlaced` a una cola para notificaciones. La reserva de stock se **deja abierta**: asíncrona con compensación es una hipótesis, no el diseño final.
- **Alternativa descartada:** todo el checkout por eventos (peor UX de “¿se cobró?”).
- **Consecuencia:** hay un camino síncrono crítico (cobro) y un camino asíncrono (correo, aviso al vendedor). **No cierres stock aquí:** el Capítulo 4 decide si se reserva **antes** de capturar o se cobra y se compensa. Las ADRs no se borran: se sustituyen (sección 6).

Estas tres ADRs **no** cierran el diseño: acotan. El Capítulo 3 decidirá si viven en un monolito modular; el 4, el orden cobro/stock; el 5, cómo se exponen.

## Resumen del capítulo

1. Una decisión arquitectónica es cara de revertir porque mueve contratos, datos y operación, no solo código local.
2. El contexto (stakeholders, fuerzas, restricciones, horizonte) hace defendible la elección un año después.
3. Los trade-offs se analizan con escenarios medibles y tablas de opciones del mismo nivel.
4. Un ATAM ligero de 90 minutos basta para la mayoría de decisiones de producto.
5. El mini-ADR del Capítulo 1 escala a un ADR con estado, alternativas, consecuencias y fecha de revisión.
6. Gobierno es quién decide qué tipo de cambio, no un sello en cada PR.
7. Las fitness functions detectan deriva; no sustituyen el texto de la decisión.
8. La deuda deliberada se nombra; la accidental se vuelve visible cuando se escribe el ADR tarde.
9. Los ADRs no se borran: se deprecan o se sustituyen.
10. El marketplace arrastra ADR-010, ADR-012 y ADR-018 (esta última **provisional** hasta el Capítulo 4, donde se sustituye el orden cobro/stock).

## Preguntas de repaso

1. ¿Qué hace que una elección sea arquitectónica y no de implementación? Pon un ejemplo de cada una en un sistema que conozcas.
2. Nombra tres stakeholders del marketplace y una fuerza de cada uno que podría chocar con las otras.
3. ¿En qué se diferencia una restricción de una preferencia? ¿Qué pasa si las intercambias?
4. Dibuja un árbol de utilidad mínimo (tres atributos, un escenario cada uno) para “publicar un producto nuevo”.
5. ¿Por qué comparar “microservicios” con “Redis” es un error de nivel?
6. Completa los campos que le faltan a esta mini-ADR para convertirla en ADR: “Usamos Kafka porque es estándar de la industria.”
7. ¿Quién debería aceptar una decisión que cambia el maestro de identidad? ¿Quién solo se informa?
8. Define fitness function con tus palabras y pon un ejemplo comprobable en CI.
9. ¿Qué información se pierde si borras un ADR sustituido?
10. En ADR-018, ¿qué atributo de calidad gana el cobro síncrono y cuál se empuja a los eventos?

## Laboratorio práctico: registrar decisiones del marketplace

**Objetivo:** pasar de la mini-ADR del Capítulo 1 a un registro de gobierno mínimo, con trade-offs visibles.

### Pasos

1. **Recupera el contexto C4** del laboratorio del Capítulo 1 (o el marketplace B2C de ejemplo). Lista stakeholders y tres fuerzas actuales.

2. **Árbol de utilidad**  
   Elige tres atributos. Escribe un escenario por atributo con medida. Marca importancia y dificultad.

3. **Tres ADRs** (una página cada uno, o la plantilla de la sección 4):
   - Caché o lectura del catálogo (puedes partir de ADR-012 y **cambiarla** si tu contexto es otro).
   - Autenticación o identidad.
   - Síncrono vs. eventos en un flujo (checkout, alta de vendedor o devolución).

4. **Gobierno**  
   Para cada ADR, indica quién acepta, quién se informa y **una** fitness function o señal de revisión.

5. **Deuda aceptada**  
   En cada ADR, una frase de la forma: “Aceptamos X hasta que ocurra Y.”

### Criterios de autoevaluación

- [ ] Ningún ADR dice solo “best practice” sin escenario ni medida.
- [ ] Cada ADR incluye al menos dos alternativas descartadas con un motivo.
- [ ] Las tres decisiones no se contradicen entre sí (si lo hacen, documentas cuál manda).
- [ ] Hay un disparador de revisión (fecha, métrica o evento de negocio).
- [ ] Identificas al menos una deuda deliberada por ADR.

Entrega sugerida: `docs/adr/ADR-010.md`, `ADR-012.md`, `ADR-018.md` (o equivalentes) más un párrafo de gobierno en el README del repo.

### Ejemplo trabajado (referencia breve)

**Fuerzas:** pico 11.11, equipo de seis, inventario legacy lento, pasarela externa.

**Árbol:** rendimiento de catálogo (H/H), integridad de cobro (H/M), simplicidad operativa (H/L).

**ADR-012:** Redis para listados, TTL 60 s; checkout sin caché; alternativa réplica insuficiente; revisión post-campaña si hit ratio menor que 70 %.

**ADR-010:** OIDC; alternativa usuarios locales; fitness: todas las rutas de checkout exigen JWT válido.

**ADR-018 (provisional):** cobro síncrono + `OrderPlaced` para correo y aviso al vendedor; stock **no cerrado** (el Capítulo 4 sustituye esta ADR); alternativa checkout 100 % asíncrono rechazada por UX.

Sustituye números y tecnologías por las de tu sistema real cuando hagas el laboratorio.

## Glosario

| Término | Definición breve |
|---------|------------------|
| **ADR** | Architecture Decision Record: registro de una decisión, su contexto y consecuencias. |
| **ATAM** | Método de análisis de trade-offs de arquitectura (escenarios y sensibilidad). |
| **Árbol de utilidad** | Jerarquía de atributos y escenarios para priorizar qué analizar. |
| **Consecuencia** | Efecto aceptado de una decisión: beneficio, coste o deuda. |
| **Contexto** | Fuerzas, stakeholders, restricciones y horizonte que hacen racional una opción. |
| **Deuda accidental** | Atajo no registrado que se volvió estructura. |
| **Deuda deliberada** | Coste aceptado a cambio de un beneficio, con disparador de revisión. |
| **Deriva arquitectónica** | El sistema deja de cumplir las decisiones documentadas. |
| **Estado del ADR** | propuesta, aceptada, deprecada o sustituida. |
| **Fitness function** | Comprobación repetible de una propiedad arquitectónica. |
| **Fuerza** | Presión de negocio, técnica u organizacional que empuja el diseño. |
| **Gobierno** | Acuerdos sobre quién decide qué y cómo se revisa. |
| **Horizonte** | Periodo durante el cual se espera que la decisión siga válida. |
| **Mini-ADR** | Registro de cinco campos para decisiones locales (Capítulo 1). |
| **Opción** | Alternativa comparable dentro del mismo nivel de diseño. |
| **Revisión** | Momento o señal para reabrir una ADR. |
| **Stakeholder** | Parte interesada que gana o paga el coste de la decisión. |
| **Trade-off** | Compensación explícita entre atributos o objetivos. |
| **Táctica** | Mecanismo concreto para mejorar un atributo (caché, réplica, etc.). |

## Lecturas recomendadas

- Michael Nygard — [Documenting architecture decisions](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions) (plantilla clásica de ADR).
- Len Bass, Paul Clements, Rick Kazman — *Software Architecture in Practice* (ATAM, escenarios, sensibilidad).
- Neal Ford, Rebecca Parsons, Patrick Kua — *Building Evolutionary Architectures* (fitness functions).
- Mark Richards, Neal Ford — *Fundamentals of Software Architecture* (trade-offs y características de arquitectura).
- Thoughtworks — [Architecture Decision Records](https://www.thoughtworks.com/radar/techniques/lightweight-architecture-decision-records) (ADRs ligeros en el Radar).

**Anterior:** [Capítulo 1](capitulo_01.md) — Introducción a la arquitectura de software y principios de diseño

**Siguiente:** [Capítulo 3](capitulo_03.md) — Monolito, monolito modular y microservicios
