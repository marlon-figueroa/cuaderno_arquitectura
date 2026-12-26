---
chapter: 3
part: estilos_y_patrones
status: complete
---

# Cap. 3: Monolito, monolito modular y microservicios

## Objetivos de aprendizaje

Al terminar este capítulo deberías poder:

- Distinguir **unidad de despliegue**, **límite de módulo** y **límite de equipo**, y explicar por qué no coinciden siempre.
- Decidir cuándo un **monolito** encaja y reconocer síntomas de acoplamiento interno antes de que el sistema se vuelva inoperable.
- Diseñar un **monolito modular**: APIs internas, datos por módulo y reglas que se pueden hacer cumplir en el repositorio.
- Evaluar **microservicios** como descomposición por dominio con propiedad de datos, no como “muchos repositorios”.
- Comparar los tres estilos en despliegue, consistencia, operación y organización, y registrar el trade-off (Capítulo 2).
- Proponer un **recorte de servicio** justificado en el marketplace B2C, sin convertir el recorte en un programa de modernización completo (eso es el Capítulo 11).

## 1. Un espectro de estilos, no un premio

El Capítulo 1 presentó monolito, monolito modular y microservicios como **estilos**: familias de estructura con reglas distintas sobre qué se despliega junto y cómo se comunican las piezas. El error más caro es tratarlos como etapas de madurez (“si somos serios, ya deberíamos estar en microservicios”). Son **puntos en un espectro de independencia**.

Tres preguntas separadas, que a menudo se mezclan:

| Pregunta | Respuesta en un monolito clásico | Respuesta en monolito modular | Respuesta en microservicios |
|----------|----------------------------------|-------------------------------|----------------------------|
| ¿Qué se despliega? | Un artefacto | Un artefacto | Varios artefactos independientes |
| ¿Dónde está el límite de cambio? | Difuso (paquetes, convención) | Módulos con API interna | Proceso, red y contrato versionado |
| ¿Quién puede avanzar sin coordinar un release? | Todo el equipo, o nadie si el build es frágil | Equipos si respetan módulos | Equipos dueños de cada servicio |

Un equipo de seis personas puede tener **límites de módulo** excelentes y un solo despliegue. Un grupo de sesenta puede tener veinte servicios y seguir coordinando un release semanal porque comparten base de datos y un calendario de “ventana de despliegue”. La independencia no la da el número de repositorios; la dan **contratos, datos y gobierno** (Capítulo 2).

El caso conductor sigue siendo el **marketplace B2C** del Capítulo 1: compradores, vendedores externos, pasarela de pago, inventario legacy y equipo de soporte. En este capítulo no rediseñamos el producto; decidimos **cómo partir el interior** de esa caja.

![Figura 3 — Tres puntos del espectro: un proceso con codigo mezclado, un proceso con limites de modulo, y varios servicios con datos propios.](imagenes/fig03_espectro_despliegue.svg)

### Independencia que sí importa

Independencia de **despliegue** (puedo publicar catálogo sin tocar checkout), de **fallo** (un worker de correo caído no tumba el cobro), de **escala** (lecturas de búsqueda crecen distinto que escrituras de pedido) y de **equipo** (el grupo de catálogo no espera al de pagos para mergear). Microservicios maximizan las cuatro a costa de red, consistencia y operación. El monolito las minimiza a cambio de simplicidad. El monolito modular intenta las de **cambio y equipo** sin pagar todavía las de **proceso y red**.

### Relación con atributos de calidad

Recuerda los escenarios del Capítulo 1. Un p95 de búsqueda “menor que 400 ms” en rebajas no exige por sí solo microservicios: a menudo basta caché y un módulo de catálogo con modelo de lectura propio. Un escenario de **disponibilidad de cobro** (el catálogo puede degradarse; el checkout no) sí empuja a aislar el adaptador de pasarela, primero como módulo y después, si duele, como servicio. Escribe el escenario antes de dibujar cajas.

## 2. El monolito: cuándo encaja

Un **monolito** es una unidad desplegable que concentra la lógica de negocio del producto. Puede ser un proceso HTTP, un binario con workers embebidos o un “modular monolith” mal llamado si los paquetes no tienen dientes. Lo distintivo es: **un release mueve todo**.

### Ventajas reales (no nostálgicas)

