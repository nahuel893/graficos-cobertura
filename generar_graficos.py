#!/usr/bin/env python3
"""
Genera gráficos de cobertura: Compradores por categoría (genérico).
Una imagen por genérico por zona.

Zonas:
  - CASA CENTRAL: sucursal 1 sin rutas Valle Salta
  - VALLE SALTA: sucursal 1, rutas específicas
  - CASA CENTRAL COMPLETA: toda la sucursal 1
  - INTERIOR SALTA SUR: Valle Salta + sucursales 3, 4, 5, 16
"""

import os
import psycopg2
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
from dotenv import load_dotenv
from pathlib import Path

load_dotenv()

# ── Configuración ───────────────────────────────────────────────
OUTPUT_DIR = Path('output')
OUTPUT_DIR.mkdir(exist_ok=True)

ANIOS_LINEAS = [2024, 2025, 2026]
ANIO_BARRAS = 2025
FV = 1

MESES = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun',
         'Jul', 'Ago', 'Sept', 'Oct', 'Nov', 'Dic']

MAX_MARCAS = 10

GENERICOS_INCLUIDOS = [
    'CERVEZAS',
    'AGUAS SABORIZADAS',
    'AGUAS MINERAL',
    'SIDRAS Y LICORES',
    'VINOS CCU',
]

MARCAS_POR_GENERICO = {
    'CERVEZAS': ['SALTA', 'HEINEKEN', 'IMPERIAL', 'SCHNEIDER', 'AMSTEL'],
}

# Subdivisión de AGUAS DANONE: mapeo subdivisión → marcas
SUBDIVISION_AGUAS = {
    'AGUAS SABORIZADAS': ['LEVITE', 'SER', 'BRIO', 'FULL SPORT'],
    'AGUAS MINERAL': ['VILLA DEL SUR', 'VILLAVICENCIO'],
}

# Sucursales por zona (para filtrar cob_sucursal_aguas)
ZONA_SUCS_AGUAS = {
    'NOA NORTE': None,
    'SALTA CAPITAL': [1],
    'INTERIOR SALTA SUR': [3, 4, 5, 16],
    'INTERIOR SALTA NORTE': [6, 7],
    'JUJUY INTERIOR': [9, 10, 11, 12, 13, 14, 15],
}

# Rutas reasignadas de suc 1 (Valle Salta) a suc 16
RUTAS_A_SUC16 = [85, 86, 87, 88, 118, 119]


# Sucursales que se suman a Valle Salta para la zona combinada
SUCS_INTERIOR = [3, 4, 5, 16]

# Sucursales Salta Norte
SUCS_SALTA_NORTE = [6, 7]

# Sucursales Jujuy Interior
SUCS_JUJUY = [9, 10, 11, 12, 13, 14, 15]

ZONAS = ['NOA NORTE', 'SALTA CAPITAL',
         'INTERIOR SALTA SUR', 'INTERIOR SALTA NORTE', 'JUJUY INTERIOR']

# ── Colores por marca ───────────────────────────────────────────
COLORES_MARCA = {
    'SALTA':         '#1565C0',
    'SCHNEIDER':     '#F5A623',
    'HEINEKEN':      '#4CAF50',
    'IMPERIAL':      '#F8E71C',
    'AMSTEL':        '#D0421B',
    'VILLA DEL SUR': '#B0B0B0',
    'VILLAVICENCIO': '#F5A623',
    'BRIO':          '#4CAF50',
    'LEVITE':        '#D0421B',
    'FULL SPORT':    '#F8E71C',
    'SER':           '#4A90D2',
    'SAENZ BRIONES': '#B0B0B0',
    'LA VICTORIA':   '#F5A623',
    'REAL':          '#D0421B',
    'EL ABUELO':     '#4CAF50',
    'PEHUENIA':      '#F8E71C',
    'MISTRAL':       '#4A90D2',
    'CONTROL C':     '#BD10E0',
    'COLON':         '#B0B0B0',
    'LA CELIA':      '#F5A623',
    'EUGENIO BUSTOS':'#D0421B',
    'GRAFFIGNA':     '#4CAF50',
    'SANTA SILVIA':  '#F8E71C',
    'O-61':          '#4A90D2',
}
_FALLBACK_COLORS = [
    '#B0B0B0', '#F5A623', '#D0421B', '#4CAF50', '#F8E71C',
    '#4A90D2', '#BD10E0', '#50E3C2', '#B8E986', '#8B572A',
]

