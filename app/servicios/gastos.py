"""Gastos del negocio: desayuno, luz, bolsas, transporte… todo lo que sale de la
caja y no es mercadería.

Reglas:
- Todo gasto sale del EFECTIVO de la caja del día (nadie usa el Yape del dueño).
- Cualquier usuario puede anotar un gasto; la cuenta queda como «anotado por».
- Un gasto NO se borra ni se edita. Si hubo un error se ANULA (con motivo) y
  sigue apareciendo, en rojo. Los gastos anulados no cuentan en los totales.
- La base de datos rechaza cualquier UPDATE o DELETE, y cada gasto lleva un
  sello encadenado con el anterior (igual que la huella digital): si alguien
  edita la base por fuera, `verificar()` lo detecta.
- Para anotar, la caja de hoy tiene que estar abierta.

Nombres (conceptos y personas): las sugerencias salen de una LISTA propia
(tabla gasto_nombres), no de lo que se escribió en los gastos. Un nombre nuevo
entra a la lista cuando se anota un gasto con él (la pantalla pregunta antes).
El dueño puede agregar, quitar y UNIR nombres («Luis luma» → «Luis Lumart»): los
gastos viejos no se tocan, pero se muestran con el nombre bueno.

Para la caja del día: lo gastado ese día menos lo anulado ese día (así los días
ya cerrados no cambian si un gasto se anula después).
"""
import difflib
import hashlib
import unicodedata
from datetime import date, datetime, timedelta

from app.servicios import seguridad
from app.servicios.inventario import _usar

CATEGORIAS = ("Personal", "Servicios", "Local", "Empaque", "Transporte",
              "Marketing", "Otros")
PERIODOS = ("hoy", "7 días", "este mes", "todas")
LIMITE = 5000
MONTO_MAXIMO = 1_000_000

_TABLAS = """
CREATE TABLE IF NOT EXISTS gastos (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha     TEXT NOT NULL,
    concepto  TEXT NOT NULL,
    para      TEXT NOT NULL DEFAULT '',
    categoria TEXT NOT NULL,
    monto     REAL NOT NULL CHECK (monto > 0),
    usuario   TEXT NOT NULL DEFAULT '',
    anterior  TEXT NOT NULL,
    sello     TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_gastos_fecha ON gastos(fecha);
CREATE TABLE IF NOT EXISTS gastos_anulados (
    gasto_id INTEGER PRIMARY KEY REFERENCES gastos(id),
    fecha    TEXT NOT NULL,
    motivo   TEXT NOT NULL,
    usuario  TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS gasto_nombres (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo      TEXT NOT NULL CHECK (tipo IN ('concepto', 'persona')),
    categoria TEXT NOT NULL DEFAULT '',
    nombre    TEXT NOT NULL,
    clave     TEXT NOT NULL,
    activo    INTEGER NOT NULL DEFAULT 1,
    unido_a   INTEGER REFERENCES gasto_nombres(id),
    usos      INTEGER NOT NULL DEFAULT 0,
    UNIQUE (tipo, categoria, clave)
);
CREATE TRIGGER IF NOT EXISTS gastos_no_cambiar BEFORE UPDATE ON gastos
BEGIN
    SELECT RAISE(ABORT, 'Un gasto no se puede modificar: se anula.');
END;
CREATE TRIGGER IF NOT EXISTS gastos_no_borrar BEFORE DELETE ON gastos
BEGIN
    SELECT RAISE(ABORT, 'Un gasto no se puede borrar: se anula.');
END;
CREATE TRIGGER IF NOT EXISTS gastos_anulados_no_cambiar
BEFORE UPDATE ON gastos_anulados
BEGIN
    SELECT RAISE(ABORT, 'Una anulación no se puede modificar.');
END;
CREATE TRIGGER IF NOT EXISTS gastos_anulados_no_borrar
BEFORE DELETE ON gastos_anulados
BEGIN
    SELECT RAISE(ABORT, 'Una anulación no se puede borrar.');
END;
"""

_CAMPOS = ("fecha", "concepto", "para", "categoria", "monto", "usuario")