- **Transacciones locales.** Reservar stock, crear pedido y marcar “pendiente de cobro” en una misma transacción de PostgreSQL evita sagas el primer año. Para un marketplace que aún explora comisiones y políticas de devolución, eso no es pereza: es reducir modos de fallo.
- **Rastreo sencillo.** Una traza, un log, un depurador. El incidente de “el comprador pagó y no hay pedido” se investiga en un proceso, no en tres colas.
- **Contrato implícito barato.** Un cambio de `Listing` se recompila. No hay versión v2 de un evento `ListingUpdated` el mes dos del producto.
- **Operación mínima.** Un pipeline, un artefacto, un rol de base de datos. Encaja con equipos pequeños y con restricciones de personal de plataforma.

### Cuándo suele ser la decisión correcta

| Señal | Lectura |
|-------|---------|
| Dominio aún inestable (qué es un “pedido” cambia cada sprint) | Partir servicios congelaría malos límites |
| Un equipo o dos que se hablan a diario | El coste de red y de on-call no se amortiza |
| Tráfico heterogéneo todavía no demostrado | Escalar el proceso entero es más barato que operar N |
| Inventario legacy y pasarela son **sistemas externos**, no tu producto | El monolito puede ser adaptador; no hace falta “servicio inventario” interno el día uno |
| Time-to-market del Capítulo 1 prima sobre autonomía de flotas | Un despliegue, una historia de usuario de punta a punta |

Martin Fowler popularizó **Monolith First** no como dogma anti-microservicios, sino como hipótesis: hasta que el dominio y el dolor organizacional sean visibles, el coste de la distribución supera el beneficio.

### El monolito del marketplace, día uno

Tiene sentido un proceso que exponga la API HTTP, hable con la pasarela, consulte el inventario legacy y escriba en PostgreSQL, más un worker de correos si quieres aislar SMTP. Eso ya es el diagrama C4 de contenedores del Capítulo 1. No es “atrasado”: es un **monolito con un asíncrono local**. El Capítulo 4 cubre cuándo esos eventos cruzan procesos de verdad.

```yaml
# Despliegue inicial del marketplace (un artefacto, dos procesos)
application:
  name: marketplace-api
  owns:
    - catalog
    - checkout
    - payments_adapter
    - inventory_adapter
    - support_inbox
worker:
  name: marketplace-notifier
  consumes: local_outbox_or_queue
database:
  engine: PostgreSQL
  note: "Una instancia; esquemas aun por definir en seccion 4"
```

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
| Un índice nuevo en `listings` bloquea escrituras de `orders` | Una base, un lock, muchos dueños | Tablas por esquema; menos joins transversales |
| Hotfix de comisión exige entender SMTP | Responsabilidad mezclada (Capítulo 1, SOLID) | Fachada de checkout que no envía correo |

### Tres formas de acoplamiento que aparecen juntas

**De conocimiento:** el módulo de pedidos importa clases internas de catálogo (`ListingRow`, no `ListingPublic`). **De datos:** foreign keys y transacciones que cruzan “dominios” que solo existen en la cabeza. **Temporal:** para publicar un cambio de precio hay que desplegar también el worker de ranking porque comparten un cron en el mismo binario.

```typescript
// Anti-patron: pedidos conoce el almacenamiento de catalogo
import { listingTable } from "../catalog/internal/listingTable";

export async function addLine(orderId: string, listingId: string) {
  const row = await listingTable.findById(listingId); // acoplamiento de conocimiento
  // ...
}
```

El arreglo no es HTTP. Es un **puerto**:

```typescript
export interface CatalogReader {
  getPurchasable(listingId: string): Promise<PurchasableListing>;
}

export async function addLine(
  orderId: string,
  listingId: string,
  catalog: CatalogReader,
) {
  const listing = await catalog.getPurchasable(listingId);
  // pedidos no ve columnas ni transacciones de catalogo
}
```

En el mismo proceso esto es una interfaz TypeScript y un adaptador SQL. El día que extraigas catálogo, el adaptador pasa a HTTP o a eventos (Capítulos 4 y 5). Si empiezas por HTTP “para estar listos”, pagas latencia y fallos parciales sin haber ganado un límite real.

### El gran lodazal (big ball of mud)

