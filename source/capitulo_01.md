---
chapter: 1
part: fundamentos
status: complete
---

# Cap. 1: Introducción a la arquitectura de software y principios de diseño

## Objetivos de aprendizaje

Al terminar este capítulo deberías poder:

- Explicar qué es la arquitectura de software y en qué se diferencia del diseño detallado y de la implementación.
- Identificar **atributos de calidad** relevantes y formular **escenarios** que orienten decisiones.
- Aplicar principios de diseño (SOLID, DRY, KISS, YAGNI, separación de intereses) para evaluar o esbozar estructuras.
- Describir el sistema con **vistas** sencillas (introducción a C4: contexto y contenedores).
- Bajar a **C4 nivel 3** en un solo módulo y reescribir **anti-escenarios** de calidad (vagos, sin medida o que mezclan atributos).
- Distinguir requisitos funcionales, no funcionales y **restricciones**; redactar una mini decisión arquitectónica.
- Ubicar estilos y patrones en un mapa general sin confundir conceptos (profundización en capítulos posteriores).

## 1. ¿Qué es la arquitectura de software?

La **arquitectura de software** es el conjunto de estructuras necesarias para razonar sobre un sistema: qué piezas existen, cómo se relacionan, qué comportamiento emergen de esas relaciones y qué **decisiones** son costosas de revertir. No es un diagrama decorativo ni un documento que solo existe al inicio del proyecto; es la base que hace predecible el cambio.

En la práctica profesional, la arquitectura responde preguntas como:

- ¿Cómo dividimos responsabilidades para que equipos distintos puedan avanzar sin pisarse?
- ¿Dónde vivirán los datos y quién es dueño de cada conjunto?
- ¿Cómo equilibramos latencia, disponibilidad, coste y tiempo de entrega?
- ¿Qué tecnologías y estilos encajan con las restricciones del negocio y del legado?

### Arquitectura, diseño e implementación

| Aspecto | Arquitectura | Diseño (módulos/clases) | Implementación |
|--------|--------------|---------------------------|----------------|
| Horizonte temporal | Años o releases mayores | Semanas o sprints | Días |
| Tipo de decisiones | Particiones, integración, despliegue, datos | Patrones OO, APIs internas, modelos | Código, tests, configuración |
| Audiencia principal | Negocio, producto, operaciones, seguridad | Equipo de desarrollo | Desarrolladores en el IDE |
| Coste de cambio | Alto | Medio | Bajo–medio |

La arquitectura **restringe** el diseño: un diseño excelente dentro de una arquitectura inadecuada sigue siendo difícil de operar. A la inversa, sin diseño cuidadoso, una arquitectura razonable se degrada con el tiempo.

### Costo del cambio y comunicación

Las decisiones arquitectónicas son caras de deshacer porque afectan contratos entre equipos, infraestructura, datos y herramientas. Documentarlas (aunque sea de forma ligera) reduce malentendidos entre stakeholders técnicos y no técnicos. El Capítulo 2 profundiza en **contexto, trade-offs y gobierno** de esas decisiones.

### Analogía: cimentación, estructura y fachada

![Figura 1.1 — Tres capas apiladas: la fachada (implementación) descansa sobre el esqueleto (diseño), que a su vez se apoya en la cimentación (decisiones arquitectónicas).](imagenes/fig01_capas_arquitectura.svg)

Cambiar la fachada (refactor local) es habitual. Mover una pared (rediseñar un módulo) es posible con esfuerzo. Cambiar la cimentación (por ejemplo, de monolito a microservicios sin plan) puede equivaler a reconstruir.

### Rol del arquitecto o la arquitecta

No se trata solo de “dibujar cajas”. El rol combina:

- **Facilitación**: workshops, alineación con producto y operaciones.
- **Análisis de trade-offs**: hacer explícitas las compensaciones (no hay arquitectura perfecta).
- **Trazabilidad**: conectar requisitos y atributos de calidad con estructuras concretas.
- **Mentoría**: elevar el criterio del equipo sin convertirse en cuello de botella.

Un perfil útil es en forma de **T**: profundidad técnica en un dominio y amplitud para dialogar sobre datos, seguridad, entrega y negocio.

## 2. Vistas, estructuras y documentación ligera

Un mismo sistema se describe de varias maneras según la pregunta. Las **vistas** son proyecciones coherentes:

- **Módulos**: paquetes, librerías, bounded contexts (quién depende de quién).
- **Componentes y conectores**: servicios, colas, APIs (cómo fluye el trabajo).
- **Asignación / despliegue**: nodos, regiones, contenedores, bases de datos (dónde corre).

No hace falta documentar todo a la vez. Para un cuaderno o un proyecto pequeño, suele bastar con **contexto + contenedores + decisiones clave**.

![Figura 1.2 — Tres vistas del mismo sistema: módulos (estructura de código), componentes y conectores (comportamiento e integración) y despliegue (dónde corre cada pieza).](imagenes/fig02_vistas_arquitectura.svg)

### Introducción al modelo C4

**C4** (Context, Containers, Components, Code) propone cuatro niveles de zoom. En este capítulo usamos contexto y contenedores para el mapa del sistema, y componentes solo dentro de un módulo:

**Nivel 1 — Contexto**: el sistema como caja negra y sus actores externos.

<!-- figura: C4 contexto: tienda, pasarela e inventario -->
```mermaid
flowchart LR
  usuarioWeb[Usuario web]
  tienda["Tienda en linea (sistema)"]
  pasarela[Pasarela de pago]
  inventario[Inventario legacy]
  usuarioWeb -->|compra| tienda
  pasarela -->|cobra| tienda
  tienda -->|consulta stock| inventario
```

**Nivel 2 — Contenedores**: aplicaciones o servicios desplegables dentro del sistema.

<!-- figura: C4 contenedores: SPA, API, PostgreSQL y worker -->
```mermaid
flowchart LR
  usuario[Usuario]
  spa[SPA Web]
  api[API HTTP]
  db[(PostgreSQL)]
  cola[Cola de eventos]
  worker[Worker de envios]
  usuario --> spa --> api --> db
  api --> cola --> worker
```

