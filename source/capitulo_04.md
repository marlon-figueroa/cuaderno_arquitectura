---
chapter: 4
part: estilos_y_patrones
status: complete
---

# Cap. 4: Monolito, monolito modular y microservicios

## Objetivos de aprendizaje

Al terminar este capítulo deberías poder:

- Distinguir **unidad de despliegue**, **límite de módulo** y **límite de equipo**, y explicar por qué no coinciden siempre.
- Decidir cuándo un **monolito** encaja y reconocer síntomas de acoplamiento interno antes de que el sistema se vuelva inoperable.
- Diseñar un **monolito modular**: APIs internas, datos por módulo y reglas que se pueden hacer cumplir en el repositorio.
- Evaluar **microservicios** como descomposición por dominio con propiedad de datos, no como “muchos repositorios”.
- Comparar los tres estilos en despliegue, consistencia, operación y organización, y registrar el trade-off (Capítulo 2).
- Proponer un **recorte de servicio** justificado en el marketplace B2C, sin convertir el recorte en un programa de modernización completo (eso es el Capítulo 14).
- Extraer un módulo paso a paso (contrato, dual-run del cliente, corte de JOIN) y reconocer un contraejemplo de Conway: muchos repos, un solo backlog.

## 1. Un espectro de estilos, no un premio

El Capítulo 1 presentó monolito, monolito modular y microservicios como **estilos**: familias de estructura con reglas distintas sobre qué se despliega junto y cómo se comunican las piezas. El error más caro es tratarlos como etapas de madurez. Son **puntos en un espectro de independencia**.

Tres preguntas separadas, que a menudo se mezclan:

| Pregunta | Respuesta en un monolito clásico | Respuesta en monolito modular | Respuesta en microservicios |
|----------|----------------------------------|-------------------------------|----------------------------|
| ¿Qué se despliega? | Un artefacto | Un artefacto | Varios artefactos independientes |
| ¿Dónde está el límite de cambio? | Difuso (paquetes, convención) | Módulos con API interna | Proceso, red y contrato versionado |
| ¿Quién puede avanzar sin coordinar un release? | Todo el equipo, o nadie si el build es frágil | Equipos si respetan módulos | Equipos dueños de cada servicio |

Un equipo de seis puede tener **límites de módulo** excelentes y un solo despliegue. Sesenta personas pueden tener veinte servicios y un release semanal coordinado si comparten base de datos. La independencia no la da el número de repositorios; la dan **contratos, datos y gobierno** (Capítulo 2).

El caso conductor sigue siendo el **marketplace B2C** del Capítulo 1: compradores, vendedores externos, pasarela de pago, inventario legacy y soporte. Aquí no rediseñamos el producto; partimos el **interior** de esa caja.

![Figura 3.1 — Tres puntos del espectro: un proceso con codigo mezclado, un proceso con limites de modulo, y varios servicios con datos propios.](imagenes/fig03_espectro_despliegue.svg)

Importan cuatro independencias: **despliegue**, **fallo**, **escala** y **equipo**. Microservicios las maximizan a costa de red y operación; el monolito las minimiza a cambio de simplicidad; el modular intenta las de cambio y equipo sin pagar aún proceso y red. Un p95 de búsqueda “menor que 400 ms” (Capítulo 1) no exige servicios: a menudo basta caché y un módulo de catálogo. Un escenario de **disponibilidad de cobro** sí empuja a aislar la pasarela, primero como módulo y después, si duele, como servicio. Escribe el escenario antes de dibujar cajas.

## 2. El monolito: cuándo encaja

Un **monolito** es una unidad desplegable que concentra la lógica de negocio del producto. Puede ser un proceso HTTP, un binario con workers embebidos o un “modular monolith” mal llamado si los paquetes no tienen dientes. Lo distintivo es: **un release mueve todo**.

### Ventajas reales (no nostálgicas)

- **Transacciones locales.** Reservar stock, crear pedido y marcar “pendiente de cobro” en PostgreSQL evita sagas el primer año, mientras el marketplace explora comisiones y devoluciones.
- **Rastreo sencillo.** El incidente “pagó y no hay pedido” se investiga en un proceso, no en tres colas.
- **Contrato implícito barato.** Un cambio de `Listing` se recompila; no hay `ListingUpdated` v2 el mes dos.
- **Operación mínima.** Un pipeline, un artefacto, un rol de base de datos. Encaja con equipos pequeños.

### Cuándo suele ser la decisión correcta

| Señal | Lectura |
|-------|---------|
| Dominio aún inestable (qué es un “pedido” cambia cada sprint) | Partir servicios congelaría malos límites |
| Un equipo o dos que se hablan a diario | El coste de red y de on-call no se amortiza |
| Tráfico heterogéneo todavía no demostrado | Escalar el proceso entero es más barato que operar N |
| Inventario legacy y pasarela son **sistemas externos**, no tu producto | El monolito puede ser adaptador; no hace falta “servicio inventario” interno el día uno |

Martin Fowler popularizó **Monolith First** no como dogma anti-microservicios, sino como hipótesis: hasta que el dominio y el dolor organizacional sean visibles, el coste de la distribución supera el beneficio.

### El monolito del marketplace, día uno

Tiene sentido un proceso que exponga la API HTTP, hable con la pasarela, consulte el inventario legacy y escriba en PostgreSQL, más un worker de correos si quieres aislar SMTP. Eso ya es el C4 de contenedores del Capítulo 1: un **monolito con un asíncrono local**. El Capítulo 5 cubre cuándo esos eventos cruzan procesos de verdad.

### Lo que el monolito no perdona

El riesgo no es “ser monolito”. Es **acoplamiento interno sin mapa**. Tablas que todo el mundo escribe, paquetes `utils` que importan dominio, y un `OrderService` que conoce HTML de vendedor, reglas de comisión y plantillas de correo. Ese sistema sigue siendo un solo despliegue, pero ya no es barato de cambiar. La cimentación del Capítulo 1 (decisiones) sigue ahí; el esqueleto se pudrió.

## 3. Acoplamiento interno: síntomas, causas y primeros frenos

El acoplamiento es el grado en que un cambio en un sitio obliga a cambiar otro. En un monolito el compilador y la base de datos **esconden** el acoplamiento: “compila, luego es que está bien”. Hasta que el viernes el deploy de un texto legal en FAQ tumba el checkout porque alguien reutilizó un enum.

### Síntomas que importan más que el número de líneas

| Síntoma | Qué suele haber debajo | Primer freno (aún monolito) |
|---------|------------------------|-----------------------------|
| Merge conflictivo en `models.py` / `entities.ts` cada semana | Modelo de datos global | Partir esquemas o paquetes por dominio |
| Un test de catálogo falla si no levantas pagos | Fixtures cruzadas; no hay API interna | Puertos de prueba; fakes por módulo |
| “Nadie toca el módulo de envíos” | Miedo, no complejidad inherente | Dueño explícito; tests de caracterización |
| Deploys de 40 minutos “por si acaso” | Suite acoplada; arranque pesado | Test pyramid por módulo; build incremental |
| Hotfix de comisión exige entender SMTP | Responsabilidad mezclada (Capítulo 1, SOLID) | Fachada de checkout que no envía correo |