Brian Foote y Joseph Yoder describieron el **big ball of mud**: sistema que crece por parches locales sin estructura. En marketplaces aparece así: una tabla `items` que sirve para anuncio, línea de carrito, unidad de almacén y ticket de soporte. Cada feature añade una columna. El monolito no es el lodazal; el lodazal es la **ausencia de límites**. Un microservicio extraído de esa tabla será un lodazal con red.

Criterio práctico: si no puedes nombrar **qué no debe importar** un paquete, no tienes módulo. Tienes carpetas.

## 4. Monolito modular: un despliegue, límites que duelen si se cruzan

Un **monolito modular** mantiene **una unidad de despliegue** (o muy pocas: API + worker) y trata los módulos como si fueran candidatos a servicio: API explícita, datos propios, dueño, y tests que fallan si cruzas el límite. Es el puente más útil para el marketplace mientras el dominio se estabiliza y el equipo aún no justifica una malla de servicios.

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
    api: [scheduleShipment, getTracking]
    team: ops-squad
  notifications:
    writes: [outbox_messages]
    api: [enqueue]  # nadie manda SMTP desde checkout
    team: platform
```

Los nombres en inglés son identificadores; el cuaderno razona en español. `inventoryAdapter` deja explícito que **no somos dueños** del stock maestro. Esa restricción (Capítulo 1) recorta el diseño: no extraerás un “microservicio de inventario de verdad” hasta que el legado deje de ser sistema de registro, tema de modernización (Capítulo 11).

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

export interface PaymentsModuleApi {
  chargeOrder(orderId: string, amount: Money, idempotencyKey: string): Promise<ChargeResult>;
}
```

Checkout no pregunta por `listing_media`. Notifications no conoce `Order`. Payments recibe un importe y una clave de idempotencia (el Capítulo 4 explica por qué esa clave importa cuando la pasarela se llama dos veces).

### Datos por módulo, sin fingir distribución

Reglas que se pueden hacer cumplir en revisión de código y, mejor, en tests:

1. **Un solo módulo escribe** cada tabla.
2. **Prohibido FK** entre esquemas de distinto módulo, salvo una excepción documentada (por ejemplo `orders.listing_id` como identificador opaco, sin `ON DELETE CASCADE` hacia catálogo).
3. **Transacciones** no cruzan módulos salvo un caso listado (el “checkout transaccional” del día uno, que se irá rompiendo cuando extraigas pagos).
4. **Consultas de informes** que necesitan varios módulos van a un modelo de lectura (vista materializada, réplica, o más adelante un consumidor de eventos). No al JOIN en caliente desde la API pública.

```mermaid
flowchart TB
  spa[SPA Web]
  api[API HTTP]
  catalog[Modulo catalogo]
  checkout[Modulo checkout]
  payments[Modulo pagos]
  inventoryAd[Adaptador inventario]
  notify[Modulo notificaciones]
  dbCat[(schema catalog)]
  dbOrd[(schema orders)]
  dbPay[(schema payments)]
  spa --> api
  api --> catalog
  api --> checkout
  checkout --> catalog
  checkout --> payments
  checkout --> inventoryAd
  checkout --> notify
  catalog --> dbCat
  checkout --> dbOrd
  payments --> dbPay
```

Las flechas de checkout hacia catálogo y pagos son **llamadas in-process**. El inventario legacy sigue fuera, como en el C4 de contexto. El worker de notificaciones puede ser el mismo binario o el segundo contenedor del Capítulo 1; lo modular es que checkout **no** abre SMTP.

### Cómo se hace cumplir (si no, es teatro)

- Tests de arquitectura (ArchUnit, dependency-cruiser, import-linter): `checkout` no puede importar `catalog/internal`.
- CI que falle si aparece `JOIN listings` en el paquete de pedidos.
- CODEOWNERS por directorio de módulo.
- Una mini-ADR (Capítulo 2) que declare: “los módulos A y B no comparten transacción excepto en `placeOrder` hasta extraer pagos”.

Sin dientes, el monolito modular regresa al lodazal en un trimestre. Con dientes, muchos productos **nunca** necesitan el siguiente paso. Esa es una decisión válida, no una etapa incompleta.

## 5. Microservicios: dominio, datos y Conway