def preparar(con):
    """Crea las tablas si todavía no existen."""
    con.executescript(_TABLAS)
    _poblar_nombres(con)
    return con


# ------------------------------------------------------------------ ayudas
def _ahora(ahora):
    return (ahora or datetime.now()).strftime("%Y-%m-%d %H:%M:%S")


def _dia(hoy):
    if hoy is None:
        hoy = date.today()
    if isinstance(hoy, datetime):
        hoy = hoy.date()
    if isinstance(hoy, date):
        return hoy.isoformat()
    return str(hoy)[:10]


def _sello(anterior, fila):
    partes = [anterior]
    for campo in _CAMPOS:
        valor = fila[campo]
        partes.append(f"{valor:.2f}" if isinstance(valor, float) else str(valor))
    return hashlib.sha256("|".join(partes).encode("utf-8")).hexdigest()


def _ultimo_sello(c):
    fila = c.execute("SELECT sello FROM gastos ORDER BY id DESC LIMIT 1").fetchone()
    return fila["sello"] if fila else ""


def _monto(valor):
    try:
        monto = round(float(str(valor).replace(",", ".").strip()), 2)
    except (TypeError, ValueError):
        raise ValueError("Monto: escribe cuánto se gastó (por ejemplo 12.50).") from None
    if not 0 < monto <= MONTO_MAXIMO:
        raise ValueError("Monto: debe ser mayor que 0 y menor a "
                         f"{MONTO_MAXIMO:,.0f}.".replace(",", " "))
    return monto


# -------------------------------------------------------- lo gastado en un día
def gastado_en_dia(hoy=None, con=None):
    """Efectivo que salió por gastos ese día: lo gastado menos lo anulado ese día."""
    f = _dia(hoy)
    with _usar(con) as c:
        preparar(c)
        gastado = c.execute("SELECT COALESCE(SUM(monto), 0) FROM gastos "
                            "WHERE substr(fecha, 1, 10) = ?", (f,)).fetchone()[0]
        anulado = c.execute(
            "SELECT COALESCE(SUM(g.monto), 0) FROM gastos_anulados a "
            "JOIN gastos g ON g.id = a.gasto_id "
            "WHERE substr(a.fecha, 1, 10) = ?", (f,)).fetchone()[0]
        return round(gastado - anulado, 2)


def efectivo_en_caja(hoy=None, con=None):
    """Efectivo que debería haber en la caja de hoy, ya sin los gastos
    (None si la caja de hoy no se abrió)."""
    from app.servicios import caja               # (evita un import circular)
    with _usar(con) as c:
        r = caja.resumen_dia(hoy, c)
        if r["efectivo_esperado"] is None:
            return None
        return r["efectivo_esperado"]            # la caja ya descuenta los gastos