### Tres formas de acoplamiento que aparecen juntas

**De conocimiento:** el módulo de pedidos importa clases internas de catálogo (`ListingRow`, no `ListingPublic`). **De datos:** foreign keys y transacciones que cruzan “dominios” que solo existen en la cabeza. **Temporal:** para publicar un cambio de precio hay que desplegar también el worker de ranking porque comparten un cron en el mismo binario.

```typescript
// Anti-patron: pedidos importa el almacenamiento de catalogo
import { listingTable } from "../catalog/internal/listingTable";

export async function addLine(orderId: string, listingId: string) {
  const row = await listingTable.findById(listingId);
}

// Puerto: el limite es el contrato, no HTTP
export interface CatalogReader {
  getPurchasable(listingId: string): Promise<PurchasableListing>;
}
```

En el mismo proceso el puerto es una interfaz y un adaptador SQL. El día que extraigas catálogo, el adaptador pasa a HTTP o a eventos (Capítulos 4 y 5). Si empiezas por HTTP “para estar listos”, pagas latencia y fallos parciales sin haber ganado un límite real.

### El gran lodazal (big ball of mud)

El **big ball of mud** (Foote y Yoder) crece por parches sin estructura. En el marketplace: una tabla `items` que sirve para anuncio, línea de carrito, almacén y ticket de soporte. El monolito no es el lodazal; el lodazal es la **ausencia de límites**. Extraer un microservicio de esa tabla copia el lodazal a la red.

Criterio práctico: si no puedes nombrar **qué no debe importar** un paquete, no tienes módulo. Tienes carpetas.

## 4. Monolito modular: un despliegue, límites que duelen si se cruzan

Un **monolito modular** mantiene **una unidad de despliegue** (o muy pocas: API + worker) y trata los módulos como si fueran candidatos a servicio: API explícita, datos propios, dueño, y tests que fallan si cruzas el límite. Es el puente más útil para el marketplace mientras el dominio se estabiliza y el equipo aún no justifica una malla de servicios. El **Capítulo 3** va antes: primero se nombran contextos, lenguaje e invariantes; después se decide si esos límites viven en un solo artefacto. Un módulo sin bounded context es una carpeta con pretensiones.

### Qué es un módulo aquí

No es una carpeta `modules/catalog`. Es un **bounded context** ligero (lenguaje de DDD sin exigir event sourcing):

- **Vocabulario propio.** En catálogo, `Listing` y `Visibility`. En pedidos, `Order` y `Line`. No un `Item` universal.
- **API interna.** Funciones o clases públicas; el resto es `internal` de verdad (visibilidad de paquete, lint, o test de arquitectura).
- **Datos.** Tablas o esquema PostgreSQL que solo ese módulo escribe. Otros leen por API o por una vista publicada, no por JOIN improvisado.
- **Dueño.** Un equipo o una persona rotativa con mandato de rechazar PRs que perforen el límite.

```yaml
# Mapa de módulos del marketplace (aún un artefacto)
modules:
  catalog:
    writes: [listings, listing_media, search_docs]
    api: [getPurchasable, searchListings, publishListing]
    team: catalog-squad
  checkout:
    writes: [carts, orders, order_lines]
    api: [placeOrder, getOrder]
    team: commerce-squad
  payments:
    writes: [payment_attempts, payment_receipts]
    api: [chargeOrder, refund]
    team: commerce-squad
  inventoryAdapter:
    writes: [stock_snapshots]  # cache local; el maestro es el legacy
    api: [checkAvailability, commitReservation]
    team: commerce-squad
  shipping:
    writes: [shipments, tracking_events]
    api: [scheduleShipment]
    team: ops-squad
  notifications:
    writes: [outbox_messages]
    api: [enqueue]
    team: platform
```

`inventoryAdapter` deja explícito que **no somos dueños** del stock maestro (restricción del Capítulo 1). No extraerás un “microservicio de inventario de verdad” hasta que el legado deje de ser sistema de registro: eso es modernización (Capítulo 14).

### APIs internas que no son teatro

Una API interna buena es **pequeña y estable**, no un reexport del modelo relacional.

```typescript
export type PurchasableListing = {
  listingId: string;
  sellerId: string;
  price: Money;
  title: string;
  isAvailable: boolean;
};

export interface CatalogModuleApi {
  getPurchasable(listingId: string): Promise<PurchasableListing | null>;
  searchListings(query: SearchQuery): Promise<SearchPage>;
}
```

Checkout no pregunta por `listing_media`. Notifications no conoce `Order`. Payments expone `chargeOrder(orderId, amount, idempotencyKey)`: el Capítulo 5 explica por qué esa clave importa cuando la pasarela se llama dos veces.

### Datos por módulo, sin fingir distribución

Reglas que se hacen cumplir en revisión y, mejor, en tests: **un solo módulo escribe** cada tabla; **prohibido FK** entre esquemas de distinto módulo (salvo `orders.listing_id` como identificador opaco); **transacciones** no cruzan módulos salvo un caso listado (`placeOrder` el día uno); **informes** multi-módulo van a un modelo de lectura, no a un JOIN en caliente desde la API pública.

<!-- figura: Monolito modular: catálogo y checkout en un proceso -->
```mermaid
flowchart TB
  api[API HTTP]
  catalog[Modulo catalogo]
  checkout[Modulo checkout]
  payments[Modulo pagos]
  dbCat[(schema catalog)]
  dbOrd[(schema orders)]
  dbPay[(schema payments)]
  api --> catalog
  api --> checkout
  checkout --> catalog
  checkout --> payments
  catalog --> dbCat
  checkout --> dbOrd
  payments --> dbPay
```

Las flechas de checkout hacia catálogo y pagos son **llamadas in-process**. El inventario legacy sigue fuera (C4 de contexto). El worker de notificaciones puede ser el segundo contenedor del Capítulo 1; lo modular es que checkout **no** abre SMTP.

Sin dientes el modular regresa al lodazal en un trimestre. Los dientes no son un framework: son **reglas que fallan en CI**.

```ini
# .importlinter (extracto): checkout no importa el modelo relacional de catalogo
[importlinter:contract:checkout-catalog]
name = Checkout habla a catalogo solo por CatalogModuleApi
type = forbidden
source_modules =
    marketplace.checkout
forbidden_modules =
    marketplace.catalog.tables
    marketplace.catalog.models
```

```
# CODEOWNERS: un PR que toca dos módulos pide dos dueños
/src/catalog/**   @catalog-squad
/src/checkout/**  @commerce-squad
```

Un test de arquitectura (ArchUnit, dep-cruiser o equivalente) y una mini-ADR del Capítulo 2 sobre transacciones cruzadas cierran el mismo contrato. Con dientes, muchos productos **nunca** necesitan el siguiente paso: eso es una decisión válida, no una etapa incompleta.

## 5. Microservicios: dominio, datos y Conway

