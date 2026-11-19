"""Detecta si la base de datos fue reemplazada por una versión anterior.

El problema: copiar un respaldo viejo encima de la base (desde el Explorador de
Windows, sin pasar por el programa) borra de golpe lo de un día, y la base
resultante es perfectamente válida: ni la huella de ventas ni el registro de
Seguridad lo notan, porque viven dentro de la misma base.

Cómo se detecta: el programa guarda, FUERA de la base de datos, una «marca» con
cuántas líneas tenían las tablas que solo crecen (huella de ventas, gastos,
accesos, ventas) y hasta qué número llegaban. Cada vez que abre compara: si la
base que encuentra tiene MENOS líneas o llega a un número MENOR, es que alguien
la devolvió al pasado. Entonces:
- anota una alerta en Huella digital → Seguridad (dentro de la base, y vuelve a
  anotarla aunque otra restauración la borre, porque también queda en la marca);
- también anota las restauraciones hechas desde el programa.

La marca se guarda en DOS lugares (la carpeta de datos y la carpeta local del
usuario de Windows) y lleva una firma; si falta uno se recupera del otro, y si
la firma no coincide, es otra alerta. No es un candado: es una señal que
sube la dificultad y deja huella.

También oculta la carpeta C:\\LaFeria en Windows (solo en el programa instalado).
"""
import hashlib
import json
import os
import sys
from datetime import datetime
from pathlib import Path

from app import config
from app.servicios import accesos
from app.servicios.inventario import _usar

# Tablas que solo crecen (nunca se borran ni se editan).
TABLAS = ("huella", "gastos", "accesos", "ventas")
_FIRMA = "la-feria-marca-v1"
LUGAR = "Base de datos"


# ------------------------------------------------------------ dónde se guarda
def _ubicaciones():
    """Los dos archivos de la marca. Su nombre depende de la base de datos
    (así una base de prueba no se confunde con la real)."""
    base = Path(os.environ.get("LOCALAPPDATA") or Path.home())
    clave = hashlib.sha1(str(config.DB_PATH).encode("utf-8")).hexdigest()[:10]
    return [config.DATOS_BASE / f".lf_{clave}",
            base / "LaFeria" / f".lf_{clave}"]


def _firmar(estado, eventos):
    cuerpo = json.dumps([estado, eventos], sort_keys=True, ensure_ascii=True)
    return hashlib.sha256((_FIRMA + cuerpo).encode("utf-8")).hexdigest()


def _leer_una(ruta):
    """(marca, estado) donde estado es 'ok', 'falta' o 'alterada'."""
    try:
        datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None, "falta"
    except (OSError, ValueError):
        return None, "alterada"
    try:
        if datos["firma"] != _firmar(datos["estado"], datos["eventos"]):
            return None, "alterada"
        return {"estado": datos["estado"], "eventos": datos["eventos"]}, "ok"
    except (KeyError, TypeError):
        return None, "alterada"


def _escribir(estado, eventos):
    datos = {"estado": estado, "eventos": eventos,
             "firma": _firmar(estado, eventos)}
    for ruta in _ubicaciones():
        try:
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_text(json.dumps(datos), encoding="utf-8")
        except OSError:
            pass


