# Gold Layer - Esquema Estrella (Star Schema)

Base de datos: PostgreSQL. Schema: `gold`.
Datos de una distribuidora de bebidas. El ETL extrae de Chess ERP API.

## Reglas criticas

- **IDs compuestos por sucursal**: `id_vendedor`, `id_personal`, `id_ruta` son unicos **por sucursal**, NO globalmente. Siempre JOIN con `id_sucursal`.
- **Fuerzas de venta**: Existen FV1 y FV4. Cada una tiene sus propias rutas y preventistas.
- **Cobertura**: Cuenta clientes con neto positivo (SUM por cliente > 0), no filas individuales.
- **No hay FKs** entre tablas (por diseno medallion). Los JOINs son logicos.

---

## Dimensiones

### gold.dim_tiempo
Calendario pre-generado.
```sql
fecha DATE PRIMARY KEY,        -- '2025-01-15'
dia INTEGER,                   -- 15
dia_semana INTEGER,            -- 1-7
nombre_dia VARCHAR(15),        -- 'Miércoles'
semana INTEGER,                -- 3
mes INTEGER,                   -- 1
nombre_mes VARCHAR(15),        -- 'Enero'
trimestre INTEGER,             -- 1
anio INTEGER                   -- 2025
```

### gold.dim_sucursal
```sql
id_sucursal INTEGER PRIMARY KEY,
descripcion VARCHAR(100)
```

### gold.dim_deposito
Jerarquia: deposito -> sucursal.
```sql
id_deposito INTEGER PRIMARY KEY,
descripcion VARCHAR(255),
id_sucursal INTEGER,
des_sucursal VARCHAR(100)
```

### gold.dim_vendedor
**PK compuesta**: `(id_vendedor, id_sucursal)`. Un mismo id_vendedor puede existir en distintas sucursales.
```sql
id_vendedor INTEGER NOT NULL,
des_vendedor VARCHAR(150),
id_fuerza_ventas INTEGER,      -- 1 o 4
id_sucursal INTEGER NOT NULL,
des_sucursal VARCHAR(100),
PRIMARY KEY (id_vendedor, id_sucursal)
```

### gold.dim_articulo
Agrupaciones pivoteadas desde la API (MARCA, GENERICO, CALIBRE, PROVEED, UNIDAD DE NEGOCIO).
```sql
id_articulo INTEGER PRIMARY KEY,
des_articulo VARCHAR(200),
marca VARCHAR(150),
generico VARCHAR(150),
calibre VARCHAR(150),
proveedor VARCHAR(150),
unidad_negocio VARCHAR(150),
factor_hectolitros NUMERIC(12,8)  -- Factor de conversion a hectolitros
```

### gold.dim_cliente
Desnormalizada con sucursal, marketing, rutas por fuerza de venta.
```sql
id_cliente INTEGER PRIMARY KEY,
razon_social VARCHAR(150),
fantasia VARCHAR(150),

-- Sucursal
id_sucursal INTEGER,
des_sucursal VARCHAR(100),

-- Marketing
id_canal_mkt INTEGER,
des_canal_mkt VARCHAR(100),
id_segmento_mkt INTEGER,
des_segmento_mkt VARCHAR(100),
id_subcanal_mkt INTEGER,
des_subcanal_mkt VARCHAR(100),

-- Ruta/Preventista por Fuerza de Ventas
id_ruta_fv1 INTEGER,
des_personal_fv1 VARCHAR(150),
id_ruta_fv4 INTEGER,
des_personal_fv4 VARCHAR(150),

-- Clasificacion
id_ramo INTEGER,
des_ramo VARCHAR(100),
id_localidad INTEGER,
des_localidad VARCHAR(100),
id_provincia VARCHAR(10),
des_provincia VARCHAR(100),

-- Geolocalizacion
latitud NUMERIC(15,6),
longitud NUMERIC(15,6),

-- Comercial
id_lista_precio INTEGER,
des_lista_precio VARCHAR(100),
telefono_fijo VARCHAR(50),
telefono_movil VARCHAR(50),
anulado BOOLEAN DEFAULT FALSE
```

---

## Tablas de hechos

### gold.fact_ventas
Cada fila = una linea de comprobante de venta (factura, nota de credito, etc).
```sql
id SERIAL PRIMARY KEY,

-- Claves de dimension
id_cliente INTEGER,
id_articulo INTEGER,
id_vendedor INTEGER,
id_sucursal INTEGER,
fecha_comprobante DATE,

-- Identificacion documento
id_documento VARCHAR(20),      -- Tipo (FAC, NCA, etc)
letra CHAR(1),                 -- A, B, etc
serie INTEGER,
nro_doc INTEGER,
anulado BOOLEAN DEFAULT FALSE,

-- Metricas
cantidades_con_cargo NUMERIC(15,4),
cantidades_sin_cargo NUMERIC(15,4),
cantidades_total NUMERIC(15,4),    -- con_cargo + sin_cargo (puede ser negativo en NC)
subtotal_neto NUMERIC(15,4),
subtotal_final NUMERIC(15,4),
bonificacion NUMERIC(8,4),
cantidad_total_htls NUMERIC(15,4)  -- cantidades_total * factor_hectolitros
```
**Indices**: fecha_comprobante, id_cliente, id_articulo, id_vendedor, id_sucursal.