Un **microservicio** es un **desplegable independiente** con ciclo de vida propio y, de forma no negociable, **datos que no comparte en escritura**. El tamaño en líneas engaña: 800 líneas dueñas de `payment_attempts` y publicadas sin coordinar catálogo sí lo son; 80 líneas contra la misma base que checkout son un **monolito distribuido**.

### Descomposición por dominio, no por capa técnica

Partir “frontend / backend / base de datos” o “el servicio de utilidades” produce fronteras que no coinciden con el cambio de negocio. La heurística útil es el **contexto delimitado**: qué lenguaje usa el experto, qué invariantes hay que proteger juntos, qué equipo puede ser dueño.

En el marketplace:

| Candidato | Lenguaje e invariantes | ¿Servicio o módulo? |
|-----------|------------------------|---------------------|
| Catálogo | Anuncio, visibilidad, búsqueda | Módulo largo tiempo; servicio si escala y equipo se separan |
| Checkout / pedidos | Carrito, pedido, estado de cobro | Núcleo; extraer tarde |
| Pagos | Intento, recibo, idempotencia, PCI | Candidato temprano a servicio o proceso aislado |
| Envíos | Manifiesto, tracking, transportista | Candidato si operaciones es otro equipo |
| Adaptador de inventario | Traducir SKU legado, reserva | Módulo; el legado no se “microservicia” por decreto |

Extraer **pagos** porque el dominio de cobro, el secreto PCI y el ritmo de cambio de la pasarela no son los de catálogo es descomposición por dominio. Extraer **“el servicio de repositorios SQL”** es descomposición por capa: todos los equipos siguen coordinando cada migración.

### Propiedad de datos

Si dos servicios escriben la misma tabla `orders`, no tienes microservicios: tienes una base compartida con latencia. Cada servicio publica **hechos** (eventos, Capítulo 5) o **APIs de lectura** (Capítulo 6). Las réplicas y los modelos de consulta se construyen aguas abajo. El checkout dueño de `orders` no deja que envíos haga `UPDATE orders SET status`. Envíos escribe `shipments` y emite `ShipmentDispatched`; checkout, si necesita el estado, lo proyecta.

<!-- figura: Servicios con datos propios -->
```mermaid
flowchart LR
  checkoutSvc[Servicio pedidos]
  paySvc[Servicio pagos]
  shipSvc[Servicio envios]
  ordersDb[(BD pedidos)]
  payDb[(BD pagos)]
  shipDb[(BD envios)]
  checkoutSvc --> ordersDb
  paySvc --> payDb
  shipSvc --> shipDb
  checkoutSvc -->|OrderPlaced| paySvc
  paySvc -->|PaymentCaptured| checkoutSvc
  checkoutSvc -->|OrderPaid| shipSvc
```

Ese diagrama ya es un sistema distribuido: fallos parciales, duplicados, orden. El Capítulo 5 es el manual de supervivencia. No extraigas el servicio el mismo sprint en que aprendes sagas.

### Ley de Conway

Melvin Conway observó que el sistema replica la estructura de comunicación de quien lo diseña. Si catálogo y checkout son el mismo squad y el mismo stand-up, forzar dos servicios añade reuniones de contrato. Si pagos es un equipo con on-call propio, compliance y un calendario de cambios de pasarela, **un servicio (o un módulo férreo)** alinea arquitectura y organización.

La lectura inversa: **si cambias la arquitectura sin cambiar equipos, Conway te devuelve el acoplamiento**. Veinte repositorios y un único backlog “plataforma marketplace” son un monolito distribuido. El gobierno del Capítulo 2 (quién decide límites y excepciones de datos) es parte del estilo, no un anexo de proceso.

### Contraejemplo de Conway: 20 repos, 1 backlog, 1 stand-up

El enunciado cabe en una frase de pasillo: “ya somos microservicios: tenemos veinte repositorios”. El contraejemplo se ve el lunes. Hay veinte repos (`marketplace-catalog`, `marketplace-checkout`, `marketplace-payments`, `marketplace-shipping`, y dieciséis más, algunos de una tabla). Hay **un** backlog “plataforma marketplace”. Hay **un** stand-up de cuarenta minutos donde catálogo, checkout, pagos y envíos cuentan el mismo ticket. El “dueño” de cada repo es quien tocó el último PR, no un equipo con on-call.

Eso no es un estilo de microservicios. Es un monolito cuyo compilador se sustituyó por la red y por Git.

**Síntomas que delatan el contraejemplo**

| Síntoma | Qué está pasando de verdad |
|---------|----------------------------|
| Un ticket de “cambiar la comisión” abre PRs en siete repos el mismo día | El lenguaje de pedido no está delimitado (Capítulo 3); el corte fue por carpeta o por tabla |
| El stand-up no puede terminar sin “¿quién despliega primero?” | El release sigue coordinado; la independencia de despliegue es ficticia |
| Nadie se atreve a fusionar `catalog` si `checkout` no ha pasado CI | Hay un contrato implícito y frágil, no un published language |
| Los incidentes se diagnostican en un canal único y un runbook único | El on-call no está alineado a servicio; Conway ya ganó |
| Aparece un repo `marketplace-common` con `Order`, `Listing` y `Money` | El shared kernel se comió los contextos; el Capítulo 3 avisó de este atajo |
| Cada “servicio” lee la base de otro “por si acaso” | No hay propiedad de datos; hay un monolito distribuido con latencia |

El daño no es estético. Cada repo añade pipeline, secretos, versión de API y un modo de fallo parcial. Si el cambio de negocio sigue cruzando los veinte, pagas la distribución **sin** comprar autonomía. El tiempo de ciclo empeora: lo que en el modular era un PR con dos CODEOWNERS ahora es una coreografía de merges.

**Por qué ocurre.** A menudo el equipo partió por moda o por un ADR del tipo “best practice microservicios” (el anti-ejemplo del laboratorio del Capítulo 2). Otras veces partió por organigrama técnico: un repo para el equipo de frontend, otro para “APIs”, otro para “datos”. Conway replica esa conversación: si todos hablan en el mismo stand-up, el sistema se comporta como un solo comité, da igual cuántos remotos de Git existan.

**Remedio: no más repos.** El primer movimiento no es crear el repo 21 ni “partir common en tres libs”. Es **devolver límites de dominio y de equipo**:

1. Congela la creación de repositorios. Un servicio nuevo exige mini-ADR (sección 8) y un escenario de calidad.
2. Dibuja el mapa de contextos del Capítulo 3. Si `Order` vive en `common`, el mapa está mintiendo.
3. Elige un backlog por contexto candidato, aunque el despliegue siga siendo uno. Un stand-up de checkout no discute el CSS del portal de vendedores.
4. Donde el límite de datos ya se cumple, puedes **reagrupar** repos hacia el monolito modular: un artefacto, módulos con dientes. Reagrupar no es un fracaso; es alinear despliegue y organización.
5. Solo cuando un contexto tenga dueño, datos propios y un dolor de la sección 7, extrae **ese** servicio. El dual-run de la sección siguiente asume que ese trabajo previo existe.

