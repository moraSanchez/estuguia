"""Sesión HTTP falsa para probar el scraping sin salir a la red."""
import io

import requests


class RespuestaFalsa:
    def __init__(self, url, estado=200, cuerpo="", tipo="text/html"):
        self.url = url
        self.status_code = estado
        self.text = cuerpo
        self.headers = {"Content-Type": tipo}
        self.encoding = "utf-8"
        self.apparent_encoding = "utf-8"
        self.raw = io.BytesIO(cuerpo.encode("utf-8"))
        self.raw.read = self._leer

    def _leer(self, cantidad=-1, decode_content=True):
        return io.BytesIO.read(self.raw, cantidad)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class SesionFalsa:
    """``rutas``: {url: RespuestaFalsa | Exception}. Lo demás da 404."""

    def __init__(self, rutas):
        self.rutas = rutas
        self.headers = {}
        self.pedidos = []

    def get(self, url, timeout=None, stream=False):
        self.pedidos.append(url)
        respuesta = self.rutas.get(url)
        if isinstance(respuesta, Exception):
            raise respuesta
        if respuesta is None:
            return RespuestaFalsa(url, estado=404, cuerpo="no existe")
        return respuesta


def robots(origen, contenido="User-agent: *\nAllow: /\n", estado=200):
    return {f"{origen}/robots.txt": RespuestaFalsa(
        f"{origen}/robots.txt", estado, contenido, "text/plain"
    )}


def html(url, cuerpo, estado=200):
    return {url: RespuestaFalsa(url, estado, cuerpo)}


ERROR_SSL = requests.exceptions.SSLError("certificate verify failed")
