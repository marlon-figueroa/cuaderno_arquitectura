---
chapter: 6
part: cloud_y_operaciones
status: complete
---

# Cap. 6: Arquitectura cloud-native, contenedores y orquestación

## Objetivos de aprendizaje

Al terminar este capítulo deberías poder:

- Explicar **cloud-native** como conjunto de prácticas (no como lista de productos) y relacionarlo con los **doce factores**.
- Contrastar **contenedores** y máquinas virtuales en aislamiento, densidad, arranque e inmutabilidad.
- Razonar sobre **imágenes**, *registries* y artefactos inmutables (etiquetas frente a *digest*).
- Describir **Kubernetes** a nivel arquitectónico: *pods*, *services*, *deployments* y *probes* (sin un tutorial de `kubectl`).
- Decidir cuándo un **service mesh** aporta valor y cuándo es complejidad prematura.
- Dibujar una **vista de despliegue** del marketplace B2C en contenedores, alineada con C4 del [Capítulo 1](capitulo_01.md).

## 1. Cloud-native como prácticas, no como catálogo

**Cloud-native** no significa “corrimos un YAML en un clúster”. Significa diseñar el sistema para **elasticidad**, **automatización**, **observabilidad** y **resiliencia** en una plataforma que trata el cómputo como recurso fungible. La Cloud Native Computing Foundation (CNCF) insiste en empaquetar aplicaciones en contenedores, orquestarlas y operarlas con microservicios débilmente acoplados; el riesgo pedagógico es convertir eso en un checklist: Kubernetes + Prometheus + service mesh = arquitectura moderna.

En este cuaderno, cloud-native es un **conjunto de prácticas** que satisfacen atributos de calidad ([Capítulo 1](capitulo_01.md)):

| Práctica | Atributo que sostiene | Contraejemplo |
|----------|----------------------|---------------|
| Procesos *stateless* y estado en servicios de datos | Escalabilidad horizontal | Sesión de checkout solo en memoria de un pod |
| Despliegue automatizado e inmutable | Disponibilidad, rollback | SSH a la VM y “parchear” en caliente |
| Salud expuesta (*probes*) | Disponibilidad | El orquestador envía tráfico a un proceso colgado |
| Configuración por entorno, secretos fuera de la imagen | Seguridad, portabilidad | Clave de pasarela *hardcoded* |
| Logs, métricas y trazas de serie | Observabilidad ([Capítulo 10](capitulo_10.md)) | “Reproducir en local porque prod no se ve” |

Puedes ser cloud-native en un monolito modular ([Capítulo 3](capitulo_03.md)) si el despliegue es inmutable, el proceso escala y el estado vive fuera. Puedes **no** serlo con veinte microservicios si cada uno se configura a mano y el failover es un runbook de madrugada.

El [Capítulo 7](capitulo_07.md) llevará estas prácticas a funciones, *edge* y plataformas internas. Aquí el foco es: **contenedores + orquestación** como medio, no como fin.

### El marketplace como carga elástica

El catálogo tiene picos (rebajas, campañas). El checkout debe protegerse de esos picos. El worker de envíos tolera más latencia. Cloud-native, en este caso, es poder **replicar** el API de catálogo sin tocar el worker, y poder **desplegar** una versión del BFF sin una ventana de mantenimiento de toda la tienda. Eso es un trade-off de coste (más plano de control) frente a time-to-market y resiliencia.

## 2. Los doce factores aplicados al marketplace

La app de los **doce factores** (Adam Wiggins, Heroku) nació para SaaS en PaaS. Sigue siendo un mapa útil: no es una norma ISO, es un conjunto de disciplina operativa. La tabla traduce cada factor a decisiones del marketplace B2C.

