"""Cliente HTTP ético para el scraping (RNF12, Sección 5.3).

- Se identifica con ``settings.MONITOREO_USER_AGENT`` (bot de ESTUGUIA).
- Respeta robots.txt. Si robots.txt responde 401/403 se asume que el sitio
  no permite bots (criterio de ``urllib.robotparser``); si responde 404,
  está permitido.
- Espera entre pedidos al mismo sitio: ``INGESTA_DEMORA_SEGUNDOS`` (por
  defecto 3) o el ``Crawl-delay`` del sitio, el que sea mayor.
- Solo descarga HTML, con tamaño máximo y tiempo de espera.
- Playwright es opcional (``renderizar=True``) para sitios que arman el
  contenido con JavaScript.
- La verificación SSL nunca se desactiva. Varios sitios .gob.ar no envían
  el certificado intermedio; si el paquete ``truststore`` está instalado,
  se usa el almacén de certificados del sistema operativo, que completa
  la cadena (en Windows).
"""
import ssl
import time
import urllib.robotparser
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

import requests
from requests.adapters import HTTPAdapter

from django.conf import settings

try:  # pragma: no cover - depende de lo instalado
    import truststore
except ImportError:  # pragma: no cover
    truststore = None

DEMORA_POR_DEFECTO = 3.0
TIMEOUT = 20
TAMANIO_MAXIMO = 3 * 1024 * 1024  # 3 MB


class ErrorDeAcceso(Exception):
    """No se pudo obtener la página (red, estado HTTP, tipo de contenido)."""


class BloqueadoPorRobots(ErrorDeAcceso):
    """robots.txt no permite a ESTUGUIA acceder a la URL."""


class RobotsIlegible(ErrorDeAcceso):
    """No se pudo leer robots.txt (red, SSL): no se accede al sitio."""


class _AdaptadorTruststore(HTTPAdapter):  # pragma: no cover
    """Usa los certificados del sistema operativo (paquete truststore)."""

    def init_poolmanager(self, *args, **kwargs):
        kwargs["ssl_context"] = truststore.SSLContext(
            ssl.PROTOCOL_TLS_CLIENT
        )
        return super().init_poolmanager(*args, **kwargs)


def nueva_sesion():
    sesion = requests.Session()
    if truststore is not None:  # pragma: no cover
        sesion.mount("https://", _AdaptadorTruststore())
    return sesion


@dataclass(frozen=True)
class Pagina:
    url: str
    html: str


def _origen(url):
    partes = urlsplit(url)
    return f"{partes.scheme}://{partes.netloc}"