Un **microservicio** es un **desplegable independiente** con **ciclo de vida propio** y, de forma no negociable, **datos que no comparte en escritura** con otros. El tamaño en líneas es un mal indicador. Un servicio de 800 líneas que es dueño de `payment_attempts` y se publica sin coordinar el release de catálogo es un microservicio. Un “servicio” de 80 líneas que lee y escribe la misma base que checkout es un **proceso extra** con el acoplamiento de un monolito: el **monolito distribuido**.

### Descomposición por dominio, no por capa técnica

Partir “frontend / backend / base de datos” o “el servicio de utilidades” produce fronteras que no coinciden con el cambio de negocio. La heurística útil es el **contexto delimitado**: qué lenguaje usa el experto, qué invariantes hay que proteger juntos, qué equipo puede ser dueño.

En el marketplace:

| Candidato | Lenguaje e invariantes | ¿Servicio o módulo? |
|-----------|------------------------|---------------------|
| Catálogo | Anuncio, visibilidad, búsqueda | Módulo largo tiempo; servicio si la escala de lectura y el equipo se separan |
| Checkout / pedidos | Carrito, pedido, estado de cobro | Núcleo; extraer tarde |
| Pagos | Intento, recibo, idempotencia, PCI | Candidato temprano a servicio o al menos proceso aislado |
| Envíos | Manifiesto, tracking, transportista | Candidato si operaciones es otro equipo y otro calendario |
| Notificaciones | Plantilla, canal, reintento | Ya es worker; servicio solo si varios productos lo consumen |
| Adaptador de inventario | Traducir SKU legado, reserva | Módulo o sidecar; el legado no se “microservicia” por decreto |

Extraer **pagos** porque el dominio de cobro, el secreto PCI y el ritmo de cambio de la pasarela no son los de catálogo es descomposición por dominio. Extraer **“el servicio de repositorios SQL”** es descomposición por capa: todos los equipos siguen coordinando cada migración.

### Propiedad de datos

Si dos servicios escriben la misma tabla `orders`, no tienes microservicios: tienes una base compartida con latencia. Cada servicio publica **hechos** (eventos, Capítulo 4) o **APIs de lectura** (Capítulo 5). Las réplicas y los modelos de consulta se construyen aguas abajo. El checkout dueño de `orders` no deja que envíos haga `UPDATE orders SET status`. Envíos escribe `shipments` y emite `ShipmentDispatched`; checkout, si necesita el estado, lo proyecta.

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

Ese diagrama ya es un sistema distribuido: fallos parciales, duplicados, orden. El Capítulo 4 es el manual de supervivencia. No extraigas el servicio el mismo sprint en que aprendes sagas.

### Ley de Conway

Melvin Conway observó que el sistema replica la estructura de comunicación de quien lo diseña. Si catálogo y checkout son el mismo squad y el mismo stand-up, forzar dos servicios añade reuniones de contrato. Si pagos es un equipo con on-call propio, compliance y un calendario de cambios de pasarela, **un servicio (o un módulo férreo)** alinea arquitectura y organización.

La lectura inversa también vale: **si cambias la arquitectura sin cambiar equipos, Conway te devuelve el acoplamiento**. Veinte repositorios y un único backlog “plataforma marketplace” producen un monolito distribuido. El gobierno del Capítulo 2 (quién decide límites, quién acepta excepciones de datos compartidos) es parte del estilo, no un anexo de proceso.

### Lo que ganas y lo que compras

Ganas: escala heterogénea, aislamiento de fallo, autonomía de release, posibilidad de stack distinto (el ranking de búsqueda no tiene que ser el mismo runtime que el cobro). Compras: serialización, timeouts, observabilidad, versionado de contratos, datos eventuales, y una organización capaz de ser dueña de servicios. Si no tienes esa organización, el estilo es teatro.

## 6. Comparativa: despliegue, consistencia, operación, organización

La tabla no declara un ganador. Declara **qué estás eligiendo** cuando dibujas el espectro.

