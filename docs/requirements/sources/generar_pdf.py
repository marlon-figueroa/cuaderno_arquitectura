#!/usr/bin/env python3
"""
Generador de PDF para Cuadernillo de Arquitectura de Software

Este script utiliza Pandoc para generar un PDF profesional con la estructura
definida en el índice. Combina todos los capítulos y aplica estilos CSS.

Requisitos:
- pip install pandoc python-dateutil jinja2

Uso:
    python generar_pdf.py [--output=C:\ruta\salida\Cuaderno_Arquitectura.pdf] 
                         [--author="Autor del documento"]
                         [--date="YYYY-MM-DD"]
                         [--css=ruta/al/estilos.css] [--theme=nombre_tema]
"""

import os
import sys
import argparse
from pathlib import Path
from datetime import datetime


def parse_args():
    parser = argparse.ArgumentParser(description='Generador PDF para Cuadernillo de Arquitectura')
    parser.add_argument('--output', type=str, default=None, 
                       help='Ruta de salida del PDF (por defecto: ./Cuaderno_Arquitectura.pdf)')
    parser.add_argument('--author', type=str, default=None,
                       help='Autor del documento (se extrae de metadata.yaml o input)')
    parser.add_argument('--date', type=str, default=None,
                       help='Fecha de publicación en formato YYYY-MM-DD')
    parser.add_argument('--css', type=str, default=None,
                       help='Ruta al archivo CSS personalizado')
    parser.add_argument('--theme', type=str, default=None,
                       help='Nombre del tema (usa templates predefinidas)')
    parser.add_argument('--docs-dir', type=str, 
                       default=os.path.join(os.path.dirname(__file__), '..', '..'),
                       help='Directorio raíz del proyecto (por defecto: ../..)')
    return parser.parse_args()


def get_chapters(docs_dir):
    """Obtener lista de capítulos ordenados."""
    chapters = []
    docs_path = Path(docs_dir) / 'docs'
    
    if not docs_path.exists():
        print(f"Error: El directorio {docs_path} no existe.")
        return chapters
    
    # Buscar archivos capitulo_XX.md
    patterns = [
        docs_path.glob('capitulo_*.md'),
        docs_path.glob('capítulo_*.md'),  # con tilde si el sistema lo soporta
        docs_path.glob('01_intro*.md'),     # patrón alternativo
        docs_path.glob('ch*.md')            # chapters genéricos
    ]
    
    for pattern in patterns:
        files = list(pattern)
        if files:
            chapters.extend(files)
            break  # tomar solo el primer patrón encontrado
    
    # Ordenar por número de capítulo (si es posible extraerlo)
    def extract_num(filename):
        stem = Path(filename).stem
        try:
            return int(stem.replace('capitulo_', '').replace('intro', '')) if 'intro' in stem else 0
        except ValueError:
            return 0
    
    chapters.sort(key=extract_num)
    return chapters


def build_cover(title, author=None, date=None, theme=None):
    """Generar portada para cada capítulo."""
    
    today = datetime.now().strftime('%Y-%m-%d') if not date else date
    
    markdown_cover = f"""# Cuadernillo de Arquitectura de Software

## {title}

Autor: {author or "Desconocido"}  
Fecha: {today}

---
"""
    return markdown_cover


def add_page_break():
    """Añadir break para nueva página."""
    return "\\---\\n"


