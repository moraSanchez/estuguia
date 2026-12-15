"""Escrituras de la app catalogo.

Las transiciones de estado de una carrera pasan siempre por estas funciones
para que queden auditadas (RF15) y para que publicar actualice la fecha de
verificación (RF05, RF14, Sección 5.3).
"""
from dataclasses import dataclass, field

from django.db import transaction
from django.utils import timezone

from apps.trazabilidad.services import instantanea, registrar_cambios

from . import selectors
from .models import Carrera


@dataclass
class ResultadoPublicacion:
    """Resultado de ``publicar_carreras``."""

    publicadas: int = 0
    # Carreras que no se publicaron porque les faltan datos (decisión 03):
    # lista de (carrera, [campos faltantes]).
    incompletas: list = field(default_factory=list)


def _cambiar_estado(carreras, *, admin, estado, verificar, filtro=None):
    actualizadas = 0
    omitidas = []
    ahora = timezone.now()
    # Se vuelve a filtrar por pk: el queryset del admin puede traer
    # DISTINCT (filtros por modalidad), incompatible con FOR UPDATE.
    ids = list(carreras.values_list("pk", flat=True))
    with transaction.atomic():
        bloqueadas = (
            Carrera.objects.filter(pk__in=ids)
            .select_related("fuente", "instituto")
            .select_for_update(of=("self",))
        )
        for carrera in bloqueadas:
            if filtro is not None:
                motivo = filtro(carrera)
                if motivo:
                    omitidas.append((carrera, motivo))
                    continue
            anteriores = instantanea(carrera)
            carrera.estado = estado
            campos = ["estado"]
            if verificar:
                carrera.verificado_en = ahora
                campos.append("verificado_en")
            carrera.save(update_fields=campos)
            registrar_cambios(
                carrera, anteriores, admin=admin, fuente=carrera.fuente
            )
            actualizadas += 1
    return actualizadas, omitidas


def publicar_carreras(carreras, *, admin):
    """Publica las carreras y las marca como verificadas en este momento.

    Si una carrera ya estaba publicada, se renueva su ``verificado_en``
    (la administradora volvió a verificar el dato en la fuente). Las
    carreras sin área, título o duración no se publican y se devuelven en
    ``ResultadoPublicacion.incompletas``.
    """
    publicadas, incompletas = _cambiar_estado(
        carreras, admin=admin, estado=Carrera.Estado.PUBLICADA,
        verificar=True,
        filtro=lambda carrera: carrera.campos_faltantes_para_publicar(),
    )
    return ResultadoPublicacion(publicadas, incompletas)


# Cuántas carreras incompletas se nombran una por una en los avisos.
MAXIMO_AVISOS_INCOMPLETAS = 5
SIN_SELECCION = "Seleccioná al menos una carrera."


def publicar_desde_panel(ids, *, admin):
    """Publica las carreras elegidas en el panel (web y app).

    Devuelve los mensajes para el equipo como ``(nivel, texto)``, con
    nivel ``exito`` o ``aviso``. Las dadas de baja se ignoran, porque el
    panel no las lista.
    """
    ids = list(ids)
    if not ids:
        return [("aviso", SIN_SELECCION)]
    resultado = publicar_carreras(
        selectors.carreras_para_revisar().filter(pk__in=ids), admin=admin
    )
    mensajes = []
    if resultado.publicadas:
        mensajes.append((
            "exito",
            f"{resultado.publicadas} carrera(s) publicada(s) y "
            "verificada(s) hoy. Ya se ven en el buscador.",
        ))
    for carrera, faltantes in resultado.incompletas[
        :MAXIMO_AVISOS_INCOMPLETAS
    ]:
        mensajes.append((
            "aviso",
            f"No se publicó «{carrera.nombre}»: falta {', '.join(faltantes)}."
            " Completalo con «Completar datos».",
        ))
    restantes = len(resultado.incompletas) - MAXIMO_AVISOS_INCOMPLETAS
    if restantes > 0:
        mensajes.append((
            "aviso",
            f"Y {restantes} carrera(s) más sin publicar por falta de datos.",
        ))
    return mensajes


def dar_de_baja_carreras(carreras, *, admin):
    """Da de baja las carreras (dejan de mostrarse, no se borran).

    Devuelve la cantidad de carreras dadas de baja.
    """
    actualizadas, _ = _cambiar_estado(
        carreras.exclude(estado=Carrera.Estado.DADA_DE_BAJA),
        admin=admin, estado=Carrera.Estado.DADA_DE_BAJA, verificar=False,
    )
    return actualizadas
