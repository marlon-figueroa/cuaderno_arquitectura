---
chapter: 3
part: estilos_y_patrones
status: complete
---

# Cap. 3: Diseño de dominio, DDD y límites internos

## Objetivos de aprendizaje

Al terminar este capítulo deberías poder:

- Explicar por qué el **dominio** precede al estilo de despliegue, y por qué partir el código por carpetas técnicas (`controllers`, `services`, `repos`) produce acoplamiento aunque el sistema sea un solo proceso.
- Construir un **lenguaje ubicuo** vivo para el marketplace B2C y distinguir términos que se parecen y cuestan dinero: pedido, intento de cobro y reserva de stock.
- Delimitar **contextos** (catálogo, checkout, pagos, envíos, inventario con ACL, soporte) y describir qué protege cada frontera.
- Modelar **agregados**, entidades, value objects e invariantes, con el agregado `Order` como ejemplo de consistencia local.
- Diseñar una **arquitectura hexagonal**: dominio en el centro, puertos (`PaymentPort`, `StockPort`) y adaptadores REST, SOAP o SQL.
- Dibujar un **mapa de contextos** con relaciones customer/supplier, ACL y shared kernel, y traducir ese mapa a un recorte que el Capítulo 4 desplegará.

El hilo conductor sigue siendo el **marketplace B2C** de los capítulos 1 y 2: compradores, vendedores, pasarela de pago, inventario legacy y equipo de soporte. Este capítulo va **antes** del espectro monolito / monolito modular / microservicios. Primero se diseñan los límites de dominio; después se decide cómo se despliegan.

## 1. El dominio manda sobre el estilo

La arquitectura se sostiene cuando las piezas que cambian juntas viven juntas. El Capítulo 1 llamó a eso **separación de intereses** y lo ancló en SOLID: una clase, un módulo o un servicio debería tener una razón de cambio reconocible. El Capítulo 2 añadió el gobierno: un **límite** que afecta a varios equipos, a datos o a contratos es una decisión arquitectónica y merece una ADR.

En el marketplace, y en casi cualquier producto que crece, el repositorio se organiza por **capas técnicas**:

```text
src/
  controllers/     # HTTP, DTOs, validación de entrada
  services/        # "lógica de negocio"
  repositories/    # SQL, HTTP, SOAP
  models/          # tablas o entidades anémicas
  utils/           # todo lo que no cupo arriba
```

Esa partición responde a una pregunta de implementación: ¿quién habla HTTP, quién orquesta, quién persiste? El negocio pregunta otra cosa: qué significa **confirmar un pedido**, **cobrar** o **reservar stock**. Una comisión nueva, un reembolso parcial o un vendedor que publica desde un ERP atraviesan las cinco carpetas. El controlador de pedidos importa el repositorio de catálogo. El servicio de pagos abre SMTP. El modelo `Item` sirve para anuncio, línea de carrito, fila de almacén y ticket de soporte. El compilador no se queja. El acoplamiento sí.

### Qué protege una carpeta técnica y qué deja expuesto

| Organización | Pregunta que responde | Qué acopla | Qué deja sin dueño |
|--------------|----------------------|------------|--------------------|
| Por capa técnica | ¿Dónde está el HTTP, el SQL, el correo? | Cada caso de uso cruza todas las capas | El significado de “pedido”, “stock”, “cobro” |
| Por capacidad de dominio | ¿Qué lenguaje e invariantes cambian juntos? | Un contexto habla con otro por un contrato | El framework: se queda en adaptadores |
| Por equipo sin mapa | ¿Quién tiene el ticket de Jira? | El organigrama se copia al código | Las invariantes que cruzan tickets |

Partir por carpetas técnicas produce **acoplamiento de conocimiento**: añadir una línea al pedido exige conocer `listings`, el SOAP del inventario y la plantilla del correo. Produce **acoplamiento de datos**: una transacción que actualiza `orders`, `stock_cache` y `payment_attempts` convierte tres vocabularios en una sola escritura. Produce **acoplamiento temporal**: el deploy de un texto legal en FAQ espera al freeze de checkout porque alguien reutilizó un enum en `models/`.

El Capítulo 1 advirtió que un diseño excelente dentro de una arquitectura inadecuada sigue siendo difícil de operar. Aquí la arquitectura inadecuada es **ausencia de límite de dominio**. Un proceso o veinte no cura esa ausencia. Un microservicio `order-service` que importa el esquema de catálogo y llama a SMTP sigue siendo un lodazal, ahora con red.

### Relación con SOLID y con la ADR de límite

SOLID, en el Capítulo 1, se aplicó a clases y módulos. La **responsabilidad única** escala: checkout no debería cambiar por el HTML del vendedor, el IVA del país y el timeout de la pasarela a la vez. La **inversión de dependencias** escala igual: el dominio depende de `PaymentPort`, y el adaptador de la pasarela depende del dominio. La **segregación de interfaces** aparece cuando checkout no necesita `listing_media` ni el historial de tracking.

El Capítulo 2 pidió distinguir implementación de decisión arquitectónica. El límite entre checkout y pagos es arquitectónico cuando cambia el dueño de `payment_attempts`, cuando cambia el contrato (`chargeOrder` frente a un `UPDATE` en orders) y cuando revertirlo exige migrar datos y reescribir consumidores.

Una mini-ADR de límite, en este capítulo, decide el lenguaje, las invariantes y el contrato. El Capítulo 4 usará esa ADR para hablar de despliegue. Crear el repositorio `payments-svc` y después preguntarse qué es un cobro congela un límite que el dominio aún no ha ganado.

<!-- figura: Comisión atravesando capas del módulo -->
```mermaid
flowchart TB
  cambio[Cambio de comision]
  ctrl[controllers]
  svc[services]
  repo[repositories]
  mail[SMTP y HTML]
  cambio --> ctrl
  cambio --> svc
  cambio --> repo
  cambio --> mail
  checkoutCtx[Contexto checkout]
  pagosCtx[Contexto pagos]
  cambio2[Cambio de comision]
  cambio2 --> checkoutCtx
  checkoutCtx -->|contrato chargeOrder| pagosCtx
```

El diagrama cuenta **razones de cambio**. En la partición técnica, una comisión nueva toca controlador, servicio, repositorio y, si el correo muestra el desglose, la plantilla. En la partición por dominio, el cambio vive en checkout; pagos recibe un monto ya calculado y una clave de idempotencia. El correo es un adaptador de salida que reacciona a un hecho.

### El marketplace no se parte por “backend”

Nombrar contextos con palabras de infraestructura (`api`, `worker`, `admin`, `batch`) describe **cómo corre** el software. El C4 de contenedores del Capítulo 1 ya las mostró. El diseño de dominio pregunta qué lenguaje usa el comprador cuando dice “ya pagué”, qué lenguaje usa tesorería cuando dice “el intento quedó autorizado”, y qué lenguaje usa almacén cuando dice “hay dos unidades reservadas hasta las 18:00”. Si esas tres frases se modelan como un solo `status = paid`, el sistema mentirá en el primer reintento de la pasarela.

El dominio manda sobre el estilo porque el estilo **presupone** límites. Un monolito modular del Capítulo 4 necesita módulos con API interna. Un microservicio necesita un contrato y un almacén propio. Ambos se derivan de un contexto delimitado. Si el contexto no existe, el módulo es una carpeta y el servicio es un proceso que comparte la misma tabla.

> **Detén y diseña.** Abre el repositorio del marketplace (o el de un sistema que conozcas). Elige un cambio reciente: “añadir reembolso parcial”. Cuenta cuántas carpetas técnicas tocarías hoy. Escribe en una frase qué contexto debería ser dueño de esa invariante. Si la frase nombra tres contextos, el límite aún no está.

## 2. Lenguaje ubicuo: el glosario que el código debe obedecer

El **lenguaje ubicuo** (ubiquitous language) es el vocabulario que usan, con el mismo significado, quienes diseñan el producto, quienes lo operan y quienes escriben el código. Aparece en refinamiento, en nombres de agregados, en eventos y en mensajes de error. Cuando el código dice `Order.status = PAID` y tesorería dice “el intento de cobro quedó capturado, el pedido aún puede fallar la reserva”, el lenguaje ya se rompió. El incidente del viernes —“pagó y no hay pedido”— suele ser esa rotura.

Eric Evans insistió en que el modelo y el lenguaje se construyen juntos. Si el equipo no puede explicar una invariante sin señalar una columna, el modelo todavía es un esquema. Si producto y desarrollo usan “pedido” para tres cosas distintas, el mapa de contextos será teatro.