| Factor | Idea | En el marketplace |
|--------|------|-------------------|
| 1. *Codebase* | Un repo (o un repo por servicio) mapeado a un despliegue | Catálogo, checkout y worker no comparten “el zip de prod” |
| 2. *Dependencies* | Declaradas y aisladas | `package-lock` / imagen; no “está en el nodo” |
| 3. *Config* | En el entorno, no en el código | URL del inventario legacy y *feature flags* por *namespace* |
| 4. *Backing services* | Recursos adjuntos por URL | PostgreSQL, cola, Redis, pasarela: intercambiables por config |
| 5. *Build, release, run* | Etapas estrictas | Imagen construida en CI; *release* = imagen + config; *run* = pod |
| 6. *Processes* | Procesos *stateless* | Sesión de carrito en Redis o en el cliente, no en el pod |
| 7. *Port binding* | El proceso se publica por puerto | El contenedor escucha 8080; el *Service* es el DNS interno |
| 8. *Concurrency* | Escalar procesos | Réplicas del API; el worker escala por profundidad de cola |
| 9. *Disposability* | Arranque rápido, apagado elegante | *SIGTERM*: dejar de tomar pedidos y terminar el *in-flight* |
| 10. *Dev/prod parity* | Mismos backing services en espíritu | Cola real (o equivalente) en *staging*, no “un mock eterno” |
| 11. *Logs* | Flujo de eventos a stdout | El recolector del clúster indexa; la app no gestiona archivos |
| 12. *Admin processes* | Tareas de una vez como procesos | Migraciones de esquema como *Job*, no “login al contenedor” |

Tres factores duelen en integraciones reales. **Config**: la ACL hacia el ERP ([Capítulo 5](capitulo_05.md)) necesita endpoints y credenciales distintos por entorno; si eso vive en la imagen, no puedes promover el mismo artefacto. **Disposability**: un checkout que ignora `SIGTERM` corta autorizaciones a medias con la pasarela. **Dev/prod parity**: un mock de webhooks de pago que nunca firma HMAC enseña mal al BFF.

```yaml
# Release = imagen inmutable + config de entorno (no vive en el Dockerfile)
catalogApi:
  image: registry.internal/catalog-api@sha256:9f3c1a
  env:
    DATABASE_URL: postgres://catalog-rw.svc:5432/catalog
    INVENTORY_ACL_URL: http://inventory-acl.svc:8080
    LOG_LEVEL: info
```

Los doce factores no exigen Kubernetes. Exigen que **build**, **release** y **run** sean etapas distintas. Kubernetes es una forma de implementar *run* con réplicas y salud. Un PaaS o un servicio de contenedores gestionado puede ser suficiente; el [Capítulo 7](capitulo_07.md) muestra otra forma (*deploy* por invocación).

## 3. Contenedores frente a VMs: imágenes, registries e inmutabilidad

Una **máquina virtual** virtualiza hardware: kernel propio, arranque de minutos, aislamiento fuerte, densidad menor. Un **contenedor** aísla un proceso (namespaces, cgroups) sobre un kernel compartido: arranque en segundos, imágenes por capas, densidad alta. No es que uno “reemplace” al otro: en la nube, los nodos del clúster **son** VMs (o metal) que ejecutan contenedores.

| Dimensión | VM | Contenedor |
|-----------|----|------------|
| Unidad | Disco + kernel + SO | Proceso + filesystem de imagen |
| Arranque | Minutos (típico) | Segundos |
| Aislamiento | Fuerte (hipervisor) | Bueno, no equivalente a VM |
| Densidad | Menor | Mayor |
| Mutabilidad clásica | *Pets*: se parchean | *Cattle*: se sustituye la imagen |
| Encaja | Isolation de tenant, SO distinto, lift-and-shift | APIs *stateless*, workers, BFF |

El inventario legacy del [Capítulo 1](capitulo_01.md) puede seguir en una VM o un *mainframe* detrás de la ACL. El marketplace nuevo no tiene por qué copiar ese modelo de operación.

### Imagen como artefacto

La imagen es el **binario de despliegue**: código, runtime y dependencias OS mínimas. Buenas prácticas arquitectónicas (no receta de Dockerfile):

- **Una responsabilidad por imagen** alineada al contenedor C4 (API de catálogo distinta del worker de envíos).
- **Usuario no root**, superficie mínima (*distroless* o equivalente): menos CVE, menos “entro y debugueo en prod”.
- **Build en CI**, no en el portátil del último en salir el viernes.
- **Inmutabilidad**: no `apt-get update` dentro del contenedor en ejecución; no montar código de desarrollo en producción.

