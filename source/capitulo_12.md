---
chapter: 12
part: ia_calidad_seguridad
status: complete
---

# Cap. 12: DevSecOps, seguridad por diseño y cumplimiento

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

En un **marketplace B2C** el checkout concentra dinero, identidad, datos de envío y reputación de vendedores. Un fallo de diseño aquí es fraude, filtración, disputa de cobro o incumplimiento. Este capítulo usa el checkout como hilo conductor. Cualquier agente o automatización del Capítulo 11 que toque pedidos, precios o reembolsos hereda las mismas reglas de identidad que un humano de soporte.

### Qué decide la arquitectura

| Decisión | Ejemplo en el marketplace | Si se pospone |
|----------|---------------------------|---------------|
| Dónde viven los secretos | Credenciales de pasarela en un almacén, no en el repositorio | Rotación imposible; filtración en clones y CI |
| Quién autentica a quién | Usuario frente a API; API frente a Payments con identidad de servicio | Confianza implícita en la red interna |
| Qué datos nunca entran al sistema | Número de tarjeta solo en la pasarela (tokenización) | Alcance PCI inmanejable |
| Qué se registra y cuánto tiempo | Auditoría de reembolsos; retención limitada de PII | Incumplimiento GDPR o ceguera forense |

La arquitectura **restringe** el diseño de seguridad: un callback de pago sin verificar origen no se “arregla” con un firewall; un worker con credenciales de administrador no se “arregla” con un escáner semanal.

### Defensa en profundidad, no un control mágico

![Figura 9.1 — Cuatro capas apiladas de defensa del checkout: cumplimiento y evidencia, zero trust entre servicios, shift-left en la cadena de suministro, y seguridad por diseño con STRIDE.](imagenes/fig09_defensa_checkout.svg)

Ninguna capa basta sola. STRIDE dice *qué* proteger; el shift-left reduce defectos; zero trust limita el movimiento entre servicios; el cumplimiento exige evidencia. Si una capa falla, las otras degradan de forma segura: fallar cerrado en cobros.

### Principios de diseño (defensivos)

- **Mínimo privilegio**: cada identidad (persona, servicio, job de CI) obtiene solo las acciones necesarias, durante el tiempo necesario.
- **Fallar de forma segura**: si la pasarela no responde, no se confirma el pedido como pagado; se usa el Circuit Breaker del Capítulo 1 y un estado explícito `payment_pending`.
- **Minimizar superficie**: menos endpoints públicos, menos datos almacenados, menos librerías, menos secretos de larga vida.
- **Verificar en el borde y en el destino**: el API Gateway aplica política; el servicio de checkout vuelve a comprobar identidad y monto; no se confía en un único filtro.
- **Evidencia**: lo que no se puede demostrar (quién cambió un precio o reembolsó) no se audita ni se disputa con el banco.

## 2. Modelado de amenazas STRIDE ligero

**STRIDE** (Microsoft) agrupa amenazas en seis categorías: *Spoofing* (suplantación), *Tampering* (manipulación), *Repudiation* (repudio), *Information disclosure* (divulgación), *Denial of service* (denegación de servicio) y *Elevation of privilege* (elevación de privilegios). Aquí se usa de forma **educativa y ligera**: qué puede salir mal en el diseño y qué control lo mitiga. No es un catálogo de ataques ni un ejercicio de evasión.

### Flujo a proteger: checkout del marketplace

<!-- figura: Flujo a proteger: checkout del marketplace -->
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

Activos: sesión, carrito y precios, intención de cobro, token de pago (no el PAN), pedido, eventos `OrderPlaced` / `PaymentConfirmed`, PII de envío e identidad del vendedor.

Workshop ligero: dibuja límites de confianza; por cada flecha pregunta las seis letras de STRIDE en lenguaje de negocio; empareja control y evidencia; prioriza por dinero, PII y disponibilidad; convierte el resultado en backlog con dueño.

### Mapa STRIDE del checkout (educativo)

| STRIDE | Pregunta de diseño | Amenaza típica (qué tememos) | Control de diseño | Evidencia |
|--------|--------------------|------------------------------|-------------------|-----------|
| **S** | ¿Quién afirma ser el comprador o la pasarela? | Sesión robada; callback que no proviene de la pasarela | Autenticación fuerte; firma o autenticación mutua del webhook; caducidad de sesión | Logs de auth sin secretos; rechazo de callbacks no firmados |
| **T** | ¿Qué datos puede alterar un cliente o un intermediario? | Total del carrito manipulado; precio de listado alterado en tránsito | Recalcular totales en servidor; precios desde catálogo de confianza; idempotencia del cobro | Hash o versión del carrito; registro del monto enviado a la pasarela |
| **R** | ¿Podemos demostrar quién hizo qué? | “Yo no autoricé el reembolso”; disputa de cobro sin rastro | Auditoría inmutable de cobros y reembolsos; correlación con `orderId` | Traza y log de auditoría (Capítulo 13) |
| **I** | ¿Qué datos sobran en logs, backups o respuestas? | Dirección y teléfono en logs de error; ficha de cliente en un evento público | Minimización; mascarado en logs; cifrado en tránsito y en reposo; tópicos de eventos con clasificación | Revisión de esquemas de log y de eventos |
| **D** | ¿Qué saturación tumba el checkout? | Reintentos agresivos al cobro; cola llena; dependencia lenta | Timeouts, Circuit Breaker, cuotas, degradación (catálogo sí, cobro no) | SLI de disponibilidad y latencia (Capítulo 13) |
| **E** | ¿Un rol de soporte o un servicio puede hacer de más? | Agente de soporte liquida a otra cuenta; worker publica precios | RBAC; identidad de servicio; separación de entornos; aprobación dual en reembolsos altos | Revisión de roles; alertas de acciones privilegiadas |