| Dimensión | Monolito | Monolito modular | Microservicios |
|-----------|----------|------------------|----------------|
| **Despliegue** | Un artefacto; rollback simple; blast radius grande | Igual de simple en pipeline; módulos permiten tests más localizados | N pipelines; despliegue independiente; rollback parcial y compatibilidad hacia atrás |
| **Consistencia** | Transacción ACID entre casos de uso | ACID dentro del módulo; entre módulos, disciplina o transacción excepcional | Consistencia eventual; sagas y compensación (Capítulo 4) |
| **Operación** | Un proceso, una BD, un on-call | Similar; métricas por módulo si las instrumentas | Malla, colas, SLOs por servicio, incidentes parciales |
| **Organización** | Un backlog; riesgo de cuello de código | CODEOWNERS y APIs internas; equipos pueden paralelizar con un release compartido | Equipos alineados a servicio; contratos entre equipos |
| **Rendimiento local** | Llamadas in-process | Igual, si no finges RPC interno | Red en el camino feliz; caché y diseño de API importan (Capítulo 5) |
| **Aislamiento de fallo** | Un memory leak tumba el producto | Un módulo puede degradar lógica, no el proceso | Un servicio cae; el resto sigue si hay degradación diseñada |
| **Time-to-market inicial** | Alto | Alto si el mapa de módulos se acuerda pronto | Bajo al inicio (plataforma); alto después si Conway encaja |
| **Coste de plataforma** | Bajo | Bajo–medio (linters, tests de arquitectura) | Alto (CI, secretos, tracing, malla, datos) |

### Atributos de calidad del Capítulo 1, releídos

| Atributo | Lectura en este capítulo |
|----------|--------------------------|
| Mantenibilidad | Módulos con API; no “más repos” |
| Escalabilidad | Parte el servicio que tiene el escenario de carga, no todos |
| Disponibilidad | Aísla el dominio de fallo (pagos, pasarela), no el CRUD de FAQ |
| Seguridad | Pagos y PII pueden merecer proceso y cuenta distintos; el resto no por moda |
| Observabilidad | En monolito, logs con módulo; en servicios, traza distribuida o no operas |
| Coste | Cada servicio es un objeto de factura y de atención humana |

### Anti-patrones de la comparativa

- **Monolito distribuido:** N procesos, una BD, un release coordinado. Peor que el monolito: tienes fallos de red sin autonomía.
- **Nanoservicios:** un servicio por tabla o por CRUD. El coste de contrato supera el dominio.
- **RPC interno en el modular:** cada módulo habla gRPC consigo mismo “para poder extraer”. Has comprado la distribución sin extraer.
- **Shared kernel gigante:** una librería `marketplace-common` con entidades de todos los módulos. Es acoplamiento de conocimiento con extra de versionado.
- **Equipos horizontales eternos** (frontend / backend / DBA) intentando ser dueños de servicios verticales. Conway gana.

Cuando presentes la opción a producto, usa el lenguaje de trade-off del Capítulo 2: “ganamos isolation de cobro; perdemos transacción única y aceptamos una saga de checkout”. Sin alternativa descartada, no hay decisión: hay eslogan.

## 7. Camino de migración: recortar un servicio, no rehacer el paisaje

El Capítulo 11 cubre modernización de legado, strangler a escala y deuda acumulada. Aquí el alcance es más estrecho: **cómo pasar de un monolito (idealmente ya modular) a extraer uno o dos servicios cuando el dolor es concreto**. No es un programa de “cloud native”. Es un recorte con criterio.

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

1. **Notificaciones** (si aún viven en el request de checkout): ya hay un worker; convertir la cola interna en contrato estable es barato. Bajo valor de negocio, buen ensayo de operación.
2. **Pagos:** aislamiento PCI, idempotencia, timeouts hacia la pasarela, Circuit Breaker (Capítulos 1 y 4). Alto valor de aislamiento.
3. **Envíos:** otro equipo, otros sistemas externos, consistencia eventual natural (“el paquete salió”).
4. **Catálogo de lectura:** cuando el escenario de rebajas no se resuelva con caché y réplica.
5. **Checkout** se queda en el corazón hasta que el lenguaje de pedido se estabilice.

No extraigas primero el adaptador de inventario **como sistema de registro**. Sigue siendo un anti-corruption layer hacia el legado. El Capítulo 11 hablará de sustituir ese maestro; aquí solo recortas lo que **tú** posees.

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

- **Publica un contrato** (API síncrona o evento) que el resto del monolito ya use **dentro** del proceso (el puerto del módulo).
- **Mueve escrituras** al nuevo almacén; el monolito llama al servicio o escribe en cola. Evita dos dueños de `payment_attempts`.
- **Compatibilidad:** el primer consumidor es el propio monolito. No inventes diez clientes.
- **Corta** el código interno cuando las métricas del camino nuevo sean estables. Dejar el facade eterno es deuda, no precaución infinita.

