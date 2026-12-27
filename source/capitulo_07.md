---
chapter: 7
part: datos_y_plataforma
status: complete
---

# Cap. 7: Arquitectura de datos, persistencia y consistencia

## Objetivos de aprendizaje

Al terminar este capítulo deberías poder:

- Tratar los **datos** como decisión arquitectónica ligada a atributos de calidad del [Capítulo 1](capitulo_01.md), no como un detalle de ORM.
- Asignar un **dueño de escritura** (*single writer*) a cada almacén del marketplace y aplicar la prohibición de dos escritores del [Capítulo 4](capitulo_04.md).
- Distinguir **modelo por contexto** y **modelo canónico**, y explicar por qué un esquema único `Product` miente.
- Diseñar **migraciones compatibles** (*expand/contract*) que no rompan lectores en vuelo.
- Separar **caché**, **índice de búsqueda** y **sistema de registro**, con TTL y frescura explícitos (ADR-012).
- Definir **réplicas**, **backups**, RPO/RTO ligeros y un **ensayo de restore**; dibujar el mapa de datos y las unidades que se restauran juntas.

## 1. Datos como decisión arquitectónica

Un ORM mapea clases a filas. Eso es implementación. La arquitectura de datos responde otras preguntas: **quién escribe**, **qué se puede leer con retraso**, **qué se restaura junto**, **qué se reconstruye** y **qué no es nuestro**. En el marketplace B2C del [Capítulo 1](capitulo_01.md) esas preguntas ya estaban implícitas: el inventario legacy es maestro de existencias; el catálogo sirve listados con latencia baja; el checkout no puede inventar un “pagado”. El [Capítulo 6](capitulo_06.md) dejó los **contratos** entre piezas. Este capítulo deja los **almacenes** detrás de esos contratos.

Si eliges PostgreSQL “porque el equipo lo conoce” y luego dejas que catálogo, checkout y un job de informes escriban la misma tabla `items`, el ORM no te salvará. El coste aparece en incidentes: precio distinto en la ficha y en el cobro, stock negativo, restore que deja pedidos sin intento de pago. Esas son decisiones caras de revertir. Encajan en el mismo cajón que el estilo de despliegue del [Capítulo 4](capitulo_04.md) y el outbox del [Capítulo 5](capitulo_05.md).

### Relación con atributos de calidad

Los atributos del Capítulo 1 no se “cumplen en la base”. Se cumplen con **tácticas de datos** concretas:

| Atributo | Pregunta de datos | Táctica en el marketplace |
|----------|-------------------|---------------------------|
| Disponibilidad | ¿Qué sigue vivo si cae el primario? | Réplica de lectura para listados; checkout espera al primario |
| Rendimiento | ¿Qué lectura tolera 60 s de retraso? | Redis de listados (ADR-012); cobro lee el registro |
| Consistencia | ¿Qué invariante no admite dos verdades? | Un escritor en `orders` y `payment_attempts` |
| Mantenibilidad | ¿Puedo cambiar una columna sin parar la tienda? | Expand/contract y lectores tolerantes |
| Recuperabilidad | ¿Cuánto dato y cuánto tiempo puedo perder? | RPO/RTO por almacén, ensayo de restore |
| Seguridad | ¿Qué copia extra existe (backup, índice, caché)? | Inventario de stores; retención y acceso (Cap. 12) |

Un escenario de calidad se escribe igual que en el Capítulo 1, con el almacén nombrado. Ejemplo: *fuente* = comprador en rebajas; *estímulo* = 5 000 búsquedas concurrentes; *artefacto* = listado de catálogo; *entorno* = pico 11.11; *respuesta* = p95 menor que 400 ms con precio de hasta 60 s de antigüedad; *medida* = histograma de latencia y edad máxima de la clave Redis. El mismo comprador, al pulsar “Pagar”, cambia de escenario: el artefacto es `orders` + pasarela; el retraso aceptable es **cero** respecto al precio cobrado.

### Persistencia no es “la base de datos”

El marketplace usa varios **stores**, cada uno con un rol:

| Store | Rol | ¿Sistema de registro? |
|-------|-----|------------------------|
| PostgreSQL de catálogo (`listings`) | Ofertas publicadas, precio de lista, visibilidad | Sí, para el anuncio |
| PostgreSQL de pedidos (`orders`) | Ciclo de vida del pedido | Sí, para el pedido |
| PostgreSQL de pagos (`payment_attempts`) | Intentos, idempotencia, resultado de pasarela | Sí, para el cobro interno |
| `stock_snapshots` | Copia local de disponibilidad | No: caché del ERP |
| Redis de listados | Lectura caliente | No |
| Índice de búsqueda | Consulta por texto y facetas | No: proyección |
| ERP de inventario | Existencias y reservas | Sí, externo (Cap. 1 y 14) |
| Object storage de medios | Imágenes de anuncio | Sí, para el binario; el `listing_id` vive en catálogo |

Llamar “la base del marketplace” a un único dump nocturno borra esas distinciones. El laboratorio de este capítulo te pide el inventario explícito.

### Lo que este capítulo cubre y lo que deja fuera

Cubre dueños, esquemas por contexto, migraciones, caché, búsqueda, réplicas, backups, proyecciones y el mapa de datos. El [Capítulo 5](capitulo_05.md) ya explicó outbox, sagas y PACELC en el mostrador; aquí profundizas **dónde se escribe** y **cómo se lee después**. El [Capítulo 8](capitulo_08.md) decidirá si PostgreSQL es un volumen persistente en el clúster o una base gestionada. El [Capítulo 10](capitulo_10.md) medirá latencia y coste; aquí solo fijas **TTL y frescura**. El [Capítulo 14](capitulo_14.md) trata el legado maestro; aquí lo dibujas como store externo que **no** restauras desde el marketplace.

El orden de las preguntas es fijo: primero el atributo, luego quién escribe, luego dónde vive el registro, luego qué copias aceptas, luego qué reconstruyes si el disco desaparece.

### El ORM como adaptador, no como dueño

En el monolito modular del Capítulo 4, cada módulo tiene un adaptador de persistencia. El adaptador puede ser Prisma, Hibernate, `pg` o SQL a mano. El dueño sigue siendo el **módulo**, no la librería. Un repositorio `ProductRepository` compartido por catálogo y checkout es el lodazal con otro nombre: dos escritores, un modelo mentiroso, migraciones que nadie se atreve a aplicar.

```typescript
// Puerto del modulo de pedidos: el ORM queda detras
export interface OrderStore {
  insertPending(order: NewOrder): Promise<OrderId>;
  markPaid(orderId: OrderId, attemptId: string): Promise<void>;
  getById(orderId: OrderId): Promise<Order | null>;
}
```

Checkout habla `OrderStore`. Catálogo no importa ese puerto para hacer un JOIN. Si necesita el título de un anuncio en el pedido, guarda un **snapshot** de texto en `order_lines` en el momento de la compra, o llama a la API interna de catálogo. Esa elección es de datos, no de framework.

## 2. Dueño de escritura y single writer

El [Capítulo 4](capitulo_04.md) prohibió **dos escritores** sobre la misma tabla. Aquí esa regla se convierte en un mapa: cada store tiene **un** dueño de escritura, lectores explícitos y una política si alguien más necesita el dato.

**Single writer** no significa “un solo proceso”. Significa **un solo dueño de la verdad**: un módulo o servicio cuyas transacciones definen el estado. Varias réplicas del mismo Deployment de checkout pueden escribir `orders` porque son el mismo dueño, con el mismo esquema y las mismas invariantes. Un worker de informes que hace `UPDATE orders SET status = ...` es un segundo escritor, aunque corra de noche.

### Por qué duele el segundo escritor

Tres fallos típicos: un job de conciliación pisa `Pagado` con `Pendiente`; un importador CSV escribe otro precio en `listings` y Redis muestra una tercera cifra; el backup no deja saber qué transacción ganó. La regla operativa: **escrituras por el dueño; lecturas por API, vista publicada o proyección**. Un JOIN de checkout contra `listings` se sustituye por identificador opaco más snapshot o por llamada.

### Tablas del marketplace y su dueño

