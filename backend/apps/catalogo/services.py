"""Escrituras de la app catalogo.

Las transiciones de estado de una carrera pasan siempre por estas funciones
para que queden auditadas (RF15) y para que publicar actualice la fecha de
verificación (RF05, RF14, Sección 5.3).
"""
from django.db import transaction
from django.utils import timezone

from apps.trazabilidad.services import instantanea, registrar_cambios

from .models import Carrera


def _cambiar_estado(carreras, *, admin, estado, verificar):
    actualizadas = 0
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
    return actualizadas


def publicar_carreras(carreras, *, admin):
    """Publica las carreras y las marca como verificadas en este momento.

    Si una carrera ya estaba publicada, se renueva su ``verificado_en``
    (la administradora volvió a verificar el dato en la fuente).
    Devuelve la cantidad de carreras actualizadas.
    """
    return _cambiar_estado(
        carreras, admin=admin, estado=Carrera.Estado.PUBLICADA,
        verificar=True,
    )


def dar_de_baja_carreras(carreras, *, admin):
    """Da de baja las carreras (dejan de mostrarse, no se borran)."""
    return _cambiar_estado(
        carreras.exclude(estado=Carrera.Estado.DADA_DE_BAJA),
        admin=admin, estado=Carrera.Estado.DADA_DE_BAJA, verificar=False,
    )
