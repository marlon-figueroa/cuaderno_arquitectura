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
- Enganchar tres fitness functions medibles (hit ratio de caché, JWT en checkout, p95 de listado) a CI, dejando el SLO al Capítulo 13.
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
| **Estilo** | ¿Qué familia de estructuras usamos? | Monolito modular (Capítulo 4) |
| **Decisión** | ¿Qué opción concreta adoptamos aquí? | Redis delante de PostgreSQL para listados |
| **Táctica** | ¿Qué mecanismo mejora un atributo? | Caché, réplica, circuit breaker |

El estilo acota el espacio. La decisión elige dentro de ese espacio. La táctica implementa un atributo. Confundirlos produce debates del tipo “¿microservicios o Redis?” que no comparan alternativas del mismo nivel.

<!-- figura: De contexto y fuerzas a una ADR -->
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

<!-- figura: Fuerzas, restricciones y stakeholders -->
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

<!-- figura: ATAM ligero: árbol de utilidad, opciones y escenarios -->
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
- Extraer un microservicio de catálogo ahora: el equipo no opera orquestación (Capítulo 4) y el dominio aún se explora.

**Consecuencias:** p95 de listados baja; se acepta staleness de hasta 60 s en tarjetas de producto; hay que diseñar invalidación y observabilidad de hit ratio (Capítulo 13); aparece un nuevo modo de fallo (Redis caído: degradar a PostgreSQL).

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
| Estilo de despliegue (Caps. 4, 6) | Arquitectura + ops | Dirección técnica | Toda ingeniería |

La **Ley de Conway** (Capítulo 4) avisa: si solo un comité decide, el sistema se parecerá al organigrama del comité, no a los bounded contexts.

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

El Capítulo 13 conectará estas funciones con SLOs y calidad continua. Aquí basta con saber que el gobierno **sin** señales automáticas se convierte en auditorías tardías.

### Tres fitness functions medibles y su enganche a CI

Una fitness function útil cabe en un umbral, un artefacto y un dueño. Si el texto dice “la caché debe ir bien”, todavía no hay función: hay un deseo. Las tres siguientes salen de ADR-012 y ADR-010 del marketplace. No sustituyen un SLO de producto (eso es el Capítulo 13); detectan **deriva de la decisión** antes de que el incidente la haga visible.

**1. Hit ratio de la caché de listados (ADR-012).** La decisión acepta Redis con TTL de 60 s. Si el hit ratio en hora de catálogo cae de forma sostenida, o bien la invalidación es demasiado agresiva, o el conjunto de claves no cubre las búsquedas reales, o alguien cambió el TTL “para ir más fresco” y vació el beneficio. Umbral didáctico: hit ratio mayor o igual que 70 % en la ventana de una hora de tráfico de listados, medido en staging con un perfil de consultas parecido al de producción, y vigilado en producción como señal de revisión.

Esta función **no** es el SLO de latencia. El p95 puede cumplirse un martes con PostgreSQL holgado y fallar el 11.11 aunque el hit ratio sea 80 %. El Capítulo 13 separará SLI de usuario (p95 de búsqueda) de métricas de mecanismo (hit ratio). Aquí el hit ratio protege la ADR: si baja de 70 % tras campaña, se reabre ADR-012, no se sube el TTL a un día en un PR silencioso.

**2. Rutas de checkout con JWT válido (ADR-010).** La decisión es IdP externo y la API valida el JWT. La deriva típica es un atajo: una ruta interna de “reintentar cobro” o un BFF de soporte que acepta un header `X-User-Id` sin token. Umbral: el 100 % de las rutas de `placeOrder`, `charge` y consulta de pedido del comprador rechazan una petición sin JWT válido o con firma incorrecta. No basta con “el login funciona”.

En CI esto se engancha como contract test o como suite de API: un caso sin `Authorization`, un caso con token caducado, un caso con token de otro entorno. El gate falla el PR. En producción, un contador de 401/403 en esas rutas no es la fitness function de diseño; es observabilidad. La función de arquitectura es: **no existe** un handler de checkout alcanzable sin el middleware de JWT.

