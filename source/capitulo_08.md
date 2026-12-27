---
chapter: 8
part: cloud_y_operaciones
status: complete
---

# Cap. 8: Arquitectura cloud-native, contenedores y orquestación

## Objetivos de aprendizaje

Al terminar este capítulo deberías poder:

- Explicar **cloud-native** como conjunto de prácticas (no como lista de productos) y relacionarlo con los **doce factores**.
- Contrastar **contenedores** y máquinas virtuales en aislamiento, densidad, arranque e inmutabilidad.
- Razonar sobre **imágenes**, *registries* y artefactos inmutables (etiquetas frente a *digest*).
- Describir **Kubernetes** a nivel arquitectónico: *pods*, *services*, *deployments*, *probes*, **requests/limits** y QoS (sin un tutorial de `kubectl`).
- Diagnosticar un **fallo de rollout** (readiness mal puesto, liveness hacia el ERP, rolling que deja cero pods de checkout) con una tabla síntoma → causa → arreglo.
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
| Logs, métricas y trazas de serie | Observabilidad ([Capítulo 13](capitulo_13.md)) | “Reproducir en local porque prod no se ve” |

Puedes ser cloud-native en un monolito modular ([Capítulo 4](capitulo_04.md)) si el despliegue es inmutable, el proceso escala y el estado vive fuera. Puedes **no** serlo con veinte microservicios si cada uno se configura a mano y el failover es un runbook de madrugada.

El [Capítulo 9](capitulo_09.md) llevará estas prácticas a funciones, *edge* y plataformas internas. Aquí el foco es: **contenedores + orquestación** como medio, no como fin.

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

Tres factores duelen en integraciones reales. **Config**: la ACL hacia el ERP ([Capítulo 6](capitulo_06.md)) necesita endpoints y credenciales distintos por entorno; si eso vive en la imagen, no puedes promover el mismo artefacto. **Disposability**: un checkout que ignora `SIGTERM` corta autorizaciones a medias con la pasarela. **Dev/prod parity**: un mock de webhooks de pago que nunca firma HMAC enseña mal al BFF.

```yaml
# Release = imagen inmutable + config de entorno (no vive en el Dockerfile)
catalogApi:
  image: registry.internal/catalog-api@sha256:9f3c1a
  env:
    DATABASE_URL: postgres://catalog-rw.svc:5432/catalog
    INVENTORY_ACL_URL: http://inventory-acl.svc:8080
    LOG_LEVEL: info
```

Los doce factores no exigen Kubernetes. Exigen que **build**, **release** y **run** sean etapas distintas. Kubernetes es una forma de implementar *run* con réplicas y salud. Un PaaS o un servicio de contenedores gestionado puede ser suficiente; el [Capítulo 9](capitulo_09.md) muestra otra forma (*deploy* por invocación).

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

Desplegar por *digest* evita que alguien *pushee* otra imagen con la misma etiqueta. El *scan* de vulnerabilidades en el registry es táctica de seguridad ([Capítulo 12](capitulo_12.md)), no un extra opcional cuando hay pasarela y datos de compradores.

<!-- figura: Registry y promoción de imágenes -->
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

**Cuándo no** (todavía): un equipo pequeño, un monolito modular, un PaaS que ya da salud y *rollback*, o una carga que encaja en *serverless* ([Capítulo 9](capitulo_09.md)). Adoptar Kubernetes “porque es el currículum” añade API de plataforma, redes, almacenamiento y un modelo mental nuevo. El trade-off es el mismo del [Capítulo 4](capitulo_04.md): no particiones operativas antes de tener dolor real de despliegue.

La pregunta de diseño no es “¿Kubernetes sí o no?”. Es: **¿quién es dueño del *run*?** Si la respuesta es “cada squad con un *Deployment* y un SLO”, el orquestador es el lenguaje común. Si la respuesta es “un único artefacto en un PaaS”, quizá no necesitas exponer *pods* al equipo de checkout.

**Un solo Deployment basta** cuando el monolito modular del [Capítulo 4](capitulo_04.md) aún comparte ciclo de vida, el pico se absorbe con réplicas de *ese* artefacto y no hay un SLO distinto para catálogo frente a checkout. Tres Deployments el día uno son el mismo error que microservicios prematuros: particionas operación antes de tener dolor de *release*. El laboratorio te pide justificar el recorte, no dibujar un clúster de catálogo.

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

Un **Service** da un nombre DNS estable (`catalog-api.svc`) y un conjunto de endpoints (pods *ready*). El BFF no conoce IPs. Tipos habituales: *ClusterIP* (interno), *LoadBalancer* / **Ingress** (borde HTTP). El Ingress es el primo del API Gateway del [Capítulo 6](capitulo_06.md): a veces el gateway **es** un Deployment detrás del Ingress; a veces el Ingress + *policies* cubren TLS y enrutado y el gateway de producto vive más arriba.

No confundas **Service** de Kubernetes con “microservicio”. El primero es un objeto de red; el segundo es un límite de equipo y de despliegue ([Capítulo 4](capitulo_04.md)).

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

