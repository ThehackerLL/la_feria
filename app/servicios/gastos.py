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

Para la caja del día: lo gastado ese día menos lo anulado ese día (así los días
ya cerrados no cambian si un gasto se anula después).
"""
import hashlib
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
        # La caja todavía no resta los gastos por sí sola.
        return round(r["efectivo_esperado"] - gastado_en_dia(hoy, c), 2)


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


# ------------------------------------------------- lo que ya se escribió antes
def _usados(columna, con=None):
    """Valores distintos de una columna, del más reciente al más antiguo
    (sin repetir aunque cambien mayúsculas o minúsculas)."""
    with _usar(con) as c:
        preparar(c)
        return [f["valor"] for f in c.execute(
            f"SELECT {columna} AS valor, MAX(id) AS ultimo FROM gastos "
            f"WHERE {columna} <> '' GROUP BY lower({columna}) "
            "ORDER BY ultimo DESC")]


def conceptos_usados(con=None):
    """Conceptos que ya se anotaron (para ofrecerlos al escribir)."""
    return _usados("concepto", con)


def personas_usadas(con=None):
    """Nombres de «para quién» que ya se anotaron."""
    return _usados("para", con)


def categoria_de(concepto, con=None):
    """Categoría con la que se anotó la última vez ese concepto ('' si es nuevo)."""
    with _usar(con) as c:
        preparar(c)
        f = c.execute("SELECT categoria FROM gastos WHERE lower(concepto) = ? "
                      "ORDER BY id DESC LIMIT 1",
                      ((concepto or "").strip().lower(),)).fetchone()
        return f["categoria"] if f else ""


# ---------------------------------------------------------------- consultas
def _desde(periodo, hoy):
    if periodo == "hoy":
        return _dia(hoy)
    if periodo == "7 días":
        return (date.fromisoformat(_dia(hoy)) - timedelta(days=6)).isoformat()
    if periodo == "este mes":
        return _dia(hoy)[:8] + "01"
    return None


def listar(periodo="hoy", hoy=None, limite=LIMITE, con=None):
    """Gastos del periodo (el más nuevo primero), con su estado."""
    if periodo not in PERIODOS:
        raise ValueError("Periodo desconocido.")
    desde = _desde(periodo, hoy)
    sql = ("SELECT g.id, g.fecha, g.concepto, g.para, g.categoria, g.monto, "
           "g.usuario, a.fecha AS anulado_en, a.motivo, a.usuario AS anulado_por "
           "FROM gastos g LEFT JOIN gastos_anulados a ON a.gasto_id = g.id ")
    args = []
    if desde:
        sql += "WHERE substr(g.fecha, 1, 10) >= ? "
        args.append(desde)
    sql += "ORDER BY g.id DESC LIMIT ?"
    args.append(limite)
    with _usar(con) as c:
        preparar(c)
        filas = []
        for f in c.execute(sql, args).fetchall():
            d = dict(f)
            d["anulado"] = d["anulado_en"] is not None
            d["estado"] = "Anulado" if d["anulado"] else "-"
            filas.append(d)
        return filas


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