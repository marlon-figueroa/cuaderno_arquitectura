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

En un **marketplace B2C** el checkout concentra dinero, identidad, datos de envío y reputación de vendedores. Un fallo de diseño aquí es fraude, filtración, disputa de cobro o incumplimiento. Este capítulo usa el checkout como hilo conductor. Cualquier agente o automatización del Capítulo 8 que toque pedidos, precios o reembolsos hereda las mismas reglas de identidad que un humano de soporte.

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
| **R** | ¿Podemos demostrar quién hizo qué? | “Yo no autoricé el reembolso”; disputa de cobro sin rastro | Auditoría inmutable de cobros y reembolsos; correlación con `orderId` | Traza y log de auditoría (Capítulo 10) |
| **I** | ¿Qué datos sobran en logs, backups o respuestas? | Dirección y teléfono en logs de error; ficha de cliente en un evento público | Minimización; mascarado en logs; cifrado en tránsito y en reposo; tópicos de eventos con clasificación | Revisión de esquemas de log y de eventos |
| **D** | ¿Qué saturación tumba el checkout? | Reintentos agresivos al cobro; cola llena; dependencia lenta | Timeouts, Circuit Breaker, cuotas, degradación (catálogo sí, cobro no) | SLI de disponibilidad y latencia (Capítulo 10) |
| **E** | ¿Un rol de soporte o un servicio puede hacer de más? | Agente de soporte liquida a otra cuenta; worker publica precios | RBAC; identidad de servicio; separación de entornos; aprobación dual en reembolsos altos | Revisión de roles; alertas de acciones privilegiadas |

La tabla se **mantiene viva** cuando cambia el flujo: un agente de IA (Capítulo 8), una app móvil o un nuevo procesador de pago.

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

## 4. Identidad, mínimo privilegio y separación de roles

Identidad responde “quién es”. Autorización responde “qué puede hacer”. En el marketplace hay **tres familias** de identidades que no deben mezclarse:

| Familia | Ejemplos | Autorización típica |
|---------|----------|---------------------|
| **Personas** | Comprador, vendedor, agente de soporte, finanzas | OIDC / sesión; RBAC o ABAC; MFA en roles privilegiados |
| **Servicios** | API Checkout, worker de notificaciones, servicio de catálogo | Identidad de workload (certificado, cuenta de servicio); alcances mínimos |
| **Automatización** | Pipeline de CI, job de rotación, agente interno (Capítulo 8) | Credenciales de corta vida; entornos separados; sin acceso interactivo a producción |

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

Timeouts, reintentos y Circuit Breaker (Capítulo 1) limitan saturación. Un breaker abierto hacia la pasarela **falla de forma segura**: no marca el pedido como pagado, emite `PaymentFailed` (Capítulo 4) y deja el cobro recuperable. Un error no se convierte en cobro duplicado ni en pedido regalado. La idempotencia (`Idempotency-Key` u `orderId`) cubre integridad (T de STRIDE); medir duplicados es del Capítulo 10.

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

El marketplace suele ser **responsable** del tratamiento de la cuenta; la pasarela, **encargada** o responsable independiente según contrato. El código debe no enviar más PII de la necesaria para el cobro. No se documentan técnicas para eludir auditorías ni “anonimizar” con hashes reversibles: se cumple el espíritu de la norma (el Capítulo 12 retoma adopción).

## 7. Gobierno de controles y backlog de seguridad

Un modelo de amenazas sin dueño caduca. DevSecOps conecta el diseño con el flujo de trabajo del equipo:

- Cada amenaza priorizada es un ítem con `id`, control, evidencia, equipo y fecha de revisión.
- Los **gates** de CI (SCA en umbral acordado, SAST en reglas pactadas, detección de secretos) son criterios de aceptación, no un informe opcional.
- Los cambios de flujo de pago (nueva pasarela, nuevo país, cobro en dos pasos) **reabren** STRIDE; no se tratan como un ticket de integración más.
- Incidentes y *near misses* alimentan el modelo: un webhook mal configurado en staging es una amenaza S que casi llega a producción.
- El Capítulo 10 medirá si los controles de disponibilidad (D) y la auditoría (R) funcionan; este capítulo define *qué* debe existir.

Trade-off: más controles suben latencia y fricción (3-D Secure puede bajar conversión y subir integridad). Se registra en mini-ADR (Capítulo 2) con producto y fraude. En campañas 11.11 no se “apaga la seguridad”: se acuerda un perfil de riesgo y se observa (Capítulo 10).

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

**Fila STRIDE (S)**: un callback de pago sin autenticación. Control: verificación de firma o mTLS según el contrato de la pasarela; rechazo y alerta si falla. Evidencia: métrica de callbacks rechazados (Capítulo 10) y log sin cuerpo sensible.

**Gate CI**: SCA en dependencias del adaptador Payments; secreto `PAYMENTS_API_KEY` no puede aparecer en el diff. **PCI**: no hay tabla de tarjetas. **GDPR**: dirección de envío no viaja en el evento público `OrderPlaced`; va un `shippingId` interno.

Sustituye por tu flujo real. Si aún recibes el PAN en origen propio, documenta el alcance PCI como **restricción** y propone tokenización, no cifrado local.

## Glosario

| Término | Definición breve |
|---------|------------------|
| **Autorización** | Decisión de si una identidad puede ejecutar una acción sobre un recurso. |
| **Cadena de suministro de software** | Recorrido de código, dependencias, pipeline y artefactos hasta producción. |
| **DAST** | Prueba de seguridad sobre la aplicación en ejecución, habitualmente en staging. |
| **DevSecOps** | Integración de controles y evidencias de seguridad en el ciclo de entrega. |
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