Cada contenedor tiene una responsabilidad clara y puede evolucionar con cierta independencia. El nivel 4 (código) se deja en el repositorio. El nivel 3 (componentes) se usa **dentro de un solo contenedor o módulo** cuando hace falta explicar un flujo interno, no para inventariar todas las clases.

### C4 nivel 3 (componentes) de un módulo

El **nivel 3** abre un contenedor y muestra las piezas de software que colaboran dentro: componentes con una responsabilidad, puertos hacia otros módulos y el almacén que ese módulo escribe. No es un diagrama de clases ni un mapa de paquetes. Tampoco documentas todo el código: eliges **un** módulo cuyo flujo interno importa para un escenario de calidad o para una decisión.

En el marketplace B2C, el candidato natural es el módulo de **checkout** dentro de la API. El C4 de contenedores ya dijo “API HTTP” y “PostgreSQL”. El nivel 3 responde otra pregunta: cuando el comprador pulsa “Pagar”, ¿quién cotiza, quién lee el carrito y quién escribe el pedido?

Tres componentes bastan para esa pregunta:

| Componente | Responsabilidad | Qué no hace |
|------------|-----------------|-------------|
| **Cart** | Carga el carrito vivo, cantidades y `listingId` opacos | No calcula el total cobrable ni habla con la pasarela |
| **Pricing** | Recalcula el total con precios congelables, comisiones y reglas vigentes | No persiste el pedido ni marca “pagado” |
| **OrderWriter** | Confirma el agregado de pedido, guarda líneas con precio congelado y deja el intento de cobro al puerto de pagos | No envía correo ni abre SMTP |

Checkout **no** importa el modelo interno de catálogo. Pide un listing comprable por un puerto (`CatalogReader`). El cobro sale por `PaymentPort`. El stock, si entra en el flujo, sale por `StockPort` hacia el adaptador de inventario. Esos puertos son el puente con el Capítulo 3: el dominio queda en el centro; SQL, HTTP y la pasarela son adaptadores.

<!-- figura: Componentes del checkout: Cart, Pricing y OrderWriter -->
```mermaid
flowchart TB
  spa[SPA Web]
  cartComp[Cart]
  pricingComp[Pricing]
  orderWriter[OrderWriter]
  catalogPort[CatalogReader]
  payPort[PaymentPort]
  stockPort[StockPort]
  ordersDb[(schema orders)]
  spa -->|placeOrder| cartComp
  cartComp --> pricingComp
  pricingComp --> catalogPort
  pricingComp --> orderWriter
  orderWriter --> payPort
  orderWriter --> stockPort
  orderWriter --> ordersDb
```

Lee el diagrama así: la SPA no conoce `Pricing`. `Cart` no escribe `orders`. `OrderWriter` es el único que persiste el pedido. Si mañana extraes pagos a un servicio (Capítulo 4), cambias el adaptador de `PaymentPort`; no redibujas el C4 de contexto.

**Qué no entra en un C4-3 de este cuaderno:**

- Todas las clases, DTOs, validadores y helpers de la API.
- Redis, el ORM o el framework HTTP como si fueran componentes de dominio (Redis es un contenedor o un detalle de despliegue; el Capítulo 7 trata la caché como proyección).
- Un diagrama por cada módulo “porque C4 tiene cuatro niveles”. Catálogo, envíos y notificaciones pueden quedarse en el nivel 2 hasta que un escenario o un recorte lo exija.

El criterio es el mismo de **just enough architecture**: el nivel 3 se dibuja cuando alguien necesita razonar sobre un cambio interno (quién recalcula el total, quién puede marcar pagado) y el nivel 2 ya no alcanza. Si el diagrama de componentes tiene veinte cajas y ninguna responsabilidad en una frase, has bajado al código sin ganar arquitectura.

Un mini-ejercicio útil: toma el escenario “checkout p95 menor que 500 ms”. Pregunta qué componente está en el camino crítico. Si `Pricing` llama a catálogo en serie por cada línea y `OrderWriter` espera el correo, el C4-3 ya señala el acoplamiento. El Capítulo 10 partirá esos milisegundos; aquí basta con ver **quién** está en el camino.

### Qué documentar y qué dejar en el código

| Documentar en el cuaderno / wiki | Dejar en repositorio (código, IaC, OpenAPI) |
|----------------------------------|---------------------------------------------|
| Contexto y contenedores actualizados | Contratos de API versionados |
| Atributos de calidad y escenarios críticos | Pipelines CI/CD, manifiestos K8s |
| Decisiones arquitectónicas (mini-ADR) | Tests de integración y contract tests |
| Riesgos y deuda técnica conocida | README de cada servicio |

El objetivo es **just enough architecture**: suficiente para orientar sin duplicar lo que el código ya expresa.

## 3. Atributos de calidad y trade-offs

Los requisitos no funcionales se organizan en **atributos de calidad** (alineados con familias como ISO/IEC 25010): disponibilidad, rendimiento, escalabilidad, seguridad, mantenibilidad, observabilidad, portabilidad, coste, etc. La arquitectura existe en gran parte para **satisfacer y equilibrar** esos atributos.

### Plantilla de escenario de calidad

Un escenario hace concreto un atributo:

| Campo | Ejemplo |
|-------|---------|
| **Fuente** | Usuario autenticado |
| **Estímulo** | 10 000 peticiones/min en hora pico |
| **Artefacto** | API de catálogo |
| **Respuesta** | Latencia estable, sin degradar checkout |
| **Medida** | p95 < 300 ms; error rate < 0,1 % |

Redactar tres escenarios por sistema crítico suele revelar más que una lista genérica de “debe ser escalable”.

### Anti-ejemplos: escenarios que no orientan una decisión

Un escenario mal escrito parece un requisito y no se puede comprobar. En revisión de arquitectura aparecen tres fallos recurrentes. Ninguno es “poco literario”: los tres impiden elegir caché, réplica, cola o módulo.

**1. Escenario vago.** “El sistema debe ser rápido.” No hay fuente, ni estímulo, ni artefacto. Rápido para quién: ¿el comprador en la ficha, el vendedor al publicar, el worker de correos? Sin esas piezas, cada stakeholder imagina un número distinto y el equipo optimiza lo que duele esta semana.