class ClienteEtico:
    def __init__(self, *, user_agent=None, demora=None, sesion=None,
                 dormir=time.sleep, reloj=time.monotonic, timeout=TIMEOUT):
        self.timeout = timeout
        self.user_agent = user_agent or settings.MONITOREO_USER_AGENT
        self.demora = (
            demora if demora is not None
            else getattr(settings, "INGESTA_DEMORA_SEGUNDOS",
                         DEMORA_POR_DEFECTO)
        )
        self.sesion = sesion or nueva_sesion()
        self.sesion.headers.update({
            "User-Agent": self.user_agent,
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "es-AR,es;q=0.9",
        })
        self._dormir = dormir
        self._reloj = reloj
        self._robots = {}
        self._robots_ilegible = {}
        self._ultimo_pedido = {}

    # -- robots.txt ------------------------------------------------------
    def _parser_robots(self, origen):
        if origen in self._robots:
            return self._robots[origen]
        parser = urllib.robotparser.RobotFileParser()
        url_robots = urljoin(origen, "/robots.txt")
        self._esperar_turno(origen)
        try:
            respuesta = self.sesion.get(url_robots, timeout=self.timeout)
        except requests.RequestException as error:
            # Sin robots.txt accesible por un error de red no se puede
            # saber qué permite el sitio: se asume que no permite.
            parser.disallow_all = True
            motivo = "error de certificado SSL" if isinstance(
                error, requests.exceptions.SSLError
            ) else type(error).__name__
            self._robots_ilegible[origen] = motivo
        else:
            if respuesta.status_code in (401, 403):
                parser.disallow_all = True
            elif respuesta.status_code >= 400:
                parser.allow_all = True
            else:
                parser.parse(respuesta.text.splitlines())
        self._robots[origen] = parser
        return parser

    def permitido(self, url):
        parser = self._parser_robots(_origen(url))
        return parser.can_fetch(self.user_agent, url)

    # -- Frecuencia ------------------------------------------------------
    def _demora_para(self, origen):
        parser = self._robots.get(origen)
        crawl_delay = parser.crawl_delay(self.user_agent) if parser else None
        return max(self.demora, float(crawl_delay or 0))

    def _esperar_turno(self, origen):
        ultimo = self._ultimo_pedido.get(origen)
        if ultimo is not None:
            restante = self._demora_para(origen) - (self._reloj() - ultimo)
            if restante > 0:
                self._dormir(restante)
        self._ultimo_pedido[origen] = self._reloj()

    # -- Descarga --------------------------------------------------------
    def obtener(self, url, *, renderizar=False):
        """Descarga una página HTML. Lanza ``ErrorDeAcceso``."""
        if urlsplit(url).scheme not in ("http", "https"):
            raise ErrorDeAcceso(f"Esquema no permitido: {url}")
        origen = _origen(url)
        if not self.permitido(url):
            if origen in self._robots_ilegible:
                raise RobotsIlegible(
                    f"No se pudo leer {origen}/robots.txt "
                    f"({self._robots_ilegible[origen]}); no se accede."
                )
            raise BloqueadoPorRobots(f"robots.txt no permite: {url}")
        self._esperar_turno(origen)
        if renderizar:
            return self._obtener_con_navegador(url)
        try:
            respuesta = self.sesion.get(url, timeout=self.timeout, stream=True)
        except requests.RequestException as error:
            raise ErrorDeAcceso(f"{url}: {error}") from error
        with respuesta:
            # Si redirigió a otro sitio, también se respeta su robots.txt.
            if (_origen(respuesta.url) != origen
                    and not self.permitido(respuesta.url)):
                raise BloqueadoPorRobots(
                    f"robots.txt no permite: {respuesta.url}"
                )
            if respuesta.status_code >= 400:
                raise ErrorDeAcceso(f"{url}: HTTP {respuesta.status_code}")
            tipo = respuesta.headers.get("Content-Type", "")
            if "html" not in tipo.lower():
                raise ErrorDeAcceso(f"{url}: no es HTML ({tipo})")
            contenido = respuesta.raw.read(TAMANIO_MAXIMO + 1,
                                           decode_content=True)
            if len(contenido) > TAMANIO_MAXIMO:
                raise ErrorDeAcceso(f"{url}: supera {TAMANIO_MAXIMO} bytes")
            codificacion = respuesta.encoding or respuesta.apparent_encoding
            html = contenido.decode(codificacion or "utf-8", "replace")
            return Pagina(url=respuesta.url, html=html)

    def _obtener_con_navegador(self, url):
        try:
            from playwright.sync_api import Error as ErrorPlaywright
            from playwright.sync_api import sync_playwright
        except ImportError as error:  # pragma: no cover
            raise ErrorDeAcceso("Playwright no está instalado.") from error
        try:
            with sync_playwright() as p:
                navegador = p.chromium.launch()
                try:
                    pagina = navegador.new_page(user_agent=self.user_agent)
                    pagina.goto(url, timeout=self.timeout * 1000,
                                wait_until="networkidle")
                    return Pagina(url=pagina.url, html=pagina.content())
                finally:
                    navegador.close()
        except ErrorPlaywright as error:
            raise ErrorDeAcceso(f"{url}: {error}") from error