**3. p95 del listado de catálogo.** El escenario del Capítulo 1 pide p95 menor que 400 ms con carga de rebajas. Como fitness function de CI no puedes reproducir 5 000 concurrentes en cada PR. Sí puedes: (a) un test de rendimiento corto en staging nocturno con un RPS acordado y umbral p95; (b) un test de arquitectura que falle si el listado lee el primario sin pasar por el puerto de caché cuando la clave existe; (c) un presupuesto de consultas: el listado no dispara N+1 a PostgreSQL por tarjeta. El umbral de p95 en el ensayo nocturno es la señal; el test de puerto es la red de seguridad diaria.

<!-- figura: Fitness functions en el gate de CI -->
```mermaid
flowchart LR
  adr[ADR aceptada]
  umbral[Umbral medible]
  ci[Gate en CI]
  noche[Ensayo nocturno]
  slo[SLO Cap 13]
  adr --> umbral
  umbral --> ci
  umbral --> noche
  noche --> slo
```

Cómo se enganchan a CI, en la práctica de un equipo pequeño:

| Función | Qué corre en cada PR | Qué corre fuera del PR | Qué hace fallar el merge |
|---------|----------------------|------------------------|--------------------------|
| Hit ratio / TTL | Test de que el TTL configurado es 60 s y el checkout no importa el cliente de caché de listados | Métrica de hit ratio en staging o producción | TTL distinto sin ADR nueva; import ilegal desde checkout |
| JWT en checkout | Suite: sin token, token caducado, token válido | Revisión de rutas nuevas en el changelog de API | Cualquier ruta de cobro o pedido sin el middleware |
| p95 de listado | Test de puerto y de N+1; lint de consultas | Ensayo nocturno con RPS fijo y p95 | N+1 reintroducido; ensayo nocturno por encima del umbral dos noches seguidas (abre revisión, no siempre bloquea un hotfix) |

El umbral vive junto a la ADR: si cambian el 70 % o los 400 ms, cambia el registro. El mensaje de CI nombra la decisión (“ADR-012: checkout no lee la caché de listados”). Un PR verde no demuestra el p95 del 11.11: el SLO de tráfico real es el Capítulo 13. Si la función no puede fallar (test en `skip`, ensayo sin umbral), el gobierno ha vuelto a la auditoría tardía.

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

<!-- figura: Ciclo de vida de una ADR -->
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

Las ADRs de este capítulo alimentan elecciones de **estilo** (Capítulo 4), **eventos** (Capítulo 5), **APIs** (Capítulo 6) y **plataforma** (Capítulos 8–9). El gobierno de seguridad y observabilidad (Capítulos 12–13) añade restricciones y fitness functions. El Capítulo 15 pedirá un paquete: C4 + ADRs + SLOs.

## 7. Tres decisiones del marketplace (hilo conductor)

Para no dejar el método en abstracto, el cuaderno usará estas tres decisiones como referencia. Puedes reabrirlas en capítulos siguientes.

ADR-010 y ADR-012 se registran con la plantilla larga: contexto, decisión, alternativas, consecuencias, estado, revisión y deuda. ADR-018 sigue provisional y en viñetas, porque el Capítulo 5 la sustituye.

### ADR-010 Autenticación e identidad (completa)

**Identificador y título:** ADR-010 — Autenticación de compradores, vendedores y soporte.

**Estado:** aceptada. Revisión: a los 90 días del primer pico con MFA obligatorio, o antes si el IdP publica un incidente de disponibilidad mayor de 30 minutos.

**Contexto.** El marketplace tiene tres poblaciones que no son el mismo usuario: compradores (alto volumen, abandono si el login es pesado), vendedores externos (publican catálogo y consultan pedidos; un robo de cuenta publica precios falsos) y soporte (necesita ver el pedido de un comprador sin pedirle la contraseña). No hay equipo de identidad. Hay un equipo de seis que ya opera la API, PostgreSQL y la pasarela. Restricciones: no almacenar PAN de tarjeta (eso es de la pasarela); las sesiones de soporte deben quedar auditadas; un comprador no puede leer el pedido de otro. Fuerzas: time-to-market del login social, rotación de secretos, MFA para vendedores, y la campaña 11.11 en la que un IdP caído no puede tumbar el catálogo anónimo. Horizonte: esta decisión debe aguantar al menos el primer año; no se diseña un IdP propio.

