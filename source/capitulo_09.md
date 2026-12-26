---
chapter: 9
part: ia_calidad_seguridad
status: complete
---

# Cap. 9: DevSecOps, seguridad por diseño y cumplimiento

## Objetivos de aprendizaje

Al terminar este capítulo deberías poder:

- Explicar **seguridad por diseño** y por qué DevSecOps trata la seguridad como atributo de calidad, no como parche de última hora.
- Aplicar un **modelado de amenazas STRIDE ligero** al checkout de un marketplace B2C y emparejar cada amenaza con un control y una evidencia.
- Distinguir **SAST**, **DAST** y **SCA**, y ubicar secretos, firmas e inventario de dependencias en la cadena de suministro de software.
- Diseñar **identidad**, **mínimo privilegio** y **zero trust** entre servicios del marketplace (usuario, API, worker, pasarela).
- Relacionar controles arquitectónicos con obligaciones de **PCI DSS** y **GDPR** a alto nivel, sin recetas de evasión ni de almacenamiento inseguro de tarjetas.
- Producir un modelo de amenazas del checkout con backlog de controles, dueños y criterios de aceptación.

## 1. Seguridad por diseño y DevSecOps

La **seguridad** es un atributo de calidad (Capítulo 1), no un producto que se “añade” al final. **Seguridad por diseño** significa que las estructuras, los contratos y los flujos de datos se eligen para reducir superficies de abuso, limitar el daño si algo falla y dejar evidencia auditable. DevSecOps no es un equipo aparte que “aprueba” el release: es la práctica de incorporar controles, pruebas y gobierno en el mismo ciclo de diseño, construcción, despliegue y operación.

En un **marketplace B2C** el checkout concentra valor: dinero, identidad del comprador, datos de envío y la reputación de vendedores. Un fallo de diseño aquí no es solo un incidente técnico; es fraude, filtración de datos personales, disputa de cobro o incumplimiento. Por eso este capítulo usa el checkout como hilo conductor. El Capítulo 8 cubrió agentes e IA: cualquier automatización que toque pedidos, precios o reembolsos hereda las mismas reglas de identidad y privilegio que un humano de soporte.

### Qué decide la arquitectura

| Decisión | Ejemplo en el marketplace | Si se pospone |
|----------|---------------------------|---------------|
| Dónde viven los secretos | Credenciales de pasarela en un almacén, no en el repositorio | Rotación imposible; filtración en clones y CI |
| Quién autentica a quién | Usuario frente a API; API frente a Payments con identidad de servicio | Confianza implícita en la red interna |
| Qué datos nunca entran al sistema | Número de tarjeta solo en la pasarela (tokenización) | Alcance PCI inmanejable |
| Qué se registra y cuánto tiempo | Auditoría de reembolsos; retención limitada de PII | Incumplimiento GDPR o ceguera forense |
| Qué se prueba en CI | SCA de dependencias del checkout; contrato de webhooks | Deuda de vulnerabilidades en cada release |

La arquitectura **restringe** el diseño de seguridad igual que restringe el de módulos: una API que acepta callbacks de pago sin verificar origen no se “arregla” con un firewall de aplicación. Un worker con credenciales de administrador de base de datos no se “arregla” con un escáner semanal.

### Defensa en profundidad, no un control mágico

![Figura 9 — Cuatro capas apiladas de defensa del checkout: cumplimiento y evidencia, zero trust entre servicios, shift-left en la cadena de suministro, y seguridad por diseño con STRIDE.](imagenes/fig09_defensa_checkout.svg)

Ninguna capa basta sola. El modelado de amenazas (base) dice *qué* proteger. El shift-left reduce defectos antes de producción. Zero trust limita el movimiento lateral entre servicios. El cumplimiento obliga a evidencia y límites legales. Si una capa falla, las otras deben degradar de forma segura: fallar cerrado en cobros, no abierto.

### Principios de diseño (defensivos)

- **Mínimo privilegio**: cada identidad (persona, servicio, job de CI) obtiene solo las acciones necesarias, durante el tiempo necesario.
- **Fallar de forma segura**: si la pasarela no responde, no se confirma el pedido como pagado; se usa el Circuit Breaker del Capítulo 1 y un estado explícito `payment_pending`.
- **Minimizar superficie**: menos endpoints públicos, menos datos almacenados, menos librerías, menos secretos de larga vida.
- **Verificar en el borde y en el destino**: el API Gateway aplica política; el servicio de checkout vuelve a comprobar identidad y monto; no se confía en un único filtro.
- **Evidencia**: lo que no se puede demostrar (quién cambió un precio, quién reembolsó) no se puede auditar ni disputar con el banco o con un regulador.

