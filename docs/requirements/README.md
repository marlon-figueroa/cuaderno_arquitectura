# Cuadernillo de Arquitectura de Software - Guía de Generación PDF

## Estructura del Proyecto

Este directorio contiene los materiales para generar un documento PDF profesional usando Pandoc y Python.

## Archivos Principales

- `indice.txt` → Índice inicial básico (punto de partida)
- `metadata.yaml` → Metadatos del documento para Pandoc (autor, fecha, estilo CSS)
- `capitulo_*/*.md` → Contenido de cada capítulo en formato Markdown
- `imagenes/` → Directorio para figuras y diagramas
- `tablas/` → Tablas reutilizables si las hubiera

## Flujo de Trabajo Sugerido

1. **Estructurar contenido**: Crea archivos `.md` individuales por cada capítulo
2. **Añadir metadatos**: Define estilo, autor, fecha en `metadata.yaml`
3. **Organizar imágenes**: Coloca figuras en `imagenes/` con nombres descriptivos
4. **Generar PDF**: Ejecuta el script Python para compilar todo

## Script de Generación

Se recomienda crear un script `generar_pdf.py` que:
- Lea todos los capítulos del directorio `docs/`
- Aplique estilos CSS personalizados
- Inserte portadas por capítulo
- Genere numeración automática de páginas
- Saque referencias cruzadas si es necesario
- Exporte a PDF con PyPDF2 o reportlab

## Recomendaciones para Pandoc + Python

- Usa **CSS personalizado** para controlar márgenes, fuentes y colores corporativos
- Incluye **portada individual** por capítulo (usando `breaks` en el Markdown)
- Para diagramas, usa **SVG embebido** o PDF inline en lugar de imágenes rasterizadas
- Considera usar **Pandoc + LaTeX (LuaLaTeX)** para mejor tipografía y Unicode

## Variables Ambientales

El script Python debe aceptar:
- `--output` : Salida PDF
- `--author` : Autor del documento
- `--date` : Fecha de publicación  
- `--theme` : Archivo CSS opcional
- `--images-dir` : Directorio de imágenes por defecto