La tabla se **mantiene viva** cuando cambia el flujo: un agente de IA (Capítulo 11), una app móvil o un nuevo procesador de pago.

### Límites de confianza y datos que no deben cruzarlos

El navegador no es confiable para precios, stock ni autorización de cobro. El catálogo no debe poder confirmar un pago. El marketplace **no** persiste el PAN ni datos de autenticación de la tarjeta; el token de cobro sí puede vivir en el dominio de pedidos.

```typescript
type ThreatItem = {
  id: string; // p.ej. CHK-T-01
  stride: "S" | "T" | "R" | "I" | "D" | "E";
  asset: string;
  threat: string;
  control: string;
  evidence: string;
  owner: string;
};
```

Cada ítem es una mini-ADR de seguridad: identificador, dueño y evidencia. El Capítulo 2 formaliza el gobierno.

## 3. Shift-left: SAST, DAST, SCA y cadena de suministro

**Shift-left** adelanta comprobaciones al diseño y al pipeline. No sustituye el modelado de amenazas: un escáner no detecta “el total se calcula en el cliente”. Sí reduce defectos evidentes, dependencias con aviso público, secretos en git e imágenes sin procedencia.

<!-- figura: Shift-left en la cadena de suministro -->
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

SAST encaja en validación de entradas y tokens. DAST se ejecuta en staging con datos sintéticos, **nunca** contra la pasarela de producción ni tarjetas reales. SCA cubre el SDK de pagos y el framework HTTP: un SDK desactualizado es riesgo de cadena de suministro.

### Cadena de suministro de software

El artefacto de producción debe ser **trazable** (commit, pipeline, dependencias). Prácticas de diseño:

- **Lockfiles** y builds reproducibles: `package-lock.json` o equivalente en CI, no “latest” en producción.
- **SBOM** (*Software Bill of Materials*): inventario de componentes para responder “¿nos afecta este aviso?” en horas, no en semanas.
- **Imágenes firmadas** y registro interno: el clúster admite solo artefactos firmados por el pipeline, no imágenes improvisadas.
- **Mínimo en la imagen**: sin compiladores ni secretos de desarrollo; usuario no root.
- **Proveedores**: SDK de pagos, IdP y correo son cadena. Contratos y procedimiento de incidente existen *antes* del primer cobro.

El **CI** también es identidad privilegiada: mínimo privilegio, secretos de corta vida y pipelines de PR distintos de los de release. Un gate mínimo, sin vendor concreto:

```yaml
# .github/workflows/security-gate.yml (extracto conceptual)
name: security-gate
on: [pull_request]
jobs:
  supply-chain:
    steps:
      - uses: actions/checkout@v4
      - name: secret-scan
        run: gitleaks detect --no-git --redact
      - name: sca
        run: npm audit --audit-level=high
      - name: sast-checkout
        run: semgrep --config p/owasp-top-ten src/checkout
```

El umbral es de **arquitectura**: `high` en SCA del SDK de pagos falla el merge; un hallazgo *info* en un linter de estilo no. El laboratorio (paso de evidencias) debe poder señalar este YAML o uno equivalente.

### Secretos

Un secreto (API de pasarela, firma de webhooks, credencial de BD) no pertenece al repositorio ni a la wiki. Diseño esperado:

- Almacén de secretos (servicio gestionado o bóveda) con auditoría de acceso.
- Inyección en tiempo de ejecución (variable de entorno o montaje), no en la imagen.
- Rotación periódica y procedimiento de rotación de emergencia.
- Distintos secretos por entorno (staging no habla con la pasarela de producción).
- Detección en CI: si un secreto aparece en el diff, el gate **falla** el build; se considera comprometido y se rota.

```typescript
interface SecretStore {
  get(name: string): Promise<string>;
}

class PaymentClient {
  constructor(private secrets: SecretStore) {}
  async charge(orderId: string, amount: Money) {
    const apiKey = await this.secrets.get("PAYMENTS_API_KEY");
    return this.http.post("/charges", { orderId, amount }, { apiKey });
  }
}
```

El dominio depende de un puerto `SecretStore`, no de un `.env` copiado entre laptops (inversión de dependencias, Capítulo 1).

### Rotación con evidencia en CI

La rotación periódica y la de emergencia ya están en la lista. Lo que convierte esa lista en DevSecOps es la **evidencia**: un auditor, o el propio equipo el lunes después de un incidente, debe poder señalar un artefacto de CI, no un recuerdo de Slack.

Diseño de rotación defendible, sin recetas de ataque:

1. **Dos generaciones vivas un intervalo corto.** El almacén guarda `PAYMENTS_API_KEY` actual y, durante la ventana, la anterior. Checkout acepta verificar webhooks con ambas firmas mientras la pasarela termina de propagar. Al cerrar la ventana, la generación vieja se revoca. Así se rota sin una caída de cobros y sin dejar la clave vieja un año.
2. **Dueño y cadencia escritos.** Cada secreto tiene dueño (Payments), cadencia (p. ej. 90 días) y procedimiento de emergencia (filtración, persona que deja el equipo, hallazgo en git). La cadencia es un control; el número concreto lo fija el riesgo y el contrato de la pasarela.
3. **CI como testigo, no como almacén de larga vida.** El *pipeline* de release obtiene un secreto de corta vida o un rol federado; no clona la clave de producción a una variable de grupo eterna. Staging y producción usan secretos distintos: un job de PR no puede leer `PAYMENTS_API_KEY` de prod.
4. **Gates que dejan rastro.** El mismo workflow de la sección 3 falla si `gitleaks` (o equivalente) ve un secreto en el diff. Tras un hallazgo, el runbook es: revocar, rotar, invalidar sesiones derivadas, y **volver a pasar** el gate en el commit de remediación. Reescribir el historial no sustituye la rotación: el valor ya se considera comprometido.
5. **Evidencia mínima archivable.** Por cada rotación: identificador del secreto (nunca el valor), fecha, actor (job o persona), ticket o incidente, resultado del gate de secretos en verde, y comprobación de que checkout cobró un pedido de prueba en staging con la generación nueva. El Capítulo 13 correlacionará esa fecha con errores de webhook: un pico de callbacks rechazados el día de la rotación es un fallo de la ventana de dos generaciones, no “la pasarela va mal”.