**JOIN a dim_vendedor**: `ON fv.id_vendedor = dv.id_vendedor AND fv.id_sucursal = dv.id_sucursal`

### gold.fact_stock
Cada fila = stock de un articulo en un deposito para una fecha.
```sql
id SERIAL PRIMARY KEY,
date_stock DATE NOT NULL,
id_deposito INTEGER NOT NULL,
id_articulo INTEGER NOT NULL,
cant_bultos NUMERIC(15,4),
cant_unidades NUMERIC(15,4),
cantidad_total_htls NUMERIC(15,4)  -- cant_bultos * factor_hectolitros
```
**UNIQUE**: `(date_stock, id_deposito, id_articulo)`

---

## Tablas de cobertura (agregaciones mensuales)

Miden cuantos clientes distintos compraron (con neto > 0) y el volumen total, agrupados por distintas aperturas.

### gold.cob_preventista_marca
Por preventista/ruta/sucursal/marca. Apertura mas granular.
```sql
id SERIAL PRIMARY KEY,
periodo DATE NOT NULL,             -- Primer dia del mes ('2025-01-01')
id_fuerza_ventas INTEGER NOT NULL, -- 1 o 4
id_vendedor INTEGER,
id_ruta INTEGER,                   -- Ruta segun fuerza de venta
id_sucursal INTEGER,
ds_sucursal VARCHAR(100),
marca VARCHAR(150),
clientes_compradores INTEGER,      -- COUNT(DISTINCT id_cliente) con neto > 0
volumen_total NUMERIC(15,4)        -- SUM de cantidades netas
```
**UNIQUE**: `(periodo, id_fuerza_ventas, id_vendedor, id_ruta, id_sucursal, marca)`

### gold.cob_sucursal_marca
Por sucursal/marca (sin detalle de preventista/ruta).
```sql
id SERIAL PRIMARY KEY,
periodo DATE NOT NULL,
id_fuerza_ventas INTEGER NOT NULL,
id_sucursal INTEGER,
ds_sucursal VARCHAR(100),
marca VARCHAR(150),
clientes_compradores INTEGER,
volumen_total NUMERIC(15,4)
```
**UNIQUE**: `(periodo, id_fuerza_ventas, id_sucursal, marca)`

### gold.cob_preventista_generico
Por preventista/ruta/sucursal/generico.
```sql
id SERIAL PRIMARY KEY,
periodo DATE NOT NULL,
id_fuerza_ventas INTEGER NOT NULL,
id_vendedor INTEGER,
id_ruta INTEGER,
id_sucursal INTEGER,
ds_sucursal VARCHAR(100),
generico VARCHAR(150),
clientes_compradores INTEGER,
volumen_total NUMERIC(15,4)
```
**UNIQUE**: `(periodo, id_fuerza_ventas, id_vendedor, id_ruta, id_sucursal, generico)`

### gold.cob_sucursal_generico
Por sucursal/generico (sin detalle de preventista/ruta).
```sql
id SERIAL PRIMARY KEY,
periodo DATE NOT NULL,
id_fuerza_ventas INTEGER NOT NULL,
id_sucursal INTEGER,
ds_sucursal VARCHAR(100),
generico VARCHAR(150),
clientes_compradores INTEGER,
volumen_total NUMERIC(15,4)
```
**UNIQUE**: `(periodo, id_fuerza_ventas, id_sucursal, generico)`

---

## Relaciones logicas (JOINs)

```
fact_ventas.fecha_comprobante    -> dim_tiempo.fecha
fact_ventas.id_sucursal          -> dim_sucursal.id_sucursal
fact_ventas.id_articulo          -> dim_articulo.id_articulo
fact_ventas.id_cliente           -> dim_cliente.id_cliente
fact_ventas.(id_vendedor, id_sucursal) -> dim_vendedor.(id_vendedor, id_sucursal)

fact_stock.date_stock            -> dim_tiempo.fecha
fact_stock.id_deposito           -> dim_deposito.id_deposito
fact_stock.id_articulo           -> dim_articulo.id_articulo
dim_deposito.id_sucursal         -> dim_sucursal.id_sucursal
```

## Queries de ejemplo

```sql
-- Ventas por marca y mes
SELECT
    dt.nombre_mes, dt.anio,
    da.marca,
    SUM(fv.cantidades_total) AS volumen,
    SUM(fv.cantidad_total_htls) AS hectolitros
FROM gold.fact_ventas fv
JOIN gold.dim_tiempo dt ON fv.fecha_comprobante = dt.fecha
JOIN gold.dim_articulo da ON fv.id_articulo = da.id_articulo
GROUP BY 1, 2, 3;

-- Cobertura de un preventista (clientes que compraron con neto > 0)
SELECT
    periodo, id_vendedor, id_ruta, marca,
    clientes_compradores, volumen_total
FROM gold.cob_preventista_marca
WHERE id_fuerza_ventas = 1
  AND periodo = '2026-01-01';

-- Stock en hectolitros por deposito
SELECT
    dd.descripcion AS deposito,
    da.marca,
    SUM(fs.cantidad_total_htls) AS htls
FROM gold.fact_stock fs
JOIN gold.dim_deposito dd ON fs.id_deposito = dd.id_deposito
JOIN gold.dim_articulo da ON fs.id_articulo = da.id_articulo
WHERE fs.date_stock = '2026-02-20'
GROUP BY 1, 2;
```
