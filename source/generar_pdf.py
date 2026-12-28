#!/usr/bin/env python3
"""
Generador del Cuadernillo de Arquitectura de Software (Pandoc + Python).

Combina capitulo_01.md … capitulo_15.md desde el directorio source/ y genera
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
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_METADATA = SCRIPT_DIR / "metadata.yaml"
DEFAULT_CSS = SCRIPT_DIR / "styles.css"
DEFAULT_LATEX_HEADER = SCRIPT_DIR / "latex" / "cuaderno_header.tex"
PUPPETEER_CONFIG = SCRIPT_DIR / "latex" / "puppeteer-config.json"
MERMAID_NAVY_CONFIG = SCRIPT_DIR / "latex" / "mermaid-navy.json"
MERMAID_BW_CONFIG = SCRIPT_DIR / "latex" / "mermaid-bw.json"
MERMAID_WHITE_CONFIG = SCRIPT_DIR / "latex" / "mermaid-white.json"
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
FIGURA_HINT_RE = re.compile(
    r"<!--\s*figura:\s*(.+?)\s*-->\s*$",
    re.IGNORECASE,
)
CAPTION_IN_BODY_RE = re.compile(r"%%\s*caption:\s*(.+)", re.IGNORECASE)
HEADING_RE = re.compile(r"^#{2,4} +(.+)$", re.MULTILINE)
NODE_LABEL_RE = re.compile(
    r'(?:\[|\(\[|\(\()["\']?([^\]"\'|\n]{2,60})["\']?(?:\]|\)\])'
)
PARTICIPANT_RE = re.compile(
    r"participant\s+\S+\s+as\s+(.+)$",
    re.MULTILINE | re.IGNORECASE,
)
SUBGRAPH_RE = re.compile(
    r"subgraph\s+\S+\s+\[([^\]]+)\]",
    re.IGNORECASE,
)


def sanitize_caption(text: str) -> str:
    caption = re.sub(r"\s+", " ", text).strip(" .")
    caption = caption.replace("]", ")")
    caption = caption.replace("`", "")
    caption = re.sub(r"^#+\s*", "", caption)
    caption = re.sub(r"^\d+\.\s+", "", caption)
    return caption[:140]


def caption_from_heading(preceding: str) -> str:
    heads = HEADING_RE.findall(preceding)
    if not heads:
        return ""
    heading = sanitize_caption(heads[-1])
    heading = re.sub(
        r"^Ejemplo [ABC]\s*[—–-]*\s*",
        "",
        heading,
        flags=re.IGNORECASE,
    )
    return heading.strip(" :.—-")


def caption_from_body(body: str) -> str:
    in_body = CAPTION_IN_BODY_RE.search(body)
    if in_body:
        return sanitize_caption(in_body.group(1))
    if "stateDiagram" in body:
        kind = "Estados"
    elif "sequenceDiagram" in body:
        kind = "Secuencia"
    else:
        kind = ""
    subgraphs = [sanitize_caption(s) for s in SUBGRAPH_RE.findall(body)]
    if subgraphs:
        joined = ", ".join(subgraphs[:3])
        return f"{kind}: {joined}".strip(": ") if kind else joined
    participants = [sanitize_caption(p) for p in PARTICIPANT_RE.findall(body)]
    if participants:
        joined = ", ".join(participants[:4])
        return f"Secuencia: {joined}" if kind == "Secuencia" else joined
    labels: list[str] = []
    for raw in NODE_LABEL_RE.findall(body):
        label = sanitize_caption(raw)
        if (
            label
            and label not in labels
            and not label.startswith("%")
            and "themeVariables" not in label
        ):
            labels.append(label)
        if len(labels) >= 3:
            break
    if labels:
        joined = ", ".join(labels)
        return f"{kind}: {joined}".strip(": ") if kind else joined
    return ""


def take_figura_caption(preceding: str, body: str, index: int) -> tuple[str, str]:
    """Pie de figura descriptivo; consume `<!-- figura: ... -->` si existe."""
    hint = FIGURA_HINT_RE.search(preceding.rstrip())
    if hint:
        caption = sanitize_caption(hint.group(1))
        preceding = preceding[: hint.start()].rstrip() + "\n\n"
        if caption:
            return caption, preceding
    from_body = caption_from_body(body)
    if from_body:
        return from_body, preceding
    heading = caption_from_heading(preceding)
    if heading:
        return heading, preceding
    return f"Arquitectura del sistema ({index})", preceding

LATEX_PACKAGES_HINT = (
    "collection-langspanish polyglossia fontspec xcolor hyperref bookmark "
    "geometry titlesec listings enumitem tools booktabs caption "
    "fancyvrb fvextra lineno framed luaotfload lualatex-math unicode-math lm-math "
    "selnolig microtype upquote"
)

PAGE_BREAK = """
```{=latex}
\\newpage
```