### Registry y promoción

El **registry** es el repositorio de artefactos (el equivalente a un *artifact repository* para contenedores). Promover “la misma imagen” de *staging* a producción es el factor *build/release/run*: si reconstruyes entre entornos, ya no sabes qué corre.

| Referencia | Ejemplo | Uso |
|------------|---------|-----|
| Etiqueta mutable | `catalog-api:latest` o `:staging` | Solo desarrollo local |
| Etiqueta de *release* | `catalog-api:1.4.2` | Comunicación humana |
| *Digest* | `catalog-api@sha256:9f3c…` | Fuente de verdad en el *Deployment* |

Desplegar por *digest* evita que alguien *pushee* otra imagen con la misma etiqueta. El *scan* de vulnerabilidades en el registry es táctica de seguridad ([Capítulo 9](capitulo_09.md)), no un extra opcional cuando hay pasarela y datos de compradores.

```mermaid
flowchart LR
  ci[Pipeline CI]
  registry[Registro de imagenes]
  staging[Namespace staging]
  prod[Namespace produccion]
  ci -->|push digest| registry
  registry -->|mismo artefacto| staging
  registry -->|mismo artefacto| prod
```

## 4. Por qué orquestar (y cuándo no)

**Orquestar** es automatizar colocación, salud, reinicio, escalado y publicación de red de muchos contenedores. Kubernetes se volvió el estándar de facto; no es la única orquestación (ECS, Nomad, Cloud Run, App Service). A nivel arquitectónico, orquestas cuando el coste de **no** hacerlo supera el coste del plano de control.

| Problema | Lo que aporta la orquestación | Si no orquestas |
|----------|-------------------------------|-----------------|
| Un proceso muere a las 3:00 | Reinicio, *reschedule* | Alerta y persona |
| Pico de catálogo | Más réplicas del Deployment | VM grande “por si acaso” |
| Nueva versión | *Rolling update* / canary | Ventana de mantenimiento |
| Nodo enfermo | Evacuar pods | Recuperación artesanal |
| DNS interno entre APIs | *Service* estable | IPs en configs |

**Cuándo no** (todavía): un equipo pequeño, un monolito modular, un PaaS que ya da salud y *rollback*, o una carga que encaja en *serverless* ([Capítulo 7](capitulo_07.md)). Adoptar Kubernetes “porque es el currículum” añade API de plataforma, redes, almacenamiento y un modelo mental nuevo. El trade-off es el mismo del [Capítulo 3](capitulo_03.md): no particiones operativas antes de tener dolor real de despliegue.

La pregunta de diseño no es “¿Kubernetes sí o no?”. Es: **¿quién es dueño del *run*?** Si la respuesta es “cada squad con un *Deployment* y un SLO”, el orquestador es el lenguaje común. Si la respuesta es “un único artefacto en un PaaS”, quizá no necesitas exponer *pods* al equipo de checkout.

**Un solo Deployment basta** cuando el monolito modular del [Capítulo 3](capitulo_03.md) aún comparte ciclo de vida, el pico se absorbe con réplicas de *ese* artefacto y no hay un SLO distinto para catálogo frente a checkout. Tres Deployments el día uno son el mismo error que microservicios prematuros: particionas operación antes de tener dolor de *release*. El laboratorio te pide justificar el recorte, no dibujar un clúster de catálogo.

> **Detén y diseña.** Con el C4 del Capítulo 1: ¿cuántos Deployments justificas **hoy** (uno, dos, tres)? Escribe el dolor de *release* que te obliga a partir, o declara que un artefacto basta.

## 5. Kubernetes a nivel arquitectónico

Este apartado nombra primitivas como **estructuras**, no como comandos. Un *cluster* es un conjunto de nodos que ejecutan *pods*. Tú no “eliges el nodo” salvo excepciones (GPU, *taints*); declaras el estado deseado y el plano de control converge.

### Pod, ReplicaSet y Deployment

Un **Pod** es la unidad de despliegue: uno o más contenedores que comparten red y volúmenes, colocados juntos. En el marketplace, un pod de API suele ser **un** contenedor de aplicación; el sidecar aparece cuando hay mesh o un agente de telemetría.

