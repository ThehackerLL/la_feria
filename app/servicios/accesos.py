"""Intentos de entrar con contraseña: quién, cuándo, dónde y si acertó.

Se anota TODO intento de:
- ingresar al programa (usuario + contraseña),
- escribir una clave del programa (pestañas con clave, ganancia,
  cambios de Configuración...),
- usar la clave de recuperación.
También guarda los CAMBIOS hechos en Configuración (usuarios, claves, nombre de
la tienda, respaldos...), lo delicado que hace el vendedor en Ventas (quitar
un producto, bajar un precio, dar descuento...; ver vigilancia.py) y las
alertas del propio programa (por ejemplo, que la
base de datos fue devuelta a una versión anterior; ver integridad.py).
Tanto los aciertos como los fallos (y los intentos hechos mientras el programa
estaba bloqueado por tantos fallos).

Cómo se protege (igual que la huella de ventas y los gastos):
- La base de datos rechaza cualquier UPDATE o DELETE sobre esta tabla.
- Cada línea lleva un «sello» que depende de la anterior; si alguien edita la
  base por fuera, `verificar()` lo detecta.

`analizar()` busca señales de que alguien intenta averiguar una clave y las
explica con una frase clara (pestaña Huella digital → Seguridad).

La tabla se crea sola (CREATE TABLE IF NOT EXISTS).
"""
import hashlib
from datetime import date, datetime, timedelta

from app.servicios.inventario import _usar

PERIODOS = ("hoy", "7 días", "este mes", "todas")
LIMITE = 5000
TIPOS = ("ingreso", "dueno", "recuperacion", "sistema", "cambio", "caja")
RESULTADOS = ("acierto", "fallo", "bloqueado", "alerta", "cambio", "accion")
NO_SON_CLAVES = ("sistema", "cambio", "caja")   # tipos que no son intentos de clave

# Señales: cuándo avisar.
FALLOS_AVISO = 3                 # fallos seguidos que ya preocupan
FALLOS_BLOQUEO = 5               # los que bloquean el programa
INTENTO_SOSPECHOSO = 5           # desde este fallo del día (mismo lugar), en rojo (como el bloqueo)
MINUTOS_RACHA = 30               # fallos separados por más de esto no son una racha
MINUTOS_VARIOS_USUARIOS = 15     # probar claves de varios usuarios en poco tiempo
LUGARES_SONDEO = 3               # lugares distintos probados en un mismo día
# Horario del PERSONAL (no el de la tienda): la tienda abre a las 8:05, pero
# llegar antes a preparar (abrir la caja, contar el sencillo) es normal. Lo
# sospechoso es la noche y la madrugada: de 22:00 a 06:00.
HORA_ABRE, HORA_CIERRA = "06:00", "22:00"   # fuera de esto: «fuera de horario»


def _fuera_de_horario(fecha):
    """True si la hora de esa fila ('2026-12-09 22:19:05') está antes de que
    abra la tienda o desde que cierra."""
    hora = fecha[11:16]
    return not HORA_ABRE <= hora < HORA_CIERRA

_TABLA = """
CREATE TABLE IF NOT EXISTS accesos (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha     TEXT NOT NULL,
    tipo      TEXT NOT NULL,
    lugar     TEXT NOT NULL,
    usuario   TEXT NOT NULL,
    resultado TEXT NOT NULL,
    detalle   TEXT NOT NULL DEFAULT '',
    anterior  TEXT NOT NULL,
    sello     TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_accesos_fecha ON accesos(fecha);
CREATE TRIGGER IF NOT EXISTS accesos_no_cambiar BEFORE UPDATE ON accesos
BEGIN
    SELECT RAISE(ABORT, 'El registro de accesos no se puede modificar.');
END;
CREATE TRIGGER IF NOT EXISTS accesos_no_borrar BEFORE DELETE ON accesos
BEGIN
    SELECT RAISE(ABORT, 'El registro de accesos no se puede borrar.');
END;
"""

_CAMPOS = ("fecha", "tipo", "lugar", "usuario", "resultado", "detalle")


def preparar(con):
    con.executescript(_TABLA)
    return con


def _sello(anterior, fila):
    partes = [anterior] + [str(fila[campo]) for campo in _CAMPOS]
    return hashlib.sha256("|".join(partes).encode("utf-8")).hexdigest()


def _ultimo_sello(c):
    fila = c.execute("SELECT sello FROM accesos ORDER BY id DESC LIMIT 1").fetchone()
    return fila["sello"] if fila else ""