Estos principios no sustituyen un análisis de amenazas. Sirven para rechazar diseños que empujan la seguridad a “más adelante” o a un único producto perimetral.

## 2. Modelado de amenazas STRIDE ligero

**STRIDE** (Microsoft) es una lista de categorías de amenaza para revisar un flujo: *Spoofing* (suplantación), *Tampering* (manipulación), *Repudiation* (repudio), *Information disclosure* (divulgación), *Denial of service* (denegación de servicio) y *Elevation of privilege* (elevación de privilegios). En este cuaderno se usa de forma **educativa y ligera**: identificar *qué puede salir mal en el diseño* y *qué control lo mitiga*. No es un catálogo de ataques, ni un ejercicio de evasión de controles, ni un laboratorio de exploits.

### Flujo a proteger: checkout del marketplace

```mermaid
flowchart LR
  comprador[Comprador]
  spa[SPA Web]
  api[API Checkout]
  pagos[Pasarela de pago]
  pedidos[(Pedidos)]
  cola[Cola de eventos]
  worker[Worker notificaciones]
  comprador --> spa --> api
  api --> pagos
  api --> pedidos
  api --> cola --> worker
```

Activos típicos: sesión del comprador, carrito y precios, intención de cobro, token de pago (no el PAN), pedido persistido, eventos `OrderPlaced` / `PaymentConfirmed`, datos personales de envío, identidad del vendedor que recibirá la liquidación.

### Cómo facilitar un workshop STRIDE

1. Dibuja el flujo con límites de confianza (navegador, red pública, VPC, pasarela externa, cola, base de datos).
2. Por cada flecha y almacén, pregunta las seis letras de STRIDE. Anota la amenaza en una frase de negocio, no en jerga de exploit.
3. Empareja **control** (preventivo, detectivo o de respuesta) y **evidencia** (log, métrica, ticket, informe de CI).
4. Prioriza por impacto en dinero, PII y disponibilidad del checkout, no por “sonido grave”.
5. Convierte el resultado en backlog con dueño (equipo de checkout, plataforma, legal, pagos).

### Mapa STRIDE del checkout (educativo)

| STRIDE | Pregunta de diseño | Amenaza típica (qué tememos) | Control de diseño | Evidencia |
|--------|--------------------|------------------------------|-------------------|-----------|
| **S** | ¿Quién afirma ser el comprador o la pasarela? | Sesión robada; callback que no proviene de la pasarela | Autenticación fuerte; firma o autenticación mutua del webhook; caducidad de sesión | Logs de auth sin secretos; rechazo de callbacks no firmados |
| **T** | ¿Qué datos puede alterar un cliente o un intermediario? | Total del carrito manipulado; precio de listado alterado en tránsito | Recalcular totales en servidor; precios desde catálogo de confianza; idempotencia del cobro | Hash o versión del carrito; registro del monto enviado a la pasarela |
| **R** | ¿Podemos demostrar quién hizo qué? | “Yo no autoricé el reembolso”; disputa de cobro sin rastro | Auditoría inmutable de cobros y reembolsos; correlación con `orderId` | Traza y log de auditoría (Capítulo 10) |
| **I** | ¿Qué datos sobran en logs, backups o respuestas? | Dirección y teléfono en logs de error; ficha de cliente en un evento público | Minimización; mascarado en logs; cifrado en tránsito y en reposo; tópicos de eventos con clasificación | Revisión de esquemas de log y de eventos |
| **D** | ¿Qué saturación tumba el checkout? | Reintentos agresivos al cobro; cola llena; dependencia lenta | Timeouts, Circuit Breaker, cuotas, degradación (catálogo sí, cobro no) | SLI de disponibilidad y latencia (Capítulo 10) |
| **E** | ¿Un rol de soporte o un servicio puede hacer de más? | Agente de soporte liquida a otra cuenta; worker publica precios | RBAC; identidad de servicio; separación de entornos; aprobación dual en reembolsos altos | Revisión de roles; alertas de acciones privilegiadas |