<!-- figura: Conway invertido: muchos repos y un backlog -->
```mermaid
flowchart TB
  standup[Un stand up]
  backlog[Un backlog]
  repoCatalog[Repo catalogo]
  repoCheckout[Repo checkout]
  repoPay[Repo pagos]
  repoCommon[Repo common]
  sharedDb[(BD compartida)]
  standup --> backlog
  backlog --> repoCatalog
  backlog --> repoCheckout
  backlog --> repoPay
  repoCatalog --> repoCommon
  repoCheckout --> repoCommon
  repoPay --> repoCommon
  repoCatalog --> sharedDb
  repoCheckout --> sharedDb
  repoPay --> sharedDb
```

Lee el diagrama: las flechas de gobierno bajan de un solo stand-up; las de datos convergen en una base y en `common`. Veinte cajas no aparecen porque no hacen falta para ver el acoplamiento. El remedio invierte las flechas: contextos con dueño, y solo entonces, quizá, procesos separados.

Ganas escala heterogénea, aislamiento de fallo y autonomía de release. Compras red, observabilidad, contratos versionados, consistencia eventual y una organización capaz de ser dueña de servicios. Sin esa organización, el estilo es teatro.

## 6. Comparativa: despliegue, consistencia, operación, organización

La tabla no declara un ganador. Declara **qué estás eligiendo** cuando dibujas el espectro.

| Dimensión | Monolito | Monolito modular | Microservicios |
|-----------|----------|------------------|----------------|
| **Despliegue** | Un artefacto; rollback simple; blast radius grande | Igual de simple en pipeline; módulos permiten tests más localizados | N pipelines; despliegue independiente; rollback parcial y compatibilidad hacia atrás |
| **Consistencia** | Transacción ACID entre casos de uso | ACID dentro del módulo; entre módulos, disciplina o transacción excepcional | Consistencia eventual; sagas y compensación (Capítulo 5) |
| **Operación** | Un proceso, una BD, un on-call | Similar; métricas por módulo si las instrumentas | Malla, colas, SLOs por servicio, incidentes parciales |
| **Organización** | Un backlog; riesgo de cuello de código | CODEOWNERS y APIs internas; equipos pueden paralelizar con un release compartido | Equipos alineados a servicio; contratos entre equipos |
| **Aislamiento de fallo** | Un memory leak tumba el producto | Un módulo puede degradar lógica, no el proceso | Un servicio cae; el resto sigue si hay degradación diseñada |
| **Coste de plataforma** | Bajo | Bajo–medio (linters, tests de arquitectura) | Alto (CI, secretos, tracing, malla, datos) |

La mantenibilidad se juega en APIs de módulo, no en “más repos”. La escalabilidad pide partir **el** servicio con escenario de carga, no todos. Observabilidad: en monolito, logs con nombre de módulo; en servicios, traza distribuida o no operas. Cada servicio es un objeto de factura y de atención humana.

### Anti-patrones de la comparativa

- **Monolito distribuido:** N procesos, una BD, un release coordinado: fallos de red sin autonomía.
- **Nanoservicios:** un servicio por tabla; el coste de contrato supera el dominio.
- **RPC interno en el modular:** gRPC “para poder extraer” compra distribución sin extraer.
- **Shared kernel gigante:** `marketplace-common` con entidades de todos los módulos.
- **Equipos horizontales** (frontend / backend / DBA) dueños de servicios verticales: Conway gana.

Cuando presentes la opción a producto, usa el lenguaje de trade-off del Capítulo 2: “ganamos isolation de cobro; perdemos transacción única y aceptamos una saga de checkout”. Sin alternativa descartada, no hay decisión: hay eslogan.

## 7. Camino de migración: recortar un servicio, no rehacer el paisaje

El Capítulo 14 cubre modernización de legado, strangler a escala y deuda acumulada. Aquí el alcance es más estrecho: **cómo pasar de un monolito (idealmente ya modular) a extraer uno o dos servicios cuando el dolor es concreto**. No es un programa de “cloud native”. Es un recorte con criterio.

### Condiciones que justifican extraer

Extrae cuando **al menos dos** de estas fuerzas empujan y puedes nombrar un escenario de calidad:

1. **Escala o recurso distintos.** El índice de búsqueda satura CPU; checkout no. Separar permite hardware o runtime distintos.
2. **Dominio de fallo distinto.** La pasarela o el SMTP no deben tumbar `placeOrder` más allá de un degradado diseñado.
3. **Ritmo y equipo distintos.** Un squad de envíos con transportistas y un calendario que no es el de catálogo.
4. **Restricción de seguridad o cumplimiento.** PCI, secretos de pasarela, residencia de datos.
5. **El límite modular ya existe y se cumple.** Si aún hay JOIN transversales, extraer copiará el lodazal a la red.

Si solo tienes (5) y curiosidad, **no extraigas**. Refuerza el módulo.

### Orden de recorte en el marketplace

Un orden defendible, no único:

1. **Notificaciones** (si aún viven en el request): ensayo barato de operación, bajo valor de negocio.
2. **Pagos:** PCI, idempotencia, Circuit Breaker hacia la pasarela (Capítulos 1 y 4).
3. **Envíos:** otro equipo y consistencia eventual natural.
4. **Catálogo de lectura:** cuando el escenario de rebajas no se resuelva con caché.
5. **Checkout** permanece en el corazón hasta que el lenguaje de pedido se estabilice.

No extraigas primero el adaptador de inventario **como sistema de registro**. Sigue siendo un anti-corruption layer hacia el legado. El Capítulo 14 hablará de sustituir ese maestro; aquí solo recortas lo que **tú** posees.

<!-- figura: Recorte de un módulo del monolito -->
```mermaid
flowchart LR
  mono[Monolito modular]
  recorte[Elegir modulo con dolor]
  contrato[Publicar API o eventos]
  dual[Doble escritura o facade]
  extraer[Proceso propio y BD propia]
  cortar[Apagar camino viejo]
  mono --> recorte --> contrato --> dual --> extraer --> cortar
```

### Mecánica breve del recorte (sin el catálogo de strangler)

- **Publica un contrato** (API o evento) que el monolito ya use **dentro** del proceso (el puerto del módulo).
- **Mueve escrituras** al nuevo almacén; evita dos dueños de `payment_attempts`.
- **Compatibilidad:** el primer consumidor es el propio monolito.
- **Corta** el código interno cuando el camino nuevo sea estable. El facade eterno es deuda.

El módulo de pagos pasa a ser un cliente HTTP envuelto en el **Circuit Breaker** del Capítulo 1. Timeouts y reintentos: Capítulo 5. Contratos HTTP y eventos: Capítulo 6. El recorte **cambia el conector**, no el lenguaje de `chargeOrder`.

No reescribas el monolito en una malla el mismo trimestre, ni uses el recorte como disfraz de reescritura (Capítulo 14). Si el problema es el inventario legacy, extraer catálogo no lo arregla.

### Extracción paso a paso: dual-run, cortar el JOIN, publicar el contrato