**Decisión.** Se adopta un IdP externo con OIDC. La API no guarda passwords. Cada request autenticada presenta un JWT; la API valida firma, `aud`, `exp` y el `sub` contra JWKS del IdP, con caché corta de claves. Compradores y vendedores usan el mismo IdP con claims de rol distintos. Soporte entra por un flujo aparte: impersonación con ticket, tiempo máximo de sesión y registro de quién miró qué pedido. El catálogo anónimo **no** depende del IdP: listar y buscar siguen si el login está degradado. El checkout **sí** exige JWT válido (fitness function de la sección 5).

**Alternativas.**

| Opción | Por qué se considera | Por qué se descarta o se aplaza |
|--------|----------------------|----------------------------------|
| A. Usuarios y passwords solo en PostgreSQL | Cero dependencia externa; el equipo ya opera la BD | Rotación, MFA, reset y filtración de hashes quedan en casa; no hay equipo de identidad |
| B. Sesiones server-side en Redis, sin JWT | Revocación inmediata más simple | Acopla cada request a Redis; el catálogo autenticado y el checkout comparten un store más; peor para varios clientes (SPA, app futura) |
| C. IdP externo OIDC + JWT en la API | MFA, login social, rotación y JWKS los opera el proveedor | Dependencia de disponibilidad; hay que diseñar degradación |
| D. Un IdP por población (compradores vs vendedores) | Aísla un incidente de vendedores | Dos integraciones, dos MFA, dos runbooks; el equipo no lo sostiene el año uno |

**Escenarios cubiertos.**

- Seguridad: el 100 % de `POST /checkout` y `GET /orders/{id}` del comprador rechazan petición sin JWT válido.
- Disponibilidad: con el IdP caído, el listado anónimo mantiene p95 menor que 400 ms; el login muestra degradación explícita, no un 500 genérico.
- Auditoría: toda impersonación de soporte deja `actorId`, `subjectId`, `ticketId` y ventana temporal consultable.

**Consecuencias.** Ganas MFA y login social sin construir un IdP. Pagas: dependencia del proveedor; hay que cachear JWKS y poner Circuit Breaker en el descubrimiento de claves (Capítulos 1 y 4); un JWT robado vale hasta `exp` salvo lista de revocación. El BFF no puede “confiar” en un `userId` de query. Los tests de API incluyen tokens caducados. Operaciones añade un runbook: IdP lento → catálogo anónimo sigue, checkout espera o falla cerrado.

**Deuda aceptada.** “Aceptamos que un access token viva hasta 15 minutos sin revocación instantánea, hasta que el fraude de sesión o un requisito de soporte exijan lista de revocación o introspección.” “Aceptamos un solo IdP para compradores y vendedores hasta que un incidente o un volumen de vendedores justifique partir poblaciones.”

**Revisión.** Fecha: 90 días tras activar MFA de vendedores. Señales: disponibilidad del IdP en pico; tasa de abandono en login; cualquier ruta de checkout que un pentest alcance sin JWT; petición de impersonación sin ticket.

### ADR-012 Caché de catálogo (completa)

**Identificador y título:** ADR-012 — Caché de lectura para listados y búsquedas populares.

**Estado:** aceptada. Revisión: en los diez días posteriores al 11.11, o antes si el hit ratio de una hora de catálogo baja de 70 %.

**Contexto.** En rebajas el marketplace espera 5 000 usuarios concurrentes en búsqueda y listados. PostgreSQL primario satura I/O. El inventario legacy ya limita el stock en tiempo real. Producto prioriza conversión del catálogo. Operaciones puede sostener Redis con runbook de degradación. Seguridad no quiere precios de sesión en un CDN anónimo. Restricción: el checkout **no** cobra un precio stale. Horizonte: el 11.11 y el trimestre siguiente; no es aún un servicio de catálogo (Capítulos 3 y 4). La tabla de opciones de la sección 3 sigue siendo la comparación; aquí se cierra el registro.

**Decisión.** Caché de lectura en Redis para listados y búsquedas populares, TTL de 60 s, invalidación al publicar un cambio de precio o de visibilidad. Las tarjetas pueden mostrar un precio de hasta 60 s de antigüedad. El checkout **no** lee esta caché: `CheckoutPricing.quote` consulta PostgreSQL y el stock al adaptador de inventario con timeout. Si Redis no responde, el listado degrada a PostgreSQL con Circuit Breaker.

**Alternativas.** Solo PostgreSQL + índice: no cubre el pico. Réplica de lectura: en picos históricos no bastó. CDN de HTML completo: complica precios personalizados y sesión. Extraer ya un microservicio de catálogo: el equipo no opera orquestación y el dominio aún se explora. Se elige Redis con TTL e invalidación.