El valor del ejercicio no es llenar la tabla una vez. Es **mantenerla viva** cuando cambia el flujo: un nuevo actor (agente de IA que sugiere descuentos, Capítulo 8), un nuevo canal (app móvil) o un nuevo procesador de pago.

### Límites de confianza y datos que no deben cruzarlos

El navegador es no confiable para precios, stock ni autorización de cobro. La red interna tampoco es un recinto mágico: un servicio de catálogo no debe poder confirmar un pago. La pasarela es un sistema externo: el marketplace **no** debe persistir el número de tarjeta ni datos de autenticación de la tarjeta. El token o identificador de cobro que devuelve la pasarela sí puede vivir en el dominio de pedidos, con el mismo rigor que un secreto de negocio.

```typescript
type ThreatItem = {
  id: string;
  stride: "S" | "T" | "R" | "I" | "D" | "E";
  asset: string;
  threat: string;
  control: string;
  evidence: string;
  owner: string;
};

const checkoutThreats: ThreatItem[] = [
  {
    id: "CHK-T-01",
    stride: "T",
    asset: "cart totals",
    threat: "Client-sent amount differs from catalog prices",
    control: "Server-side price recalculation before PaymentIntent",
    evidence: "Unit test + audit log of charged amount",
    owner: "checkout-team",
  },
];
```

Este registro es una mini-ADR de seguridad: contexto, decisión de control, alternativa (confiar en el cliente) y consecuencias (un round-trip más al catálogo). El Capítulo 2 formaliza el gobierno; aquí basta con que el ítem tenga identificador, dueño y evidencia.

## 3. Shift-left: SAST, DAST, SCA y cadena de suministro

**Shift-left** significa adelantar comprobaciones de seguridad al diseño y al pipeline, no descubrirlas en producción o en una auditoría anual. No sustituye el modelado de amenazas: un escáner no detecta “el total se calcula en el cliente”. Sí reduce clases enteras de defectos (inyecciones evidentes, dependencias con aviso público, secretos en el historial de git, imágenes sin procedencia).

```mermaid
flowchart LR
  diseno[Diseno y STRIDE]
  codigo[Codigo]
  ci[CI]
  sast[SAST]
  sca[SCA]
  imagen[Imagen firmada]
  staging[Staging DAST]
  prod[Produccion]
  diseno --> codigo --> ci
  ci --> sast
  ci --> sca
  ci --> imagen --> staging --> prod
```

### SAST, DAST y SCA

| Práctica | Qué examina | Cuándo encaja | Límite (no es magia) |
|----------|-------------|---------------|----------------------|
| **SAST** (*Static Application Security Testing*) | Código y configuración sin ejecutar | Pull request y rama principal | Falsos positivos; no ve el sistema ensamblado ni la pasarela real |
| **DAST** (*Dynamic Application Security Testing*) | Aplicación en ejecución (staging) | Tras desplegar un entorno cercano a producción | No cubre lógica de negocio (precios, idempotencia) si no hay casos de prueba |
| **SCA** (*Software Composition Analysis*) | Dependencias y licencias | Cada build; alerta continua | No evalúa si *usas* bien la librería; sí avisa de versiones con aviso conocido |

En el checkout, SAST es útil en validación de entradas, manejo de tokens y configuración de cookies. DAST se apunta a staging con datos sintéticos, **nunca** contra la pasarela de producción ni contra tarjetas reales. SCA cubre el SDK de la pasarela, el framework HTTP y las librerías de criptografía: un SDK desactualizado es un riesgo de cadena de suministro, no un “detalle de Dependabot”.

### Cadena de suministro de software

El artefacto que llega a producción (imagen, función, paquete) debe ser **trazable**: qué commit, qué pipeline, qué dependencias. Prácticas de diseño, no de ataque:

- **Lockfiles** y builds reproducibles: `package-lock.json` o equivalente en CI, no “latest” en producción.
- **SBOM** (*Software Bill of Materials*): inventario de componentes para responder “¿nos afecta este aviso?” en horas, no en semanas.
- **Imágenes firmadas** y registro interno: el clúster admite solo artefactos firmados por el pipeline, no imágenes improvisadas.
- **Mínimo en la imagen**: sin compiladores ni secretos de desarrollo; usuario no root.
- **Proveedores**: el SDK de pagos, el IdP y el proveedor de correo son parte de la cadena. Contratos, alcance de datos y procedimiento de incidente deben existir *antes* del primer cobro.