La sección anterior nombra condiciones y un orden. Esta subsección es el **procedimiento corto** para sacar **un** módulo que ya existe en el monolito modular. No es el strangler del Capítulo 14: allí el sistema de partida es un legado ERP, con maestros ajenos, ventanas de convivencia largas y a menudo un reemplazo de sistema de registro. Aquí el sistema de partida es **tu** monolito, el módulo ya tiene API interna, y el objetivo es un servicio con datos propios. Si el Capítulo 3 no ha nombrado el contexto, no empieces: extraer un límite que no existe copia el lodazal.

Toma como hilo el módulo de **pagos** del marketplace. El puerto `chargeOrder(orderId, amount, idempotencyKey)` ya lo usa checkout in-process. `payment_attempts` ya debería tener un solo escritor. Si checkout todavía hace `JOIN payment_attempts` para pintar “pagado”, el recorte aún no está listo: primero se corta ese JOIN **dentro** del monolito.

**Paso 1 — Publicar el contrato que el monolito ya debería usar.** Escribe el contrato como si el otro lado fuera un equipo distinto: operaciones, errores, idempotencia, qué no incluye. `chargeOrder` no devuelve la fila SQL; devuelve `PaymentResult` (`captured`, `declined`, `unknown`) y un `attemptId`. Versiona el contrato (`v1`). El Capítulo 6 detallará HTTP y eventos; aquí basta con que el contrato no sea el esquema.

**Paso 2 — Cortar el JOIN antes de cortar el proceso.** Sustituye cada lectura cruzada por una llamada al puerto o por un dato que checkout ya guarda (estado de cobro proyectado, `attemptId` opaco). Un test de arquitectura falla si `checkout` importa `payments.tables`. Este paso puede durar más que el despliegue del servicio: es trabajo de modularidad, no de Kubernetes. Mientras el JOIN viva, el dual-run mentirá: el cliente “nuevo” seguirá necesitando la base vieja.

**Paso 3 — Dual-run del cliente, no doble dueño de escritura.** El **cliente** de pagos (el adaptador dentro de checkout) puede llamar un tiempo al módulo in-process y, en sombra, al servicio nuevo, comparando `PaymentResult`. Eso es dual-run de **lectura o de ensayo**. La **escritura** de `payment_attempts` tiene un solo dueño en cada instante: o el módulo o el servicio, nunca los dos aceptando `chargeOrder` de producción. Doble escritura de dinero es un incidente, no una técnica de migración.

<!-- figura: Dual-run al extraer pagos -->
```mermaid
flowchart LR
  checkout[Checkout cliente]
  facade[Adaptador dual run]
  modulo[Modulo pagos]
  servicio[Servicio pagos]
  dbOld[(payments en monolito)]
  dbNew[(BD pagos)]
  checkout --> facade
  facade -->|camino vivo| modulo
  facade -->|sombra o corte| servicio
  modulo --> dbOld
  servicio --> dbNew
```

Durante el dual-run, las discrepancias se registran (`orderId`, `idempotencyKey`, resultado módulo, resultado servicio). Un umbral de discrepancia cero en un ensayo de staging es puerta para el corte. El Circuit Breaker del Capítulo 1 envuelve ya al cliente HTTP: si el servicio nuevo falla en sombra, el camino vivo sigue siendo el módulo.

**Paso 4 — Mover el almacén y el escritor.** Copia o migra `payment_attempts` al almacén del servicio. A partir del corte, el módulo in-process deja de escribir. Checkout solo habla con el adaptador HTTP. Los workers de conciliación leen el servicio, no la tabla vieja. Conserva la tabla vieja en solo lectura un tiempo corto, con fecha de apagado: el facade eterno es deuda (ya lo dijo la mecánica breve).

**Paso 5 — Cortar el camino viejo.** Cuando el dual-run lleva N días sin discrepancia y el runbook de pagos está en el on-call correcto, borra el adaptador in-process. El contrato `chargeOrder` v1 sigue. Checkout no “aprovecha el recorte” para rediseñar el agregado `Order`: eso era trabajo del Capítulo 3 y no se mezcla con el cambio de conector.

**Qué no hacer en estos cinco pasos**

- Extraer “para ir practicando microservicios” sin escenario de PCI, timeout de pasarela u on-call distinto.
- Empezar por un servicio de repositorios SQL compartido: todos los módulos seguirían coordinando cada migración (el ejemplo C del laboratorio).
- Dejar que el servicio nuevo lea `orders` con un JOIN “temporal”. Temporal, en datos, suele significar permanente.
- Aplicar este procedimiento al inventario legacy. Ese maestro no es un módulo tuyo; modernizarlo es el Capítulo 14.

El resultado observable: checkout sigue diciendo `chargeOrder`; pagos tiene proceso, despliegue y base propios; no queda un JOIN de checkout a `payment_attempts`. Si al terminar el dual-run todavía necesitas ese JOIN, no has extraído un servicio: has partido el proceso y dejado el acoplamiento.

## 8. Criterio de decisión: una mini-ADR por límite

Antes de crear un repositorio, escribe cinco líneas (plantilla del Capítulo 1, gobierno del Capítulo 2):

- **Contexto:** rebajas 11.11; el p95 de búsqueda empuja CPU compartida con checkout; el squad de catálogo espera el freeze de pagos.
- **Decisión:** mantener un solo artefacto; partir esquemas `catalog` y `orders`; extraer **solo** el servicio de pagos en el siguiente trimestre.
- **Alternativas:** extraer catálogo ahora (descartado: el límite de datos aún comparte `items`); extraer notificaciones primero como ensayo (aceptable en paralelo, bajo riesgo).
- **Consecuencias:** checkout pierde transacción con cobro; hay que diseñar saga e idempotencia; se gana aislamiento PCI y on-call de pagos.
- **Estado:** propuesta / aceptada.

Esa ADR es el artefacto que impide la moda. Revisa cada seis meses: si el monolito modular cumple los escenarios, **no hay etapa siguiente obligatoria**.

## 9. Errores frecuentes en el marketplace

El espectro de este capítulo se elige con escenario y con límite de dominio (Capítulo 3). En el hilo B2C los recortes prematuros copian el lodazal a la red: checkout sigue haciendo JOIN a `listings`, pagos comparte `orders`, y el inventario legacy se “microservicia” sin ser nuestro. Esta sección nombra errores de despliegue y de módulo, no de DDD: el mapa puede existir y el artefacto seguir acoplado.