**2. Escenario sin medida.** “En rebajas, 5 000 usuarios concurrentes en catálogo; la búsqueda debe responder bien, sin degradar el checkout.” Hay fuente, estímulo y artefacto, pero la respuesta es un adjetivo. “Bien” no distingue p95 de 400 ms de p95 de 2 s. Tampoco dice qué error rate se acepta. Un escenario sin medida no puede fallar: siempre “casi se cumple”.

**3. Escenario que mezcla tres atributos.** “El checkout debe ser rápido, seguro y fácil de mantener, con p95 menor que 500 ms, JWT en todas las rutas y módulos sin ciclos.” Hay una medida de rendimiento escondida entre seguridad y mantenibilidad. Si el p95 se cumple y un módulo importa `catalog.internal`, ¿el escenario pasó o falló? Mezclar atributos produce un ticket eterno: nadie sabe qué prueba ejecutar.

La tabla contrasta cada anti-ejemplo con una reescritura usable. Las reescrituras no son las únicas válidas; son **comprobables**.

| Anti-ejemplo | Por qué no sirve | Reescritura (un atributo, una medida) |
|--------------|------------------|----------------------------------------|
| “Debe ser rápido.” | Sin fuente, estímulo ni artefacto | Fuente: comprador anónimo. Estímulo: 5 000 concurrentes en búsqueda. Artefacto: API de catálogo. Respuesta: listados estables. Medida: p95 menor que 400 ms; error menor que 0,1 %. |
| “La búsqueda debe responder bien.” | Hay contexto, no hay umbral | Misma fuente y estímulo; medida: p95 menor que 400 ms **y** el p95 de `POST /checkout` no sube más de 50 ms respecto a la hora valle. |
| “Checkout rápido, seguro y mantenible.” | Tres atributos, un solo veredicto | Tres escenarios: (rendimiento) p95 de checkout menor que 500 ms; (seguridad) 100 % de rutas de cobro rechazan petición sin JWT válido; (mantenibilidad) un test de arquitectura falla si checkout importa tablas de catálogo. |

Reglas prácticas al revisar un escenario:

- **Un atributo por escenario.** Si aparecen dos medidas de familias distintas, parte el texto.
- **La medida es un umbral o un criterio binario.** Percentil, tasa de error, “todas las rutas”, “cero JOIN cruzados”. “Mejorar la experiencia” no es medida.
- **El artefacto es una pieza nombrable.** “El sistema” es demasiado grande; “API de catálogo” o “módulo checkout” sí se puede instrumentar.
- **El escenario no prescribe la táctica.** “Usar Redis” es una decisión (Capítulo 2). El escenario dice qué debe seguir siendo cierto si Redis entra o no.

El Capítulo 10 retomará el rendimiento con presupuestos de p95. El Capítulo 13 convertirá algunas de estas medidas en SLO. Aquí el trabajo es más modesto: si no puedes marcar el escenario como pasado o fallido en un ensayo, todavía no es un escenario.

Un anti-ejemplo frecuente en el marketplace es “el catálogo debe aguantar el 11.11”. El 11.11 es un **horizonte**, no una medida. Reescribe: fuente comprador; estímulo pico histórico más un 20 %; artefacto listados y búsqueda; medida p95 y error rate; y una frase de no-regresión sobre checkout. Con eso ya puedes discutir si basta caché (ADR-012 del Capítulo 2) o hace falta otra táctica.

### Trade-offs frecuentes

No se puede maximizar todo. La tabla resume tensiones típicas y decisiones arquitectónicas asociadas (no reglas absolutas):

| Dimensión | Si priorizas bajo… | Si priorizas alto… | Decisión arquitectónica típica |
|-----------|-------------------|--------------------|---------------------------------|
| Rendimiento | Menos capas, menos serialización | Latencia mínima | Caché, CDN, lectura desnormalizada |
| Disponibilidad | Ventanas de mantenimiento | 99,9 %+ | Réplicas, failover, despliegue gradual |
| Escalabilidad | Una instancia grande | Crecimiento horizontal | Stateless, partición de datos |
| Seguridad | Confianza en perímetro | Zero trust | mTLS, identidad por servicio, mínimo privilegio |
| Mantenibilidad | Entrega rápida inicial | Cambios seguros a largo plazo | Módulos claros, pruebas de contrato |
| Observabilidad | Logs mínimos | Diagnóstico en producción | Trazas, métricas, correlación de peticiones |
| Coste | Infraestructura fija | Elasticidad | Serverless/autoscaling vs reservas |
| Time-to-market | Un solo despliegue | Equipos autónomos | Monolito modular primero; microservicios cuando duela el acoplamiento |

El Capítulo 2 enlazará estos trade-offs con **gobierno** y registro formal de decisiones.

## 4. Principios de diseño

Los principios no sustituyen el juicio contextual, pero dan un lenguaje común para revisar diseños. Varios provienen de la programación orientada a objetos; siguen siendo útiles en servicios, funciones y pipelines.

### SOLID (Robert C. Martin)

**S** — *Single Responsibility*. Una unidad de software debería tener una razón principal para cambiar.

```typescript
// Evitar: una clase que factura Y envía correos Y persiste en BD
class OrderService {
  charge(order: Order) { /* pasarela */ }
  sendReceipt(order: Order) { /* SMTP */ }
}

// Preferir: responsabilidades separadas inyectadas
class CheckoutFacade {
  constructor(
    private billing: BillingPort,
    private notifications: NotificationPort,
  ) {}
}
```

**O** — *Open/Closed*. Abierto a extensión, cerrado a modificación. Nuevos comportamientos sin editar código estable.

```typescript
interface DiscountRule {
  applies(cart: Cart): boolean;
  amount(cart: Cart): Money;
}

// Nueva regla = nueva clase, sin tocar el motor de precios
```

**L** — *Liskov Substitution*. Los subtipos deben poder sustituir a sus bases sin romper expectativas.

```typescript
// Mal: Square extends Rectangle y rompe setWidth/setHeight
// Bien: tipos que honran el contrato que los clientes usan
```