```yaml
# extracto: evidencia de rotacion, no el valor del secreto
rotation:
  secretId: payments-api-key
  environment: production
  rotatedAt: "2026-12-20T09:14:00Z"
  actor: job/rotate-payments
  previousGenerationRevoked: true
  ci:
    secretScan: pass
    stagingChargeSmoke: pass
```

Un párrafo de política basta en la mini-ADR: “los secretos de pasarela rotan cada 90 días y en menos de 1 h tras un hallazgo en CI; la evidencia es el log del almacén más el gate en verde; staging no comparte clave con producción”. Sin esa frase, “usamos una bóveda” no se puede auditar.

## 4. Identidad, mínimo privilegio y separación de roles

Identidad responde “quién es”. Autorización responde “qué puede hacer”. En el marketplace hay **tres familias** de identidades que no deben mezclarse:

| Familia | Ejemplos | Autorización típica |
|---------|----------|---------------------|
| **Personas** | Comprador, vendedor, agente de soporte, finanzas | OIDC / sesión; RBAC o ABAC; MFA en roles privilegiados |
| **Servicios** | API Checkout, worker de notificaciones, servicio de catálogo | Identidad de workload (certificado, cuenta de servicio); alcances mínimos |
| **Automatización** | Pipeline de CI, job de rotación, agente interno (Capítulo 11) | Credenciales de corta vida; entornos separados; sin acceso interactivo a producción |

### Comprador y sesión

El comprador se autentica frente a un IdP; el checkout **no** reimplementa contraseñas si ya existe uno. Tokens de corta vida; cierre de sesión en servidor. El servicio verifica firma, audiencia e emisor. Autorizar un pedido contra el dueño: “conocer el UUID” no es autorización.

### Soporte y privilegio humano

Soporte ve un pedido para resolver una incidencia; no exporta el censo de clientes ni lanza liquidaciones masivas:

- Roles estrechos (`support.read_order`, `support.refund_limited`).
- Reembolsos por encima de un umbral con segundo aprobador (finanzas).
- Sesiones de soporte auditadas y con motivo de acceso (justificación).
- Entorno de producción no se usa como “para probar”.

Elevar privilegios “un rato” con un rol compartido (`admin` / `root`) es el anti-patrón que STRIDE etiqueta como **E**.

### Identidad de servicio y mínimo privilegio

El worker de correo no consulta la pasarela ni escribe precios; el catálogo no confirma cobros. En la nube: roles IAM o cuentas de servicio ligadas al workload, no una clave de administrador en un ConfigMap.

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

**Zero trust** (NIST SP 800-207, a alto nivel): la red interna no es un recinto de confianza. Cada petición se autentica, se autoriza y se cifra, venga del SPA o de otro servicio. No es un producto único; es política en gateway, malla o librería común.

<!-- figura: Zero trust entre SPA, gateway y servicios -->
```mermaid
sequenceDiagram
  autonumber
  participant Spa as SPA
  participant Gw as API Gateway
  participant Ch as Checkout
  participant Pay as Payments
  Spa->>Gw: peticion con token de usuario
  activate Gw
  Gw->>Gw: valida identidad y politica
  Gw->>Ch: reenvio con identidad de servicio
  activate Ch
  Ch->>Pay: mTLS y alcance minimo
  activate Pay
  Pay-->>Ch: token de cobro
  deactivate Pay
  Ch-->>Gw: pedido confirmado
  deactivate Ch
  Gw-->>Spa: 200
  deactivate Gw
```

### Controles entre servicios del marketplace

- **mTLS** o identidad de workload equivalente entre Checkout y Payments: el servidor verifica el cliente, no solo el cliente verifica el certificado del servidor.
- **Autorización en destino**: Payments rechaza `CreateIntent` si el llamante no es Checkout, aunque el paquete haya llegado por la red correcta.
- **Sin “red plana”**: políticas de red que solo permiten los flujos del diagrama; el worker de notificaciones no alcanza la pasarela.
- **Propagación de identidad de usuario** como *claim* firmado, no como cabecera editable `X-User-Id`.
- **Gateway como punto de política** para el norte (comprador), no como único control: el sur (pasarela, cola) tiene los suyos.

Zero trust no es autenticar cada consulta a la base con el usuario final. Significa que Checkout no confía en “viene de la VPC” para hablar con Payments.

### Relación con resiliencia

Timeouts, reintentos y Circuit Breaker (Capítulo 1) limitan saturación. Un breaker abierto hacia la pasarela **falla de forma segura**: no marca el pedido como pagado, emite `PaymentFailed` (Capítulo 5) y deja el cobro recuperable. Un error no se convierte en cobro duplicado ni en pedido regalado. La idempotencia (`Idempotency-Key` u `orderId`) cubre integridad (T de STRIDE); medir duplicados es del Capítulo 13.

## 6. Cumplimiento del marketplace: pagos y datos personales