| Error | Síntoma | Causa | Corrección |
|-------|---------|-------|------------|
| JOIN de checkout a `listings` | Un deploy de catálogo rompe el recibo | El módulo no tiene API interna; `listingId` dejó de ser opaco | `CatalogModuleApi.getPurchasable`; test que falle si checkout importa `catalog.tables` |
| Extraer pagos con JOIN vivo | El servicio nuevo sigue leyendo `orders` | Se cortó el proceso antes de cortar el dato | Dual-run del cliente; un solo escritor de `payment_attempts`; checkout guarda `attemptId` opaco |
| Inventario como sistema de registro | Un “servicio de stock” decrementa un entero local | Se ignora la restricción: el maestro es el legado | `inventoryAdapter` traduce SOAP; no se extrae como dueño de existencias |
| Veinte repos, un backlog | El stand-up pregunta quién despliega primero | Conway: organigrama de comité, Git de microservicios | Dueño por contexto; reagrupar al modular si el límite de datos no existe |
| RPC interno “para extraer luego” | gRPC entre `catalog` y `checkout` en el mismo host | Se paga red sin ganar límite | Puerto in-process; HTTP solo cuando el recorte esté decidido |
| Servicio de repositorios SQL | Todos los módulos llaman a `sql-repository-service` | Partición por capa técnica | SQL dentro del módulo dueño; APIs de negocio, no `SELECT` remoto |

El diagrama muestra el error de recorte: pagos ya es proceso, pero checkout todavía lee `payment_attempts`. Eso no es un servicio; es un JOIN con latencia.

<!-- figura: Error: checkout leyendo la base de pagos -->
```mermaid
flowchart LR
  checkoutMod[Modulo checkout]
  paymentsSvc[Servicio pagos]
  dbPay[(BD pagos)]
  dbOrders[(schema orders)]
  checkoutMod -->|chargeOrder| paymentsSvc
  paymentsSvc --> dbPay
  checkoutMod -.->|JOIN ilegal| dbPay
  checkoutMod --> dbOrders
```

La flecha punteada es el fallo. Mientras viva, el dual-run miente: el cliente “nuevo” sigue necesitando la base de pagos para pintar “pagado”. La corrección es proyectar el estado de cobro en checkout o preguntar por el puerto, nunca un `SELECT` cruzado.

> **Detén y diseña.** En el mapa de módulos del laboratorio, elige un JOIN que hoy cruza `checkout` y `catalog` o `payments`. Escribe la operación de API interna que lo sustituye y el test de CI que rechazaría el PR. Si no puedes nombrar qué **no** debe importar `checkout`, todavía no hay módulo: hay carpetas. No propongas extraer un servicio hasta que ese test exista.

### Cortar el JOIN antes de cortar el proceso

El procedimiento de la sección 7 es explícito: publicar `chargeOrder` v1, sustituir lecturas cruzadas, dual-run del **cliente**, un solo dueño de escritura, cortar el camino viejo. El error frecuente es desplegar `payments-svc` el lunes y dejar el JOIN “una semana”. En datos, temporal suele significar permanente. El síntoma: el servicio de pagos no puede migrar `payment_attempts` porque checkout pinta el recibo con un `SELECT`. La corrección cabe en el monolito modular: checkout guarda `attemptId` y un estado de cobro proyectado; el test de arquitectura falla si importa `payments.tables`.

Doble escritura de dinero no es dual-run. Dual-run compara `PaymentResult` en sombra. La captura de producción tiene un solo escritor en cada instante: o el módulo o el servicio. Dos `chargeOrder` aceptados es un incidente, no una técnica de migración.

### El legado no se extrae como catálogo

`inventoryAdapter` escribe como mucho `stock_snapshots`. El maestro sigue en el SOAP. Un error de moda es crear `inventory-service` el día uno para “tener microservicios de stock”. Ese proceso finge una propiedad de datos que no tenemos y, peor, invita a checkout a tratar el snapshot como reserva. La corrección: el adaptador sigue siendo ACL; `commitReservation` habla con el legado; el snapshot sirve a la ficha, no a confirmar una venta en rebajas. Modernizar el maestro es el Capítulo 14.

Catálogo tampoco se extrae solo porque el 11.11 duele. El escenario de p95 menor que 400 ms se ataca primero con ADR-012 y esquema propio. Extraer catálogo exige escala o equipo distintos **y** un límite modular que ya se cumpla. Si aún hay `items` universal, el recorte copia el lodazal.

### Un artefacto puede ser la decisión correcta

La mini-ADR de la sección 8 admite no extraer nada. El error simétrico al de los veinte repos es tratar el monolito modular como etapa incompleta. Si `catalog`, `checkout` y `payments` tienen API interna, escrituras exclusivas y CODEOWNERS, y el equipo es de seis, partir procesos compra on-call y sagas sin comprar autonomía. Conway avisa: si el stand-up sigue siendo uno, los servicios se comportarán como un comité.

Cuando sí extraigas, el orden defendible sigue siendo notificaciones (ensayo), pagos (PCI, timeout de pasarela), envíos (otro equipo). Checkout permanece en el corazón hasta que el lenguaje de pedido se estabilice. Cada recorte lleva mini-ADR con alternativa descartada: “seguir con módulo” es una alternativa real, no un insulto.

## Resumen del capítulo

1. Monolito, monolito modular y microservicios son un **espectro de independencia** (despliegue, fallo, escala, equipo), no un ranking de modernidad.
2. El monolito encaja cuando el dominio se explora, el equipo es pequeño y las transacciones locales reducen modos de fallo; el riesgo es el **acoplamiento interno**, no el estilo en sí.
3. Síntomas útiles: deploys temerosos, tests cruzados, modelo de datos global, un hotfix que exige entender tres dominios.
4. El **monolito modular** conserva un despliegue y exige API interna, datos por módulo, dueño y tests que muerden.
5. Los **microservicios** se definen por desplegable independiente y **propiedad de datos**; partir por capas técnicas produce un monolito distribuido.
6. La **Ley de Conway** alinea o sabotea el estilo: veinte repos con un backlog y un stand-up son un monolito distribuido; el remedio es dueño y límite, no más repositorios.
7. La comparativa se juega en despliegue, consistencia, operación y organización; cada ganancia de aislamiento se paga en plataforma y en consistencia eventual.
8. El **recorte** extrae un módulo que ya duele, publica un contrato, corta el JOIN y hace dual-run del cliente; no sustituye un programa de modernización del ERP (Capítulo 14).
9. Extrae cuando coinciden dolor de escala o fallo, equipo distinto y un límite modular real (Capítulo 3); si solo hay curiosidad, refuerza el módulo.
10. Cada límite nuevo merece una **mini-ADR** con alternativa descartada y consecuencias sobre sagas, PCI o time-to-market.

## Preguntas de repaso

1. ¿En qué se diferencia un límite de **módulo** de una unidad de **despliegue**? Pon un ejemplo con el marketplace.
2. Nombra tres ventajas concretas de un monolito en el primer año de un producto y una condición bajo la cual dejan de compensar.
3. Un test de catálogo no arranca sin la pasarela de pago. ¿Qué tipo de acoplamiento es y qué harías la semana siguiente sin extraer un servicio?
4. ¿Por qué una carpeta `modules/catalog` no basta para hablar de monolito modular?
5. Diseña la API interna mínima entre checkout y catálogo: tres operaciones, ningún campo de almacenamiento interno.
6. ¿Qué invariante rompe que envíos haga `UPDATE` sobre la tabla `orders` de otro servicio?
7. Explica la Ley de Conway con un contraejemplo: veinte servicios y un solo squad. ¿Qué estilo tienes de verdad?
8. Completa el trade-off: “Extraemos pagos porque… y aceptamos…”.
9. ¿Qué evidencias pedirías antes de extraer el catálogo y no solo añadir caché (Capítulo 1)?
10. ¿Qué parte de una migración de legado **no** resolverías con el recorte de este capítulo y dejarías para el Capítulo 14?