<!-- figura: Probes de listo, vivo y arranque -->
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

### Requests, limits y QoS: checkout frente a worker

El orquestador coloca pods según **requests** (lo que reservas) y aplica **limits** (el techo). Sin esos números, el *scheduler* miente y un vecino ruidoso se come el nodo. Tres clases de QoS salen de la combinación:

| QoS | Condición | En un nodo saturado |
|-----|-----------|---------------------|
| *Guaranteed* | request = limit en CPU y memoria | El último en ser desalojado |
| *Burstable* | request < limit, o solo uno de los dos | Puede usar holgura; candidato a desalojo |
| *BestEffort* | sin requests ni limits | El primero en morir |

Ejemplo numérico del marketplace, un nodo de 4 vCPU y 8 GiB útiles (tras el sistema):

| Contenedor | CPU request | CPU limit | Mem request | Mem limit | QoS buscada |
|------------|-------------|-----------|-------------|-----------|-------------|
| `checkout-api` | 500m | 1000m | 512Mi | 512Mi | Memoria guaranteed; CPU burstable acotada |
| `shipping-worker` | 200m | 500m | 256Mi | 512Mi | Burstable: picos de lote, techo para no ahogar checkout |
| `catalog-api` | 250m | 750m | 384Mi | 512Mi | Burstable; HPA por RPS (Capítulo 10) |

Checkout reserva 0,5 CPU y 512 MiB fijos de memoria: un pico de serialización no lo mata por OOM si el request se respetó, y el *limit* de CPU evita que un bucle se coma el nodo entero. El worker puede subir a 0,5 CPU en un lote de manifiestos; el techo 500m impide que un *backlog* de 50 000 mensajes deje al checkout sin ciclos. El Capítulo 10 traduce esos requests a réplicas y a euros: HPA sin requests coherentes escala a ciegas.

**Si no hay limits (noisy neighbor).** Un job de informes o un worker de miniaturas sin techo usa toda la CPU libre y, si puede, más memoria de la que el nodo tiene. El kernel OOM-kilea al proceso más glotón o, peor, a un checkout *BestEffort* que nunca declaró requests. Síntoma: p95 de `POST /checkout` se dispara mientras el worker “va bien”; el nodo muestra CPU 95 % y throttling. Arreglo: requests en todos los contenedores de producto, limits de memoria iguales al request en el camino de dinero, limits de CPU en workers, y *ResourceQuota* por *namespace* para que *staging* no se coma prod.

```yaml
# Extracto: checkout no comparte techo con el worker
checkoutApi:
  resources:
    requests: { cpu: "500m", memory: "512Mi" }
    limits:   { cpu: "1000m", memory: "512Mi" }
shippingWorker:
  resources:
    requests: { cpu: "200m", memory: "256Mi" }
    limits:   { cpu: "500m", memory: "512Mi" }
```

CPU *limit* demasiado bajo produce *throttling* y p99 alto aunque la media de CPU parezca sana. Mide throttling (Capítulo 13) antes de subir réplicas. Memoria *limit* por debajo del RSS real produce OOMKill en bucle: el *liveness* ni llega a opinar.

Requests demasiado altos desperdician nodo: el *scheduler* reserva 1 CPU por pod de checkout y solo caben tres en el nodo de 4 vCPU, aunque la media sea 200m. Requests demasiado bajos mienten al HPA y al *cluster autoscaler*: el nodo parece holgado y el p99 ya está en cola. El número sale del *load test* (Capítulo 10): p95 de checkout con 25 pagos/s por pod, request un poco por encima de la CPU de ese ensayo, limit con holgura para crestas cortas.

*Namespace* `prod` con *ResourceQuota* (p. ej. 8 CPU y 16 GiB) impide que un Deployment mal copiado de *staging* pida 20 réplicas *BestEffort*. *LimitRange* pone defaults para que un contenedor olvidado no entre sin requests. Esas cuotas son gobierno, no un detalle de YAML: el Capítulo 10 las traduce a techo de factura.

Colocación: no pongas el job de informes y el checkout en el mismo *pool* si el job no tiene limits. Un *taint* de nodos de “camino de dinero” es una táctica; la táctica mínima es limits en todo lo que comparte nodo con pagar.

<!-- figura: Requests y limits: checkout frente a worker -->
```mermaid
flowchart LR
  clusterNode[Nodo 4 vCPU]
  checkoutPod[Checkout request 500m]
  workerPod[Worker sin limit]
  reportJob[Job informes sin request]
  clusterNode --> checkoutPod
  clusterNode --> workerPod
  clusterNode --> reportJob
  workerPod -->|come CPU libre| checkoutSlow[Checkout p95 alto]
  reportJob -->|OOM vecino| checkoutEvicted[Pod checkout desalojado]
```

### Probes a fondo y un fallo de rollout

*Readiness* decide si el pod entra en el Service. *Liveness* decide si el kubelet lo mata. *Startup* cubre arranques lentos (JVM, migraciones de solo lectura). Tres relojes distintos: `periodSeconds`, `timeoutSeconds`, `failureThreshold`. Un *readiness* con `timeoutSeconds: 1` contra PostgreSQL en un pico marca no-ready a pods sanos y deja el Service vacío.