La cadena incluye el **CI**. Un job con permiso para publicar en el registro de producción es una identidad privilegiada: mínimo privilegio, secretos de corta vida, y separación entre pipelines de PR y de release.

### Secretos

Un secreto (clave de API de pasarela, clave de firma de webhooks, credencial de base de datos) no pertenece al repositorio, ni a la wiki, ni a un ticket. Diseño esperado:

- Almacén de secretos (servicio gestionado o bóveda) con auditoría de acceso.
- Inyección en tiempo de ejecución (variable de entorno o montaje), no en la imagen.
- Rotación periódica y procedimiento de rotación de emergencia.
- Distintos secretos por entorno (staging no habla con la pasarela de producción).
- Detección en CI de secretos accidentally committed: el gate **falla** el build; el secreto se considera comprometido y se rota.

```typescript
interface SecretStore {
  get(name: string): Promise<string>;
}

class PaymentClient {
  constructor(private secrets: SecretStore) {}

  async charge(orderId: string, amount: Money): Promise<ChargeResult> {
    const apiKey = await this.secrets.get("PAYMENTS_API_KEY");
    return this.http.post("/charges", { orderId, amount }, { apiKey });
  }
}
```

El dominio de checkout depende de un puerto `SecretStore`, no de un fichero `.env` copiado entre laptops. Eso es inversión de dependencias (Capítulo 1) aplicada a secretos.

## 4. Identidad, mínimo privilegio y separación de roles

Identidad responde “quién es”. Autorización responde “qué puede hacer”. En el marketplace hay **tres familias** de identidades que no deben mezclarse:

| Familia | Ejemplos | Autorización típica |
|---------|----------|---------------------|
| **Personas** | Comprador, vendedor, agente de soporte, finanzas | OIDC / sesión; RBAC o ABAC; MFA en roles privilegiados |
| **Servicios** | API Checkout, worker de notificaciones, servicio de catálogo | Identidad de workload (certificado, cuenta de servicio); alcances mínimos |
| **Automatización** | Pipeline de CI, job de rotación, agente interno (Capítulo 8) | Credenciales de corta vida; entornos separados; sin acceso interactivo a producción |

### Comprador y sesión

El comprador se autentica frente a un IdP o al propio servicio de cuentas. El checkout **no** reimplementa contraseñas si ya existe un IdP. Tokens de acceso de corta vida; refresh acotado; cierre de sesión que invalida el servidor. El identificador de usuario en el token no se confía a ciegas: el servicio verifica firma, audiencia e emisor. Los IDs de pedido se autorizan contra el dueño: “conocer el UUID” no es autorización.

### Soporte y privilegio humano

El agente de soporte necesita ver un pedido para resolver una incidencia. No necesita exportar el listado completo de clientes ni lanzar liquidaciones masivas. Patrones de diseño:

- Roles estrechos (`support.read_order`, `support.refund_limited`).
- Reembolsos por encima de un umbral con segundo aprobador (finanzas).
- Sesiones de soporte auditadas y con motivo de acceso (justificación).
- Entorno de producción no se usa como “para probar”.

Elevar privilegios “un rato” con un rol compartido (`admin` / `root`) es el anti-patrón que STRIDE etiqueta como **E**.

### Identidad de servicio y mínimo privilegio

El worker que envía el correo de confirmación no consulta la pasarela ni escribe precios. La API de catálogo no confirma cobros. En la nube esto se expresa con roles IAM o cuentas de servicio ligadas al workload, no con una clave de administrador compartida en un ConfigMap.

```typescript
interface Authorizer {
  allow(principal: Principal, action: string, resource: string): boolean;
}

// Checkout puede crear PaymentIntent; Catalog no
const policy = [
  { principal: "service:checkout", action: "payments:CreateIntent", resource: "payments:*" },
  { principal: "service:catalog", action: "catalog:ReadOffer", resource: "offers:*" },
];
```

El **mínimo tiempo** también cuenta: tokens de servicio de minutos, no de años. Certificados rotados. Jobs de CI que publican la imagen de checkout no despliegan el clúster de pagos.

## 5. Zero trust entre servicios

**Zero trust** (NIST SP 800-207, a alto nivel) parte de una premisa de diseño: la red interna no es un recinto de confianza. Cada petición se autentica, se autoriza y se cifra, tanto si viene del SPA como si viene de otro microservicio. No es un producto único; es una política aplicada en gateway, malla o librería común.