Un **Deployment** declara: “quiero *N* réplicas de esta imagen, reemplazables”. Encapsula la estrategia de actualización. El ReplicaSet es el detalle de implementación; el arquitecto razona en Deployments (o en *Jobs* para lotes).

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: catalog
          image: registry.internal/catalog-api@sha256:9f3c1a
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /health/live
              port: 8080
            periodSeconds: 15
```

Tres réplicas no son “alta disponibilidad” por sí solas: si las tres están en una zona y la zona cae, el escenario de calidad del [Capítulo 1](capitulo_01.md) no se cumple. La topología (zonas, *PodDisruptionBudget*) es parte de la vista de despliegue.

### Service e Ingress

Un **Service** da un nombre DNS estable (`catalog-api.svc`) y un conjunto de endpoints (pods *ready*). El BFF no conoce IPs. Tipos habituales: *ClusterIP* (interno), *LoadBalancer* / **Ingress** (borde HTTP). El Ingress es el primo del API Gateway del [Capítulo 5](capitulo_05.md): a veces el gateway **es** un Deployment detrás del Ingress; a veces el Ingress + *policies* cubren TLS y enrutado y el gateway de producto vive más arriba.

No confundas **Service** de Kubernetes con “microservicio”. El primero es un objeto de red; el segundo es un límite de equipo y de despliegue ([Capítulo 3](capitulo_03.md)).

### Probes: listo, vivo, arrancando

Las **probes** son tácticas de disponibilidad:

| Probe | Pregunta | Si falla |
|-------|----------|----------|
| *Readiness* | ¿Puedo recibir tráfico? | Se saca del Service; no se mata el pod |
| *Liveness* | ¿Estoy irrecuperable? | Se reinicia el contenedor |
| *Startup* | ¿Sigo arrancando? | Retrasa liveness (útil si el runtime es lento) |

Un error clásico: *liveness* que consulta la base de datos. Si PostgreSQL tiembla, Kubernetes mata y reinicia APIs, amplificando el incidente. *Readiness* puede depender de dependencias críticas del checkout; *liveness* debería detectar **deadlock** del proceso, no un *timeout* del ERP legacy.

```typescript
app.get("/health/live", (_req, res) => {
  res.status(200).send("ok");
});

app.get("/health/ready", async (_req, res) => {
  const dbOk = await pingDatabase();
  if (!dbOk) return res.status(503).send("not-ready");
  res.status(200).send("ready");
});
```

El worker de la cola: *readiness* falso mientras no pueda consumir; no lo pongas detrás del mismo Service que el API síncrono.

```mermaid
flowchart TB
  ingress[Ingress TLS]
  svcApi[Service catalog-api]
  podA[Pod replica A]
  podB[Pod replica B]
  podC[Pod no ready]
  ingress --> svcApi
  svcApi --> podA
  svcApi --> podB
  svcApi -.-> podC
