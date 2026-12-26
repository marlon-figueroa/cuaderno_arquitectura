#!/usr/bin/env python3
"""
Generador del Cuadernillo de Arquitectura de Software (Pandoc + Python).

Combina capitulo_01.md … capitulo_12.md desde el directorio source/ y genera
HTML (estilos CSS) o PDF (LuaLaTeX).

Requisitos del sistema:
- Pandoc: brew install pandoc | choco install pandoc | apt install pandoc
- PDF: distribución TeX con lualatex (MacTeX, TeX Live, MiKTeX)

Uso:
    python3 generar_pdf.py --format html
    python3 generar_pdf.py --format pdf
    python3 generar_pdf.py --author "Nombre" --date 2026-12-25
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_METADATA = SCRIPT_DIR / "metadata.yaml"
DEFAULT_CSS = SCRIPT_DIR / "styles.css"
DEFAULT_LATEX_HEADER = SCRIPT_DIR / "latex" / "cuaderno_header.tex"
PUPPETEER_CONFIG = SCRIPT_DIR / "latex" / "puppeteer-config.json"
MERMAID_NAVY_CONFIG = SCRIPT_DIR / "latex" / "mermaid-navy.json"
SEQUENCE_NAVY_INIT = (
    "%%{init: {'theme': 'base', 'themeVariables': {"
    "'primaryColor': '#0A2540', 'primaryTextColor': '#ffffff', "
    "'primaryBorderColor': '#061628', 'secondaryColor': '#1E4D7B', "
    "'lineColor': '#0A2540', 'actorBkg': '#0A2540', "
    "'actorBorder': '#061628', 'actorTextColor': '#ffffff', "
    "'actorLineColor': '#0A2540', 'signalColor': '#0A2540', "
    "'signalTextColor': '#0A2540', 'labelBoxBkgColor': '#1E4D7B', "
    "'labelBoxBorderColor': '#0A2540', 'labelTextColor': '#ffffff', "
    "'loopTextColor': '#0A2540', 'noteBkgColor': '#D6E4F0', "
    "'noteTextColor': '#0A2540', 'noteBorderColor': '#1E4D7B', "
    "'activationBkgColor': '#1E4D7B', 'activationBorderColor': '#0A2540', "
    "'sequenceNumberColor': '#ffffff'}}}%%\n"
)
BUILD_DIR = SCRIPT_DIR / "build"
DIAGRAM_DIR = BUILD_DIR / "diagramas"
MASTER_MD = BUILD_DIR / "maestro.md"
MERMAID_BLOCK_RE = re.compile(r"```mermaid\n(.*?)```", re.DOTALL)

LATEX_PACKAGES_HINT = (
    "collection-langspanish polyglossia fontspec xcolor hyperref bookmark "
    "geometry titlesec listings enumitem tools booktabs caption "
    "fancyvrb framed luaotfload lualatex-math unicode-math lm-math "
    "selnolig microtype upquote"
)

PAGE_BREAK = """
```{=latex}
\\newpage
```