```mermaid
sequenceDiagram
  participant Spa as SPA
  participant Gw as API Gateway
  participant Ch as Checkout
  participant Pay as Payments
  Spa->>Gw: peticion con token de usuario
  Gw->>Gw: valida identidad y politica
  Gw->>Ch: reenvio con identidad de servicio
  Ch->>Pay: mTLS y alcance minimo
  Pay-->>Ch: token de cobro
  Ch-->>Gw: pedido confirmado
```

### Controles entre servicios del marketplace

- **mTLS** o identidad de workload equivalente entre Checkout y Payments: el servidor verifica el cliente, no solo el cliente verifica el certificado del servidor.
- **Autorización en destino**: Payments rechaza `CreateIntent` si el llamante no es Checkout, aunque el paquete haya llegado por la red correcta.
- **Sin “red plana”**: políticas de red que solo permiten los flujos del diagrama; el worker de notificaciones no alcanza la pasarela.
- **Propagación de identidad de usuario** como *claim* firmado, no como cabecera editable `X-User-Id`.
- **Gateway como punto de política** para el norte (comprador), no como único control: el sur (pasarela, cola) tiene los suyos.

Zero trust **no** significa autenticar cada consulta a la base de datos con el usuario final (eso a veces se llama *user-to-data* y es otro diseño). Significa que Checkout no confía en “viene de la VPC” para hablar con Payments.

### Relación con resiliencia

Timeouts, reintentos y Circuit Breaker (Capítulo 1) son controles de **disponibilidad** y de **abuso accidental** (reintentos que amplifican una saturación). Un Circuit Breaker abierto hacia la pasarela debe **fallar de forma segura**: no marcar el pedido como pagado, emitir un evento `PaymentFailed` (Capítulo 4) y dejar el cobro en estado recuperable. La observabilidad de ese fallo se detalla en el Capítulo 10; aquí importa el contrato de seguridad: un error no se convierte en un cobro duplicado ni en un pedido regalado.

Idempotencia de cobro (`Idempotency-Key` o `orderId` único en la pasarela) es a la vez control de integridad (T de STRIDE) y de experiencia de usuario. El diseño pertenece a este capítulo; la medición de duplicados, al siguiente.

## 6. Cumplimiento del marketplace: pagos y datos personales

El cumplimiento no se “implementa” copiando una lista de controles de un PDF. Se **diseña** para que el sistema no ponga al negocio en una posición ilegal o inauditable. PCI DSS y GDPR se tratan aquí a **alto nivel**, como restricciones arquitectónicas (Capítulo 1). No hay recetas para eludir auditorías, reducir el alcance de forma cosmética ni almacenar datos de tarjeta “con cifrado casero”.

### PCI DSS (pagos) — lo que la arquitectura debe decidir

El estándar PCI DSS aplica cuando se almacenan, procesan o transmiten datos de tarjetahabientes. La decisión arquitectónica más importante del marketplace suele ser: **no entrar en el alcance innecesario**.

- El comprador introduce los datos de tarjeta en un formulario o componente **de la pasarela** (redirección, campos hospedados, tokenización). El marketplace recibe un **token** o identificador de cobro, no el PAN ni el código de seguridad.
- El backend de checkout envía importe, moneda, `orderId` e identidad ya autenticada; nunca persiste el número de tarjeta, ni en logs, ni en eventos, ni en volcados de error.
- Segmentación: los servicios que *sí* hablan con la pasarela (Checkout, un adaptador Payments) se separan de catálogo, marketing y analítica. Menos sistemas en el entorno de datos de tarjetahabientes, menos alcance.
- Acceso: nadie del equipo de soporte “consulta la tarjeta”. No hay pantalla para eso porque el dato no existe en el sistema.
- Evidencia: registros de quién desplegó Payments, quién rotó la clave de API, quién cambió el endpoint de webhook.

Si el producto *exigiera* procesar PAN (caso raro en un B2C moderno que usa pasarela), el alcance PCI se dispara: red, cifrado, monitoreo, proveedores. Eso es una restricción de negocio y legal, no un truco de implementación. Este cuaderno asume tokenización y pasarela externa, que es el diseño por defecto razonable.

### GDPR y datos personales — lo que la arquitectura debe decidir

El marketplace trata datos de compradores y, a menudo, de vendedores: identidad, dirección, historial de pedidos, soporte. GDPR (y normas afines) impone principios que se traducen en estructuras:

| Principio | Consecuencia de diseño |
|-----------|------------------------|
| Minimización | No copiar el pedido completo a cada evento ni a cada réplica analítica |
| Limitación de finalidad | Un pipeline de marketing no reutiliza direcciones de envío sin base jurídica |
| Exactitud | El perfil de cuenta es la fuente; copias tienen TTL o invalidación |
| Limitación de conservación | Retención por tipo de dato (pedido fiscal vs. logs de depuración) |
| Integridad y confidencialidad | Cifrado en tránsito; acceso con identidad; clasificación de tópicos |
| Derechos de la persona | Poder **exportar** y **borrar o anonimizar** de forma transversal |

Arquitectura para derechos de acceso y supresión: un **inventario de almacenes** (PostgreSQL de pedidos, búsqueda, backups, data lake, buzón de correo, pasarela como encargado). Sin inventario, el “derecho al olvido” es teatro. El diseño incluye un proceso orquestado: anonimizar el perfil, conservar el pedido si hay obligación fiscal, pedir borrado al procesador de pagos según contrato, y registrar la operación.

Roles: el marketplace suele ser **responsable** del tratamiento de la cuenta del comprador; la pasarela es **encargada** o responsable independiente según el contrato. Eso no se resuelve en código, pero el código debe respetar el contrato: no enviar a la pasarela más PII de la necesaria para el cobro y el fraude legítimo.

### Lo que no cubre este capítulo

No se documentan técnicas para ocultar datos a auditores, fragmentar el alcance PCI de forma engañosa, ni “anonimizar” con hashes reversibles para seguir haciendo marketing. El Capítulo 12 retomará decisiones de adopción; el criterio ético y legal es el mismo: **cumplir el espíritu de la norma**, no buscar el hueco.

## 7. Gobierno de controles y backlog de seguridad

Un modelo de amenazas sin dueño caduca. DevSecOps conecta el diseño con el flujo de trabajo del equipo:

- Cada amenaza priorizada es un ítem con `id`, control, evidencia, equipo y fecha de revisión.
- Los **gates** de CI (SCA en umbral acordado, SAST en reglas pactadas, detección de secretos) son criterios de aceptación, no un informe opcional.
- Los cambios de flujo de pago (nueva pasarela, nuevo país, cobro en dos pasos) **reabren** STRIDE; no se tratan como un ticket de integración más.
- Incidentes y *near misses* alimentan el modelo: un webhook mal configurado en staging es una amenaza S que casi llega a producción.
- El Capítulo 10 medirá si los controles de disponibilidad (D) y la auditoría (R) funcionan; este capítulo define *qué* debe existir.

Trade-off explícito: más controles en el checkout aumentan latencia y fricción. Un 3-D Secure o un desafío de riesgo puede bajar conversión y subir integridad. Eso se registra en una mini-ADR (Capítulo 2) con producto y fraude en la misma mesa. No se “apaga la seguridad” en campañas 11.11: se acuerda un perfil de riesgo y se observa (Capítulo 10).

## Resumen del capítulo

1. La seguridad es un atributo de calidad: DevSecOps la incorpora al ciclo de diseño, build y operación, no al final.
2. Seguridad por diseño reduce superficies, aplica mínimo privilegio y exige evidencia; la arquitectura restringe lo que el código puede “arreglar después”.
3. STRIDE ligero revisa el checkout por categorías de amenaza y empareja cada una con control y evidencia; no es un taller de exploits.
4. Shift-left (SAST, DAST, SCA) y la cadena de suministro (SBOM, firmas, lockfiles) adelantan defectos; no sustituyen el recálculo de precios en servidor.
5. Los secretos viven en un almacén auditado, se inyectan en runtime y se rotan; el CI es una identidad privilegiada.
6. Personas, servicios y automatización tienen identidades distintas; autorización en destino y roles estrechos para soporte.
7. Zero trust entre servicios: mTLS o equivalente, políticas de red y nada de confianza por “estar en la VPC”.
8. PCI DSS se aborda no metiendo el PAN en el sistema (tokenización y pasarela); GDPR exige minimización, retención e inventario para exportar o borrar.
9. Circuit Breaker e idempotencia de cobro son controles de integridad y disponibilidad; fallar seguro no marca un pedido como pagado.
10. El backlog de amenazas con dueño y gates de CI convierte el modelo en gobierno, no en un diagrama de un día.

