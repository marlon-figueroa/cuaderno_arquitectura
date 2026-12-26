#!/usr/bin/env bash
# Instala BasicTeX y paquetes mínimos para el PDF del cuaderno (LuaLaTeX).
set -euo pipefail

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "Este script es solo para macOS. En Linux usa apt/dnf (ver dependencias.txt)."
  exit 1
fi

if ! command -v brew >/dev/null 2>&1; then
  echo "Instala Homebrew primero: https://brew.sh"
  exit 1
fi

echo "==> BasicTeX (distribución TeX ligera)"
brew install --cask basictex

echo "==> Actualizar PATH de TeX en esta shell"
eval "$(/usr/libexec/path_helper)"

if ! command -v tlmgr >/dev/null 2>&1; then
  echo "tlmgr no está en PATH. Cierra y abre la terminal, o ejecuta:"
  echo '  eval "$(/usr/libexec/path_helper)"'
  exit 1
fi

# Nombres válidos en tlmgr (longtable.sty viene del paquete "tools", no "longtable")
TLMGR_PACKAGES=(
  collection-langspanish
  polyglossia fontspec xcolor hyperref bookmark
  geometry titlesec listings enumitem
  tools booktabs caption fancyvrb framed luaotfload
  lualatex-math unicode-math lm-math selnolig microtype upquote
)

echo "==> Paquetes LaTeX para Pandoc + español + estilos del cuaderno"
sudo tlmgr update --self || true
set +e
sudo tlmgr install "${TLMGR_PACKAGES[@]}"
tlmgr_status=$?
set -e

if [[ $tlmgr_status -ne 0 ]]; then
  echo "Aviso: tlmgr devolvió código $tlmgr_status (a veces por paquetes ya instalados)."
  echo "Comprobando archivos críticos con kpsewhich…"
fi

missing=0
for sty in lualatex-math.sty longtable.sty unicode-math.sty fontspec.sty selnolig.sty; do
  if kpsewhich "$sty" >/dev/null 2>&1; then
    echo "  OK  $sty"
  else
    echo "  FALTA  $sty"
    missing=1
  fi
done

if [[ $missing -ne 0 ]]; then
  echo ""
  echo "Instala manualmente lo que falte, por ejemplo:"
  echo "  sudo tlmgr install tools lualatex-math unicode-math selnolig"
  echo "O instala el set recomendado (más pesado):"
  echo "  sudo tlmgr install collection-latexrecommended"
  exit 1
fi

echo "==> Verificación"
lualatex --version | head -1
echo "Listo. Genera el PDF con:"
echo "  cd $(dirname "$0")/.. && python3 generar_pdf.py --format pdf"