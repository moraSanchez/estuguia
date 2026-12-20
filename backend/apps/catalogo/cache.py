"""Caché en memoria de datos públicos (rankings, portada y listas).

La base está lejos del servidor: cada consulta cuesta un viaje de ida y
vuelta. Acá solo va lo que es igual para todas las personas; nada de la
cuenta de nadie. Cada proceso tiene su copia, así que un cambio en el
catálogo puede tardar lo que dura la caché en verse.

Usa el alias ``catalogo``, aparte de la caché que cuenta los intentos de
ingreso, para que ninguna desaloje las claves de la otra.
"""
import hashlib

from django.conf import settings
from django.core.cache import caches


def _guardar(clave, segundos, calcular):
    if segundos <= 0:  # apagada
        return calcular()
    # La huella admite cualquier texto (zonas con espacios y tildes).
    huella = hashlib.sha256(repr(clave).encode("utf-8")).hexdigest()
    return caches["catalogo"].get_or_set(huella, calcular, segundos)


def datos_publicos(clave, calcular):
    """Rankings, totales y portada: unos minutos.

    ``calcular`` tiene que devolver datos ya leídos (listas, números), no
    un queryset. Cada lectura devuelve una copia: se puede modificar.
    """
    return _guardar(clave, settings.CATALOGO_CACHE_SEGUNDOS, calcular)


def listas_formulario(clave, calcular):
    """Opciones de los formularios: cambian poco, duran más.

    Son solo para mostrar. Lo que se elige se valida contra la base.
    """
    return _guardar(clave, settings.LISTAS_CACHE_SEGUNDOS, calcular)