### Tres términos que el marketplace confunde

En el marketplace B2C hay tres hechos que el lenguaje cotidiano aplasta en la palabra “pago” o “compra”:

| Término | Qué afirma | Quién es dueño | Qué no afirma |
|---------|------------|----------------|---------------|
| **Pedido** (`Order`) | El comprador aceptó líneas, total y dirección | Checkout | Que el dinero ya esté cobrado |
| **Intento de cobro** (`PaymentAttempt`) | Se pidió a la pasarela autorizar o capturar un monto, con idempotencia | Pagos | Que el stock esté reservado o el pedido confirmado |
| **Reserva de stock** (`StockReservation`) | El legado apartó unidades durante un plazo | Inventario (ACL) | Que el cobro haya tenido éxito |

Confundirlos cuesta dinero:

- Marcar el pedido pagado por un HTTP 200 del **intento**, y descubrir después que la captura falló.
- Decrementar un contador local mientras el **maestro** sigue siendo el legado: en rebajas se vende lo que almacén no tiene.
- Reintentar el cobro tras un timeout, sin idempotencia: el comprador paga dos veces.
- Cancelar y “devolver el stock” con un `UPDATE` local mientras el legado mantiene la reserva.

Un glosario vivo registra término, definición, dueño, ejemplo y contraejemplo. Se revisa cuando un ticket usa la misma palabra para dos hechos.

### Cómo se escribe una entrada útil

| Campo | Ejemplo: reserva de stock |
|-------|---------------------------|
| Término | Reserva de stock |
| Definición | Apartado temporal de N unidades de un listing en el inventario maestro, identificado por `reservationId`, con caducidad |
| Dueño | Contexto de inventario (ACL) |
| Ejemplo | Al pulsar “Pagar”, checkout pide reservar 1 unidad del listing `L-19` durante 15 minutos |
| Contraejemplo | El número que muestra la ficha de catálogo; eso es disponibilidad publicada, no una reserva |
| Sinónimos prohibidos | “stock del pedido”, “hold”, “bloqueo” sin definición |

El contraejemplo pesa tanto como la definición. En catálogo, “disponible” significa listing publicado y snapshot mayor que cero. En checkout, al pagar, significa que el legado aceptó la reserva. La misma palabra sin contexto produce un bug de producto disfrazado de bug de caché.

### El lenguaje también vive en los errores

Un mensaje `Payment failed` no dice si falló el intento, si el pedido no pudo pasar a pagado o si la reserva caducó. El lenguaje ubicuo distingue:

- `PaymentAttemptDeclined`: la pasarela rechazó el instrumento.
- `PaymentAttemptUnknown`: timeout; el intento puede haberse autorizado; hay que consultar, no recobrar a ciegas.
- `OrderCannotMarkPaid`: el total del pedido no coincide con el monto capturado.
- `StockReservationExpired`: el legado liberó las unidades; el pedido no puede confirmarse aunque el cobro haya existido (entonces entra compensación, Capítulo 5).

Esos nombres son el contrato entre soporte, on-call y el agregado. El Capítulo 6 convertirá algunos en códigos de API. El Capítulo 5 los convertirá en eventos. Aquí basta con dejar de decir “falló el pago” cuando caducó una reserva.

### Quién mantiene el glosario

Producto aporta el significado de negocio. Desarrollo aporta los nombres que el código ya usa, incluidos los mentirosos. Operación aporta los términos de incidente. Soporte es un consumidor privilegiado: si el ticket dice “el cliente pagó” y el sistema solo tiene un intento `UNKNOWN`, la herramienta debe mostrar esa diferencia.

Cada refinamiento que introduce un término nuevo actualiza el glosario en el mismo pull request que el código, o en el mismo ADR si el término cambia un límite. Un término que cruza contextos —“comisión”, “reembolso”, “disputa”— pide una flecha en el mapa, no una tabla compartida.

> **Detén y diseña.** Escribe tres frases de un comprador, de tesorería y de almacén sobre la misma compra. Subraya las palabras que hoy el código trata como un solo `status`. Nombra el término ubicuo que falta. Si no falta ninguno, tu modelo ya distingue pedido, intento y reserva.

## 3. Contextos delimitados: qué protegen juntos

Un **contexto delimitado** (bounded context) es una frontera dentro de la cual un modelo y un lenguaje son consistentes. Dentro, “pedido” significa una cosa. Fuera, la misma palabra puede significar otra. El contexto protege **juntos** el lenguaje, las invariantes, los datos que ese lenguaje necesita para ser cierto, y el equipo que puede cambiarlos sin pedir permiso a todo el producto.

El contexto no es un microservicio. Puede vivir como módulo de un monolito o, más adelante, como proceso. El Capítulo 4 decidirá el despliegue. Aquí se decide **qué no debe entrar**.

### Qué entra y qué se queda fuera

Un contexto útil responde cuatro preguntas: **lenguaje** propio y términos que se traducen al cruzar; **invariantes** que deben ser ciertas al terminar una operación; **datos** que escribe, frente a lo que solo lee por contrato; **dueño** que puede rechazar un cambio que perfore la frontera. Si un “contexto” no escribe nada, no tiene invariantes y reexporta el modelo de otro, es una vista o un adaptador.

### Los contextos del marketplace B2C

El C4 de contexto del Capítulo 1 mostró actores y sistemas externos. El mapa interno, todavía sin hablar de procesos, se parece a esto:

| Contexto | Lenguaje propio | Protege | No protege |
|----------|-----------------|---------|------------|
| **Catálogo** | `Listing`, `Visibility`, precio publicado, vendedor | Qué se puede ofrecer y a qué precio visible | El total de un pedido, el cobro, el stock maestro |
| **Checkout** | `Cart`, `Order`, `OrderLine`, total, dirección | Que un pedido no se confirme con un total mentiroso | Autorizar la tarjeta, generar la guía de envío |
| **Pagos** | `PaymentAttempt`, captura, reembolso, idempotencia | Que un cobro no se duplique y que el monto coincida con lo pedido | El contenido del carrito, el HTML del recibo |
| **Envíos** | `Shipment`, guía, plazo, evento de tracking | Que un envío no salga sin pedido confirmado y dirección válida | El precio del listing, el estado de la pasarela |
| **Inventario (ACL)** | `StockReservation`, disponibilidad, caducidad | Traducir el legado a reservas que checkout entiende | Ser sistema de registro del almacén |
| **Soporte** | `Ticket`, `Dispute`, nota, reembolso solicitado | El ciclo de atención y la evidencia | Escribir `orders` o `payment_attempts` |

**Catálogo** habla con vendedores. Un listing publicado no es una línea de pedido: el precio puede cambiar mañana, y el pedido congela el aceptado. Checkout guarda un `listingId` opaco y una copia de precio y título. El Capítulo 4 llamará a eso identificador opaco.

**Checkout** convierte intención en pedido y **pide** cobro, reserva y, más tarde, envío. No implementa la pasarela ni el SOAP.

**Pagos** existe porque el dinero tiene otro ciclo: `AUTHORIZED`, `CAPTURED`, `DECLINED`, `UNKNOWN`, `REFUNDED`. El pedido solo necesita saber si puede pasar a pagado. El contrato es pequeño: cobrar, reembolsar, consultar, con clave de idempotencia.

**Envíos** empieza cuando el pedido ya puede salir. Tracking no reabre `Order`. El comprador consulta la guía en envíos.

**Inventario** **no es nuestro sistema de registro**. El stock maestro vive en un legado SOAP (restricción del Capítulo 1). El contexto es una **anti-corruption layer**: traduce `checkAvailability` y `commitReservation`, y guarda como mucho un snapshot. Un “microservicio de inventario” el día uno finge una propiedad de datos que no tenemos. Capítulos 6 y 14 retoman contrato y modernización.

**Soporte** ve pedido, intento y envío. Si hace `UPDATE orders SET status = 'refunded'`, corrompe checkout y pagos. Abre una disputa, pide reembolso a pagos y deja que checkout reaccione. El ticket es su agregado.

### Fronteras que se notan en el código

Una frontera se nota cuando checkout no importa `catalog/internal/listingTable`, pagos no conoce `OrderLine`, el adaptador de inventario no filtra XML hacia el agregado, soporte no escribe el esquema de pedidos, y un test de catálogo corre sin la pasarela. El Capítulo 4 convertirá esas reglas en dientes de monolito modular. Aquí cada regla protege un lenguaje.