def registrar(tipo, lugar, usuario, resultado, detalle="", ahora=None, con=None):
    """Anota un intento. Nunca debe romper el ingreso: si no se puede anotar,
    devuelve False en vez de fallar."""
    if tipo not in TIPOS or resultado not in RESULTADOS:
        raise ValueError("Tipo o resultado de acceso desconocido.")
    try:
        fila = {"fecha": (ahora or datetime.now()).strftime("%Y-%m-%d %H:%M:%S"),
                "tipo": tipo, "lugar": str(lugar or "").strip(),
                "usuario": str(usuario or "").strip() or "-",
                "resultado": resultado, "detalle": str(detalle or "")}
        with _usar(con) as c:
            preparar(c)
            anterior = _ultimo_sello(c)
            c.execute(
                "INSERT INTO accesos (fecha, tipo, lugar, usuario, resultado, "
                "detalle, anterior, sello) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (fila["fecha"], fila["tipo"], fila["lugar"], fila["usuario"],
                 fila["resultado"], fila["detalle"], anterior,
                 _sello(anterior, fila)))
        return True
    except Exception:
        return False


def _desde(periodo, hoy):
    if periodo == "hoy":
        return hoy.isoformat()
    if periodo == "7 días":
        return (hoy - timedelta(days=6)).isoformat()
    if periodo == "este mes":
        return hoy.replace(day=1).isoformat()
    return None


def anotar_cambio(lugar, detalle, usuario=None, ahora=None, con=None):
    """Anota un cambio hecho en Configuración (quién, qué y cuándo).

    No es un intento de clave: sale en Seguridad como «Cambio»."""
    if usuario is None:
        from app.servicios import seguridad
        usuario = seguridad.nombre_usuario()
    return registrar("cambio", lugar, usuario, "cambio", detalle, ahora, con)


def listar(periodo="hoy", hoy=None, limite=LIMITE, con=None):
    """Los intentos del periodo, el más nuevo primero (filas sin analizar)."""
    if periodo not in PERIODOS:
        raise ValueError("Periodo desconocido.")
    desde = _desde(periodo, hoy or date.today())
    with _usar(con) as c:
        preparar(c)
        if desde:
            filas = c.execute(
                "SELECT * FROM accesos WHERE substr(fecha, 1, 10) >= ? "
                "ORDER BY id DESC LIMIT ?", (desde, limite)).fetchall()
        else:
            filas = c.execute("SELECT * FROM accesos ORDER BY id DESC LIMIT ?",
                              (limite,)).fetchall()
    return [dict(f) for f in filas]


def verificar(con=None):
    """None si el registro está intacto; si no, el número de la primera línea
    que no coincide."""
    with _usar(con) as c:
        preparar(c)
        anterior = ""
        for f in c.execute("SELECT * FROM accesos ORDER BY id"):
            if f["anterior"] != anterior or f["sello"] != _sello(anterior, f):
                return f["id"]
            anterior = f["sello"]
    return None


# --------------------------------------------------------------- señales
def _hora(texto):
    return datetime.strptime(texto, "%Y-%m-%d %H:%M:%S")


def _clave(fila):
    """Quién es «la misma persona» para contar rachas."""
    return (fila["tipo"], fila["usuario"].lower())


def _dia(fila):
    return fila["fecha"][:10]


def _lista(nombres, tope=3):
    nombres = list(dict.fromkeys(nombres))
    texto = ", ".join(nombres[:tope])
    return texto + (f" y {len(nombres) - tope} más" if len(nombres) > tope else "")


def _veces(n):
    return "1 vez" if n == 1 else f"{n} veces"


def totales(filas):
    """{'fallos', 'aciertos', 'bloqueados', 'cambios', 'personas'}: lo que muestran las
    tarjetas. «personas» son los usuarios distintos con algún fallo."""
    fallos = [f for f in filas if f["resultado"] not in ("acierto", "cambio", "accion")
              and f["tipo"] not in NO_SON_CLAVES]
    return {
        "fallos": sum(1 for f in filas if f["resultado"] == "fallo"),
        "aciertos": sum(1 for f in filas if f["resultado"] == "acierto"),
        "bloqueados": sum(1 for f in filas if f["resultado"] == "bloqueado"),
        "cambios": sum(1 for f in filas if f["resultado"] == "cambio"),
        "personas": len({f["usuario"].lower() for f in fallos}),
    }


