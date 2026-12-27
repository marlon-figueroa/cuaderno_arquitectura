# Cuadernillo de Arquitectura de Software — proyecto `source/`

Raíz ejecutable del cuaderno: capítulos Markdown, metadatos, estilos y script de generación.

## Estructura

| Ruta | Descripción |
|------|-------------|
| `capitulo_01.md` … `capitulo_15.md` | Contenido por capítulo (convención del índice) |
| `imagenes/` | Figuras (`![descripción](imagenes/archivo.png)`) |
| Bloques `mermaid` en `.md` | Se convierten a PNG en `build/diagramas/` al generar (requiere Node/`mmdc`) |
| `metadata.yaml` | Metadatos Pandoc (título, autor, TOC) |
| `styles.css` | Estilos para **salida HTML** |
| `build/` | `maestro.md` y salidas generadas (ignoradas en git salvo `.gitkeep`) |
| `generar_pdf.py` | Une capítulos y llama a Pandoc |

Los requisitos editoriales están en [`../docs/requirements/indice.txt`](../docs/requirements/indice.txt).

## Prerrequisitos

- [Pandoc](https://pandoc.org/) instalado en el PATH.
- Para **PDF**: **LuaLaTeX** + plantilla [`latex/cuaderno_header.tex`](latex/cuaderno_header.tex). En macOS: [`latex/instalar_latex_macos.sh`](latex/instalar_latex_macos.sh).
- Para **HTML**: solo Pandoc; el CSS se aplica con `--format html`.

Ver también [`dependencias.txt`](dependencias.txt) y [`latex/README.md`](latex/README.md).

## Generar el documento

Desde esta carpeta:

```bash
# HTML (recomendado para revisar estilos sin LaTeX)
python3 generar_pdf.py --format html

# PDF
python3 generar_pdf.py --format pdf
```

Salida por defecto:

- `build/Cuaderno_Arquitectura.html`
- `build/Cuaderno_Arquitectura.pdf`

Opciones útiles:

```bash
python3 generar_pdf.py --format html --author "Tu nombre" --date 2026-12-25
python3 generar_pdf.py --format pdf --output ./build/mi_cuaderno.pdf
```

## Notas

- El PDF usa LuaLaTeX y `latex/cuaderno_header.tex` (colores y márgenes alineados con `styles.css`).
- `generar_pdf.py` detecta `lualatex` en PATH y en `/Library/TeX/texbin/` (macOS).
- Cada capítulo puede incluir front matter YAML (`chapter`, `part`) para futuras plantillas.
- El índice del PDF/HTML lo genera Pandoc (`--toc`), no un índice manual en el maestro.