"""Vigilancia de las fuentes de los institutos (RF16, RF17).

Para cada ``MonitorFuente``:

1. Descarga la URL con el ``ClienteEtico`` del scraping (User-Agent de
   ESTUGUIA, robots.txt, demora entre pedidos, timeout y SSL verificado).
2. Se queda con el texto visible relevante (sin scripts, menús ni pie) y
   calcula su huella SHA-256.
3. Compara con la última versión guardada:
   - primer chequeo → se guarda como base, sin alerta;
   - misma huella → solo se actualiza la fecha del chequeo;
   - huella distinta → alerta pendiente con las líneas agregadas/quitadas.
4. Si la descarga falla, suma un fallo consecutivo. Al llegar al umbral
   (``MONITOREO_UMBRAL_FALLOS``, 3 por defecto) la fuente pasa a "con
   error" y se crea una única alerta de error de fuente. Cuando vuelve a
   responder, el contador se reinicia y la fuente vuelve a "activo".

El monitoreo solo genera alertas: nunca modifica el catálogo (Sección 5.3).
"""
import difflib
import hashlib
import re
from dataclasses import dataclass, field

import requests
import urllib3
from bs4 import BeautifulSoup

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.catalogo.ingesta.normalizacion import sin_tildes
from apps.catalogo.ingesta.scraping.cliente import ErrorDeAcceso

from .models import AlertaCambio, CorridaMonitoreo, MonitorFuente

UMBRAL_FALLOS_POR_DEFECTO = 3
MAX_TEXTO = 200_000
MAX_RESUMEN = 1_500
MAX_ERROR = 500

# Partes de la página que cambian sin que cambie la información.
ETIQUETAS_RUIDO = (
    "script", "style", "noscript", "template", "svg", "iframe", "nav",
    "header", "footer", "form",
)

# Cambios sobre inscripciones o bajas de carreras: prioridad alta
# (Sección 5.3.4). Se buscan sin tildes y en minúscula.
PATRON_PRIORIDAD_ALTA = re.compile(
    r"inscripci|inscrib|cierre|cierra|cupo|vacante|convocatoria|"
    r"\bfechas?\b|no se abre|no abre|suspend|discontinu|\bbaja\b|"
    r"cerrad[ao]",
)

ESTADOS_VIGILADOS = (
    MonitorFuente.Estado.ACTIVO,
    MonitorFuente.Estado.CON_ERROR,
)
ESTADOS_ALERTA_ABIERTA = (
    AlertaCambio.Estado.PENDIENTE,
    AlertaCambio.Estado.ERROR_FUENTE,
)


class Resultado:
    BASE = "base"
    SIN_CAMBIOS = "sin_cambios"
    CAMBIO = "cambio"
    ERROR = "error"


@dataclass
class Chequeo:
    """Resultado de chequear una fuente."""

    tipo: str
    detalle: str = ""
    alerta: AlertaCambio | None = None


@dataclass
class Totales:
    fuentes_revisadas: int = 0
    cambios: int = 0
    errores: int = 0
    alertas_creadas: int = 0
    chequeos: list = field(default_factory=list)

    def sumar(self, monitor, chequeo):
        self.fuentes_revisadas += 1
        if chequeo.tipo == Resultado.CAMBIO:
            self.cambios += 1
        elif chequeo.tipo == Resultado.ERROR:
            self.errores += 1
        if chequeo.alerta is not None:
            self.alertas_creadas += 1
        self.chequeos.append((monitor, chequeo))


def umbral_fallos():
    return max(
        1,
        int(getattr(settings, "MONITOREO_UMBRAL_FALLOS",
                    UMBRAL_FALLOS_POR_DEFECTO)),
    )


# ---------------------------------------------------------------------
# Texto, huella y diferencia (sin red ni base de datos)
# ---------------------------------------------------------------------
def texto_relevante(html):
    """Texto visible de la página, una línea por bloque, sin ruido."""
    sopa = BeautifulSoup(html or "", "html.parser")
    for elemento in sopa(ETIQUETAS_RUIDO):
        elemento.decompose()
    lineas = []
    for linea in sopa.get_text("\n").splitlines():
        linea = " ".join(linea.split())
        if linea:
            lineas.append(linea)
    return "\n".join(lineas)[:MAX_TEXTO]