def analizar(filas):
    """Devuelve (filas, señales).

    filas: las mismas, más nuevas primero, con «color» ('' / 'aviso' /
    'peligro') y «nota» (por qué se marcó).
    señales: [{'nivel': 'peligro'|'aviso', 'texto', 'fecha'}], las graves
    primero y, dentro de cada nivel, las más nuevas.
    """
    orden = sorted(filas, key=lambda f: (f["fecha"], f["id"]))
    for f in orden:
        f["color"] = {"fallo": "aviso", "bloqueado": "peligro",
                      "alerta": "peligro"}.get(f["resultado"], "")
        f["nota"] = f["detalle"] if f["resultado"] in ("cambio", "accion") else ""
        if f["resultado"] == "alerta":
            f["nota"] = f["detalle"].split("] ", 1)[-1]
    senales = []

    def avisar(nivel, texto, fecha):
        senales.append({"nivel": nivel, "texto": texto, "fecha": fecha})

    # 0) Alertas del propio programa (base devuelta al pasado, restauraciones).
    for f in orden:
        if f["resultado"] == "alerta":
            avisar("peligro", f"{f['fecha'][8:10]}/{f['fecha'][5:7]} "
                              f"{f['fecha'][11:16]}: {f['nota']}", f["fecha"])

    # 0b) Escribieron la clave de un rol donde no corresponde.
    for f in orden:
        if f["detalle"].endswith("fuera de su lugar"):
            f["color"] = "peligro"
            f["nota"] = f["detalle"].capitalize()
            avisar("peligro",
                   f"{f['fecha'][8:10]}/{f['fecha'][5:7]} {f['fecha'][11:16]}: "
                   f"se escribió la {f['detalle']} en «{f['lugar']}» "
                   f"(sesión de «{f['usuario']}»). Alguien intenta meterse en "
                   "la chamba de otro.", f["fecha"])

    # 0c) Fallos del día: cuántas veces falló esa persona en ESE lugar (el
    #     ingreso o una pestaña) ese día, contando hasta esa fila (1, 2, 3…).
    #     Del 1 al 4 puede ser un error de dedo (amarillo); desde el 5.º, rojo.
    del_dia = {}                                 # (usuario, lugar, día) -> n
    for f in orden:
        if f["tipo"] in NO_SON_CLAVES or f["resultado"] == "acierto":
            continue
        if f["resultado"] not in ("fallo", "bloqueado"):
            continue
        k = (f["usuario"].lower(), f["lugar"], _dia(f))
        del_dia[k] = del_dia.get(k, 0) + 1
        f["fallos_dia"] = del_dia[k]
        # Bloqueado: siempre rojo. Un fallo: amarillo hasta el 3.º, rojo desde el 4.º.
        if f["resultado"] == "bloqueado" or del_dia[k] >= INTENTO_SOSPECHOSO:
            f["color"] = "peligro"
        else:
            f["color"] = "aviso"

    # 1) Acertó la contraseña después de varios fallos seguidos.
    rachas = {}                                  # clave -> [fallos, última hora]
    for f in orden:
        if f["tipo"] in NO_SON_CLAVES:
            continue
        k, hora = _clave(f), _hora(f["fecha"])
        n, ultima = rachas.get(k, (0, None))
        if ultima and (hora - ultima) > timedelta(minutes=MINUTOS_RACHA):
            n = 0
        if f["resultado"] == "acierto":
            if n >= FALLOS_AVISO:
                f["color"] = "peligro"
                f["nota"] = f"Acertó tras {n} fallos"
                donde = (f"al ingresar al programa como «{f['usuario']}»"
                         if f["tipo"] == "ingreso" else f"en «{f['lugar']}»")
                quien = "Alguien" if f["tipo"] == "ingreso" else f"«{f['usuario']}»"
                avisar("peligro",
                       f"{quien} acertó la contraseña {donde} después de {n} "
                       f"fallos seguidos ({f['fecha'][11:16]}). Revísalo.",
                       f["fecha"])
            rachas[k] = (0, hora)
        else:
            rachas[k] = (n + 1, hora)

    # 2) Muchos fallos en un día (y si llegó al bloqueo).
    por_dia = {}
    for f in orden:
        if f["resultado"] == "fallo":
            por_dia.setdefault((_clave(f), _dia(f)), []).append(f)
    for (clave, dia), fs in por_dia.items():
        n = len(fs)
        if n < FALLOS_AVISO:
            continue
        quien = fs[0]["usuario"]
        tipo = ("ingresar al programa" if clave[0] == "ingreso"
                else "escribir una clave del programa"
                if clave[0] == "dueno" else "usar la clave de recuperación")
        if n >= FALLOS_BLOQUEO:
            avisar("peligro",
                   f"«{quien}» falló {n} veces al {tipo} el {dia[8:]}/{dia[5:7]}: "
                   "llegó a bloquear el programa.", fs[-1]["fecha"])
        else:
            avisar("aviso",
                   f"«{quien}» falló {n} veces al {tipo} el {dia[8:]}/{dia[5:7]}.",
                   fs[-1]["fecha"])

    # 3) Probó claves del programa en varios lugares el mismo día.
    lugares = {}
    for f in orden:
        if f["tipo"] == "dueno" and f["resultado"] != "acierto":
            lugares.setdefault((f["usuario"].lower(), _dia(f)), []).append(f)
    for (_u, dia), fs in lugares.items():
        sitios = list(dict.fromkeys(f["lugar"] for f in fs))
        if len(sitios) >= LUGARES_SONDEO:
            avisar("peligro",
                   f"«{fs[0]['usuario']}» probó claves del programa en "
                   f"{len(sitios)} lugares distintos el {dia[8:]}/{dia[5:7]} "
                   f"({_lista(sitios)}). Parece que anda buscando por dónde entrar.",
                   fs[-1]["fecha"])

    # 4) Probaron entrar como un usuario que no existe.
    fantasmas = {}
    for f in orden:
        if f["tipo"] == "ingreso" and f["resultado"] == "fallo" \
                and f["detalle"] == "usuario inexistente":
            fantasmas.setdefault(f["usuario"], []).append(f)
    for nombre, fs in fantasmas.items():
        for f in fs:
            f["color"] = "peligro"
            f["nota"] = "Ese usuario no existe"
        avisar("aviso",
               f"Probaron entrar como «{nombre}» ({_veces(len(fs))}), un usuario "
               "que no existe.", fs[-1]["fecha"])

    # 5) Probaron claves de varios usuarios seguidos (buscando el que cede).
    fallos_ingreso = [f for f in orden
                      if f["tipo"] == "ingreso" and f["resultado"] != "acierto"]
    visto = set()
    for i, f in enumerate(fallos_ingreso):
        hora = _hora(f["fecha"])
        grupo = [g for g in fallos_ingreso[i:]
                 if _hora(g["fecha"]) - hora <= timedelta(minutes=MINUTOS_VARIOS_USUARIOS)]
        nombres = list(dict.fromkeys(g["usuario"].lower() for g in grupo))
        if len(grupo) >= FALLOS_AVISO and len(nombres) >= 2 \
                and f["id"] not in visto:
            visto.update(g["id"] for g in grupo)
            avisar("peligro",
                   f"Alguien probó claves de varios usuarios en pocos minutos "
                   f"({_lista([g['usuario'] for g in grupo])}) el "
                   f"{f['fecha'][8:10]}/{f['fecha'][5:7]} a las {f['fecha'][11:16]}.",
                   grupo[-1]["fecha"])

    # 6) Intentos fuera de horario. Cada fila lleva «fuera_horario» (la
    #    pantalla lo muestra en su propia columna, «Horario»).
    for f in orden:
        f["fuera_horario"] = _fuera_de_horario(f["fecha"])
    fuera = {}
    for f in orden:
        if f["tipo"] in NO_SON_CLAVES:
            continue
        if f["fuera_horario"]:
            fuera.setdefault(_dia(f), []).append(f)
    for dia, fs in fuera.items():
        horas = ", ".join(f["fecha"][11:16] for f in fs[:4])
        avisar("aviso",
               f"Hubo {len(fs)} {'intento' if len(fs) == 1 else 'intentos'} "
               f"fuera de horario el {dia[8:]}/{dia[5:7]} ({horas}).",
               fs[-1]["fecha"])

    # 7) Cambios de Configuración hechos fuera de horario.
    for f in orden:
        if f["resultado"] == "cambio" and _fuera_de_horario(f["fecha"]):
            f["color"] = "aviso"
            avisar("aviso",
                   f"Se cambió algo de Configuración fuera de horario el "
                   f"{f['fecha'][8:10]}/{f['fecha'][5:7]} a las "
                   f"{f['fecha'][11:16]}: {f['detalle']} (sesión de "
                   f"«{f['usuario']}»).", f["fecha"])

    senales.sort(key=lambda s: s["fecha"], reverse=True)
    senales.sort(key=lambda s: s["nivel"] != "peligro")
    return list(reversed(orden)), senales