COLORES_LINEAS = {
    2024: '#7B1FA2',
    2025: '#E65100',
    2026: '#2E7D32',
}
MARCADORES_LINEAS = {
    2024: 'D',
    2025: 'o',
    2026: 's',
}


def get_connection():
    return psycopg2.connect(
        host=os.getenv('IP_SERVER'),
        database=os.getenv('DATABASE'),
        user=os.getenv('POSTGRES_USER'),
        password=os.getenv('POSTGRES_PASSWORD'),
    )


def fetch_data(conn):
    """Obtiene todos los datos necesarios."""
    mapping = pd.read_sql("""
        SELECT DISTINCT generico, marca
        FROM gold.dim_articulo
        WHERE generico IS NOT NULL AND marca IS NOT NULL
    """, conn)

    # ── Preventista suc 1 (para subdivisión por rutas) ──────────
    df_marca_prev = pd.read_sql("""
        SELECT
            EXTRACT(YEAR FROM periodo)::int  AS anio,
            EXTRACT(MONTH FROM periodo)::int AS mes,
            id_ruta, marca,
            SUM(clientes_compradores) AS clientes
        FROM gold.cob_preventista_marca
        WHERE id_fuerza_ventas = %(fv)s
          AND id_sucursal = 1
          AND EXTRACT(YEAR FROM periodo) IN %(anios_barras)s
        GROUP BY 1, 2, id_ruta, marca
    """, conn, params={'fv': FV, 'anios_barras': tuple([ANIO_BARRAS])})

    df_gen_prev = pd.read_sql("""
        SELECT
            EXTRACT(YEAR FROM periodo)::int  AS anio,
            EXTRACT(MONTH FROM periodo)::int AS mes,
            id_ruta, generico,
            SUM(clientes_compradores) AS clientes
        FROM gold.cob_preventista_generico
        WHERE id_fuerza_ventas = %(fv)s
          AND id_sucursal = 1
          AND EXTRACT(YEAR FROM periodo) IN %(anios)s
        GROUP BY 1, 2, id_ruta, generico
    """, conn, params={'fv': FV, 'anios': tuple(ANIOS_LINEAS)})

    # ── Sucursales interior (3, 4, 5, 16) ───────────────────────
    df_marca_interior = pd.read_sql("""
        SELECT
            EXTRACT(MONTH FROM periodo)::int AS mes,
            marca,
            SUM(clientes_compradores) AS clientes
        FROM gold.cob_sucursal_marca
        WHERE id_fuerza_ventas = %(fv)s
          AND id_sucursal IN %(sucs)s
          AND EXTRACT(YEAR FROM periodo) = %(anio_barras)s
        GROUP BY 1, marca
    """, conn, params={'fv': FV, 'sucs': tuple(SUCS_INTERIOR), 'anio_barras': ANIO_BARRAS})

    df_gen_interior = pd.read_sql("""
        SELECT
            EXTRACT(YEAR FROM periodo)::int  AS anio,
            EXTRACT(MONTH FROM periodo)::int AS mes,
            generico,
            SUM(clientes_compradores) AS clientes
        FROM gold.cob_sucursal_generico
        WHERE id_fuerza_ventas = %(fv)s
          AND id_sucursal IN %(sucs)s
          AND EXTRACT(YEAR FROM periodo) IN %(anios)s
        GROUP BY 1, 2, generico
    """, conn, params={'fv': FV, 'sucs': tuple(SUCS_INTERIOR), 'anios': tuple(ANIOS_LINEAS)})

    # ── Sucursales Jujuy Interior (9-15) ─────────────────────
    df_marca_jujuy = pd.read_sql("""
        SELECT
            EXTRACT(MONTH FROM periodo)::int AS mes,
            marca,
            SUM(clientes_compradores) AS clientes
        FROM gold.cob_sucursal_marca
        WHERE id_fuerza_ventas = %(fv)s
          AND id_sucursal IN %(sucs)s
          AND EXTRACT(YEAR FROM periodo) = %(anio_barras)s
        GROUP BY 1, marca
    """, conn, params={'fv': FV, 'sucs': tuple(SUCS_JUJUY), 'anio_barras': ANIO_BARRAS})

    df_gen_jujuy = pd.read_sql("""
        SELECT
            EXTRACT(YEAR FROM periodo)::int  AS anio,
            EXTRACT(MONTH FROM periodo)::int AS mes,
            generico,
            SUM(clientes_compradores) AS clientes
        FROM gold.cob_sucursal_generico
        WHERE id_fuerza_ventas = %(fv)s
          AND id_sucursal IN %(sucs)s
          AND EXTRACT(YEAR FROM periodo) IN %(anios)s
        GROUP BY 1, 2, generico
    """, conn, params={'fv': FV, 'sucs': tuple(SUCS_JUJUY), 'anios': tuple(ANIOS_LINEAS)})

    # ── Sucursales Salta Norte (6, 7) ────────────────────────
    df_marca_snorte = pd.read_sql("""
        SELECT
            EXTRACT(MONTH FROM periodo)::int AS mes,
            marca,
            SUM(clientes_compradores) AS clientes
        FROM gold.cob_sucursal_marca
        WHERE id_fuerza_ventas = %(fv)s
          AND id_sucursal IN %(sucs)s
          AND EXTRACT(YEAR FROM periodo) = %(anio_barras)s
        GROUP BY 1, marca
    """, conn, params={'fv': FV, 'sucs': tuple(SUCS_SALTA_NORTE), 'anio_barras': ANIO_BARRAS})

    df_gen_snorte = pd.read_sql("""
        SELECT
            EXTRACT(YEAR FROM periodo)::int  AS anio,
            EXTRACT(MONTH FROM periodo)::int AS mes,
            generico,
            SUM(clientes_compradores) AS clientes
        FROM gold.cob_sucursal_generico
        WHERE id_fuerza_ventas = %(fv)s
          AND id_sucursal IN %(sucs)s
          AND EXTRACT(YEAR FROM periodo) IN %(anios)s
        GROUP BY 1, 2, generico
    """, conn, params={'fv': FV, 'sucs': tuple(SUCS_SALTA_NORTE), 'anios': tuple(ANIOS_LINEAS)})

    # ── Todas las sucursales (NOA NORTE) ───────────────────────
    df_marca_todas = pd.read_sql("""
        SELECT
            EXTRACT(MONTH FROM periodo)::int AS mes,
            marca,
            SUM(clientes_compradores) AS clientes
        FROM gold.cob_sucursal_marca
        WHERE id_fuerza_ventas = %(fv)s
          AND EXTRACT(YEAR FROM periodo) = %(anio_barras)s
        GROUP BY 1, marca
    """, conn, params={'fv': FV, 'anio_barras': ANIO_BARRAS})

    df_gen_todas = pd.read_sql("""
        SELECT
            EXTRACT(YEAR FROM periodo)::int  AS anio,
            EXTRACT(MONTH FROM periodo)::int AS mes,
            generico,
            SUM(clientes_compradores) AS clientes
        FROM gold.cob_sucursal_generico
        WHERE id_fuerza_ventas = %(fv)s
          AND EXTRACT(YEAR FROM periodo) IN %(anios)s
        GROUP BY 1, 2, generico
    """, conn, params={'fv': FV, 'anios': tuple(ANIOS_LINEAS)})

    # ── Aguas Danone subdivisión (todas las sucursales) ─────────
    df_aguas = pd.read_sql("""
        SELECT
            EXTRACT(YEAR FROM periodo)::int  AS anio,
            EXTRACT(MONTH FROM periodo)::int AS mes,
            id_sucursal,
            subdivision_aguas,
            SUM(clientes_compradores) AS clientes
        FROM gold.cob_sucursal_aguas
        WHERE id_fuerza_ventas = %(fv)s
          AND EXTRACT(YEAR FROM periodo) IN %(anios)s
        GROUP BY 1, 2, id_sucursal, subdivision_aguas
    """, conn, params={'fv': FV, 'anios': tuple(ANIOS_LINEAS)})

    return (mapping, df_marca_prev, df_gen_prev,
            df_marca_interior, df_gen_interior,
            df_marca_snorte, df_gen_snorte,
            df_marca_jujuy, df_gen_jujuy,
            df_marca_todas, df_gen_todas,
            df_aguas)