def huella(texto):
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def lineas_cambiadas(anterior, nuevo):
    """Devuelve (agregadas, quitadas) comparando línea por línea."""
    agregadas, quitadas = [], []
    diferencia = difflib.unified_diff(
        anterior.splitlines(), nuevo.splitlines(), lineterm="", n=0
    )
    for linea in diferencia:
        if linea.startswith(("+++", "---", "@@")):
            continue
        if linea.startswith("+"):
            agregadas.append(linea[1:])
        elif linea.startswith("-"):
            quitadas.append(linea[1:])
    return agregadas, quitadas


def resumir_diferencia(anterior, nuevo):
    """Extracto legible del cambio para la bandeja de alertas."""
    agregadas, quitadas = lineas_cambiadas(anterior, nuevo)
    if not agregadas and not quitadas:
        return "El contenido cambió, pero sin diferencias de texto visibles."
    partes = [
        f"{len(agregadas)} línea(s) agregada(s), "
        f"{len(quitadas)} quitada(s)."
    ]
    partes += [f"+ {linea}" for linea in agregadas]
    partes += [f"− {linea}" for linea in quitadas]
    resumen = "\n".join(partes)
    if len(resumen) > MAX_RESUMEN:
        resumen = resumen[:MAX_RESUMEN - 1].rstrip() + "…"
    return resumen


def prioridad_para(anterior, nuevo):
    """Alta si el cambio toca inscripciones, fechas o bajas; si no, media."""
    agregadas, quitadas = lineas_cambiadas(anterior, nuevo)
    texto = sin_tildes(" ".join(agregadas + quitadas)).lower()
    if PATRON_PRIORIDAD_ALTA.search(texto):
        return AlertaCambio.Prioridad.ALTA
    return AlertaCambio.Prioridad.MEDIA


# ---------------------------------------------------------------------
# Chequeo de una fuente
# ---------------------------------------------------------------------
def _descargar_texto(monitor, cliente, renderizar):
    """Devuelve el texto relevante o lanza ``ErrorDeAcceso``."""
    try:
        pagina = cliente.obtener(monitor.url, renderizar=renderizar)
    except (requests.RequestException, urllib3.exceptions.HTTPError) as e:
        # Errores de red durante la lectura del cuerpo (después del GET).
        raise ErrorDeAcceso(f"{monitor.url}: {e}") from e
    texto = texto_relevante(pagina.html)
    if not texto:
        raise ErrorDeAcceso(
            f"{monitor.url}: la página no tiene texto visible (quizás "
            "necesita --renderizar)."
        )
    return texto


def chequear_fuente(monitor, cliente, *, renderizar=False, guardar=True,
                    ahora=None):
    """Chequea una fuente y, si ``guardar``, actualiza monitor y alertas."""
    ahora = ahora or timezone.now()
    try:
        texto = _descargar_texto(monitor, cliente, renderizar)
    except ErrorDeAcceso as error:
        return _registrar_fallo(monitor, str(error), ahora, guardar)

    nueva = huella(texto)
    if not monitor.hash_ultimo:
        tipo, detalle = Resultado.BASE, "Primera versión guardada."
    elif nueva == monitor.hash_ultimo:
        tipo, detalle = Resultado.SIN_CAMBIOS, "Sin cambios."
    else:
        tipo = Resultado.CAMBIO
        detalle = resumir_diferencia(monitor.texto_ultimo, texto)
    chequeo = Chequeo(tipo, detalle)
    if not guardar:
        return chequeo

    with transaction.atomic():
        if tipo == Resultado.CAMBIO:
            chequeo.alerta = AlertaCambio.objects.create(
                monitor=monitor,
                detectada_en=ahora,
                resumen_diff=detalle,
                prioridad=prioridad_para(monitor.texto_ultimo, texto),
            )
            monitor.ultimo_cambio = ahora
        monitor.hash_ultimo = nueva
        monitor.texto_ultimo = texto
        monitor.ultimo_chequeo = ahora
        monitor.fallos_consecutivos = 0
        monitor.ultimo_error = ""
        if monitor.estado == MonitorFuente.Estado.CON_ERROR:
            monitor.estado = MonitorFuente.Estado.ACTIVO
        monitor.save()
    return chequeo