| Store | Dueño de escritura | Lectores habituales | Notas |
|-------|--------------------|---------------------|-------|
| `listings` | Módulo catálogo | BFF, búsqueda (proyección), checkout (vía API o snapshot) | Precio de lista; no es el precio cobrado si hay cupón |
| `listing_media` | Módulo catálogo | CDN, ficha | Binarios fuera de PostgreSQL |
| `orders`, `order_lines` | Módulo checkout | BFF de cuenta, envíos (tras evento), soporte | `listing_id` opaco |
| `payment_attempts` | Módulo pagos | Checkout, conciliación, soporte | Clave de idempotencia única |
| `stock_snapshots` | Adaptador de inventario | Catálogo (badge “pocas unidades”), checkout solo como pista | El maestro es el ERP |
| `shipments`, `tracking_events` | Módulo envíos | Cuenta del comprador, vendedor | Nace tras `OrderPaid` |
| Redis listados | Catálogo (relleno e invalidación) | BFF, SPA | TTL 60 s |
| Índice de búsqueda | Proyector de catálogo | BFF de búsqueda | Reconstruible |
| ERP existencias | Sistema legado | Adaptador (ACL, Cap. 6) | El marketplace no escribe el maestro salvo reserva vía contrato |

`stock_snapshots` merece una frase extra. El Capítulo 4 lo marcó como caché local: el adaptador **escribe** la foto, pero **no es dueño de las existencias**. Si el snapshot dice 3 y el ERP dice 0, gana el ERP. Checkout reserva contra el legado (con timeout y breaker del Capítulo 1), no contra la foto. La foto sirve para no martillear SOAP en cada tarjeta de catálogo.

<!-- figura: Tablas del marketplace y su dueño de escritura -->
```mermaid
flowchart TB
  catalogo[Catalogo]
  checkout[Checkout]
  pagos[Pagos]
  adaptador[Adaptador stock]
  envios[Envios]
  listings[(listings)]
  orders[(orders)]
  attempts[(payment_attempts)]
  snapshots[(stock_snapshots)]
  shipments[(shipments)]
  erp[(ERP inventario)]
  catalogo -->|unico escritor| listings
  checkout -->|unico escritor| orders
  pagos -->|unico escritor| attempts
  adaptador -->|unico escritor| snapshots
  envios -->|unico escritor| shipments
  adaptador -->|reserva y lectura| erp
  checkout -->|listing_id opaco| listings
```

Las flechas de escritura son exclusivas. La flecha de checkout hacia `listings` es de **lectura de identificador**, no de UPDATE. Si en tu diagrama aparece un segundo origen hacia la misma tabla, el mapa está mal o el sistema está mal.

### Dueño en monolito modular y tras extraer pagos

Mientras catálogo, checkout y pagos viven en un proceso, el single writer se hace cumplir con esquemas PostgreSQL (`catalog`, `checkout`, `payments`), roles de base distintos y tests de arquitectura. Extraer pagos ([Capítulo 4](capitulo_04.md)) no cambia el dueño: cambia el **transporte**. `payment_attempts` viaja con el servicio de pagos. Checkout deja de tener `GRANT INSERT` sobre esa tabla. El outbox del Capítulo 5 viaja con cada dueño: `checkout.outbox`, `payments.outbox`.

```sql
-- Roles: cada modulo solo escribe su esquema
CREATE ROLE catalog_writer;
CREATE ROLE checkout_writer;
CREATE ROLE payments_writer;

GRANT USAGE ON SCHEMA catalog TO catalog_writer;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA catalog TO catalog_writer;

-- checkout puede leer un identificador publicado, no mutar listings
GRANT USAGE ON SCHEMA catalog TO checkout_writer;
GRANT SELECT ON catalog.listing_ids_public TO checkout_writer;
```

La vista `listing_ids_public` es un contrato de lectura, no un atajo para copiar el modelo de catálogo. Si checkout necesita más campos, o llama a `CatalogModuleApi` o guarda snapshot en `order_lines`.

### Qué no es dueño

Redis no es dueño del precio. El índice no es dueño del anuncio: si discrepa con `listings`, se reindexa. La réplica es el mismo registro, atrasado. El backup es un artefacto de recuperación, no un store de consulta. Soporte no edita `orders.status` en SQL: usa un comando del dueño (`forceCancel` con auditoría).

> **Detén y diseña.** Elige `orders` o `payment_attempts`. Escribe en una frase quién es el único escritor, quién puede leer y qué pasa si soporte “corrige” una fila en SQL. Si tu frase admite dos escritores, reescribe el mapa antes de seguir.

### Identificadores opacos y snapshots

Cuando checkout crea un pedido, copia lo que el comprador aceptó: título, precio unitario, `sellerId`, `listingId`. Ese snapshot **no** se actualiza si el vendedor cambia el título mañana. El pedido es un hecho histórico. Catálogo sigue siendo dueño del anuncio vivo. Confundir ambos produce tickets de “el pedido cambió solo”.

```sql
CREATE TABLE checkout.order_lines (
  order_id        uuid NOT NULL,
  line_no         int  NOT NULL,
  listing_id      uuid NOT NULL,  -- opaco: no hay FK a catalog.listings
  title_snapshot  text NOT NULL,
  unit_price_cents int NOT NULL,
  currency        char(3) NOT NULL,
  seller_id       uuid NOT NULL,
  PRIMARY KEY (order_id, line_no)
);
```

La ausencia de FK entre esquemas de distinto dueño es deliberada (Capítulo 4). La integridad referencial entre contextos se sostiene con contratos y con procesos de compensación, no con un `ON DELETE CASCADE` que borre pedidos porque se retiró un anuncio.

## 3. Modelo por contexto frente a modelo canónico

Un **modelo canónico** promete un único `Product` para catálogo, almacén, pedido, factura y búsqueda. En un PowerPoint parece orden. En el marketplace **miente**, porque cada contexto necesita invariantes distintas sobre “la misma” cosa.

| Contexto | Cómo se llama | Qué le importa | Qué ignora |
|----------|---------------|----------------|------------|
| Catálogo | `Listing` | Visibilidad, precio de lista, medios, vendedor | Reserva de almacén, tracking |
| Checkout | `OrderLine` | Precio aceptado, cantidad, snapshot | SEO, facetas de búsqueda |
| Inventario (ERP) | Material / SKU de almacén | Existencias, lote, centro | Título comercial, fotos |
| Búsqueda | Documento indexado | Texto, facetas, ranking | Intentos de cobro |
| Envíos | Bulto / `Shipment` | Dirección, peso, transportista | Descripción larga del anuncio |
| Pagos | `PaymentAttempt` | Importe, moneda, clave de idempotencia | Stock |

El canónico `Product` acaba con cuarenta columnas nullable: `warehouse_bin`, `seo_slug`, `captured_amount`, `tracking_code`. Cada contexto lee un subconjunto y escribe “su” parte. Eso es dos escritores disfrazados de modelo único.

### Traducción frente a copia

Hay dos formas honestas de cruzar contextos:

**Traducción.** Un adaptador convierte el lenguaje ajeno al propio. La ACL del [Capítulo 6](capitulo_06.md) traduce el material SAP a `availableForSale` para el marketplace. Checkout no guarda el código de centro logístico. La traducción vive en el borde; el modelo interno permanece pequeño.

**Copia (proyección o snapshot).** Un consumidor guarda una vista reducida para leer sin llamar al dueño en cada petición. `stock_snapshots` es copia. El documento del índice de búsqueda es copia. El `title_snapshot` de la línea de pedido es copia histórica. La copia **declara** su dueño de origen y su frescura. No se presenta como registro.

Traducir no es copiar el ERP entero a PostgreSQL “para ir más rápido”. Copiar no es autorizar al proyector a escribir de vuelta en `listings`. El ERP pasa por la ACL y deja `stock_snapshots`; `Listing` alimenta el documento de búsqueda y el snapshot de `OrderLine`. Cada copia declara origen y frescura.

### Por qué un esquema único Product miente

Tres mentiras concretas:

1. **Identidad.** El vendedor publica un `Listing`. El ERP conoce un material. A veces hay N anuncios por material (packs, outlets). Un `product_id` único obliga a unificar lo que el negocio distingue.
2. **Tiempo.** El precio del anuncio cambia. El precio de la línea de pedido no. Un `Product.price` compartido reescribe la historia o congela el catálogo.
3. **Ciclo de vida.** Un anuncio se oculta. Un pedido pagado sigue existiendo. Un envío puede reexpedirse. Un solo estado `Product.status` no cubre las tres máquinas.

Vernon insiste en **bounded contexts** con modelos distintos y traducción en el límite. Fowler describe el *Published Language* y la *Anti-Corruption Layer* para no compartir el modelo interno. En este cuaderno hace falta **no compartir tablas**.

### Contrato publicado, no fila compartida