### Contextos y equipos

La ley de Conway, que el Capítulo 4 tratará con más detalle, ya opera aquí. Si un solo squad “de backend” es dueño de catálogo, checkout, pagos y el conector SOAP, el contexto existirá en el diagrama y se perforará en el día a día. Si catálogo y checkout tienen dueños distintos, `getPurchasable` deja de ser un import. No hace falta un servicio para esa conversación. Hace falta un dueño que pueda decir no.

Un equipo pequeño puede ser dueño de checkout y pagos el primer año, **siempre que el código respete los dos lenguajes**. El despliegue compartido no obliga a un modelo compartido.

### Qué no es un contexto

Un bounded context no es un esquema, ni un repositorio Git, ni una pantalla de la SPA. La home puede leer catálogo y un resumen de pedido: eso es composición en el borde. Tampoco es el inventario legacy: el legado es un sistema externo; nosotros delimitamos la **traducción**. Cuando dudes, pregunta: si mañana cambia el significado de este término, ¿quién se entera primero y quién no debería enterarse?

## 4. Agregados, entidades, value objects e invariantes

Dentro de un contexto, el modelo táctico de DDD organiza el código alrededor de **invariantes**. El **agregado** es el racimo que se modifica en una sola transacción de consistencia. La **entidad** tiene identidad. El **value object** se define por sus atributos. El agregado tiene una raíz: el único punto por el que el exterior pide un cambio.

En checkout, la raíz es `Order`. Las líneas son entidades si hace falta referenciarlas en una devolución parcial. El dinero es `Money`. La dirección aceptada es un value object congelado: un cambio de casa posterior es otro hecho, no un `UPDATE` sobre un pedido ya cobrado.

### Invariantes que el agregado defiende

Un `Order` del marketplace, en este diseño, defiende al menos estas reglas:

| Invariante | Por qué importa | Qué la rompería |
|------------|-----------------|-----------------|
| Un pedido tiene al menos una línea | Un pedido vacío no es una compra | Crear `Order` desde un carrito vacío y “arreglarlo después” |
| El total es la suma de líneas más impuestos y envío, recalculada al confirmar | El cobro no puede basarse en un total viejo | Guardar `total` que el cliente envió en el JSON |
| El pedido no pasa a `PAID` si el monto capturado no coincide con el total recalculado | Evita marcar pagado un cobro parcial o de otro pedido | `order.status = PAID` en el callback de la pasarela |
| Las líneas congelan precio y título del listing | Un cambio de catálogo no reescribe la historia | JOIN en caliente a `listings.price` al mostrar el recibo |
| Solo transiciones permitidas cambian el estado | Un pedido cancelado no se “reabre” con un UPDATE | Un enum público que cualquier servicio asigna |
| El `listingId` es opaco | Checkout no es dueño del catálogo | Importar la entidad `Listing` dentro del agregado |

La regla central: **`Order` no puede pasar a pagado sin monto recalculado**. El callback de la pasarela es una noticia sobre un intento de cobro. Pagos verifica el intento; checkout verifica que el monto capturado coincide con el total que el agregado acaba de recalcular; solo entonces ocurre la transición. Si el total ya no coincide —línea invalidada, impuesto cambiado, JSON manipulado— el pedido no se marca pagado. Se abre compensación: reembolso o revisión. El Capítulo 5 modelará esa compensación como saga. Aquí el agregado se niega a mentir.

### El stock maestro es el legado

La segunda regla es de frontera: **el stock maestro es el legado**. `Order` no decrementa un entero `quantity` local y llama a eso reserva. Checkout pide una reserva a inventario; el ACL habla con el SOAP; el legado responde con un `reservationId` o con un rechazo. El pedido puede guardar ese identificador. El número local no es la verdad de almacén.

Eso tiene consecuencias de modelado:

- `StockReservation` no es una entidad dentro de `Order`. Es un concepto de otro contexto.
- Un snapshot local de disponibilidad sirve para la ficha de catálogo y para no llamar al legado en cada búsqueda. No sirve para confirmar una venta en rebajas.
- Si la reserva caduca, el pedido no “tiene stock” aunque la fila local siga diciendo 1. La caducidad es un hecho del inventario.

<!-- figura: Agregado de pedido: Cart, Order y PaymentAttempt -->
```mermaid
flowchart LR
  carrito[Cart]
  pedido[Order]
  intento[PaymentAttempt]
  reserva[StockReservation]
  legado[Inventario legacy]
  carrito -->|confirma lineas y total| pedido
  pedido -->|pide reserva| reserva
  reserva -->|SOAP| legado
  pedido -->|pide cobro del total| intento
  intento -->|monto capturado| pedido
  pedido -->|solo si total coincide| pagado[Order pagado]
```

Tres dueños: carrito y pedido en checkout, intento en pagos, reserva en inventario, verdad de unidades en el legado. Un `UPDATE` que ponga `paid = true` y `stock = stock - 1` borra esos dueños.

### Entidad frente a value object

Una **entidad** se sigue a lo largo del tiempo aunque cambien sus atributos. `Order` con `orderId` es entidad. `PaymentAttempt` con `attemptId` es entidad: el mismo intento puede pasar de `UNKNOWN` a `CAPTURED` cuando llega la consulta a la pasarela.

Un **value object** no tiene identidad de negocio. `Money(amount, currency)` se compara por valor. `Address` congelada en el pedido se compara por valor. Si hace falta decir “esta línea, no la otra” en un reembolso parcial, `OrderLine` es entidad con `lineId`. Si el ORM exige un `id` técnico, eso no convierte el objeto en entidad de dominio.

### Tamaño del agregado

Un agregado grande parece cómodo: `Order` contiene líneas, intentos, reservas, envíos, tickets y el HTML del correo. Evans es más estrecho: el agregado es la frontera de **consistencia inmediata**. Correo, tracking y ticket viven fuera. `Order` guarda como mucho `paymentAttemptId` y el monto esperado, más la dirección aceptada. Así dos contextos avanzan sin transacción distribuida el día uno.

### Consistencia local y hechos hacia fuera

Cuando `Order` pasa a pagado, el agregado puede registrar `OrderPaid`. Ese hecho no envía el correo. Lo publica el contexto, y un adaptador de notificaciones reacciona. El Capítulo 5 tratará outbox e idempotencia. El diseño de dominio exige que el hecho sea **verdadero**: no se publica `OrderPaid` si el monto no coincidió.

Los repositorios de agregado cargan y guardan la raíz. Un listado “pedidos del vendedor esta semana” es un modelo de lectura, no un método de `Order`.

### Identidad y el listing opaco

`Order` se identifica por `orderId`. El listing se referencia por `listingId` **sin** traer `Listing`. Checkout pide el precio actual al contrato de catálogo **antes** de confirmar, congela el resultado en la línea y deja de preguntar. Después de confirmar, el precio del pedido es el de la línea. Si se omite esa secuencia, el recibo cambia cuando el vendedor edita el listing y soporte no puede explicar el cobro.

## 5. Hexagonal: el dominio en el centro

La **arquitectura hexagonal**, o de **puertos y adaptadores**, coloca el dominio en el centro. Un **puerto** es una interfaz que el dominio necesita o que el dominio ofrece. Un **adaptador** traduce HTTP, SOAP, SQL, cola o CLI. Alistair Cockburn formuló el patrón para conducir la aplicación por tests, UI o lote. Aquí el patrón **hace visible el límite**: si el dominio importa el SDK de la pasarela, el límite ya se perforó. Es la inversión de dependencias del Capítulo 1 aplicada a la aplicación entera: el dominio no depende de Express, del ORM ni del WSDL.

### Puertos inbound y outbound

| Tipo | Quién inicia | Ejemplo en checkout | Adaptador típico |
|------|----------------|---------------------|------------------|
| **Inbound** (driving) | El exterior pide algo al dominio | `PlaceOrder`, `MarkOrderPaid` | Controlador REST, consumer de cola, test |
| **Outbound** (driven) | El dominio pide algo al exterior | `PaymentPort.charge`, `StockPort.reserve` | Cliente de pasarela, SOAP del legado, SQL |

Los inbound son la API del contexto. Los outbound son las dependencias que admite. Si `Order` necesita doce puertos, el agregado está haciendo trabajo de otros contextos.

### PaymentPort y StockPort

En el marketplace, checkout no “llama a Stripe” ni “llama al ERP”. Checkout declara lo que necesita:

```typescript
// Puertos outbound del contexto checkout. Sin framework, sin HTTP.
export type Money = { amountCents: number; currency: "MXN" | "USD" };

export type ChargeCommand = {
  orderId: string;
  amount: Money;
  idempotencyKey: string;
};

export type ChargeResult =
  | { kind: "captured"; attemptId: string; amount: Money }
  | { kind: "declined"; attemptId: string; reason: string }
  | { kind: "unknown"; attemptId: string };

export interface PaymentPort {
  charge(command: ChargeCommand): Promise<ChargeResult>;
}

export type ReserveCommand = {
  orderId: string;
  listingId: string;
  quantity: number;
  ttlSeconds: number;
};

export type ReserveResult =
  | { kind: "reserved"; reservationId: string; expiresAt: string }
  | { kind: "unavailable"; listingId: string };

export interface StockPort {
  reserve(command: ReserveCommand): Promise<ReserveResult>;
  release(reservationId: string): Promise<void>;
}
```

El fragmento es conceptual: sin decoradores, sin contenedor de inyección, sin rutas. `PaymentPort` habla el lenguaje de checkout: un monto, una clave, un resultado que distingue rechazo de incertidumbre. `StockPort` habla de reserva, no de XML. Si la pasarela cambia de protocolo, o si el legado se moderniza (Capítulo 14), se escribe otro adaptador. `Order` no se entera del verbo HTTP.

### Adaptadores REST, SOAP y SQL

| Adaptador | Puerto que implementa | Traduce | No debe filtrar hacia el dominio |
|-----------|----------------------|---------|----------------------------------|
| REST de la pasarela | `PaymentPort` | JSON, códigos HTTP, webhooks | El SDK, el payload crudo, el `status` del proveedor |
| SOAP del inventario | `StockPort` | WSDL, códigos de almacén, timeouts | El XML, los nombres de campo del ERP |
| SQL de pedidos | Repositorio de `Order` | Filas, transacciones locales | El esquema de catálogo, JOINs a `listings` |
| REST inbound | Puerto inbound `PlaceOrder` | DTO HTTP, autenticación | Reglas de total o de transición de estado |
| SMTP / proveedor de correo | Puerto de notificaciones | Plantilla, destinatario | El agregado `Order` como fuente de HTML |

El adaptador SQL merece la misma disciplina que el SOAP. Un repositorio que hace `SELECT ... JOIN listings` para “completar” el pedido importa el modelo de catálogo por la puerta de atrás. El repositorio carga `Order` y sus líneas congeladas. El adaptador REST inbound valida forma: JSON, tipos, autenticación. No recalcula el total. La invariante vive en el agregado.

### El centro no es una carpeta `domain` vacía

Poner clases en `domain/` no crea un hexágono. El centro existe cuando las invariantes se ejecutan sin red, los tests usan fakes de `PaymentPort` y `StockPort`, y un cambio de plantilla de correo no recompila `Order`. El “hexágono de carpetas” —`domain`, `application`, `infrastructure`, y dentro un `OrderService` que importa `axios` y `nodemailer`— copia el dibujo y deja el lodazal.

### Aplicación, dominio y el caso de uso

Entre el adaptador inbound y el agregado suele haber un **caso de uso**. `PlaceOrder` orquesta: cargar carrito, pedir precios a catálogo, pedir reserva a `StockPort`, crear `Order`, pedir cobro a `PaymentPort`, persistir. El caso de uso **no** contiene la regla “el total debe coincidir”; esa regla es del agregado. **Sí** contiene el orden de las llamadas y qué hacer si la reserva falla después de un cobro `unknown`. Esa política, cuando cruza contextos, se convertirá en saga en el Capítulo 5. No debe vivir dentro de `Order`.

### Tests como primer adaptador

Cockburn insistió en que el test es un adaptador inbound. Un test de `Order.markPaid` no levanta la pasarela: construye un pedido con total recalculado, invoca la transición con un monto coincidente y con uno distinto, y observa el rechazo. Un test de `PlaceOrder` usa un `StockPort` fake. Si el test necesita el WSDL, el puerto no aísla nada. Un módulo con puertos se extrae cambiando el adaptador (Capítulo 4). Un módulo que importa el cliente SOAP se extrae reescribiendo el dominio.

### Hexagonal y contextos

Cada contexto puede ser un hexágono. Catálogo tiene `Listing` y sus adaptadores. Pagos tiene `PaymentAttempt` y la pasarela. Checkout tiene `Order`, `PaymentPort` y `StockPort`. Los hexágonos se hablan por puertos, no por tablas. El mapa de la sección siguiente dibuja esas conversaciones a escala de producto. No hace falta un framework hexagonal: las flechas de dependencia apuntan hacia el dominio, y el dominio no conoce el mecanismo.

## 6. Mapa de contextos del marketplace

El **mapa de contextos** (context map) dibuja las relaciones entre contextos delimitados y sistemas externos. Muestra quién depende de quién, quién traduce, quién publica un contrato estable y dónde un modelo compartido sería un atajo peligroso. Alberto Brandolini popularizó el Event Storming para descubrir esas fronteras; el mapa es el artefacto que queda. Sin mapa, cada equipo dibuja su hexágono y asume que el vecino habla su idioma.

![Figura 3.1 — Mapa de contextos del marketplace B2C: catalogo, checkout, pagos, envios, inventario con ACL y soporte, mas actores y sistemas externos. Las flechas son relaciones de lenguaje, no de despliegue.](imagenes/fig13_mapa_contextos.svg)

Gris marca actores y legado, azul los contextos de apoyo, verde checkout. El mapa decide qué protege cada lenguaje. El despliegue queda para el Capítulo 4.

### Relaciones que importan aquí

DDD nombra varias relaciones. En el marketplace bastan estas, usadas con rigor:

| Relación | Significado | Ejemplo en el marketplace |
|----------|-------------|---------------------------|
| **Customer / supplier** | El downstream (customer) depende del upstream (supplier). El supplier debe atender las necesidades del customer, con negociación | Checkout (customer) pide a catálogo (supplier) un listing comprable |
| **Anti-corruption layer (ACL)** | El downstream traduce el modelo ajeno para no contaminarse | Inventario traduce el SOAP del legado a `StockReservation` |
| **Open host service (OHS)** | El upstream publica un contrato estable para varios consumidores | Checkout publica una vista de pedido que soporte y envíos pueden leer |
| **Published language** | El contrato se expresa en un lenguaje documentado, no en el modelo interno | `PurchasableListing`, `ChargeResult` |
| **Shared kernel** | Dos contextos comparten un subconjunto de modelo, con acuerdo explícito de cambio | Como mucho `Money` y `SellerId`; nunca `Order` |
| **Conformist** | El downstream acepta el modelo del upstream sin traducir | Evitarlo con la pasarela y con el legado |
| **Separate ways** | No hay integración; cada uno sigue su camino | Ranking experimental que no debe bloquear checkout |

**Customer / supplier** significa que hay una dependencia y que el supplier no rompe al customer sin aviso. Catálogo es supplier de checkout: si `getPurchasable` deja de devolver el precio, checkout no puede congelar la línea. Pagos es supplier de checkout: si `charge` cambia el significado de `unknown`, checkout puede recobrar de más. El Capítulo 6 convertirá esa negociación en versionado de API cuando el contrato cruce la red.

**ACL** es obligatoria frente al inventario legacy. El legado habla de `SKU`, `WH_QTY`, `HOLD_CD` y códigos de almacén que no son listings. Si checkout importa esos nombres, el modelo del ERP se vuelve el modelo del marketplace. El ACL traduce a `listingId`, cantidad, `reservationId` y caducidad. Un timeout del SOAP no es “sin stock”; es incertidumbre. La traducción tiene dueño; no vive en `utils/erpClient.ts`. El Capítulo 6 retomará esta ACL como contrato de integración.

**Open host service** aparece cuando varios contextos leen un pedido sin convertirse en dueños. Soporte y envíos no importan el agregado `Order`. Checkout publica una vista: identificador, estado, líneas, dirección, montos. Esa vista es published language.

### Shared kernel peligroso

Un **shared kernel** es un trozo de modelo que dos contextos acuerdan compartir, con el compromiso de cambiarlo juntos. En dosis mínimas puede funcionar: `Money`, un `SellerId` opaco. El shared kernel accidental es un paquete `common` con `Order`, `Item`, `User` y `Status`, importado por todos los contextos. Cada cambio de `Status` exige un tren de releases. El kernel deja de ser un acuerdo y pasa a ser el lodazal.