## Laboratorio práctico: partir el marketplace B2C

**Objetivo:** pasar del C4 del Capítulo 1 a un **mapa de módulos** con datos y APIs internas, y decidir **qué extraer** (si algo) con una mini-ADR. El producto sigue siendo el marketplace: compradores, vendedores, pasarela, inventario legacy, soporte.

### Pasos

1. **Inventario.** Lista 6–10 capacidades (catálogo, carrito, cobro, stock, envío, notificaciones, soporte, comisiones) y agrúpalas en módulos. Marca **adaptadores** a sistemas que no posees (pasarela, inventario legacy).
2. **Datos.** Por módulo: tablas que escribe y una consulta que hoy es JOIN y mañana será API. Prohibido un `items` universal sin una frase de justificación.
3. **APIs internas.** 2–4 operaciones públicas por módulo. Checkout no envía correo; pagos recibe `idempotencyKey`; inventario expone `checkAvailability` / `commitReservation`.
4. **Reglas.** Una regla de CI o CODEOWNERS que falle si `checkout` importa `catalog/internal`.
5. **Recorte.** Cero o un servicio a extraer en seis meses, con escenario de calidad. Si eliges cero, di qué módulo reforzarías y por qué.
6. **Mini-ADR.** Cinco campos, una alternativa descartada y el impacto en consistencia (transacción local vs saga, Capítulo 5).

### Criterios de autoevaluación

- [ ] El diagrama de módulos no muestra frameworks internos como si fueran dominio (no hay caja “Redis” como módulo de negocio).
- [ ] Cada módulo tiene escrituras exclusivas; el inventario legacy está etiquetado como maestro externo.
- [ ] Las APIs internas caben en una pantalla y no reexportan filas SQL.
- [ ] Hay al menos una regla de cumplimiento (test de arquitectura, CODEOWNERS o linter) descrita con un ejemplo de PR que rechazaría.
- [ ] La decisión de extraer o no extraer cita un escenario de calidad y una alternativa descartada.
- [ ] No has propuesto reescribir el legado de inventario; has dejado ese alcance para modernización.

Entrega sugerida: `imagenes/lab03-modulos.md` con el mapa Mermaid, la tabla de datos y la ADR.

### Ejemplo A — marketplace B2C

**Módulos:** `catalog`, `checkout`, `payments`, `inventoryAdapter`, `shipping`, `notifications`, `support`. Un artefacto `marketplace-api` más worker `marketplace-notifier`.

**Datos:** `catalog` escribe `listings`; `checkout` escribe `orders` y guarda `listing_id` opaco; `payments` escribe `payment_attempts`; `inventoryAdapter` escribe `stock_snapshots` (caché) y llama al legado para reservar.

**API interna:** `CatalogModuleApi.getPurchasable`, `PaymentsModuleApi.chargeOrder`, `InventoryAdapter.checkAvailability`.

**Recorte:** extraer **pagos** en el siguiente trimestre (PCI, timeouts de pasarela, on-call distinto). No extraer catálogo (el escenario de rebajas se ataca con caché y esquema propio). No extraer inventario (no somos sistema de registro).

<!-- figura: Laboratorio A: contenedores del monolito -->
```mermaid
flowchart TB
  spa[SPA Web]
  api[marketplace-api]
  catalog[catalog]
  checkout[checkout]
  paymentsMod[payments]
  inv[inventoryAdapter]
  pasarela[Pasarela de pago]
  legado[Inventario legacy]
  spa --> api
  api --> catalog
  api --> checkout
  checkout --> catalog
  checkout --> paymentsMod
  checkout --> inv
  paymentsMod --> pasarela
  inv --> legado
```

**Mini-ADR (extracto):** freeze de checkout al cambiar el conector de la pasarela → servicio `payments` con BD propia; alternativa descartada = seguir con módulo (PCI y secretos); consecuencias = saga e idempotencia (Capítulo 5) en lugar de transacción única.

### Ejemplo B — fintech de billetera

El dominio cambia; el mapa de módulos no. Una billetera digital permite **cargar saldo**, **pagar** a un comercio y **retirar**. Hay un proveedor KYC externo y un procesador de pagos. El invariante de dinero vive en el **ledger**, no en la pantalla de saldo.

**Módulos (un artefacto `wallet-api` más worker de avisos):** `ledger` (asientos, saldo derivado, invariante de partida doble), `kyc` (estado de verificación, límites según nivel), `payments` (intentos contra el procesador, idempotencia), `notifications` (outbox de avisos), `kycAdapter` (ACL hacia el proveedor KYC). El Capítulo 3 pediría primero el lenguaje: asiento, intento de carga, nivel KYC. Sin eso, `kyc` acaba escribiendo el saldo “para desbloquear al usuario”.

**Datos.** `ledger` escribe `ledger_entries` y es el único que puede alterar el saldo. `kyc` escribe `kyc_cases`. `payments` escribe `payment_attempts`. `notifications` escribe `outbox_messages`. Prohibido un `users.balance` que actualicen tres módulos. El proveedor KYC es maestro externo de la evidencia; tú guardas el **resultado traducido**, no el PDF crudo como si fuera el ledger.

**APIs internas.** `LedgerApi.postTransfer(idempotencyKey, debit, credit, amount)`, `KycApi.currentLevel(walletId)`, `PaymentsApi.chargeTopUp(...)`. Pagar a un comercio pide nivel KYC, luego asiento, luego aviso. Notifications no conoce el asiento; reacciona a un hecho interno `TransferPosted`.

**Regla.** CI falla si `notifications` importa `ledger.tables` o si `kyc` ejecuta `UPDATE` sobre saldo.

**Recorte.** En seis meses, extraer **solo** `notifications` como ensayo de operación, o `payments` si el procesador y PCI lo exigen. **No** extraer el ledger: es el núcleo transaccional y el lenguaje de asiento aún se estabiliza. **No** extraer el adaptador KYC como sistema de registro.

**Mini-ADR.** *Contexto:* un pago a comercio hoy actualiza `users.balance` y llama al procesador en el mismo request; un timeout deja saldo y cobro desalineados. *Decisión:* un artefacto; `ledger` dueño de asientos; `payments` dueño de intentos; el saldo de pantalla se lee del ledger. *Alternativa descartada:* extraer ya tres servicios (el equipo es uno; Conway). *Consecuencias:* transacción local entre asiento e intento mientras sigan in-process; si más adelante se extrae payments, hará falta idempotencia y saga (Capítulo 5). *Estado:* aceptada.

El flujo cabe en una frase: la app llama a `wallet-api`; un pago consulta nivel KYC, asienta en el ledger y deja el aviso en el outbox; el adaptador KYC habla con el proveedor; payments habla con el procesador. Nadie más escribe el saldo.