El evento `ListingPublished` del Capítulo 5 y la API `getPurchasable` del Capítulo 4 son **lenguaje publicado**. Llevan lo mínimo: `listingId`, `sellerId`, `price`, `title`, `isAvailable`. No llevan `listing_media` ni el JSON interno de moderación. El proyector de búsqueda consume ese lenguaje y construye su documento. Si mañana catálogo parte `price` en `list_price` y `promo_price`, el contrato publicado versiona; el índice se rellena de nuevo. El modelo interno de catálogo puede cambiar sin un ALTER en cinco servicios.

```yaml
# Lenguaje publicado (extracto): no es la fila SQL
type: ListingPublished
version: 1
data:
  listingId: "l-2044"
  sellerId: "s-9"
  title: "Auriculares inalambricos"
  price:
    cents: 4590
    currency: "EUR"
  isAvailable: true
```

### Cuándo un canónico sí sirve

Un DTO versionado de borde puede existir si nadie lo persiste como esquema interno. El OpenAPI de Vendor API (Capítulo 6) es ese canónico estrecho: catálogo traduce a `Listing`; el ERP ve la ACL. El error es persistir el canónico y hacer que todos los módulos lo escriban.

### Informes y el almacén analítico

“Ventas por categoría y stock” cruza contextos. No se resuelve con un JOIN en la API pública. Va a un modelo de lectura analítico, con retraso declarado. Si el informe y el checkout discrepan en un euro, manda el checkout. El analítico no es segundo escritor.

## 4. Migraciones compatibles: expand/contract

Un esquema vivo cambia. El marketplace no puede parar la tienda para un `ALTER` que bloquee `listings` en hora punta. Los lectores —BFF, proyector de búsqueda, réplica, checkout— deben seguir funcionando mientras el dueño evoluciona. La táctica es **expand/contract** (también llamada *parallel change*): primero amplías, luego migras el uso, luego retiras lo viejo.

Fowler y Sadalage tratan el esquema como código que se despliega en pasos compatibles. Kleppmann insiste en que lectores y escritores de versiones distintas coexisten durante un rolling update. El [Capítulo 8](capitulo_08.md) desplegará pods nuevos junto a viejos; si la migración exige que todos vean la columna nueva el mismo segundo, el rolling update rompe la tienda.

### Las tres fases

| Fase | Qué haces | Qué debe seguir funcionando |
|------|-----------|-----------------------------|
| **Expand** | Añades columna, tabla o índice nuevos; escribes en ambos sitios si hace falta | Lectores viejos y nuevos |
| **Migrate** | Backfill, doble lectura o conmutación de código | Tráfico real; métricas de huecos |
| **Contract** | Dejas de escribir lo viejo; retiras columna o código | Solo lectores ya actualizados |

Nunca empieces por `DROP COLUMN` ni por `RENAME` en un solo paso. Un rename es un contract y un expand a la vez: los lectores viejos buscan el nombre antiguo y fallan.

### Columnas nuevas: nullable o con default seguro

Una columna nueva **NOT NULL sin default** en una tabla grande bloquea o reescribe, y los INSERT viejos fallan. El camino habitual:

1. Añadir la columna **nullable** (o con default que no mienta).
2. Desplegar código que **escribe** la columna nueva y sigue leyendo la vieja si la nueva es null.
3. Backfill por lotes.
4. Cuando no quedan nulls, endurecer constraints si el negocio lo exige.
5. Retirar la columna vieja en un release posterior.

```sql
-- Expand: el listing sigue sirviendo price_cents; aparece promo_price_cents
ALTER TABLE catalog.listings
  ADD COLUMN promo_price_cents integer NULL;

-- El escritor nuevo rellena ambos mientras dure la transicion
UPDATE catalog.listings
SET promo_price_cents = price_cents
WHERE promo_price_cents IS NULL
  AND listing_id = $1;  -- en produccion: backfill por lotes, no un UPDATE masivo ciego

-- Lectura tolerante (conceptual): si no hay promo, usa lista
-- SELECT COALESCE(promo_price_cents, price_cents) AS charge_base ...
```

`promo_price_cents` nullable no significa “el precio es opcional”. Significa “esta fila aún no se ha migrado”. El código de checkout, durante la transición, usa `COALESCE`. Cuando el backfill termina y todos los escritores rellenan la columna, puedes pasar a NOT NULL en una ventana medida.

### No romper lectores

Lectores que debes listar **antes** del ALTER:

- API de catálogo y BFF.
- Proyector del índice de búsqueda.
- Relleno de Redis (ADR-012).
- Checkout, si aún lee algún campo de catálogo por vista.
- Réplica de lectura (el lag implica que el ALTER llega después).
- Jobs de informes.
- Restore: un backup viejo debe poder levantarse con el binario de recuperación documentado.

Un lector “roto” no siempre es un 500. A veces es un precio `null` pintado como 0 €. El contract test del Capítulo 6 aplica también a esquemas internos: el proyector falla el build si `price.cents` desaparece del evento `ListingPublished`.

<!-- figura: Expand/contract de un esquema -->
```mermaid
flowchart TD
  expand[Expand: columna nullable]
  dual[Escritura dual o COALESCE]
  backfill[Backfill por lotes]
  switchRead[Lectores usan columna nueva]
  contract[Contract: retirar columna vieja]
  expand --> dual
  dual --> backfill
  backfill --> switchRead
  switchRead --> contract
```

Cada flecha es un **release** distinto, o al menos un paso con bandera. Meter expand y contract en el mismo despliegue es el rename disfrazado.

### Ejemplo: partir `price_cents` en lista y promo

Contexto: producto quiere mostrar precio tachado. Hoy `listings.price_cents` es el único precio. Checkout cobra ese valor salvo cupón.

1. **Expand.** Añadir `list_price_cents` y `sale_price_cents` nullable. Seguir escribiendo `price_cents`.
2. **Código.** El publicador de anuncios escribe los tres. El BFF lee `COALESCE(sale_price_cents, price_cents)`. Redis guarda el DTO ya resuelto, no la fila cruda.
3. **Backfill.** `list_price_cents = price_cents`, `sale_price_cents = price_cents` donde no hay promo.
4. **Evento.** `ListingPublished` v2 añade `listPrice` y mantiene `price` como precio efectivo (compatibilidad, Cap. 6).
5. **Contract.** Cuando no quedan lectores de `price_cents`, dejar de escribirla y, semanas después, eliminarla.

Checkout **no** lee Redis para el cobro (ADR-012). Durante la migración, checkout obtiene el precio efectivo por la API de catálogo o por el snapshot de la línea. Si el BFF muestra promo y checkout cobra lista, el escenario de calidad de consistencia ha fallado, aunque el ALTER haya sido “nullable y bonito”.

### Índices, constraints y proceso de admin

`CREATE UNIQUE INDEX CONCURRENTLY` es expand; quitar el único viejo es contract. Si dos vendedores pudieran publicar el mismo `sku` en la ventana, el negocio acepta duplicados temporales o bloquea altas: eso va en la ADR. Las FK entre esquemas de distinto dueño se retiran después de dejar de depender del JOIN.

El Capítulo 8 trata las migraciones como proceso de administración. Diez pods no corren `ALTER` a la vez. Un Job aplica el expand; el orden es expand → código compatible → backfill → contract.

## 5. Caché, búsqueda e índices

Leer el registro en cada GET de listado no escala en rebajas. Por eso existen **cachés** e **índices**. Ninguno de los dos es sistema de registro. Si Redis se vacía, la tienda se pone lenta y sigue vendiendo. Si `listings` se corrompe, Redis e índice solo replican la corrupción más rápido.

### ADR-012: Redis, TTL 60 s

El [Capítulo 2](capitulo_02.md) registró **ADR-012**: caché de lectura en Redis para listados y búsquedas populares, TTL de 60 s, invalidación al publicar un cambio de precio. El checkout **no** lee esa caché para el precio final: consulta el registro (y stock al legacy con timeout).

El TTL es una **política de frescura**, no un número mágico de rendimiento. Sesenta segundos significa: aceptamos que una tarjeta muestre el precio anterior durante como máximo un minuto, más el tiempo de invalidación si el mensaje se pierde. Si el mensaje de invalidación se pierde, el TTL es la red de seguridad. Por eso un TTL de un día “porque el hit ratio era bajo” contradice la ADR aunque la latencia mejore.

| Clave (conceptual) | Contenido | TTL | Invalidación |
|--------------------|-----------|-----|--------------|
| `listing:l-2044` | DTO de ficha | 60 s | `ListingUpdated` |
| `search:q=auriculares:p=1` | Página de resultados | 60 s | TTL basta; invalidar por query es caro |
| `stockbadge:l-2044` | “pocas unidades” desde snapshot | 30–60 s | Actualización del adaptador |
| Precio de cobro | No vive en Redis | — | Checkout lee registro |