**Readiness mal puesto.** Si *readiness* apunta a `/health/live` y ese handler siempre dice 200, el rolling update mete tráfico en pods que aún no abrieron el pool de BD. Síntoma: 5xx al 20 % durante el *deploy*, pods “Running”. Causa: listo != vivo. Arreglo: *readiness* comprueba pool y, en checkout, ping al primario; *liveness* solo el proceso.

**Liveness al ERP.** Si *liveness* de checkout o de la ACL llama al inventario legacy, un SOAP lento reinicia pods en cadena. El breaker del Capítulo 1 abre; Kubernetes interpreta el timeout como “proceso muerto”. Síntoma: CrashLoop y ERP aún más saturado. Arreglo: *liveness* local; el ERP entra, como mucho, en *readiness* de la ACL, y checkout degrada (no vender sin reserva).

**Rolling que deja 0 pods de checkout.** `replicas: 2`, `maxUnavailable: 2`, sin PDB, *readiness* lento: el Deployment mata los dos viejos antes de que los nuevos pasen *ready*. Síntoma: 503 en pagar durante el *release*; catálogo sigue verde. Arreglo: `maxUnavailable: 0` o `1` con `maxSurge: 1`, PDB `minAvailable: 1` (mejor 2 si hay 4 réplicas), *readiness* que pase en segundos, no en el timeout del ERP.

| Síntoma | Causa probable | Arreglo |
|---------|----------------|---------|
| 5xx solo durante el *deploy*; pods Running | *Readiness* = *liveness* siempre 200 | *Readiness* con dependencia real; *startup* si el arranque es lento |
| CrashLoop de checkout cuando el ERP va lento | *Liveness* llama al legado | *Liveness* local; breaker y degradación |
| Service de checkout sin endpoints 30–90 s | `maxUnavailable` alto, sin PDB, *ready* tarde | PDB + `maxSurge`; bajar `failureThreshold` solo si el probe es barato |
| Pods reiniciados en tormenta tras un blip de BD | *Liveness* hace ping a PostgreSQL | BD en *readiness*; *liveness* no mata por dependencia |
| Un pod OOM y el vecino se degrada | Sin memory limits; QoS *BestEffort* | Requests/limits; checkout *Guaranteed* en memoria |
| HPA sube réplicas y el p95 no baja | CPU throttling por limit bajo, o *ready* que tarda | Revisar limits y *startup*; el Capítulo 10 pide máximo de HPA y techo de origen |

<!-- figura: Rollout con probes del checkout -->
```mermaid
sequenceDiagram
  autonumber
  participant checkoutDeploy as Deployment checkout
  participant oldPod as Pod viejo
  participant newPod as Pod nuevo
  participant checkoutSvc as Service checkout
  checkoutDeploy->>oldPod: terminate maxUnavailable 2
  checkoutDeploy->>newPod: start
  newPod->>newPod: readiness apunta al ERP
  Note over newPod,checkoutSvc: ERP lento ready falso
  checkoutSvc-->>checkoutSvc: cero endpoints
  Note over checkoutDeploy,checkoutSvc: pagar 503 durante el rolling
```

El rolling update convive con migraciones expand/contract (Capítulo 7) y con eventos aditivos (Capítulo 5): pods viejos y nuevos leen el mismo esquema y el mismo `OrderPaid` v1.1. Un probe que exige el campo nuevo deja fuera a la revisión anterior y alarga el hueco.

*Startup probe* merece números. Un runtime que tarda 40 s en abrir el pool no debe recibir *liveness* a los 15 s: `failureThreshold: 3` y `periodSeconds: 15` matan el pod en bucle (*CrashLoop* de arranque). *Startup* con `failureThreshold: 30` y `periodSeconds: 2` da 60 s; mientras tanto *liveness* espera. Checkout en Node suele arrancar en segundos; no copies el *startup* de una JVM “por si acaso” y alargues cada rolling.

`minReadySeconds` evita marcar *available* un pod que pasó *ready* y murió al segundo. En checkout, 5–10 s cubren el primer pico de conexiones. Combinado con `maxSurge: 1`, el Service gana un endpoint nuevo antes de perder el viejo.

Apagado: `preStop` + `SIGTERM` (factor 9). El pod sale del Service (*readiness* falso o *endpoint* retirado), termina el *in-flight* de la pasarela y luego muere. Sin `preStop`, el rolling corta cobros a medias: el comprador ve timeout y reintenta. Eso es probe, PDB y ciclo de vida, no un detalle del *framework*.

Ensayo: un *deploy* en *staging* con el ERP en *stub* lento. Si checkout entra en CrashLoop, el liveness está mal. Si el Service queda vacío, el PDB o *readiness* están mal. Ese ensayo es más barato que el 11.11.

### Config, secretos y estado