```

### Config, secretos y estado

*ConfigMap* y *Secret* materializan el factor 3. Los secretos en etcd no son un vault: para pasarela de pago y claves HMAC de webhooks ([Capítulo 5](capitulo_05.md)), el patrón maduro es un gestor de secretos y rotación, no un YAML en Git. El estado (PostgreSQL de pedidos, Redis de carrito, cola) suele ser **servicio gestionado** fuera del clúster o un operador con persistencia; tratar la base como un pod efímero sin plan de *backup* es un anti-patrón.

## 6. Service mesh como opción, no como requisito

Un **service mesh** (Istio, Linkerd, Cilium service mesh, etc.) inserta un plano de datos —habitualmente *sidecar* o eBPF— entre tus pods: mTLS, reintentos, *timeouts*, *circuit breaking*, *traffic splitting* y métricas de enlace. Es tentador porque promete “resiliencia sin tocar el código”.

También introduce: otra API, otra causa de latencia, certificados, políticas opacas y un equipo que debe entender el mesh **además** de la app. Muchos marketplaces operan años con Ingress, *timeouts* en el cliente HTTP, *probes* y un API Gateway. El mesh no es el siguiente paso obligatorio después de “ya tenemos Kubernetes”.

> **Detén y diseña.** Si tu dolor actual es “no vemos trazas”, ¿invertirías primero en OpenTelemetry o en un sidecar? Una frase, con el coste que pagas.

| Necesidad | ¿Mesh? | Alternativa más simple |
|-----------|--------|------------------------|
| TLS de borde | No | Ingress / Gateway |
| mTLS este-oeste entre muchos servicios | Candidato | Mesh o mTLS en la app ([Capítulo 9](capitulo_09.md)) |
| Canary 5 % / 95 % | Candidato | Gateway, *flag* o dos Services |
| Reintentos HTTP genéricos | Cuidado | Reintentos en el cliente **con idempotencia** |
| Observabilidad L7 entre 40 servicios | Candidato | OpenTelemetry en proceso primero |
| Tres Deployments y un worker | Prematuro | Service + Ingress |

Los reintentos en el mesh **sin** idempotencia duplican `POST /v1/orders` ([Capítulo 5](capitulo_05.md)). El mesh no entiende de *Idempotency-Key*. Igual que el Circuit Breaker del [Capítulo 1](capitulo_01.md), los *timeouts* y reintentos son tácticas: hay que acotarlas al contrato.

```mermaid
flowchart LR
  bff[BFF]
  sidecarA[Sidecar opcional]
  api[Catalog API]
  sidecarB[Sidecar opcional]
  bff --> sidecarA
  sidecarA -->|mTLS| sidecarB
  sidecarB --> api
```

Criterio de adopción: más de un puñado de servicios síncronos, requisito explícito de mTLS uniforme, y un equipo de plataforma que opere el plano de control. Si el dolor es “no vemos trazas”, invierte en instrumentación, no en sidecar. El [Capítulo 9](capitulo_09.md) cubrirá identidad de servicio; el [Capítulo 10](capitulo_10.md), la telemetría.

## 7. Vista de despliegue del marketplace

El [Capítulo 1](capitulo_01.md) distinguió vistas de módulos, de componentes y de **despliegue**. En contenedores, la vista de despliegue responde: qué imagen, cuántas réplicas, qué *Service*, qué datos, qué zona, qué *namespace*.

![Figura 6.1 — El registro entrega imagenes por digest al cluster; Ingress y Services publican Web, API y Worker con probes; PostgreSQL y la cola viven como backing services.](imagenes/fig06_despliegue_contenedores.svg)

### Mapeo C4 contenedor → Kubernetes

| Contenedor C4 (Cap. 1) | Carga en el clúster | Notas |
|------------------------|---------------------|-------|
| SPA Web | Deployment estático o CDN | A menudo **fuera** del clúster (CDN); si no, Nginx/unipack |
| BFF / API HTTP | Deployment + Service + Ingress | *Readiness* a BD y ACL |
| Worker de envíos | Deployment (o *consumer* HPA) | Escala por métrica de cola, no por CPU sola |
| PostgreSQL | Servicio gestionado | *Backup*, multi-AZ; no un pod olvidado |
| Cola de eventos | Servicio gestionado o clúster dedicado | El [Capítulo 4](capitulo_04.md) define el contrato, no el YAML |
| ACL inventario | Deployment interno | *Timeouts* agresivos; *circuit breaker* |

*Namespaces* (`staging`, `prod`, a veces por dominio) aíslan config y cuotas. No son *bounded contexts* por arte de magia: un namespace `checkout` que importa secretos de catálogo “por comodidad” reproduce el acoplamiento del monolito.

### Escalado y actualizaciones

- **HPA** (Horizontal Pod Autoscaler): réplicas según CPU, RPS o profundidad de cola. El catálogo escala distinto que el checkout (proteger el camino de dinero).
- **Rolling update**: *maxUnavailable* / *maxSurge* y *PodDisruptionBudget* para no dejar el checkout en cero pods durante un *drain*.
- **Canary**: una revisión recibe 5 % del tráfico; el mesh o el gateway cortan si el error rate sube.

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
  usuario[Comprador]
  cdn[CDN SPA]
  ing[Ingress]
  bff[BFF Deployment]
  cat[Catalog Deployment]
  chk[Checkout Deployment]
  wrk[Worker Deployment]
  pg[(PostgreSQL)]
  cola[Cola]
  acl[ACL Deployment]
  usuario --> cdn
  usuario --> ing --> bff
  bff --> cat
  bff --> chk
  chk --> pg
  chk --> acl
  chk --> cola --> wrk
  classDef bw fill:#ffffff,stroke:#000000,stroke-width:1.5px,color:#000000
  class usuario,cdn,ing,bff,cat,chk,wrk,pg,cola,acl bw
  linkStyle default stroke:#000000,stroke-width:1.5px
```