def color_marca(marca, idx):
    return COLORES_MARCA.get(marca, _FALLBACK_COLORS[idx % len(_FALLBACK_COLORS)])


def plot_generico(zona, generico, marcas_plot, df_bars, df_gen_lines):
    """Genera una imagen para un genérico + zona."""
    fig, ax = plt.subplots(figsize=(16, 7.5))
    fig.patch.set_facecolor('white')

    n_marcas = len(marcas_plot)
    x = np.arange(12)
    total_bar_width = 0.75
    width = total_bar_width / max(n_marcas, 1)

    for i, marca in enumerate(marcas_plot):
        df_m = df_bars[df_bars['marca'] == marca]
        vals = pd.Series(0.0, index=range(1, 13))
        for _, row in df_m.iterrows():
            vals[int(row['mes'])] = row['clientes']
        vals = vals.values

        offset = (i - n_marcas / 2 + 0.5) * width
        color = color_marca(marca, i)

        bars = ax.bar(
            x + offset, vals, width,
            label=marca, color=color, alpha=0.88,
            edgecolor='white', linewidth=0.5, zorder=2,
        )

        for bar_obj, val in zip(bars, vals):
            if val > 0:
                ax.text(
                    bar_obj.get_x() + bar_obj.get_width() / 2,
                    bar_obj.get_height() * 0.5,
                    f'{int(val):,}'.replace(',', '.'),
                    ha='center', va='center',
                    fontsize=8, rotation=90, fontweight='bold',
                    color='#333333', zorder=5,
                )

    ax2 = ax.twinx()

    # Recolectar datos de todas las líneas para ajustar etiquetas
    line_data = {}  # {yr: {x: y}}
    for yr in ANIOS_LINEAS:
        df_line = df_gen_lines[df_gen_lines['anio'] == yr].copy()
        if df_line.empty:
            continue
        df_line = df_line.groupby('mes')['clientes'].sum().reindex(range(1, 13))
        vals = df_line.values

        mask = ~pd.isna(vals)
        x_pts = np.where(mask)[0]
        y_pts = vals[mask].astype(float)
        if len(x_pts) == 0:
            continue

        color = COLORES_LINEAS.get(yr, '#888888')
        marker = MARCADORES_LINEAS.get(yr, 'o')

        ax2.plot(
            x_pts, y_pts,
            color=color, marker=marker, markersize=7,
            linewidth=2.5, label=str(yr), zorder=4,
            markeredgecolor='white', markeredgewidth=0.8,
        )
        line_data[yr] = dict(zip(x_pts, y_pts))

    # Calcular offsets para etiquetas cercanas por cada mes
    all_line_vals = []
    for yr in line_data:
        for xi, yi in line_data[yr].items():
            all_line_vals.append(yi)
    y_range = (max(all_line_vals) - min(all_line_vals)) if all_line_vals else 1
    min_gap = y_range * 0.06  # distancia mínima entre etiquetas (6% del rango)

    for xi in range(12):
        # Juntar todos los puntos en este mes
        points = []
        for yr in line_data:
            if xi in line_data[yr]:
                points.append((line_data[yr][xi], yr))
        if not points:
            continue

        # Ordenar por valor Y
        points.sort(key=lambda p: p[0])

        # Calcular offsets: separar etiquetas que se pisan
        offsets = {}
        if len(points) == 1:
            offsets[points[0][1]] = 13
        else:
            # Chequear pares y separar
            y_offsets = [13] * len(points)
            for j in range(1, len(points)):
                diff = points[j][0] - points[j - 1][0]
                if diff < min_gap:
                    y_offsets[j - 1] = -16  # abajo
                    y_offsets[j] = 16       # arriba
            for j, (_, yr) in enumerate(points):
                offsets[yr] = y_offsets[j]

        # Anotar
        for yr in offsets:
            yi = line_data[yr][xi]
            color = COLORES_LINEAS.get(yr, '#888888')
            va = 'bottom' if offsets[yr] > 0 else 'top'
            ax2.annotate(
                f'{int(yi):,}'.replace(',', '.'),
                (xi, yi), textcoords='offset points',
                xytext=(0, offsets[yr]),
                ha='center', va=va,
                fontsize=12, fontweight='bold', color=color,
                zorder=5,
            )

    ax.set_title(
        f'{zona}  ({generico})',
        fontsize=17, fontweight='bold', color='#2E7D32',
        pad=18, loc='center',
    )

    ax.set_xticks(x)
    ax.set_xticklabels(MESES, fontsize=11, fontweight='medium')

    fmt_num = mticker.FuncFormatter(lambda v, _: f'{int(v):,}'.replace(',', '.'))
    ax.yaxis.set_major_formatter(fmt_num)
    ax2.yaxis.set_major_formatter(fmt_num)
    ax.tick_params(axis='y', labelsize=9, colors='#555555')
    ax2.tick_params(axis='y', labelsize=9, colors='#555555')

    bar_max = df_bars['clientes'].max() if len(df_bars) else 1
    ax.set_ylim(0, bar_max * 1.35)

    ax.grid(axis='y', alpha=0.25, color='#AAAAAA', linewidth=0.6, zorder=0)
    ax.set_axisbelow(True)

    ax.spines['top'].set_visible(False)
    ax2.spines['top'].set_visible(False)
    ax.spines['left'].set_color('#CCCCCC')
    ax.spines['bottom'].set_color('#CCCCCC')
    ax2.spines['right'].set_color('#CCCCCC')

    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    legend = ax.legend(
        h1 + h2, l1 + l2,
        loc='upper center', bbox_to_anchor=(0.5, -0.06),
        ncol=min(len(h1 + h2), 8), fontsize=9.5,
        frameon=True, fancybox=True,
        edgecolor='#DDDDDD', facecolor='#FAFAFA',
        handlelength=1.5, columnspacing=1.8,
    )
    legend.get_frame().set_linewidth(0.5)

    plt.tight_layout(rect=[0, 0.06, 1, 1])
    nombre_gen = generico.lower().replace(' ', '_')
    nombre_zona = zona.lower().replace(' ', '_').replace('+', 'y')
    out = OUTPUT_DIR / f'cobertura_{nombre_zona}_{nombre_gen}.png'
    fig.savefig(out, dpi=160, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f'  Generado: {out}')


