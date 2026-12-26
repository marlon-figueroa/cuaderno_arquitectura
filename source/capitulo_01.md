---
chapter: 1
part: fundamentos
---

# Cap. 1: Introducción a la arquitectura de software y principios de diseño

---

## Objetivos de Aprendizaje

- Comprender los fundamentos de la arquitectura de software
- Identificar principios de diseño clave (SOLID, DRY, KISS)
- Reconocer patrones comunes en sistemas distribuidos

---

## 1. ¿Qué es la Arquitectura de Software?

La **arquitectura de software** define la estructura fundamental de un sistema, incluyendo:

- Componentes principales y sus responsabilidades
- Interacciones entre componentes
- Decisiones críticas sobre tecnologías y enfoques

### Analogía: Cimentación vs Estructura

```
┌─────────────────┐
│   Fachada       │  ← Implementación (código)
├─────────────────┤
│   Esqueleto     │  ← Arquitectura (diseño)
├─────────────────┤
│   Cimentación   │  ← Decisiones arquitectónicas
└─────────────────┘
```

---

## 2. Principios de Diseño Fundamentales

### SOLID (Martin Fowler)

1. **S**ingle Responsibility - Una razón para cambiar
2. **O**pen/Closed - Abierto a extensiones, cerrado a modificaciones
3. **L**iskov Substitution - Sustituibilidad de hijas
4. **I**nterface Segregation - Interfaces pequeñas y específicas
5. **D**ependency Inversion - Depender de abstracciones

### DRY (Don't Repeat Yourself)

> *"Una forma que pueda ser repetida probablemente ya lo fue."*  
> — Andy Hunt / Dave Thomas

### KISS (Keep It Simple, Stupid)

> *"Manténgalo simple, tonto."*

---

## 3. Trade-offs Arquitectónicos

| Dimensión         | Prioridad Baja     | Prioridad Alta      |
|------------------|---------------------|---------------------|
| Rendimiento      | Optimizaciones lentas | Caching agresivo   |
| Seguridad        | Autenticación básica | Zero trust          |
| Costo           | Escalar vertical    | Autoescalado       |

---

## 4. Decisiones Críticas

### ¿Monolito vs Microservicios?

**Elegir monolito cuando:**
- Equipo pequeño (< 10 desarrolladores)
- MVP o prototipo rápido
- Producto de nicho con pocos requisitos

**Elegir microservicios cuando:**
- Necesidad de equipos autónomos
- Escalabilidad heterogénea requerida
- Tecnologías diversas en el stack

---

## 5. Patrones Comunes

### Circuit Breaker (Resiliencia)

```yaml
pattern: circuit_breaker
state: open
failure_threshold: 5
retry_after: 60s
half_open_max_calls: 3
```

### Circuit Breaker Diagrama:

```
┌──────────┐     ┌─────────────┐     ┌──────────┐
│ Cliente  │────▶│ Circuit     │────▶│ Servidor  │
│          │     │ Breaker     │     │           │
│ Falla    │◀────│ Half Open   │◀────│          │
└──────────┘     └─────────────┘     └──────────┘
```

---

## Resumen del Capítulo

1. Arquitectura = decisiones fundamentales que perduran
2. Principios SOLID + DRY + KISS guían el diseño
3. Cada trade-off implica compensaciones explícitas
4. Los patrones documentados aceleran la evolución

---

**Siguiente:** [Capítulo 2](capitulo_02.md) — Decisiones arquitectónicas, contexto, trade-offs y gobierno