*ConfigMap* y *Secret* materializan el factor 3. Los secretos en etcd no son un vault: para pasarela de pago y claves HMAC de webhooks ([Capítulo 6](capitulo_06.md)), el patrón maduro es un gestor de secretos y rotación, no un YAML en Git. El estado (PostgreSQL de pedidos, Redis de carrito, cola) suele ser **servicio gestionado** fuera del clúster o un operador con persistencia; tratar la base como un pod efímero sin plan de *backup* es un anti-patrón.

El Capítulo 7 dejó el mapa de datos y el puente: **volumen persistente en el clúster** frente a **base gestionada**. Un PVC + StatefulSet te obliga a operar disco, failover, parches y el restore. Una instancia gestionada multi-AZ deja el esquema, los roles y el ensayo de restore en tu lado; el failover de disco lo opera el proveedor. En la vista de este capítulo, PostgreSQL de pedidos se dibuja como *backing service*, no como un Deployment más. Redis de carrito igual: si el pod de checkout muere, el carrito no vive en su memoria (factor 6). Meter el ERP en un volumen “para unificar” contradice el mapa: el legado sigue fuera (Capítulo 14).

## 6. Service mesh como opción, no como requisito

Un **service mesh** (Istio, Linkerd, Cilium service mesh, etc.) inserta un plano de datos —habitualmente *sidecar* o eBPF— entre tus pods: mTLS, reintentos, *timeouts*, *circuit breaking*, *traffic splitting* y métricas de enlace. Es tentador porque promete “resiliencia sin tocar el código”.

También introduce: otra API, otra causa de latencia, certificados, políticas opacas y un equipo que debe entender el mesh **además** de la app. Muchos marketplaces operan años con Ingress, *timeouts* en el cliente HTTP, *probes* y un API Gateway. El mesh no es el siguiente paso obligatorio después de “ya tenemos Kubernetes”.

> **Detén y diseña.** Si tu dolor actual es “no vemos trazas”, ¿invertirías primero en OpenTelemetry o en un sidecar? Una frase, con el coste que pagas.

| Necesidad | ¿Mesh? | Alternativa más simple |
|-----------|--------|------------------------|
| TLS de borde | No | Ingress / Gateway |
| mTLS este-oeste entre muchos servicios | Candidato | Mesh o mTLS en la app ([Capítulo 12](capitulo_12.md)) |
| Canary 5 % / 95 % | Candidato | Gateway, *flag* o dos Services |
| Reintentos HTTP genéricos | Cuidado | Reintentos en el cliente **con idempotencia** |
| Observabilidad L7 entre 40 servicios | Candidato | OpenTelemetry en proceso primero |
| Tres Deployments y un worker | Prematuro | Service + Ingress |

Los reintentos en el mesh **sin** idempotencia duplican `POST /v1/orders` ([Capítulo 6](capitulo_06.md)). El mesh no entiende de *Idempotency-Key*. Igual que el Circuit Breaker del [Capítulo 1](capitulo_01.md), los *timeouts* y reintentos son tácticas: hay que acotarlas al contrato.

<!-- figura: Service mesh opcional con sidecars -->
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

Criterio de adopción: más de un puñado de servicios síncronos, requisito explícito de mTLS uniforme, y un equipo de plataforma que opere el plano de control. Si el dolor es “no vemos trazas”, invierte en instrumentación, no en sidecar. El [Capítulo 12](capitulo_12.md) cubrirá identidad de servicio; el [Capítulo 13](capitulo_13.md), la telemetría.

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
| Cola de eventos | Servicio gestionado o clúster dedicado | El [Capítulo 5](capitulo_05.md) define el contrato, no el YAML |
| ACL inventario | Deployment interno | *Timeouts* agresivos; *circuit breaker* |

*Namespaces* (`staging`, `prod`, a veces por dominio) aíslan config y cuotas. No son *bounded contexts* por arte de magia: un namespace `checkout` que importa secretos de catálogo “por comodidad” reproduce el acoplamiento del monolito.

### Escalado y actualizaciones

- **HPA** (Horizontal Pod Autoscaler): réplicas según CPU, RPS o profundidad de cola. El catálogo escala distinto que el checkout (proteger el camino de dinero). El Capítulo 10 pone mínimo, máximo y factura: un HPA sin techo convierte un *scraper* en nodos; requests mal puestos hacen que el HPA lea una CPU que no refleja la cola de la pasarela.
- **Rolling update**: *maxUnavailable* / *maxSurge* y *PodDisruptionBudget* para no dejar el checkout en cero pods durante un *drain*.
- **Canary**: una revisión recibe 5 % del tráfico; el mesh o el gateway cortan si el error rate sube.

<!-- figura: Rolling update y canary -->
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

Esta vista no sustituye el mapa de APIs del [Capítulo 6](capitulo_06.md): una es **contratos**, la otra es **dónde corren**. Ambas deben nombrarse juntas en una mini-ADR cuando cambias de VM a clúster o de un Deployment a cinco.

## 8. Operar el *run*: coste, equipos y camino al serverless

Orquestar bien es un problema de **gobierno** tanto como de YAML. Cada Deployment nuevo es una unidad que pide SLO, alertas, *pipeline* y alguien despierto cuando el *probe* falla. El [Capítulo 4](capitulo_04.md) avisaba de microservicios prematuros; el síntoma en este capítulo es el “diagrama de cajas Kubernetes” con más servicios que personas.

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

