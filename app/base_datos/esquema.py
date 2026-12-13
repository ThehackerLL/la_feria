"""Creación de las tablas (Etapa 1: productos y compras; Etapa 2: ventas;
Etapa 5: crédito de clientes; compras: proveedores y deudas a proveedores)."""
import random

from app.base_datos.conexion import transaccion

MIGRACION_CODIGOS = "codigos_al_azar"

TABLAS = """
CREATE TABLE IF NOT EXISTS productos (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo        TEXT    NOT NULL UNIQUE,
    categoria     TEXT    NOT NULL,
    nombre        TEXT    NOT NULL,
    costo         REAL    NOT NULL DEFAULT 0,
    precio_unidad REAL    NOT NULL DEFAULT 0,
    precio_mayor  REAL    NOT NULL DEFAULT 0,
    stock         INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
    stock_minimo  INTEGER NOT NULL DEFAULT 12,
    activo        INTEGER NOT NULL DEFAULT 1,
    creado        TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS compras (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha        TEXT NOT NULL,
    proveedor    TEXT,
    total        REAL NOT NULL DEFAULT 0,
    proveedor_id INTEGER REFERENCES proveedores(id)
);

CREATE TABLE IF NOT EXISTS compra_detalle (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    compra_id      INTEGER NOT NULL REFERENCES compras(id),
    producto_id    INTEGER NOT NULL REFERENCES productos(id),
    cantidad       INTEGER NOT NULL CHECK (cantidad > 0),
    costo_unitario REAL    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_productos_nombre ON productos(nombre);

-- Etapa 2: clientes y ventas ------------------------------------------------
CREATE TABLE IF NOT EXISTS clientes (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre   TEXT    NOT NULL,
    telefono TEXT    NOT NULL DEFAULT '',
    activo   INTEGER NOT NULL DEFAULT 1,
    creado   TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    dni       TEXT   NOT NULL DEFAULT '',
    direccion TEXT   NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS ventas (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha      TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    cliente_id INTEGER REFERENCES clientes(id),
    subtotal   REAL    NOT NULL DEFAULT 0,
    descuento  REAL    NOT NULL DEFAULT 0 CHECK (descuento >= 0),
    total      REAL    NOT NULL DEFAULT 0 CHECK (total >= 0),
    estado     TEXT    NOT NULL DEFAULT 'activa'
               CHECK (estado IN ('activa', 'anulada'))
);

-- Guarda el precio Y el costo del momento: la ganancia no cambia aunque
-- el costo del producto cambie después.
CREATE TABLE IF NOT EXISTS venta_detalle (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    venta_id        INTEGER NOT NULL REFERENCES ventas(id),
    producto_id     INTEGER NOT NULL REFERENCES productos(id),
    cantidad        INTEGER NOT NULL CHECK (cantidad > 0),
    tipo            TEXT    NOT NULL CHECK (tipo IN ('unidad', 'mayor')),
    precio_unitario REAL    NOT NULL CHECK (precio_unitario >= 0),
    costo_unitario  REAL    NOT NULL DEFAULT 0
);

-- Una venta pagada en partes tiene varias filas. Lo que falte por pagar
-- (total menos la suma de pagos) será el crédito de la Etapa 5, y los abonos
-- futuros también entrarán aquí, con su propia fecha.
CREATE TABLE IF NOT EXISTS venta_pagos (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    venta_id   INTEGER NOT NULL REFERENCES ventas(id),
    fecha      TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    forma_pago TEXT    NOT NULL,
    monto      REAL    NOT NULL CHECK (monto > 0)
);

-- Etapa 5: crédito -----------------------------------------------------------
-- Una venta a crédito se paga en 1 a 12 cuotas. Cada cuota guarda su fecha de
-- vencimiento y lo que ya se pagó de ella. El dinero que entra (abono inicial
-- y pagos de cuota) sigue guardándose en venta_pagos, con su propia fecha.
CREATE TABLE IF NOT EXISTS credito_cuotas (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    venta_id INTEGER NOT NULL REFERENCES ventas(id),
    numero   INTEGER NOT NULL CHECK (numero >= 1),
    vence    TEXT    NOT NULL,
    monto    REAL    NOT NULL CHECK (monto > 0),
    pagado   REAL    NOT NULL DEFAULT 0 CHECK (pagado >= 0),
    UNIQUE (venta_id, numero)
);

-- Proveedores y compras a crédito ----------------------------------------------
-- A quién le compramos. "vende" es lo que nos provee (por ejemplo "polos").
CREATE TABLE IF NOT EXISTS proveedores (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre    TEXT    NOT NULL,
    telefono  TEXT    NOT NULL DEFAULT '',
    direccion TEXT    NOT NULL DEFAULT '',
    vende     TEXT    NOT NULL DEFAULT '',
    activo    INTEGER NOT NULL DEFAULT 1,
    creado    TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- Lo que se paga por una compra (al comprar y después), con su fecha y forma
-- de pago: de aquí sale el dinero que sale de la caja. Las compras anteriores
-- a esta tabla no tienen pagos registrados.
CREATE TABLE IF NOT EXISTS compra_pagos (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    compra_id  INTEGER NOT NULL REFERENCES compras(id),
    fecha      TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    forma_pago TEXT    NOT NULL,
    monto      REAL    NOT NULL CHECK (monto > 0)
);

-- Cuotas de una compra a crédito: lo que se le debe al proveedor.
CREATE TABLE IF NOT EXISTS compra_cuotas (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    compra_id INTEGER NOT NULL REFERENCES compras(id),
    numero    INTEGER NOT NULL CHECK (numero >= 1),
    vence     TEXT    NOT NULL,
    monto     REAL    NOT NULL CHECK (monto > 0),
    pagado    REAL    NOT NULL DEFAULT 0 CHECK (pagado >= 0),
    UNIQUE (compra_id, numero)
);

CREATE INDEX IF NOT EXISTS idx_ventas_fecha ON ventas(fecha);
CREATE INDEX IF NOT EXISTS idx_detalle_venta ON venta_detalle(venta_id);
CREATE INDEX IF NOT EXISTS idx_pagos_venta ON venta_pagos(venta_id);
CREATE INDEX IF NOT EXISTS idx_pagos_fecha ON venta_pagos(fecha);
CREATE INDEX IF NOT EXISTS idx_cuotas_venta ON credito_cuotas(venta_id);
CREATE INDEX IF NOT EXISTS idx_cuotas_vence ON credito_cuotas(vence);
CREATE INDEX IF NOT EXISTS idx_cpagos_compra ON compra_pagos(compra_id);
CREATE INDEX IF NOT EXISTS idx_cpagos_fecha ON compra_pagos(fecha);
CREATE INDEX IF NOT EXISTS idx_ccuotas_compra ON compra_cuotas(compra_id);
CREATE INDEX IF NOT EXISTS idx_ccuotas_vence ON compra_cuotas(vence);
"""