Criterio: si el tipo compartido tiene **invariantes de un solo contexto**, no se comparte. `Order` pertenece a checkout. `PaymentAttempt` pertenece a pagos. Ante la duda, duplicar un DTO pequeño es más barato que un kernel que nadie se atreve a tocar.

### Conformist frente a pasarela y legado

La pasarela tiene su modelo: `PaymentIntent`, `charge`, códigos de decline. Ser **conformist** y dejar `order.stripeStatus` en checkout duele el día que hay un segundo proveedor. Pagos traduce: hacia checkout el published language es `ChargeResult`. Hacia la pasarela, el adaptador puede ser conformist por necesidad técnica; hacia dentro, no. Con el legado ocurre lo mismo. La ACL rechaza ese conformismo.

### Mapa en Mermaid

<!-- figura: Mapa de contextos del marketplace -->
```mermaid
flowchart TB
  vendedor[Vendedor]
  comprador[Comprador]
  pasarela[Pasarela]
  legado[Inventario legacy]
  catalogo[Catalogo]
  checkout[Checkout]
  pagos[Pagos]
  envios[Envios]
  inventario[Inventario ACL]
  soporte[Soporte]
  vendedor -->|publica| catalogo
  comprador -->|compra| checkout
  catalogo -->|C/S listing comprable| checkout
  checkout -->|C/S cobrar| pagos
  pagos -->|REST| pasarela
  checkout -->|C/S reservar| inventario
  inventario -->|ACL SOAP| legado
  checkout -->|OHS pedido confirmado| envios
  checkout -->|OHS vista de pedido| soporte
  soporte -->|pide reembolso| pagos
```

### Cómo se lee el mapa en una revisión

Una revisión de mapa pregunta: ¿hay un contexto llamado `api`, `utils` o `core`? ¿El legado entra sin ACL? ¿Soporte escribe el pedido? ¿Hay una flecha de catálogo hacia pagos? El precio congelado debería haber pasado por checkout. ¿El shared kernel está nombrado y acotado? ¿Cada flecha tiene un supplier que sabe que alguien depende de ella?

El mapa se actualiza cuando un término cruza fronteras, cuando entra un sistema externo o cuando un equipo escribe tablas ajenas. No se actualiza para reflejar el número de pods.

### Event Storming como taller, mapa como entregable

Un Event Storming ligero pone en la pared `ListingPublished`, `CartCheckedOut`, `StockReserved`, `PaymentCaptured`, `OrderPaid`, `ShipmentScheduled`, `TicketOpened`. Donde el mismo hecho se nombra de dos maneras, hay frontera o hay confusión. El taller alimenta el glosario y los puertos. El laboratorio pide el mapa; un equipo que nunca ha dibujado los hechos suele copiar el organigrama.

> **Detén y diseña.** En el mapa del marketplace, nombra **un** tipo que hoy tentaría a meter en `common` (`Order`, `Money`, `Status`) y di si puede ser shared kernel. Una frase: qué invariante se rompería si `Status` fuera global.

## 7. Anti-patrones: cuando el dominio se disuelve

Los anti-patrones de esta sección aparecen aunque el equipo haya oído hablar de DDD. Nacen de prisa, de un ORM que invita a anémicos, o de un paquete `utils` que nadie se atreve a partir. El laboratorio rechaza entregas que los reproduzcan.

### Modelo anémico

Un **modelo anémico** tiene datos en un sitio y reglas en otro. `Order` es una clase con getters y setters. `OrderService` calcula el total, decide si se puede pagar y asigna el estado. Cualquier capa puede poner `status = PAID`. El test del servicio se vuelve un teatro de mocks.

Se reconoce cuando `OrderService.markPaid` asigna `status = "PAID"` y copia `capturedCents` al total, sin recalcular ni comparar. La alternativa es `Order.markPaid(captured: Money)`: recalcula, compara y rechaza. El servicio de aplicación carga, invoca y guarda. Si la regla solo vive en el servicio, el callback, el lote y soporte inventarán cada uno su versión. El ORM puede ser anémico dentro del adaptador SQL. El dominio, no.

### El “servicio de utilidades”

`MarketplaceUtils`, `CommonService` u `OrderHelper` concentran lo que nadie quiso asignar: IVA, correo, llamada al ERP, comisión. No tienen lenguaje ubicuo. Tienen métodos estáticos. Cada contexto los importa.

Síntomas: un cambio de IVA obliga a desplegar soporte; el helper abre SMTP y consulta stock; los tests de catálogo necesitan el ERP; nadie es dueño del paquete. La salida es devolver cada función a su contexto. El IVA de una línea vive en checkout. El correo vive en notificaciones. El ERP vive detrás de `StockPort`. Formatear un `Money` para un log puede ser librería. En cuanto la función menciona pedido, listing o reserva, tiene dueño.

### Shared kernel accidental

Como anti-patrón de código, el kernel accidental es el paquete `common` que nació para no duplicar un DTO y acabó conteniendo el modelo de todo el producto. Todos los contextos dependen de `common`, y `common` depende de medio framework. Nadie se atreve a tocar `common/Order`. Duplicar un DTO de lectura es aceptable. Compartir una invariante no lo es. Si dos contextos necesitan saber si un pedido está pagado, el supplier publica un hecho o una vista.

### El agregado gigante que conoce HTML y SMTP

El anti-patrón más caro es un `Order` o un `OrderService` que calcula el IVA, llama al ERP, autoriza la tarjeta, renderiza el HTML del correo, adjunta la guía y abre un ticket. Un ajuste de plantilla reabre checkout. Un timeout SOAP bloquea el hilo que debería persistir el pedido. Un test de total necesita un servidor de correo. El Capítulo 1 llamaría a eso violación de responsabilidad única. DDD lo llama agregado que cruzó su frontera de consistencia. Hexagonal lo llama dominio que importó adaptadores.

En un checkout sano, `PlaceOrder` orquesta `Order`, `PaymentPort` y `StockPort`. El IVA, si es regla de pedido, vive en el cálculo del total. El ERP vive detrás de `StockPort`. El correo reacciona a `OrderPaid`. El ticket lo abre soporte, no el constructor de `Order`.

### Otros olores frecuentes

| Olor | Primer freno |
|------|--------------|
| `Item` universal | Un tipo por contexto; identificadores opacos |
| Enum `Status` global | Un ciclo de vida por agregado |
| Repositorio que devuelve el grafo entero | Cargar la raíz y lo que la invariante necesita |
| Evento `OrderUpdated` con el objeto completo | Hechos con nombre de negocio y payload mínimo |
| Carpeta `core` | Nombrar contextos; `core` no es un lenguaje |
| Validación solo en el DTO HTTP | Invariante en el agregado |

### DDD de pizarra

El anti-patrón simétrico es el **DDD ceremonial**: veinte agregados, factorías y eventos para un CRUD de FAQ. Checkout y pagos, donde el dinero y el stock se cruzan, merecen agregados con dientes. Catálogo puede empezar más simple si las invariantes de publicación son pocas. El criterio es el coste de una mentira: si un estado falso cobra de más o vende sin stock, el táctico se paga solo.

## 8. Del mapa de contextos al recorte

Este capítulo **no extrae servicios**. Extraer es decisión de despliegue, y el Capítulo 4 la trata con el espectro monolito, modular y microservicios. Aquí se entrega el material sin el cual el recorte sería un corte por carpetas: glosario, contextos, agregado, puertos y mapa.

### Qué queda listo para el Capítulo 4

| Artefacto de este capítulo | Uso en el Capítulo 4 |
|----------------------------|----------------------|
| Contexto delimitado | Candidato a módulo con API interna |
| Puerto (`PaymentPort`, `StockPort`) | API interna hoy; contrato HTTP o evento mañana |
| Dueño de escrituras | Esquema o tablas que un módulo escribe en exclusiva |
| ACL de inventario | Adaptador; no un “servicio de inventario” que finja ser maestro |
| Mini-ADR de límite | Entrada de la ADR de extraer o no extraer |
| Shared kernel acotado | Qué se puede compartir dentro del artefacto sin crear `common` |

El monolito modular del Capítulo 4 es este mapa **dentro de un solo despliegue**. Los módulos `catalog`, `checkout`, `payments`, `inventoryAdapter`, `shipping` y `support` son los contextos de la sección 3. Si el mapa existe, extraer pagos —cuando PCI, timeouts y on-call lo justifiquen— cambia el adaptador de `PaymentPort`, no el significado de `charge`.