```typescript
async function getListingCard(listingId: string, cache: Redis, catalog: CatalogStore) {
  const cached = await cache.get(`listing:${listingId}`);
  if (cached) return JSON.parse(cached) as ListingCard;

  const row = await catalog.getPublished(listingId);
  if (!row) return null;

  const card = toCard(row); // DTO de lectura, no la fila ORM
  await cache.set(`listing:${listingId}`, JSON.stringify(card), { ttlSeconds: 60 });
  return card;
}
```

Si Redis no responde, el BFF **degrada** a PostgreSQL (consecuencia ya escrita en ADR-012). El Circuit Breaker del Capítulo 1 aplica al cliente Redis igual que a la pasarela: no dejes que un timeout de 5 s en caché tumbe el p95 del listado.

### Qué no cachear

No cachees el resultado de `placeOrder`, el estado `Pagado` / `Rechazado`, la reserva del último artículo, tokens de pasarela ni respuestas de soporte con datos personales en una caché compartida (Capítulo 12). El [Capítulo 9](capitulo_09.md) repetirá la idea en el CDN: una ficha puede vivir 60 s; “unidades disponibles = 1” no.

### El índice de búsqueda es una proyección

La búsqueda por texto, facetas y ranking no se hace con `LIKE '%auriculares%'` sobre `listings` en hora punta. Un motor de índice (OpenSearch, Elasticsearch, o el `tsvector` de PostgreSQL si el volumen lo permite) guarda **documentos** derivados.

Reglas:

1. El proyector es el único escritor del índice.
2. El documento se reconstruye desde `listings` + snapshots necesarios.
3. Un reindex completo es una operación normal, no un incidente.
4. Checkout no consulta el índice para decidir el precio.
5. Si el índice va atrasado, la ficha por `listingId` sigue saliendo del registro o de Redis.

<!-- figura: El índice de búsqueda como proyección -->
```mermaid
flowchart LR
  listings[(listings)]
  outbox[Outbox catalogo]
  proyector[Proyector busqueda]
  indice[(Indice)]
  redis[(Redis TTL 60 s)]
  bff[BFF listados]
  checkout[Checkout]
  listings --> outbox
  outbox --> proyector
  proyector --> indice
  listings --> redis
  bff --> redis
  bff --> indice
  checkout --> listings
```

El outbox del Capítulo 5 evita la doble escritura “guardo el listing y actualizo el índice en la misma petición, salvo que el proceso muera”. El proyector consume `ListingPublished` / `ListingUpdated` con **inbox** (sección 7) y escribe el documento. Si el índice se pierde, replay o reindex desde el registro.

### PostgreSQL también indexa

Antes de un motor aparte, los índices B-tree y GIN del propio PostgreSQL cubren “pedidos de este comprador” y búsqueda simple. Un índice es una proyección **dentro** del mismo store: acelera lecturas, no cambia el dueño. Crear índices en el primario durante el pico bloquea; `CONCURRENTLY` y ventanas importan. La réplica de lectura puede servir consultas de soporte; el cobro sigue en el primario.

### Frescura observable

TTL sin métrica es un deseo. Mide hit ratio de Redis (ADR-012 pide revisión si baja de 70 % tras campaña), edad máxima de clave, lag del proyector y una muestra de precios índice frente a `listings`. El Capítulo 13 instrumentará esto. Cada proyección del mapa tiene dueño de origen y retraso máximo aceptable.

> **Detén y diseña.** Un vendedor cambia el precio de 45,90 € a 39,90 €. Lista, en orden, qué ocurre en `listings`, outbox, Redis, índice y checkout. Marca el instante a partir del cual un comprador puede pagar 39,90 € y el instante a partir del cual la tarjeta **debe** mostrar 39,90 €. Si ambos instantes son “inmediato en todos los stores”, tu diseño ignora PACELC.

### Invalidación y estampida

Cuando caduca una clave caliente, mil peticiones pueden ir a PostgreSQL a la vez. Tácticas: TTL con jitter, *single flight* (una sola reconstrucción), o servir la copia caducada unos segundos mientras se refresca. Elige una y escríbela.

La invalidación por evento (`DEL listing:l-2044`) reduce la ventana de 60 s, pero no la elimina: el evento puede ir atrasado. Por eso ADR-012 combina **TTL e invalidación**. Solo TTL deja más retraso. Solo invalidación deja la clave eterna si el mensaje se pierde.

## 6. Réplicas, backups y RPO/RTO ligero

Una **réplica** copia el registro para leer o para failover. Un **backup** es una copia en el tiempo para recuperar. Mezclar ambos conceptos produce frases peligrosas: “tenemos réplica, no hace falta backup”. La réplica replica también el `DELETE` accidental y el `UPDATE` corrupto. El backup, si está ensayado, te devuelve a un instante anterior.

Este capítulo no es un plan de DR completo. Sí exige números ligeros y un **ensayo de restore**. El pilar de fiabilidad de AWS Well-Architected trata backups y recuperación como diseño, no como script olvidado. La replicación lógica de PostgreSQL publica cambios de tabla hacia un suscriptor: útil para proyecciones y migraciones; no sustituye el backup ni el archivado de WAL para *point-in-time recovery*.

### Réplica de lectura

| Uso | ¿Réplica de lectura? | Motivo |
|-----|----------------------|--------|
| Listado de catálogo | A veces, si Redis no basta | Acepta lag de segundos |
| Búsqueda | El índice ya es proyección | No hace falta leer `listings` en cada query |
| Checkout al cobrar | No | El lag puede mostrar un pedido inexistente o un precio viejo |
| Panel de soporte | Sí, con aviso de retraso | Consultas pesadas fuera del primario |
| Conciliación de pagos | Cuidado | Un lag de minutos puede “perder” un attempt recién escrito |

PACELC (Capítulo 5): sin partición, la réplica elige **latencia** (y descarga del primario) a cambio de **consistencia** de lectura. El cobro elige consistencia.

La replicación **física** (streaming) copia el clúster entero. La replicación **lógica** publica cambios de tablas elegidas. En el marketplace, la lógica encaja si un proyector o un Postgres de informes quiere solo `listings` y `orders`, sin el esquema interno de moderación. Sigue siendo una copia: el dueño de escritura no cambia. Un consumidor lógico que escribe de vuelta en el primario es un segundo escritor.

### Backups: qué, cada cuánto, dónde

Por cada store de registro:

| Store | Backup | Notas |
|-------|--------|-------|
| PostgreSQL pedidos + pagos | Continuo (WAL) + snapshots | RPO bajo: hay dinero |
| PostgreSQL catálogo | Continuo o snapshots frecuentes | Reconstruir anuncios desde vendedores es caro pero posible a medias |
| PostgreSQL envíos | Snapshots | Retraso tolerable mayor que en cobro |
| Redis | Opcional | Se reconstruye desde `listings`; no es el restore crítico |
| Índice de búsqueda | Opcional | Reindex desde registro |
| `stock_snapshots` | No prioritario | Se reconstruye desde el ERP |
| ERP | Responsabilidad del dueño legado | El marketplace no restaura el maestro |
| Object storage de medios | Versionado / replicación del bucket | El `listing_id` sin binario es ficha rota |

Redis y el índice **pueden** respaldarse para acortar el tiempo de reconstrucción. No entran en la misma frase que “RPO de pedidos = 1 minuto”.

### RPO y RTO, sin teatro

- **RPO** (*Recovery Point Objective*): cuánto dato, medido en tiempo, aceptas perder. RPO de 5 minutos en `orders` significa que un desastre puede borrar hasta 5 minutos de pedidos confirmados.
- **RTO** (*Recovery Time Objective*): cuánto tiempo aceptas estar sin el servicio de ese store. RTO de 1 hora en checkout es una decisión de negocio, no un deseo de operaciones.

| Store | RPO orientativo | RTO orientativo | Comentario |
|-------|-----------------|-----------------|------------|
| `orders` + `payment_attempts` | <= 1–5 min | <= 1 h | Deben volver **juntos** (sección 8) |
| `listings` | <= 15 min | <= 2 h | La tienda puede degradar búsqueda |
| `shipments` | <= 15 min | <= 4 h | El pedido pagado ya existe |
| Redis / índice | N/A (reconstrucción) | Minutos a horas | Tras restore del registro |
| ERP | Lo define el legado | Lo define el legado | Contrato y degradación (Cap. 5) |