def _agregar_columnas(con):
    """Agrega a las bases ya existentes las columnas que son nuevas.

    CREATE TABLE IF NOT EXISTS no cambia una tabla que ya existe, así que la
    columna nueva de compras se agrega aquí (sin tocar los datos).
    """
    columnas = {fila["name"] for fila in con.execute("PRAGMA table_info(compras)")}
    if "proveedor_id" not in columnas:
        con.execute("ALTER TABLE compras ADD COLUMN proveedor_id "
                    "INTEGER REFERENCES proveedores(id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_compras_proveedor "
                "ON compras(proveedor_id)")
    # quién hizo la venta / la compra (nombre de la cuenta con la que entró)
    for tabla in ("ventas", "compras"):
        columnas = {f["name"] for f in con.execute(f"PRAGMA table_info({tabla})")}
        if "vendedor" not in columnas:
            con.execute(f"ALTER TABLE {tabla} ADD COLUMN vendedor "
                        "TEXT NOT NULL DEFAULT ''")
    # productos: el precio por mayor se escribe por «unidad» o por «docena»
    columnas = {f["name"] for f in con.execute("PRAGMA table_info(productos)")}
    if "mayor_por" not in columnas:
        con.execute("ALTER TABLE productos ADD COLUMN mayor_por "
                    "TEXT NOT NULL DEFAULT 'docena'")
    # clientes: DNI y dirección (opcionales)
    columnas = {fila["name"] for fila in con.execute("PRAGMA table_info(clientes)")}
    for nombre in ("dni", "direccion"):
        if nombre not in columnas:
            con.execute(f"ALTER TABLE clientes ADD COLUMN {nombre} "
                        "TEXT NOT NULL DEFAULT ''")


DOCENA = 12


