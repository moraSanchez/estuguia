"""Lecturas de favoritos, solicitudes de información y consultas.

Las usan la API (``apps.api.cuenta``) y pueden usarlas las vistas web.
Cada función devuelve solo lo de la persona indicada.
"""
from django.db.models import Count, Max, Q
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404

from .models import Favorito, Lead, MensajeLead


def favoritos_de(usuario):
    """Carreras guardadas, la más reciente primero (como «Mis favoritos»)."""
    return (
        Favorito.objects.filter(usuario=usuario)
        .select_related("carrera__instituto", "carrera__area")
        .order_by("-fecha", "-pk")
    )


def favorito_de(usuario, carrera_id):
    """El favorito de la persona para esa carrera, o 404."""
    return get_object_or_404(
        Favorito.objects.select_related("carrera"),
        usuario=usuario, carrera_id=carrera_id,
    )


def solicitudes_de(usuario):
    """Solicitudes de información, la más reciente primero."""
    return (
        Lead.objects.filter(usuario=usuario)
        .select_related("carrera__instituto", "carrera__area")
        .order_by("-consentimiento_en", "-pk")
    )


def consultas_de(usuario):
    """Hilos de la persona, el de actividad más reciente primero.

    Cada lead trae ``sin_leer`` (respuestas del instituto sin leer),
    ``cantidad_mensajes`` y ``ultima_actividad``.
    """
    return (
        Lead.objects.filter(usuario=usuario)
        .select_related("carrera__instituto", "carrera__area")
        .annotate(
            sin_leer=Count(
                "mensajes",
                filter=Q(
                    mensajes__remitente_tipo=MensajeLead.Remitente.INSTITUTO,
                    mensajes__leido_en__isnull=True,
                ),
            ),
            cantidad_mensajes=Count("mensajes"),
            ultima_actividad=Coalesce(
                Max("mensajes__creado_en"), "consentimiento_en"
            ),
        )
        .order_by("-ultima_actividad", "-pk")
    )


def consulta_de(usuario, pk):
    """Un hilo de la persona; el de otra persona da 404."""
    return get_object_or_404(
        Lead.objects.select_related("carrera__instituto"),
        pk=pk, usuario=usuario,
    )


def mensajes_de(lead):
    """Mensajes del hilo, del más viejo al más nuevo."""
    return lead.mensajes.order_by("creado_en", "pk")