# -------------------------------------------------------------- la base ahora
def estado_actual(con=None):
    """{tabla: {'n': líneas, 'max': último id}} de las tablas que existen."""
    estado = {}
    with _usar(con) as c:
        existentes = {f["name"] for f in c.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'")}
        for tabla in TABLAS:
            if tabla in existentes:
                n, mayor = c.execute(
                    f"SELECT COUNT(*), COALESCE(MAX(id), 0) FROM {tabla}"
                ).fetchone()
                estado[tabla] = {"n": n, "max": mayor}
    return estado


def _unir(marcas):
    """De varias marcas, lo más alto de cada tabla y todos los eventos."""
    estado, eventos = {}, {}
    for m in marcas:
        for tabla, v in m["estado"].items():
            previo = estado.setdefault(tabla, {"n": 0, "max": 0})
            previo["n"] = max(previo["n"], v["n"])
            previo["max"] = max(previo["max"], v["max"])
        for ev in m["eventos"]:
            eventos[ev["id"]] = ev
    return estado, sorted(eventos.values(), key=lambda ev: ev["fecha"])


def _evento(texto, ahora):
    huella = hashlib.sha1(f"{ahora:%Y%m%d%H%M%S%f}{texto}".encode("utf-8"))
    return {"id": huella.hexdigest()[:12],
            "fecha": ahora.strftime("%Y-%m-%d %H:%M:%S"), "texto": texto}


def _anotar_pendientes(eventos, con=None):
    """Pone en el registro de Seguridad los eventos que aún no están en él."""
    with _usar(con) as c:
        accesos.preparar(c)
        anotados = {f["detalle"].split("]")[0] for f in c.execute(
            "SELECT detalle FROM accesos WHERE tipo = 'sistema'")}
    for ev in eventos:
        if f"[{ev['id']}" not in anotados:
            accesos.registrar("sistema", LUGAR, "-", "alerta",
                              f"[{ev['id']}] {ev['texto']}",
                              datetime.strptime(ev["fecha"], "%Y-%m-%d %H:%M:%S"),
                              con=con)


def _diferencias(marca, actual):
    """Textos de lo que 'retrocedió' respecto de la marca."""
    nombres = {"huella": "ventas", "gastos": "gastos", "accesos": "accesos",
               "ventas": "ventas"}
    textos = []
    for tabla, antes in marca.items():
        ahora = actual.get(tabla, {"n": 0, "max": 0})
        if ahora["n"] < antes["n"] or ahora["max"] < antes["max"]:
            if tabla == "ventas" and "huella" in marca:
                continue                     # ya se dice con la huella
            textos.append(f"{nombres[tabla]}: había {antes['n']} y ahora hay "
                          f"{ahora['n']}")
    return textos


# ------------------------------------------------------------------- público
def revisar(ahora=None, con=None):
    """Compara la base con la marca. Devuelve la lista de textos de lo que
    se detectó (vacía si todo está bien) y deja la marca al día."""
    ahora = ahora or datetime.now()
    actual = estado_actual(con)
    leidas = [_leer_una(ruta) for ruta in _ubicaciones()]
    marcas = [m for m, est in leidas if est == "ok"]
    alteradas = any(est == "alterada" for _m, est in leidas)
    estado_marca, eventos = _unir(marcas) if marcas else ({}, [])
    hallazgos = []

    if alteradas:
        hallazgos.append("El archivo de control de la base de datos fue "
                         "modificado o dañado.")
    if marcas:
        dif = _diferencias(estado_marca, actual)
        if dif:
            hallazgos.append("La base de datos volvió a una versión anterior ("
                             + "; ".join(dif) + ").")
    for texto in hallazgos:
        eventos.append(_evento(texto, ahora))

    _anotar_pendientes(eventos, con)
    _escribir(actual, eventos)
    return hallazgos


def guardar_ahora(con=None):
    """Deja la marca al día (al cerrar el programa y cada tanto)."""
    marcas = [m for m, est in (_leer_una(r) for r in _ubicaciones()) if est == "ok"]
    _estado, eventos = _unir(marcas) if marcas else ({}, [])
    _escribir(estado_actual(con), eventos)


def anotar_restauracion(descripcion, ahora=None):
    """Se llama al restaurar un respaldo desde el programa: queda en la marca
    y aparecerá en Seguridad al abrir otra vez (la base restaurada no lo sabe)."""
    ahora = ahora or datetime.now()
    marcas = [m for m, est in (_leer_una(r) for r in _ubicaciones()) if est == "ok"]
    estado, eventos = _unir(marcas) if marcas else ({}, [])
    eventos.append(_evento(f"Se restauró un respaldo {descripcion}.", ahora))
    _escribir(estado, eventos)


def ocultar_carpeta_de_datos():
    """Pone la carpeta de datos como oculta en Windows (solo en el programa
    instalado: jamás la carpeta del proyecto cuando se programa)."""
    if os.name != "nt" or not getattr(sys, "frozen", False):
        return False
    try:
        import ctypes
        ruta = str(config.DATOS_BASE)
        atributos = ctypes.windll.kernel32.GetFileAttributesW(ruta)
        if atributos == -1:
            return False
        return bool(ctypes.windll.kernel32.SetFileAttributesW(
            ruta, atributos | 0x2))          # FILE_ATTRIBUTE_HIDDEN
    except Exception:
        return False