Hacia el [Capítulo 9](capitulo_09.md): cargas esporádicas (generar factura PDF, *webhooks* de partner con *burst*) pueden salir del Deployment siempre-encendido hacia funciones. El worker de envíos puede quedarse en el clúster si el *throughput* es continuo. Cloud-native no obliga a un único runtime.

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

## 9. Errores frecuentes en el marketplace

La vista de despliegue falla cuando el YAML contradice el escenario de calidad: el checkout se queda sin endpoints, el ERP lento reinicia pods, o la imagen de las 3:00 no es la que se probó. Estos errores aparecen en marketplaces que “ya tienen Kubernetes” y siguen sin probes distintas, sin digest ni PDB. El laboratorio debe poder señalarlos en el diagrama y en el manifiesto.

| Error | Síntoma | Causa | Corrección |
|-------|---------|-------|------------|
| `:latest` en producción | El incidente no se reproduce; *staging* y prod divergen | El Deployment apunta a una etiqueta mutable | Imagen por digest; promover el mismo artefacto que pasó CI |
| *Liveness* pega al ERP | CrashLoop cuando el SOAP de stock tiembla | *Liveness* y *readiness* son el mismo HTTP al legado | *Liveness* local; ERP detrás de ACL; como mucho *readiness* de la ACL |
| Sin requests ni limits | Checkout muere cuando el worker de informes satura el nodo | QoS *BestEffort*; vecino ruidoso | Requests/limits; memoria de checkout request = limit (*Guaranteed*) |
| Rolling deja cero pods | Durante el deploy, `POST /checkout` no tiene endpoints | `maxUnavailable` alto y sin PDB | PDB `minAvailable` y `maxUnavailable: 0` con `maxSurge` |
| PostgreSQL en `emptyDir` | Al reprogramar el pod desaparecen pedidos | El registro se trató como proceso desechable | Base gestionada o PVC con backup y ensayo de restore (Capítulo 7) |
| HPA sin máximo | Un *scraper* escala búsqueda a decenas de pods y dispara la factura | Elasticidad sin techo ni métrica de cola | Mínimo, máximo y métrica; precalentado 11.11 (Capítulo 10) |

<!-- figura: Error: checkout detrás de Ingress sin probes -->
```mermaid
flowchart LR
  ingress[Ingress]
  svcChk[Service checkout]
  podA[Pod checkout A]
  podB[Pod checkout B]
  pg[(PostgreSQL gestionado)]
  acl[ACL inventario]
  erp[ERP legado]
  ingress --> svcChk
  svcChk --> podA
  svcChk --> podB
  podA --> pg
  podB --> pg
  podA --> acl --> erp
  podA -.->|liveness al ERP| erp
```

La flecha punteada es el probe ilegal: el proceso de checkout no debe reiniciarse porque el legado no responde. El Service solo envía tráfico a pods *ready*; PostgreSQL vive fuera del ciclo de vida del Deployment.

> **Detén y diseña.** Dibuja checkout con dos réplicas. Marca qué probe es *liveness*, cuál es *readiness* y qué pasa si el ERP tarda 8 s. Escribe el PDB y `maxUnavailable` que impiden cero endpoints durante un rolling. Si *liveness* incluye al ERP o el rolling puede apagar las dos réplicas a la vez, corrige el manifiesto antes del laboratorio.

### CrashLoop el viernes por un SOAP lento

El inventario legacy tiene un pico de cierre de almacén los viernes a las 18:00. El *liveness* de `checkout-api` llama a `GET /health` de la ACL, y esa ruta espera al ERP. Cuando el SOAP pasa de 200 ms a 8 s, el probe falla, Kubernetes mata el pod y el reemplazo vuelve a esperar al ERP. El síntoma en el clúster es CrashLoopBackOff. El síntoma para la compradora es que pagar deja de responder, aunque PostgreSQL y la pasarela estén sanos.

*Liveness* responde a una pregunta estrecha: ¿este proceso debe reiniciarse? Un *deadlock* interno o un HTTP local que no acepta conexiones sí. Un dependiente lento no. *Readiness* responde otra: ¿puedo recibir tráfico? Checkout puede exigir PostgreSQL en *readiness* porque sin registro no hay pedido durable. La ACL puede poner su propia *readiness* en falso y dejar que checkout degrade: no vender sin reserva, no reiniciar en bucle. El [Capítulo 5](capitulo_05.md) ya pidió timeout y breaker; el orquestador no sustituye esa táctica con un kill.

El laboratorio debe escribir las dos rutas (`/health/live` y `/health/ready`) y justificar cada dependencia. Copiar el mismo *handler* en ambos probes es el error más barato de cometer y el más caro un viernes.

### Rolling update que apaga el cobro

Hay cuatro réplicas de checkout. El Deployment declara `replicas: 4`, `maxUnavailable: 2` y ningún PDB. Un *drain* de nodo por upgrade del clúster coincide con el rolling de una imagen nueva. El Service se queda sin endpoints *ready* durante decenas de segundos. El BFF devuelve 503. En 11.11 esos segundos son pedidos perdidos y reintentos que duplican carga.