**Escenarios cubiertos.**

- Rendimiento: p95 de búsqueda y listado menor que 400 ms con 5 000 concurrentes; el p95 de checkout no se degrada por la caché.
- Consistencia de cobro: ningún `placeOrder` toma el precio de Redis.
- Degradación: Redis caído → listados desde PostgreSQL; error de listado menor que 1 % durante la degradación ensayada.

**Consecuencias.** Baja el p95 de listados y descarga I/O del primario. Aparece Redis como modo de fallo y el trabajo de invalidación e hit ratio (Capítulo 13). Un vendedor puede ver hasta 60 s de tarjeta vieja; el cobro no usa esa tarjeta. El Capítulo 7 tratará Redis como proyección reconstruible.

**Deuda aceptada.** “Aceptamos staleness de hasta 60 s en tarjetas de producto hasta que producto exija precio al segundo en escaparate o el hit ratio no pague la complejidad.” “Aceptamos degradar a PostgreSQL si Redis cae, sabiendo que el primario puede no sostener el pico entero: en ese caso aplica la escalera del Capítulo 10, no un TTL de un día.”

**Revisión.** Tras el 11.11: hit ratio, p95 de listado, incidentes de precio stale en checkout (debe ser cero), y si alguien subió el TTL. Si el hit ratio es menor que 70 %, se reabre: o el perfil de claves está mal, o la invalidación borra de más, o el escenario de carga cambió.

La versión breve de la sección 4 sigue valiendo como ejemplo de aula. El laboratorio debe parecerse a estas fichas: estado, revisión y deuda por escrito.

### ADR-018 Checkout síncrono con eventos de notificación

**Estado: provisional.** El Capítulo 5 la **sustituye** cuando fija el invariante de stock. Aquí solo acota UX de cobro frente a notificaciones.

- **Contexto:** el cobro debe ser inmediato para el comprador; el correo y el aviso al vendedor pueden esperar; el inventario legacy es frágil.
- **Decisión (Cap. 2):** cobro síncrono con la pasarela (timeout estricto); `OrderPlaced` a una cola para notificaciones. La reserva de stock se **deja abierta**: asíncrona con compensación es una hipótesis, no el diseño final.
- **Alternativa descartada:** todo el checkout por eventos (peor UX de “¿se cobró?”).
- **Consecuencia:** hay un camino síncrono crítico (cobro) y un camino asíncrono (correo, aviso al vendedor). **No cierres stock aquí:** el Capítulo 5 decide si se reserva **antes** de capturar o se cobra y se compensa. Las ADRs no se borran: se sustituyen (sección 6).

Estas tres ADRs **no** cierran el diseño: acotan. El Capítulo 4 decidirá si viven en un monolito modular; el 5, el orden cobro/stock; el 6, cómo se exponen.

## 8. Errores frecuentes en el marketplace

Las ADRs de este capítulo se gobiernan o se vuelven teatro. En el hilo B2C —ADR-010 de identidad, ADR-012 de caché, ADR-018 provisional de checkout— los fallos de registro se ven en el PR, no en el workshop. Esta sección nombra errores de decisión, no de implementación: el código puede “funcionar” y la ADR seguir mintiendo.

| Error | Síntoma | Causa | Corrección |
|-------|---------|-------|------------|
| Best practice sin fuerzas | ADR: “usaremos Kafka / microservicios / Redis porque es estándar” | Se copia un patrón de conferencia sin escenario | Contexto con 11.11, equipo de seis, inventario legacy; al menos dos alternativas del mismo nivel |
| Comparar Redis con microservicios | El ATAM enfrenta “caché” contra “partir catálogo” | Estilo, decisión y táctica se mezclan (sección 1) | Tabla de opciones del mismo nivel: índice, réplica, Redis, y solo después el recorte |
| Checkout lee la caché de listados | El cobro toma un precio de hasta 60 s | ADR-012 no se tradujo a puerto; alguien reutilizó `CatalogReadCache` | `CheckoutPricing.quote` lee PostgreSQL; fitness: checkout no importa el cliente de caché |
| Fitness que no puede fallar | El gate de JWT está en `skip`; el TTL se sube a un día en un hotfix | Umbral sin dueño; CI sin mensaje de ADR | 100 % de rutas de cobro con JWT; TTL = 60 s o ADR nueva; hit ratio menor que 70 % reabre ADR-012 |
| Preferencia tratada como restricción | “Tiene que ser TypeScript / un solo cloud” cierra el espacio | Gobierno confunde gusto con límite legal u operativo | Restricción: no PAN en casa, datos de pago en región; preferencia: lenguaje, se debate |
| ADR-018 cerrada en silencio | El código reserva stock de un modo y el registro sigue “abierto” | Nadie sustituyó la ADR provisional | El Capítulo 5 sustituye ADR-018; el registro viejo no se borra |