def _precio_mayor_por_docena(con):
    """Una sola vez: corrige los precios por mayor guardados con 2 decimales.

    Antes el precio por mayor se escribía por UNIDAD y con 2 decimales: una
    docena a S/ 22 quedaba en 1.83 y al vender la docena salía 21.96. Ahora se
    escribe por docena; aquí la docena se redondea al décimo (21.96 -> 22.00) y
    la unidad queda exacta (22 / 12 = 1.833333). Un precio que ya daba una
    docena exacta (1.25 -> 15.00) no cambia.
    """
    con.execute("CREATE TABLE IF NOT EXISTS migraciones ("
                "nombre TEXT PRIMARY KEY, "
                "fecha  TEXT NOT NULL DEFAULT (datetime('now', 'localtime')))")
    nombre = "precio_mayor_por_docena"
    if con.execute("SELECT 1 FROM migraciones WHERE nombre = ?",
                   (nombre,)).fetchone():
        return
    for fila in con.execute("SELECT id, precio_mayor FROM productos "
                            "WHERE precio_mayor > 0").fetchall():
        docena = round(fila["precio_mayor"] * DOCENA, 1)
        unidad = round(docena / DOCENA, 6)
        if abs(unidad - fila["precio_mayor"]) > 1e-9:
            con.execute("UPDATE productos SET precio_mayor = ? WHERE id = ?",
                        (unidad, fila["id"]))
    con.execute("INSERT INTO migraciones (nombre) VALUES (?)", (nombre,))


def _falta_migracion(con, nombre):
    con.execute("CREATE TABLE IF NOT EXISTS migraciones ("
                "nombre TEXT PRIMARY KEY, "
                "fecha  TEXT NOT NULL DEFAULT (datetime('now', 'localtime')))")
    return con.execute("SELECT 1 FROM migraciones WHERE nombre = ?",
                       (nombre,)).fetchone() is None


def _codigos_al_azar():
    """Una sola vez: le da a cada producto un número único y al azar.

    Antes el número era un correlativo por familia, así que había un 001 en
    cada categoría y escribir «001» en el buscador traía diez productos.
    Ahora el número identifica a uno solo; el prefijo sigue diciendo la
    categoría.

    Va fuera de la transacción de `crear_tablas` porque primero hace un
    respaldo: es la única migración que reescribe datos que se ven. Si el
    respaldo falla no se renumera nada y se vuelve a intentar la próxima vez.
    """
    with transaccion() as con:
        if not _falta_migracion(con, MIGRACION_CODIGOS):
            return
        filas = con.execute("SELECT id, codigo FROM productos "
                            "ORDER BY id").fetchall()
    if not filas:                            # base nueva: nada que renumerar
        with transaccion() as con:
            con.execute("INSERT INTO migraciones (nombre) VALUES (?)",
                        (MIGRACION_CODIGOS,))
        return
    from app.servicios import respaldos
    try:
        respaldos.crear(respaldos.PREVIO)
    except (ValueError, OSError):
        return                               # sin respaldo no se toca nada

    digitos = inventario_digitos(len(filas))
    numeros = random.sample(range(1, 10 ** digitos), len(filas))
    with transaccion() as con:
        # Dos pasadas: si se pusieran los definitivos de una, el código nuevo
        # de uno podría chocar con el que todavía tiene otro.
        for fila in filas:
            con.execute("UPDATE productos SET codigo = ? WHERE id = ?",
                        (f"TMP-{fila['id']}", fila["id"]))
        for fila, numero in zip(filas, numeros):
            viejo = fila["codigo"]
            prefijo = viejo.rsplit("-", 1)[0] if "-" in viejo else viejo[:3]
            con.execute("UPDATE productos SET codigo = ? WHERE id = ?",
                        (f"{prefijo}-{numero:0{digitos}d}", fila["id"]))
        con.execute("INSERT INTO migraciones (nombre) VALUES (?)",
                    (MIGRACION_CODIGOS,))


def inventario_digitos(cuantos):
    from app.servicios.inventario import _digitos_necesarios
    return _digitos_necesarios(cuantos)


def crear_tablas():
    """Crea las tablas si todavía no existen (es seguro llamarla siempre)."""
    with transaccion() as con:
        con.executescript(TABLAS)
        _agregar_columnas(con)
        _precio_mayor_por_docena(con)
        from app.servicios import huella      # tabla protegida de ventas
        huella.preparar(con, rellenar=True)
        from app.servicios import gastos      # gastos del negocio (no se borran)
        gastos.preparar(con)
    _codigos_al_azar()