### Puente a eventos, APIs y datos

El **Capítulo 5** toma los hechos que el dominio ya nombró: `OrderPaid`, `PaymentCaptured`, `StockReservationExpired`. Mientras checkout y pagos viven en el mismo proceso, el hecho puede ser una llamada. Cuando el recorte ocurre, aparecen outbox, idempotencia y sagas. Nombrar el hecho primero evita `OrderUpdated` con un JSON gigante.

El **Capítulo 6** convierte los published languages en APIs, versionado, gateway y BFF. La ACL hacia el inventario legacy reaparece como integración. Un API bien versionada no arregla un contexto que no existe.

El **Capítulo 7** toma la propiedad de datos: catálogo escribe listings, checkout escribe pedidos, pagos escribe intentos, inventario escribe snapshots. El modelo de lectura para “pedidos del vendedor” se diseña cuando los dueños están claros.

El **Capítulo 14** espera si el problema es el legado. Este capítulo no reescribe el inventario. Impide que el legado escriba el modelo del marketplace.

### Orden de trabajo recomendado

1. Glosario de los términos que hoy cuestan dinero.
2. Mapa de contextos con relaciones y sistemas externos.
3. Un agregado del núcleo (aquí, `Order`) con invariantes escritas y tests.
4. Puertos outbound hacia lo que el agregado no debe conocer.
5. Mini-ADR del límite más caro de revertir (casi siempre pagos o inventario).
6. Recién entonces, la conversación de despliegue del Capítulo 4.

Saltar al paso 6 distribuye la confusión: Kubernetes y veinte repositorios no dicen si “pagado” significa intento capturado o pedido confirmado.

### Qué no documentar

No hace falta un documento de DDD de ochenta páginas. El glosario, el mapa, las invariantes de `Order`, los puertos y la ADR caben en el cuaderno del equipo. El código y los tests de puertos son la documentación viva.

El Capítulo 2 pidió gobierno. Una fitness function sencilla: un test de arquitectura que falle si `checkout` importa `catalog.internal` o si `Order` importa SMTP. Otra: revisar el glosario contra los tickets de soporte. Si soporte sigue diciendo “pagó” para un intento `UNKNOWN`, el lenguaje no está ubicuo.

## 9. Errores frecuentes en el marketplace

El mapa, el glosario y el agregado `Order` se perforan en el día a día aunque el diagrama de contextos esté colgado en la wiki. En el hilo B2C el dinero y el stock se cruzan: un término aplastado o un import ilegal cobra de más o vende lo que el legado no tiene. Esta sección no sustituye los anti-patrones de la sección 7; los aterriza en síntomas que soporte y on-call ya nombran.

| Error | Síntoma | Causa | Corrección |
|-------|---------|-------|------------|
| Un solo `status = paid` | “Pagó y no hay pedido” o pedido pagado con intento `UNKNOWN` | Pedido, intento de cobro y reserva se aplastan en una palabra | Tres dueños: checkout escribe `Order`, pagos `PaymentAttempt`, inventario `StockReservation` |
| Checkout importa `Listing` | Un cambio de precio en catálogo reescribe el recibo | El `listingId` dejó de ser opaco; hay JOIN a `listings.price` | Congelar precio y título en `OrderLine`; `CatalogReader.getPurchasable` solo antes de confirmar |
| Soporte hace `UPDATE orders` | Un reembolso “arreglado” en el ticket deja pagos y checkout mentirosos | Soporte no tiene agregado propio; usa la tabla ajena | Ticket y disputa en soporte; reembolso se pide a pagos; checkout reacciona |
| ACL saltada | Checkout habla `SKU`, `WH_QTY`, `HOLD_CD` | El SOAP del legado se filtró al dominio | Inventario traduce a `reservationId` y caducidad; timeout no es “sin stock” |
| `common` con `Order` | Un cambio de `Status` exige tren de releases | Shared kernel accidental | Como mucho `Money` y `SellerId`; `Order` no sale de checkout |
| Callback marca pagado | HTTP 200 de la pasarela pone `orders.status = paid` | La invariante vive en el adaptador, no en el agregado | `Order.markPaid` exige monto capturado igual al total recalculado |

El diagrama muestra la corrección del primer error: tres hechos, tres dueños. Un `UPDATE` que ponga `paid = true` y `stock = stock - 1` borra esas flechas.

<!-- figura: Error: checkout acoplado al inventario -->
```mermaid
flowchart LR
  checkoutCtx[Checkout]
  pagosCtx[Pagos]
  inventarioAcl[Inventario ACL]
  legado[Inventario legacy]
  pedido[Order]
  intento[PaymentAttempt]
  reserva[StockReservation]
  checkoutCtx --> pedido
  pagosCtx --> intento
  inventarioAcl --> reserva
  reserva -->|SOAP| legado
  pedido -->|pide cobro| intento
  pedido -->|pide reserva| reserva
  intento -->|monto capturado| pedido
```

Lee el flujo: el pedido no escribe el intento ni la reserva. Pagos no conoce `OrderLine`. Inventario no es maestro del almacén. Si tu código tiene una sola clase `PaymentService` que toca las tres cajas, el mapa de la sección 6 todavía no llegó al repositorio.

> **Detén y diseña.** Elige un ticket reciente de soporte que diga “el cliente pagó”. Abre el sistema y anota qué hay de verdad: ¿existe `Order`? ¿el `PaymentAttempt` está `CAPTURED`, `DECLINED` o `UNKNOWN`? ¿la `StockReservation` sigue viva? Si las tres respuestas no caben en el ticket, el lenguaje ubicuo no está en la herramienta. Escribe el término que falta y el contexto dueño.

### El listing opaco no es un detalle de ORM

Checkout guarda `listingId` y una copia de precio y título. El error frecuente es “completar” el pedido con un JOIN a `listings` para mostrar el recibo. El viernes el vendedor edita el listing y el comprador ve otro precio que el cobrado. Soporte no puede explicar el cargo. La corrección es de frontera: `getPurchasable` se llama **antes** de confirmar; después, el precio del pedido es el de la línea. Un test de arquitectura falla si `checkout` importa `catalog.internal`. El Capítulo 4 convertirá esa regla en diente de monolito modular; aquí protege el lenguaje.

`PurchasableListing` es published language: identificador, vendedor, precio, título, disponibilidad. No lleva `listing_media` ni el HTML de la ficha. Si checkout necesita la galería para cobrar, el puerto está mal recortado.

### UNKNOWN no se recobra a ciegas

Pagos distingue `PaymentAttemptDeclined`, `PaymentAttemptUnknown` y `OrderCannotMarkPaid`. El error de producto es reintentar `charge` tras un timeout sin la misma `idempotencyKey`. El comprador paga dos veces. El error de lenguaje es que soporte lea “falló el pago” cuando el intento quedó `UNKNOWN`: hay que consultar a la pasarela, no crear otro intento. La mini-ADR del laboratorio (límite checkout / pagos) existe para esto: el callback entra por pagos; checkout solo marca pagado si el monto coincide con el total recalculado.

Si la reserva caducó y el cobro existió, el pedido no “tiene stock”. Entra compensación (Capítulo 5), no un `UPDATE` local de cantidad. `StockReservationExpired` es un hecho de inventario, no un bug de caché de catálogo.

### Soporte lee; no escribe el pedido

El contexto de soporte ve pedido, intento y envío. El atajo es un backoffice que “corrige” `orders.status` a `refunded`. Eso perfora dos fronteras: checkout pierde la máquina de estados y pagos pierde el rastro del reembolso. La corrección: el ticket es el agregado de soporte; el operador pide reembolso a pagos; checkout reacciona al hecho. Un test útil: el repositorio de soporte no importa el cliente SQL de `orders`. El Capítulo 6 expondrá la vista de pedido como open host; el modelo interno se queda en checkout.

El mismo criterio aplica al shared kernel. `Money` puede discutirse. `Status` global no: el ciclo de vida de `Order` no es el de `PaymentAttempt` ni el de `Shipment`. Si dos contextos necesitan saber si un pedido está pagado, checkout publica una vista o un hecho, no una tabla compartida.

## Resumen del capítulo