Estos números son de ejemplo para el laboratorio. Los tuyos salen de un escenario de calidad y de lo que operaciones puede ensayar. Un RPO de cero exige réplica síncrona. Aquí basta con **escribir el número** y el TTL o la frescura asociada; el Capítulo 10 medirá latencia, no este mapa.

### Ensayo de restore

Un backup no ensayado es una hipótesis. El ensayo mínimo:

1. Restaurar el snapshot + WAL a un entorno aislado, no encima de producción.
2. Arrancar el binario de checkout/pagos contra esa base.
3. Comprobar un pedido pagado conocido: existe, el `payment_attempt` cuadra, el outbox no reenvía cobros.
4. Medir el tiempo real (eso es tu RTO observado).
5. Anotar el punto temporal alcanzado (eso es tu RPO observado).
6. Reconstruir Redis e índice desde el registro restaurado.
7. Borrar el entorno de ensayo.

```sql
-- Tras restore: comprobacion conceptual, no un script de produccion
SELECT o.order_id, o.status, p.attempt_id, p.status AS pay_status
FROM checkout.orders o
LEFT JOIN payments.payment_attempts p ON p.order_id = o.order_id
WHERE o.order_id = '8891';
-- Esperado: Pagado + attempt capturado. Si el attempt falta, la unidad de restore estaba mal cortada.
```

Si `orders` se restauró al minuto T y `payment_attempts` al minuto T−20, aparecen pedidos pagados sin intento o intentos sin pedido. Por eso la sección 8 habla de **qué se restaura junto**.

### Fallos que el backup no cubre solo

Corrupción lógica detectada tarde exige retención de varios días, no solo el último snapshot. Un listing borrado se recupera del backup; Redis y el índice hay que invalidar. La pérdida de región queda fuera de este capítulo. Si se pierde el secreto de cifrado del backup, la copia es un ladrillo (Capítulo 12).

La replicación lógica de PostgreSQL ayuda a migrar de versión o a alimentar informes: publicación en el origen, suscripción en el destino. Durante un expand/contract grande puedes hacer dual-run. El destino no se declara segundo primario de escritura.

## 7. Proyecciones y consistencia de lectura

Una **proyección** es un modelo de lectura derivado de hechos o del registro. El índice de búsqueda, la vista “mis pedidos”, el badge de stock y Redis son proyecciones o cachés. El [Capítulo 5](capitulo_05.md) introdujo consistencia eventual, CAP y PACELC. Aquí el foco es **la lectura después de persistir**.

### PACELC: listado frente a cobro

Sin partición de red (el caso habitual):

| Lectura | Elección | Qué ve el comprador |
|---------|----------|---------------------|
| Listado / búsqueda | Latencia (L) | Precio de hasta 60 s; resultados casi al día |
| Ficha por id desde Redis | Latencia (L) | Igual; miss va al registro |
| Checkout: precio y pedido | Consistencia (C) | El importe cobrado es el del registro / snapshot de línea |
| “Mis pedidos” justo tras pagar | C percibida o retraso corto | Si lees réplica, puedes no ver el pedido: lee primario o espera |
| Tracking de envío | Latencia (L) | El manifiesto tarda; el pedido ya está pagado |

El error de producto es usar la misma política para la home y para el botón Pagar. ADR-012 ya lo separó. Este capítulo lo extiende a réplicas e índice: **ninguna proyección entra en el camino de captura del cobro**.

### Lectura de la propia escritura

El comprador paga y abre “Mis pedidos”. Si esa pantalla lee una réplica con 3 s de lag, el pedido “no existe”. Tácticas: leer el primario para el autor durante una ventana corta; devolver el pedido en la respuesta de `placeOrder`; o esperar a que la proyección alcance un token de versión. Elige una. “Ya aparecerá” sin mensaje es un ticket de soporte.

### Inbox del consumidor

El outbox garantiza que el hecho salió con el estado. El consumidor aún puede recibir el mismo `ListingUpdated` dos veces (entrega al menos una vez, Cap. 5). El **inbox** (o tabla de procesados) registra la clave de idempotencia **antes** o **en la misma transacción** que el efecto local.

```sql
-- Inbox del proyector de busqueda
CREATE TABLE search.inbox (
  idempotency_key text NOT NULL,
  consumer        text NOT NULL,
  processed_at    timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (idempotency_key, consumer)
);

-- En la misma transaccion: marcar inbox y upsert del documento
BEGIN;
INSERT INTO search.inbox (idempotency_key, consumer)
VALUES ('listing_l-2044_v17', 'search-projector')
ON CONFLICT DO NOTHING;
-- si insertó 0 filas, ya estaba procesado: ROLLBACK o salir
INSERT INTO search.documents (listing_id, body, price_cents, version)
VALUES ('l-2044', '...', 3990, 17)
ON CONFLICT (listing_id) DO UPDATE
  SET body = EXCLUDED.body,
      price_cents = EXCLUDED.price_cents,
      version = EXCLUDED.version
  WHERE search.documents.version < EXCLUDED.version;
COMMIT;
```

La condición `version < EXCLUDED.version` evita que un evento atrasado pise uno más nuevo. El reloj de pared no arbitra (Capítulo 5): la **versión del dueño** sí.

```typescript
async function onListingUpdated(evt: ListingUpdated, db: SearchDb) {
  await db.transaction(async (tx) => {
    const inserted = await tx.inbox.tryInsert(evt.idempotencyKey, "search-projector");
    if (!inserted) return;
    await tx.documents.upsertIfNewer(evt.listingId, evt.version, evt.payload);
  });
}
```

Envíos usa la misma idea con unique `order_id` en `shipments` (Capítulo 5). El inbox es el patrón general cuando el efecto no tiene unique natural.

### Proyección “mis pedidos”

Soporte y la cuenta del comprador filtran por email, estado y fecha. Puedes consultar `orders` en primario o réplica, o mantener `account.order_cards` alimentada por `OrderPaid` y `ShipmentDispatched`. La segunda es una proyección: retraso de segundos, inbox, reindex. Si hay disputa, el importe cobrado se confirma contra `orders` + `payment_attempts`.

### Consistencia y UI

Si la búsqueda muestra un anuncio oculto durante 20 s, la ficha por id debe poder decir “no disponible” desde el registro. Si el listado muestra stock “disponible” y el checkout rechaza la reserva, el mensaje al comprador es parte del diseño (Capítulo 5: no vender de más). La proyección no tiene la última palabra sobre invariantes de dinero y stock.

### Relación con el outbox

Sin outbox, el proyector a veces ve el listing nuevo y a veces no. Con outbox, el proyector ve el hecho **si** el listing se confirmó. El inbox cierra el otro extremo: el hecho puede llegar dos veces. Persistencia completa del flujo de lectura = registro del dueño + outbox + transporte + inbox + proyección + TTL si hay caché delante.

<!-- figura: Outbox del catálogo hacia el proyector -->
```mermaid
sequenceDiagram
  autonumber
  participant Cat as Catalogo
  participant Db as listings y outbox
  participant Bus as Bus o log
  participant Proy as Proyector
  participant Idx as Indice
  participant Cache as Redis
  Cat->>Db: update listing y outbox
  Db->>Bus: ListingUpdated
  Bus->>Proy: entrega al menos una vez
  Proy->>Proy: inbox tryInsert
  Proy->>Idx: upsert si version nueva
  Proy->>Cache: DEL listing id
```

Redis se invalida; el siguiente GET reconstruye con TTL 60 s. El checkout, en paralelo, no mira Redis.

## 8. Mapa de datos del marketplace

El mapa de datos es el artefacto que une las secciones anteriores. No es un diagrama entidad-relación de 80 tablas. Es una página: stores, dueños, frescura, backups y unidades de restore.

![Figura 7.1 — Duenos de escritura, almacenes de registro, proyecciones, maestro legado y unidades de restore del marketplace.](imagenes/fig14_mapa_datos.svg)

### Inventario mínimo

| Store | Dueño | Registro | Frescura / TTL | Backup | Se reconstruye desde |
|-------|-------|----------|----------------|--------|----------------------|
| `listings` | Catálogo | Sí | Inmediata en primario | Sí | Vendedores, a medias |
| Redis listados | Catálogo | No | TTL 60 s | Opcional | `listings` |
| Índice búsqueda | Proyector | No | Lag de proyector | Opcional | `listings` + eventos |
| `orders` | Checkout | Sí | Primario | Sí, con pagos | No se inventa |
| `payment_attempts` | Pagos | Sí | Primario | Sí, con pedidos | Pasarela, conciliación parcial |
| `stock_snapshots` | Adaptador | No | Minutos | No | ERP |
| ERP existencias | Legado | Sí (externo) | Contrato SOAP/API | Dueño legado | — |
| `shipments` | Envíos | Sí | Primario | Sí | Eventos + pedidos, a medias |
| Medios | Catálogo | Sí (binario) | CDN aparte | Versionado | Re-subida del vendedor |

