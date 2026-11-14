"""Guarda lo detectado por el scraping. Nunca publica (Sección 5.1).

- Cada carrera nueva se crea en estado ``borrador``, sin área (y sin
  título ni duración salvo que el sitio los muestre). La administradora
  completa lo que falte antes de publicar (decisión 03).
- Su fuente es la página donde se encontró: ``FuenteDato`` de tipo sitio
  web oficial con la URL y la fecha de captura.
- Si el instituto ya tiene una carrera con el mismo nombre (en cualquier
  estado), no se crea otra ni se modifica la existente.
- Cada alta queda en ``Auditoria`` sin administradora (proceso automático).
"""
import difflib
from dataclasses import dataclass, field

from django.db import transaction

from apps.trazabilidad.models import FuenteDato
from apps.trazabilidad.services import registrar_cambios

from ...models import Carrera, Instituto
from ..normalizacion import clave

UMBRAL_SIMILITUD = 0.88


@dataclass
class ResumenGuardado:
    creadas: list = field(default_factory=list)
    existentes: list = field(default_factory=list)


def _fuente(url, fecha, tipo):
    fuente, _ = FuenteDato.objects.get_or_create(
        tipo=tipo, url_o_documento=url[:500], fecha_obtencion=fecha,
    )
    return fuente


def guardar_carreras(instituto, detectadas, *, fecha,
                     tipo_fuente=FuenteDato.Tipo.SITIO_WEB_OFICIAL):
    """Crea como borrador las carreras que el instituto todavía no tiene."""
    resumen = ResumenGuardado()
    with transaction.atomic():
        conocidas = {
            clave(nombre)
            for nombre in Carrera.objects.filter(
                instituto=instituto
            ).values_list("nombre", flat=True)
        }
        for detectada in detectadas:
            llave = clave(detectada.nombre)
            if llave in conocidas:
                resumen.existentes.append(detectada.nombre)
                continue
            carrera = Carrera.objects.create(
                instituto=instituto,
                nombre=detectada.nombre[:200],
                titulo=detectada.titulo[:200],
                duracion_anios=detectada.duracion_anios,
                estado=Carrera.Estado.BORRADOR,
                fuente=_fuente(detectada.url, fecha, tipo_fuente),
            )
            registrar_cambios(
                carrera, {}, admin=None, fuente=carrera.fuente
            )
            conocidas.add(llave)
            resumen.creadas.append(carrera)
    return resumen


def buscar_instituto(nombre, *, cue="", candidatos=None):
    """Busca un instituto por CUE o, si no hay, por nombre parecido.

    Devuelve el instituto o ``None`` si no hay uno suficientemente
    parecido (no se adivina).
    """
    if cue:
        instituto = Instituto.objects.filter(cue=cue).first()
        if instituto is not None:
            return instituto
    llave = clave(nombre)
    if candidatos is None:
        candidatos = [
            (clave(i.nombre), i) for i in Instituto.objects.all()
        ]
    mejor, puntaje = None, 0.0
    for llave_candidato, instituto in candidatos:
        if llave_candidato == llave:
            return instituto
        similitud = difflib.SequenceMatcher(
            None, llave, llave_candidato
        ).ratio()
        if similitud > puntaje:
            mejor, puntaje = instituto, similitud
    return mejor if puntaje >= UMBRAL_SIMILITUD else None