El cumplimiento se **diseña**, no se copia de un PDF. PCI DSS y GDPR son aquí restricciones arquitectónicas (Capítulo 1), a **alto nivel**. No hay recetas para eludir auditorías ni para almacenar tarjetas “con cifrado casero”.

### PCI DSS (pagos) — lo que la arquitectura debe decidir

PCI DSS aplica si se almacenan, procesan o transmiten datos de tarjetahabientes. La decisión clave suele ser **no entrar en el alcance innecesario**:

- El comprador introduce los datos de tarjeta en un formulario o componente **de la pasarela** (redirección, campos hospedados, tokenización). El marketplace recibe un **token** o identificador de cobro, no el PAN ni el código de seguridad.
- El backend de checkout envía importe, moneda, `orderId` e identidad ya autenticada; nunca persiste el número de tarjeta, ni en logs, ni en eventos, ni en volcados de error.
- Segmentación: los servicios que *sí* hablan con la pasarela (Checkout, un adaptador Payments) se separan de catálogo, marketing y analítica. Menos sistemas en el entorno de datos de tarjetahabientes, menos alcance.
- Acceso: nadie del equipo de soporte “consulta la tarjeta”. No hay pantalla para eso porque el dato no existe en el sistema.
- Evidencia: registros de quién desplegó Payments, quién rotó la clave de API, quién cambió el endpoint de webhook.

Procesar PAN en origen propio dispara el alcance PCI (red, cifrado, monitoreo, proveedores): es una restricción de negocio, no un truco de implementación. Este cuaderno asume tokenización y pasarela externa.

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

Derechos de acceso y supresión exigen un **inventario de almacenes** (pedidos, búsqueda, backups, data lake, correo, pasarela). Sin inventario, el “derecho al olvido” es teatro. El proceso orquesta anonimizar el perfil, conservar el pedido si hay obligación fiscal, pedir borrado al procesador según contrato y registrar la operación.

El marketplace suele ser **responsable** del tratamiento de la cuenta; la pasarela, **encargada** o responsable independiente según contrato. El código debe no enviar más PII de la necesaria para el cobro. No se documentan técnicas para eludir auditorías ni “anonimizar” con hashes reversibles: se cumple el espíritu de la norma (el Capítulo 15 retoma adopción).

### Inventario de datos personales y retención

Los principios de la tabla anterior se quedan en póster si no hay un **inventario de campos**. El laboratorio pide activos; esta subsección baja al dato concreto del marketplace. La base legal se nombra **a alto nivel** (ejecución de contrato, obligación legal, interés legítimo, consentimiento). El detalle jurídico lo cierra asesoría; la arquitectura decide finalidad, TTL, minimización y dónde **no** se copia el campo. No hay recetas para alargar plazos ni para disfrazar un tratamiento.

| Campo | Dónde vive | Finalidad | TTL / retención (didáctico) | Base legal (alto nivel) | Minimización |
|-------|------------|-----------|-----------------------------|-------------------------|--------------|
| Email de cuenta | Perfil / IdP | Login, avisos transaccionales del pedido | Vida de la cuenta; tras baja, borrar o anonimizar salvo obligación | Contrato | No viaja en eventos de marketing; en logs, máscara `a***@dominio` |
| Dirección de envío | Pedidos (`shipping`) | Entregar y atender una disputa de envío | Pedido + plazo de disputa; el perfil guarda la libreta mientras la cuenta exista | Contrato | El evento `OrderPlaced` lleva `shippingId`, no la calle |
| Teléfono | Perfil o envío | Contacto del transportista si el país lo exige | Igual que la dirección de ese pedido | Contrato | No se copia al índice de búsqueda ni al chat de IA por defecto |
| Token de pago | Payments / pedidos | Cobrar, reintentar, disputar | Hasta captura + ventana de disputa; luego referencia opaca | Contrato | Nunca PAN ni CVV; el token no entra en logs ni en `OrderPlaced` |
| Historial de pedidos | Pedidos | Cumplir la venta, soporte, obligación fiscal | Plazo fiscal aplicable al asiento; el perfil puede anonimizarse antes | Contrato + obligación legal | Soporte ve el pedido con motivo; analítica recibe agregados |
| Logs de aplicación | Observabilidad | Diagnosticar un cobro o un error | 14–30 días en caliente; archivo corto si hay incidente abierto | Interés legítimo (seguridad y operación) | Sin cuerpo de tarjeta, sin *password*, sin *prompt* completo con PII |
| Eventos de dominio | Bus / outbox | Integrar checkout, stock, correo | Retención del bus (días) + proyecciones con su propio TTL | Contrato (ejecutar la venta) | Payload mínimo: ids, montos, estados; PII solo si el consumidor la necesita |
| Trazas de IA (Cap. 11) | Orquestador | Evaluar citas, coste, abuso | Días o pocas semanas; acceso restringido | Interés legítimo / contrato de soporte | `orderId` y estado; no la dirección completa ni el token |
| Cookies de sesión | IdP / SPA | Mantener la sesión | Horas o días, según riesgo | Contrato | Cookie `HttpOnly`; sin PII en el valor |

**Minimización** es una decisión de esquema, no un *job* de limpieza tardío. Tres reglas prácticas:

1. **Nace mínimo.** El alta de cuenta pide email y credencial; la dirección se pide en el checkout, cuando hay un envío. El teléfono no es obligatorio si el transportista no lo usa.
2. **Copia con dueño y TTL.** Si búsqueda necesita el nombre comercial del vendedor, no necesita el email del comprador. Si marketing quiere un segmento, consume un evento `BuyerSegmentUpdated` sin dirección. Cada copia entra en el inventario o no se crea.
3. **El borrado es transversal.** El derecho de supresión recorre perfil, búsqueda, logs aún vivos, *prompts* retenidos, copias de soporte y encargados (correo, pasarela) según contrato. El pedido fiscal se **anonimiza** en los campos que la ley permite conservar como asiento, no se finge un *DELETE* que deja el email en el backup eterno. Los backups tienen su propia retención; el inventario los nombra.