## Preguntas de repaso

1. ¿En qué se diferencia “seguridad por diseño” de añadir un WAF al final del proyecto? Usa el checkout como ejemplo.
2. Elige una flecha del diagrama de checkout y recorre las seis categorías STRIDE con una amenaza y un control cada una.
3. ¿Por qué un informe SAST en verde no demuestra que el total del carrito sea íntegro?
4. ¿Qué identidad no debería tener el worker de notificaciones y por qué (mínimo privilegio)?
5. Explica zero trust entre Checkout y Payments sin hablar de un producto comercial concreto.
6. ¿Qué decisión arquitectónica reduce de forma más drástica el alcance PCI DSS en un marketplace B2C?
7. Un evento `OrderPlaced` incluye dirección completa y se publica en un bus que consume marketing. ¿Qué principios GDPR se tensionan y qué harías en el diseño?
8. ¿Por qué un secreto en el historial de git se considera comprometido aunque el commit se reescriba después?
9. Relaciona el estado abierto del Circuit Breaker (Capítulo 1) con “fallar de forma segura” en un cobro.
10. ¿Qué evidencia pedirías para dar por cerrado el ítem CHK-T-01 (totales recalculados en servidor)?

## Laboratorio práctico: modelo de amenazas y controles del checkout

**Objetivo**: producir un modelo STRIDE ligero del checkout de un marketplace B2C (el del Capítulo 1 o uno propio) y un backlog de controles con evidencia. Solo defensa y diseño: no se piden pruebas de intrusión, payloads ni evasión.

### Pasos

1. **Diagrama de flujo y límites de confianza**  
   Dibuja comprador, SPA, API Checkout, pasarela, almacén de pedidos, cola y al menos un worker. Marca qué cruza Internet, qué queda en tu cuenta cloud y qué es de un tercero.

2. **Inventario de activos y datos**  
   Lista secretos, PII, montos, tokens de pago e identidades. Señala explícitamente **qué no se almacena** (PAN, CVV).

3. **Tabla STRIDE**  
   Completa al menos **ocho** filas (una por categoría y dos extras en T o E). Cada fila: amenaza en lenguaje de negocio, control, evidencia, dueño.

4. **Cadena de suministro y CI**  
   Indica dónde viven SAST, SCA, detección de secretos y firma de imagen. Define un gate que **rompe** el build (por ejemplo: secreto detectado o dependencia crítica sin parche acordado).

5. **Identidad y zero trust**  
   Describe identidades de comprador, soporte, Checkout y Payments. Escribe una política de mínimo privilegio en tres viñetas y cómo se autentican Checkout y Payments entre sí.

6. **Cumplimiento a alto nivel**  
   Redacta un párrafo PCI (tokenización, no persistir PAN) y un párrafo GDPR (inventario, retención, exportar/borrar). Sin recetas de elusión.

### Criterios de autoevaluación

- [ ] El diagrama distingue sistemas propios y pasarela externa; el PAN no aparece como dato almacenado.
- [ ] Cada categoría STRIDE tiene al menos una amenaza y un control emparejado.
- [ ] Ningún control es “enseñar a atacar” ni “cómo saltarse el WAF”: son preventivos, detectivos o de respuesta.
- [ ] Hay identidades separadas para persona, servicio y CI, con mínimo privilegio.
- [ ] El backlog incluye evidencia verificable (test, log de auditoría, informe SCA, mini-ADR).
- [ ] PCI y GDPR se tratan como restricciones de diseño, no como checklist copiado sin inventario de datos.

Entrega sugerida: `imagenes/lab09-stride-checkout.md` con diagrama Mermaid, tabla STRIDE y políticas en viñetas.

### Ejemplo trabajado (referencia breve)

**Contexto**: marketplace B2C con SPA, API Checkout, PostgreSQL de pedidos, cola de eventos y pasarela externa con campos hospedados (el comprador no teclea la tarjeta en el origen del marketplace).

```mermaid
flowchart LR
  comprador[Comprador]
  spa[SPA]
  api[API Checkout]
  pagos[Pasarela]
  db[(Pedidos)]
  bus[Bus de eventos]
  comprador --> spa --> api
  spa -->|tokenizacion| pagos
  api -->|monto y orderId| pagos
  api --> db
  api --> bus
```

