"""Mandar la nota de venta por WhatsApp, sin API ni cuentas de pago.

Cómo funciona, para que no haya sorpresas:
  1. el programa deja el PDF en el portapapeles (como si lo hubieras copiado
     desde el Explorador);
  2. abre el chat de ese cliente con un mensaje ya escrito;
  3. quien atiende pega con Ctrl+V y da Enter.

El último paso lo hace la persona a propósito: WhatsApp no deja que un
programa mande mensajes solo, y los trucos que automatizan WhatsApp Web van
contra sus reglas y terminan con el número bloqueado.

Se abre WhatsApp Desktop si está instalado; si no, WhatsApp Web en el
navegador. En los dos casos hace falta que la sesión de la tienda ya esté
abierta ahí.
"""
import ctypes
import os
import re
import subprocess
import threading
import urllib.parse
import webbrowser
from ctypes import wintypes
from pathlib import Path

PAIS = "51"                  # Perú
_LARGO_SIN_PAIS = 9          # los celulares peruanos: 9 dígitos y empiezan en 9
APP = "whatsapp://send"
WEB = "https://web.whatsapp.com/send"

_hay_aplicacion = None     # se calcula una vez (ver hay_aplicacion)
_CF_HDROP = 15             # «una lista de archivos», lo que entiende el Ctrl+V
_GMEM_MOVEABLE = 0x0002


class _DROPFILES(ctypes.Structure):
    """La cabecera que Windows espera antes de la lista de archivos."""
    _fields_ = [("pFiles", wintypes.DWORD), ("pt", wintypes.POINT),
                ("fNC", wintypes.BOOL), ("fWide", wintypes.BOOL)]

SIN_TELEFONO = ("Este cliente no tiene teléfono guardado. Ponlo en la pestaña "
                "Clientes y vuelve a intentar.")
NO_ES_CELULAR = ("Ese número no parece un celular ({}), y WhatsApp solo "
                 "funciona con celulares.")


def solo_numeros(telefono):
    return re.sub(r"[^0-9]", "", str(telefono or ""))


def es_celular(telefono):
    """True si el número sirve para WhatsApp (celular peruano o con país)."""
    return bool(numero(telefono))


def numero(telefono):
    """'987 654 321' -> '51987654321'. Devuelve '' si no sirve para WhatsApp.

    Si ya viene con el código del país (51 adelante, o más dígitos porque es
    de otro país), se respeta tal cual.
    """
    limpio = solo_numeros(telefono)
    if not limpio:
        return ""
    if len(limpio) == _LARGO_SIN_PAIS:
        return PAIS + limpio if limpio.startswith("9") else ""
    if limpio.startswith(PAIS) and len(limpio) == len(PAIS) + _LARGO_SIN_PAIS:
        return limpio if limpio[len(PAIS)] == "9" else ""
    # De otro país: no sabemos sus reglas, pero si tiene largo de celular
    # internacional lo dejamos pasar.
    return limpio if 10 <= len(limpio) <= 15 else ""


def _comprobar(telefono):
    """El número listo para WhatsApp, o ValueError con el motivo."""
    if not solo_numeros(telefono):
        raise ValueError(SIN_TELEFONO)
    listo = numero(telefono)
    if not listo:
        raise ValueError(NO_ES_CELULAR.format(telefono))
    return listo


def enlace(telefono, texto="", web=True):
    """La dirección que abre el chat de ese número con el mensaje escrito."""
    destino = WEB if web else APP
    datos = urllib.parse.urlencode({"phone": _comprobar(telefono),
                                    "text": texto})
    return f"{destino}?{datos}"