<!-- figura: Inventario de datos personales y retención -->
```mermaid
flowchart LR
  alta[Alta minima]
  checkout[Checkout pide envio]
  pedido[(Pedido con shippingId)]
  evento[Evento sin calle]
  log[Log con mascara]
  ttl[Job de retencion]
  alta --> checkout --> pedido
  pedido --> evento
  pedido --> log
  pedido --> ttl
```

El agente del Capítulo 11 hereda este inventario: si el campo no está en la finalidad de soporte, no entra al *prompt*. El token de pago no entra nunca. Un índice RAG de tickets crudos es una copia nueva: o se redacta al indexar, o no se indexa.

Retención y backups se ensayan junto con el restore del Capítulo 7: restaurar un dump de hace 20 días no puede resucitar cuentas ya borradas sin un paso de reaplicar el diario de supresiones. Eso es diseño de cumplimiento, no un detalle de DBA.

## 7. Gobierno de controles y backlog de seguridad

Un modelo de amenazas sin dueño caduca. DevSecOps conecta el diseño con el flujo de trabajo del equipo:

- Cada amenaza priorizada es un ítem con `id`, control, evidencia, equipo y fecha de revisión.
- Los **gates** de CI (SCA en umbral acordado, SAST en reglas pactadas, detección de secretos) son criterios de aceptación, no un informe opcional.
- Los cambios de flujo de pago (nueva pasarela, nuevo país, cobro en dos pasos) **reabren** STRIDE; no se tratan como un ticket de integración más.
- Incidentes y *near misses* alimentan el modelo: un webhook mal configurado en staging es una amenaza S que casi llega a producción.
- El Capítulo 13 medirá si los controles de disponibilidad (D) y la auditoría (R) funcionan; este capítulo define *qué* debe existir.

Trade-off: más controles suben latencia y fricción (3-D Secure puede bajar conversión y subir integridad). Se registra en mini-ADR (Capítulo 2) con producto y fraude. En campañas 11.11 no se “apaga la seguridad”: se acuerda un perfil de riesgo y se observa (Capítulo 13).

## 8. Errores frecuentes en el marketplace

Los incidentes de checkout rara vez empiezan con un exploit de película. Empiezan con un atajo: el total viaja desde el SPA, el callback de la pasarela se acepta “porque llegó a nuestra URL”, o el PAN se cifra en Postgres “para no depender del proveedor”. Esta sección nombra seis errores del hilo B2C. Cada fila es defendible: síntoma, causa de diseño y corrección. No hay recetas de ataque ni de evasión.

| Error | Síntoma | Causa de diseño | Corrección |
|-------|---------|-----------------|------------|
| Total calculado en el cliente | El comprador paga 1 EUR por un carrito de 80 EUR | El SPA es tratado como fuente de precio | Recalcular en servidor desde catálogo; la pasarela recibe solo ese monto |
| Callback de pago sin verificar origen | Pedidos marcados `paid` sin cobro real | Confianza en la URL del webhook | Firma o mTLS; rechazo y métrica `payment_callback_rejected_total` |
| PAN cifrado en Postgres | Alcance PCI inmanejable; soporte “ve la tarjeta” | Se confundió cifrado en reposo con tokenización | Campos hospedados de la pasarela; el marketplace guarda un token |
| Secreto de pasarela en git o en staging=prod | Rotación imposible; un PR lee la clave de cobro | El CI es almacén de larga vida | Bóveda, secretos por entorno, gate que falla el build, rotación con evidencia |
| Worker de correo con rol de administrador | Un job comprometido escribe precios o consulta Payments | Identidad de servicio copiada del monolito | Cuenta de workload con alcance mínimo; el worker no alcanza la pasarela |
| `OrderPlaced` con dirección y token | Marketing y logs ven PII y dato de pago | El evento se usó como dump del pedido | Payload mínimo: ids, montos, estados; `shippingId`; token fuera del bus |

<!-- figura: Error: worker de correo con rol de administrador -->
```mermaid
flowchart LR
  spa[SPA]
  checkout[API Checkout]
  catalogo[Catalogo de confianza]
  pasarela[Pasarela]
  spa -->|sku y qty| checkout
  checkout -->|relee precio| catalogo
  checkout -->|monto recalculado| pasarela
  spa -.->|amount del cliente| checkout
```

La flecha punteada es el error: el `amount` que envía el SPA no autoriza el cobro. Checkout relee precio y stock, recalcula y solo entonces habla con la pasarela. El Capítulo 13 medirá callbacks rechazados; este capítulo exige que el rechazo exista.

> **Detén y diseña.** Elige **un** error de la tabla. Escribe el activo (monto, token, PII o secreto), el control que faltaba y la evidencia que un auditor pediría el lunes (test, log, gate de CI o mini-ADR). Sin payloads ni pasos de evasión.

### Recalcular el total y no fiarse del SPA

El navegador no es un límite de confianza. Un comprador, un script o un intermediario puede alterar el JSON del carrito. Si Checkout cobra el `amount` recibido, la categoría T de STRIDE ya está abierta. El síntoma en soporte es una disputa: “pagué lo que me mostró la web”. El síntoma en finanzas es un asiento que no cuadra con el catálogo.