def merge_chapters(docs_dir, output_pdf):
    """Combinar todos los capítulos en un único archivo .md con portadas."""
    
    chapters = get_chapters(docs_dir)
    
    if not chapters:
        print("Error: No se encontraron archivos capitulo_*.md")
        return None
    
    # Crear un archivo maestro
    master_md = Path(docs_dir) / 'maestro.md'
    
    with open(master_md, 'w', encoding='utf-8') as out:
        
        # Añadir portada principal del documento
        cover_main = """# Cuadernillo de Arquitectura de Software

---
"""
        out.write(cover_main)
        
        # Añadir cada capítulo con su propia portada
        for idx, ch in enumerate(chapters, 1):
            # Extraer título del archivo (últimas palabras antes de .md)
            stem = ch.stem
            title = 'Capítulo ' + stem.replace('capitulo_', '').replace('_intro', '') if '_' in stem else stem
            
            break_char = add_page_break()
            
            # Añadir portada específica del capítulo
            cover_ch = build_cover(title, date=today)
            
            out.write(cover_ch)
            out.write(Path(ch).read_text(encoding='utf-8'))
            out.write(break_char)
        
        # Añadir índice final (si no existe ya)
        out.write("""---

# Índice

## Primera parte: Fundamentos  
- Cap. 1: Introducción a la arquitectura de software y principios de diseño
- Cap. 2: Decisiones arquitectónicas, contexto, trade-offs y gobierno

## Segunda parte: Estilos y patrones
- Cap. 3: Monolito, monolito modular y microservicios  
- Cap. 4: Arquitecturas orientadas a eventos y sistemas distribuidos
- Cap. 5: APIs, integración y ecosistemas

## Tercera parte: Cloud y operaciones
- Cap. 6: Arquitectura cloud-native, contenedores y orquestación
- Cap. 7: Serverless, edge y plataformas para desarrolladores

## Cuarta parte: IA, calidad y seguridad  
- Cap. 8: Arquitecturas para IA, agentes y automatización
- Cap. 9: DevSecOps, seguridad por diseño y cumplimiento  
- Cap. 10: Observabilidad, confiabilidad y calidad continua

## Quinta parte: Evolución y modernización
- Cap. 11: Modernización de aplicaciones y gestión de deuda técnica  
- Cap. 12: Casos de uso, decisiones y guía práctica de adopción

---

*Generado con Pandoc + Python*

---
""")
    
    return master_md


def generate_pdf(master_md, output_pdf, css_path=None, metadata_yaml=None):
    """Usar Pandoc para generar PDF."""
    
    try:
        import subprocess
        
        cmd = ['pandoc', str(master_md), '-o', str(output_pdf)]
        
        # Añadir CSS si existe
        if css_path and Path(css_path).exists():
            cmd.append('--css=' + css_path)
        
        # Añadir metadatos YAML si existen
        if metadata_yaml and Path(metadata_yaml).exists():
            cmd.append('--metadata-file=' + str(metadata_yaml))
        
        # Añadir parámetros de Pandoc para mejor tipografía
        cmd.extend([
            '--pdf-engine=lualatex',  # mejor soporte Unicode que pdflatex
            '--toc',                  # tabla de contenidos automática
            '--toc-depth=3'           # incluir títulos hasta nivel 3 (H3)
        ])
        
        subprocess.run(cmd, check=True)
        print(f"PDF generado exitosamente: {output_pdf}")
        
    except ImportError:
        print("Error: Falta Pandoc. Instalarlo con:")
        print("  choco install pandoc")
        return False
        
    except Exception as e:
        print(f"Error durante la generación del PDF: {e}")
        return False
    
    return True


def main():
    args = parse_args()
    
    # Determinar rutas
    docs_dir = args.docs_dir if args.docs_dir else os.path.dirname(__file__)
    output_pdf = args.output or os.path.join(docs_dir, 'Cuaderno_Arquitectura.pdf')
    
    print(f"=== Generador de PDF para Cuadernillo de Arquitectura ===")
    print(f"Directorio de documentos: {docs_dir}")
    print(f"Ruta de salida: {output_pdf}")
    
    # Paso 1: Comprobar Pandoc instalado
    try:
        subprocess.run(['pandoc', '--version'], check=True, capture_output=True)
        print("✓ Pandoc detectado.")
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("✗ Pandoc no encontrado. Instalar primero con 'choco install pandoc'")
        return
    
    # Paso 2: Crear archivo maestro combinado
    master_md = merge_chapters(docs_dir, output_pdf)
    
    if not master_md or not Path(master_md).exists():
        print("Error al generar el archivo maestro.")
        return
    
    # Paso 3: Generar PDF
    css_path = args.css if args.css else None
    
    success = generate_pdf(
        master_md, 
        output_pdf, 
        css_path=css_path
    )
    
    if success:
        print(f"\n✅ PDF listo en: {output_pdf}")
        print("\nTipos de archivos generados:")
        print("- .pdf (versión final)")
        print("- .html (opcional si se añade --to html) ")
    
    return 0


if __name__ == '__main__':
    sys.exit(main())