1. El **dominio** precede al estilo de despliegue: partir por carpetas técnicas acopla cada cambio a controladores, servicios, repositorios y utilidades, aunque el sistema sea un solo proceso.
2. SOLID y la ADR de límite (capítulos 1 y 2) escalan al contexto: una razón de cambio, dependencias hacia el dominio, y un límite documentado antes de hablar de repositorios Git.
3. El **lenguaje ubicuo** distingue pedido, intento de cobro y reserva de stock; confundirlos produce cobros dobles, pedidos pagados en falso y stock mentiroso.
4. Un **contexto delimitado** protege juntos lenguaje, invariantes, datos y dueño; en el marketplace: catálogo, checkout, pagos, envíos, inventario con ACL y soporte.
5. El inventario del marketplace **traduce** el legado; no es sistema de registro. Soporte lee y pide; no escribe el pedido.
6. El agregado `Order` defiende invariantes locales: total recalculado, precios congelados, transiciones permitidas, y **no pasa a pagado si el monto capturado no coincide**.
7. El **stock maestro es el legado**; la reserva es un concepto de inventario, no un entero dentro de `Order`.
8. La **arquitectura hexagonal** pone el dominio en el centro: puertos inbound y outbound, adaptadores REST, SOAP y SQL, tests como primer adaptador.
9. El **mapa de contextos** nombra customer/supplier, ACL, open host y published language; el shared kernel se limita a valores sin invariantes de un solo contexto.
10. Este capítulo no extrae servicios: deja el recorte listo para el Capítulo 4, los hechos para el Capítulo 5, los contratos para el Capítulo 6 y los dueños de datos para el Capítulo 7.

## Preguntas de repaso

1. ¿Por qué una estructura `controllers / services / repositories` puede cumplir SOLID a nivel de clase y aun así acoplar el marketplace? Pon un ejemplo con un cambio de comisión.
2. Distingue, en una frase cada uno, **pedido**, **intento de cobro** y **reserva de stock**. ¿Qué incidente aparece si el código usa un solo `status = paid`?
3. ¿Qué protege el contexto de checkout que no protege el de pagos? ¿Qué dato escribe cada uno?
4. ¿Por qué el contexto de inventario de este producto es sobre todo una ACL, y no un sistema de registro?
5. Enuncia la invariante “`Order` no pasa a pagado sin monto recalculado” y describe qué debe ocurrir si el callback de la pasarela llega con otro importe.
6. ¿Por qué `StockReservation` no es una entidad dentro del agregado `Order`?
7. Escribe la diferencia entre un puerto outbound y un adaptador, usando `PaymentPort` y el cliente REST de la pasarela.
8. En el mapa de contextos, ¿quién es customer y quién es supplier entre catálogo y checkout? ¿Dónde colocarías la ACL?
9. ¿Por qué un paquete `common` con la clase `Order` es un shared kernel peligroso, mientras que un value object `Money` puede discutirse?
10. ¿Qué artefactos de este capítulo necesita el Capítulo 4 antes de decidir si pagos se extrae a un servicio? ¿Qué no debe decidir todavía este capítulo?

## Laboratorio práctico: mapa de contextos y un agregado de checkout

**Objetivo:** producir un mapa de contextos y un agregado con invariantes para un dominio real, con puertos y una mini-ADR de límite. **Por defecto usa el marketplace B2C** de este cuaderno. El despliegue (monolito o servicios) queda fuera de este laboratorio: eso es el Capítulo 4.

### Pasos

1. **Glosario de 8 términos.** Elige ocho términos del dominio. Para cada uno: definición en una frase, contexto dueño, un ejemplo y un contraejemplo. Incluye al menos un par de términos que hoy se confunden (en el marketplace: pedido, intento de cobro, reserva de stock).
2. **Cinco a siete contextos.** Nombra entre cinco y siete contextos. Para cada uno: lenguaje propio, qué escribe, qué no debe escribir. Incluye sistemas externos y, si hay legado, una ACL.
3. **Un agregado con invariantes.** Elige el agregado del núcleo transaccional. Lista identidad, entidades o value objects internos, y al menos cuatro invariantes. Una de ellas debe impedir una transición de estado mentirosa.
4. **Tres puertos.** Declara tres puertos (inbound u outbound) en TypeScript o Python conceptual, sin framework. Al menos dos outbound hacia sistemas o contextos que el agregado no debe importar.
5. **Mapa de relaciones.** Dibuja el mapa (Mermaid o figura). Etiqueta customer/supplier, ACL, OHS o published language donde aplique. Nombra el shared kernel si existe, o declara que no hay.
6. **Mini-ADR de un límite.** Cinco campos: contexto, decisión, alternativas, consecuencias, estado. El límite es de dominio (qué queda fuera), no de despliegue. Incluye una alternativa descartada.

### Criterios de autoevaluación

- [ ] El glosario distingue al menos dos términos que el lenguaje cotidiano aplasta, con contraejemplos.
- [ ] Ningún contexto se llama `core`, `api`, `utils` o `backend`.
- [ ] El agregado no envía correo, no abre SMTP y no importa el SDK de un sistema externo.
- [ ] Hay una invariante que un callback o un DTO no puede saltarse asignando un campo.
- [ ] Los tres puertos no mencionan tablas ni verbos HTTP; los adaptadores sí podrían.
- [ ] El mapa muestra al menos una relación customer/supplier y, si hay legado o un tercero con modelo ajeno, una ACL.
- [ ] La mini-ADR no extrae un microservicio; delimita un lenguaje y un dueño.
- [ ] El shared kernel, si aparece, no incluye el agregado del núcleo.

**Entrega sugerida:** sección en este cuaderno, wiki del equipo o archivo `imagenes/lab03-contextos.md` con glosario, mapa Mermaid, puertos, invariantes y mini-ADR.

### Ejemplo A (referencia): marketplace B2C

**Glosario (extracto de ocho términos):**

| Término | Dueño | Definición | Contraejemplo |
|---------|-------|------------|---------------|
| Listing | Catálogo | Oferta publicada, con precio visible | Línea de un pedido confirmado |
| Pedido | Checkout | Líneas, total y dirección aceptados | Intento de cobro |
| Línea de pedido | Checkout | Copia congelada de listing, precio y cantidad | El listing vivo |
| Intento de cobro | Pagos | Autorizar o capturar un monto, con idempotencia | Pedido pagado |
| Reserva de stock | Inventario | Apartado temporal en el legado, con caducidad | Número de la ficha |
| Envío | Envíos | Guía y tracking de un pedido confirmado | Dirección del pedido |
| Ticket | Soporte | Caso de atención con evidencia | `UPDATE` sobre `orders` |
| Comisión | Checkout | Retención del marketplace al confirmar | Fee de la pasarela |

**Contextos:** catálogo, checkout, pagos, envíos, inventario (ACL), soporte. Sistemas externos: pasarela, inventario legacy, vendedor, comprador.

**Agregado `Order`:** raíz `orderId`; líneas con precio y título congelados; `Money` total; dirección congelada; estado. Invariantes: al menos una línea; total recalculado al confirmar; no pasa a pagado si el monto capturado no coincide con el total; transiciones solo por métodos; `listingId` opaco. El stock maestro sigue en el legado; el pedido guarda `reservationId` como referencia.

**Puertos:** `PaymentPort.charge`, `StockPort.reserve` / `release`, y el inbound `PlaceOrder`.

**Mapa:**

<!-- figura: Laboratorio A: mapa de contextos -->
```mermaid
flowchart LR
  catalogo[Catalogo]
  checkout[Checkout]
  pagos[Pagos]
  inventario[Inventario ACL]
  envios[Envios]
  soporte[Soporte]
  legado[Inventario legacy]
  pasarela[Pasarela]
  catalogo -->|C/S| checkout
  checkout -->|C/S| pagos
  checkout -->|C/S| inventario
  inventario -->|ACL| legado
  pagos --> pasarela
  checkout -->|OHS| envios
  checkout -->|OHS| soporte
```

**Mini-ADR (límite checkout / pagos):**

- **Contexto:** el callback de la pasarela escribía `orders.status = paid` y a veces recobraba tras un timeout. Tesorería y checkout usaban “pagado” para hechos distintos. El equipo aún despliega un solo artefacto.
- **Decisión:** pagos es contexto dueño de `PaymentAttempt` e idempotencia. Checkout solo marca pagado cuando el monto capturado coincide con el total recalculado. El contrato es `PaymentPort.charge`. El shared kernel se limita a `Money`.
- **Alternativas:** (1) dejar que checkout importe el SDK de la pasarela — descartada: perfora el hexágono y duplica reintentos; (2) extraer ya un servicio de pagos — descartada en este capítulo: el despliegue lo decide el Capítulo 4 cuando haya escenario de PCI u on-call.
- **Consecuencias:** el callback entra por pagos; checkout deja de conocer HTTP de la pasarela; un timeout queda `unknown` y se consulta, no se recobra a ciegas; hará falta compensación si el cobro existe y la reserva caducó (Capítulo 5).
- **Estado:** aceptada para el diseño de dominio; el recorte de despliegue queda pendiente.