La corrección es aburrida y obligatoria. Checkout lee `sku` y cantidad, obtiene el precio vigente del catálogo de confianza, aplica cupón con reglas de servidor y envía a la pasarela solo ese monto. Un test de integración manda un `amount` distinto y espera rechazo o recálculo, nunca un cobro al precio del cliente. La evidencia es el log de auditoría con `orderId` y `amount` enviado, sin PAN. El laboratorio que “confía en HTTPS” no cierra CHK-T-01: TLS protege el tránsito; no convierte al SPA en dueño del precio.

### Tokenizar; no cifrar el PAN en casa

El anti-ejemplo C del laboratorio describe la tentación: columnas `pan_encrypted` y `cvv_encrypted`, clave en un `.env`, pantalla de soporte “ver tarjeta”. PCI DSS aplica si se almacena, procesa o transmite el dato de tarjetahabiente. Cifrar en reposo no saca backups, réplicas, DBA ni el proceso que descifra. El CVV no se almacena. Un evento `OrderPlaced` con el PAN, aunque vaya cifrado, sigue siendo dato de tarjeta en el bus. El restore del Capítulo 7 ampliaría el incidente.

La corrección de alcance es tokenización: el comprador introduce la tarjeta en el componente de la pasarela; el marketplace recibe un token o `paymentIntentId`. Checkout envía importe, moneda, `orderId` e identidad. Nadie de soporte consulta la tarjeta porque el dato no existe. Si un legado aún recibe PAN, se documenta el alcance como restricción y el plan de salida hacia la pasarela, no un cifrado propio.

### Secretos, identidades y el evento gordo

Tres errores viajan juntos. La clave `PAYMENTS_API_KEY` en el README o compartida entre staging y producción impide rotar y convierte un PR en un cobro. El worker de notificaciones con rol de administrador convierte un fallo de correo en un incidente de privilegio (categoría E). El evento `OrderPlaced` con calle, teléfono y token convierte el bus en una copia no inventariada (Capítulo 6 y GDPR de la sección 6).

La corrección es de identidad y de esquema. Secretos en almacén, inyección en runtime, dos generaciones durante la ventana de rotación, gate de CI que falla si el secreto aparece en el diff. Personas, servicios y automatización no comparten credencial. El worker publica correo; no crea `PaymentIntent`. El evento lleva ids y estados; la dirección se resuelve por `shippingId` en el consumidor que de verdad entrega. El agente del Capítulo 11 hereda la misma regla: si el campo no está en la finalidad de soporte, no entra al prompt.

El modelo STRIDE del laboratorio no está cerrado si la tabla tiene ocho filas y el diagrama sigue mostrando el PAN como dato almacenado, o si el gate de secretos es un aviso. Evidencia, dueño y fecha de revisión convierten el taller en backlog.

## Resumen del capítulo

1. La seguridad es un atributo de calidad: DevSecOps la incorpora al ciclo de diseño, build y operación, no al final.
2. Seguridad por diseño reduce superficies, aplica mínimo privilegio y exige evidencia; la arquitectura restringe lo que el código puede “arreglar después”.
3. STRIDE ligero revisa el checkout por categorías de amenaza y empareja cada una con control y evidencia; no es un taller de exploits.
4. Shift-left (SAST, DAST, SCA) y la cadena de suministro (SBOM, firmas, lockfiles) adelantan defectos; no sustituyen el recálculo de precios en servidor.
5. Los secretos viven en un almacén auditado, se inyectan en runtime y se rotan; el CI deja evidencia (gate en verde, fecha, actor) y es una identidad privilegiada.
6. Personas, servicios y automatización tienen identidades distintas; autorización en destino y roles estrechos para soporte.
7. Zero trust entre servicios: mTLS o equivalente, políticas de red y nada de confianza por “estar en la VPC”.
8. PCI DSS se aborda dejando el PAN fuera del sistema (tokenización y pasarela); cifrar el PAN en Postgres no reduce el alcance. GDPR exige minimización, retención e inventario de campos (email, dirección, token, logs, eventos) para exportar o borrar.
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
   Lista secretos, PII, montos, tokens de pago e identidades. Completa la tabla de campos (email, dirección, token de pago, logs, eventos) con finalidad, TTL y base legal a alto nivel. Señala explícitamente **qué no se almacena** (PAN, CVV).

3. **Tabla STRIDE**  
   Completa al menos **ocho** filas (una por categoría y dos extras en T o E). Cada fila: amenaza en lenguaje de negocio, control, evidencia, dueño.

4. **Cadena de suministro y CI**  
   Indica dónde viven SAST, SCA, detección de secretos y firma de imagen. Define un gate que **rompe** el build (por ejemplo: secreto detectado o dependencia crítica sin parche acordado). Describe la evidencia de **una** rotación de secreto (sin el valor).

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
- [ ] El inventario nombra email, dirección, token de pago, logs y eventos con finalidad y TTL.
- [ ] Hay evidencia de rotación de un secreto (fecha, actor, gate), nunca el valor.
- [ ] Si el dominio toca PAN, la propuesta es tokenización, no cifrado local.

Entrega sugerida: `imagenes/lab09-stride-checkout.md` con diagrama Mermaid, tabla STRIDE y políticas en viñetas.

### Ejemplo A — Checkout del marketplace (referencia)

**Contexto**: marketplace B2C con SPA, API Checkout, PostgreSQL de pedidos, cola de eventos y pasarela externa con campos hospedados (el comprador no teclea la tarjeta en el origen del marketplace).