def _registrar_fallo(monitor, mensaje, ahora, guardar):
    mensaje = mensaje[:MAX_ERROR]
    chequeo = Chequeo(Resultado.ERROR, mensaje)
    if not guardar:
        return chequeo
    with transaction.atomic():
        monitor.fallos_consecutivos += 1
        monitor.ultimo_error = mensaje
        monitor.ultimo_chequeo = ahora
        umbral = umbral_fallos()
        if monitor.fallos_consecutivos >= umbral:
            monitor.estado = MonitorFuente.Estado.CON_ERROR
            ya_avisada = monitor.alertas.filter(
                estado=AlertaCambio.Estado.ERROR_FUENTE
            ).exists()
            # Una sola alerta por racha de fallos: al cruzar el umbral.
            if monitor.fallos_consecutivos == umbral and not ya_avisada:
                chequeo.alerta = AlertaCambio.objects.create(
                    monitor=monitor,
                    detectada_en=ahora,
                    estado=AlertaCambio.Estado.ERROR_FUENTE,
                    prioridad=AlertaCambio.Prioridad.MEDIA,
                    resumen_diff=(
                        f"La URL falló {monitor.fallos_consecutivos} veces "
                        f"seguidas. Último error: {mensaje}"
                    ),
                )
        monitor.save()
    return chequeo


# ---------------------------------------------------------------------
# Recorridas y alta de fuentes
# ---------------------------------------------------------------------
def monitores_vigilados():
    return (
        MonitorFuente.objects.filter(estado__in=ESTADOS_VIGILADOS)
        .select_related("instituto")
        .order_by("pk")
    )


def recorrer(monitores, cliente, *, origen=CorridaMonitoreo.Origen.COMANDO,
             usuario=None, renderizar=False, guardar=True,
             al_chequear=None):
    """Chequea cada fuente sin frenar si una falla.

    Devuelve ``(corrida, totales)``; ``corrida`` es ``None`` si no se
    guarda (simulación). ``al_chequear(monitor, chequeo)`` permite informar
    el avance.
    """
    totales = Totales()
    corrida = None
    if guardar:
        corrida = CorridaMonitoreo.objects.create(
            origen=origen, lanzada_por=usuario
        )
    for monitor in monitores:
        try:
            chequeo = chequear_fuente(
                monitor, cliente, renderizar=renderizar, guardar=guardar
            )
        except Exception as error:  # noqa: BLE001 - la corrida sigue
            chequeo = Chequeo(
                Resultado.ERROR,
                f"Error inesperado ({type(error).__name__}): {error}"[
                    :MAX_ERROR
                ],
            )
        totales.sumar(monitor, chequeo)
        if al_chequear is not None:
            al_chequear(monitor, chequeo)
    if corrida is not None:
        corrida.finalizada_en = timezone.now()
        corrida.fuentes_revisadas = totales.fuentes_revisadas
        corrida.cambios = totales.cambios
        corrida.errores = totales.errores
        corrida.alertas_creadas = totales.alertas_creadas
        corrida.save()
    return corrida, totales


def institutos_sin_monitor(institutos):
    """Institutos cuyo ``sitio_web`` todavía no se vigila.

    Se omiten los que pidieron quedar excluidos del monitoreo.
    """
    faltantes = []
    for instituto in institutos.exclude(sitio_web="").prefetch_related(
        "monitores"
    ):
        existentes = instituto.monitores.all()
        if any(m.estado == MonitorFuente.Estado.EXCLUIDO
               for m in existentes):
            continue
        if any(m.url == instituto.sitio_web for m in existentes):
            continue
        faltantes.append(instituto)
    return faltantes


def sincronizar_monitores(institutos):
    """Crea un ``MonitorFuente`` por cada ``sitio_web`` que falte.

    Devuelve la lista de monitores creados.
    """
    return [
        MonitorFuente.objects.create(
            instituto=instituto, url=instituto.sitio_web
        )
        for instituto in institutos_sin_monitor(institutos)
    ]