El arreglo combina tres números. `maxUnavailable: 0` y `maxSurge: 1` hacen nacer un pod nuevo antes de retirar uno viejo. El PDB `minAvailable: 2` impide que un drain voluntario deje el cobro por debajo del mínimo. *Readiness* retrasa la entrada del pod nuevo hasta que PostgreSQL responde. `preStop` y un `terminationGracePeriodSeconds` holgado dejan terminar el cobro en vuelo tras `SIGTERM` (doce factores: apagado elegante). Sin esa combinación, “tenemos cuatro réplicas” no es disponibilidad: es un recuento en reposo.

Catálogo puede tolerar un rolling más agresivo. Checkout no comparte esa holgura. El HPA del [Capítulo 10](capitulo_10.md) no corrige un Service vacío: escala réplicas, no inventa endpoints durante un drain mal configurado.

### El job de informes como vecino ruidoso

Noche de conciliación. Un *Job* genera el CSV de comisiones sin `resources`. En el mismo nodo vive un pod de checkout con memoria sin limit. El job pide 3 GiB, el kernel OOM-killea al proceso *BestEffort* y el cobro pierde una réplica. El HPA sube otra, que puede caer en el mismo nodo. El síntoma parece “Kubernetes inestable”; la causa es QoS.

Checkout declara CPU y memoria. En memoria, request = limit para clase *Guaranteed*: el orquestador no lo elige primero al reclamar RAM. El worker de envíos puede ser *Burstable* si su retraso no tumba el clic de pagar. El job de informes lleva techo y, si hace falta, un *namespace* con *ResourceQuota*. Las tres réplicas de checkout se reparten en zonas: cuatro pods en un solo nodo no cubren el escenario de calidad del [Capítulo 1](capitulo_01.md).

La imagen sigue siendo el artefacto. `checkout-api@sha256:…` es lo que se promovió desde *staging*. `:latest` convierte el OOM de las 3:00 en una investigación sin binario reproducible. El registry, el digest y los limits son la misma disciplina: saber qué corre y cuánto puede comer.

## Resumen del capítulo

1. **Cloud-native** es elasticidad, automatización, salud y observabilidad; no un catálogo de logos CNCF.
2. Los **doce factores** disciplinan *config*, procesos *stateless*, *build/release/run* y desechabilidad; aplican al marketplace sin exigir un clúster.
3. Los **contenedores** densifican y aceleran el arranque; las **VMs** siguen aislando nodos y sistemas legacy.
4. La **imagen** es el artefacto; el **registry** y el *digest* permiten promover lo mismo que se probó.
5. **Orquestar** automatiza colocación, salud y *releases*; no es obligatorio para un PaaS o un monolito pequeño.
6. En Kubernetes, razona con **Pod**, **Deployment**, **Service** e **Ingress**; no confundas Service con microservicio.
7. Las **probes** separan “no mandes tráfico” (*readiness*) de “reinicia” (*liveness*); no mates pods porque el ERP tiembla. **Requests/limits** y QoS evitan el vecino ruidoso; un rolling sin PDB puede dejar el checkout en cero endpoints.
8. El **service mesh** es opcional: mTLS y *traffic splitting* a escala, no un requisito del primer Deployment.
9. La **vista de despliegue** mapea contenedores C4 a réplicas, backing services y zonas; el mapa de APIs ([Capítulo 6](capitulo_06.md)) es otra vista.
10. Cada Deployment tiene coste de gobierno; el [Capítulo 9](capitulo_09.md) ofrece runtimes por invocación para cargas que no merecen proceso siempre vivo.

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
11. Checkout con memory request = limit 512Mi y un worker sin limits en el mismo nodo. ¿Qué QoS tiene cada uno y qué pasa en saturación?
12. Un rolling de checkout deja el Service sin endpoints. Cita dos causas (probe y PDB/`maxUnavailable`) y el arreglo de cada una. ¿Dónde entra el Capítulo 10 si el HPA “ya subió réplicas”?

## Laboratorio práctico: vista de despliegue del marketplace en contenedores

**Objetivo**: pasar de la vista C4 de contenedores ([Capítulo 1](capitulo_01.md)) a una vista de despliegue con imágenes, réplicas, probes y backing services. No hace falta un clúster real.

### Pasos

1. **Partir del C4 nivel 2**  
   Lista SPA, BFF/API, worker, base de datos, cola, ACL de inventario y pasarela (externa). Marca qué es proceso propio y qué es *backing service*.

2. **Elegir unidad de despliegue**  
   Para cada proceso propio: un Deployment (o justificar un *Job*). Indica réplicas mínimas en horario normal y en pico de catálogo. Escribe la referencia de imagen por *digest* (ficticio pero explícito).

3. **Red y salud**  
   Dibuja Ingress → Services → pods. Define *readiness* y *liveness* **distintos** para el API de checkout. Justifica qué dependencia entra en *readiness*. Escribe requests/limits de checkout y del worker, y la QoS resultante. Incluye PDB y `maxUnavailable` para que un rolling no deje cero pods de pagar.

