# Plantilla LuaLaTeX (PDF)

Archivos para la salida PDF del cuaderno vía Pandoc + **LuaLaTeX**.

| Archivo | Uso |
|---------|-----|
| [`cuaderno_header.tex`](cuaderno_header.tex) | Paquetes, colores y tipografía (márgenes PDF en `metadata.yaml`: 1 cm izq./der./arriba) |
| [`instalar_latex_macos.sh`](instalar_latex_macos.sh) | Instala BasicTeX + paquetes mínimos en macOS |

El script [`generar_pdf.py`](../generar_pdf.py) invoca:

```text
pandoc … --pdf-engine=lualatex --include-in-header=latex/cuaderno_header.tex
```

## macOS

```bash
chmod +x latex/instalar_latex_macos.sh
./latex/instalar_latex_macos.sh
python3 generar_pdf.py --format pdf
```

Si ya tienes MacTeX pero `lualatex` no está en PATH:

```bash
eval "$(/usr/libexec/path_helper)"
```

## Diagramas Mermaid

Los capítulos pueden usar bloques ` ```mermaid `; `generar_pdf.py` los convierte a PNG con `@mermaid-js/mermaid-cli`.

En macOS se usa Google Chrome vía [`puppeteer-config.json`](puppeteer-config.json). Si falla el render:

```bash
# Opcional: navegador headless de Puppeteer
npx puppeteer browsers install chrome-headless-shell
```

## Paquete faltante (`lualatex-math.sty`, etc.)

Pandoc con LuaLaTeX suele requerir paquetes que BasicTeX no trae por defecto:

```bash
eval "$(/usr/libexec/path_helper)"
sudo tlmgr install tools lualatex-math unicode-math lm-math selnolig
python3 generar_pdf.py --format pdf
```

## Linux (Debian/Ubuntu)

```bash
sudo apt install texlive-luatex texlive-lang-spanish texlive-latex-extra \
  texlive-fonts-recommended texlive-xetex
python3 generar_pdf.py --format pdf
```