"""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Genera el cuadernillo unificado (HTML o PDF) desde source/"
    )
    parser.add_argument(
        "--project-dir",
        type=Path,
        default=SCRIPT_DIR,
        help="Directorio raíz del cuaderno (por defecto: carpeta del script)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Ruta de salida (por defecto: build/Cuaderno_Arquitectura.<ext>)",
    )
    parser.add_argument("--author", type=str, default=None, help="Sobrescribe autor")
    parser.add_argument("--date", type=str, default=None, help="Fecha YYYY-MM-DD")
    parser.add_argument(
        "--css",
        type=Path,
        default=None,
        help="Hoja de estilos para salida HTML",
    )
    parser.add_argument(
        "--metadata-file",
        type=Path,
        default=None,
        help="YAML de metadatos Pandoc",
    )
    parser.add_argument(
        "--format",
        choices=("html", "pdf"),
        default="pdf",
        help="Formato de salida (html no requiere LaTeX)",
    )
    parser.add_argument(
        "--latex-header",
        type=Path,
        default=None,
        help="Archivo .tex para --include-in-header (PDF)",
    )
    parser.add_argument(
        "--pdf-engine",
        default="lualatex",
        help="Motor PDF de Pandoc (por defecto: lualatex)",
    )
    parser.add_argument(
        "--skip-latex-check",
        action="store_true",
        help="No comprobar lualatex antes de generar PDF",
    )
    parser.add_argument(
        "--skip-mermaid",
        action="store_true",
        help="No convertir bloques mermaid a imagenes (quedan como codigo)",
    )
    return parser.parse_args()


def check_pandoc() -> bool:
    try:
        subprocess.run(
            ["pandoc", "--version"],
            check=True,
            capture_output=True,
            text=True,
        )
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("Pandoc no encontrado. Instálalo, por ejemplo:")
        print("  macOS:   brew install pandoc")
        print("  Windows: choco install pandoc")
        print("  Linux:   sudo apt install pandoc")
        return False


def find_lualatex() -> str | None:
    """Devuelve la ruta de lualatex si está en PATH o en rutas típicas de macOS."""
    from shutil import which

    path = which("lualatex")
    if path:
        return path
    for candidate in (
        "/Library/TeX/texbin/lualatex",
        "/usr/local/texlive/2024/bin/universal-darwin/lualatex",
        "/usr/local/texlive/2025/bin/universal-darwin/lualatex",
    ):
        if Path(candidate).is_file():
            return candidate
    return None


def check_lualatex() -> bool:
    latex = find_lualatex()
    if not latex:
        print("LuaLaTeX no encontrado. Necesario para generar PDF.")
        print()
        print("macOS (recomendado, ~100 MB):")
        print("  brew install --cask basictex")
        print("  eval \"$(/usr/libexec/path_helper)\"")
        print(f"  sudo tlmgr install {LATEX_PACKAGES_HINT}")
        print()
        print("macOS (completo):")
        print("  brew install --cask mactex-no-gui")
        print()
        print("Linux:")
        print("  sudo apt install texlive-luatex texlive-lang-spanish texlive-latex-extra")
        print()
        print("Mientras tanto: python3 generar_pdf.py --format html")
        return False

    try:
        subprocess.run(
            [latex, "--version"],
            check=True,
            capture_output=True,
            text=True,
        )
        print(f"LuaLaTeX detectado: {latex}")
        return True
    except (subprocess.CalledProcessError, OSError):
        print(f"No se pudo ejecutar {latex}")
        return False


def get_chapters(project_dir: Path) -> list[Path]:
    chapters = sorted(project_dir.glob("capitulo_[0-9][0-9].md"))
    return chapters


def build_metadata_override(args: argparse.Namespace) -> Path | None:
    """Metadatos temporales si el usuario pasa --author o --date."""
    if not args.author and not args.date:
        return None

    lines: list[str] = []
    meta_src = args.metadata_file or DEFAULT_METADATA
    if meta_src.exists():
        lines.append(meta_src.read_text(encoding="utf-8").rstrip())
    if args.author:
        lines.append(f"author: {args.author}")
    if args.date:
        lines.append(f"date: {args.date}")

    with tempfile.NamedTemporaryFile(
        mode="w",
        suffix=".yaml",
        prefix="cuaderno_meta_",
        delete=False,
        encoding="utf-8",
    ) as tmp:
        tmp.write("\n".join(lines) + "\n")
        return Path(tmp.name)


def merge_chapters(
    project_dir: Path,
    author: str | None,
    date: str | None,
) -> Path | None:
    chapters = get_chapters(project_dir)
    if not chapters:
        print(
            f"Error: no hay capitulo_XX.md en {project_dir}. "
            "Se esperan capitulo_01.md … capitulo_12.md."
        )
        return None

    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    pub_date = date or datetime.now().strftime("%Y-%m-%d")
    author_line = author or "Ing. Marlon Ernesto Figueroa Fuentes"

    with MASTER_MD.open("w", encoding="utf-8") as out:
        out.write(
            f"""# Cuadernillo de Arquitectura de Software

**Autor:** {author_line}  
**Fecha:** {pub_date}