Esta vista no sustituye el mapa de APIs del [Capítulo 5](capitulo_05.md): una es **contratos**, la otra es **dónde corren**. Ambas deben nombrarse juntas en una mini-ADR cuando cambias de VM a clúster o de un Deployment a cinco.

## 8. Operar el *run*: coste, equipos y camino al serverless

Orquestar bien es un problema de **gobierno** tanto como de YAML. Cada Deployment nuevo es una unidad que pide SLO, alertas, *pipeline* y alguien despierto cuando el *probe* falla. El [Capítulo 3](capitulo_03.md) avisaba de microservicios prematuros; el síntoma en este capítulo es el “diagrama de cajas Kubernetes” con más servicios que personas.

Trade-offs que conviene dejar escritos:

| Decisión | Ganas | Pagas |
|----------|-------|-------|
| Clúster propio (EKS/GKE/AKS o *on-prem*) | Control, densidad | Plano de control, *upgrades*, red |
| PaaS de contenedores | Menos operación de nodos | Menos primitivas, *vendor* |
| Un Deployment (monolito modular) | Operación simple | Escalado homogéneo |
| Varios Deployments | Escalado y *release* independientes | Malla de *Services*, contratos |
| Mesh desde el día uno | mTLS uniforme (en teoría) | Complejidad antes de tráfico real |
| Datos en el clúster | Latencia, un solo proveedor | Estado, *backup*, *upgrades* dolorosos |

El coste cloud no es solo el nodo: imágenes grandes, réplicas ociosas, *LoadBalancers* por ambiente, *logs* sin retención. Elasticidad mal gobernada es la factura de las rebajas **y** del fin de semana vacío.

Hacia el [Capítulo 7](capitulo_07.md): cargas esporádicas (generar factura PDF, *webhooks* de partner con *burst*) pueden salir del Deployment siempre-encendido hacia funciones. El worker de envíos puede quedarse en el clúster si el *throughput* es continuo. Cloud-native no obliga a un único runtime.

```typescript
interface RuntimePort {
  kind: "deployment" | "job" | "function";
  sla: { p95ms: number; availability: string };
}

const catalog: RuntimePort = {
  kind: "deployment",
  sla: { p95ms: 300, availability: "99.9%" },
};
```

Ese tipo no existe en Kubernetes: existe en tu cuaderno de decisiones. El orquestador ejecuta; la arquitectura elige **qué** merece un Deployment.

## Resumen del capítulo

1. **Cloud-native** es elasticidad, automatización, salud y observabilidad; no un catálogo de logos CNCF.
2. Los **doce factores** disciplinan *config*, procesos *stateless*, *build/release/run* y desechabilidad; aplican al marketplace sin exigir un clúster.
3. Los **contenedores** densifican y aceleran el arranque; las **VMs** siguen aislando nodos y sistemas legacy.
4. La **imagen** es el artefacto; el **registry** y el *digest* permiten promover lo mismo que se probó.
5. **Orquestar** automatiza colocación, salud y *releases*; no es obligatorio para un PaaS o un monolito pequeño.
6. En Kubernetes, razona con **Pod**, **Deployment**, **Service** e **Ingress**; no confundas Service con microservicio.
7. Las **probes** separan “no mandes tráfico” (*readiness*) de “reinicia” (*liveness*); no mates pods porque el ERP tiembla.
8. El **service mesh** es opcional: mTLS y *traffic splitting* a escala, no un requisito del primer Deployment.
9. La **vista de despliegue** mapea contenedores C4 a réplicas, backing services y zonas; el mapa de APIs ([Capítulo 5](capitulo_05.md)) es otra vista.
10. Cada Deployment tiene coste de gobierno; el [Capítulo 7](capitulo_07.md) ofrece runtimes por invocación para cargas que no merecen proceso siempre vivo.