El diagrama muestra la deriva típica de ADR-012: el listado puede leer Redis; el cobro no. Si checkout toma el precio de la caché, la decisión aceptada ya no está en pie.

<!-- figura: Error: listado de catálogo tratando Redis como registro -->
```mermaid
flowchart TB
  listado[Listado de catalogo]
  cacheListados[Redis listados]
  pgCatalog[(PostgreSQL catalogo)]
  checkoutQuote[CheckoutPricing quote]
  pgOrders[(PostgreSQL pedidos)]
  pasarela[Pasarela]
  listado --> cacheListados
  cacheListados -->|miss o Redis caido| pgCatalog
  checkoutQuote --> pgCatalog
  checkoutQuote --> pgOrders
  checkoutQuote --> pasarela
  checkoutQuote -.->|deriva: no debe leer| cacheListados
```

La flecha punteada es el error. ADR-012 acepta staleness en la tarjeta, no en el cobro. La fitness function de la sección 5 existe para que esa flecha no entre en `main` un viernes.

> **Detén y diseña.** Abre ADR-012 (o la tuya de caché). Subraya la frase que prohíbe al checkout leer Redis. Busca en el repositorio un import de `CatalogReadCache` desde `checkout`. Si existe, la ADR está sustituida de hecho y el registro miente. Escribe la fitness function en una línea y el mensaje que CI debería mostrar: “ADR-012: checkout no lee la caché de listados”.

### Redis no compite con “ser microservicios”

En revisión aparece el debate “¿Redis o microservicio de catálogo?”. No son opciones del mismo nivel. Redis es una táctica de lectura para el escenario de p95 menor que 400 ms. Extraer catálogo es un recorte de despliegue (Capítulo 4) que exige dueño, datos y on-call. La tabla de la sección 3 compara índice, réplica, Redis y, en otra conversación, el servicio. Meter las cuatro filas en un solo veredicto produce el anti-ejemplo del laboratorio: “adopción de microservicios” sin escenario.

ADR-012 ya eligió C. El gobierno pide mostrar la tabla, no solo el ganador. Si el hit ratio tras el 11.11 es menor que 70 %, se reabre esa ADR: perfil de claves, invalidación o escenario de carga. No se “arregla” subiendo el TTL a un día ni partiendo el monolito el mismo sprint.

### JWT en checkout no es “el login funciona”

ADR-010 exige IdP externo y JWT en la API. La deriva habitual no es el formulario de login: es una ruta interna de “reintentar cobro” o un BFF de soporte que acepta `X-User-Id` sin token. El síntoma en pentest es un `POST /checkout` alcanzable sin `Authorization`. La corrección es de gobierno: el 100 % de `placeOrder`, `charge` y consulta de pedido del comprador rechazan petición sin JWT válido. CI corre tres casos: sin token, token caducado, token de otro entorno. El catálogo anónimo **sí** puede listar con el IdP caído; esa degradación está en la ADR, no es un agujero.

Soporte entra por impersonación con ticket. Si un operador lee el pedido de un comprador sin `ticketId` auditado, la ADR-010 falló aunque el JWT de compradores siga verde. Fitness de diseño y observabilidad no son lo mismo: el contador de 401 en producción no sustituye el test de que no existe handler de cobro fuera del middleware.

### ADR-018 no se cierra con un comentario de PR

El Capítulo 2 deja el stock **abierto** a propósito. Un error frecuente es implementar “cobramos y luego reservamos” y actualizar solo el README. El registro sigue diciendo provisional; el invariante “no vender de más” ya se decidió en código. Gobierno: o la ADR sigue abierta y el código no cierra el orden cobro/stock, o el Capítulo 5 sustituye ADR-018 y la versión vieja queda en el historial. Borrar el texto provisional impide explicar por qué se reservó antes de capturar.