### Qué se restaura junto

Una **unidad de restore** es un conjunto de stores que deben volver al **mismo corte temporal** para que el negocio tenga sentido.

| Unidad | Stores | Por qué juntos |
|--------|--------|----------------|
| Dinero y pedido | `orders`, `order_lines`, `payment_attempts`, outbox de checkout y pagos | Un pagado sin attempt, o un attempt sin pedido, es un incidente de conciliación |
| Anuncio | `listings`, `listing_media` (punteros), outbox de catálogo | Ficha sin evento deja el índice congelado |
| Envío | `shipments` + referencia a `order_id` | Tras restore de pedidos, reanudar workers; no hace falta el mismo segundo que el cobro si el RPO de envíos es mayor |
| Proyecciones | Redis, índice, `stock_snapshots` | **Después** del registro; no se restauran “en lugar de” |

El ERP **no** entra en la unidad de restore del marketplace. Si el legado pierde datos, es incidente del dueño legado; el adaptador degrada según la ADR de partición del Capítulo 5.

### Orden de recuperación (ensayo)

Restaura la unidad dinero+pedido al punto T y verifica pedido y attempt. Restaura catálogo (otro T si el RPO lo permite). Reanuda outboxes sin recobrar; el inbox cubre duplicados. Reindexa, calienta Redis, refresca `stock_snapshots` desde el ERP y reanuda envíos. Publicar el outbox restaurado sin inbox duplica manifiestos y correos: el restore es de datos y de mensajería.

### Puente al Capítulo 8: volumen persistente frente a base gestionada

El mapa dice **qué** persistir y **quién** escribe. El Capítulo 8 dirá **dónde corre**. Dos opciones habituales:

| Opción | Qué operas tú | Encaje |
|--------|----------------|--------|
| PostgreSQL en volumen persistente del clúster | Disco, failover, backups, parches, réplicas | Laboratorio o equipo con DBA de plataforma fuerte |
| Base gestionada multi-AZ | Esquema, roles, migraciones, ensayos de restore | Marketplace en producción: el Cap. 8 ya dibuja PostgreSQL como *backing service* |

Un volumen persistente no convierte Redis en registro. Una base gestionada no te exime del ensayo de restore: el proveedor guarda copias; **tú** compruebas que el binario y el corte temporal sirven. El mapa de datos viaja igual a las dos opciones. Lo que cambia es el RTO alcanzable y quién ejecuta el failover.

No metas el ERP en un StatefulSet “para unificar”. El legado maestro sigue fuera (Capítulo 14).

### Puente al Capítulo 14: legado maestro

`stock_snapshots` existe porque el ERP es maestro y es lento o frágil. Hasta que el Capítulo 14 evalúe otro dueño: no restaures el ERP desde dumps del marketplace; checkout no escribe existencias fuera del contrato de reserva; el snapshot no se promociona a registro “porque el SOAP falló el viernes”. El strangler podrá mover **lecturas** de stock; las **reservas** siguen el contrato del maestro. El mapa muestra esa asimetría.

### Gobierno ligero del mapa

El mapa vive junto a las ADR (Capítulo 2). Cambia si aparece un store, si se extrae pagos, si se revisa el TTL de ADR-012 o si un ensayo de restore obliga a mover el RPO. Un test de arquitectura puede fallar si un módulo importa el adaptador SQL de otro; el mapa explica esa regla a quien no lee el CI.

### Anti-patrones que el mapa debe hacer visibles

Una caja “BD marketplace” sin dueños, Redis como cilindro de registro, el índice escribiendo en `listings`, un dump nocturno como único backup de `orders`, un JOIN de checkout al ERP, o un restore de pedidos sin `payment_attempts`. Si tu dibujo permite cualquiera de esas lecturas, corrígelo antes del laboratorio.

## 9. Errores frecuentes en el marketplace

El mapa de datos se invalida cuando un atajo de implementación pisa dueños, frescura o restore. El síntoma rara vez es “PostgreSQL caído”: es un precio distinto en la tarjeta y en el cobro, un pedido pagado que “Mis pedidos” no muestra, o un restore que deja el dinero a medias. Esta sección traduce esos incidentes a causa y corrección, con el marketplace B2C como escenario.

| Error | Síntoma | Causa | Corrección |
|-------|---------|-------|------------|
| Dos escritores en `listings` | El BFF muestra 39,90 EUR y checkout cobra 45,90 EUR | Catálogo y un importador CSV mutan la misma tabla | Un dueño de escritura; el importador publica un comando al catálogo |
| Cobro desde Redis | Se vende un SKU oculto o a precio viejo durante el TTL | Checkout lee la caché de listados “porque es más rápida” | Redis es proyección con TTL 60 s; el cobro lee registro o reserva en el maestro |
| `RENAME` de columna en un deploy | El BFF viejo rompe; el índice deja de indexar precio | Expand y contract ocurren en el mismo release | Expand nullable, lectura tolerante, backfill, contract en un release posterior |
| Dump nocturno como único backup | Tras un fallo a las 18:00 se pierden los cobros del día | RPO implícito “hasta ayer”; no hay WAL ni ensayo | Backup continuo de la unidad dinero+pedido; RPO escrito y restore ensayado |
| JOIN de checkout a `listings` | Un cambio de esquema de catálogo tumba el pago | El pedido no guarda snapshot de línea; acopla dos dueños | `listing_id` opaco más precio y título en `order_lines` |
| Restore de `orders` sin pagos | Pedidos pagados sin `payment_attempts`, o al revés | La unidad de restore se dibujó como “la tabla de pedidos” | Restaurar juntos `orders`, líneas, attempts y outboxes del mismo corte |

<!-- figura: Error: JOIN de checkout a listings -->
```mermaid
flowchart TB
  catalogo[Catalogo]
  listings[(listings registro)]
  redis[(Redis listados)]
  checkout[Checkout]
  orders[(orders y payments)]
  importer[Importador CSV]
  catalogo --> listings
  listings --> redis
  checkout --> orders
  checkout -->|lee registro no Redis| listings
  importer -.->|segundo escritor| listings
```

La flecha punteada es el segundo escritor que el mapa debe hacer visible. Checkout puede leer el precio efectivo por API o snapshot; no cobra desde Redis ni acepta un CSV que pise `listings`.

> **Detén y diseña.** Elige `listings` o la unidad `orders` + `payment_attempts`. Escribe quién escribe, qué copia puede ir atrasada y qué se restaura junto. Si tu respuesta admite que soporte “arregle” un precio en SQL o que Redis sea la fuente del cobro, corrige el mapa antes de seguir.

### Precio distinto en la tarjeta y en el cobro

Un vendedor lanza una promo: el SKU `sku-2044` pasa de 45,90 EUR a 39,90 EUR a las 10:00. Catálogo actualiza `listings` y escribe el outbox. El proyector tarda 8 s en el índice; Redis conserva 45,90 EUR hasta el TTL o la invalidación. Una compradora ve 39,90 EUR en búsqueda, abre la ficha y paga. Si checkout lee Redis “para no pegarle al primario”, puede cobrar 45,90 EUR. Si un job de marketing reescribió el CSV a las 10:01 con el precio viejo, el dueño de `listings` ya no es único y ninguna caché puede razonar.

El diseño separa tres relojes. El registro de catálogo cambia en la transacción del vendedor. Redis y el índice convergen con retraso declarado (ADR-012: TTL 60 s). El cobro usa el precio que checkout obtiene del dueño o un snapshot tomado al reservar, no la tarjeta cacheada. La UI puede mostrar “precio actualizado” si la ficha por id, leída del registro, discrepa del listado. PACELC: el listado elige latencia; el dinero elige consistencia.

El laboratorio debe anotar esa asimetría. Un TTL de 24 h “para mejorar el hit ratio” convierte un incidente de minutos en un día de cobros discutidos. Subir el TTL es una ADR, no un *tuning* silencioso.

### Pedido pagado que “Mis pedidos” no muestra

Tras `placeOrder`, la compradora abre la cuenta. El BFF lee una réplica de `orders` con 2 s de lag. La pantalla dice “aún no hay pedidos” aunque el cobro ya salió. Soporte, mirando la misma réplica, abre un ticket de “pago fantasma”. El síntoma no es pérdida de datos: es consistencia de lectura mal asignada.