## Preguntas de repaso

1. Da un ejemplo de sistema con Kubernetes que **no** sea cloud-native, y uno sin Kubernetes que sí lo sea.
2. ¿Qué rompe el factor *build, release, run* si reconstruyes la imagen entre *staging* y producción?
3. ¿Por qué `catalog-api:latest` es una mala referencia en un Deployment de producción?
4. Compara contenedor y VM en aislamiento y densidad; ¿dónde dejarías el ERP de inventario?
5. ¿Qué problema de calidad cubre un *Service* que no cubre “conocer la IP del pod”?
6. Explica la diferencia entre *readiness* y *liveness* con el checkout y PostgreSQL.
7. ¿Por qué un *liveness* que llama al inventario legacy puede empeorar un incidente?
8. Nombra dos señales de que un service mesh es prematuro en el marketplace.
9. Mapea SPA, API, worker y PostgreSQL a la vista de despliegue: ¿cuáles suelen vivir fuera del clúster y por qué?
10. ¿Qué trade-off documentarías en una mini-ADR al pasar de una VM única a tres Deployments?

## Laboratorio práctico: vista de despliegue del marketplace en contenedores

**Objetivo**: pasar de la vista C4 de contenedores ([Capítulo 1](capitulo_01.md)) a una vista de despliegue con imágenes, réplicas, probes y backing services. No hace falta un clúster real.

### Pasos

1. **Partir del C4 nivel 2**  
   Lista SPA, BFF/API, worker, base de datos, cola, ACL de inventario y pasarela (externa). Marca qué es proceso propio y qué es *backing service*.

2. **Elegir unidad de despliegue**  
   Para cada proceso propio: un Deployment (o justificar un *Job*). Indica réplicas mínimas en horario normal y en pico de catálogo. Escribe la referencia de imagen por *digest* (ficticio pero explícito).

3. **Red y salud**  
   Dibuja Ingress → Services → pods. Define *readiness* y *liveness* **distintos** para el API de checkout. Justifica qué dependencia entra en *readiness*.

4. **Doce factores (tres de ellos)**  
   Documenta config por entorno, apagado elegante (`SIGTERM` en checkout) y logs a stdout. Señala un secreto que no debe vivir en la imagen (clave HMAC o pasarela).

5. **Mesh: sí o no**  
   Redacta un párrafo de decisión: con tres Deployments y una ACL, ¿mesh o no? Relaciónalo con mTLS y con reintentos idempotentes ([Capítulo 5](capitulo_05.md)).

6. **HPA y PDB (opcional, recomendado si partiste el *run*)**  
   Para catálogo y checkout: métrica de HPA (CPU, RPS o profundidad de cola) y un *PodDisruptionBudget* que no deje el checkout en cero pods durante un *drain*. Si dejaste **un** Deployment, explica por qué el HPA homogéneo te vale (o no).

### Criterios de autoevaluación

- [ ] Ningún proceso de checkout guarda el carrito solo en memoria del pod.
- [ ] Producción referencia *digest*, no `:latest`.
- [ ] *Liveness* no depende del ERP legacy.
- [ ] PostgreSQL y la pasarela están dibujados como backing services, no como “un contenedor más” sin matices.
- [ ] La decisión de mesh nombra un coste (operación o latencia) además de un beneficio.
- [ ] (Opcional) HPA/PDB distinguen catálogo de checkout, o justificas un solo Deployment.

Entrega sugerida: `imagenes/lab06-despliegue.md` con Mermaid (puedes extender la figura 6.1) y una mini-ADR de “un Deployment frente a tres”.

### Ejemplo trabajado (referencia)

**Procesos**: `bff-web` (2 réplicas), `catalog-api` (3, HPA hasta 10 en campaña), `checkout-api` (4, PDB mínimo 2), `shipping-worker` (2, escala por cola), `inventory-acl` (2). **Imagen**: `registry.internal/checkout-api@sha256:c0ffee`.