Otra deriva: tratar ADR-010, ADR-012 y ADR-018 como independientes. Si checkout lee Redis, ADR-012 y la integridad de cobro se contradicen. Si el BFF de soporte salta el JWT, ADR-010 y el escenario de seguridad del Capítulo 1 se contradicen. El laboratorio pide tres decisiones que no se pisen; esta sección pide lo mismo en producción.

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
10. El marketplace arrastra ADR-010, ADR-012 y ADR-018 (esta última **provisional** hasta el Capítulo 5, donde se sustituye el orden cobro/stock).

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

### Ejemplo A — marketplace B2C

**Fuerzas:** pico 11.11, equipo de seis, inventario legacy lento, pasarela externa.

**Árbol:** rendimiento de catálogo (H/H), integridad de cobro (H/M), simplicidad operativa (H/L).

**ADR-012:** Redis para listados, TTL 60 s; checkout sin caché; alternativa réplica insuficiente; revisión post-campaña si hit ratio menor que 70 %.

**ADR-010:** OIDC; alternativa usuarios locales; fitness: todas las rutas de checkout exigen JWT válido.

**ADR-018 (provisional):** cobro síncrono + `OrderPlaced` para correo y aviso al vendedor; stock **no cerrado** (el Capítulo 5 sustituye esta ADR); alternativa checkout 100 % asíncrono rechazada por UX.

Sustituye números y tecnologías por las de tu sistema real cuando hagas el laboratorio.

### Ejemplo B — banca minorista (identidad, ledger, canal)

El dominio cambia; el registro no. Un banco minorista atiende clientes en app y web, mueve dinero en un **ledger** y autentica contra un padrón de clientes. Tres ADRs, una por preocupación. No mezcles las tres en “vamos a microservicios”.

**Fuerzas.** Pico de nómina el día 1; regulación de autenticación reforzada; el core de movimientos no admite dos escritores; el canal digital quiere saldo rápido en home; no hay equipo de 40 personas.

**Árbol (extracto).** Integridad del ledger (H/H): ningún movimiento sin partida doble. Identidad (H/M): transferencia exige autenticación reforzada. Latencia de home (M/M): p95 de saldo en home menor que 300 ms.

**ADR-B1 — Identidad del canal.** *Estado:* aceptada. *Contexto:* clientes, apoderados y operadores de sucursal; no se reutiliza el usuario de base de datos del core. *Decisión:* IdP del banco, OIDC, autenticación reforzada en transferencia y en cambio de beneficiario; la app no guarda password. *Alternativas:* sesiones propias en el canal (descartada: MFA y bloqueo quedan duplicados); certificado de cliente para todos (descartada: fricción en alta digital). *Consecuencias:* el canal depende del IdP; home anónima no existe, pero el login degradado no autoriza un cargo. *Deuda:* “aceptamos access token de 10 minutos hasta que fraude pida revocación inmediata”. *Revisión:* tras el primer simulacro de phishing o a 90 días. *Fitness:* el 100 % de `POST /transfers` exige token reforzado; CI falla si una ruta de cargo queda fuera del middleware.

**ADR-B2 — Ledger como sistema de registro.** *Estado:* aceptada. *Contexto:* saldo, movimientos y conciliación; el canal no puede ser dueño del dinero. *Decisión:* solo el core inserta `ledger_entries`; el saldo se deriva o se actualiza en la misma transacción del core; el canal pide `postTransfer` y no hace `UPDATE accounts`. *Alternativas:* que la app escriba el saldo y el core concilie de noche (descartada: dos escritores, dinero mentiroso); event sourcing completo el trimestre uno (aplazada: el equipo no opera replay todavía). *Consecuencias:* toda lectura de autorización va al core; hace falta idempotencia en `postTransfer`. *Deuda:* “aceptamos que el extracto del canal pueda ir 5 s atrasado, nunca la autorización”. *Revisión:* cualquier incidente de saldo distinto entre app y core. *Fitness:* test de arquitectura: el repositorio del canal no importa el cliente SQL de `ledger_entries`.