La táctica de *read-your-writes* envía al primario las lecturas de la autora durante una ventana corta tras la escritura (por ejemplo 5 s), o usa el `orderId` que devolvió el POST para consultar el primario. El listado histórico de soporte puede seguir en réplica, con aviso de frescura. “Mis pedidos” alimentado por proyección (`OrderPaid`) acepta segundos de retraso **si** la pantalla de confirmación lee el pedido recién creado por id. Mezclar las dos lecturas sin política produce el ticket.

El restore agrava el mismo error si solo se recupera `orders`. Un pedido `paid` sin `payment_attempts` impide conciliar con la pasarela. La unidad dinero+pedido vuelve al mismo corte; Redis, índice y `stock_snapshots` se reconstruyen después. El ERP no entra en esa unidad: el legado tiene su propio dueño y su propio RPO.

### Migración de precio que tumba a tres lectores

Producto pide `sale_price_cents` para no pisar el precio de lista. Un despliegue hace `RENAME price_cents TO list_price_cents` y añade la columna de promo. El BFF antiguo sigue pidiendo `price_cents`. El proyector de búsqueda falla el *upsert*. Checkout, que copiaba `price_cents` al snapshot de línea, guarda nulos. El incidente parece “tres bugs”; es una migración incompatible.

Expand/contract deja convivir lectores. Primero se añade `sale_price_cents` nullable y, si hace falta, `list_price_cents` como copia. Los lectores nuevos usan `COALESCE(sale_price_cents, price_cents)`. El backfill corre por lotes. El evento `ListingPublished` publica el precio efectivo para índice y Redis. Cuando todos los lectores conocidos dejaron de usar el nombre viejo, un release posterior retira la columna. El *contract* prematuro es el error; el expand sin dueño de backfill también: la columna nueva queda a medias y el COALESCE miente.

El mapa de datos nombra a esos lectores: BFF, proyector, checkout (snapshot) y cualquier informe de soporte. Una migración sin esa lista no está lista para el laboratorio.

## Resumen del capítulo

1. Los datos son decisión arquitectónica: dueño, frescura, restore y reconstrucción; el ORM es un adaptador.
2. Cada store de registro tiene **un dueño de escritura**; `listings`, `orders`, `payment_attempts`, `stock_snapshots` y `shipments` no se comparten.
3. `stock_snapshots` es caché; el ERP sigue maestro de existencias (Capítulos 1, 4 y 14).
4. Un modelo canónico `Product` miente entre contextos; se **traduce** en el borde o se **copia** con frescura declarada.
5. Las migraciones compatibles siguen **expand/contract**; columnas nuevas nullable, lectores tolerantes, contract en un release posterior.
6. Redis (ADR-012, TTL 60 s) y el índice de búsqueda son proyecciones; el checkout no cobra desde la caché.
7. La réplica de lectura descarga al primario y acepta lag; no sustituye al backup.
8. RPO/RTO se escriben por store; un backup sin **ensayo de restore** no cuenta.
9. Las proyecciones usan outbox, **inbox** y versión del dueño; PACELC separa listado (L) y cobro (C).
10. El mapa de datos fija unidades de restore (pedidos con pagos), reconstruye caché e índice, y deja el legado fuera; el Capítulo 8 elegirá volumen o base gestionada.

## Preguntas de repaso

1. ¿Por qué “elegir PostgreSQL” no es todavía una arquitectura de datos para el marketplace?
2. Catálogo y un importador CSV escriben `listings`. ¿Qué regla del Capítulo 4 se rompe y qué incidente de precio puede aparecer?
3. ¿Por qué `stock_snapshots` tiene un escritor local y aun así no es sistema de registro?
4. Nombra tres contextos del marketplace y qué significa “producto” en cada uno. ¿Qué miente un `Product` único?
5. Quieres añadir `sale_price_cents`. ¿Por qué no haces `RENAME` de `price_cents` en el mismo despliegue?
6. ADR-012 pone TTL 60 s. ¿Qué ocurre si alguien lo sube a 24 h para mejorar el hit ratio, y por qué el checkout no lee Redis?
7. Tienes réplica síncrona y ningún backup ensayado. ¿Qué fallo de datos sigues sin cubrir?
8. Tras pagar, “Mis pedidos” lee una réplica y no muestra el pedido. ¿Qué táctica de *read-your-writes* aplicarías?
9. El proyector de búsqueda recibe dos veces `ListingUpdated` v17. ¿Qué hace el inbox y para qué sirve la versión del documento?
10. ¿Por qué `orders` y `payment_attempts` forman una unidad de restore, y por qué el ERP no entra en esa unidad?

## Laboratorio práctico: mapa de datos

**Objetivo:** inventariar los stores del marketplace B2C (o de un sistema equivalente), asignar dueños de escritura, declarar TTL y frescura, diseñar una migración compatible, ensayar el restore de un store y registrar una mini-ADR.

### Pasos

1. **Inventario de stores**  
   Lista cada almacén: PostgreSQL (o esquemas), Redis, índice, object storage, ERP u otro legado, colas si retienen hechos. Para cada uno: ¿registro, proyección, caché o backup?

2. **Dueño de escritura**  
   Tabla con store, dueño, lectores y un escritor ilegal que rechazarías en revisión. Incluye `listings`, `orders`, `payment_attempts`, `stock_snapshots` y `shipments`. Marca el ERP como maestro externo.

3. **TTL y frescura**  
   Para Redis, índice, réplica y `stock_snapshots`: retraso máximo aceptable, mecanismo (TTL, invalidación, lag) y qué lectura **no** usa esa copia (cobro, reserva).

4. **Migración de una columna**  
   Elige un cambio real (`sale_price_cents`, `promised_delivery_date` en `orders`, u otro). Escribe expand, backfill, lectura tolerante y contract. Nombra los lectores que no deben romperse.

5. **Backup y restore de un store**  
   Elige la unidad dinero+pedido o catálogo. Escribe RPO, RTO, retención y los pasos del ensayo (entorno aislado, pedido de prueba, tiempo medido). Di qué se reconstruye después (Redis, índice, snapshots).

6. **Mini-ADR**  
   Una decisión: por ejemplo “réplica de lectura para soporte, primario para checkout” o “índice OpenSearch como proyección”. Cinco campos del Capítulo 1, alternativa descartada, efecto en PACELC o en RPO.

### Criterios de autoevaluación

- [ ] Ningún store de registro tiene dos dueños de escritura.
- [ ] Redis y el índice están marcados como reconstruibles; el checkout no cobra desde ellos.
- [ ] `stock_snapshots` no aparece como maestro; el ERP no se restaura desde el marketplace.
- [ ] La migración no empieza por `DROP` ni por `RENAME` en un solo paso.
- [ ] Hay RPO/RTO escritos y un ensayo de restore, no solo “hay snapshots”.
- [ ] La unidad de restore de pedidos incluye `payment_attempts`.
- [ ] La mini-ADR nombra una alternativa descartada y un trade-off de frescura o de recuperación.

Entrega sugerida: `imagenes/lab07-mapa-datos.md` con la tabla de stores, un Mermaid de dueños (puedes partir de la figura 7.1), el SQL conceptual de la migración y la mini-ADR.

### Ejemplo A — Marketplace B2C (referencia)

**Inventario:** PostgreSQL con esquemas `catalog`, `checkout`, `payments`, `shipping`; Redis de listados; índice de búsqueda; bucket de medios; ERP de stock detrás de ACL; cola/log de eventos.

**Dueños:** catálogo → `listings`; checkout → `orders`; pagos → `payment_attempts`; adaptador → `stock_snapshots`; envíos → `shipments`. Checkout guarda `listing_id` opaco y snapshots de línea. Reserva de stock: contrato hacia el ERP, no UPDATE del snapshot.

**TTL / frescura:** Redis 60 s + invalidación (ADR-012); índice con lag objetivo menor que 10 s en horario normal; réplica de lectura para soporte con aviso “datos de hace unos segundos”; snapshot de stock refrescado cada 30–60 s y nunca usado como única prueba en `placeOrder`.

**Migración:** expand `sale_price_cents` nullable; BFF usa `COALESCE`; backfill por lotes; evento `ListingPublished` mantiene `price` efectivo; contract de `price_cents` en un release posterior.

**Restore:** RPO 5 min y RTO 1 h para la unidad `orders` + `payment_attempts` + outboxes. Ensayo mensual en cuenta aislada. Redis e índice se reconstruyen. El ERP no forma parte del restore.