"""
        )
        for i, ch_path in enumerate(chapters):
            if i > 0:
                out.write(PAGE_BREAK)
            body = ch_path.read_text(encoding="utf-8")
            out.write(body)
            if not body.endswith("\n"):
                out.write("\n")

    print(f"Maestro generado: {MASTER_MD} ({len(chapters)} capítulos)")
    return MASTER_MD


def mmdc_extra_args() -> list[str]:
    """Chrome del sistema (macOS) u omitir si no hay config."""
    if PUPPETEER_CONFIG.is_file():
        return ["-p", str(PUPPETEER_CONFIG)]
    return []


def run_mmdc(mmd_path: Path, out_path: Path, navy: bool = False) -> bool:
    """Renderiza un .mmd a PNG con mmdc local o npx."""
    extra = mmdc_extra_args()
    base_args = [
        "-i",
        str(mmd_path),
        "-o",
        str(out_path),
        "-b",
        "white",
        "-q",
        *extra,
    ]
    if navy and MERMAID_NAVY_CONFIG.is_file():
        base_args.extend(["-t", "base", "-c", str(MERMAID_NAVY_CONFIG)])
    commands = [
        ["mmdc", *base_args],
        ["npx", "-y", "@mermaid-js/mermaid-cli", *base_args],
    ]
    for cmd in commands:
        try:
            subprocess.run(
                cmd,
                check=True,
                capture_output=True,
                text=True,
                timeout=180,
            )
            if out_path.is_file():
                return True
        except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired):
            continue
    return False


def render_mermaid_blocks(md_path: Path, project_dir: Path) -> bool:
    """Sustituye bloques ```mermaid por imágenes PNG para Pandoc PDF/HTML."""
    text = md_path.read_text(encoding="utf-8")
    if not MERMAID_BLOCK_RE.search(text):
        return True

    DIAGRAM_DIR.mkdir(parents=True, exist_ok=True)
    failures = 0
    index = 0

    def repl(match: re.Match[str]) -> str:
        nonlocal index, failures
        body = match.group(1).strip()
        is_sequence = "sequenceDiagram" in body
        if is_sequence and "%%{init:" not in body:
            body = SEQUENCE_NAVY_INIT + body
        index += 1
        stem = f"mermaid_{index:02d}"
        mmd_file = DIAGRAM_DIR / f"{stem}.mmd"
        png_file = DIAGRAM_DIR / f"{stem}.png"
        mmd_file.write_text(body + "\n", encoding="utf-8")

        if not run_mmdc(mmd_file, png_file, navy=is_sequence):
            failures += 1
            print(f"Aviso: no se pudo renderizar diagrama {stem}.mmd")
            return match.group(0)

        try:
            rel = png_file.relative_to(project_dir).as_posix()
        except ValueError:
            rel = png_file.as_posix()
        caption = f"Diagrama {index}"
        return f"\n![{caption}]({rel})\n"

    rendered = MERMAID_BLOCK_RE.sub(repl, text)
    md_path.write_text(rendered, encoding="utf-8")
    if failures:
        print(
            "Instala Mermaid CLI: npm install -g @mermaid-js/mermaid-cli "
            "o usa npx (requiere Node.js)."
        )
        return False
    if index:
        print(f"Diagramas Mermaid renderizados: {index} -> {DIAGRAM_DIR}")
    return True


def run_pandoc(
    master_md: Path,
    output: Path,
    fmt: str,
    css_path: Path | None,
    metadata_path: Path | None,
    latex_header: Path | None = None,
    pdf_engine: str = "lualatex",
    work_dir: Path | None = None,
) -> bool:
    cmd: list[str] = [
        "pandoc",
        str(master_md),
        "-o",
        str(output),
        "--toc",
        "--toc-depth=3",
    ]

    if metadata_path and metadata_path.exists():
        cmd.append(f"--metadata-file={metadata_path}")

    if fmt == "html":
        cmd.extend(["--standalone", "--embed-resources"])
        css = css_path or DEFAULT_CSS
        if css.exists():
            cmd.append(f"--css={css}")
    else:
        cmd.append(f"--pdf-engine={pdf_engine}")
        header = latex_header or DEFAULT_LATEX_HEADER
        if header.exists():
            cmd.append(f"--include-in-header={header.resolve()}")

    cwd = work_dir or SCRIPT_DIR
    env = None
    latex_bin = find_lualatex()
    if fmt == "pdf" and latex_bin:
        tex_bin = str(Path(latex_bin).parent)
        env = {**os.environ, "PATH": f"{tex_bin}:{os.environ.get('PATH', '')}"}

    try:
        result = subprocess.run(
            cmd,
            check=True,
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
        )
        if result.stderr:
            print(result.stderr, end="")
        print(f"Salida {fmt.upper()} generada: {output}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error al ejecutar Pandoc (código {e.returncode}).")
        err = (e.stderr or "") + (e.stdout or "")
        if err.strip():
            print(err, end="")
        if fmt == "pdf":
            missing = re.findall(r"File `([^']+\.sty)' not found", err)
            if missing:
                pkgs = " ".join(p.replace(".sty", "") for p in sorted(set(missing)))
                print()
                print("Paquete(s) LaTeX faltante(s). En macOS con BasicTeX:")
                print(f"  sudo tlmgr install {pkgs}")
            else:
                print(
                    "Si faltan paquetes: sudo tlmgr install "
                    + LATEX_PACKAGES_HINT
                )
            print("Alternativa sin LaTeX: python3 generar_pdf.py --format html")
        return False


def main() -> int:
    args = parse_args()
    project_dir = args.project_dir.resolve()

    if not check_pandoc():
        return 1

    if args.format == "pdf" and not args.skip_latex_check:
        if not check_lualatex():
            return 1
        header = args.latex_header or DEFAULT_LATEX_HEADER
        if not header.exists():
            print(f"Falta plantilla LaTeX: {header}")
            return 1

    meta_path = args.metadata_file or DEFAULT_METADATA
    override = build_metadata_override(args)
    effective_meta = override or (meta_path if meta_path.exists() else None)

    author = args.author
    date = args.date

    master = merge_chapters(project_dir, author, date)
    if not master:
        return 1

    if not args.skip_mermaid:
        if not render_mermaid_blocks(master, project_dir):
            print("Error al renderizar diagramas Mermaid.")
            return 1

    ext = "html" if args.format == "html" else "pdf"
    default_out = BUILD_DIR / f"Cuaderno_Arquitectura.{ext}"
    output = args.output or default_out
    output.parent.mkdir(parents=True, exist_ok=True)

    css = args.css.resolve() if args.css else None

    print("=== Cuadernillo de Arquitectura de Software ===")
    print(f"Proyecto: {project_dir}")
    print(f"Formato:  {args.format}")

    latex_header = args.latex_header.resolve() if args.latex_header else None
    ok = run_pandoc(
        master,
        output,
        args.format,
        css,
        effective_meta,
        latex_header=latex_header,
        pdf_engine=args.pdf_engine,
        work_dir=project_dir,
    )

    if override and override.exists():
        override.unlink(missing_ok=True)

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())