**ADR-B3 — Canal y caché de saldo.** *Estado:* aceptada. *Contexto:* pico de nómina; home pide saldo muchas veces por minuto. *Decisión:* caché de saldo en el canal con TTL 10 s; la autorización de transferencia lee el core. *Alternativas:* leer siempre el core (descartada: p95 de home inaceptable el día 1); TTL de 5 minutos (descartada: el cliente ve un saldo que ya no puede gastar y llama a soporte). *Consecuencias:* home puede mostrar un saldo de hace 10 s; no puede gastar de más por esa caché. *Deuda:* “aceptamos 10 s de frescura en home hasta que el core publique un read model de saldo”. *Revisión:* p95 de home y tasa de “saldo no coincide” en soporte. *Fitness:* hit ratio de la caché de home mayor o igual que 60 % en el ensayo de nómina; ninguna ruta de transferencia lee esa caché.

Las tres ADRs se sostienen entre sí: identidad no escribe el ledger; el ledger no cachea la autorización; el canal no se convierte en core. Eso es el mismo hilo que ADR-010, ADR-012 y el checkout sin Redis.

El gobierno del banco cabe en la misma tabla de fitness que el marketplace. Sin umbral, ADR-B3 vuelve a ser “caché de saldo” y el día 1 de nómina se discute a ojo.

| ADR | Función en cada PR | Ensayo fuera del PR | Reabre si |
|-----|--------------------|---------------------|-----------|
| ADR-B1 identidad | 100 % de `POST /transfers` exige token reforzado | Simulacro de phishing; abandono de login | Una ruta de cargo queda fuera del middleware |
| ADR-B2 ledger | El canal no importa el cliente SQL de `ledger_entries` | Conciliación diaria app vs core | Cualquier `UPDATE` de saldo desde el canal |
| ADR-B3 caché de home | Transferencia no lee la caché de home; TTL = 10 s | Hit ratio mayor o igual que 60 % en ensayo de nómina | p95 de home por encima de 300 ms o “saldo no coincide” en soporte |

```yaml
# Gate conceptual banca — el umbral vive junto a la ADR
fitness:
  - name: transferencia_con_token_reforzado
    adr: ADR-B1
    check: "rutas POST /transfers sin middleware == 0"
  - name: canal_no_escribe_ledger
    adr: ADR-B2
    check: "canal no importa ledger_entries"
  - name: home_ttl_diez_segundos
    adr: ADR-B3
    check: "ttl_home_s <= 10 y transferencia no lee cache_home"
```

Si el TTL de home pasa a 5 minutos “porque nómina saturó Redis”, ADR-B3 quedó sustituida de hecho: el cliente ve un saldo que ya no puede gastar. El mensaje de CI nombra la decisión, igual que en ADR-012.

### Ejemplo C — anti-ejemplo: “best practice microservicios”

**Entrega recibida.** Un ADR de media página. Título: “Adopción de microservicios”. Contexto: “la industria y las best practices recomiendan microservicios para escalar y desacoplar”. Decisión: “partiremos el marketplace en servicios”. Alternativas: “monolito (obsoleto)”. Consecuencias: “mayor agilidad”. Estado: aceptada. Sin escenario, sin medida, sin deuda, sin revisión, sin fitness function.

**Qué falta.** Contexto con fuerzas (11.11, equipo de seis, inventario legacy), no una moda. Una decisión que nombre el límite y los datos, no “partiremos en servicios”. Alternativas del mismo nivel (Redis, réplica, módulo de pagos), no “monolito obsoleto”. Un escenario con medida. Consecuencias de saga, on-call y plataforma, no solo “agilidad”. Deuda, revisión y una fitness function. Sin esos campos el laboratorio no puede evaluar la ADR.

**Por qué no pasa.** “Best practice” no es una fuerza. Microservicios no es una alternativa del mismo nivel que Redis (sección 1: estilo, decisión y táctica no se comparan así). Sin escenario, la ADR no puede fallar: dentro de un año nadie sabrá si había que extraer pagos por PCI o si bastaba un módulo. El laboratorio pide tres ADRs que no se contradigan; este texto ni siquiera es una ADR: es un eslogan.

**Qué entregarías en su lugar.** El ejemplo A, o las tres fichas largas de ADR-010 y ADR-012 más la provisional ADR-018. Si el dominio es banca, el ejemplo B. Cada una nombra una medida, dos alternativas reales y una deuda del tipo “aceptamos X hasta Y”.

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

**Siguiente:** [Capítulo 3](capitulo_03.md) — Diseño de dominio, DDD y límites internos
