# Requisitos del Cuadernillo de Arquitectura de Software

Este directorio define **qué** debe contener el cuaderno (índice, convenciones). La **implementación** (capítulos, build y generación) vive en [`../../source/`](../../source/).

## Archivos aquí

| Archivo | Rol |
|---------|-----|
| [`indice.txt`](indice.txt) | Índice editorial (5 partes, 12 capítulos) y notas Pandoc/Python |
| Este README | Guía de alcance y enlace al proyecto `source/` |

## Implementación (`source/`)

- Capítulos: `source/capitulo_01.md` … `source/capitulo_12.md`
- Imágenes: `source/imagenes/`
- Metadatos: `source/metadata.yaml`
- Estilos (HTML): `source/styles.css`
- Generación: `python3 source/generar_pdf.py --format html|pdf`

Consulta [`source/README.md`](../../source/README.md) para comandos y prerrequisitos.

## Flujo de trabajo sugerido

1. Redactar o ampliar un capítulo en `source/capitulo_XX.md`.
2. Añadir figuras en `source/imagenes/` con rutas relativas en el Markdown.
3. Ajustar `metadata.yaml` (autor, fecha) si hace falta.
4. Generar HTML para revisión; PDF cuando tengas LaTeX instalado.