La tabla de dueños evita el `users.balance` que tres módulos actualizan. Es el mismo diente que `checkout` escribe `orders` y `payments` escribe `payment_attempts`.

| Módulo | Escribe en exclusiva | Lee por API | JOIN prohibido |
|--------|----------------------|-------------|----------------|
| `ledger` | `ledger_entries` | — | `kyc` no hace `UPDATE` de saldo |
| `kyc` | `kyc_cases` | `LedgerApi` solo si hace falta un límite | No lee `payment_attempts` |
| `payments` | `payment_attempts` | `KycApi.currentLevel` | No asienta en el ledger |
| `notifications` | `outbox_messages` | Hecho `TransferPosted` | No importa `ledger.tables` |
| `kycAdapter` | resultado traducido | Proveedor KYC externo | No guarda el PDF como si fuera el ledger |

```yaml
# Mapa conceptual wallet-api — un artefacto, escrituras exclusivas
modules:
  ledger:
    writes: [ledger_entries]
    api: [postTransfer, currentBalance]
  payments:
    writes: [payment_attempts]
    api: [chargeTopUp]
  kyc:
    writes: [kyc_cases]
    api: [currentLevel]
forbidden:
  - notifications importa ledger.tables
  - kyc UPDATE saldo
recorte_seis_meses: notifications o payments; nunca el ledger el trimestre uno
```

Los artefactos coinciden con el ejemplo A: módulos, escrituras exclusivas, APIs internas, una regla de CI, cero o un recorte, mini-ADR. Cambia el invariante (partida doble frente a “no vender de más”). Si `payments` se extrae más adelante, el dual-run compara el resultado del intento; el ledger no se parte “para acompañar”.

### Ejemplo C — anti-ejemplo: extraer el “servicio de repositorios SQL”

**Entrega recibida.** El mapa tiene módulos `controllers`, `services` y `repositories`. La “API interna” es `OrderRepository.save`. El recorte propuesto: un microservicio `sql-repository-service` al que todos los demás llaman para leer y escribir PostgreSQL. El diagrama muestra cinco procesos y un cilindro. La mini-ADR dice: “extraemos la capa de datos para desacoplar y poder escalar la base”. No hay tabla de dueños. `checkout` y `catalog` siguen haciendo JOIN a través del nuevo servicio, que reexporta SQL.

**Por qué suspende.**

1. **Parte por capa técnica, no por dominio.** El Capítulo 3 y la sección 5 de este capítulo lo prohíben: frontend / backend / datos no son bounded contexts. Cada cambio de comisión sigue cruzando controllers, services y el nuevo repo remoto.
2. **No hay propiedad de datos.** Un servicio dueño de “todo el SQL” es un DBA con latencia. Checkout y catálogo siguen siendo dos escritores lógicos de un modelo compartido.
3. **El JOIN no se cortó: se hizo remoto.** El dual-run no puede comparar un contrato de negocio porque el contrato es `SELECT`. Cada extracción futura seguirá pidiendo permiso al servicio de repositorios.
4. **Conway empeora.** Un equipo “de datos” se vuelve el stand-up de todos. Veinte features esperan un cambio de query. Es el contraejemplo de la sección 5, con un repo menos de adorno.
5. **La ADR no tiene escenario.** “Escalar la base” no dice p95, ni PCI, ni on-call. Extraer repositorios no aísla el fallo de la pasarela.

**Qué entregarías en su lugar.** El ejemplo A o el B: módulos con vocabulario (`ledger`, `checkout`, `payments`), un escritor por tabla, APIs que no reexportan filas, y un recorte de un módulo de dominio si hay dolor. El SQL vive **dentro** del módulo o del servicio dueño, no como producto interno para el resto.

Si tu diagrama tiene una caja “repositorios” o “base de datos” como servicio de negocio, no has partido el monolito: has puesto la misma base detrás de HTTP.

## Glosario

| Término | Definición breve |
|---------|------------------|
| **Anti-corruption layer** | Adaptador que traduce un legado (inventario) al lenguaje de tu módulo, sin copiar su modelo. |
| **API interna** | Contrato de un módulo dentro del mismo proceso; no implica HTTP. |
| **Big ball of mud** | Sistema crecido por parches sin límites; el estilo de despliegue no lo cura. |
| **Bounded context** | Frontera de lenguaje e invariantes; candidato a módulo o servicio. |
| **CODEOWNERS** | Mecanismo de revisión por directorio que da dientes al dueño del módulo. |
| **Conway (ley de)** | El diseño replica las vías de comunicación de la organización. |
| **Desplegable independiente** | Artefacto que se publica y se revierte sin un release coordinado del resto. |
| **Dueño de datos** | Único escritor de un conjunto de tablas o de un flujo de eventos. |
| **Identificador opaco** | Clave de otro módulo guardada sin FK ni JOIN de escritura. |
| **Límite de módulo** | Restricción de importación, datos y vocabulario dentro de un artefacto. |
| **Monolito** | Una unidad de despliegue que concentra la lógica de producto. |
| **Monolito distribuido** | Varios procesos con datos o releases acoplados; se pagan fallos de red sin autonomía. |
| **Monolito modular** | Un despliegue (o pocos contenedores) con módulos de API y datos propios. |
| **Monolith first** | Hipótesis de empezar cohesionado hasta ver dolor de dominio y de organización. |
| **Nanoservicio** | Servicio tan fino que el coste de contrato supera el dominio. |
| **Propiedad de datos** | Invariante de microservicios: nadie más escribe tu almacén. |
| **Recorte de servicio** | Extracción de un módulo ya delimitado a un proceso y almacén propios. |
| **Dual-run** | El cliente ensaya el camino nuevo (a menudo en sombra) mientras el camino vivo sigue; la escritura de registro tiene un solo dueño. |
| **Shared kernel** | Código o modelo compartido entre contextos; útil en dosis, tóxico en “common.jar”. |
| **Unidad de despliegue** | Lo que el pipeline publica juntos y el rollback mueve juntos. |
| **Vocabulario propio** | Nombres e invariantes que no se reutilizan entre módulos (`Listing` vs `Order`). |

## Lecturas recomendadas

- Sam Newman — *Building Microservices* (descomposición, datos, operación; contraste honesto con el coste).
- Sam Newman — *Monolith to Microservices* (patrones de recorte; no sustituye un plan de modernización amplio).
- Mark Richards, Neal Ford — *Fundamentals of Software Architecture* (estilos, trade-offs, características de arquitectura).
- Martin Fowler — [MonolithFirst](https://martinfowler.com/bliki/MonolithFirst.html) y notas sobre microservicios (hipótesis, no prohibición).
- Melvin E. Conway — “How Do Committees Invent?” (origen de la ley de Conway).
- Brian Foote, Joseph Yoder — “Big Ball of Mud” (cómo se degrada un sistema sin límites).

**Anterior:** [Capítulo 3](capitulo_03.md) — Diseño de dominio, DDD y límites internos

**Siguiente:** [Capítulo 5](capitulo_05.md) — Arquitecturas orientadas a eventos y sistemas distribuidos