def get_zona_data(zona, gen_marcas, generico,
                  df_marca_prev, df_gen_prev,
                  df_marca_interior, df_gen_interior,
                  df_marca_snorte, df_gen_snorte,
                  df_marca_jujuy, df_gen_jujuy,
                  df_marca_todas, df_gen_todas,
                  df_aguas):
    """Devuelve (df_bars, df_gen) para una zona y genérico dados."""
    marcas_gen = gen_marcas[generico]
    is_aguas = generico in SUBDIVISION_AGUAS

    # ── BARRAS (marca) ──────────────────────────────────────────
    if zona == 'INTERIOR SALTA SUR':
        df_bars = df_marca_interior[df_marca_interior['marca'].isin(marcas_gen)].copy()
    elif zona == 'INTERIOR SALTA NORTE':
        df_bars = df_marca_snorte[df_marca_snorte['marca'].isin(marcas_gen)].copy()
    elif zona == 'JUJUY INTERIOR':
        df_bars = df_marca_jujuy[df_marca_jujuy['marca'].isin(marcas_gen)].copy()
    elif zona == 'NOA NORTE':
        df_bars = df_marca_todas[df_marca_todas['marca'].isin(marcas_gen)].copy()
    elif zona == 'SALTA CAPITAL':
        df_bars = df_marca_prev[df_marca_prev['marca'].isin(marcas_gen)].copy()
        df_bars = df_bars.groupby(['mes', 'marca'])['clientes'].sum().reset_index()
    else:
        df_bars = pd.DataFrame(columns=['mes', 'marca', 'clientes'])

    # ── LÍNEAS (genérico / subdivisión aguas) ───────────────────
    if is_aguas:
        sucs = ZONA_SUCS_AGUAS.get(zona)
        df_a = df_aguas[df_aguas['subdivision_aguas'] == generico].copy()
        if sucs is not None:
            df_a = df_a[df_a['id_sucursal'].isin(sucs)]
        df_gen = df_a.groupby(['anio', 'mes'])['clientes'].sum().reset_index()
    elif zona == 'INTERIOR SALTA SUR':
        df_gen = df_gen_interior[df_gen_interior['generico'] == generico].copy()
    elif zona == 'INTERIOR SALTA NORTE':
        df_gen = df_gen_snorte[df_gen_snorte['generico'] == generico].copy()
    elif zona == 'JUJUY INTERIOR':
        df_gen = df_gen_jujuy[df_gen_jujuy['generico'] == generico].copy()
    elif zona == 'NOA NORTE':
        df_gen = df_gen_todas[df_gen_todas['generico'] == generico].copy()
    elif zona == 'SALTA CAPITAL':
        df_gen = df_gen_prev[df_gen_prev['generico'] == generico].copy()
        df_gen = df_gen.groupby(['anio', 'mes'])['clientes'].sum().reset_index()
    else:
        df_gen = pd.DataFrame(columns=['anio', 'mes', 'clientes'])

    return df_bars, df_gen