def _registrado_a_la_antigua():
    """WhatsApp instalado con instalador normal (no desde la Store)."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT,
                            r"whatsapp\shell\open\command") as clave:
            return bool(winreg.QueryValueEx(clave, "")[0])
    except (ImportError, OSError, IndexError):
        return False


def _instalado_de_la_tienda():
    """WhatsApp instalado desde la Microsoft Store (lo normal en Windows 11).

    Estos no dejan el comando en el registro, así que se le pregunta a
    Windows por el paquete.
    """
    try:
        hecho = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command",
             "if (Get-AppxPackage -Name '*WhatsApp*') { 'si' }"],
            timeout=25, capture_output=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return b"si" in hecho.stdout
    except (OSError, subprocess.SubprocessError):
        return False


def preparar():
    """Averigua en segundo plano si hay WhatsApp, sin frenar la pantalla.

    Preguntarle a Windows tarda ~0.35 s. Se hace apenas se abre la nota de
    venta, para que al apretar «Enviar» la respuesta ya esté.
    """
    if _hay_aplicacion is None:
        threading.Thread(target=hay_aplicacion, daemon=True).start()


def hay_aplicacion():
    """True si en esta PC está instalado WhatsApp Desktop.

    No alcanza con que exista la clave «whatsapp» en el registro: en PCs sin
    WhatsApp queda igual, vacía, y Windows preguntaría «¿con qué quieres
    abrir esto?». La respuesta se recuerda: preguntar tarda casi un segundo
    y no cambia mientras el programa está abierto.
    """
    global _hay_aplicacion
    if _hay_aplicacion is None:
        _hay_aplicacion = (_registrado_a_la_antigua()
                           or _instalado_de_la_tienda())
    return _hay_aplicacion


def _copiar_con_windows(ruta):
    """Deja el archivo en el portapapeles hablándole a Windows directamente.

    Es lo mismo que hace el Explorador al copiar un archivo (formato
    CF_HDROP). Se hace así, y no con PowerShell, porque abrir PowerShell
    tarda casi dos décimas de segundo y durante ese rato la pantalla del
    programa se queda congelada.
    """
    k32, u32 = ctypes.windll.kernel32, ctypes.windll.user32
    texto = (str(Path(ruta).resolve()) + "\0\0").encode("utf-16-le")
    cabecera = _DROPFILES(pFiles=ctypes.sizeof(_DROPFILES), fWide=True)
    total = ctypes.sizeof(_DROPFILES) + len(texto)

    k32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    k32.GlobalAlloc.restype = wintypes.HGLOBAL
    k32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    k32.GlobalLock.restype = ctypes.c_void_p
    k32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    k32.GlobalFree.argtypes = [wintypes.HGLOBAL]
    k32.GlobalFree.restype = wintypes.HGLOBAL
    u32.OpenClipboard.argtypes = [wintypes.HWND]
    u32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    u32.SetClipboardData.restype = wintypes.HANDLE

    memoria = k32.GlobalAlloc(_GMEM_MOVEABLE, total)
    if not memoria:
        return False
    sitio = k32.GlobalLock(memoria)
    if not sitio:
        k32.GlobalFree(memoria)
        return False
    ctypes.memmove(sitio, ctypes.byref(cabecera), ctypes.sizeof(_DROPFILES))
    ctypes.memmove(sitio + ctypes.sizeof(_DROPFILES), texto, len(texto))
    k32.GlobalUnlock(memoria)

    if not u32.OpenClipboard(None):
        k32.GlobalFree(memoria)
        return False
    try:
        u32.EmptyClipboard()
        if not u32.SetClipboardData(_CF_HDROP, memoria):
            k32.GlobalFree(memoria)     # sigue siendo nuestra: hay que soltarla
            return False
    finally:
        u32.CloseClipboard()
    return True                          # desde acá la memoria es de Windows


def _copiar_con_powershell(ruta):
    """Lo mismo, por si lo de arriba fallara. Tarda ~0.2 s."""
    entrecomillada = "'" + str(ruta).replace("'", "''") + "'"
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command",
             f"Set-Clipboard -LiteralPath {entrecomillada}"],
            check=True, timeout=20, capture_output=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def copiar_archivo(ruta):
    """Deja el archivo en el portapapeles, listo para pegar con Ctrl+V.

    Devuelve True si se pudo. Es lo mismo que copiarlo desde el Explorador.
    """
    if not Path(ruta).is_file():
        return False                  # PowerShell no se queja, pero no copia
    try:
        if _copiar_con_windows(ruta):
            return True
    except (OSError, AttributeError, ValueError):
        pass
    return _copiar_con_powershell(ruta)


def abrir_chat(telefono, texto=""):
    """Abre el chat del cliente (aplicación si está, si no el navegador).

    Devuelve "app" o "web" según qué se abrió. Levanta ValueError si el
    número no sirve para WhatsApp.
    """
    _comprobar(telefono)
    if hay_aplicacion():
        try:
            os.startfile(enlace(telefono, texto, web=False))
            return "app"
        except OSError:
            pass                      # estaba registrado pero no abrió: al web
    webbrowser.open(enlace(telefono, texto))
    return "web"