```typescript
// Durante el recorte: el modulo de pagos en el monolito se vuelve cliente
export class PaymentsGatewayClient implements PaymentsModuleApi {
  constructor(private http: HttpClient, private breaker: CircuitBreaker) {}

  async chargeOrder(orderId: string, amount: Money, idempotencyKey: string) {
    return this.breaker.execute(() =>
      this.http.post("/charges", { orderId, amount, idempotencyKey }),
    );
  }
}
```

Ese `CircuitBreaker` es el del Capítulo 1: la llamada ahora es remota de verdad. Timeouts y reintentos se diseñan en el Capítulo 4; el contrato HTTP/eventos, en el Capítulo 5. El recorte **cambia el conector**, no el lenguaje de `chargeOrder`.

### Qué no hacer en este capítulo

No reescribas el monolito en una malla el mismo trimestre. No dupliques equipos “por servicio” sin backlog. No uses el recorte como disfraz de reescritura (Capítulo 11). Si el inventario legacy es el problema, el recorte de catálogo no lo arregla.

## 8. Criterio de decisión: una mini-ADR por límite

Antes de crear un repositorio, escribe cinco líneas (plantilla del Capítulo 1, gobierno del Capítulo 2):

- **Contexto:** rebajas 11.11; el p95 de búsqueda empuja CPU compartida con checkout; el squad de catálogo espera el freeze de pagos.
- **Decisión:** mantener un solo artefacto; partir esquemas `catalog` y `orders`; extraer **solo** el servicio de pagos en el siguiente trimestre.
- **Alternativas:** extraer catálogo ahora (descartado: el límite de datos aún comparte `items`); extraer notificaciones primero como ensayo (aceptable en paralelo, bajo riesgo).
- **Consecuencias:** checkout pierde transacción con cobro; hay que diseñar saga e idempotencia; se gana aislamiento PCI y on-call de pagos.
- **Estado:** propuesta / aceptada.

Esa ADR es el artefacto que impide la moda. Revisa cada seis meses: si el monolito modular cumple los escenarios, **no hay etapa siguiente obligatoria**.

## Resumen del capítulo

1. Monolito, monolito modular y microservicios son un **espectro de independencia** (despliegue, fallo, escala, equipo), no un ranking de modernidad.
2. El monolito encaja cuando el dominio se explora, el equipo es pequeño y las transacciones locales reducen modos de fallo; el riesgo es el **acoplamiento interno**, no el estilo en sí.
3. Síntomas útiles: deploys temerosos, tests cruzados, modelo de datos global, un hotfix que exige entender tres dominios.
4. El **monolito modular** conserva un despliegue y exige API interna, datos por módulo, dueño y tests que muerden.
5. Los **microservicios** se definen por desplegable independiente y **propiedad de datos**; partir por capas técnicas produce un monolito distribuido.
6. La **Ley de Conway** alinea o sabotea el estilo: equipos y límites de servicio deben contar la misma historia.
7. La comparativa se juega en despliegue, consistencia, operación y organización; cada ganancia de aislamiento se paga en plataforma y en consistencia eventual.
8. El **recorte** extrae un módulo que ya duele (pagos, envíos, lectura de catálogo), publica un contrato y corta el camino viejo; no sustituye un programa de modernización (Capítulo 11).
9. Extrae cuando coinciden dolor de escala o fallo, equipo distinto y un límite modular real; si solo hay curiosidad, refuerza el módulo.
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
10. ¿Qué parte de una migración de legado **no** resolverías con el recorte de este capítulo y dejarías para el Capítulo 11?

## Laboratorio práctico: partir el marketplace B2C

**Objetivo:** pasar del C4 del Capítulo 1 a un **mapa de módulos** con datos y APIs internas, y decidir **qué extraer** (si algo) con una mini-ADR. El producto sigue siendo el marketplace: compradores, vendedores, pasarela, inventario legacy, soporte.

### Pasos

1. **Inventario de responsabilidades**  
   Lista 6–10 capacidades (catálogo, búsqueda, carrito, cobro, reserva de stock, envío, notificaciones, incidencias de soporte, comisiones de vendedor). Agrúpalas en módulos candidatos. Marca cuáles son **adaptadores** a sistemas que no posees (pasarela, inventario legacy).