4. **Doce factores (tres de ellos)**  
   Documenta config por entorno, apagado elegante (`SIGTERM` en checkout) y logs a stdout. Señala un secreto que no debe vivir en la imagen (clave HMAC o pasarela).

5. **Mesh: sí o no**  
   Redacta un párrafo de decisión: con tres Deployments y una ACL, ¿mesh o no? Relaciónalo con mTLS y con reintentos idempotentes ([Capítulo 6](capitulo_06.md)).

6. **HPA, PDB y datos**  
   Para catálogo y checkout: métrica de HPA (CPU, RPS o profundidad de cola), mínimo/máximo alineados con el Capítulo 10, y un *PodDisruptionBudget* que no deje el checkout en cero pods durante un *drain*. Si dejaste **un** Deployment, explica por qué el HPA homogéneo te vale (o no). Declara si PostgreSQL es gestionado o volumen en el clúster (Capítulo 7) y por qué.

### Criterios de autoevaluación

- [ ] Ningún proceso de checkout guarda el carrito solo en memoria del pod.
- [ ] Producción referencia *digest*, no `:latest`.
- [ ] *Liveness* no depende del ERP legacy.
- [ ] PostgreSQL y la pasarela están dibujados como backing services, no como “un contenedor más” sin matices.
- [ ] La decisión de mesh nombra un coste (operación o latencia) además de un beneficio.
- [ ] HPA/PDB distinguen catálogo de checkout, o justificas un solo Deployment.
- [ ] Checkout y worker declaran requests/limits; el camino de dinero no es *BestEffort*.
- [ ] Un rolling de checkout no puede dejar el Service en cero endpoints (PDB + `maxUnavailable`).
- [ ] PostgreSQL está justificado como gestionado o como volumen, no como “un pod más” sin restore.
- [ ] `:latest` no aparece en producción; *liveness* no pega al ERP.

Entrega sugerida: `imagenes/lab08-despliegue.md` con Mermaid (puedes extender la figura 6.1) y una mini-ADR de “un Deployment frente a tres”.

### Ejemplo A — Marketplace B2C (referencia)

**Procesos**: `bff-web` (2 réplicas), `catalog-api` (3, HPA hasta 10 en campaña), `checkout-api` (4, PDB mínimo 2), `shipping-worker` (2, escala por cola), `inventory-acl` (2). **Imagen**: `registry.internal/checkout-api@sha256:c0ffee`.

**Fuera del clúster**: CDN de la SPA, PostgreSQL gestionado multi-AZ, cola gestionada, pasarela de pago (SaaS).

**Probes de checkout**: *liveness* = proceso HTTP local; *readiness* = ping a PostgreSQL. El ACL **no** entra en *liveness*; si el ERP cae, *readiness* del ACL se pone falso y el checkout usa degradación (no vender sin stock, no reiniciar en bucle).

**Doce factores**: `PAYMENT_WEBHOOK_SECRET` desde el gestor de secretos; checkout termina *in-flight* en 15 s tras `SIGTERM`; JSON a stdout con `traceId` del gateway.

**Mini-ADR (mesh)**: *Contexto*: cinco Deployments, requisito de cifrado este-oeste aún no impuesto por cumplimiento. *Decisión*: **no** mesh; mTLS del Ingress al borde y red privada. *Alternativa*: Linkerd. *Consecuencias*: menos L7 uniforme; reintentos quedan en clientes idempotentes. *Estado*: aceptada hasta que el [Capítulo 12](capitulo_12.md) exija identidad de servicio uniforme.

**Requests y rollout (extracto):** checkout 500m/1000m CPU, 512Mi memoria request=limit. Worker 200m/500m y 256/512Mi. PDB checkout `minAvailable: 2` con 4 réplicas; `maxUnavailable: 0`, `maxSurge: 1`. *Startup* solo si el arranque supera el primer *liveness*. `preStop` de 10 s para terminar el cobro en vuelo. PostgreSQL gestionado multi-AZ (Capítulo 7). HPA checkout máximo 12 (Capítulo 10). *ResourceQuota* en `prod` para que un HPA mal copiado no pida 40 réplicas.

### Ejemplo B — SaaS B2B: control plane y data plane

El dominio cambia: un SaaS B2B de facturación para comercios. El **control plane** (altas de tenant, planes, API keys, configuración) cambia poco y debe estar siempre administrable. El **data plane** (emitir facturas, webhooks a ERPs de clientes, PDF) absorbe picos de cierre de mes.

| Pieza | Plano | Réplicas | Requests (CPU/mem) | Probe |
|-------|-------|----------|--------------------|-------|
| `admin-api` | Control | 2 | 200m/256Mi, limit 400m/256Mi | Ready: BD de tenants |
| `invoice-api` | Data | 4 (HPA a 12) | 500m/512Mi, mem limit=request | Ready: primario de facturas |
| `pdf-worker` | Data | 2 (HPA por cola) | 200m/256Mi, limit 500m/512Mi | Ready: puede consumir |
| PostgreSQL tenants | Control | Gestionado | — | Fuera del clúster |
| PostgreSQL facturas | Data | Gestionado | — | Restore ensayado (Cap. 7) |