<!-- figura: Laboratorio A: checkout con campos hospedados -->
```mermaid
%% bw
%%{init: {'theme': 'base', 'themeVariables': {
  'background': '#ffffff',
  'primaryColor': '#ffffff',
  'primaryTextColor': '#000000',
  'primaryBorderColor': '#000000',
  'secondaryColor': '#ffffff',
  'secondaryTextColor': '#000000',
  'secondaryBorderColor': '#000000',
  'tertiaryColor': '#ffffff',
  'tertiaryTextColor': '#000000',
  'tertiaryBorderColor': '#000000',
  'lineColor': '#000000',
  'textColor': '#000000',
  'mainBkg': '#ffffff',
  'nodeBorder': '#000000',
  'clusterBkg': '#ffffff',
  'edgeLabelBackground': '#ffffff'
}}}%%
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
  classDef bw fill:#ffffff,stroke:#000000,stroke-width:1.5px,color:#000000
  class comprador,spa,api,pagos,db,bus bw
  linkStyle default stroke:#000000,stroke-width:1.5px
```

**Fila STRIDE (T)**: el SPA envía un `amount` distinto al catálogo. Control: Checkout recalcula a partir de `sku` y precios vigentes; la pasarela recibe solo ese monto. Evidencia: test de integración y log de auditoría con `orderId` y `amount`.

**Fila STRIDE (S)**: un callback de pago sin autenticación. Control: verificación de firma o mTLS según el contrato de la pasarela; rechazo y alerta si falla. Evidencia: métrica de callbacks rechazados (Capítulo 13) y log sin cuerpo sensible.

**Gate CI**: SCA en dependencias del adaptador Payments; secreto `PAYMENTS_API_KEY` no puede aparecer en el diff. **PCI**: no hay tabla de tarjetas. **GDPR**: dirección de envío no viaja en el evento público `OrderPlaced`; va un `shippingId` interno.

**Inventario (extracto de A).** Email: contrato, vida de la cuenta, máscara en logs. Dirección: contrato, pedido + disputa, `shippingId` en el bus. Token de pago: contrato, hasta disputa, fuera de logs. Logs: 14–30 días, sin PAN. Eventos: payload mínimo. **Rotación:** `payments-api-key` cada 90 días; evidencia = log del almacén + `secretScan: pass` + cobro de prueba en staging.

Sustituye por tu flujo real. Si aún recibes el PAN en origen propio, documenta el alcance PCI como **restricción** y propone tokenización, no cifrado local.

### Ejemplo B — Pasarela interna de un banco (STRIDE de transferencias)

**Contexto.** Banca minorista. El cliente ordena una transferencia desde la app. Sistemas propios: app, API de canales, motor de transferencias, core de cuentas, libro de movimientos. Un procesador externo liquida hacia otras entidades. Activos: sesión, IBAN origen y destino, importe, saldo, segundo factor, asiento en el ledger.

<!-- figura: Laboratorio B: STRIDE de transferencias bancarias -->
```mermaid
flowchart LR
  cliente[Cliente]
  app[App banca]
  api[API canales]
  motor[Motor transferencias]
  core[(Core cuentas)]
  libro[(Ledger)]
  cliente --> app --> api --> motor
  motor --> core
  motor --> libro
```

**Límites de confianza.** La app no autoriza el cargo. El API autentica al cliente. El motor recalcula comisiones y límites. El core es dueño del saldo. El ledger es dueño del asiento. El procesador externo no escribe el saldo.

| STRIDE | Amenaza de negocio | Control de diseño | Evidencia |
|--------|--------------------|-------------------|-----------|
| **S** | Orden con sesión robada; callback de liquidación que no viene del procesador | MFA en transferencia; firma o mTLS del aviso externo; caducidad de sesión | Logs de auth sin secretos; callbacks rechazados |
| **T** | Importe o IBAN destino alterados en el cliente | El motor relee destino e importe; el core autoriza saldo; idempotencia por `transferId` | Test de integración; auditoría de monto e IBAN |
| **R** | “Yo no ordené esa transferencia” | Auditoría inmutable: quién, cuándo, dispositivo, `transferId`, resultado del segundo factor | Traza correlacionada (Capítulo 13) |
| **I** | IBAN y saldo en logs de error o en un evento de marketing | Minimización; máscara de IBAN; tópico de marketing sin saldo | Revisión de esquemas |
| **D** | Ráfaga de transferencias o core lento que deja asientos a medias | Timeouts, cola, estado `pending`; no marcar ejecutada si el core no confirmó | SLI de disponibilidad; transferencias `pending` |
| **E** | Un rol de oficina ejecuta transferencias masivas; el job de extractos escribe el ledger | RBAC estrecho; identidad de servicio; aprobación dual por encima de umbral | Revisión de roles; alerta de acción privilegiada |

**Inventario (extracto).** IBAN propio: contrato, vida de la cuenta. IBAN destino de una orden: contrato, retención de la transferencia + plazo de disputa. Saldo: no va a logs. Logs: 30 días, IBAN enmascarado. Evento `TransferPosted`: ids, importe, estado; sin documento de identidad.

**Identidad.** Cliente != operador de oficina != `service:transfer-engine` != job de extractos. El motor puede `ledger:Post`; extractos solo lee. Zero trust: el core rechaza un cargo que no venga del motor, aunque el paquete esté en la red interna.

**Qué sí entregar.** Diagrama con límites, ocho filas STRIDE de **transferencias**, inventario con TTL, identidades separadas, párrafo de que el banco no guarda secretos de canal en git, y evidencia de rotación de la clave del procesador. Solo defensa: controles, no pruebas de intrusión.

**Callback de liquidación y estado `pending`.** El procesador externo avisa minutos después, a veces duplicado. El motor persiste `transferId`, `providerRef` y el importe releído **antes** de esperar el aviso. El callback se autentica (firma o mTLS) antes de tocar el ledger. Un aviso sin fila puente va a cuarentena. El segundo aviso con el mismo `providerRef` no vuelve a debitar. Si el core no confirmó el saldo, la transferencia sigue `pending`.