# ------------------------------------------------------------------- anotar
def registrar(concepto, para, categoria, monto, ahora=None, con=None):
    """Anota un gasto de hoy. Devuelve el gasto, con «aviso» si el monto es
    mayor que el efectivo que hay en la caja (se anota igual)."""
    from app.servicios import caja               # (evita un import circular)
    concepto = (concepto or "").strip()
    para = (para or "").strip()
    if not concepto:
        raise ValueError("Concepto: escribe en qué se gastó (desayuno, luz…).")
    if categoria not in CATEGORIAS:
        raise ValueError("Categoría: elige una de la lista.")
    monto = _monto(monto)
    fecha = _ahora(ahora)
    with _usar(con) as c:
        preparar(c)                              # antes de escribir nada
        dia = caja.estado_dia(fecha[:10], c)
        if dia is None or dia["estado"] != caja.ABIERTA:
            raise ValueError("Abre la caja de hoy (pestaña Caja y reportes) "
                             "para anotar gastos.")
        concepto = _resolver(c, "concepto", concepto, categoria)
        if para:
            para = _resolver(c, "para", para)
        disponible = efectivo_en_caja(fecha[:10], c)
        fila = {"fecha": fecha, "concepto": concepto, "para": para,
                "categoria": categoria, "monto": monto,
                "usuario": seguridad.nombre_usuario()}
        anterior = _ultimo_sello(c)
        sello = _sello(anterior, fila)
        cur = c.execute(
            "INSERT INTO gastos (fecha, concepto, para, categoria, monto, usuario, "
            "anterior, sello) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            tuple(fila[k] for k in _CAMPOS) + (anterior, sello))
        fila["id"] = cur.lastrowid
        fila["aviso"] = ""
        if disponible is not None and monto > disponible:
            fila["aviso"] = (f"Ojo: en la caja hay S/ {max(disponible, 0):.2f} de "
                             f"efectivo y este gasto es de S/ {monto:.2f}. "
                             "Se anotó igual.")
        return fila


def anular(gasto_id, motivo, ahora=None, con=None):
    """Anula un gasto (sigue apareciendo, marcado). El motivo es obligatorio."""
    motivo = (motivo or "").strip()
    if not motivo:
        raise ValueError("Motivo: escribe por qué se anula el gasto.")
    with _usar(con) as c:
        preparar(c)
        g = c.execute("SELECT id FROM gastos WHERE id = ?", (gasto_id,)).fetchone()
        if g is None:
            raise ValueError("Ese gasto no existe.")
        if c.execute("SELECT 1 FROM gastos_anulados WHERE gasto_id = ?",
                     (gasto_id,)).fetchone():
            raise ValueError("Ese gasto ya está anulado.")
        c.execute("INSERT INTO gastos_anulados (gasto_id, fecha, motivo, usuario) "
                  "VALUES (?, ?, ?, ?)",
                  (gasto_id, _ahora(ahora), motivo, seguridad.nombre_usuario()))


# ------------------------------------------------------ lista de nombres
def _clave(texto):
    """Para comparar: sin mayúsculas, tildes ni espacios de más."""
    t = unicodedata.normalize("NFD", str(texto).lower())
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    return " ".join(t.split())


def _sin_espacios(texto):
    return _clave(texto).replace(" ", "")


def _ambito(columna, categoria):
    """(tipo, categoria) con que se guarda en la lista."""
    if columna == "concepto":
        return "concepto", categoria or ""
    return "persona", ""


def _poblar_nombres(c):
    """La primera vez, arma la lista con lo que ya se había anotado (sin los
    gastos anulados). El dueño la limpia después con Unir / Quitar."""
    if c.execute("SELECT 1 FROM gasto_nombres LIMIT 1").fetchone():
        return
    if not c.execute("SELECT 1 FROM gastos LIMIT 1").fetchone():
        return
    for f in c.execute(
            "SELECT g.concepto, g.para, g.categoria FROM gastos g "
            "WHERE NOT EXISTS (SELECT 1 FROM gastos_anulados a "
            "WHERE a.gasto_id = g.id) ORDER BY g.id").fetchall():
        _resolver(c, "concepto", f["concepto"], f["categoria"])
        if f["para"]:
            _resolver(c, "para", f["para"])


def _fila(c, tipo, categoria, clave):
    return c.execute("SELECT * FROM gasto_nombres WHERE tipo = ? AND categoria = ? "
                     "AND clave = ?", (tipo, categoria, clave)).fetchone()


def _destino(c, fila):
    """Sigue las uniones hasta el nombre que quedó (puede estar quitado)."""
    vistos = set()
    while fila is not None and fila["unido_a"] is not None and fila["id"] not in vistos:
        vistos.add(fila["id"])
        fila = c.execute("SELECT * FROM gasto_nombres WHERE id = ?",
                         (fila["unido_a"],)).fetchone()
    return fila


def _resolver(c, columna, valor, categoria=None):
    """Nombre que se guarda: el de la lista si ya existe (aunque se haya escrito
    distinto en mayúsculas, tildes o unido a otro); si es nuevo, lo agrega."""
    tipo, cat = _ambito(columna, categoria)
    valor = " ".join(str(valor).split())
    clave = _clave(valor)
    fila = _fila(c, tipo, cat, clave)
    destino = _destino(c, fila) if fila else None
    if destino is not None and destino["activo"]:
        c.execute("UPDATE gasto_nombres SET usos = usos + 1 WHERE id = ?",
                  (destino["id"],))
        return destino["nombre"]
    if fila is None:
        c.execute("INSERT INTO gasto_nombres (tipo, categoria, nombre, clave, usos) "
                  "VALUES (?, ?, ?, ?, 1)", (tipo, cat, valor, clave))
    else:                                  # estaba quitado: vuelve a la lista
        c.execute("UPDATE gasto_nombres SET nombre = ?, activo = 1, unido_a = NULL, "
                  "usos = usos + 1 WHERE id = ?", (valor, fila["id"]))
    return valor


def _activos(columna, categoria, c):
    tipo, cat = _ambito(columna, categoria)
    if tipo == "concepto" and not categoria:      # sin categoría: todas
        vistos, filas = set(), []
        for f in c.execute(
                "SELECT * FROM gasto_nombres WHERE tipo = 'concepto' AND activo = 1 "
                "AND unido_a IS NULL ORDER BY usos DESC, clave"):
            if f["clave"] not in vistos:
                vistos.add(f["clave"])
                filas.append(f)
        return filas
    return c.execute(
        "SELECT * FROM gasto_nombres WHERE tipo = ? AND categoria = ? "
        "AND activo = 1 AND unido_a IS NULL ORDER BY usos DESC, clave",
        (tipo, cat)).fetchall()


def _usados(columna, categoria=None, con=None):
    with _usar(con) as c:
        preparar(c)
        return [f["nombre"] for f in _activos(columna, categoria, c)]


def conceptos_usados(categoria=None, con=None):
    """Conceptos de la lista (de esa categoría), los más usados primero."""
    return _usados("concepto", categoria, con)


def personas_usadas(con=None):
    """Nombres de «para quién» de la lista, los más usados primero."""
    return _usados("para", None, con)


def existe(columna, valor, categoria=None, con=None):
    """El nombre de la lista que corresponde a lo escrito, o '' si es nuevo."""
    valor = (valor or "").strip()
    if not valor:
        return ""
    tipo, cat = _ambito(columna, categoria)
    with _usar(con) as c:
        preparar(c)
        fila = _fila(c, tipo, cat, _clave(valor))
        destino = _destino(c, fila) if fila else None
        return destino["nombre"] if destino is not None and destino["activo"] else ""


def parecido(columna, valor, categoria=None, con=None):
    """Si lo escrito es NUEVO pero casi igual a un nombre de la lista, devuelve
    ese nombre; si no, ''.

    Sirve para avisar de errores de escritura: «Luis Lumar» → «Luis Lumart»,
    y de nombres incompletos o con algo de más: «Luis» o «Luis Lumart Rojas»
    → «Luis Lumart»."""
    valor = (valor or "").strip()
    if not valor or existe(columna, valor, categoria, con):
        return ""
    existentes = _usados(columna, categoria, con)
    bajo = _sin_espacios(valor)
    for x in existentes:                    # uno empieza como el otro
        otro = _sin_espacios(x)
        if min(len(otro), len(bajo)) >= 3 and (
                otro.startswith(bajo) or bajo.startswith(otro)):
            return x
    cerca = difflib.get_close_matches(bajo, [_sin_espacios(x) for x in existentes],
                                      n=1, cutoff=0.82)
    if not cerca:
        return ""
    return next(x for x in existentes if _sin_espacios(x) == cerca[0])


# --------------------------------------- administrar la lista (el dueño)
def nombres_todos(con=None):
    """Todos los nombres vigentes: dicts con id, tipo, categoria, nombre, usos."""
    with _usar(con) as c:
        preparar(c)
        return [dict(f) for f in c.execute(
            "SELECT id, tipo, categoria, nombre, usos FROM gasto_nombres "
            "WHERE activo = 1 AND unido_a IS NULL "
            "ORDER BY tipo DESC, categoria, clave")]


def agregar_nombre(tipo, nombre, categoria="", con=None):
    """Agrega un nombre a la lista (tipo: 'concepto' o 'persona')."""
    nombre = " ".join((nombre or "").split())
    if tipo not in ("concepto", "persona"):
        raise ValueError("Elige si es un concepto o una persona.")
    if not nombre:
        raise ValueError("Nombre: escribe el nombre.")
    if len(nombre) > 60:
        raise ValueError("Nombre: máximo 60 letras.")
    if tipo == "concepto" and categoria not in CATEGORIAS:
        raise ValueError("Categoría: elige una de la lista.")
    columna = "concepto" if tipo == "concepto" else "para"
    with _usar(con) as c:
        preparar(c)
        if existe(columna, nombre, categoria, c):
            raise ValueError("Ese nombre ya está en la lista.")
        _resolver(c, columna, nombre, categoria)
        c.execute("UPDATE gasto_nombres SET usos = 0 WHERE tipo = ? AND "
                  "categoria = ? AND clave = ?",
                  (*_ambito(columna, categoria), _clave(nombre)))


def _vigente(c, id_):
    f = c.execute("SELECT * FROM gasto_nombres WHERE id = ? AND activo = 1 "
                  "AND unido_a IS NULL", (id_,)).fetchone()
    if f is None:
        raise ValueError("Ese nombre ya no está en la lista.")
    return f


def quitar_nombre(id_, con=None):
    """Deja de sugerir ese nombre. Los gastos ya anotados no cambian."""
    with _usar(con) as c:
        preparar(c)
        _vigente(c, id_)
        c.execute("UPDATE gasto_nombres SET activo = 0 WHERE id = ?", (id_,))


def unir_nombres(origen_id, destino_id, con=None):
    """«origen» pasa a ser «destino»: deja de sugerirse y sus gastos viejos se
    muestran con el nombre de destino."""
    if origen_id == destino_id:
        raise ValueError("Elige dos nombres distintos.")
    with _usar(con) as c:
        preparar(c)
        o, d = _vigente(c, origen_id), _vigente(c, destino_id)
        if (o["tipo"], o["categoria"]) != (d["tipo"], d["categoria"]):
            raise ValueError("Solo se pueden unir nombres de la misma lista.")
        c.execute("UPDATE gasto_nombres SET unido_a = ?, activo = 0 WHERE id = ?",
                  (d["id"], o["id"]))
        c.execute("UPDATE gasto_nombres SET unido_a = ? WHERE unido_a = ?",
                  (d["id"], o["id"]))
        c.execute("UPDATE gasto_nombres SET usos = usos + ? WHERE id = ?",
                  (o["usos"], d["id"]))


def _nombres_para_mostrar(c):
    """{(tipo, categoria, clave): nombre bueno} para mostrar gastos viejos."""
    mapa = {}
    for f in c.execute("SELECT * FROM gasto_nombres").fetchall():
        d = _destino(c, f)
        if d is not None and d["activo"]:
            mapa[(f["tipo"], f["categoria"], f["clave"])] = d["nombre"]
    return mapa


# ---------------------------------------------------------------- consultas
def _desde(periodo, hoy):
    if periodo == "hoy":
        return _dia(hoy)
    if periodo == "7 días":
        return (date.fromisoformat(_dia(hoy)) - timedelta(days=6)).isoformat()
    if periodo == "este mes":
        return _dia(hoy)[:8] + "01"
    return None


def _filas(c, desde, hasta, limite):
    """Gastos (el más nuevo primero) entre dos fechas 'AAAA-MM-DD' (None = sin
    límite), con su estado y con los nombres buenos (los unidos)."""
    sql = ("SELECT g.id, g.fecha, g.concepto, g.para, g.categoria, g.monto, "
           "g.usuario, a.fecha AS anulado_en, a.motivo, a.usuario AS anulado_por "
           "FROM gastos g LEFT JOIN gastos_anulados a ON a.gasto_id = g.id "
           "WHERE 1 = 1 ")
    args = []
    if desde:
        sql += "AND substr(g.fecha, 1, 10) >= ? "
        args.append(desde)
    if hasta:
        sql += "AND substr(g.fecha, 1, 10) <= ? "
        args.append(hasta)
    sql += "ORDER BY g.id DESC LIMIT ?"
    args.append(limite)
    mapa = _nombres_para_mostrar(c)
    filas = []
    for f in c.execute(sql, args).fetchall():
        d = dict(f)
        d["concepto"] = mapa.get(("concepto", d["categoria"], _clave(d["concepto"])),
                                 d["concepto"])
        if d["para"]:
            d["para"] = mapa.get(("persona", "", _clave(d["para"])), d["para"])
        d["anulado"] = d["anulado_en"] is not None
        d["estado"] = "Anulado" if d["anulado"] else "-"
        filas.append(d)
    return filas


def listar(periodo="hoy", hoy=None, limite=LIMITE, con=None):
    """Gastos del periodo (el más nuevo primero), con su estado."""
    if periodo not in PERIODOS:
        raise ValueError("Periodo desconocido.")
    with _usar(con) as c:
        preparar(c)
        return _filas(c, _desde(periodo, hoy), None, limite)


def en_rango(desde, hasta, con=None):
    """Gastos entre dos fechas (date), anulados incluidos y marcados. Sirve para
    la hoja «Gastos» del Excel."""
    with _usar(con) as c:
        preparar(c)
        return _filas(c, _dia(desde), _dia(hasta), 10 ** 9)


def total_en_rango(desde, hasta, con=None):
    """Lo gastado entre dos fechas (date), sin contar los gastos anulados."""
    with _usar(con) as c:
        preparar(c)
        return round(c.execute(
            "SELECT COALESCE(SUM(g.monto), 0) FROM gastos g "
            "WHERE substr(g.fecha, 1, 10) BETWEEN ? AND ? AND NOT EXISTS "
            "(SELECT 1 FROM gastos_anulados a WHERE a.gasto_id = g.id)",
            (_dia(desde), _dia(hasta))).fetchone()[0], 2)


def por_dia(desde, hasta, con=None):
    """{'AAAA-MM-DD': total} de los gastos vigentes entre dos fechas."""
    with _usar(con) as c:
        preparar(c)
        return {f["dia"]: round(f["t"], 2) for f in c.execute(
            "SELECT substr(g.fecha, 1, 10) AS dia, SUM(g.monto) AS t FROM gastos g "
            "WHERE substr(g.fecha, 1, 10) BETWEEN ? AND ? AND NOT EXISTS "
            "(SELECT 1 FROM gastos_anulados a WHERE a.gasto_id = g.id) "
            "GROUP BY dia", (_dia(desde), _dia(hasta)))}


def por_categoria(desde, hasta, con=None):
    """{categoría: total} de los gastos vigentes entre dos fechas."""
    with _usar(con) as c:
        preparar(c)
        return {f["categoria"]: round(f["t"], 2) for f in c.execute(
            "SELECT g.categoria, SUM(g.monto) AS t FROM gastos g "
            "WHERE substr(g.fecha, 1, 10) BETWEEN ? AND ? AND NOT EXISTS "
            "(SELECT 1 FROM gastos_anulados a WHERE a.gasto_id = g.id) "
            "GROUP BY g.categoria ORDER BY t DESC", (_dia(desde), _dia(hasta)))}


def resumen(periodo="hoy", hoy=None, con=None):
    """Totales de los gastos vigentes (sin los anulados) del periodo."""
    filas = [f for f in listar(periodo, hoy, limite=10 ** 9, con=con)
             if not f["anulado"]]
    por = {}
    for f in filas:
        por[f["categoria"]] = round(por.get(f["categoria"], 0) + f["monto"], 2)
    return {"cantidad": len(filas),
            "total": round(sum(f["monto"] for f in filas), 2),
            "por_categoria": por}


def verificar(con=None):
    """None si los gastos están intactos; si no, el id del primero alterado."""
    with _usar(con) as c:
        preparar(c)
        anterior = ""
        for f in c.execute("SELECT * FROM gastos ORDER BY id"):
            if f["anterior"] != anterior or f["sello"] != _sello(anterior, f):
                return f["id"]
            anterior = f["sello"]
        return None