"""

BAR_WIDTH = 28


def _enable_line_buffering() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(line_buffering=True)
            except (OSError, ValueError):
                pass


def _bar_glyphs() -> tuple[str, str]:
    encoding = sys.stderr.encoding or "utf-8"
    try:
        "█░".encode(encoding)
        return "█", "░"
    except (LookupError, UnicodeEncodeError):
        return "#", "-"


def _is_tty() -> bool:
    return sys.stderr.isatty()


class ProgressBar:
    """Barra de progreso en stderr (in-place en TTY; una linea por avance si no)."""

    def __init__(self, total: int, label: str = "") -> None:
        self.total = max(int(total), 1)
        self.label = label
        self.current = 0
        self._fill, self._empty = _bar_glyphs()
        self._last_non_tty = -1

    def set(self, current: int, detail: str = "") -> None:
        self.current = max(0, min(int(current), self.total))
        self._render(detail)

    def update(self, step: int = 1, detail: str = "") -> None:
        self.set(self.current + step, detail)

    def finish(self, detail: str = "") -> None:
        self.set(self.total, detail)
        if _is_tty():
            sys.stderr.write("\n")
            sys.stderr.flush()

    def note(self, message: str) -> None:
        if _is_tty():
            sys.stderr.write("\n")
        print(message, file=sys.stderr, flush=True)
        if _is_tty():
            self._render()

    def _render(self, detail: str = "") -> None:
        frac = self.current / self.total
        filled = int(BAR_WIDTH * frac)
        bar = self._fill * filled + self._empty * (BAR_WIDTH - filled)
        pct = int(frac * 100)
        prefix = f"{self.label} " if self.label else ""
        extra = f"  {detail}" if detail else ""
        line = f"{prefix}[{bar}] {self.current}/{self.total} {pct:3d}%{extra}"
        if _is_tty():
            sys.stderr.write("\r" + line.ljust(96))
            sys.stderr.flush()
            return
        if self.current != self._last_non_tty:
            self._last_non_tty = self.current
            print(line, file=sys.stderr, flush=True)


class PipelineProgress:
    """Una sola barra 0–100 para todo el pipeline (Mermaid pesa mas)."""

    def __init__(self) -> None:
        self.bar = ProgressBar(100, "Cuaderno")

    def stage(self, percent: int, detail: str) -> None:
        self.bar.set(percent, detail)

    def mermaid(self, index: int, total: int, stem: str) -> None:
        total = max(total, 1)
        pct = 12 + int(73 * index / total)
        self.stage(pct, f"Mermaid {index}/{total}  {stem}")

    def note(self, message: str) -> None:
        self.bar.note(message)

    def finish(self, detail: str = "Listo") -> None:
        self.bar.finish(detail)

    def spin_until(self, percent: int, label: str, stop: threading.Event) -> None:
        frames = "|/-\\"
        n = 0
        while not stop.wait(0.12):
            self.stage(percent, f"{label} {frames[n % 4]}")
            n += 1


def run_subprocess_with_spinner(
    cmd: list[str],
    label: str,
    *,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    progress: PipelineProgress | None = None,
    percent: int = 90,
) -> subprocess.CompletedProcess[str]:
    if not _is_tty() or progress is None:
        print(label, file=sys.stderr, flush=True)
        return subprocess.run(
            cmd,
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
        )

    stop = threading.Event()
    thread = threading.Thread(
        target=progress.spin_until,
        args=(percent, label, stop),
        daemon=True,
    )
    thread.start()
    try:
        return subprocess.run(
            cmd,
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
        )
    finally:
        stop.set()
        thread.join(timeout=0.4)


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
    progress: PipelineProgress | None = None,
) -> Path | None:
    chapters = get_chapters(project_dir)
    if not chapters:
        print(
            f"Error: no hay capitulo_XX.md en {project_dir}. "
            "Se esperan capitulo_01.md … capitulo_15.md."
        )
        return None

    BUILD_DIR.mkdir(parents=True, exist_ok=True)

    with MASTER_MD.open("w", encoding="utf-8") as out:
        for i, ch_path in enumerate(chapters, start=1):
            if i > 1:
                out.write(PAGE_BREAK)
            body = ch_path.read_text(encoding="utf-8")
            out.write(body)
            if not body.endswith("\n"):
                out.write("\n")
            if progress is not None:
                progress.stage(5 + int(5 * i / len(chapters)), f"Unir {ch_path.name}")

    print(f"Maestro generado: {MASTER_MD} ({len(chapters)} capítulos)", flush=True)
    return MASTER_MD


def mmdc_extra_args() -> list[str]:
    """Chrome del sistema (macOS) u omitir si no hay config."""
    if PUPPETEER_CONFIG.is_file():
        return ["-p", str(PUPPETEER_CONFIG)]
    return []


def run_mmdc(
    mmd_path: Path,
    out_path: Path,
    navy: bool = False,
    bw: bool = False,
    white: bool = False,
) -> bool:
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
    config_path: Path | None = None
    if bw and MERMAID_BW_CONFIG.is_file():
        config_path = MERMAID_BW_CONFIG
    elif navy and MERMAID_NAVY_CONFIG.is_file():
        config_path = MERMAID_NAVY_CONFIG
    elif white and MERMAID_WHITE_CONFIG.is_file():
        config_path = MERMAID_WHITE_CONFIG
    if config_path is not None:
        base_args.extend(
            [
                "-c",
                str(config_path),
                "-w",
                "2200",
                "-s",
                "2",
            ]
        )
    mmdc_bin = shutil.which("mmdc")
    local_bins = [
        Path("/tmp/node_modules/.bin/mmdc"),
        SCRIPT_DIR / "node_modules" / ".bin" / "mmdc",
    ]
    commands: list[list[str]] = []
    if mmdc_bin:
        commands.append([mmdc_bin, *base_args])
    for candidate in local_bins:
        if candidate.is_file() and str(candidate) not in {c[0] for c in commands}:
            commands.append([str(candidate), *base_args])
    commands.append(["npx", "-y", "@mermaid-js/mermaid-cli", *base_args])
    for cmd in commands:
        try:
            subprocess.run(
                cmd,
                check=True,
                capture_output=True,
                text=True,
                timeout=90,
            )
            if out_path.is_file():
                return True
        except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired):
            continue
    return False


def render_mermaid_blocks(
    md_path: Path,
    project_dir: Path,
    progress: PipelineProgress | None = None,
) -> bool:
    """Sustituye bloques ```mermaid por imágenes PNG para Pandoc PDF/HTML."""
    text = md_path.read_text(encoding="utf-8")
    matches = list(MERMAID_BLOCK_RE.finditer(text))
    if not matches:
        return True

    DIAGRAM_DIR.mkdir(parents=True, exist_ok=True)
    cache_dir = DIAGRAM_DIR / "_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    png_by_source: dict[str, Path] = {}
    for cached_png in cache_dir.glob("*.png"):
        png_by_source[cached_png.stem] = cached_png

    failures = 0
    pieces: list[str] = []
    last = 0
    total = len(matches)

    for index, match in enumerate(matches, start=1):
        preceding = text[last:match.start()]
        body = match.group(1).strip()
        caption, preceding = take_figura_caption(preceding, body, index)
        pieces.append(preceding)
        is_bw = "%% bw" in body
        is_sequence = "sequenceDiagram" in body
        if is_sequence and not is_bw and "%%{init:" not in body:
            body = SEQUENCE_NAVY_INIT + body
        theme = "bw" if is_bw else "navy" if is_sequence else "white"
        stem = f"mermaid_{index:02d}"
        mmd_file = DIAGRAM_DIR / f"{stem}.mmd"
        png_file = DIAGRAM_DIR / f"{stem}.png"
        theme_file = DIAGRAM_DIR / f"{stem}.theme"
        mmd_body = body + "\n"
        digest = hashlib.sha1(f"{theme}\n{mmd_body}".encode("utf-8")).hexdigest()[:16]
        cached = png_by_source.get(digest)
        unchanged = (
            mmd_file.is_file()
            and mmd_file.read_text(encoding="utf-8") == mmd_body
            and png_file.is_file()
            and png_file.stat().st_size > 400
            and png_file.stat().st_mtime >= mmd_file.stat().st_mtime
            and theme_file.is_file()
            and theme_file.read_text(encoding="utf-8").strip() == theme
        )
        if not unchanged:
            mmd_file.write_text(mmd_body, encoding="utf-8")
        if progress is not None:
            progress.mermaid(index, total, stem)
        else:
            print(f"Mermaid {index}/{total}  {stem}", flush=True)

        if unchanged:
            rendered = True
        elif cached is not None and cached.is_file():
            if cached.resolve() != png_file.resolve():
                shutil.copy2(cached, png_file)
            theme_file.write_text(theme + "\n", encoding="utf-8")
            rendered = True
        else:
            rendered = run_mmdc(
                mmd_file,
                png_file,
                navy=is_sequence,
                bw=is_bw,
                white=theme == "white",
            )
            if rendered:
                cached_png = cache_dir / f"{digest}.png"
                shutil.copy2(png_file, cached_png)
                png_by_source[digest] = cached_png
                theme_file.write_text(theme + "\n", encoding="utf-8")
        if not rendered:
            failures += 1
            if progress is not None:
                progress.note(f"Aviso: no se pudo renderizar diagrama {stem}.mmd")
            else:
                print(f"Aviso: no se pudo renderizar diagrama {stem}.mmd", flush=True)
            pieces.append(match.group(0))
        else:
            try:
                rel = png_file.relative_to(project_dir).as_posix()
            except ValueError:
                rel = png_file.as_posix()
            pieces.append(
                "\n```{=latex}\n\\par\\penalty-200\n```\n"
                f"![{caption}]({rel})\n"
            )
        last = match.end()

    pieces.append(text[last:])
    md_path.write_text("".join(pieces), encoding="utf-8")
    if failures:
        print(
            "Instala Mermaid CLI: npm install -g @mermaid-js/mermaid-cli "
            "o usa npx (requiere Node.js).",
            flush=True,
        )
        return False
    print(f"Diagramas Mermaid renderizados: {total} -> {DIAGRAM_DIR}", flush=True)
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
    progress: PipelineProgress | None = None,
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
        latex_dir = str((SCRIPT_DIR / "latex").resolve())
        env = {
            **os.environ,
            "PATH": f"{tex_bin}:{os.environ.get('PATH', '')}",
            "TEXINPUTS": f"{latex_dir}:{os.environ.get('TEXINPUTS', '')}:",
        }

    engine_label = (
        f"Compilando {fmt.upper()} (Pandoc + {pdf_engine})"
        if fmt == "pdf"
        else "Compilando HTML (Pandoc)"
    )
    result = run_subprocess_with_spinner(
        cmd,
        engine_label,
        cwd=cwd,
        env=env,
        progress=progress,
        percent=92,
    )
    if result.returncode == 0:
        if result.stderr:
            print(result.stderr, end="", flush=True)
        print(f"Salida {fmt.upper()} generada: {output}", flush=True)
        return True

    print(f"Error al ejecutar Pandoc (código {result.returncode}).", flush=True)
    err = (result.stderr or "") + (result.stdout or "")
    if err.strip():
        print(err, end="", flush=True)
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
    _enable_line_buffering()
    args = parse_args()
    project_dir = args.project_dir.resolve()
    progress = PipelineProgress()

    print("=== Cuadernillo de Arquitectura de Software ===", flush=True)
    print(f"Proyecto: {project_dir}", flush=True)
    print(f"Formato:  {args.format}", flush=True)

    progress.stage(2, "Comprobar Pandoc")
    if not check_pandoc():
        return 1

    if args.format == "pdf" and not args.skip_latex_check:
        progress.stage(4, "Comprobar LuaLaTeX")
        if not check_lualatex():
            return 1
        header = args.latex_header or DEFAULT_LATEX_HEADER
        if not header.exists():
            print(f"Falta plantilla LaTeX: {header}", flush=True)
            return 1

    meta_path = args.metadata_file or DEFAULT_METADATA
    override = build_metadata_override(args)
    effective_meta = override or (meta_path if meta_path.exists() else None)

    progress.stage(6, "Unir capítulos")
    master = merge_chapters(project_dir, progress)
    if not master:
        return 1

    if not args.skip_mermaid:
        progress.stage(12, "Renderizar diagramas Mermaid")
        if not render_mermaid_blocks(master, project_dir, progress):
            print("Error al renderizar diagramas Mermaid.", flush=True)
            return 1
    else:
        progress.stage(85, "Mermaid omitido")

    ext = "html" if args.format == "html" else "pdf"
    default_out = BUILD_DIR / f"Cuaderno_Arquitectura.{ext}"
    output = args.output or default_out
    output.parent.mkdir(parents=True, exist_ok=True)

    css = args.css.resolve() if args.css else None
    latex_header = args.latex_header.resolve() if args.latex_header else None

    progress.stage(88, f"Compilar {args.format.upper()}")
    ok = run_pandoc(
        master,
        output,
        args.format,
        css,
        effective_meta,
        latex_header=latex_header,
        pdf_engine=args.pdf_engine,
        work_dir=project_dir,
        progress=progress,
    )

    if override and override.exists():
        override.unlink(missing_ok=True)

    if ok:
        progress.finish(f"Salida {args.format.upper()}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())