def generate_charts(mapping, df_marca_prev, df_gen_prev,
                    df_marca_interior, df_gen_interior,
                    df_marca_snorte, df_gen_snorte,
                    df_marca_jujuy, df_gen_jujuy,
                    df_marca_todas, df_gen_todas,
                    df_aguas):
    """Genera una imagen PNG por cada genérico x zona."""
    # ── Reasignar rutas de suc 1 a suc 16 (interior) ─────────
    mask_m = df_marca_prev['id_ruta'].isin(RUTAS_A_SUC16)
    mask_g = df_gen_prev['id_ruta'].isin(RUTAS_A_SUC16)

    reasig_marca = df_marca_prev[mask_m].groupby(['mes', 'marca'])['clientes'].sum().reset_index()
    reasig_gen = df_gen_prev[mask_g].groupby(['anio', 'mes', 'generico'])['clientes'].sum().reset_index()

    df_marca_prev = df_marca_prev[~mask_m].copy()
    df_gen_prev = df_gen_prev[~mask_g].copy()

    df_marca_interior = pd.concat([df_marca_interior, reasig_marca], ignore_index=True)
    df_marca_interior = df_marca_interior.groupby(['mes', 'marca'])['clientes'].sum().reset_index()

    df_gen_interior = pd.concat([df_gen_interior, reasig_gen], ignore_index=True)
    df_gen_interior = df_gen_interior.groupby(['anio', 'mes', 'generico'])['clientes'].sum().reset_index()

    gen_marcas = mapping.groupby('generico')['marca'].apply(set).to_dict()

    # Agregar subdivisiones de aguas como pseudo-genéricos
    for subdiv, marcas in SUBDIVISION_AGUAS.items():
        gen_marcas[subdiv] = set(marcas)

    for zona in ZONAS:
        print(f'\n--- {zona} ---')

        for generico in GENERICOS_INCLUIDOS:
            if generico not in gen_marcas:
                continue

            df_bars, df_gen = get_zona_data(
                zona, gen_marcas, generico,
                df_marca_prev, df_gen_prev,
                df_marca_interior, df_gen_interior,
                df_marca_snorte, df_gen_snorte,
                df_marca_jujuy, df_gen_jujuy,
                df_marca_todas, df_gen_todas,
                df_aguas,
            )

            if df_bars.empty or df_bars['clientes'].sum() == 0:
                print(f'  {generico}: sin datos, saltando.')
                continue

            if generico in MARCAS_POR_GENERICO:
                marcas_plot = [m for m in MARCAS_POR_GENERICO[generico]
                               if m in df_bars['marca'].values]
            else:
                marcas_plot = (df_bars.groupby('marca')['clientes']
                               .sum()
                               .sort_values(ascending=False)
                               .head(MAX_MARCAS)
                               .index.tolist())

            plot_generico(zona, generico, marcas_plot, df_bars, df_gen)


def main():
    conn = get_connection()
    try:
        print('Consultando datos...')
        data = fetch_data(conn)
        print('Generando gráficos...')
        generate_charts(data[0], *data[1:])
        print('\nListo.')
    finally:
        conn.close()


if __name__ == '__main__':
    main()