**Fila STRIDE (T)**: el SPA envía un `amount` distinto al catálogo. Control: Checkout recalcula a partir de `sku` y precios vigentes; la pasarela recibe solo ese monto. Evidencia: test de integración y log de auditoría con `orderId` y `amount`.

**Fila STRIDE (S)**: un callback de pago sin autenticación. Control: verificación de firma o mTLS según el contrato de la pasarela; rechazo y alerta si falla. Evidencia: métrica de callbacks rechazados (Capítulo 10) y log sin cuerpo sensible.

**Gate CI**: SCA en dependencias del adaptador Payments; secreto `PAYMENTS_API_KEY` no puede aparecer en el diff. **PCI**: no hay tabla de tarjetas. **GDPR**: dirección de envío no viaja en el evento público `OrderPlaced`; va un `shippingId` interno.

Usa este esquema y sustituye por tu flujo real. Si tu sistema aún cobra con un formulario propio que recibe el PAN, documenta el riesgo de alcance PCI como **restricción** y propone tokenización como decisión arquitectónica, no como parche de cifrado local.

## Glosario

| Término | Definición breve |
|---------|------------------|
| **Autorización** | Decisión de si una identidad puede ejecutar una acción sobre un recurso. |
| **Cadena de suministro de software** | Recorrido de código, dependencias, pipeline y artefactos hasta producción. |
| **DAST** | Prueba de seguridad sobre la aplicación en ejecución, habitualmente en staging. |
| **DevSecOps** | Integración de controles y evidencias de seguridad en el ciclo de entrega. |
| **Encargado del tratamiento** | Quién trata datos personales por cuenta del responsable (p. ej. un procesador). |
| **Identidad de servicio** | Credencial de un workload, distinta de la del usuario final. |
| **mTLS** | TLS mutuo: cliente y servidor se autentican con certificados. |
| **Mínimo privilegio** | Conceder solo los permisos necesarios, el tiempo necesario. |
| **PAN** | Número de cuenta de tarjeta; el marketplace no debe almacenarlo si usa pasarela. |
| **PCI DSS** | Estándar de seguridad para datos de tarjetahabientes; aquí, restricción de alcance. |
| **PII / datos personales** | Información sobre una persona identificable (cuenta, dirección, pedidos). |
| **Responsable del tratamiento** | Quién determina fines y medios del tratamiento de datos personales. |
| **SAST** | Análisis estático de código y configuración en busca de defectos de seguridad. |
| **SBOM** | Inventario de componentes de un artefacto para respuesta ante avisos. |
| **SCA** | Análisis de dependencias de terceros (vulnerabilidades y licencias). |
| **Secreto** | Credencial o clave que autentica un sistema; no pertenece al repositorio. |
| **Seguridad por diseño** | Incorporar controles y límites en estructuras y flujos, no como parche. |
| **Shift-left** | Adelantar comprobaciones de seguridad a diseño y CI. |
| **STRIDE** | Categorías de amenaza: suplantación, manipulación, repudio, divulgación, denegación, elevación. |
| **Tokenización de pago** | Sustituir datos de tarjeta por un token emitido por la pasarela. |
| **Zero trust** | No asumir confianza por la red; autenticar y autorizar cada petición entre servicios. |

## Lecturas recomendadas

- NIST — [SP 800-207 Zero Trust Architecture](https://csrc.nist.gov/publications/detail/sp/800-207/final) (modelo de confianza y componentes, a nivel de diseño).
- NIST — [Secure Software Development Framework (SSDF)](https://csrc.nist.gov/projects/ssdf) (prácticas de desarrollo seguro y evidencia).
- OWASP — [Application Security Verification Standard (ASVS)](https://owasp.org/www-project-application-security-verification-standard/) (requisitos verificables, no recetas de ataque).
- PCI Security Standards Council — documentación oficial de [PCI DSS](https://www.pcisecuritystandards.org/) (alcance y objetivos de control; consultar la versión vigente).
- Agencia de protección de datos de tu jurisdicción y texto del [RGPD](https://eur-lex.europa.eu/legal-content/ES/TXT/?uri=CELEX:32016R0679) (principios y derechos; no es un tutorial de elusión).
- Adam Shostack — *Threat Modeling: Designing for Security* (método de modelado; usar en clave defensiva).

**Anterior:** [Capítulo 8](capitulo_08.md) — Arquitecturas para IA, agentes y automatización

**Siguiente:** [Capítulo 10](capitulo_10.md) — Observabilidad, confiabilidad y calidad continua