**Mini-ADR:** *Contexto:* soporte lanza informes pesados y el primario de pedidos sube p95. *Decisión:* réplica de lectura solo para soporte y “mis pedidos” con *read-your-writes* al primario durante 5 s tras `placeOrder`. *Alternativa descartada:* leer siempre la réplica (el comprador no ve el pedido). *Consecuencias:* lag aceptado en soporte; checkout sigue en primario. *Estado:* aceptada.

### Ejemplo B — Banca minorista (mismos artefactos)

El dominio cambia; el mapa no. Un banco minorista tiene **cuentas**, **movimientos**, **scoring batch** y **caché de saldo**.

| Store | Dueño | Registro | Frescura | Restore |
|-------|-------|----------|----------|---------|
| `accounts` | Core de cuentas | Sí | Primario | Unidad con movimientos del mismo corte |
| `ledger_entries` | Core de movimientos | Sí | Primario; invariante de saldo | Junto con `accounts` |
| Scoring batch | Riesgos | Sí para la puntuación del día | Horas | Reejecutar el batch si el origen está |
| Caché de saldo | Canal digital | No | TTL corto (p. ej. 5–15 s) | Se reconstruye del core |
| Réplica de lectura | Core | No | Lag de segundos | No sustituye backup |

**Dueño de escritura:** solo el core inserta movimientos. El canal móvil **no** hace `UPDATE accounts SET balance`. El scoring **lee** y escribe su propio store de puntuaciones; no corrige el ledger.

**TTL / frescura:** la app puede mostrar saldo cacheado unos segundos; una transferencia **autoriza** contra el core. PACELC: consulta de saldo en home elige L; cargo en cuenta elige C.

**Migración:** añadir `accounts.iban_normalized` nullable; backfill; lecturas con COALESCE; contract del campo viejo cuando los extractos ya lo usan.

**Restore:** RPO de minutos en ledger; ensayo que comprueba que la suma de movimientos cuadra con el saldo de una cuenta de prueba. La caché de saldo se invalida entera tras el restore.

**Mini-ADR:** *Decisión:* caché de saldo en el canal con TTL 10 s; autorización de transferencia sin caché. *Alternativa:* leer siempre el core (p95 de home inaceptable en pico de nómina). *Consecuencias:* el cliente puede ver un saldo de hace 10 s; no puede gastar de más por esa caché.

**Unidad de restore y frescura (extracto del banco):**

| Store | Dueño | ¿Registro? | Frescura máxima | Se restaura con | Prohibido |
|-------|-------|------------|-----------------|-----------------|-----------|
| `accounts` | Core de cuentas | Sí | Primario | `ledger_entries` del mismo corte | `UPDATE` de saldo desde el canal |
| `ledger_entries` | Core de movimientos | Sí | Primario | `accounts` | Borrar un apunte para “cuadrar” |
| Caché de saldo | Canal digital | No | TTL 10 s | Se invalida tras restore | Autorizar una transferencia |
| Scoring del día | Riesgos | Sí para la nota | Horas | Reejecutar batch si el origen está | Corregir el ledger |
| Réplica de extractos | Core | No | Lag de segundos | No sustituye backup | Usarla como RPO |

```yaml
# restore-ensayo-ledger.yaml (laboratorio)
unidad: dinero-cuenta
stores: [accounts, ledger_entries]
rpo: 5m
rto: 1h
pasos:
  - restaurar corte T en entorno aislado
  - elegir cuenta de prueba y sumar movimientos
  - exigir que la suma coincida con el saldo
  - invalidar cache de saldo entera
  - no promover la replica a registro
ensayo: mensual
```

El ensayo termina cuando la partida doble de una cuenta de prueba cuadra y la caché ya no muestra el saldo anterior al corte. Si el canal autorizara transferencias con el saldo cacheado, un restore o un TTL vencido podrían dejar gastar de más. La copia rápida informa; el registro decide.

Los artefactos son los mismos: inventario, dueño, frescura, expand/contract, restore ensayado, ADR. Cambia el invariante (partida doble frente a “no vender de más”).

### Ejemplo C — Anti-ejemplo: una sola BD “marketplace”

**Qué no entregar:** un diagrama con un cilindro “PostgreSQL marketplace”; todas las tablas con JOIN (`orders` JOIN `listings` JOIN `stock` JOIN `payments` JOIN `erp_mirror`); Redis ausente o dibujado como “la base rápida”; índice alimentado con un cron que hace `SELECT *`; dump nocturno como único backup; RPO “hasta ayer”; ningún dueño; el ERP copiado a una tabla `stock` que checkout actualiza; restore “levantar el dump en el mismo servidor”.

**Por qué falla:** dos escritores (API, cron, soporte); modelo canónico mentiroso; restore que pierde un día de cobros; caché inexistente o sin TTL; búsqueda que tumba el primario; legado degradado a espejo escribible.

**Cómo corregirlo:**

1. Partir esquemas y dueños como en el ejemplo A.
2. Sacar el espejo escribible del ERP; dejar ACL + `stock_snapshots` de solo lectura local.
3. Prohibir JOIN de checkout a `listings`; snapshots en `order_lines`.
4. Poner Redis con TTL 60 s e índice como proyección con outbox e inbox.
5. Sustituir el dump nocturno por backup continuo de la unidad dinero+pedido y un ensayo de restore.
6. Escribir RPO/RTO y la mini-ADR de réplica frente a primario.
7. Dejar el ERP fuera de la unidad de restore del marketplace.

Si el entregable cabe en “tenemos una base y un cron”, no has hecho el laboratorio.

## Glosario

| Término | Definición breve |
|---------|------------------|
| **Backup** | Copia en el tiempo de un store de registro, usada para recuperar; no es una réplica de consulta. |
| **Caché** | Copia de lectura con TTL o invalidación; se reconstruye desde el registro. |
| **Consistencia de lectura** | Garantía de qué versión ve un lector respecto a la última escritura. |
| **Dueño de escritura** | Único módulo o servicio autorizado a mutar un store de registro. |
| **Ensayo de restore** | Recuperación real en entorno aislado, con tiempo y punto medidos. |
| **Expand/contract** | Migración en fases: ampliar, convivir, retirar lo viejo. |
| **Inbox** | Registro de claves ya procesadas por un consumidor; cierra la entrega al menos una vez. |
| **Índice de búsqueda** | Proyección optimizada para consulta; no es sistema de registro. |
| **Lenguaje publicado** | Contrato estable (API o evento) entre contextos, distinto del modelo interno. |
| **PACELC** | Sin partición, dilema latencia frente a consistencia; con partición, disponibilidad frente a consistencia. |
| **Proyección** | Modelo de lectura derivado del registro o de eventos. |
| **Read-your-writes** | El autor de una escritura ve esa escritura en lecturas posteriores. |
| **Réplica de lectura** | Copia del registro, habitualmente atrasada, para descargar consultas. |
| **Replicación lógica** | En PostgreSQL, publicación de cambios de tablas hacia un suscriptor. |
| **RPO** | Tiempo máximo de datos que se acepta perder ante un desastre. |
| **RTO** | Tiempo máximo aceptable para recuperar un servicio o store. |
| **Single writer** | Regla de un solo dueño de escritura por dato de registro. |
| **Sistema de registro** | Store cuya versión gana en caso de discrepancia. |
| **Snapshot** | Copia puntual (línea de pedido, stock local) con propósito y frescura declarados. |
| **TTL** | Tiempo de vida de una entrada de caché; política de frescura. |
| **Unidad de restore** | Stores que deben recuperarse al mismo corte temporal. |
| **WAL** | Diario de transacciones de PostgreSQL; base del backup continuo y del PITR. |

## Lecturas recomendadas

- Martin Fowler — [Evolutionary Database Design](https://martinfowler.com/articles/evodb.html) y notas sobre *Polyglot Persistence* (esquema vivo, varios stores con roles distintos).
- Martin Kleppmann — *Designing Data-Intensive Applications* (replicación, particionado, transacciones, consistencia de lectura y sistemas derivados).
- Vaughn Vernon — *Implementing Domain-Driven Design* (bounded contexts, modelos distintos y traducción en el límite).
- PostgreSQL Global Development Group — [Logical Replication](https://www.postgresql.org/docs/current/logical-replication.html) (publicación y suscripción a alto nivel; no sustituye el backup).
- Amazon Web Services — [Well-Architected Framework, Reliability Pillar](https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/welcome.html) (backups, recuperación y prácticas de fiabilidad a alto nivel).

**Anterior:** [Capítulo 6](capitulo_06.md) — APIs, integración y ecosistemas

**Siguiente:** [Capítulo 8](capitulo_08.md) — Arquitectura cloud-native, contenedores y orquestación