### Ejemplo B (otro dominio): clínica de citas

**Dominio:** una clínica ambulatoria agenda citas, atiende pacientes, emite facturas y envía muestras a un **laboratorio externo**. Actores: paciente, recepción, médico, laboratorio, aseguradora.

**Glosario (ocho términos):** paciente (padrón; no es el login de recepción), hueco (agenda; no es la cita), cita (agenda; no es el encuentro), encuentro (atención), orden de laboratorio (atención; no es el resultado externo), muestra (ACL; identificador del tubo en el sistema externo), factura (facturación; no es el copago de la cita), resultado (atención; informe ya traducido, no el HL7 crudo).

**Contextos (seis):** padrón, agenda, atención, facturación, laboratorio (ACL), portal de pacientes. El laboratorio externo es un sistema con su modelo.

**Agregado `Appointment`:** raíz `appointmentId`; paciente y hueco opacos; estados `requested`, `confirmed`, `cancelled`, `fulfilled`. Invariantes: un hueco no admite dos citas confirmadas; no se confirma sin paciente; agenda no marca `fulfilled` (eso lo hace atención); cancelar libera el hueco; no se factura una cita cancelada. La factura es otro agregado.

**Puertos:** `LabPort.submitOrder`, `BillingPort.requestInvoice`, `ConfirmAppointment`.

**Mapa:** agenda es supplier de atención. Atención es customer del ACL de laboratorio. Facturación es customer de atención. El portal lee huecos libres. Shared kernel: `PatientId` y `Money`; nunca `Appointment` compartida con facturación.

**Mini-ADR:** la cita no guarda el HL7. Atención pide la orden por `LabPort`. Alternativa descartada: que agenda llame al laboratorio. Un resultado tardío no bloquea el calendario.

Los puertos de la clínica siguen el mismo recorte que `PaymentPort` y `StockPort`: lenguaje del contexto, sin verbo HTTP ni HL7 crudo. Un timeout del laboratorio es incertidumbre, no “muestra perdida”.

```typescript
// Puertos conceptuales de la clinica. Sin framework.
export type LabOrderCommand = {
  encounterId: string;
  patientId: string; // opaco
  tests: string[];
  idempotencyKey: string;
};

export type LabOrderResult =
  | { kind: "accepted"; labOrderId: string }
  | { kind: "rejected"; reason: string }
  | { kind: "unknown"; labOrderId: string };

export interface LabPort {
  submitOrder(command: LabOrderCommand): Promise<LabOrderResult>;
}

export interface ConfirmAppointment {
  execute(appointmentId: string): Promise<void>;
}
```

| Hecho cotidiano | Término ubicuo | Dueño | Qué no es |
|-----------------|----------------|-------|-----------|
| “El paciente ya tiene hora” | Cita confirmada | Agenda | Encuentro clínico |
| “Mandamos el tubo” | Muestra enviada | Laboratorio (ACL) | Orden interna de atención |
| “Llegó el informe” | Resultado traducido | Atención | HL7 crudo del externo |
| “Hay que cobrar el copago” | Factura | Facturación | Precio del hueco |

Mismos artefactos que en A. Cambia el lenguaje; no cambia el método. Agenda no importa el cliente HL7: `ConfirmAppointment` no espera al laboratorio, igual que el C4 del Capítulo 1 no ponía al laboratorio dentro de `confirmAppointment`. Si `LabPort.submitOrder` devuelve `unknown`, atención consulta; no reenvía la orden con otra clave. Esa disciplina es la de `PaymentAttemptUnknown` en el marketplace, con otro vocabulario.

### Ejemplo C (anti-ejemplo): el contexto “Core”

**Entrega recibida:** un único contexto llamado `Core`. Un `OrderService` con métodos `checkout`, `sendEmail`, `calculateVat` y `syncErp`. El glosario tiene tres términos: usuario, item y pedido. El “agregado” `Order` tiene setters públicos. El mapa es una caja `Core` conectada a “Base de datos” y “SMTP”. La mini-ADR dice: “usaremos microservicios más adelante”. Los puertos son `OrderRepository` con `save` y `find`, y un `EmailSender`.

**Por qué no pasa el laboratorio:** `Core` es una carpeta, no un lenguaje. El glosario no distingue pedido, intento y reserva. `OrderService` envía correo, calcula IVA y llama al ERP: es el agregado gigante de la sección 7. Los “puertos” son persistencia y correo; faltan `PaymentPort` y `StockPort`. El mapa no muestra customer/supplier ni ACL. La mini-ADR habla de despliegue futuro y no delimita un límite de dominio.

**Qué entregarías en su lugar:** el ejemplo A. Glosario de ocho términos, seis contextos, agregado `Order` con monto recalculado, puertos `PaymentPort`, `StockPort` y `PlaceOrder`, mapa con ACL y customer/supplier, mini-ADR del límite checkout/pagos. El correo reacciona a `OrderPaid`. El IVA vive en el total. El ERP vive detrás del ACL. Esa entrega permite, en el Capítulo 4, discutir si pagos se queda como módulo.

## Glosario

| Término | Definición breve |
|---------|------------------|
| **ACL (anti-corruption layer)** | Traductor que impide que el modelo de un sistema ajeno (legado, pasarela) se convierta en el modelo propio. |
| **Adaptador** | Pieza que conecta un puerto con un mecanismo concreto: REST, SOAP, SQL, cola, test. |
| **Agregado** | Racimo de objetos con una raíz, frontera de consistencia inmediata de un conjunto de invariantes. |
| **Bounded context** | Frontera de lenguaje, modelo, datos y dueño; candidato a módulo, no sinónimo de microservicio. |
| **Customer / supplier** | Relación en la que el downstream depende del upstream y el upstream debe negociar el contrato. |
| **Entidad** | Objeto de dominio con identidad que permanece aunque cambien sus atributos. |
| **Hexagonal** | Estilo que pone el dominio en el centro y deja UI, BD y terceros como adaptadores. |
| **Invariante** | Regla que debe ser cierta para que el estado de un agregado sea aceptable. |
| **Lenguaje ubicuo** | Vocabulario compartido por negocio, operación y código, con el mismo significado dentro de un contexto. |
| **Mapa de contextos** | Dibujo de contextos y de las relaciones entre ellos y los sistemas externos. |
| **Open host service** | Contrato estable que un contexto publica para varios consumidores. |
| **PaymentPort** | Puerto outbound de checkout para pedir un cobro sin conocer la pasarela. |
| **Published language** | Lenguaje documentado de un contrato, distinto del modelo interno del supplier. |
| **Puerto** | Interfaz inbound u outbound que el dominio ofrece o necesita. |
| **Shared kernel** | Subconjunto de modelo compartido con acuerdo de cambio; peligroso si incluye agregados. |
| **StockPort** | Puerto outbound de checkout para reservar o liberar stock sin conocer el legado. |
| **Value object** | Objeto definido por sus atributos, sin identidad de negocio, reemplazable entero. |

## Lecturas recomendadas

- Eric Evans — *Domain-Driven Design: Tackling Complexity in the Heart of Software* (lenguaje ubicuo, contextos, agregados, mapa).
- Vaughn Vernon — *Implementing Domain-Driven Design* (táctica, agregados pequeños, contextos en la práctica).
- Alberto Brandolini — *Introducing EventStorming* (taller para descubrir hechos, límites y conflictos de lenguaje).
- Alistair Cockburn — [Hexagonal architecture](https://alistair.cockburn.us/hexagonal-architecture/) (puertos y adaptadores; el test como adaptador).
- Martin Fowler — [artículos sobre arquitectura hexagonal y DDD](https://martinfowler.com/architecture/) (síntesis y precauciones; complemento, no sustituto de Evans).
- Mark Richards, Neal Ford — *Fundamentals of Software Architecture* (estilos, trade-offs y el lugar del diseño de dominio antes del despliegue).

**Anterior:** [Capítulo 2](capitulo_02.md) — Decisiones arquitectónicas, contexto, trade-offs y gobierno

**Siguiente:** [Capítulo 4](capitulo_04.md) — Monolito, monolito modular y microservicios