**Fuera del clúster**: CDN de la SPA, PostgreSQL gestionado multi-AZ, cola gestionada, pasarela de pago (SaaS).

**Probes de checkout**: *liveness* = proceso HTTP local; *readiness* = ping a PostgreSQL. El ACL **no** entra en *liveness*; si el ERP cae, *readiness* del ACL se pone falso y el checkout usa degradación (no vender sin stock, no reiniciar en bucle).

**Doce factores**: `PAYMENT_WEBHOOK_SECRET` desde el gestor de secretos; checkout termina *in-flight* en 15 s tras `SIGTERM`; JSON a stdout con `traceId` del gateway.

**Mini-ADR (mesh)**: *Contexto*: cinco Deployments, requisito de cifrado este-oeste aún no impuesto por cumplimiento. *Decisión*: **no** mesh; mTLS del Ingress al borde y red privada. *Alternativa*: Linkerd. *Consecuencias*: menos L7 uniforme; reintentos quedan en clientes idempotentes. *Estado*: aceptada hasta que el [Capítulo 9](capitulo_09.md) exija identidad de servicio uniforme.

## Glosario

| Término | Definición breve |
|---------|------------------|
| **Backing service** | Recurso adjunto (BD, cola, cache, SaaS) consumido por URL/config. |
| **Cloud-native** | Prácticas de elasticidad, automatización y resiliencia sobre infraestructura fungible. |
| **Contenedor** | Proceso aislado empaquetado con su filesystem, sobre kernel compartido. |
| **Deployment** | Recurso que declara réplicas deseadas de un *pod template* y la estrategia de *release*. |
| **Digest** | Hash de la imagen (`sha256:…`); identifica el artefacto sin ambigüedad. |
| **Doce factores** | Disciplina SaaS (Wiggins) sobre código, config, procesos, logs y admin. |
| **HPA** | Autoscaler horizontal de pods según métricas. |
| **Imagen** | Artefacto inmutable de capas usado para crear contenedores. |
| **Ingress** | Reglas de entrada HTTP/TLS hacia Services. |
| **Inmutabilidad** | No se parchea el proceso en ejecución; se sustituye por otra imagen. |
| **Liveness probe** | Comprobación de que el proceso debe reiniciarse. |
| **Namespace** | Partición lógica de recursos en un clúster. |
| **Orquestación** | Automatización de colocación, salud, escalado y red de contenedores. |
| **Pod** | Unidad de planificación: contenedores colocalizados con red compartida. |
| **Readiness probe** | Comprobación de que el pod puede recibir tráfico. |
| **Registry** | Repositorio de imágenes y metadatos (etiquetas, *digests*, *scans*). |
| **Rolling update** | Sustitución gradual de pods viejos por nuevos. |
| **Service (K8s)** | Abstracción de red con DNS y conjunto de endpoints *ready*. |
| **Service mesh** | Plano de datos para mTLS, tráfico y telemetría entre servicios. |
| **Vista de despliegue** | Proyección de dónde corre cada pieza (nodos, zonas, pods, datos). |

## Lecturas recomendadas

- Adam Wiggins — [The Twelve-Factor App](https://12factor.net/) (disciplina de config, procesos y *release*).
- Brendan Burns, Joe Beda, Kelsey Hightower, Lachlan Evenson — *Kubernetes: Up and Running* (primitivas y modelo mental).
- CNCF — [Cloud Native Definition](https://github.com/cncf/toc/blob/main/DEFINITION.md) y paisaje de proyectos (contexto, no checklist).
- Mark Richards, Neal Ford — *Fundamentals of Software Architecture* (estilos de despliegue y trade-offs).
- Sam Newman — *Monolith to Microservices* (cuándo partir el *run* y el coste operativo).
- Kubernetes Authors — [Kubernetes Documentation](https://kubernetes.io/docs/concepts/) (Pods, Services, Probes, Deployments).

**Anterior:** [Capítulo 5](capitulo_05.md) — APIs, integración y ecosistemas

**Siguiente:** [Capítulo 7](capitulo_07.md) — Serverless, edge y plataformas para desarrolladores
