#!/usr/bin/env python3
"""
Genera 2 PPTX:
  - cobertura_cervezas_aguas.pptx: solo CERVEZAS y AGUAS DANONE
  - cobertura_todos.pptx: los 4 genéricos
Ambos con 1 diapositiva por genérico por zona.
"""

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pathlib import Path

OUTPUT_DIR = Path('output')

FONT_NAME = 'Calibri'

ZONAS = [
    ('NOA NORTE', 'noa_norte'),
    ('SALTA CAPITAL (Salta + Valle sin Güemes viejo)', 'salta_capital'),
    ('INTERIOR SALTA SUR', 'interior_salta_sur'),
    ('INTERIOR SALTA NORTE', 'salta_norte'),
    ('JUJUY INTERIOR', 'jujuy_interior'),
]

GENERICOS_TODOS = [
    ('CERVEZAS', 'cervezas'),
    ('AGUAS SABORIZADAS', 'aguas_saborizadas'),
    ('AGUAS MINERAL', 'aguas_mineral'),
    ('SIDRAS Y LICORES', 'sidras_y_licores'),
    ('VINOS CCU', 'vinos_ccu'),
]

GENERICOS_PRINCIPALES = [
    ('CERVEZAS', 'cervezas'),
    ('AGUAS SABORIZADAS', 'aguas_saborizadas'),
    ('AGUAS MINERAL', 'aguas_mineral'),
]


def set_font(run, name=FONT_NAME, size=None, bold=False, color=None):
    run.font.name = name
    if size:
        run.font.size = Pt(size)
    run.font.bold = bold
    if color:
        run.font.color.rgb = color


def build_pptx(genericos, filename):
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    for zona_nombre, zona_slug in ZONAS:
        for gen_nombre, gen_slug in genericos:
            img_path = OUTPUT_DIR / f'cobertura_{zona_slug}_{gen_slug}.png'
            if not img_path.exists():
                print(f'  WARN: no existe {img_path}')
                continue

            slide = prs.slides.add_slide(prs.slide_layouts[6])

            # Título
            txBox = slide.shapes.add_textbox(
                Inches(0.4), Inches(0.1), Inches(12), Inches(0.55),
            )
            tf = txBox.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT
            run = p.add_run()
            run.text = f'{zona_nombre} — {gen_nombre}'
            set_font(run, size=28, bold=True, color=RGBColor(0x2E, 0x7D, 0x32))

            # Subtítulo
            txSub = slide.shapes.add_textbox(
                Inches(0.4), Inches(0.6), Inches(12), Inches(0.3),
            )
            tf_sub = txSub.text_frame
            tf_sub.word_wrap = True
            p_sub = tf_sub.paragraphs[0]
            p_sub.alignment = PP_ALIGN.LEFT
            run_sub = p_sub.add_run()
            run_sub.text = 'Barras: marcas 2025  |  Líneas: total genérico 2024 / 2025 / 2026'
            set_font(run_sub, size=11, bold=False, color=RGBColor(0x77, 0x77, 0x77))

            # Imagen
            margin_x = Inches(0.3)
            margin_top = Inches(0.95)
            img_w = prs.slide_width - 2 * margin_x
            img_h = prs.slide_height - margin_top - Inches(0.2)

            slide.shapes.add_picture(
                str(img_path),
                int(margin_x), int(margin_top),
                int(img_w), int(img_h),
            )

    out = OUTPUT_DIR / filename
    prs.save(str(out))
    print(f'Generado: {out}')


if __name__ == '__main__':
    build_pptx(GENERICOS_PRINCIPALES, 'cobertura_cervezas_aguas.pptx')
    build_pptx(GENERICOS_TODOS, 'cobertura_todos.pptx')