2. **Mapa de datos**  
   Para cada módulo: tablas que escribe, tablas que **no** puede escribir, y una consulta que hoy harías con JOIN y que mañana será API o proyección. Prohibido un `items` universal sin justificarlo en una frase.

3. **APIs internas**  
   Escribe, en TypeScript o en una tabla, 2–4 operaciones públicas por módulo. Checkout no envía correo; pagos recibe `idempotencyKey`; inventario expone `checkAvailability` / `commitReservation` contra el legado.

4. **Reglas que muerden**  
   Propón una regla de CI o de CODEOWNERS (aunque sea en prosa) que falle si `checkout` importa `catalog/internal` o si aparece un JOIN prohibido.

5. **Decisión de recorte**  
   Elige **cero o un** servicio a extraer en los próximos seis meses. Justifica con escenarios de calidad (carga, fallo, PCI, equipo). Si eliges cero, di qué módulo reforzarías primero y por qué no es cobardía.

6. **Mini-ADR**  
   Cinco campos. Incluye una alternativa (“extraer catálogo ahora” o “extraer notificaciones como ensayo”) y el impacto en consistencia (transacción local vs saga del Capítulo 4).

### Criterios de autoevaluación

- [ ] El diagrama de módulos no muestra frameworks internos como si fueran dominio (no hay caja “Redis” como módulo de negocio).
- [ ] Cada módulo tiene escrituras exclusivas; el inventario legacy está etiquetado como maestro externo.
- [ ] Las APIs internas caben en una pantalla y no reexportan filas SQL.
- [ ] Hay al menos una regla de cumplimiento (test de arquitectura, CODEOWNERS o linter) descrita con un ejemplo de PR que rechazaría.
- [ ] La decisión de extraer o no extraer cita un escenario de calidad y una alternativa descartada.
- [ ] No has propuesto reescribir el legado de inventario; has dejado ese alcance para modernización.

Entrega sugerida: `imagenes/lab03-modulos.md` con el mapa Mermaid, la tabla de datos y la ADR.

### Ejemplo trabajado (referencia)

**Módulos:** `catalog`, `checkout`, `payments`, `inventoryAdapter`, `shipping`, `notifications`, `support`. Un artefacto `marketplace-api` más worker `marketplace-notifier`.

**Datos:** `catalog` escribe `listings`; `checkout` escribe `orders` y guarda `listing_id` opaco; `payments` escribe `payment_attempts`; `inventoryAdapter` escribe `stock_snapshots` (caché) y llama al legado para reservar.

**API interna:** `CatalogModuleApi.getPurchasable`, `PaymentsModuleApi.chargeOrder`, `InventoryAdapter.checkAvailability`.

**Recorte:** extraer **pagos** en el siguiente trimestre (PCI, timeouts de pasarela, on-call distinto). No extraer catálogo (el escenario de rebajas se ataca con caché y esquema propio). No extraer inventario (no somos sistema de registro).

```mermaid
flowchart TB
  comprador[Comprador]
  spa[SPA Web]
  api[marketplace-api]
  catalog[catalog]
  checkout[checkout]
  paymentsMod[payments modulo]
  inv[inventoryAdapter]
  ship[shipping]
  notify[notifications]
  worker[marketplace-notifier]
  pasarela[Pasarela de pago]
  legado[Inventario legacy]
  comprador --> spa --> api
  api --> catalog
  api --> checkout
  checkout --> catalog
  checkout --> paymentsMod
  checkout --> inv
  checkout --> ship
  checkout --> notify
  notify --> worker
  paymentsMod --> pasarela
  inv --> legado
```

**Mini-ADR (extracto):** contexto = freeze de checkout cada vez que cambia el conector de la pasarela; decisión = servicio `payments` con BD propia; alternativa = seguir con módulo (descartado por PCI y por blast radius de secretos); consecuencias = desaparece la transacción única de cobro, entra saga e idempotencia, Capítulo 4.

Sustituye precios, nombres de squad y medidas por los de tu instancia del laboratorio si no usas el marketplace.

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

**Anterior:** [Capítulo 2](capitulo_02.md) — Decisiones arquitectónicas, contexto, trade-offs y gobierno
**Siguiente:** [Capítulo 4](capitulo_04.md) — Arquitecturas orientadas a eventos y sistemas distribuidos