**I** — *Interface Segregation*. Interfaces pequeñas y específicas mejor que una “interfaces gorda”.

```typescript
interface Readable { read(id: string): Promise<Order>; }
interface Writable { save(order: Order): Promise<void>; }
// Un reporte solo necesita Readable
```

**D** — *Dependency Inversion*. Depender de abstracciones, no de implementaciones concretas.

```typescript
interface PaymentGateway { charge(amount: Money): Promise<Receipt>; }
// El dominio no importa si es Stripe o Adyen
```

Martin Fowler ha divulgado y conectado muchas de estas ideas con prácticas ágiles; el acrónimo SOLID se atribuye a **Uncle Bob** (Robert C. Martin).

### DRY, KISS, YAGNI

- **DRY** (*Don't Repeat Yourself*): una sola fuente de verdad para reglas de negocio y configuración. Ojo: duplicar por error es malo; a veces **copiar dos veces** antes de abstraer evita acoplamientos prematuros.
- **KISS**: la solución más simple que cumpla los atributos de calidad acordados.
- **YAGNI** (*You Aren't Gonna Need It*): no construir flexibilidad especulativa que nadie pidió en requisitos ni escenarios.

### Separación de intereses, cohesión y acoplamiento

- **Separación de intereses**: UI, dominio, infraestructura y orquestación no deben mezclarse sin necesidad.
- **Alta cohesión**: elementos que cambian juntos viven juntos.
- **Bajo acoplamiento**: contratos estables y dependencias dirigidas reducen el radio de explosión de un cambio.

### Errores frecuentes

- **Sobre-abstracción**: capas y fábricas para un CRUD que no lo necesita.
- **Microservicios por moda** sin dolor de acoplamiento organizacional o técnico real (ver Capítulo 4).
- **Ignorar atributos de calidad** hasta el primer incidente en producción.

## 5. Requisitos, restricciones y contexto

| Tipo | Qué describe | Ejemplo |
|------|----------------|--------|
| **Funcional** | Comportamiento observable | “El usuario puede devolver un pedido en 30 días” |
| **No funcional / calidad** | Cómo debe comportarse el sistema | “Checkout p95 < 500 ms” |
| **Restricción** | Límite no negociable o muy costoso de mover | “Datos de salud solo en región EU”, “SAP es sistema maestro de clientes” |

Las restricciones suelen **recortar** el espacio de diseño más que los requisitos funcionales.

### Vista previa: mini registro de decisión arquitectónica

Antes del marco completo del Capítulo 2, puedes usar esta plantilla de cinco líneas:

1. **Contexto**: situación y fuerzas (requisitos, restricciones, riesgo).
2. **Decisión**: qué elegimos (estructura, tecnología, estilo).
3. **Alternativas**: qué descartamos y por qué en una frase.
4. **Consecuencias**: beneficios, costes, deuda aceptada.
5. **Estado**: propuesta / aceptada / sustituida.

Ejemplo mínimo:

- *Contexto*: pico de ventas 11.11, catálogo lento bajo carga.
- *Decisión*: caché de lectura en Redis delante de PostgreSQL para listados.
- *Alternativas*: réplica de lectura solo — insuficiente para picos extremos.
- *Consecuencias*: menor latencia; riesgo de staleness; invalidación a diseñar.
- *Estado*: aceptada.

## 6. Panorama de estilos arquitectónicos

Un **estilo** es una familia de estructuras (topología, tipos de conectores, reglas de despliegue). No es lo mismo que un **patrón** (solución recurrente a un problema local) ni una **táctica** (acción para mejorar un atributo, p. ej. replicación para disponibilidad).

| Estilo | Idea breve | Cuándo suele encajar | Riesgos / profundizar en |
|--------|------------|----------------------|---------------------------|
| **Monolito** | Una unidad desplegable | MVP, equipo pequeño, dominio aún explorándose | Acoplamiento interno si crece sin módulos — Cap. 4 |
| **Capas / hexagonal** | Dominio en el centro, puertos y adaptadores | Claridad de responsabilidades, testabilidad | Capas “pasivas” que solo delegan — Cap. 3 (DDD y hexagonal) |
| **Monolito modular** | Un despliegue, límites estrictos entre módulos | Puente hacia equipos autónomos sin operar 50 servicios — Cap. 4 |
| **Microservicios** | Servicios desplegables independientes | Escalado heterogéneo, equipos alineados a dominios | Complejidad operativa, consistencia distribuida — Cap. 4 |
| **Orientado a eventos** | Publicación/suscripción, log de eventos | Desacoplamiento temporal, auditoría | Consumidores idempotentes, esquemas evolutivos — Cap. 5 |
| **Serverless / FaaS** | Ejecución por invocación | Carga variable, tareas cortas | Cold start, límites de vendor — Cap. 9 |

Elegir estilo es un **trade-off organizacional y técnico**, no un premio de popularidad. Muchos productos maduros empiezan monolito modular y solo particionan donde el dolor lo justifica.

Tres capítulos posteriores completan este panorama sin sustituirlo. El **Capítulo 3** trata el diseño de dominio: lenguaje ubicuo, contextos delimitados y arquitectura hexagonal. Ahí se decide **qué** es un módulo (catálogo frente a checkout) antes de discutir si ese módulo se despliega solo. El **Capítulo 7** trata los datos: dueño de escritura, caché frente a sistema de registro, frescura y restore. Un estilo “con Redis” no es una arquitectura de datos si nadie sabe quién escribe `listings`. El **Capítulo 10** trata rendimiento, capacidad y coste: el escenario de p95 del catálogo se convierte en presupuesto de milisegundos, réplicas y euros por pedido. Este capítulo solo pide que elijas el estilo con un escenario; esos tres capítulos dan el límite de dominio, el mapa de datos y la cuenta de capacidad.

| Preocupación que el estilo no cierra | Dónde se profundiza |
|--------------------------------------|---------------------|
| Límites de dominio, puertos y lenguaje | Capítulo 3 — DDD y hexagonal |
| Dueño de datos, caché, réplica, restore | Capítulo 7 — arquitectura de datos |
| p95, saturación, coste por camino | Capítulo 10 — rendimiento y coste |

## 7. Patrones: vista previa

Un **patrón arquitectónico o de integración** documenta un problema recurrente y una solución probada en un contexto dado. En capítulos posteriores verás catálogos más amplios (mensajería, sagas, API gateways, etc.).

### Circuit Breaker (resiliencia)

En llamadas remotas, fallos en cascada pueden tumbar todo el sistema. Un **circuit breaker** envuelve la llamada y cambia de comportamiento según el historial de fallos:

| Estado | Comportamiento |
|--------|----------------|
| **Cerrado** | Tráfico normal; cuenta fallos |
| **Abierto** | Falla rápido sin saturar al dependiente |
| **Semiabierto** | Prueba limitada de recuperación |

<!-- figura: Estados del Circuit Breaker -->
```mermaid
stateDiagram-v2
  direction LR
  [*] --> Cerrado
  Cerrado --> Abierto: fallos superan umbral
  Abierto --> Semiabierto: tras timeout
  Semiabierto --> Cerrado: prueba exitosa
  Semiabierto --> Abierto: prueba fallida
```

<!-- figura: Secuencia del Circuit Breaker -->
```mermaid
sequenceDiagram
  autonumber
  participant C as Cliente
  participant CB as Circuit Breaker
  participant S as Servicio remoto
  C->>CB: solicitud
  activate CB
  CB->>S: reenvio
  activate S
  S--xCB: fallo
  deactivate S
  Note over CB: estado Abierto
  deactivate CB
  C->>CB: nueva solicitud
  activate CB
  CB-->>C: error rapido sin llamar a S
  deactivate CB
  C->>CB: solicitud tras timeout
  activate CB
  Note over CB: Semiabierto
  CB->>S: llamada de prueba
  activate S
  S-->>CB: respuesta OK
  deactivate S
  CB-->>C: respuesta
  deactivate CB
```

Parámetros típicos: umbral de fallos, tiempo en abierto, máximo de pruebas en semiabierto. Encaja con timeouts, reintentos con backoff y bulkheads. Detalle y combinación con eventos en el **Capítulo 5**.

## 8. Errores frecuentes en el marketplace

El C4, los escenarios y la mini-ADR de este capítulo se revisan juntos. En el hilo B2C —comprador, vendedor, pasarela, inventario legacy, soporte— los mismos fallos reaparecen aunque el equipo haya leído SOLID. No son faltas de redacción: impiden elegir caché, puerto o timeout. Esta sección no reescribe las anteriores; nombra el error, la causa y la corrección que el laboratorio puede comprobar.

| Error | Síntoma | Causa | Corrección |
|-------|---------|-------|------------|
| C4 de contexto con stores | El nivel 1 muestra PostgreSQL y Redis como cajas junto al comprador | Se dibuja el interior porque “así se entiende el sistema” | Contexto: comprador, vendedor, soporte, pasarela, inventario legacy. Stores en nivel 2 |
| Escenario sin medida | “El catálogo debe aguantar el 11.11” o “el checkout responde bien” | El horizonte de campaña se confunde con un umbral | Fuente, estímulo, artefacto y medida: p95 menor que 400 ms; error menor que 0,1 %; checkout sin degradar |
| Checkout que espera SMTP | p95 de `placeOrder` sube cuando el correo está lento | `OrderWriter` abre SMTP en el mismo request | El correo reacciona después; el C4-3 deja `OrderWriter` persistiendo el pedido, no enviando HTML |
| Precio de listado usado en el cobro | Un listing muestra 199 y el cobro toma ese número de Redis | La tarjeta cacheada se trata como verdad de checkout | ADR-012 (Capítulo 2): listados pueden ir 60 s atrasados; `CheckoutPricing.quote` lee PostgreSQL |
| Microservicios el día uno | Veinte cajas “para escalar” con un equipo de seis | El estilo se elige por moda, no por escenario | Monolito modular primero (Capítulo 4); extraer solo si duele PCI, on-call o escala |
| Circuit Breaker de tutorial | Timeout de 30 s hacia la pasarela; el comprador ve la SPA colgada | Se copia el patrón sin escenario ni parámetros | Timeout menor que el del cliente HTTP; fail-fast; ADR con umbral y tiempo en abierto |

El diagrama siguiente muestra el error de zoom: Redis y PostgreSQL no son actores. La corrección sube el C4 al nivel 1 de negocio y deja los stores para contenedores.

<!-- figura: Error de zoom: Redis y PostgreSQL en el C4 de contexto -->
```mermaid
flowchart LR
  comprador[Comprador]
  marketplace[Marketplace B2C]
  vendedor[Vendedor]
  pasarela[Pasarela de pago]
  legado[Inventario legacy]
  redisBox[(Redis)]
  pgBox[(PostgreSQL)]
  comprador -->|compra| marketplace
  vendedor -->|publica| marketplace
  marketplace -->|cobra| pasarela
  marketplace -->|reserva| legado
  marketplace -.->|error de zoom| redisBox
  marketplace -.->|error de zoom| pgBox
```

Lee las flechas punteadas como el fallo: si el contexto necesita un cilindro, todavía estás dibujando el interior. El nivel 1 nombra quién compra, quién publica y qué sistemas externos condicionan el diseño. Redis puede aparecer en contenedores cuando discutas ADR-012; nunca como persona u organización.

> **Detén y diseña.** Toma el C4 de contexto de tu entrega (o el del ejemplo A). Tacha cualquier cilindro, framework o cola. ¿Siguen visibles el comprador, el vendedor, la pasarela y el inventario legacy? Si al quitar Redis el diagrama deja de contar una historia de negocio, el zoom estaba en el nivel equivocado. Escribe un escenario de catálogo con medida y una frase: el checkout no lee esa caché.

### El 11.11 no es una medida

Producto dice “hay que aguantar el 11.11”. Arquitectura responde con un escenario: fuente comprador anónimo; estímulo pico histórico más un 20 %; artefacto API de catálogo; medida p95 menor que 400 ms y error menor que 0,1 %; no-regresión: el p95 de `POST /checkout` no sube más de 50 ms respecto a la hora valle. Con eso ya se discute si basta Redis (mini-ADR de la sección 5) o si hace falta otra táctica. Sin medida, cada stakeholder imagina un número distinto y el equipo optimiza lo que duele esta semana.

Un anti-ejemplo de la misma familia mezcla tres atributos: “checkout rápido, seguro y mantenible”. Pártelo. Rendimiento: p95 de checkout menor que 500 ms. Seguridad: el 100 % de rutas de cobro rechazan petición sin JWT válido (ADR-010). Mantenibilidad: un test de arquitectura falla si checkout importa `catalog.internal`. Tres veredictos, tres pruebas.

### OrderWriter no envía el correo

En el C4-3 de checkout, `Cart` carga el carrito, `Pricing` recalcula el total y `OrderWriter` persiste el pedido. Si `OrderWriter` también abre SMTP, el escenario de p95 menor que 500 ms queda rehén de un proveedor de correo. El síntoma en producción es un checkout “lento” el día que el SMTP degrada, aunque PostgreSQL y la pasarela estén sanos. La corrección es de responsabilidad: el pedido queda escrito; el aviso sale por un worker. El Capítulo 5 convertirá ese aviso en `OrderPaid` por outbox. Aquí basta con no meter el correo en el camino crítico del C4-3.

Nombres que ayudan en revisión: `CatalogReader` para el listing comprable, `PaymentPort` para el cobro, `StockPort` hacia el adaptador de inventario. Si el diagrama de componentes muestra `nodemailer` o el SDK de la pasarela como si fueran dominio, el nivel 3 bajó al código sin ganar arquitectura.

### Mini-ADR que no decide

“Usaremos Redis porque es buena práctica” no es una decisión. Faltan fuerzas (pico 11.11, inventario legacy lento), alternativa (réplica de lectura, solo índice) y deuda (staleness de 60 s en tarjetas). La mini-ADR usable del marketplace dice: listados en Redis con TTL de 60 s; checkout no lee esa caché; alternativa descartada: réplica sola, insuficiente en picos históricos. El Capítulo 2 convertirá ese texto en ADR-012 con hit ratio y fecha de revisión. En este capítulo el listón es más bajo y más estricto: si no hay alternativa descartada, todavía no hay decisión.

El mismo listón aplica al Circuit Breaker. Copiar tres estados sin timeout, umbral ni escenario (“pasarela lenta el 11.11”) deja el patrón en el dibujo. Escribe: timeout 2 s, umbral de fallos, tiempo en abierto; el catálogo anónimo no depende de ese breaker. El Capítulo 5 lo volverá obligatorio en el conector de cobro.

## Resumen del capítulo

1. La arquitectura define estructuras y decisiones difíciles de revertir; comunica entre negocio y tecnología.
2. Arquitectura, diseño e implementación operan en horizontes y costes de cambio distintos.
3. Las **vistas** (módulos, componentes, despliegue) y C4 contexto/contenedores dan un mapa compartido; el **C4 nivel 3** abre un solo módulo (por ejemplo checkout: Cart, Pricing, OrderWriter) sin documentar todo el código.
4. Los **atributos de calidad** y los **escenarios** hacen medible lo que “calidad” significa aquí; un escenario vago, sin medida o que mezcla tres atributos no orienta ninguna decisión.
5. Todo diseño implica **trade-offs**; nombrarlos evita discusiones circulars.
6. **SOLID**, DRY, KISS, YAGNI y separación de intereses guían revisiones de diseño con ejemplos concretos.
7. Requisitos, no funcionales y **restricciones** delimitan el espacio de soluciones; las mini-ADRs capturan decisiones.
8. Los **estilos** (monolito, eventos, etc.) se profundizan en capítulos 4–9; los **patrones** como Circuit Breaker complementan resiliencia distribuida.
9. El C4-3 se reserva a un flujo interno que el nivel 2 no explica; Redis, el ORM y el framework no son componentes de dominio.
10. El panorama de estilos apunta al Capítulo 3 (límites y hexagonal), al Capítulo 7 (datos) y al Capítulo 10 (rendimiento y coste): el estilo solo no cierra esas decisiones.

## Preguntas de repaso

1. ¿Qué tres preguntas respondería una buena descripción de arquitectura para un stakeholder no técnico?
2. ¿En qué se diferencia un requisito no funcional de una restricción? Pon un ejemplo de cada uno en un dominio que conozcas.
3. Redacta un escenario de calidad para “disponibilidad” de un servicio de login.
4. Explica con tus palabras el principio de inversión de dependencias y por qué ayuda en pruebas.
5. ¿Por qué DRY no significa “nunca repetir líneas de código”?
6. ¿Qué muestra el diagrama C4 de contexto que no debe mostrar el de contenedores?
7. Nombra dos trade-offs entre monolito y microservicios sin decir cuál es “mejor”.
8. ¿Cuáles son los tres estados del Circuit Breaker y qué problema evita el estado abierto?
9. ¿Qué información mínima incluirías en una mini-ADR sobre elegir una base de datos?
10. ¿Qué error común comete un equipo al elegir microservicios demasiado pronto?

## Laboratorio práctico: modelar el marketplace B2C (o un sistema que conoces)

**Objetivo**: aplicar vistas, atributos de calidad y una decisión documentada. **Por defecto usa el marketplace B2C** de este cuaderno: así el C4, las ADRs y los laboratorios de los capítulos 2–15 hablan del mismo sistema. Si tu curso o equipo trabaja otro producto, aplica la misma plantilla y anótalo en la mini-ADR.

### Pasos

0. **Caso**  
   Elige **(A) marketplace B2C del cuaderno** (recomendado) o **(B)** un sistema real que conozcas. El resto de pasos no cambia.

1. **C4 Nivel 1 — Contexto**  
   Dibuja el sistema como una caja, al menos dos actores humanos o sistemas externos y relaciones etiquetadas (por ejemplo “compra”, “notifica”). Si elegiste (A), parte del diagrama de ejemplo de más abajo.

2. **C4 Nivel 2 — Contenedores**  
   Descompón en 2–4 contenedores (web, API, base de datos, worker, etc.). Indica tecnología aproximada si la conoces.

3. **Tres atributos de calidad**  
   Elige tres (p. ej. rendimiento, seguridad, mantenibilidad). Escribe un escenario por atributo usando la plantilla de la sección 3.

4. **Mini-ADR**  
   Documenta una decisión real o hipotética (base de datos, autenticación, síncrono vs eventos) con los cinco campos de la sección 5.

### Criterios de autoevaluación

- [ ] El diagrama de contexto no muestra bases de datos ni frameworks internos.
- [ ] Cada contenedor tiene una responsabilidad que puedes explicar en una frase.
- [ ] Los escenarios incluyen **medida** cuantitativa o criterio verificable.
- [ ] La mini-ADR menciona al menos una alternativa descartada.
- [ ] Identificas un trade-off explícito (qué ganaste y qué perdiste).
- [ ] Dejaste escrito si el caso es el marketplace del cuaderno u otro sistema.

Entrega sugerida: sección en este cuaderno, wiki del equipo o archivo `imagenes/lab01-c4.md` con diagramas Mermaid (como en este capítulo).

### Ejemplo A — marketplace B2C

**Contexto C4**: un marketplace B2C con compradores, vendedores externos y equipo de soporte.

<!-- figura: Laboratorio A: contexto del marketplace B2C -->
```mermaid
flowchart LR
  comprador[Comprador]
  marketplace[Marketplace B2C]
  vendedor[Vendedor externo]
  soporte[Equipo soporte]
  pasarela[Pasarela de pago]
  comprador -->|compra| marketplace
  vendedor -->|publica catalogo| marketplace
  soporte -->|atiende incidencias| marketplace
  pasarela -->|cobros| marketplace
```

**Contenedores**: SPA React, API REST en Node, PostgreSQL para pedidos, worker para notificaciones por correo, integración con pasarela externa.

**Escenario (rendimiento)**: en rebajas, 5 000 usuarios concurrentes en catálogo; p95 de búsqueda menor que 400 ms sin afectar el checkout.

**Mini-ADR**: se decide caché Redis para listados; se acepta eventual consistency en precios mostrados hasta 60 s; alternativa descartada: solo réplica de lectura (insuficiente en picos históricos).

Si elegiste el caso (A), deja este C4 como base de los laboratorios siguientes. Si elegiste (B), sustituye actores y contenedores por los de tu dominio y no mezcles vocabulario del marketplace en las ADRs posteriores.

**C4 nivel 3 (opcional en este laboratorio, obligatorio si abres checkout):** Cart carga el carrito; Pricing recalcula el total; OrderWriter persiste el pedido. Catálogo y pagos se ven como puertos, no como tablas.

### Ejemplo B — clínica de citas

El dominio cambia; la plantilla no. Una clínica ambulatoria agenda citas, atiende pacientes y envía muestras a un **laboratorio externo**. Actores humanos: paciente, recepción, médico. Sistemas externos: laboratorio, aseguradora. El sistema bajo diseño es la **plataforma de la clínica**, no el HIS del laboratorio.

**C4 nivel 1 — contexto.** La plataforma es una caja. El paciente pide cita. Recepción confirma o reprograma. El médico registra el encuentro. El laboratorio recibe órdenes y devuelve resultados. La aseguradora recibe facturas. Ninguna base de datos aparece como actor.

<!-- figura: Laboratorio B: contexto de la clínica de citas -->
```mermaid
flowchart LR
  paciente[Paciente]
  recepcion[Recepcion]
  clinica[Plataforma de citas]
  medico[Medico]
  laboratorio[Laboratorio externo]
  aseguradora[Aseguradora]
  paciente -->|pide cita| clinica
  recepcion -->|agenda| clinica
  medico -->|registra encuentro| clinica
  clinica -->|envia orden| laboratorio
  laboratorio -->|devuelve resultado| clinica
  clinica -->|factura| aseguradora
```

**C4 nivel 2 — contenedores.** Portal de pacientes (web), aplicación de recepción y consulta, API de la clínica, PostgreSQL de agenda y padrón, worker de avisos, adaptador hacia el laboratorio. El laboratorio no es un contenedor tuyo: es un sistema externo, igual que la pasarela del marketplace.

**C4 nivel 3 — un módulo.** Abre solo **agenda**. Componentes: `SlotCalendar` (huecos libres), `AppointmentBook` (confirma o cancela una cita), `ReminderWriter` (encola el aviso, no envía SMTP). Atención y facturación quedan fuera de este zoom. Un hueco no admite dos citas confirmadas: esa invariante vive en `AppointmentBook`, no en el portal.

**Escenario (disponibilidad de agenda).** Fuente: recepción en hora punta de lunes. Estímulo: 80 confirmaciones por minuto y el laboratorio externo tarda 8 s en acusar una orden. Artefacto: API de agenda. Respuesta: confirmar o cancelar una cita no espera al laboratorio. Medida: p95 de `confirmAppointment` menor que 400 ms; la orden de laboratorio puede quedar “pendiente de envío” hasta 2 minutos, con reintento visible para recepción.

**Mini-ADR.** *Contexto:* el lunes la agenda se bloqueaba cuando el laboratorio no respondía; las citas ya confirmadas no deben depender de ese ACK. *Decisión:* agenda confirma en local y publica la orden por el adaptador; el laboratorio es asíncrono respecto al calendario. *Alternativa descartada:* llamada síncrona al laboratorio dentro de `confirmAppointment` (el p95 de agenda queda rehén de un tercero). *Consecuencias:* recepción ve citas confirmadas con orden aún no acusada; hace falta una cola y un estado “orden pendiente”; se gana disponibilidad del calendario. *Estado:* aceptada.

Tres escenarios más, con la misma plantilla, cierran el hueco que deja un solo atributo. El laboratorio pide tres; la clínica no se salva con “la agenda debe ir bien”.

| Atributo | Fuente y estímulo | Artefacto | Medida |
|----------|-------------------|-----------|--------|
| Disponibilidad de agenda | Recepción, 80 confirmaciones/min, laboratorio a 8 s | API de agenda | p95 de `confirmAppointment` menor que 400 ms; orden pendiente hasta 2 min |
| Confidencialidad del padrón | Operador de recepción consulta un paciente | API de padrón | 100 % de lecturas exigen sesión de recepción; un paciente no lee el expediente de otro |
| Mantenibilidad del adaptador | El laboratorio cambia el código de acuse | Módulo agenda | Un test de arquitectura falla si `AppointmentBook` importa el cliente HL7 |

```yaml
# Mini-ADR conceptual (clinica) — no es un producto concreto
id: ADR-C1
titulo: Agenda no espera el ACK del laboratorio
estado: aceptada
escenario: p95 confirmAppointment <= 400 ms
alternativa_descartada: llamada sincrona al laboratorio en confirmAppointment
deuda: "orden pendiente visible hasta 2 min"
revision: primer lunes con mas de 5 ordenes pendientes > 2 min
```

Los artefactos son los mismos que en el ejemplo A: contexto sin bases de datos, contenedores con una frase de responsabilidad, un escenario con medida, una mini-ADR con alternativa. Cambia el lenguaje (cita, hueco, orden de laboratorio); no cambia el método. El Capítulo 3 retomará esta clínica para el mapa de contextos; aquí no hace falta DDD completo.

### Ejemplo C — anti-ejemplo: PostgreSQL y Redis como actores

**Entrega recibida.** Un “diagrama de contexto” con cuatro cajas: Comprador, Marketplace, PostgreSQL y Redis. Las flechas dicen “lee”, “escribe” y “cachea”. El nivel 2 repite las mismas cajas y añade “Node” y “React”. Los escenarios son: “debe ser rápido”, “tiene que ser seguro y escalable” y “el checkout responde bien”. La mini-ADR dice: “usaremos Redis porque es buena práctica”. No hay alternativa descartada.

**Por qué no pasa el laboratorio.**

1. **El contexto miente el zoom.** PostgreSQL y Redis no son actores ni sistemas externos del negocio. Son contenedores (o stores) **dentro** del sistema. Ponerlos en el nivel 1 impide ver a la pasarela, al inventario legacy y al vendedor, que sí condicionan el diseño.
2. **Los contenedores no tienen responsabilidad.** “Node” y “React” son tecnologías. Falta decir quién cobra, quién publica catálogo y quién envía el correo.
3. **Los escenarios no se pueden fallar.** “Rápido” no tiene medida. “Seguro y escalable” mezcla atributos. “Responde bien” no nombra artefacto ni umbral. Con esa lista no se decide caché ni réplica.
4. **La mini-ADR no es una decisión.** “Buena práctica” no es contexto. No hay fuerzas (pico 11.11, inventario lento), no hay alternativa (réplica de lectura, solo índice) y no hay deuda (staleness de 60 s).

**Qué entregarías en su lugar.** El ejemplo A: contexto con comprador, vendedor, soporte y pasarela; contenedores SPA, API, PostgreSQL, worker; escenario de p95 de búsqueda; mini-ADR de Redis con TTL y checkout sin caché. Si abriste checkout, el C4-3 muestra Cart, Pricing y OrderWriter. Redis puede aparecer en contenedores o en despliegue, nunca como persona u organización en el nivel 1.

Si tu diagrama de contexto necesita un cilindro para entenderse, todavía estás dibujando el interior. Sube el zoom, nombra actores de negocio y deja los stores para el nivel 2.

## Glosario

| Término | Definición breve |
|---------|------------------|
| **Arquitectura de software** | Estructuras y decisiones fundamentales que condicionan comportamiento y evolución del sistema. |
| **Atributo de calidad** | Característica medible del servicio (latencia, disponibilidad, seguridad, etc.). |
| **Acoplamiento** | Grado en que un cambio en un módulo fuerza cambios en otros. |
| **Cohesión** | Grado en que elementos de un módulo pertenecen juntos por un propósito común. |
| **C4** | Notación de cuatro niveles (contexto, contenedores, componentes, código) para describir arquitectura. |
| **C4 nivel 3** | Zoom de componentes dentro de un contenedor o módulo; no es un inventario de clases. |
| **Anti-escenario** | Texto que parece un requisito de calidad y no se puede comprobar (vago, sin medida o con atributos mezclados). |
| **Contenedor (C4)** | Aplicación o servicio desplegable (no solo un contenedor Docker). |
| **Circuit Breaker** | Patrón que limita llamadas a dependencias fallidas para evitar cascadas. |
| **DRY** | Principio de una sola fuente de verdad para conocimiento que cambia junto. |
| **Escenario de calidad** | Caso concreto que liga estímulo, respuesta y medida a un atributo. |
| **Estilo arquitectónico** | Familia de organización estructural (monolito, eventos, capas, etc.). |
| **KISS** | Preferir soluciones simples que cumplan el objetivo acordado. |
| **Mini-ADR** | Registro breve de una decisión arquitectónica y sus consecuencias. |
| **Patrón** | Solución reutilizable a un problema recurrente en un contexto dado. |
| **Restricción** | Límite fijo del entorno (legal, legado, presupuesto, región). |
| **SOLID** | Cinco principios de diseño OO formulados por Robert C. Martin. |
| **Stakeholder** | Persona u organización con interés en el sistema. |
| **Táctica** | Acción concreta para mejorar un atributo (caché, replicación, etc.). |
| **Trade-off** | Compensación explícita entre atributos o objetivos en conflicto. |
| **Vista arquitectónica** | Proyección del sistema para un conjunto de preocupaciones. |
| **YAGNI** | No implementar capacidades que no están justificadas por necesidad actual. |

## Lecturas recomendadas

- Len Bass, Paul Clements, Rick Kazman — *Software Architecture in Practice* (atributos de calidad y escenarios).
- Mark Richards, Neal Ford — *Fundamentals of Software Architecture* (estilos y trade-offs modernos).
- Robert C. Martin — *Clean Architecture* (principios SOLID y capas en profundidad).
- Simon Brown — [Modelo C4](https://c4model.com/) (diagramas y niveles de zoom).
- Martin Fowler — artículos sobre [evolución de arquitectura](https://martinfowler.com/architecture/) y prácticas de diseño (complemento divulgativo, no autoría de SOLID).

**Siguiente:** [Capítulo 2](capitulo_02.md) — Decisiones arquitectónicas, contexto, trade-offs y gobierno