| Control | Evidencia | Dueño |
|---------|-----------|-------|
| MFA en la orden; sesión de corta vida | Logs de auth sin secretos | Canales |
| Motor relee IBAN destino e importe | Test de integración; auditoría de monto | Transferencias |
| Callback firmado; huérfanos en cuarentena | Métrica de callbacks rechazados | Transferencias + operaciones |
| Core rechaza cargo que no viene del motor | Identidad de servicio | Core |

**Rotación.** Cadencia didáctica: 90 días, y menos de 1 h tras un hallazgo en CI. Ventana de dos generaciones. Evidencia: identificador del secreto (nunca el valor), fecha, actor, `secretScan: pass` y una transferencia de prueba en staging. Staging no comparte clave con producción. El IBAN no es etiqueta de métrica; el saldo no va a logs; `TransferPosted` lleva ids, importe y estado. Un callback huérfano es incidente de dinero (Capítulo 13).

### Ejemplo C — Anti-ejemplo: PAN cifrado en tu Postgres “porque AES”

Entregables **inválidos**. Solo defensa y diseño: aquí se describe el fallo de arquitectura y el control correcto (tokenización), no cómo extraer datos ni cómo eludir un WAF.

**Anti-entrega 1: tabla `cards`.** Columnas `pan_encrypted`, `cvv_encrypted`, `expiry`. El equipo argumenta cifrado en reposo con AES y clave en un `.env`. Checkout lee el PAN para “reintentar el cobro”. Soporte tiene una pantalla “ver tarjeta” enmascarada. **Qué no entregar:** esquema con PAN o CVV; captura de tarjeta en el origen del marketplace; logs con el número “porque va cifrado en disco”.

**Por qué falla.** PCI DSS aplica si almacenas, procesas o transmites datos de tarjetahabientes. Cifrar el PAN en tu PostgreSQL **no** saca el sistema del alcance: la clave, los backups, las réplicas, el DBA y el proceso que descifra siguen en el entorno. El CVV no se almacena. Un AES casero no sustituye tokenización ni reduce el inventario. El evento `OrderPlaced` con el PAN cifrado sigue siendo un dato de tarjeta en el bus. El Capítulo 7 restauraría ese dump: el restore ampliaría el incidente.

**Anti-entrega 2: inventario vacío y retención infinita.** “Guardamos logs 2 años por si acaso”, email y dirección en cada evento, *prompts* de IA con el perfil completo. **Qué no entregar:** TTL ausente; finalidad “analítica” para la dirección de envío; backups fuera del inventario.

**Anti-entrega 3: secretos sin evidencia.** La clave de pasarela rota “cuando alguien se acuerda”. El gate de CI es un aviso. Staging usa la clave de producción. **Qué no entregar:** secreto en el README; rotación sin fecha ni actor; mismo secreto en todos los entornos.

**Cómo corregirlo.**

1. Tokenización: el comprador introduce la tarjeta en el componente de la pasarela; el marketplace guarda un token o `paymentIntentId`.
2. Checkout envía importe, moneda, `orderId` e identidad; nunca persiste PAN ni CVV.
3. Inventario de la sección 6 con finalidad, TTL y minimización; `OrderPlaced` sin dirección ni token.
4. Secretos en almacén, rotación con ventana de dos generaciones y evidencia en CI.
5. STRIDE del checkout (ejemplo A) o de transferencias (ejemplo B) con controles preventivos y evidencia.
6. Si un legado aún recibe PAN, documentar el alcance PCI como restricción y el plan de salida hacia la pasarela, no un “cifrado propio”.

**Qué sí entregar, en una frase.** Tokenización, inventario con TTL, STRIDE con evidencia, rotación auditable y ningún PAN en Postgres, logs o eventos.

## Glosario

| Término | Definición breve |
|---------|------------------|
| **Autorización** | Decisión de si una identidad puede ejecutar una acción sobre un recurso. |
| **Cadena de suministro de software** | Recorrido de código, dependencias, pipeline y artefactos hasta producción. |
| **DAST** | Prueba de seguridad sobre la aplicación en ejecución, habitualmente en staging. |
| **DevSecOps** | Integración de controles y evidencias de seguridad en el ciclo de entrega. |
| **Identidad de servicio** | Credencial de un workload, distinta de la del usuario final. |
| **Inventario de datos** | Lista de campos personales con finalidad, TTL, base legal a alto nivel y copias. |
| **mTLS** | TLS mutuo: cliente y servidor se autentican con certificados. |
| **Mínimo privilegio** | Conceder solo los permisos necesarios, el tiempo necesario. |
| **PAN** | Número de cuenta de tarjeta; el marketplace no debe almacenarlo si usa pasarela. |
| **PCI DSS** | Estándar de seguridad para datos de tarjetahabientes; aquí, restricción de alcance. |
| **PII / datos personales** | Información sobre una persona identificable (cuenta, dirección, pedidos). |
| **Responsable del tratamiento** | Quién determina fines y medios del tratamiento de datos personales. |
| **Retención** | Plazo máximo de conservación de un dato; pasado el plazo, borrar o anonimizar según obligación. |
| **Rotación de secretos** | Sustituir una credencial por otra y revocar la anterior, con evidencia auditable. |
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

**Anterior:** [Capítulo 11](capitulo_11.md) — Arquitecturas para IA, agentes y automatización

**Siguiente:** [Capítulo 13](capitulo_13.md) — Observabilidad, confiabilidad y calidad continua