**Aislamiento:** *namespaces* `control` y `data` con *ResourceQuota*. Un cierre de mes no desaloja `admin-api`. El worker de PDF es *Burstable*; `invoice-api` es *Guaranteed* en memoria. *Liveness* local. El ERP del cliente **no** entra en liveness: un tenant con ERP caído no reinicia el API de todos.

**Rollout:** PDB `minAvailable: 1` en `admin-api`; en `invoice-api`, `maxUnavailable: 0`. Imagen por digest. `:latest` solo en el portátil.

**Mini-ADR:** *Contexto:* picos de cierre; el plano de control no puede caer con el de datos. *Decisión:* dos namespaces, cuotas, HPA solo en data plane, BD gestionadas separadas. *Alternativa descartada:* un Deployment único “saas-api” (el PDF se come la CPU de altas). *Consecuencias:* más objetos; factura y tenant no comparten OOM. *Estado:* aceptada.

**Manifiesto recortado de `invoice-api` (laboratorio SaaS):**

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-api
  namespace: data
spec:
  replicas: 4
  strategy:
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  template:
    spec:
      containers:
        - name: invoice
          image: registry.internal/invoice-api@sha256:91ab
          resources:
            requests: { cpu: "500m", memory: "512Mi" }
            limits: { cpu: "1000m", memory: "512Mi" }
          readinessProbe:
            httpGet: { path: /health/ready, port: 8080 }
          livenessProbe:
            httpGet: { path: /health/live, port: 8080 }
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: invoice-api
  namespace: data
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: invoice-api
```

*Liveness* no llama al ERP del tenant. *Readiness* exige el primario de facturas. Memoria request = limit deja `invoice-api` en *Guaranteed*. El namespace `control` conserva su propia *ResourceQuota* para que un cierre de mes no desaloje `admin-api`. El HPA de `invoice-api` declara máximo 12; `pdf-worker` escala por profundidad de cola, no por CPU sola. El laboratorio B2B queda incompleto si el PDF y el alta de tenant comparten el mismo Deployment o si el YAML de producción usa `:latest`.

### Ejemplo C — Anti-ejemplo: `:latest` en prod y liveness que pega al ERP

**Qué no entregar:** Deployment `checkout-api:latest`; sin requests ni limits; *liveness* HTTP a `http://erp.internal/health`; *readiness* igual que *liveness*; `replicas: 2`, `maxUnavailable: 2`, sin PDB; PostgreSQL en un volumen *emptyDir* “porque es un contenedor”; HPA a 40 sin máximo justificado; un nodo donde el job de informes no declara recursos.

**Por qué falla:** `:latest` hace irreproducible el incidente de las 3:00. Sin limits, el job es el vecino ruidoso: checkout *BestEffort* muere primero. El liveness al ERP convierte un SOAP lento en CrashLoop. El rolling deja cero pods de pagar. *emptyDir* pierde pedidos al reprogramar el pod. El HPA del Capítulo 10, sin techo, factura el *scraper*.

**Cómo corregirlo:**

1. Imagen por digest; `:latest` fuera de prod.
2. Requests/limits; memoria de checkout request=limit.
3. *Liveness* local; ERP detrás de ACL, breaker y, como mucho, *readiness* de la ACL.
4. PDB + `maxUnavailable` que conserve endpoints de checkout.
5. PostgreSQL gestionado o StatefulSet con PVC, backup y ensayo de restore (Capítulo 7).
6. HPA con mínimo, máximo y métrica; precalentado 11.11 (Capítulo 10).
7. Mini-ADR de un Deployment frente a tres, con el coste de gobierno.

Si el entregable es “tres YAML con latest y probes al ERP”, el laboratorio no está hecho.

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
| **Limits** | Techo de CPU o memoria que el runtime aplica al contenedor. |
| **Liveness probe** | Comprobación de que el proceso debe reiniciarse. |
| **Namespace** | Partición lógica de recursos en un clúster. |
| **Noisy neighbor** | Contenedor sin techo que consume CPU o memoria y degrada a los vecinos del nodo.
| **Orquestación** | Automatización de colocación, salud, escalado y red de contenedores. |
| **Pod** | Unidad de planificación: contenedores colocalizados con red compartida. |
| **PodDisruptionBudget** | Mínimo de pods disponibles durante un drain o un rolling voluntario. |
| **QoS (Kubernetes)** | Clase *Guaranteed*, *Burstable* o *BestEffort* según requests y limits. |
| **Readiness probe** | Comprobación de que el pod puede recibir tráfico. |
| **Requests** | CPU y memoria que el scheduler reserva al colocar el pod. |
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

**Anterior:** [Capítulo 7](capitulo_07.md) — Arquitectura de datos, persistencia y consistencia

**Siguiente:** [Capítulo 9](capitulo_09.md) — Serverless, edge y plataformas para desarrolladores
