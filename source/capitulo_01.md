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

**C4** (Context, Containers, Components, Code) propone cuatro niveles de zoom. En este capítulo usamos los dos primeros:

**Nivel 1 — Contexto**: el sistema como caja negra y sus actores externos.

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

Cada contenedor tiene una responsabilidad clara y puede evolucionar con cierta independencia. Los niveles 3 (componentes) y 4 (código) se reservan para diseño detallado dentro de cada contenedor.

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
- **Microservicios por moda** sin dolor de acoplamiento organizacional o técnico real (ver Capítulo 3).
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
| **Monolito** | Una unidad desplegable | MVP, equipo pequeño, dominio aún explorándose | Acoplamiento interno si crece sin módulos — Cap. 3 |
| **Capas / hexagonal** | Dominio en el centro, puertos y adaptadores | Claridad de responsabilidades, testabilidad | Capas “pasivas” que solo delegan — diseño |
| **Monolito modular** | Un despliegue, límites estrictos entre módulos | Puente hacia equipos autónomos sin operar 50 servicios — Cap. 3 |
| **Microservicios** | Servicios desplegables independientes | Escalado heterogéneo, equipos alineados a dominios | Complejidad operativa, consistencia distribuida — Cap. 3 |
| **Orientado a eventos** | Publicación/suscripción, log de eventos | Desacoplamiento temporal, auditoría | Consumidores idempotentes, esquemas evolutivos — Cap. 4 |
| **Serverless / FaaS** | Ejecución por invocación | Carga variable, tareas cortas | Cold start, límites de vendor — Cap. 7 |

Elegir estilo es un **trade-off organizacional y técnico**, no un premio de popularidad. Muchos productos maduros empiezan monolito modular y solo particionan donde el dolor lo justifica.

## 7. Patrones: vista previa

Un **patrón arquitectónico o de integración** documenta un problema recurrente y una solución probada en un contexto dado. En capítulos posteriores verás catálogos más amplios (mensajería, sagas, API gateways, etc.).

### Circuit Breaker (resiliencia)

En llamadas remotas, fallos en cascada pueden tumbar todo el sistema. Un **circuit breaker** envuelve la llamada y cambia de comportamiento según el historial de fallos:

| Estado | Comportamiento |
|--------|----------------|
| **Cerrado** | Tráfico normal; cuenta fallos |
| **Abierto** | Falla rápido sin saturar al dependiente |
| **Semiabierto** | Prueba limitada de recuperación |

```mermaid
stateDiagram-v2
  direction LR
  [*] --> Cerrado
  Cerrado --> Abierto: fallos superan umbral
  Abierto --> Semiabierto: tras timeout
  Semiabierto --> Cerrado: prueba exitosa
  Semiabierto --> Abierto: prueba fallida
```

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

Parámetros típicos: umbral de fallos, tiempo en abierto, máximo de pruebas en semiabierto. Encaja con timeouts, reintentos con backoff y bulkheads. Detalle y combinación con eventos en el **Capítulo 4**.

## Resumen del capítulo

1. La arquitectura define estructuras y decisiones difíciles de revertir; comunica entre negocio y tecnología.
2. Arquitectura, diseño e implementación operan en horizontes y costes de cambio distintos.
3. Las **vistas** (módulos, componentes, despliegue) y C4 contexto/contenedores dan un mapa compartido.
4. Los **atributos de calidad** y los **escenarios** hacen medible lo que “calidad” significa aquí.
5. Todo diseño implica **trade-offs**; nombrarlos evita discusiones circulars.
6. **SOLID**, DRY, KISS, YAGNI y separación de intereses guían revisiones de diseño con ejemplos concretos.
7. Requisitos, no funcionales y **restricciones** delimitan el espacio de soluciones; las mini-ADRs capturan decisiones.
8. Los **estilos** (monolito, eventos, etc.) se profundizan en capítulos 3–7; los **patrones** como Circuit Breaker complementan resiliencia distribuida.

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

**Objetivo**: aplicar vistas, atributos de calidad y una decisión documentada. **Por defecto usa el marketplace B2C** de este cuaderno: así el C4, las ADRs y los laboratorios de los capítulos 2–12 hablan del mismo sistema. Si tu curso o equipo trabaja otro producto, aplica la misma plantilla y anótalo en la mini-ADR.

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

### Ejemplo trabajado (referencia breve)

**Contexto C4**: un marketplace B2C con compradores, vendedores externos y equipo de soporte.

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

## Glosario

| Término | Definición breve |
|---------|------------------|
| **Arquitectura de software** | Estructuras y decisiones fundamentales que condicionan comportamiento y evolución del sistema. |
| **Atributo de calidad** | Característica medible del servicio (latencia, disponibilidad, seguridad, etc.). |
| **Acoplamiento** | Grado en que un cambio en un módulo fuerza cambios en otros. |
| **Cohesión** | Grado en que elementos de un módulo pertenecen juntos por un propósito común. |
| **C4** | Notación de cuatro niveles (contexto, contenedores, componentes, código) para describir arquitectura. |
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